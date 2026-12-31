#!/usr/bin/env python3
"""VisionX-2 transport: all host-polled IMU readings, optional JPEG.
Hardened with SIGTERM/SIGINT handling and clean accept-loop shutdown.
"""
import json, math, signal, socket, struct, threading, time, uuid
from collections import deque
import visionx_server as base

PORT = 8766
PERIOD = 0.01
BATCH_PERIOD = 0.5
CAPACITY = 3000


class State(base.Shared):
    def __init__(self):
        super().__init__()
        self.imu_samples = deque(maxlen=CAPACITY)
        self.next_id = 0
        self.read_errors = 0
        self.session = uuid.uuid4().hex


def acquire(state, imu):
    deadline = time.monotonic()
    while not state.stop.is_set():
        try:
            raw = struct.unpack('<6h', bytes(imu.bus.read_i2c_block_data(imu.address, 0x0C, 12)))
            stamp = time.monotonic_ns()
            if not any(raw):
                raise ValueError('All-zero IMU reading')
            values = [x * imu.acc_range / 32768 for x in raw[:3]] + [x * imu.gyr_range * math.pi / 180 / 32768 for x in raw[3:]]
            with state.lock:
                state.imu_samples.append([state.next_id, stamp, *values])
                state.next_id += 1
        except Exception as exc:
            with state.lock:
                state.read_errors += 1
                state.imu_error = str(exc)
        deadline += PERIOD
        now = time.monotonic()
        if deadline <= now:
            deadline += (int((now - deadline) / PERIOD) + 1) * PERIOD
        state.stop.wait(max(0, deadline - time.monotonic()))


def stream(client, state):
    client.settimeout(5)
    with state.lock:
        cursor = state.next_id
        last_frame = state.frame_id
        initial_errors = state.read_errors
    seq = 0
    deadline = time.monotonic() + BATCH_PERIOD
    while not state.stop.is_set():
        if state.stop.wait(max(0, deadline - time.monotonic())):
            break
        deadline += BATCH_PERIOD
        if deadline < time.monotonic():
            deadline = time.monotonic() + BATCH_PERIOD
        with state.lock:
            rows = [r for r in state.imu_samples if r[0] >= cursor]
            end_id = state.next_id
            frame_id, jpeg_ns, jpeg = state.frame_id, state.jpeg_ns, state.jpeg
            camera_error = state.camera_error
            read_errors = state.read_errors - initial_errors
        missing = (rows[0][0] - cursor) if rows else (end_id - cursor)
        now_ns = time.monotonic_ns()
        camera = None
        if jpeg is not None and jpeg_ns is not None and frame_id != last_frame and 0 <= now_ns - jpeg_ns <= 800_000_000:
            camera = {'frame_id': frame_id, 'frame_extracted_ns': jpeg_ns, 'width': 640, 'height': 480}
            last_frame = frame_id
        else:
            jpeg = b''
        meta = {
            'protocol': 'visionx-2', 'session': state.session, 'sequence': seq,
            'clock': 'pi_monotonic_ns', 'pi_sent_ns': now_ns,
            'camera': camera, 'camera_error': camera_error,
            'imu_first_expected_id': cursor, 'imu_next_id': end_id,
            'imu_missing': missing, 'imu_read_errors': read_errors,
            'imu_units': 'm/s^2,rad/s', 'calibrated': False, 'imu': rows,
        }
        payload = json.dumps(meta, separators=(',', ':'), allow_nan=False).encode()
        client.sendall(struct.pack('!II', len(payload), len(jpeg)) + payload + jpeg)
        cursor = end_id
        seq += 1


def main():
    state = State()

    def stopping(_signum, _frame):
        state.stop.set()

    signal.signal(signal.SIGTERM, stopping)
    signal.signal(signal.SIGINT, stopping)

    imu = base.BMI270(0x69)
    imu.load_config_file()
    imu.set_mode('normal')
    imu.acc_range = {0: 2, 1: 4, 2: 8, 3: 16}[imu.bus.read_byte_data(imu.address, 0x41) & 3] * 9.80665
    imu.gyr_range = {0: 2000, 1: 1000, 2: 500, 3: 250, 4: 125}[imu.bus.read_byte_data(imu.address, 0x43) & 7]
    threads = [
        threading.Thread(target=acquire, args=(state, imu), daemon=True),
        threading.Thread(target=base.camera_worker, args=(state,), daemon=True),
    ]
    for t in threads:
        t.start()
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and not state.stop.is_set():
            with state.lock:
                if state.camera_error:
                    raise RuntimeError(state.camera_error)
                if state.jpeg is not None and state.imu_samples:
                    break
            state.stop.wait(0.1)
        else:
            if not state.stop.is_set():
                raise RuntimeError('Camera/IMU not ready')
        with socket.socket() as server:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind(('0.0.0.0', PORT))
            server.listen(1)
            server.settimeout(1.0)
            print(f'VisionX-2 READY on TCP {PORT}; private LAN only', flush=True)
            while not state.stop.is_set():
                try:
                    client, addr = server.accept()
                except socket.timeout:
                    continue
                print('Connected:', addr, flush=True)
                with client:
                    try:
                        stream(client, state)
                    except OSError as exc:
                        print('Disconnected:', exc, flush=True)
    finally:
        state.stop.set()
        with state.lock:
            proc = state.camera_process
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except Exception:
                proc.kill()
        for t in threads:
            t.join(5)
        print('VisionX-2 stopped cleanly.', flush=True)


if __name__ == '__main__':
    main()
