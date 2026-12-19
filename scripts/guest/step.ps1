$ErrorActionPreference='Continue'
Add-Type -TypeDefinition @"
using System; using System.Runtime.InteropServices; using System.Text; using System.Collections.Generic;
public class Zui {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr p, EnumProc cb, IntPtr l);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder sb, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder sb, int n);
  [DllImport("user32.dll")] public static extern int GetDlgCtrlID(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll", EntryPoint="SendMessageW")] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode, EntryPoint="SendMessageW")] public static extern IntPtr SendMessageStr(IntPtr h, uint m, IntPtr w, StringBuilder l);
  [DllImport("user32.dll", EntryPoint="SendMessageW")] public static extern IntPtr SendMessageInt(IntPtr h, uint m, IntPtr w, IntPtr l);
  public static string Cls(IntPtr h){ var sb=new StringBuilder(256); GetClassName(h,sb,256); return sb.ToString(); }
  public static string Txt(IntPtr h){ var sb=new StringBuilder(512); GetWindowText(h,sb,512); return sb.ToString(); }
  public static List<IntPtr> Top(uint pid){ var r=new List<IntPtr>(); EnumWindows((h,l)=>{ uint p; GetWindowThreadProcessId(h,out p); if(p==pid) r.Add(h); return true; }, IntPtr.Zero); return r; }
  public static List<IntPtr> Kids(IntPtr parent){ var r=new List<IntPtr>(); EnumChildWindows(parent,(h,l)=>{ r.Add(h); return true; }, IntPtr.Zero); return r; }
  public static string ComboItems(IntPtr h){ int n=(int)SendMessage(h,0x0146,IntPtr.Zero,IntPtr.Zero); int sel=(int)SendMessage(h,0x0147,IntPtr.Zero,IntPtr.Zero); var sb=new StringBuilder(); sb.Append("count="+n+" sel="+sel+" :"); for(int i=0;i<n;i++){ var b=new StringBuilder(512); SendMessageStr(h,0x0148,(IntPtr)i,b); sb.Append(" ["+i+"] "+b.ToString()); } return sb.ToString(); }
}
"@
$r = @()
foreach ($h in [Zui]::Top(4108)) {
  $cls = [Zui]::Cls($h); $txt = [Zui]::Txt($h); $vis = [Zui]::IsWindowVisible($h)
  $r += ("TOP hwnd=$h cls=$cls vis=$vis txt=$txt")
  foreach ($c in [Zui]::Kids($h)) {
    $cc = [Zui]::Cls($c); $ct = [Zui]::Txt($c); $id = [Zui]::GetDlgCtrlID($c); $cv = [Zui]::IsWindowVisible($c)
    $extra = ''
    if ($cc -eq 'ComboBox') { try { $extra = ' | ' + [Zui]::ComboItems($c) } catch { $extra = ' | comboerr' } }
    $r += ("   child hwnd=$c id=$id cls=$cc vis=$cv txt=$ct$extra")
  }
}
$r -join "`n"