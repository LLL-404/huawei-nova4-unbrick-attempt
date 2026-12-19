$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$PlanDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent $PlanDir
$VboxDir = Join-Path $RootDir 'vbox'
$Log = Join-Path $PlanDir 'vbox_install_fix_log.txt'
function Log($m){ $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Add-Content -LiteralPath $Log -Value $line -Encoding UTF8; Write-Host $line }
"=== vbox install fix $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" | Set-Content -LiteralPath $Log -Encoding UTF8
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
Log "admin=$isAdmin"
if (-not $isAdmin) {
    Log 'not admin -> relaunch elevated'
    Start-Process powershell.exe -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',"`"$PSCommandPath`"") -Verb RunAs
    exit
}

# 1) close the stuck installer's error dialog (Parameter parsing error from /S)
$clickCode = @'
using System; using System.Text; using System.Runtime.InteropServices;
public class Clicker {
  public delegate bool EP(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EP p, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr p, EP e, IntPtr l);
  [DllImport("user32.dll",CharSet=CharSet.Unicode)] public static extern int GetWindowTextW(IntPtr h,StringBuilder s,int n);
  [DllImport("user32.dll",CharSet=CharSet.Unicode)] public static extern int GetClassNameW(IntPtr h,StringBuilder s,int n);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
  [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  public static string T(IntPtr h){var s=new StringBuilder(512);GetWindowTextW(h,s,512);return s.ToString();}
  public static string C(IntPtr h){var s=new StringBuilder(128);GetClassNameW(h,s,128);return s.ToString();}
  public static int ClickOk(uint pid){
    int n=0;
    EnumWindows((h,l)=>{uint p;GetWindowThreadProcessId(h,out p); if(p==pid){
       EnumChildWindows(h,(c,x)=>{ if(C(c).ToLower()=="button"){ var t=T(c); if(t=="确定"||t=="OK"||t=="&OK"){ SendMessage(c,0x00F5,IntPtr.Zero,IntPtr.Zero); n++; } } return true;}, IntPtr.Zero);
    } return true;}, IntPtr.Zero);
    return n; }
}
'@
Add-Type -TypeDefinition $clickCode -ErrorAction SilentlyContinue

$stuck = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like 'VirtualBox-*-Win' }
if ($stuck) {
    foreach ($p in $stuck) {
        Log "found stuck installer pid=$($p.Id)"
        $n = [Clicker]::ClickOk([uint32]$p.Id); Log "clicked $n OK button(s)"
        Start-Sleep -Milliseconds 1500
        if (Get-Process -Id $p.Id -ErrorAction SilentlyContinue) { Log 'still running -> kill'; Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
    }
    Start-Sleep -Seconds 2
} else { Log 'no stuck installer process' }

# 2) run silent install with the installer's own switches (--silent --ignore-reboot)
$installer = Get-ChildItem -LiteralPath $VboxDir -Filter '*VirtualBox-*-Win.exe' | Where-Object { $_.Name -notmatch 'Extension_Pack' } | Sort-Object Name -Descending | Select-Object -First 1
Log "installer=$($installer.FullName)"
$proc = Start-Process -FilePath $installer.FullName -ArgumentList '--silent','--ignore-reboot' -Wait -PassThru
Log "silent install exit=$($proc.ExitCode)"

$vboxManage = Join-Path $env:ProgramFiles 'Oracle\VirtualBox\VBoxManage.exe'
Log "VBoxManage exists=$(Test-Path -LiteralPath $vboxManage)"
if (Test-Path -LiteralPath $vboxManage) {
    Log ("version: " + ((& $vboxManage --version 2>&1 | Out-String).Trim()))
    $ext = Get-ChildItem -LiteralPath $VboxDir -Filter '*.vbox-extpack' | Select-Object -First 1
    if ($ext) {
        Log "extpack=$($ext.FullName)"
        $out = 'y' | & $vboxManage extpack install --replace $ext.FullName 2>&1 | Out-String
        Log "extpack out: $out"
        Log "extpack exit=$LASTEXITCODE"
    }
    Log ("extpacks: " + ((& $vboxManage list extpacks 2>&1 | Out-String).Trim()))
} else {
    Log 'ERROR: VBoxManage still missing'
}
Log '=== done ==='