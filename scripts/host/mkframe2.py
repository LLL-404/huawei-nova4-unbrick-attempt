import binascii
def calc_crc(data, crc=0):
    for ch in data:
        crc = ((crc << 8) | ch) ^ binascii.crc_hqx(bytes([(crc >> 8) & 0xFF]), 0)
    for _ in range(2):
        crc = ((crc << 8) | 0) ^ binascii.crc_hqx(bytes([(crc >> 8) & 0xFF]), 0)
    return crc & 0xFFFF
sf = bytes([0xFE,0x00,0xFF,0x01,0x00,0x00,0x00,0x04,0x00,0x00,0x02,0x01])
f = sf + calc_crc(sf).to_bytes(2,'big')
print("startframe:", f.hex(' ').upper())
