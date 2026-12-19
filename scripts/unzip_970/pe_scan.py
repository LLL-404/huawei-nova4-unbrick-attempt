# -*- coding: utf-8 -*-
"""扫描 exe/dll 的 PE 节区、内嵌压缩包签名与资源段。只读。"""
import os, struct, json

PROG = r"D:\G\github\实用工具\huawei-usb-com1\tools\hunter2022\猎人华为单机破解版（一键启动增强版+扩展工具箱2022）\program"
OUT  = r"D:\G\github\实用工具\huawei-usb-com1\win7_vm\plan\k970unlock\unzip_970"
TARGETS = ["华为线刷.exe", "hw_flasher.exe", "cache.dll", "msic.dll"]

SIGS = {
    "ZIP": b"PK\x03\x04", "ZIP_EMPTY": b"PK\x05\x06",
    "7Z": b"7z\xbc\xaf\x27\x1c", "RAR": b"Rar!\x1a\x07",
    "MZ": b"MZ", "PYINSTALLER": b"MEI\x0c\x0b", "NSIS": b"\xed\xbe\xed\xbe",
}

def scan(path):
    buf = open(path, "rb").read()
    res = {"size": len(buf), "sections": [], "sigs": {}}
    try:
        peoff = struct.unpack_from("<I", buf, 0x3C)[0]
        nsec = struct.unpack_from("<H", buf, peoff+6)[0]
        optsz = struct.unpack_from("<H", buf, peoff+20)[0]
        sec = peoff + 24 + optsz
        for i in range(nsec):
            name = buf[sec:sec+8].rstrip(b"\0").decode("ascii", "replace")
            vsz, va, rawsz, rawptr = struct.unpack_from("<IIII", buf, sec+8)
            chars = struct.unpack_from("<I", buf, sec+36)[0]
            res["sections"].append(dict(name=name, vsz=vsz, va=hex(va), rawsz=rawsz,
                                        rawptr=hex(rawptr), chars=hex(chars)))
            sec += 40
    except Exception as e:
        res["pe_err"] = str(e)
    for k, sig in SIGS.items():
        idx = []
        start = 0
        while True:
            j = buf.find(sig, start)
            if j < 0: break
            idx.append(j)
            start = j + 1
            if len(idx) > 5: break
        if idx:
            res["sigs"][k] = [hex(x) for x in idx]
    return res

def main():
    out = {}
    for n in TARGETS:
        p = os.path.join(PROG, n)
        if os.path.exists(p):
            out[n] = scan(p)
    with open(os.path.join(OUT, "pe_scan.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
