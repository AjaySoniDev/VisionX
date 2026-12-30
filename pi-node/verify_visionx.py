#!/usr/bin/env python3
"""Offline Pi hardware verification. Stop the streaming server first; keep IMU stationary."""
import math
import statistics
import struct
import subprocess
import time
from bmi270.BMI270 import BMI270


def main():
    imu = BMI270(0x69)
    if imu.bus.read_byte_data(imu.address, 0x00) != 0x24:
        raise RuntimeError("Unexpected BMI270 chip ID")
    imu.load_config_file()
    imu.set_mode("normal")
    ar = imu.bus.read_byte_data(imu.address, 0x41) & 3
    gr = imu.bus.read_byte_data(imu.address, 0x43) & 7
    a_range = {0: 2, 1: 4, 2: 8, 3: 16}[ar]
    g_range = {0: 2000, 1: 1000, 2: 500, 3: 250, 4: 125}[gr]
    print(f"PASS: chip ID 0x24; ranges +/-{a_range}g, +/-{g_range} deg/s", flush=True)
    time.sleep(2)
    acc, gyro = [], []
    for _ in range(200):
        raw = struct.unpack('<6h', bytes(imu.bus.read_i2c_block_data(imu.address, 0x0C, 12)))
        if any(raw):
            acc.append([x * a_range * 9.80665 / 32768 for x in raw[:3]])
            gyro.append([x * g_range * math.pi / 180 / 32768 for x in raw[3:]])
        time.sleep(.02)
    if len(acc) < 190:
        raise RuntimeError('Too few nonzero burst readings')
    gravity = statistics.mean(math.sqrt(sum(x*x for x in a)) for a in acc)
    median = [statistics.median(g) for g in zip(*gyro)]
    spikes = [sum(abs(g[i]-median[i]) > .05 for g in gyro) for i in range(3)]
    print('Samples:',len(acc),'Gravity (uncalibrated SI):',gravity,'Gyro spikes:',spikes)
    print('Gyro std (rad/s):',[statistics.pstdev(g) for g in zip(*gyro)])
    if not 9.3 <= gravity <= 10.3 or any(spikes):
        raise RuntimeError('Stationary checks failed; keep the IMU still and investigate')
    print('PASS: burst acquisition stationary screening', flush=True)
    cmd = ['rpicam-vid','--nopreview','--width','640','--height','480','--framerate','5','--codec','mjpeg','--quality','45','--timeout','6000','--output','-']
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25)
    starts, ends = p.stdout.count(b'\xff\xd8'), p.stdout.count(b'\xff\xd9')
    if p.returncode or starts != ends or starts < 12:
        raise RuntimeError(f'Camera check failed: rc={p.returncode}, starts={starts}, ends={ends}; {p.stderr.decode(errors="replace")[-1200:]}')
    print(f'PASS: {starts} JPEG marker pairs in nominal 6-second capture')
    print('PASS: Pi offline checks; laptop delivery and calibration require separate tests.')

if __name__ == '__main__':
    main()
