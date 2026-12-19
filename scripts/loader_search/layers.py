#!/usr/bin/env python3
import base64, re, pathlib
ROOT = pathlib.Path(r"D:\G\github\实用工具\huawei-usb-com1\win7_vm\plan\k970unlock\loader_search\extracted\Kirin-Tool\Kirin-Tool-main")
src = (ROOT / "Security" / "Constants.cs").read_text(encoding="utf-8")
fbk = re.search(r'FBK\s*=\s*@"([^"]+)"', src).group(1)
print("fbk len", len(fbk), "head", fbk[:40], "tail", fbk[-20:])
b = fbk.encode()
for i in range(6):
    try:
        b = base64.b64decode(b, validate=True)
        head = b[:60]
        printable = all(32 <= x < 127 or x in (10,13,9) for x in head)
        print(f"layer {i+1}: len={len(b)} printable={printable} head={head!r}")
    except Exception as e:
        print(f"layer {i+1}: ERR {e}")
        break
