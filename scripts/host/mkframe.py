import binascii
def calc_crc(data, crc=0):
    for ch in data:
        crc = ((crc << 8) | ch) ^ binascii.crc_hqx(bytes([(crc >> 8) & 0xFF]), 0)
    for _ in range(2):
        crc = ((crc << 8) | 0) ^ binascii.crc_hqx(bytes([(crc >> 8) & 0xFF]), 0)
    return crc & 0xFFFF
def head(addr, ln):
    frm = bytes([0xFE,0x00,0xFF,0x01]) + ln.to_bytes(4,'big') + addr.to_bytes(4,'big')
    return frm + calc_crc(frm).to_bytes(2,'big')
for (name,addr,ln) in [("xloader",0x22000,139264),("uce",0x60049000,None),("fastboot",0x16800000,None)]:
    if ln: print(name, head(addr,ln).hex(' ').upper())
# also a tiny test header: len=0x10 addr=0x22000
print("tiny", head(0x22000, 0x10).hex(' ').upper())
# also the known hisi-idt example: addr 0x100000 len 0x100
print("t1", head(0x100000, 0x100).hex(' ').upper())
