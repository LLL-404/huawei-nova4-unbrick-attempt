import ctypes, ctypes.wintypes as wt, sys, time

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
winusb = ctypes.WinDLL("winusb", use_last_error=True)

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
FILE_ATTRIBUTE_NORMAL = 0x80
FILE_FLAG_OVERLAPPED = 0x40000000
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
ERROR_IO_PENDING = 997
ULONG_PTR = ctypes.c_size_t


class OVERLAPPED(ctypes.Structure):
    _fields_ = [("Internal", ULONG_PTR), ("InternalHigh", ULONG_PTR),
                ("Offset", wt.DWORD), ("OffsetHigh", wt.DWORD), ("hEvent", wt.HANDLE)]


class WINUSB_SETUP_PACKET(ctypes.Structure):
    _fields_ = [("RequestType", ctypes.c_ubyte), ("Request", ctypes.c_ubyte),
                ("Value", wt.USHORT), ("Index", wt.USHORT), ("Length", wt.USHORT)]


k32.CreateFileW.restype = wt.HANDLE
k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
k32.CreateEventW.restype = wt.HANDLE
k32.CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
k32.WaitForSingleObject.restype = wt.DWORD
k32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
k32.GetOverlappedResult.restype = wt.BOOL
k32.GetOverlappedResult.argtypes = [wt.HANDLE, ctypes.POINTER(OVERLAPPED), ctypes.POINTER(wt.DWORD), wt.BOOL]
k32.ResetEvent.argtypes = [wt.HANDLE]
k32.CloseHandle.argtypes = [wt.HANDLE]

winusb.WinUsb_Initialize.restype = wt.BOOL
winusb.WinUsb_Initialize.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
winusb.WinUsb_Free.restype = wt.BOOL
winusb.WinUsb_Free.argtypes = [ctypes.c_void_p]
winusb.WinUsb_WritePipe.restype = wt.BOOL
winusb.WinUsb_WritePipe.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, ctypes.c_char_p, wt.ULONG, ctypes.POINTER(wt.ULONG), ctypes.POINTER(OVERLAPPED)]
winusb.WinUsb_ReadPipe.restype = wt.BOOL
winusb.WinUsb_ReadPipe.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, ctypes.c_void_p, wt.ULONG, ctypes.POINTER(wt.ULONG), ctypes.POINTER(OVERLAPPED)]
winusb.WinUsb_ControlTransfer.restype = wt.BOOL
winusb.WinUsb_ControlTransfer.argtypes = [ctypes.c_void_p, WINUSB_SETUP_PACKET, ctypes.c_void_p, wt.ULONG, ctypes.POINTER(wt.ULONG), ctypes.POINTER(OVERLAPPED)]
winusb.WinUsb_SetPipePolicy.restype = wt.BOOL
winusb.WinUsb_SetPipePolicy.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, wt.ULONG, wt.ULONG, ctypes.c_void_p]
winusb.WinUsb_QueryInterfaceSettings.restype = wt.BOOL


class USB_INTERFACE_DESCRIPTOR(ctypes.Structure):
    _fields_ = [("bLength", ctypes.c_ubyte), ("bDescriptorType", ctypes.c_ubyte),
                ("bInterfaceNumber", ctypes.c_ubyte), ("bAlternateSetting", ctypes.c_ubyte),
                ("bNumEndpoints", ctypes.c_ubyte), ("bInterfaceClass", ctypes.c_ubyte),
                ("bInterfaceSubClass", ctypes.c_ubyte), ("bInterfaceProtocol", ctypes.c_ubyte),
                ("iInterface", ctypes.c_ubyte)]


winusb.WinUsb_QueryInterfaceSettings.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, ctypes.POINTER(USB_INTERFACE_DESCRIPTOR)]

GUID = "{5C580B2C-A469-4BD1-9671-8C8B644F17F4}"
path = "\\\\?\\USB#VID_12D1&PID_3609#5&26db06cc&0&13#" + GUID

h = k32.CreateFileW(path, GENERIC_READ | GENERIC_WRITE, 3, None, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL | FILE_FLAG_OVERLAPPED, None)
print("CreateFile -> %s (err %d)" % ("OK" if h != INVALID_HANDLE_VALUE else "FAIL", ctypes.get_last_error()))
if h == INVALID_HANDLE_VALUE:
    sys.exit(2)
ih = ctypes.c_void_p()
ok = winusb.WinUsb_Initialize(h, ctypes.byref(ih))
print("WinUsb_Initialize ok=%s" % ok)
if not ok:
    sys.exit(3)

ifd = USB_INTERFACE_DESCRIPTOR()
okq = winusb.WinUsb_QueryInterfaceSettings(ih, 0, ctypes.byref(ifd))
print("iface0: ok=%s numEndpoints=%d class=%#x subclass=%#x proto=%#x" % (
    okq, ifd.bNumEndpoints, ifd.bInterfaceClass, ifd.bInterfaceSubClass, ifd.bInterfaceProtocol))
