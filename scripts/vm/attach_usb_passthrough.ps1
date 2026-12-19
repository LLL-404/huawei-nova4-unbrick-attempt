#requires -Version 5.1
<#
.SYNOPSIS
    为 Win7-Huawei 虚拟机添加华为 COM1.0 设备的 USB 直通过滤器（VID 12D1 / PID 3609）。

.DESCRIPTION
    - 假设 VirtualBox 已安装、Win7-Huawei 虚拟机已创建（见 create_win7_vm.ps1）。
    - 校验扩展包是否安装（EHCI/USB 2.0 直通需要 Extension Pack）。
    - 只读枚举主机侧在线的 VID_12D1 设备（VBoxManage list usbhost）。
    - 若该 VM 已有 12D1 过滤器则跳过；否则添加机器级过滤器：
        VBoxManage usbfilter add 0 --target Win7-Huawei --name "HUAWEI USB COM 1.0" `
          --active yes --vendorid 0x12d1 --productid 0x3609
    - 同时打印 GUI 手动勾选步骤与客户机内驱动核验方法。
    - 写日志到本目录 attach_usb_log.txt。

.NOTES
    用法：
        powershell -NoProfile -ExecutionPolicy Bypass -File .\attach_usb_passthrough.ps1
    注意：本脚本只加过滤器，不接管设备；实际勾选/接管在 VM 运行后通过 GUI 菜单完成。
#>

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

# ---------- 路径与常量 ----------
$PlanDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$LogFile  = Join-Path $PlanDir 'attach_usb_log.txt'

$VmName    = 'Win7-Huawei'
$VendorId  = '0x12d1'
$ProductId = '0x3609'
$FilterName = 'HUAWEI USB COM 1.0'

function Write-Log([string]$Message) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8
    Write-Host $line
}

Set-Content -LiteralPath $LogFile -Value "=== USB 直通过滤器日志 $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" -Encoding UTF8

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
    Write-Log '错误：未找到 VBoxManage.exe，请先安装 VirtualBox。'
    exit 1
}
Write-Log ("VBoxManage: $vboxManage")

# ---------- 校验虚拟机存在 ----------
$vmList = & $vboxManage list vms 2>&1 | Out-String
if (-not ($vmList -match [regex]::Escape("`"$VmName`""))) {
    Write-Log "错误：虚拟机 $VmName 不存在，请先运行 create_win7_vm.ps1。"
    exit 1
}

# ---------- 校验扩展包 ----------
$extList = & $vboxManage list extpacks 2>&1 | Out-String
if ($extList -notmatch 'Extension Pack') {
    Write-Log '警告：未检测到扩展包(Extension Pack)；USB 2.0(EHCI) 直通需要扩展包，请先安装。'
} else {
    Write-Log '扩展包已安装。'
}

# ---------- 主机侧在线设备（只读） ----------
Write-Log '== 主机侧 list usbhost（匹配 VID 12D1）=='
$usbHost = & $vboxManage list usbhost 2>&1 | Out-String
$hostBlocks = $usbHost -split "(?m)^UUID:" | Where-Object { $_ -match '12d1' }
if ($hostBlocks) {
    foreach ($b in $hostBlocks) { Write-Log $b.Trim() }
} else {
    Write-Log '当前主机侧未枚举到 VID_12D1 设备（手机可能未插好/未在下载状态）。过滤器仍可先添加，设备上线后自动匹配。'
}

# ---------- 检查已有过滤器 ----------
$info = & $vboxManage showvminfo $VmName --machinereadable 2>&1 | Out-String
$hasFilter = $false
foreach ($line in ($info -split "`r?`n")) {
    if ($line -match 'USBFilter' -and $line -match '12d1') { $hasFilter = $true }
}

if ($hasFilter) {
    Write-Log "该 VM 已存在 VID_12D1 过滤器，跳过添加。"
} else {
    Write-Log "== 添加 USB 过滤器：$FilterName ($VendorId / $ProductId) =="
    $out = & $vboxManage usbfilter add 0 --target $VmName --name $FilterName --active yes `
        --vendorid $VendorId --productid $ProductId 2>&1 | Out-String
    Write-Log $out
    Write-Log ("usbfilter add 退出码: $LASTEXITCODE")
}

# ---------- 复核 ----------
Write-Log '== showvminfo 中的 USB 过滤器 =='
$info2 = & $vboxManage showvminfo $VmName --machinereadable 2>&1 | Out-String
foreach ($line in ($info2 -split "`r?`n")) {
    if ($line -match 'USBFilter') { Write-Log $line }
}

# ---------- 手动步骤提示 ----------
Write-Log ''
Write-Log '===== 后续手动步骤（VM 开机后）====='
Write-Log '1. 启动 Win7-Huawei。'
Write-Log '2. GUI 菜单：设备(Devices) → USB(USB) → 勾选 "HUAWEI USB COM 1.0 (12D1:3609)"。'
Write-Log '   勾选后设备从主机释放进入客户机，主机设备管理器中该 COM 口消失属正常。'
Write-Log '3. 客户机设备管理器 → 端口(COM 和 LPT)：应出现 HUAWEI USB COM 1.0 (COMx)，无感叹号。'
Write-Log '4. 若客户机内未识别到设备：挂好驱动 ISO 后在管理员 cmd 执行：'
Write-Log '     pnputil /add-driver hw_usbvcom.inf /install'
Write-Log '5. 串口参数：115200 / 8 数据位 / 无校验 / 1 停止位。'
Write-Log '=== 完成 ==='
