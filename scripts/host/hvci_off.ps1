# 关闭 Windows 11「内存完整性 (HVCI)」，让 2014 年的 hw_usbvcom.sys 能加载
# 用法（管理员）：
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\hvci_off.ps1          # 只改注册表
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\hvci_off.ps1 -Reboot  # 改完立即重启
param([switch]$Reboot)
$ErrorActionPreference = 'Stop'
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) { throw '需要管理员权限运行' }

$k = 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity'
if (-not (Test-Path $k)) { New-Item -Path $k -Force | Out-Null }
Set-ItemProperty -Path $k -Name Enabled -Value 0 -Type DWord
$locked = (Get-ItemProperty -Path $k -ErrorAction SilentlyContinue).Locked
if ($null -ne $locked) { Set-ItemProperty -Path $k -Name Locked -Value 0 -Type DWord }
"HVCI reg: Enabled=$((Get-ItemProperty -Path $k).Enabled) Locked=$((Get-ItemProperty -Path $k -ErrorAction SilentlyContinue).Locked)"
"已写入，需要重启后生效（重启后 HVCI 停止，Windows 会重新尝试加载 HUAWEI USB COM 1.0 驱动）。"
if ($Reboot) { Restart-Computer -Force }