IFNUM = ifd.bInterfaceNumber

ev = k32.CreateEventW(None, True, False, None)


def ctrl(rt, rq, val, idx, length, direction_in=True, timeout_ms=2000):
    """returns (status, nbytes, data_hex). status: 'ok' | 'stall' | 'timeout' | 'err<code>'"""
    buf = ctypes.create_string_buffer(max(length, 1))
    pkt = WINUSB_SETUP_PACKET(rt, rq, val, idx, length)
    n = wt.ULONG(0)
    ov = OVERLAPPED(); ov.hEvent = ev
    k32.ResetEvent(ev)
    t0 = time.time()
    r = winusb.WinUsb_ControlTransfer(ih, pkt, buf, length, ctypes.byref(n), ctypes.byref(ov))
    err = ctypes.get_last_error()
    if not r:
        if err == ERROR_IO_PENDING:
            w = k32.WaitForSingleObject(ev, timeout_ms)
            if w != 0:
                return ("timeout", 0, "")
            gr = k32.GetOverlappedResult(h, ctypes.byref(ov), ctypes.byref(n), False)
            if not gr:
                e2 = ctypes.get_last_error()
                return ("err%d" % e2, n.value, "")
        else:
            return ("err%d" % err, 0, "")
    return ("ok", n.value, buf.raw[:n.value].hex(' ').upper())


print("\n== probe 1: 0xC0 / 0xFE  wValue=0 wIndex=0 wLength=4 ==")
st, n, data = ctrl(0xC0, 0xFE, 0, 0, 4, True)
print(" -> %s  n=%d  data=[%s]" % (st, n, data))
print("    expected 42 54 53 54 (BTST) -> match=%s" % (data == "42 54 53 54"))

print("\n== probe 2: 0xC0 / 0x81  wValue=1 wIndex=%d wLength=1 ==" % IFNUM)
st2, n2, data2 = ctrl(0xC0, 0x81, 1, IFNUM, 1, True)
print(" -> %s  n=%d  data=[%s]" % (st2, n2, data2))
print("    expected 01 -> match=%s" % (data2 == "01"))

if st == "ok" or st2 == "ok":
    print("\n== at least one probe answered -> send HEAD frame via bulk OUT 0x01 ==")
    # optional IN-side policies that were suggested in analysis (safe, IN only)
    for pname, pval in [("ALLOW_PARTIAL_READS(0x05)", 1), ("IGNORE_SHORT_PACKETS(0x04)", 1), ("AUTO_CLEAR_STALL(0x02)", 1)]:
        v = wt.BOOL(pval)
        r = winusb.WinUsb_SetPipePolicy(ih, 0x81, int(pname.split("0x")[1].split(")")[0], 16), 1, ctypes.byref(v))
        print("   policy IN %s -> %s" % (pname, r))

    FRAME = bytes.fromhex("FE00FF01000220000002200085CD")
    wbuf = ctypes.create_string_buffer(FRAME, len(FRAME))
    nw = wt.ULONG(0); ov = OVERLAPPED(); ov.hEvent = ev; k32.ResetEvent(ev)
    t0 = time.time()
    r = winusb.WinUsb_WritePipe(ih, 0x01, wbuf, len(FRAME), ctypes.byref(nw), ctypes.byref(ov))
    err = ctypes.get_last_error()
    wr_ok = bool(r)
    if not r and err == ERROR_IO_PENDING:
        w = k32.WaitForSingleObject(ev, 3000)
        print("   WRITE pending, wait=%s after %.0f ms" % (w, (time.time() - t0) * 1000))
        if w == 0:
            k32.GetOverlappedResult(h, ctypes.byref(ov), ctypes.byref(nw), False)
            wr_ok = True
    print("   WRITE %s written=%d" % ("ok" if wr_ok else "timeout/fail(err %d)" % err, nw.value))

    rbuf = ctypes.create_string_buffer(512)
    n2b = wt.ULONG(0); ov2 = OVERLAPPED(); ov2.hEvent = ev; k32.ResetEvent(ev)
    t0 = time.time()
    r = winusb.WinUsb_ReadPipe(ih, 0x81, rbuf, 512, ctypes.byref(n2b), ctypes.byref(ov2))
    err = ctypes.get_last_error()
    if not r and err == ERROR_IO_PENDING:
        w = k32.WaitForSingleObject(ev, 3000)
        if w != 0:
            print("   READ timeout after %.0f ms" % ((time.time() - t0) * 1000))
        else:
            k32.GetOverlappedResult(h, ctypes.byref(ov2), ctypes.byref(n2b), False)
            print("   READ n=%d data=%s" % (n2b.value, rbuf.raw[:n2b.value].hex(' ').upper()))
    elif r:
        print("   READ n=%d data=%s" % (n2b.value, rbuf.raw[:n2b.value].hex(' ').upper()))
    else:
        print("   READ err %d" % err)

winusb.WinUsb_Free(ih)
k32.CloseHandle(h)