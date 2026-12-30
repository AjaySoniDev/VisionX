#!/usr/bin/env python3
"""VisionX: OV5647 JPEG + BMI270 readings, streamed at a target of 2 Hz.

Pi monotonic timestamps provide software association, NOT camera exposure timing.
No authentication or encryption: use only on a trusted private LAN.
"""
import json
import signal
import socket
import struct
import subprocess
import threading
import time
from collections import deque

from bmi270.BMI270 import BMI270

HOST = "0.0.0.0"
PORT = 8765
SEND_PERIOD = 0.5
CAMERA_FPS = 5
IMU_PERIOD = 0.05
MAX_JPEG_BYTES = 2_000_000


class Shared:
    def __init__(self):
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.imu_samples = deque(maxlen=100)
        self.imu_error = None
        self.jpeg = None
        self.jpeg_ns = None
        self.frame_id = 0
        self.camera_error = None
        self.camera_process = None


def imu_worker(state, imu):
    try:
        while not state.stop.is_set():
            started = time.monotonic()
            try:
                # VISIONX_BURST_READ
                data = imu.bus.read_i2c_block_data(
                    imu.address, 0x0C, 12
                )

                raw = struct.unpack("<6h", bytes(data))

                acceleration = [
                    x * imu.acc_range / 32768
                    for x in raw[:3]
                ]

                gyroscope = [
                    x * imu.gyr_range * 0.017453292519943295 / 32768
                    for x in raw[3:]
                ]
                sample_ns = time.monotonic_ns()
                # Ignore a known all-zero startup reading from this driver.
                if any(v != 0 for v in acceleration + gyroscope):
                    with state.lock:
                        state.imu_samples.append((sample_ns, acceleration, gyroscope))
            except Exception as exc:
                with state.lock:
                    state.imu_error = str(exc)
                print("IMU read error:", exc, flush=True)
            state.stop.wait(max(0, IMU_PERIOD - (time.monotonic() - started)))
    except Exception as exc:
        with state.lock:
            state.imu_error = str(exc)
        print("IMU worker stopped:", exc, flush=True)


def camera_worker(state):
    command = [
        "rpicam-vid", "--nopreview", "--width", "640", "--height", "480",
        "--framerate", str(CAMERA_FPS), "--codec", "mjpeg", "--quality", "45",
        "--timeout", "0", "--output", "-",
    ]
    process = None
    try:
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0
        )
        with state.lock:
            state.camera_process = process
        buffer = bytearray()
        while not state.stop.is_set():
            chunk = process.stdout.read(4096)
            if not chunk:
                raise RuntimeError(f"rpicam-vid ended (return code {process.poll()})")
            buffer.extend(chunk)
            while True:
                start = buffer.find(b"\xff\xd8")
                if start == -1:
                    buffer.clear()
                    break
                if start:
                    del buffer[:start]
                end = buffer.find(b"\xff\xd9", 2)
                if end == -1:
                    if len(buffer) > MAX_JPEG_BYTES:
                        buffer.clear()
                    break
                jpeg = bytes(buffer[:end + 2])
                del buffer[:end + 2]
                if len(jpeg) <= MAX_JPEG_BYTES:
                    with state.lock:
                        state.jpeg = jpeg
                        state.jpeg_ns = time.monotonic_ns()
                        state.frame_id += 1
    except Exception as exc:
        if not state.stop.is_set():
            with state.lock:
                state.camera_error = str(exc)
            print("Camera worker error:", exc, flush=True)
    finally:
        if process is not None:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            if process.stdout:
                process.stdout.close()


