#requires -Version 5.1
<#
.SYNOPSIS
    用 Windows 自带 IMAPI2FS 把华为 VCom 驱动目录、猎人 2022 目录各打成一个 ISO，供虚拟机光驱挂载。

.DESCRIPTION
    产出（写到 ..\iso\）：
      huawei_driver.iso  —— 内容来自 ..\..\hw_usbvcom_driver\（inf/sys/cat）
      hunter2022.iso     —— 内容来自 ..\..\tools\hunter2022\猎人华为单机破解版（一键启动增强版+扩展工具箱2022）\
    文件系统启用 ISO9660 + Joliet，保留中文目录/文件名。
    不安装第三方软件，不依赖 Guest Additions。

.NOTES
    用法：
        powershell -NoProfile -ExecutionPolicy Bypass -File .\make_driver_iso.ps1
    备选方案（本脚本失败时）：在客户机装 Guest Additions 后用共享文件夹传目录；
    或用 7-Zip 打包后经光驱/U盘拷入。
    覆盖已有同名 ISO，不生成备份。
#>

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

# ---------- 路径 ----------
$PlanDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir  = Split-Path -Parent $PlanDir                 # win7_vm
$RepoDir  = Split-Path -Parent $RootDir                 # huawei-usb-com1
$IsoDir   = Join-Path $RootDir 'iso'

$DriverDir = Join-Path $RepoDir 'hw_usbvcom_driver'
$HunterDir = Join-Path $RepoDir 'tools\hunter2022\猎人华为单机破解版（一键启动增强版+扩展工具箱2022）'

$DriverIso = Join-Path $IsoDir 'huawei_driver.iso'
$HunterIso = Join-Path $IsoDir 'hunter2022.iso'

# ---------- COM 流写文件辅助类（unsafe，读取 IStream 分块落盘） ----------
if (-not ('ISOFile' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class ISOFile
{
    public static void Create(string Path, object Stream, int BlockSize, int TotalBlocks)
    {
        var i = (System.Runtime.InteropServices.ComTypes.IStream)Stream;
        var o = System.IO.File.OpenWrite(Path);
        byte[] buf = new byte[BlockSize];
        IntPtr pcb = Marshal.AllocHGlobal(4);
        while (TotalBlocks-- > 0)
        {
            i.Read(buf, BlockSize, pcb);
            int n = Marshal.ReadInt32(pcb);
            if (n > 0) o.Write(buf, 0, n);
        }
        Marshal.FreeHGlobal(pcb);
        o.Flush();
        o.Close();
    }
}
'@
}

function New-IsoImage {
    param(
        [Parameter(Mandatory=$true)][string]$SourceDir,
        [Parameter(Mandatory=$true)][string]$OutIso,
        [Parameter(Mandatory=$true)][string]$VolumeName
    )

    if (-not (Test-Path -LiteralPath $SourceDir)) {
        Write-Warning "源目录不存在，跳过：$SourceDir"
        return
    }

    # 覆盖已有 ISO，不备份
    if (Test-Path -LiteralPath $OutIso) { Remove-Item -LiteralPath $OutIso -Force }

    # IMAPI_MEDIA_TYPE：13 = DVDPLUSRW_DUALLAYER（容量足够装下驱动/工具目录）
    $image = New-Object -ComObject IMAPI2FS.MsftFileSystemImage -Property @{ VolumeName = $VolumeName }
    $image.ChooseImageDefaultsForMediaType(13)
    # FileSystemsToCreate：1=ISO9660，2=Joliet（Unicode 中文名），4=UDF；3=ISO9660+Joliet
    $image.FileSystemsToCreate = 1 -bor 2

    $image.Root.AddTree($SourceDir, $true)

    $result = $image.CreateResultImage()
    [ISOFile]::Create($OutIso, $result.ImageStream, $result.BlockSize, $result.TotalBlocks)

    $size = (Get-Item -LiteralPath $OutIso).Length
    Write-Host ("已生成 {0}  ({1:N0} 字节)" -f $OutIso, $size)
}

# ---------- 产出两个 ISO ----------
if (-not (Test-Path -LiteralPath $IsoDir)) {
    New-Item -ItemType Directory -Path $IsoDir -Force | Out-Null
}

Write-Host '== 打包驱动 ISO =='
New-IsoImage -SourceDir $DriverDir -OutIso $DriverIso -VolumeName 'HUAWEI_DRV'

Write-Host '== 打包猎人 2022 ISO =='
New-IsoImage -SourceDir $HunterDir -OutIso $HunterIso -VolumeName 'HUNTER2022'

Write-Host '完成。挂载方式见 WIN7_VM_PLAN.md 第 5.2 节。'
