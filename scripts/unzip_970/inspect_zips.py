# -*- coding: utf-8 -*-
"""只读分析 data 目录下所有 zip/rar 归档的结构与加密细节。不写原文件。"""
import os, struct, zipfile, hashlib, sys, io

DATA = r"D:\G\github\实用工具\huawei-usb-com1\tools\hunter2022\猎人华为单机破解版（一键启动增强版+扩展工具箱2022）\program\data"

def hex(b):
    return " ".join(f"{x:02x}" for x in b)

def parse_local_header(buf, off):
    """读本地文件头，返回 dict。"""
    sig, ver, flags, method, mtime, mdate, crc, csize, usize, fnlen, exlen = \
        struct.unpack_from("<IHHHHHIIIHH", buf, off)
    fname = buf[off+30:off+30+fnlen]
    extra = buf[off+30+fnlen:off+30+fnlen+exlen]
    return dict(sig=hex(sig), ver=ver, flags=flags, method=method, mtime=mtime,
                mdate=mdate, crc=hex(crc), csize=csize, usize=usize,
                fnlen=fnlen, exlen=exlen, fname=fname.decode("utf-8", "replace"),
                extra=extra, data_off=off+30+fnlen+exlen)

def inspect_zip(path):
    print("=" * 100)
    print("ZIP:", os.path.basename(path), f"({os.path.getsize(path)} bytes)")
    with open(path, "rb") as f:
        raw = f.read()
    zf = zipfile.ZipFile(io.BytesIO(raw))
    print("  global comment:", zf.comment.decode("utf-8", "replace") if zf.comment else "(none)")
    for zi in zf.infolist():
        enc = bool(zi.flag_bits & 0x1)
        dd = bool(zi.flag_bits & 0x8)
        utf8 = bool(zi.flag_bits & 0x800)
        print(f"  - {zi.filename}")
        print(f"      flag_bits=0x{zi.flag_bits:04x} encrypted={enc} data_descriptor={dd} utf8={utf8} "
              f"method={zi.compress_type} CRC=0x{zi.CRC:08x} csize={zi.compress_size} usize={zi.file_size} "
              f"header_off={zi.header_offset}")
        if zi.extra:
            print(f"      extra({len(zi.extra)}B): {hex(zi.extra)}")
        # 本地头对照
        try:
            lh = parse_local_header(raw, zi.header_offset)
            print(f"      local: ver={lh['ver']} flags=0x{lh['flags']:04x} method={lh['method']} "
                  f"crc={lh['crc']} csize={lh['csize']} usize={lh['usize']} "
                  f"extra({len(lh['extra'])}B): {hex(lh['extra'])}")
        except Exception as e:
            print("      local parse error:", e)
    zf.close()

def main():
    for name in sorted(os.listdir(DATA)):
        p = os.path.join(DATA, name)
        if name.lower().endswith(".zip"):
            inspect_zip(p)
        elif name.lower().endswith(".rar"):
            print("=" * 100)
            print("RAR:", name, f"({os.path.getsize(p)} bytes)")
            with open(p, "rb") as f:
                head = f.read(16)
            print("  head:", hex(head))

if __name__ == "__main__":
    main()