def stream_client(client, state):
    client.settimeout(5)
    next_tick = time.monotonic() + SEND_PERIOD
    previous_frame_id = -1
    sequence = 0
    started = time.monotonic()
    skipped = 0

    while not state.stop.is_set():
        wait_s = next_tick - time.monotonic()
        if wait_s > 0 and state.stop.wait(wait_s):
            break
        next_tick += SEND_PERIOD
        if next_tick < time.monotonic():
            next_tick = time.monotonic() + SEND_PERIOD

        with state.lock:
            jpeg = state.jpeg
            jpeg_ns = state.jpeg_ns
            frame_id = state.frame_id
            history = list(state.imu_samples)
            camera_error = state.camera_error
        if camera_error:
            raise RuntimeError(f"Camera stopped: {camera_error}")
        if jpeg is None or jpeg_ns is None or not history:
            skipped += 1
            continue
        # We never call a duplicate JPEG frame a new delivered camera frame.
        if frame_id == previous_frame_id:
            skipped += 1
            continue
        age_ms = (time.monotonic_ns() - jpeg_ns) / 1_000_000
        if age_ms > 800:
            skipped += 1
            continue

        imu_ns, acc, gyro = min(history, key=lambda item: abs(item[0] - jpeg_ns))
        if abs(imu_ns - jpeg_ns) > 500_000_000:
            skipped += 1
            continue
        metadata = {
            "protocol": "visionx-1",
            "sequence": sequence,
            "clock": "pi_monotonic_ns",
            "pi_sent_ns": time.monotonic_ns(),
            "camera": {
                "frame_id": frame_id,
                "frame_extracted_ns": jpeg_ns,
                "age_at_send_ms": round(age_ms, 2),
                "width": 640, "height": 480, "format": "jpeg",
            },
            "imu": {
                "sample_ns": imu_ns,
                "acceleration": acc,
                "gyroscope": gyro,
                "units": "acceleration_m_s2, gyroscope_rad_s",
                "calibrated": False,
                "offset_from_frame_ms": round((imu_ns - jpeg_ns) / 1_000_000, 2),
            },
        }
        payload = json.dumps(metadata, separators=(",", ":")).encode("utf-8")
        client.sendall(struct.pack("!II", len(payload), len(jpeg)) + payload + jpeg)
        previous_frame_id = frame_id
        sequence += 1
        if sequence % 20 == 0:
            seconds = time.monotonic() - started
            print(f"Sent {sequence} unique frames; mean {sequence/seconds:.2f} FPS; "
                  f"skipped ticks={skipped}", flush=True)


def main():
    state = Shared()

    def stopping(_signum, _frame):
        state.stop.set()

    signal.signal(signal.SIGTERM, stopping)
    signal.signal(signal.SIGINT, stopping)

    print("Initializing BMI270 at I2C 0x69...", flush=True)
    imu = BMI270(0x69)
    imu.load_config_file()
    imu.set_mode("normal")

    # VISIONX_AUTO_IMU_RANGE
    acc_reg = imu.bus.read_byte_data(imu.address, 0x41) & 0x03
    gyr_reg = imu.bus.read_byte_data(imu.address, 0x43) & 0x07

    acc_ranges = {0: 2, 1: 4, 2: 8, 3: 16}
    gyr_ranges = {0: 2000, 1: 1000, 2: 500, 3: 250, 4: 125}

    imu.acc_range = acc_ranges[acc_reg] * 9.80665
    imu.gyr_range = gyr_ranges[gyr_reg]

    print(f"Accelerometer range: +/-{acc_ranges[acc_reg]}g", flush=True)
    print(f"Gyroscope range: +/-{imu.gyr_range} deg/s", flush=True)
    print("BMI270 hardware scaling configured correctly", flush=True)

    imu_thread = threading.Thread(target=imu_worker, args=(state, imu), daemon=True)
    camera_thread = threading.Thread(target=camera_worker, args=(state,), daemon=True)
    imu_thread.start()
    camera_thread.start()

    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and not state.stop.is_set():
            with state.lock:
                ready = state.jpeg is not None and bool(state.imu_samples)
                error = state.camera_error
            if error:
                raise RuntimeError(error)
            if ready:
                break
            state.stop.wait(0.1)
        else:
            raise RuntimeError("No valid camera frame and IMU reading within 20 seconds")

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind((HOST, PORT))
            server.listen(1)
            server.settimeout(1)
            print("READY: BMI270 + OV5647 | TCP 0.0.0.0:8765 | target 2 FPS", flush=True)
            print("Use only on a trusted private Wi-Fi network. Ctrl+C stops server.", flush=True)
            while not state.stop.is_set():
                try:
                    client, addr = server.accept()
                except socket.timeout:
                    continue
                print("Receiver connected:", addr, flush=True)
                with client:
                    try:
                        stream_client(client, state)
                    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError,
                            socket.timeout, TimeoutError, OSError) as exc:
                        print("Receiver disconnected:", exc, flush=True)
                print("Ready for another receiver", flush=True)
    finally:
        state.stop.set()
        with state.lock:
            process = state.camera_process
        if process is not None and process.poll() is None:
            process.terminate()
        camera_thread.join(timeout=5)
        imu_thread.join(timeout=3)
        print("VisionX stopped cleanly.", flush=True)


if __name__ == "__main__":
    main()
