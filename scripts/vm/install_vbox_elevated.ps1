#requires -Version 5.1
<#
.SYNOPSIS
    静默安装 VirtualBox 7 主程序与扩展包（Extension Pack）。

.DESCRIPTION
    - 在 ..\vbox\ 目录按通配符查找 Oracle_VirtualBox-*-Win.exe（取版本号最高者）
      与 Oracle_VM_VirtualBox_Extension_Pack-*.vbox-extpack。
    - 非管理员运行时，自动用 Start-Process -Verb RunAs 提权重启本脚本（弹一次 UAC，
      需要用户在弹窗点「是」）；提权后的进程再执行安装。
    - 主程序走 NSIS 静默参数 /S；扩展包用 VBoxManage extpack install --replace 安装，
      许可证确认以管道输入 y 兜底。
    - 全程写日志到本目录 install_vbox_log.txt。

.NOTES
    前置条件：安装包与扩展包已放入 ..\vbox\（下载由人工完成，本脚本不下载任何文件）。
    用法（普通 PowerShell 窗口即可，脚本内部自提权）：
        powershell -NoProfile -ExecutionPolicy Bypass -File .\install_vbox_elevated.ps1
    若本机执行策略禁止运行脚本，必须带上面的 -ExecutionPolicy Bypass 参数。
    本脚本只在安装包就位后手动执行；方案准备阶段不会运行它。
#>

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

# ---------- 路径 ----------
$PlanDir   = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir   = Split-Path -Parent $PlanDir                 # win7_vm 目录
$VboxDir   = Join-Path $RootDir 'vbox'
$LogFile   = Join-Path $PlanDir 'install_vbox_log.txt'

function Write-Log([string]$Message) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8
    Write-Host $line
}

# ---------- 管理员检测与自提权 ----------
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "当前不是管理员，将弹出 UAC 提权窗口，请点击「是」。"
    $argList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$($MyInvocation.MyCommand.Path)`"")
    try {
        Start-Process -FilePath 'powershell.exe' -ArgumentList $argList -Verb RunAs
    } catch {
        Write-Host "提权被取消或失败：$($_.Exception.Message)"
        exit 1
    }
    exit 0
}

# ---------- 管理员视角：开始安装 ----------
Set-Content -LiteralPath $LogFile -Value "=== VirtualBox 静默安装日志 $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" -Encoding UTF8
Write-Log ("whoami: " + (whoami))
Write-Log "管理员权限: True"
Write-Log ("VBox 安装包目录: $VboxDir")

if (-not (Test-Path -LiteralPath $VboxDir)) {
    Write-Log "错误：目录不存在 $VboxDir"
    exit 1
}

# ---------- 查找主程序安装包（按版本号取最高） ----------
$installers = Get-ChildItem -LiteralPath $VboxDir -Filter '*VirtualBox-*-Win.exe' -ErrorAction SilentlyContinue | Where-Object { $_.Name -notmatch 'Extension_Pack' }
if (-not $installers) {
    Write-Log "错误：未在 $VboxDir 找到 VirtualBox-*-Win.exe，请先下载安装包。"
    exit 1
}

function Get-PackageVersion([System.IO.FileInfo]$File) {
    if ($File.Name -match '(\d+\.\d+\.\d+(?:\.\d+)?)') {
        $v = $Matches[1]
        try { return [version]$v } catch { return [version]'0.0.0' }
    }
    return [version]'0.0.0'
}

$installer = $installers | Sort-Object @{ Expression = { Get-PackageVersion $_ } } -Descending | Select-Object -First 1
Write-Log ("选中主程序安装包: " + $installer.FullName)

# ---------- 查找扩展包 ----------
$extPacks = Get-ChildItem -LiteralPath $VboxDir -Filter '*VirtualBox*Extension_Pack*.vbox-extpack' -ErrorAction SilentlyContinue
if (-not $extPacks) {
    Write-Log "警告：未找到扩展包 .vbox-extpack；USB 2.0(EHCI) 直通需要扩展包，请补齐后重跑本脚本。"
} else {
    $extPack = $extPacks | Sort-Object @{ Expression = { Get-PackageVersion $_ } } -Descending | Select-Object -First 1
    Write-Log ("选中扩展包: " + $extPack.FullName)
}

# ---------- 静默安装主程序 ----------
Write-Log "== 开始静默安装主程序（--silent --ignore-reboot），等待退出 =="
$proc = Start-Process -FilePath $installer.FullName -ArgumentList '--silent','--ignore-reboot' -Wait -PassThru
Write-Log ("主程序安装器退出码: " + $proc.ExitCode)

# ---------- 定位 VBoxManage ----------
$vboxManageCandidates = @(
    (Join-Path $env:ProgramFiles 'Oracle\VirtualBox\VBoxManage.exe'),
    (Join-Path ${env:ProgramFiles(x86)} 'Oracle\VirtualBox\VBoxManage.exe')
)
$vboxManage = $vboxManageCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1

if (-not $vboxManage) {
    # 退一步：在 PATH 里找
    $cmd = Get-Command 'VBoxManage.exe' -ErrorAction SilentlyContinue
    if ($cmd) { $vboxManage = $cmd.Source }
}

if (-not $vboxManage) {
    Write-Log "错误：安装结束后未找到 VBoxManage.exe，请确认主程序安装成功，必要时重启主机后重跑。"
    exit 1
}
Write-Log ("VBoxManage: $vboxManage")

# ---------- 安装扩展包 ----------
if ($extPack) {
    Write-Log "== 安装扩展包（--replace），许可证提示自动回答 y =="
    $extOut = 'y' | & $vboxManage extpack install --replace $extPack.FullName 2>&1 | Out-String
    Write-Log $extOut
    Write-Log ("extpack install 退出码: $LASTEXITCODE")
}

# ---------- 核验 ----------
Write-Log "== 版本与扩展包核验 =="
$verOut = & $vboxManage --version 2>&1 | Out-String
Write-Log ("VBox 版本: " + $verOut.Trim())
$extOut2 = & $vboxManage list extpacks 2>&1 | Out-String
Write-Log $extOut2

Write-Log "=== 安装流程结束 ==="
