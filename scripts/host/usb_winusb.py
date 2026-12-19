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

k32.CreateFileW.restype = wt.HANDLE
k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
k32.CloseHandle.argtypes = [wt.HANDLE]
k32.CreateEventW.restype = wt.HANDLE
k32.CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
k32.WaitForSingleObject.restype = wt.DWORD
k32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
k32.GetOverlappedResult.restype = wt.BOOL
k32.GetOverlappedResult.argtypes = [wt.HANDLE, ctypes.POINTER(OVERLAPPED), ctypes.POINTER(wt.DWORD), wt.BOOL]

winusb.WinUsb_Initialize.restype = wt.BOOL
winusb.WinUsb_Initialize.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
winusb.WinUsb_Free.restype = wt.BOOL
winusb.WinUsb_Free.argtypes = [ctypes.c_void_p]
winusb.WinUsb_WritePipe.restype = wt.BOOL
winusb.WinUsb_WritePipe.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, ctypes.c_char_p, wt.ULONG, ctypes.POINTER(wt.ULONG), ctypes.POINTER(OVERLAPPED)]
winusb.WinUsb_ReadPipe.restype = wt.BOOL
winusb.WinUsb_ReadPipe.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, ctypes.c_void_p, wt.ULONG, ctypes.POINTER(wt.ULONG), ctypes.POINTER(OVERLAPPED)]
winusb.WinUsb_SetPipePolicy.restype = wt.BOOL
winusb.WinUsb_SetPipePolicy.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, wt.ULONG, wt.ULONG, ctypes.c_void_p]

PIPE_TRANSFER_TIMEOUT = 0x03

GUID = "{5C580B2C-A469-4BD1-9671-8C8B644F17F4}"
path = "\\\\?\\USB#VID_12D1&PID_3609#5&26db06cc&0&13#" + GUID
mode = sys.argv[1] if len(sys.argv) > 1 else "send"

h = k32.CreateFileW(path, GENERIC_READ | GENERIC_WRITE, 3, None, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL | FILE_FLAG_OVERLAPPED, None)
print("CreateFile -> %s (err %d)" % ("OK" if h != INVALID_HANDLE_VALUE else "FAIL", ctypes.get_last_error()))
if h == INVALID_HANDLE_VALUE:
    sys.exit(2)

ih = ctypes.c_void_p()
ok = winusb.WinUsb_Initialize(h, ctypes.byref(ih))
print("WinUsb_Initialize ok=%s err=%d" % (ok, ctypes.get_last_error()))
if not ok:
    sys.exit(3)


def wait_io(ok, err, ov, n, ms):
    t0 = time.time()
    if ok:
        return True, err, n.value, (time.time() - t0) * 1000
    if err != ERROR_IO_PENDING:
        return False, err, 0, (time.time() - t0) * 1000
    w = k32.WaitForSingleObject(ov.hEvent, ms)
    if w != 0:
        return False, -w, 0, (time.time() - t0) * 1000
    k32.GetOverlappedResult(h, ctypes.byref(ov), ctypes.byref(n), False)
    return True, 0, n.value, (time.time() - t0) * 1000


if mode == "probe":
    print("probe only, no I/O")
    winusb.WinUsb_Free(ih); k32.CloseHandle(h); sys.exit(0)

# timeouts
to = wt.ULONG(3000)
print("policy IN:", winusb.WinUsb_SetPipePolicy(ih, 0x81, PIPE_TRANSFER_TIMEOUT, 4, ctypes.byref(to)), "err", ctypes.get_last_error())
to2 = wt.ULONG(3000)
print("policy OUT:", winusb.WinUsb_SetPipePolicy(ih, 0x01, PIPE_TRANSFER_TIMEOUT, 4, ctypes.byref(to2)), "err", ctypes.get_last_error())

ev_in = k32.CreateEventW(None, True, False, None)
ev_out = k32.CreateEventW(None, True, False, None)

rbuf = ctypes.create_string_buffer(512)
ov = OVERLAPPED(); ov.hEvent = ev_in
n = wt.ULONG(0)
ok = winusb.WinUsb_ReadPipe(ih, 0x81, rbuf, 512, ctypes.byref(n), ctypes.byref(ov))
err = ctypes.get_last_error()
good, err2, cnt, ms = wait_io(ok, err, ov, n, 300)   # short stale-read timeout
print("stale read: ok=%s err=%d n=%d %.0fms" % (good, err2, cnt, ms))
if good and cnt:
    print("stale:", rbuf.raw[:cnt].hex(' ').upper())

FRAME = bytes.fromhex("FE00FF01000220000002200085CD")
print("frame(%d): %s" % (len(FRAME), FRAME.hex().upper()))
wbuf = ctypes.create_string_buffer(FRAME, len(FRAME))
ov2 = OVERLAPPED(); ov2.hEvent = ev_out
nw = wt.ULONG(0)
ok = winusb.WinUsb_WritePipe(ih, 0x01, wbuf, len(FRAME), ctypes.byref(nw), ctypes.byref(ov2))
err = ctypes.get_last_error()
good, err2, cnt, ms = wait_io(ok, err, ov2, nw, 3000)
print("WRITE ok=%s err=%d written=%d in %.1f ms" % (good, err2, cnt, ms))

ov3 = OVERLAPPED(); ov3.hEvent = ev_in
n2 = wt.ULONG(0)
ok = winusb.WinUsb_ReadPipe(ih, 0x81, rbuf, 512, ctypes.byref(n2), ctypes.byref(ov3))
err = ctypes.get_last_error()
good, err2, cnt, ms = wait_io(ok, err, ov3, n2, 3000)
print("READ ok=%s err=%d got=%d in %.1f ms" % (good, err2, cnt, ms))
if cnt:
    print("REPLY:", rbuf.raw[:cnt].hex(' ').upper())

winusb.WinUsb_Free(ih)
k32.CloseHandle(h)