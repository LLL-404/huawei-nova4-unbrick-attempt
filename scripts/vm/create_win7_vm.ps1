#requires -Version 5.1
<#
.SYNOPSIS
    用 VBoxManage 创建 Win7 x64 虚拟机 Win7-Huawei（4GB 内存 / 2 CPU / 40GB 动态 VDI / USB 2.0）。

.DESCRIPTION
    - 假设 VirtualBox 7 主程序已安装（见 install_vbox_elevated.ps1）。
    - 若同名虚拟机已注册：打印现有信息后退出，不覆盖、不重建。
    - 创建后固化参数：Windows7_64、4096MB、2 CPU、16MB 显存、ACPI/IOAPIC/HPET 开、
      音频关、NAT(E1000)、引导顺序 DVD→磁盘、USB 1.1+2.0 开、USB 3.0 关。
    - 建 40GB 动态 VDI 挂 SATA；IDE 挂 Win7 安装 ISO（ISO 缺失则挂空光驱并提示）。
    - 写日志到本目录 create_vm_log.txt。

.NOTES
    用法：
        powershell -NoProfile -ExecutionPolicy Bypass -File .\create_win7_vm.ps1
    路径约定见同目录 WIN7_VM_PLAN.md 第 4 节。
#>

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

# ---------- 路径 ----------
$PlanDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir  = Split-Path -Parent $PlanDir
$IsoDir   = Join-Path $RootDir 'iso'
$VmDir    = Join-Path $RootDir 'vms'
$OsIso    = Join-Path $IsoDir 'cn_windows_7_ultimate_with_sp1_x64_dvd_u_677408.iso'
$LogFile  = Join-Path $PlanDir 'create_vm_log.txt'

$VmName   = 'Win7-Huawei'
$VdiPath  = Join-Path (Join-Path $VmDir $VmName) "$VmName.vdi"

function Write-Log([string]$Message) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8
    Write-Host $line
}

Set-Content -LiteralPath $LogFile -Value "=== 创建 VM 日志 $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" -Encoding UTF8

# ---------- 定位 VBoxManage ----------
$vboxManageCandidates = @(
    (Join-Path $env:ProgramFiles 'Oracle\VirtualBox\VBoxManage.exe'),
    (Join-Path ${env:ProgramFiles(x86)} 'Oracle\VirtualBox\VBoxManage.exe')
)
$vboxManage = $vboxManageCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $vboxManage) {
    $cmd = Get-Command 'VBoxManage.exe' -ErrorAction SilentlyContinue
    if ($cmd) { $vboxManage = $cmd.Source }
}
if (-not $vboxManage) {
    Write-Log '错误：未找到 VBoxManage.exe，请先安装 VirtualBox（install_vbox_elevated.ps1）。'
    exit 1
}
Write-Log ("VBoxManage: $vboxManage")

# ---------- 是否已存在 ----------
$existing = & $vboxManage list vms 2>&1 | Out-String
if ($existing -match [regex]::Escape("`"$VmName`"")) {
    Write-Log "虚拟机 $VmName 已存在，不重复创建。现有信息："
    $info = & $vboxManage showvminfo $VmName 2>&1 | Out-String
    Write-Log $info
    exit 0
}

# ---------- 建虚拟机注册 ----------
Write-Log "== createvm：$VmName (Windows7_64)，basefolder=$VmDir =="
$out = & $vboxManage createvm --name $VmName --ostype Windows7_64 --register --basefolder $VmDir 2>&1 | Out-String
Write-Log $out
if ($LASTEXITCODE -ne 0) { Write-Log '错误：createvm 失败。'; exit 1 }

# ---------- 固化硬件参数 ----------
Write-Log '== modifyvm：内存/CPU/显存/电源/音频/网络/引导/USB =='
$modArgs = @(
    'modifyvm', $VmName,
    '--ostype', 'Windows7_64',
    '--memory', '4096',
    '--cpus', '2',
    '--vram', '16',
    '--acpi', 'on',
    '--ioapic', 'on',
    '--hpet', 'on',
    '--audio', 'none',
    '--nic1', 'nat',
    '--nic-type1', '82540EM',
    '--boot1', 'dvd',
    '--boot2', 'disk',
    '--boot3', 'none',
    '--boot4', 'none',
    '--usb', 'on',
    '--usb-ohci', 'on',
    '--usb-ehci', 'on',
    '--usb-xhci', 'off'
)
$out = & $vboxManage @modArgs 2>&1 | Out-String
Write-Log $out
if ($LASTEXITCODE -ne 0) { Write-Log '错误：modifyvm 失败。'; exit 1 }

# ---------- 建动态 VDI ----------
if (-not (Test-Path -LiteralPath (Split-Path -Parent $VdiPath))) {
    New-Item -ItemType Directory -Path (Split-Path -Parent $VdiPath) -Force | Out-Null
}
Write-Log "== createmedium：$VdiPath (40960MB, VDI, Standard 动态) =="
$out = & $vboxManage createmedium disk --filename $VdiPath --size 40960 --format VDI --variant Standard 2>&1 | Out-String
Write-Log $out
if ($LASTEXITCODE -ne 0) { Write-Log '错误：createmedium 失败。'; exit 1 }

# ---------- SATA 挂系统盘 ----------
Write-Log '== storagectl SATA (IntelAhci) 并挂 VDI =='
$out = & $vboxManage storagectl $VmName --name 'SATA' --add sata --controller IntelAhci 2>&1 | Out-String
Write-Log $out
$out = & $vboxManage storageattach $VmName --storagectl 'SATA' --port 0 --device 0 --type hdd --medium $VdiPath 2>&1 | Out-String
Write-Log $out
if ($LASTEXITCODE -ne 0) { Write-Log '错误：SATA 挂盘失败。'; exit 1 }

# ---------- IDE 挂系统 ISO ----------
Write-Log '== storagectl IDE 并挂安装光盘 =='
$out = & $vboxManage storagectl $VmName --name 'IDE' --add ide 2>&1 | Out-String
Write-Log $out

if (Test-Path -LiteralPath $OsIso) {
    $medium = $OsIso
    Write-Log "系统 ISO: $OsIso"
} else {
    $medium = 'emptydrive'
    Write-Log "警告：系统 ISO 不存在 $OsIso，先挂空光驱；ISO 就位后在设置-存储里手动挂载。"
}
$out = & $vboxManage storageattach $VmName --storagectl 'IDE' --port 0 --device 0 --type dvddrive --medium $medium 2>&1 | Out-String
Write-Log $out

# ---------- 结果核验 ----------
Write-Log '== showvminfo 摘要 =='
$info = & $vboxManage showvminfo $VmName 2>&1 | Out-String
Write-Log $info
Write-Log '=== 创建完成 ==='
