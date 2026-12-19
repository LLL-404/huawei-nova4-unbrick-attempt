# 管理员模式：关闭内存完整性(HVCI)，写日志，延迟 25 秒重启，让用户/主控有机会先看日志
$ErrorActionPreference = 'Stop'
$log = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'hvci_off_log.txt'
function L($m){ $m | Out-File -LiteralPath $log -Encoding utf8 -Append }
"=== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" | Out-File -LiteralPath $log -Encoding utf8
L ("whoami: " + (whoami))
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
L ("isAdmin: $isAdmin")
if(-not $isAdmin){ throw 'not elevated' }

$k = 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity'
if (-not (Test-Path $k)) { New-Item -Path $k -Force | Out-Null }
$before = Get-ItemProperty -Path $k
L ("before: Enabled=$($before.Enabled) Locked=$($before.Locked) WasEnabledBy=$($before.WasEnabledBy)")
Set-ItemProperty -Path $k -Name Enabled -Value 0 -Type DWord
if ($null -ne $before.Locked) { Set-ItemProperty -Path $k -Name Locked -Value 0 -Type DWord }
$after = Get-ItemProperty -Path $k
L ("after : Enabled=$($after.Enabled) Locked=$($after.Locked)")

$dg = Get-CimInstance -ClassName Win32_DeviceGuard -Namespace 'root\Microsoft\Windows\DeviceGuard' -ErrorAction SilentlyContinue
if($dg){ L ("SecurityServicesRunning(before reboot)=" + ($dg.SecurityServicesRunning -join ',')) }

$t = Get-Date
L ("scheduling shutdown /r /t 25 /f at " + $t.ToString('HH:mm:ss'))
& "$env:WINDIR\System32\shutdown.exe" /r /t 25 /f
L ("shutdown.exe exit: $LASTEXITCODE")