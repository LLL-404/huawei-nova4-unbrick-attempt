try {
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class WM {
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c, string t);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  public static string Go(string title, int cmd) {
    IntPtr h = FindWindow(null, title);
    if (h == IntPtr.Zero) return "NOTFOUND";
    bool r = ShowWindow(h, cmd);
    SetForegroundWindow(h);
    return "hwnd=" + h.ToInt64() + " show=" + r + " cmd=" + cmd;
  }
}
"@
$out = [WM]::Go("MRT HW Flash Tool", 3)
} catch { $out = "ERR: " + $_.Exception.Message }
$c = New-Object Net.Sockets.TcpClient("10.0.2.2", 4599)
$s = $c.GetStream(); $b = [Text.Encoding]::UTF8.GetBytes($out); $s.Write($b, 0, $b.Length); $s.Close()