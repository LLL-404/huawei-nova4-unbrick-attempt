Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class GX2 {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr p, EnumProc cb, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder sb, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder sb, int n);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c, string t);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsWindowEnabled(IntPtr h);
  public struct RECT { public int L,T,R,B; }
  public static IntPtr ByTitle(string t) { return FindWindow(null, t); }
  public static string Dump(IntPtr h) {
    StringBuilder sb = new StringBuilder();
    EnumChildWindows(h, delegate(IntPtr c, IntPtr l) {
      StringBuilder t = new StringBuilder(512); GetWindowText(c, t, 512);
      StringBuilder cl = new StringBuilder(256); GetClassName(c, cl, 256);
      RECT r; GetWindowRect(c, out r);
      sb.AppendLine(c.ToInt64() + "|" + cl.ToString() + "|vis=" + IsWindowVisible(c) + "|en=" + IsWindowEnabled(c) + "|" + r.L + "," + r.T + "," + (r.R - r.L) + "x" + (r.B - r.T) + "|" + t.ToString());
      return true;
    }, IntPtr.Zero);
    return sb.ToString();
  }
}
"@
$h = [GX2]::ByTitle("MRT HW Flash Tool")
$r = New-Object GX2+RECT
[GX2]::GetWindowRect($h, [ref]$r) | Out-Null
$out = "HWND=" + $h.ToInt64() + " RECT=" + $r.L + "," + $r.T + " " + ($r.R - $r.L) + "x" + ($r.B - $r.T) + "`r`n" + [GX2]::Dump($h)
$c = New-Object Net.Sockets.TcpClient("10.0.2.2", 4599)
$s = $c.GetStream(); $b = [Text.Encoding]::UTF8.GetBytes($out); $s.Write($b, 0, $b.Length); $s.Close()
"dumped"