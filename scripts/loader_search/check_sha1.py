#!/usr/bin/env python3
import hashlib, pathlib, xml.etree.ElementTree as ET

BASE = pathlib.Path(r"D:\G\github\实用工具\huawei-usb-com1\win7_vm\plan\k970unlock\loader_search\extracted\UHB\UnlockedHuaweiBootloader-main")
GOOD = {
    "xloader.img":  "9b02bbc87743b18b4ed8f151959f11b9bea9dc0f",
    "uce.img":      "3654556fbb158a55fd1a221bd161939757311362",
    "fastboot.img": "c2968fc1e4f002978d9fd91ff9bff6844049da75",
}
V2 = {
    "867f3cc2cdafb5321003d8e43eccfadd4f20556c",
    "65809664948aa6d9e6b86479f43ceb1775f3a6eb",
    "4f00d546b3263a0b12b0faaec1d77059062183e2",
}

def sha1(b): return hashlib.sha1(b).hexdigest()

for setdir in ("hisi970", "hisi970_V2"):
    d = BASE / setdir
    print(f"=== {setdir} ===")
    man = d / "manifest.xml"
    if man.exists():
        print("--- manifest.xml ---")
        print(man.read_text(encoding="utf-8", errors="replace").strip())
    for f in sorted(d.glob("*.img")):
        h = sha1(f.read_bytes())
        tag = ""
        if f.name in GOOD and GOOD[f.name] == h:
            tag = "  *** GOOD TARGET MATCH ***"
        elif h in V2:
            tag = "  [decoy V2 hash]"
        elif f.name in GOOD:
            tag = "  (GOOD hash mismatch)"
        print(f"  {f.name:14} {f.stat().st_size:9d}  {h}{tag}")
    print()
