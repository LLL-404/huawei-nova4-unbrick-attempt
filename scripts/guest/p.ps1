Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class GX {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr p, EnumProc cb, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder sb, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder sb, int n);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c, string t);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  public struct RECT { public int L,T,R,B; }
  public static IntPtr ByTitle(string t) { return FindWindow(null, t); }
  public static string Dump(IntPtr h) {
    StringBuilder sb = new StringBuilder();
    EnumChildWindows(h, delegate(IntPtr c, IntPtr l) {
      StringBuilder t = new StringBuilder(512); GetWindowText(c, t, 512);
      StringBuilder cl = new StringBuilder(256); GetClassName(c, cl, 256);
      RECT r; GetWindowRect(c, out r);
      sb.AppendLine(c.ToInt64() + "|" + cl.ToString() + "|vis=" + IsWindowVisible(c) + "|" + r.L + "," + r.T + "," + (r.R - r.L) + "x" + (r.B - r.T) + "|" + t.ToString());
      return true;
    }, IntPtr.Zero);
    return sb.ToString();
  }
}
"@
$h = [GX]::ByTitle("MRT HW Flash Tool")
$out = "HWND=" + $h.ToInt64() + "`r`n"
if ($h -ne [IntPtr]::Zero) {
  $r = New-Object GX+RECT
  [GX]::GetWindowRect($h, [ref]$r) | Out-Null
  $w = $r.R - $r.L; $ht = $r.B - $r.T
  $out += "RECT=" + $r.L + "," + $r.T + " " + $w + "x" + $ht + "`r`n" + [GX]::Dump($h)
  $bmp = New-Object System.Drawing.Bitmap $w, $ht
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $hdc = $g.GetHdc()
  $pw = [GX]::PrintWindow($h, $hdc, 0)
  $g.ReleaseHdc($hdc); $g.Dispose()
  $bmp.Save("C:\mrt_full.png", [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
  $out += "PrintWindow=" + $pw + " png=" + (Test-Path C:\mrt_full.png) + "`r`n"
  $b64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes("C:\mrt_full.png"))
  $c = New-Object Net.Sockets.TcpClient("10.0.2.2", 4599)
  $s = $c.GetStream(); $b = [Text.Encoding]::ASCII.GetBytes("PNGB64:" + $b64); $s.Write($b, 0, $b.Length); $s.Close()
}
$c = New-Object Net.Sockets.TcpClient("10.0.2.2", 4599)
$s = $c.GetStream(); $b = [Text.Encoding]::UTF8.GetBytes($out); $s.Write($b, 0, $b.Length); $s.Close()