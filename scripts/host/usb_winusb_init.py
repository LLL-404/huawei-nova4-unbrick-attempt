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
winusb.WinUsb_ResetPipe.restype = wt.BOOL
winusb.WinUsb_ResetPipe.argtypes = [ctypes.c_void_p, ctypes.c_ubyte]
winusb.WinUsb_SetPipePolicy.restype = wt.BOOL
winusb.WinUsb_SetPipePolicy.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, wt.ULONG, wt.ULONG, ctypes.c_void_p]

PIPE_TRANSFER_TIMEOUT = 0x03
GUID = "{5C580B2C-A469-4BD1-9671-8C8B644F17F4}"
path = "\\\\?\\USB#VID_12D1&PID_3609#5&26db06cc&0&13#" + GUID

h = k32.CreateFileW(path, GENERIC_READ | GENERIC_WRITE, 3, None, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL | FILE_FLAG_OVERLAPPED, None)
print("CreateFile -> %s" % ("OK" if h != INVALID_HANDLE_VALUE else "FAIL"))
if h == INVALID_HANDLE_VALUE:
    sys.exit(2)
ih = ctypes.c_void_p()
ok = winusb.WinUsb_Initialize(h, ctypes.byref(ih))
print("WinUsb_Initialize ok=%s" % ok)
if not ok:
    sys.exit(3)

ev = k32.CreateEventW(None, True, False, None)
rbuf = ctypes.create_string_buffer(512)


def do_io(fn, *args, **kw):
    """run an overlapped WinUSB call; returns (ok, n, ms)"""
    n = wt.ULONG(0)
    ov = OVERLAPPED(); ov.hEvent = ev
    k32.ResetEvent(ev)
    t0 = time.time()
    r = fn(*args[:-1], ctypes.byref(n), ctypes.byref(ov)) if False else None
    return None


def ctrl(rt, rq, val, idx, data=b""):
    pkt = WINUSB_SETUP_PACKET(rt, rq, val, idx, len(data))
    buf = ctypes.create_string_buffer(data, max(len(data), 1)) if data else None
    n = wt.ULONG(0)
    ov = OVERLAPPED(); ov.hEvent = ev
    k32.ResetEvent(ev)
    t0 = time.time()
    r = winusb.WinUsb_ControlTransfer(ih, pkt, buf, len(data), ctypes.byref(n), ctypes.byref(ov))
    err = ctypes.get_last_error()
    if not r and err == ERROR_IO_PENDING:
        w = k32.WaitForSingleObject(ev, 1000)
        if w == 0:
            gr = k32.GetOverlappedResult(h, ctypes.byref(ov), ctypes.byref(n), False)
            print("ctrl %02x/%02x v=%04x i=%04x len=%d -> done ok=%s err=%d n=%d %.0fms" % (rt, rq, val, idx, len(data), gr, ctypes.get_last_error(), n.value, (time.time()-t0)*1000))
            return bool(gr)
        print("ctrl %02x/%02x v=%04x i=%04x len=%d -> TIMEOUT w=%d" % (rt, rq, val, idx, len(data), w))
        return False
    print("ctrl %02x/%02x v=%04x i=%04x len=%d -> r=%s err=%d n=%d %.0fms" % (rt, rq, val, idx, len(data), r, err, n.value, (time.time()-t0)*1000))
    return bool(r)


def pipe_write(data, ms=3000):
    wbuf = ctypes.create_string_buffer(data, len(data))
    n = wt.ULONG(0); ov = OVERLAPPED(); ov.hEvent = ev; k32.ResetEvent(ev)
    t0 = time.time()
    r = winusb.WinUsb_WritePipe(ih, 0x01, wbuf, len(data), ctypes.byref(n), ctypes.byref(ov))
    err = ctypes.get_last_error()
    if not r and err == ERROR_IO_PENDING:
        w = k32.WaitForSingleObject(ev, ms)
        if w != 0:
            print("WRITE pending -> TIMEOUT (%d ms)" % ms); return None
        k32.GetOverlappedResult(h, ctypes.byref(ov), ctypes.byref(n), False)
    print("WRITE ok=%s n=%d in %.1f ms" % (r or w == 0, n.value, (time.time()-t0)*1000))
    return n.value


def pipe_read(ms=3000):
    ov = OVERLAPPED(); ov.hEvent = ev; k32.ResetEvent(ev)
    n = wt.ULONG(0); t0 = time.time()
    r = winusb.WinUsb_ReadPipe(ih, 0x81, rbuf, 512, ctypes.byref(n), ctypes.byref(ov))
    err = ctypes.get_last_error()
    if not r and err == ERROR_IO_PENDING:
        w = k32.WaitForSingleObject(ev, ms)
        if w != 0:
            print("READ pending -> TIMEOUT (%d ms)" % ms); return None
        k32.GetOverlappedResult(h, ctypes.byref(ov), ctypes.byref(n), False)
    print("READ ok n=%d in %.1f ms: %s" % (n.value, (time.time()-t0)*1000, rbuf.raw[:n.value].hex(' ').upper()))
    return rbuf.raw[:n.value]


# ---------- sequence ----------
print("=== init: standard CDC-style requests ===")
ctrl(0x21, 0x22, 0x0003, 0, b"")          # SET_CONTROL_LINE_STATE DTR|RTS
ctrl(0x21, 0x20, 0x0000, 0, bytes([0x00, 0xC2, 0x01, 0x00, 0x00, 0x00, 0x08]))  # SET_LINE_CODING 115200 8N1
ctrl(0x21, 0x22, 0x0003, 0, b"")          # again

print("ResetPipe 0x01:", winusb.WinUsb_ResetPipe(ih, 0x01), "err", ctypes.get_last_error())
print("ResetPipe 0x81:", winusb.WinUsb_ResetPipe(ih, 0x81), "err", ctypes.get_last_error())
pipe_read(200)
FRAME = bytes.fromhex("FE00FF01000220000002200085CD")
print("send frame:", FRAME.hex().upper())
pipe_write(FRAME, 3000)
pipe_read(3000)

winusb.WinUsb_Free(ih)
k32.CloseHandle(h)
