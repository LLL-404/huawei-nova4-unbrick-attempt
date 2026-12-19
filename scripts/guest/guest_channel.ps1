$ErrorActionPreference = 'Continue'
$port = 4599
$outDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$outFile = Join-Path $outDir 'guest_out.txt'
$log = Join-Path $outDir 'guest_channel_log.txt'
Add-Content -LiteralPath $log -Value ("[listener start] " + (Get-Date -Format 'HH:mm:ss')) -Encoding UTF8
$l = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Any, $port)
$l.Start()
while ($true) {
    try {
        $c = $l.AcceptTcpClient()
        $c.ReceiveTimeout = 5000
        $sr = New-Object System.IO.StreamReader($c.GetStream(), [System.Text.Encoding]::UTF8)
        $txt = $sr.ReadToEnd()
        $c.Close()
        $hdr = "=== " + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + " ===`r`n"
        Add-Content -LiteralPath $outFile -Value ($hdr + $txt) -Encoding UTF8
        Add-Content -LiteralPath $log -Value ("[received " + $txt.Length + " chars] " + (Get-Date -Format 'HH:mm:ss')) -Encoding UTF8
    } catch {
        Add-Content -LiteralPath $log -Value ("[err] " + $_.Exception.Message) -Encoding UTF8
    }
}