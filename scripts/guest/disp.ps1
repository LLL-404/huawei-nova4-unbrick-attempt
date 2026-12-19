try {
Add-Type @"
using System;
using System.Runtime.InteropServices;
using System.Collections.Generic;
public class DISP {
  [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Ansi)]
  public struct DEVMODE {
    [MarshalAs(UnmanagedType.ByValTStr, SizeConst=32)] public string dmDeviceName;
    public short dmSpecVersion; public short dmDriverVersion; public short dmSize; public short dmDriverExtra;
    public int dmFields;
    public int dmPositionX; public int dmPositionY; public int dmDisplayOrientation; public int dmDisplayFixedOutput;
    public short dmColor; public short dmDuplex; public short dmYResolution; public short dmTTOption; public short dmCollate;
    [MarshalAs(UnmanagedType.ByValTStr, SizeConst=32)] public string dmFormName;
    public short dmLogPixels;
    public int dmBitsPerPel; public int dmPelsWidth; public int dmPelsHeight; public int dmDisplayFlags; public int dmDisplayFrequency;
    public int dmICMMethod; public int dmICMIntent; public int dmMediaType; public int dmDitherType; public int dmReserved1; public int dmReserved2; public int dmPanningWidth; public int dmPanningHeight;
  }
  [DllImport("user32.dll", CharSet=CharSet.Ansi)]
  public static extern bool EnumDisplaySettings(string dev, int num, ref DEVMODE dm);
  [DllImport("user32.dll", CharSet=CharSet.Ansi)]
  public static extern int ChangeDisplaySettings(ref DEVMODE dm, int flags);
  public static string Run() {
    System.Text.StringBuilder sb = new System.Text.StringBuilder();
    DEVMODE dm = new DEVMODE(); dm.dmSize = (short)Marshal.SizeOf(typeof(DEVMODE));
    bool want = false; int i = 0;
    DEVMODE cur = new DEVMODE(); cur.dmSize = dm.dmSize;
    EnumDisplaySettings(null, -1, ref cur);
    sb.AppendLine("CUR=" + cur.dmPelsWidth + "x" + cur.dmPelsHeight + " " + cur.dmBitsPerPel + "bpp");
    Dictionary<string, bool> seen = new Dictionary<string, bool>();
    while (EnumDisplaySettings(null, i, ref dm)) {
      string k = dm.dmPelsWidth + "x" + dm.dmPelsHeight + "x" + dm.dmBitsPerPel + "@" + dm.dmDisplayFrequency;
      if (!seen.ContainsKey(k)) { seen[k] = true; sb.Append(k + " "); }
      if (dm.dmPelsWidth == 1024 && dm.dmPelsHeight == 768 && dm.dmBitsPerPel == 32) want = true;
      i++;
    }
    sb.AppendLine(); sb.AppendLine("modes=" + i + " have1024x768x32=" + want);
    if (want) {
      DEVMODE t = new DEVMODE(); t.dmSize = (short)Marshal.SizeOf(typeof(DEVMODE));
      bool found = false;
      for (int j = 0; EnumDisplaySettings(null, j, ref t); j++) {
        if (t.dmPelsWidth == 1024 && t.dmPelsHeight == 768 && t.dmBitsPerPel == 32) { found = true; break; }
      }
      if (found) { int rc = ChangeDisplaySettings(ref t, 0); sb.AppendLine("CHANGE_RC=" + rc); }
    }
    return sb.ToString();
  }
}
"@
$out = [DISP]::Run()
} catch { $out = "ERR: " + $_.Exception.Message + " | " + $_.Exception.InnerException }
$c = New-Object Net.Sockets.TcpClient("10.0.2.2", 4599)
$s = $c.GetStream(); $b = [Text.Encoding]::UTF8.GetBytes($out); $s.Write($b, 0, $b.Length); $s.Close()