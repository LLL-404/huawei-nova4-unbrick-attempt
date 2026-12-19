#!/usr/bin/env python3
"""Read-only analysis: reproduce Kirin-Tool CryptoUtil.DTL (.ktl) decryption."""
import base64, hashlib, re, sys, pathlib

ROOT = pathlib.Path(r"D:\G\github\实用工具\huawei-usb-com1\win7_vm\plan\k970unlock\loader_search\extracted\Kirin-Tool\Kirin-Tool-main")
CONST = ROOT / "Security" / "Constants.cs"

src = CONST.read_text(encoding="utf-8")
m = re.search(r'FBK\s*=\s*@"([^"]+)"', src)
fbk = m.group(1)

# 5 nested base64 layers, per CryptoUtil.cs
layer = fbk.encode()
for i in range(5):
    layer = base64.b64decode(layer)
pem = layer.decode("utf-8", errors="replace")
print("=== decoded PEM (first 400 chars) ===")
print(pem[:400])
print("...\nPEM head:", pem.strip().splitlines()[0])

# AES cipher name: 2 nested base64
c = "UVVWVEwwTkNReTlRUzBOVE4xQmhaR1JwYm1jPQ=="
for i in range(2):
    c = base64.b64decode(c)
print("=== AES cipher name ===", c.decode())

# save PEM for pycryptodome
(ROOT / "Security" / "_fbk_decoded.pem").write_text(pem, encoding="utf-8")
print("PEM saved.")
