$ErrorActionPreference = 'Continue'
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$lastHash = ''
$end = (Get-Date).AddMinutes(25)
$sha = [System.Security.Cryptography.SHA1]::Create()
while ((Get-Date) -lt $end) {
  $f = Join-Path $dir 'step.ps1'
  if (Test-Path $f) {
    $c = [IO.File]::ReadAllText($f)
    if ($c.Length -gt 0) {
      $h = [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($c)))
      if ($h -ne $lastHash) {
        $lastHash = $h
        $out = ''
        try { $out = (& { Invoke-Expression $c } 2>&1 | Out-String) } catch { $out = 'ERR ' + $_.Exception.Message }
        [IO.File]::WriteAllText((Join-Path $dir 'result.txt'), ('=== ' + (Get-Date -Format 'HH:mm:ss') + ' ===' + "`r`n" + $out), [Text.Encoding]::UTF8)
      }
    }
  }
  Start-Sleep -Milliseconds 400
}
