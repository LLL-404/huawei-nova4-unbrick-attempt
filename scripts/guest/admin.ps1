$ErrorActionPreference = 'Continue'
function Send-Host([string]$msg) {
  try {
    $c = New-Object Net.Sockets.TcpClient('10.0.2.2', 4599)
    $s = $c.GetStream()
    $b = [Text.Encoding]::UTF8.GetBytes($msg)
    $s.Write($b, 0, $b.Length)
    $s.Close()
  } catch { }
}
try { Stop-Process -Id 3000 -Force -ErrorAction SilentlyContinue } catch { }
Send-Host "ADMIN_AGENT_STARTED pid=$PID"
$last = ''
while ($true) {
  try {
    $t = (New-Object Net.WebClient).DownloadString('http://10.0.2.2:4600/act.txt')
    if ($t -ne $last) {
      $last = $t
      $out = ''
      try {
        $out = Invoke-Expression $t 2>&1 | Out-String
      } catch {
        $out = 'ERR: ' + $_.Exception.Message + "`r`n" + $_.InvocationInfo.PositionMessage
      }
      Send-Host ("[ACT_OUT]`r`n" + $out)
    }
  } catch { }
  Start-Sleep -Milliseconds 700
}