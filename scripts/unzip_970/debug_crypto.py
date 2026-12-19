# -*- coding: utf-8 -*-
import zipfile, io, struct, zlib, os

p = r"D:\G\github\实用工具\huawei-usb-com1\win7_vm\plan\k970unlock\unzip_970\test.zip"
raw = open(p, "rb").read()
zf = zipfile.ZipFile(io.BytesIO(raw))
zi = zf.infolist()[0]
off = zi.header_offset
sig, ver, flags, method, mt, md, crc, cs, us, fn, ex = struct.unpack_from("<IHHHHHIIIHH", raw, off)
doff = off + 30 + fn + ex
hdr = raw[doff:doff+12]

# CPython reference table CRC
def _gen_crc(n):
    c = n
    for _ in range(8):
        if c & 1:
            c = (c >> 1) ^ 0xEDB88320
        else:
            c >>= 1
    return c
table = [_gen_crc(i) for i in range(256)]
def t_crc32(ch, crc):
    return (crc >> 8) ^ table[(crc ^ ch) & 0xFF]

# reference keys (exact CPython)
k0, k1, k2 = 305419896, 591751049, 878082192
for c in b"test123":
    k0 = t_crc32(c, k0)
    k1 = (k1 + (k0 & 0xFF)) & 0xFFFFFFFF
    k1 = (k1 * 134775813 + 1) & 0xFFFFFFFF
    k2 = t_crc32(k1 >> 24, k2)
    print(f"ref  after {c}: k0={k0:08x} k1={k1:08x} k2={k2:08x}")

# zlib-based keys
z0, z1, z2 = 305419896, 591751049, 878082192
for c in b"test123":
    z0 = zlib.crc32(bytes([c]), z0)
    z1 = ((z1 + (z0 & 255)) * 134775813 + 1) & 0xFFFFFFFF
    z2 = zlib.crc32(bytes([z1 >> 24]), z2)
    print(f"zlib after {c}: z0={z0:08x} z1={z1:08x} z2={z2:08x}")

# test zlib incremental equivalence
print("zlib.crc32(b'a',0) =", hex(zlib.crc32(b"a", 0)), "table single =", hex(t_crc32(0x61, 0)))
# decrypt ref
out = bytearray()
for c in hdr:
    t = k2 | 2
    b = c ^ (((t * (t ^ 1)) >> 8) & 255)
    out.append(b)
    k0 = t_crc32(b, k0)
    k1 = (k1 + (k0 & 0xFF)) & 0xFFFFFFFF
    k1 = (k1 * 134775813 + 1) & 0xFFFFFFFF
    k2 = t_crc32(k1 >> 24, k2)
print("ref dec:", out.hex(), "byte11=", out[11])
zd = zipfile._ZipDecrypter(b"test123")
print("cpython:", zd(hdr).hex())
