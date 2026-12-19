try {
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class WM2 {
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c, string t);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  public static string Go(string title, int x, int y, int w, int hh) {
    IntPtr h = FindWindow(null, title);
    if (h == IntPtr.Zero) return "NOTFOUND";
    bool r = SetWindowPos(h, IntPtr.Zero, x, y, w, hh, 4);
    SetForegroundWindow(h);
    return "hwnd=" + h.ToInt64() + " setpos=" + r;
  }
}
"@
$out = [WM2]::Go("MRT HW Flash Tool", 0, 0, 1024, 740)
} catch { $out = "ERR: " + $_.Exception.Message }
$c = New-Object Net.Sockets.TcpClient("10.0.2.2", 4599)
$s = $c.GetStream(); $b = [Text.Encoding]::UTF8.GetBytes($out); $s.Write($b, 0, $b.Length); $s.Close()