# -*- coding: utf-8 -*-
"""遍历 data 目录所有 zip：探测空/弱口令能否打开；判断是否共享口令。只读。"""
import os, zipfile, io, glob, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crack_zip import check_ok, try_password, load_zip

DATA = r"D:\G\github\实用工具\huawei-usb-com1\tools\hunter2022\猎人华为单机破解版（一键启动增强版+扩展工具箱2022）\program\data"

PROBE = ["", "123", "123456", "password", "admin", "hunter", "mrt", "mrtkey",
         "hisi970", "kirin970", "nova4", "5201314", "52pojie", "888888", "12345678"]

for path in sorted(glob.glob(os.path.join(DATA, "*.zip"))):
    zf, infos, zi, header, raw = load_zip(path)
    enc = {bool(i.flag_bits & 1) for i in infos}
    print(f"\n=== {os.path.basename(path)}  members={len(infos)} enc={enc}")
    for i in infos:
        hit = None
        for pw in PROBE:
            pb = pw.encode()
            if check_ok(i, pb, header) and try_password(zf, infos, pb):
                hit = pw; break
        print(f"   {i.filename:24s} method={i.compress_type} CRC=0x{i.CRC:08x} "
              f"usize={i.file_size} pwd={hit!r}")
    zf.close()
