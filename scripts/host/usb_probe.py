import os, sys, time
sys.path.insert(0, os.path.join(os.environ.get('TEMP', r'C:\Windows\Temp'), 'usb_tmp'))
import usb.core, usb.util, usb.backend.libusb1
import libusb_package

backend = usb.backend.libusb1.get_backend(find_library=libusb_package.find_library)
print("libusb backend:", backend, file=sys.stderr)

mode = sys.argv[1] if len(sys.argv) > 1 else "probe"

devs = list(usb.core.find(find_all=True, idVendor=0x12D1, idProduct=0x3609, backend=backend) or [])
print("found 12D1:3609 devices:", len(devs))
if not devs:
    sys.exit(0)
dev = devs[0]
print("bus=%s addr=%s speed=%s" % (dev.bus, dev.address, getattr(dev, 'speed', '?')))
try:
    print("manufacturer=%r product=%r serial=%r" % (
        usb.util.get_string(dev, dev.iManufacturer or 0) if dev.iManufacturer else None,
        usb.util.get_string(dev, dev.iProduct or 0) if dev.iProduct else None,
        usb.util.get_string(dev, dev.iSerialNumber or 0) if dev.iSerialNumber else None))
except Exception as e:
    print("string err:", e)

for cfg in dev:
    print("config %s: %s" % (cfg.bConfigurationValue, cfg))
    for intf in cfg:
        print("  interface %s alt %s class=%#x sub=%#x proto=%#x n_ep=%d" % (
            intf.bInterfaceNumber, intf.bAlternateSetting, intf.bInterfaceClass,
            intf.bInterfaceSubClass, intf.bInterfaceProtocol, intf.bNumEndpoints))
        for ep in intf:
            print("    ep %#04x attr=%#04x maxpkt=%d interval=%d" % (
                ep.bEndpointAddress, ep.bmAttributes, ep.wMaxPacketSize, ep.bInterval))

if mode == "probe":
    sys.exit(0)

# ---- raw frame test ----
FRAME = bytes.fromhex("FE00FF01000220000002200085CD")
print("frame(%d): %s" % (len(FRAME), FRAME.hex().upper()))

cfgs = list(dev)
cfg = cfgs[0]
try:
    dev.set_configuration(cfg.bConfigurationValue)
    print("set_configuration ok")
except Exception as e:
    print("set_configuration:", type(e).__name__, e)

intf = cfg[(0, 0)]
try:
    usb.util.claim_interface(dev, intf.bInterfaceNumber)
    print("claim_interface ok:", intf.bInterfaceNumber)
except Exception as e:
    print("claim:", type(e).__name__, e)

ep_out = ep_in = None
for ep in intf:
    if usb.util.endpoint_direction(ep.bEndpointAddress) == usb.util.ENDPOINT_OUT:
        ep_out = ep
    else:
        ep_in = ep
print("ep_out:", hex(ep_out.bEndpointAddress) if ep_out else None,
      "ep_in:", hex(ep_in.bEndpointAddress) if ep_in else None)

# clear any stale data
try:
    for _ in range(4):
        d = dev.read(ep_in.bEndpointAddress, 512, timeout=200)
        print("stale IN:", bytes(d).hex())
except Exception:
    pass

t0 = time.time()
try:
    n = dev.write(ep_out.bEndpointAddress, FRAME, timeout=2000)
    print("write returned", n, "in %.1f ms" % ((time.time() - t0) * 1000))
except Exception as e:
    print("write err:", type(e).__name__, e)

t1 = time.time()
try:
    data = dev.read(ep_in.bEndpointAddress, 512, timeout=3000)
    print("READ %d bytes in %.1f ms: %s" % (len(data), (time.time() - t1) * 1000, bytes(data).hex(' ').upper()))
except Exception as e:
    print("read err:", type(e).__name__, e)

try:
    usb.util.release_interface(dev, intf.bInterfaceNumber)
except Exception:
    pass