# -*- coding: utf-8 -*-
"""
ZipCrypto 口令爆破（传统 ZipCrypto, method 8/0 + flag 0x0001）。
12 字节加密头校验（与 CPython zipfile 同规则：data-descriptor 包用 DOS 时间高字节，否则 CRC 高字节），
命中后再用 zipfile 完整解包复核。
用法:
  python crack_zip.py --zip <zip> --wordlist <dict.txt> [--extra w1 w2 ...]
  python crack_zip.py --zip <zip> --gen-digits 7
只读原 zip；命中后解包到 --out 目录。
"""
import os, sys, struct, zipfile, io, argparse, hashlib, time, itertools, zlib

OUT = r"D:\G\github\实用工具\huawei-usb-com1\win7_vm\plan\k970unlock\unzip_970"

# IEEE 802.3 CRC32 表（原始、无最终异或）
def _gen_crc(n):
    c = n
    for _ in range(8):
        c = (c >> 1) ^ 0xEDB88320 if c & 1 else c >> 1
    return c
_TABLE = [_gen_crc(i) for i in range(256)]

def crc_byte(ch, crc):
    return (crc >> 8) ^ _TABLE[(crc ^ ch) & 0xFF]

def keys_from_pwd(pwd: bytes):
    k0, k1, k2 = 305419896, 591751049, 878082192
    for c in pwd:
        k0 = crc_byte(c, k0)
        k1 = (k1 + (k0 & 0xFF)) & 0xFFFFFFFF
        k1 = (k1 * 134775813 + 1) & 0xFFFFFFFF
        k2 = crc_byte(k1 >> 24, k2)
    return k0, k1, k2

def header_byte11(pwd: bytes, header: bytes):
    """解密 12 字节头，返回末字节（解密后）。"""
    k0, k1, k2 = keys_from_pwd(pwd)
    b11 = 0
    for i, c in enumerate(header):
        t = (k2 | 2)
        b = c ^ (((t * (t ^ 1)) >> 8) & 255)
        k0 = crc_byte(b, k0)
        k1 = (k1 + (k0 & 0xFF)) & 0xFFFFFFFF
        k1 = (k1 * 134775813 + 1) & 0xFFFFFFFF
        k2 = crc_byte(k1 >> 24, k2)
        if i == 11:
            b11 = b
    return b11

def check_ok(zi, pwd: bytes, header: bytes) -> bool:
    b11 = header_byte11(pwd, header)
    if zi.flag_bits & 0x8:  # data descriptor
        want = (zi._raw_time >> 8) & 0xFF
    else:
        want = (zi.CRC >> 24) & 0xFF
    return b11 == want

def load_zip(path):
    raw = open(path, "rb").read()
    zf = zipfile.ZipFile(io.BytesIO(raw))
    infos = zf.infolist()
    zi = sorted(infos, key=lambda i: i.compress_size)[0]
    off = zi.header_offset
    sig, ver, flags, method, mt, md, crc, cs, us, fnlen, exlen = \
        struct.unpack_from("<IHHHHHIIIHH", raw, off)
    data_off = off + 30 + fnlen + exlen
    header = raw[data_off:data_off+12]
    return zf, infos, zi, header, raw

def try_password(zf, infos, pwd: bytes):
    for zi in infos:
        if not (zi.flag_bits & 1):
            continue
        try:
            with zf.open(zi, pwd=pwd) as f:
                while f.read(65536):
                    pass
            return True
        except (zipfile.BadZipFile, RuntimeError, OSError, zlib.error, EOFError):
            return False
    return True

def sha1_bytes(b):
    return hashlib.sha1(b).hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--wordlist")
    ap.add_argument("--extra", nargs="*", default=[])
    ap.add_argument("--gen-digits", type=int, default=0)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--report", default=os.path.join(OUT, "crack_report.txt"))
    args = ap.parse_args()

    zf, infos, zi, header, raw = load_zip(args.zip)
    dd = bool(zi.flag_bits & 0x8)
    print(f"目标: {os.path.basename(args.zip)}  成员={len(infos)}  校验={zi.filename} "
          f"CRC=0x{zi.CRC:08x} raw_time=0x{zi._raw_time:04x} data_descriptor={dd} "
          f"header={header[:12].hex()}")

    def candidates():
        seen = set()
        builtin = [
            "123", "1234", "12345", "123456", "1234567", "12345678", "123456789",
            "1234567890", "000000", "111111", "888888", "666666", "88888888",
            "admin", "password", "123123", "112233", "123321", "5201314", "5211314",
            "abc123", "qwerty", "iloveyou", "a123456", "aa123456", "1qaz2wsx",
        ]
        for w in builtin + args.extra:
            if w not in seen:
                seen.add(w); yield w
        if args.wordlist and os.path.exists(args.wordlist):
            with open(args.wordlist, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    w = line.strip()
                    if w and w not in seen:
                        seen.add(w); yield w

    start = time.time(); n = 0; found = None
    for w in candidates():
        pwd = w.encode("utf-8", "replace"); n += 1
        if check_ok(zi, pwd, header) and try_password(zf, infos, pwd):
            found = w; break
        if n % 20000 == 0:
            el = time.time() - start
            print(f"  已试 {n}  速率 {n/el:.0f}/s  {el:.1f}s", flush=True)

    if not found and args.gen_digits:
        for L in range(1, args.gen_digits + 1):
            for tup in itertools.product("0123456789", repeat=L):
                w = "".join(tup); pwd = w.encode(); n += 1
                if check_ok(zi, pwd, header) and try_password(zf, infos, pwd):
                    found = w; break
                if n % 20000 == 0:
                    el = time.time() - start
                    print(f"  已试 {n}  速率 {n/el:.0f}/s", flush=True)
            if found: break

    el = time.time() - start
    print(f"\n完成: 试了 {n} 个候选, 用时 {el:.1f}s")
    if found:
        print(f"*** 密码命中: {found!r}")
        with open(os.path.join(OUT, "found_password.txt"), "w", encoding="utf-8") as f:
            f.write(f"zip={os.path.basename(args.zip)}\npassword={found}\n")
        os.makedirs(args.out, exist_ok=True)
        zf2 = zipfile.ZipFile(args.zip)
        zf2.extractall(args.out, pwd=found.encode())
        for i in zf2.infolist():
            if not i.is_dir():
                fp = os.path.join(args.out, i.filename)
                print(f"  解出 {i.filename}  {i.file_size}B  SHA1={sha1_bytes(open(fp,'rb').read())}")
    else:
        print("未命中。")
        with open(args.report, "a", encoding="utf-8") as f:
            f.write(f"{os.path.basename(args.zip)}: 试 {n} 候选, {el:.1f}s, 未命中\n")

if __name__ == "__main__":
    main()
