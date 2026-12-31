#!/usr/bin/env python3
import struct, time
from bmi270.BMI270 import BMI270

imu = BMI270(0x69)
chip_id = imu.bus.read_byte_data(imu.address, 0x00)
imu.load_config_file()
imu.set_mode("normal")

acc_conf = imu.bus.read_byte_data(imu.address, 0x40)
acc_range = imu.bus.read_byte_data(imu.address, 0x41)
gyr_conf = imu.bus.read_byte_data(imu.address, 0x42)
gyr_range = imu.bus.read_byte_data(imu.address, 0x43)

odr_map = {1:"0.78", 2:"1.56", 3:"3.12", 4:"6.25", 5:"12.5", 6:"25", 7:"50", 8:"100", 9:"200", 10:"400", 11:"800", 12:"1600", 13:"3200"}
ar_map = {0:2, 1:4, 2:8, 3:16}
gr_map = {0:2000, 1:1000, 2:500, 3:250, 4:125}
print(f"Chip ID:   0x{chip_id:02X} (expect 0x24)")
print(f"ACC_CONF:  0x{acc_conf:02X} -> ODR {odr_map.get(acc_conf & 0x0F, '?')} Hz | ACC_RANGE: +/-{ar_map.get(acc_range & 3, '?')}g")
print(f"GYR_CONF:  0x{gyr_conf:02X} -> ODR {odr_map.get(gyr_conf & 0x0F, '?')} Hz | GYR_RANGE: +/-{gr_map.get(gyr_range & 7, '?')} deg/s")

prev = None; dups = 0; zeros = 0; total = 0
t0 = time.monotonic(); deadline = t0
while time.monotonic() - t0 < 5.0:
    raw = struct.unpack("<6h", bytes(imu.bus.read_i2c_block_data(imu.address, 0x0C, 12)))
    total += 1
    if not any(raw): zeros += 1
    elif prev is not None and raw == prev: dups += 1
    prev = raw
    deadline += 0.01
    s = deadline - time.monotonic()
    if s > 0: time.sleep(s)
elapsed = time.monotonic() - t0
print(f"Samples: {total} in {elapsed:.2f}s ({total/elapsed:.2f} Hz) | zeros: {zeros} | exact consecutive dups: {dups} ({100*dups/max(1,total):.2f}%)")
print("PASS: BMI270 hardware ODR & freshness verified" if (zeros == 0 and dups < total * 0.05) else "RECHECK: duplicate/zero reads detected")
