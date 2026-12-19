# -*- coding: utf-8 -*-
"""提取 exe/dll 的 PE 类型与 ASCII/UTF-16 字符串，供检索密码与调用方式。只读。"""
import os, re, struct, sys, json

PROG = r"D:\G\github\实用工具\huawei-usb-com1\tools\hunter2022\猎人华为单机破解版（一键启动增强版+扩展工具箱2022）\program"
OUT  = r"D:\G\github\实用工具\huawei-usb-com1\win7_vm\plan\k970unlock\unzip_970"

TARGETS = ["华为线刷.exe", "hw_flasher.exe", "hw_tool_cn.exe", "cache.dll", "msic.dll", "zlibwapi.dll"]

def ascii_strings(buf, minlen=4):
    out = []
    cur = bytearray()
    start = 0
    for i, b in enumerate(buf):
        if 32 <= b < 127:
            if not cur:
                start = i
            cur.append(b)
        else:
            if len(cur) >= minlen:
                out.append((start, cur.decode("ascii")))
            cur = bytearray()
    if len(cur) >= minlen:
        out.append((start, cur.decode("ascii")))
    return out

def utf16_strings(buf, minlen=4):
    out = []
    cur = []
    start = 0
    i = 0
    n = len(buf)
    while i + 1 < n:
        lo, hi = buf[i], buf[i+1]
        if hi == 0 and 32 <= lo < 127:
            if not cur:
                start = i
            cur.append(chr(lo))
            i += 2
        else:
            if len(cur) >= minlen:
                out.append((start, "".join(cur)))
            cur = []
            i += 1
    if len(cur) >= minlen:
        out.append((start, "".join(cur)))
    return out

def pe_info(buf):
    info = {}
    try:
        if buf[:2] != b"MZ":
            return info
        peoff = struct.unpack_from("<I", buf, 0x3C)[0]
        if buf[peoff:peoff+4] != b"PE\0\0":
            return info
        machine = struct.unpack_from("<H", buf, peoff+4)[0]
        info["machine"] = hex(machine)
        opt = peoff + 24
        magic = struct.unpack_from("<H", buf, opt)[0]
        # COM descriptor directory entry index 14 in optional header
        if magic == 0x20b:  # PE32+
            dd = opt + 112
        else:
            dd = opt + 96
        com_rva, com_sz = struct.unpack_from("<II", buf, dd + 14*8)
        info["dotnet"] = com_rva != 0
        # packer signatures
        info["upx"] = b"UPX" in buf[:0x1000]
        info["pyinstaller"] = b"MEI\x0c\x0b" in buf or b"PyInstaller" in buf
        info["autoit"] = b"AU3!" in buf
        info["delphi"] = b"Borland" in buf or b"Delphi" in buf
    except Exception as e:
        info["err"] = str(e)
    return info

def main():
    summary = {}
    for name in TARGETS:
        p = os.path.join(PROG, name)
        if not os.path.exists(p):
            continue
        buf = open(p, "rb").read()
        info = pe_info(buf)
        a = ascii_strings(buf)
        u = utf16_strings(buf)
        with open(os.path.join(OUT, f"strings_{name}.txt"), "w", encoding="utf-8") as f:
            f.write("=== ASCII ===\n")
            for off, s in a:
                f.write(f"0x{off:08x} {s}\n")
            f.write("\n=== UTF16LE ===\n")
            for off, s in u:
                f.write(f"0x{off:08x} {s}\n")
        summary[name] = {"size": len(buf), "pe": info,
                         "ascii": len(a), "utf16": len(u)}
    with open(os.path.join(OUT, "pe_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
