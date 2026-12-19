$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$log  = Join-Path $root 'install_log.txt'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
"=== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" | Out-File -LiteralPath $log -Encoding utf8
function L($m){ $m | Out-File -LiteralPath $log -Encoding utf8 -Append }

L ("whoami: " + (whoami))
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
L ("isAdmin: $isAdmin")

$inf = Join-Path $root 'hw_usbvcom_driver\hw_usbvcom.inf'
L "== pnputil /add-driver `"$inf`" /install"
$out = & pnputil /add-driver $inf /install 2>&1 | Out-String
L $out
L ("pnputil exit: $LASTEXITCODE")

Start-Sleep -Seconds 3

L "== present VID_12D1 devices:"
L ((Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
      Where-Object { $_.InstanceId -match 'VID_12D1' } |
      Format-List Status,Class,FriendlyName,InstanceId,Problem | Out-String))

L "== present Ports class:"
L ((Get-PnpDevice -PresentOnly -Class Ports -ErrorAction SilentlyContinue |
      Format-Table Status,FriendlyName,InstanceId -AutoSize | Out-String -Width 200))

L "== driver store entries matching usbvcom:"
L ((& pnputil /enum-drivers 2>&1 | Out-String) -split "`r?`n" |
      Select-String -Pattern 'usbvcom' -SimpleMatch -Context 2,4 | Out-String)