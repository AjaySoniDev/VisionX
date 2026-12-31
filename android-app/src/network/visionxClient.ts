import { NativeModules } from 'react-native';
import TcpSocket from 'react-native-tcp-socket';
import { Buffer } from 'buffer';
import { ImuRow, SensorPacket } from '../vxn/contracts';

const WifiBinder: { bindToWifi?: () => Promise<boolean>; unbind?: () => Promise<boolean> } | undefined =
  NativeModules.WifiBinder;

const MAX_BYTES = 2_000_000;

export interface VisionXClientCallbacks {
  onConnected: () => void;
  onPacket: (packet: SensorPacket) => void;
  onFault: (reason: string) => void;
  onDisconnected: () => void;
}

/**
 * Direct TCP client for the VisionX-Belt Pi Zero 2 W AP (192.168.4.1:8766).
 * Decodes exact visionx-2 binary framing:
 *   [4B big-endian json_len][4B big-endian jpeg_len][JSON][JPEG]
 * Enforces a 1.0 s stale-packet watchdog.
 */
export class VisionXClient {
  private socket: ReturnType<typeof TcpSocket.createConnection> | null = null;
  private rxBuf: Buffer = Buffer.alloc(0);
  private watchdog: ReturnType<typeof setInterval> | null = null;
  private lastPacketMs = 0;
  private connected = false;

  constructor(
    private readonly host: string,
    private readonly port: number,
    private readonly cb: VisionXClientCallbacks
  ) {}

  private connectGen = 0;

  async connect(): Promise<void> {
    this.disconnect();
    const myGen = ++this.connectGen;
    this.rxBuf = Buffer.alloc(0);
    this.lastPacketMs = Date.now();

    // Ensure Android routes 192.168.4.1 over wlan0 (VisionX-Belt) even when 5G/4G mobile data is ON.
    if (WifiBinder?.bindToWifi) {
      try {
        await WifiBinder.bindToWifi();
      } catch {
        // best-effort
      }
    }
    if (myGen !== this.connectGen) return;

    const sock = TcpSocket.createConnection(
      { host: this.host, port: this.port },
      () => {
        if (myGen !== this.connectGen) {
          sock.destroy();
          return;
        }
        this.connected = true;
        this.lastPacketMs = Date.now();
        this.cb.onConnected();
        this.startWatchdog();
      }
    );

    sock.on('data', (chunk: string | Buffer) => {
      const incoming = typeof chunk === 'string' ? Buffer.from(chunk, 'binary') : Buffer.from(chunk);
      this.rxBuf = Buffer.concat([this.rxBuf, incoming]);
      this.drainPackets();
    });

    sock.on('error', (err: Error) => {
      this.cb.onFault(`socket_error:${err.message}`);
    });

    sock.on('close', () => {
      this.connected = false;
      this.stopWatchdog();
      this.cb.onDisconnected();
    });

    this.socket = sock;
  }

  disconnect(): void {
    this.connectGen++;
    this.stopWatchdog();
    if (this.socket) {
      try {
        this.socket.destroy();
      } catch {
        // ignore close errors
      }
      this.socket = null;
    }
    this.connected = false;
  }

  private startWatchdog(): void {
    this.stopWatchdog();
    this.watchdog = setInterval(() => {
      if (this.connected && Date.now() - this.lastPacketMs > 1500) {
        this.cb.onFault('watchdog_timeout');
      }
    }, 500);
  }

  private stopWatchdog(): void {
    if (this.watchdog) {
      clearInterval(this.watchdog);
      this.watchdog = null;
    }
  }

  private drainPackets(): void {
    while (this.rxBuf.length >= 8) {
      const jsonLen = this.rxBuf.readUInt32BE(0);
      const jpegLen = this.rxBuf.readUInt32BE(4);
      if (jsonLen <= 0 || jsonLen > MAX_BYTES || jpegLen < 0 || jpegLen > MAX_BYTES) {
        this.cb.onFault('invalid_packet_header');
        this.rxBuf = Buffer.alloc(0);
        return;
      }
      const total = 8 + jsonLen + jpegLen;
      if (this.rxBuf.length < total) return;

      const jsonSlice = new Uint8Array(
        this.rxBuf.buffer,
        this.rxBuf.byteOffset + 8,
        jsonLen
      );
      const jpegCopy = new Uint8Array(jpegLen);
      if (jpegLen > 0) {
        jpegCopy.set(
          new Uint8Array(this.rxBuf.buffer, this.rxBuf.byteOffset + 8 + jsonLen, jpegLen)
        );
      }
      let jsonText = '';
      for (let i = 0; i < jsonSlice.length; i++) {
        jsonText += String.fromCharCode(jsonSlice[i]);
      }
      this.rxBuf = Buffer.from(
        new Uint8Array(this.rxBuf.buffer, this.rxBuf.byteOffset + total, this.rxBuf.length - total)
      );

      try {
        const meta = JSON.parse(jsonText);
        if (meta.protocol !== 'visionx-2') {
          this.cb.onFault(`bad_protocol:${meta.protocol}`);
          continue;
        }
        const imuRows: ImuRow[] = (meta.imu ?? []).map((r: number[]) => ({
          sampleId: r[0],
          piNs: r[1],
          ax: r[2],
          ay: r[3],
          az: r[4],
          gx: r[5],
          gy: r[6],
          gz: r[7],
        }));
        const cam = meta.camera ?? null;
        const tof = meta.tof ?? null;
        this.lastPacketMs = Date.now();

        this.cb.onPacket({
          sessionId: String(meta.session),
          sequence: Number(meta.sequence),
          piTimestampNs: Number(meta.pi_sent_ns),
          receiverTimestampMs: this.lastPacketMs,
          imuRows,
          jpegBytes: jpegLen > 0 ? jpegCopy : null,
          frameId: cam ? Number(cam.frame_id) : null,
          frameExtractedNs: cam ? Number(cam.frame_extracted_ns) : null,
          width: cam ? Number(cam.width) : 640,
          height: cam ? Number(cam.height) : 480,
          imuMissing: Number(meta.imu_missing ?? 0),
          imuReadErrors: Number(meta.imu_read_errors ?? 0),
          cameraError: meta.camera_error ?? null,
          calibrated: Boolean(meta.calibrated),
          tofDistanceMm: tof ? Number(tof.distance_mm) : null,
          tofStatus: tof ? tof.status : null,
        });
      } catch (err) {
        this.cb.onFault(`parse_error:${String(err)}`);
      }
    }
  }
}
