$ErrorActionPreference = 'Continue'
$port = 4600
$serveDir = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'serve'
$log = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'guest_http_log.txt'
New-Item -ItemType Directory -Path $serveDir -Force | Out-Null
Add-Content -LiteralPath $log -Value ("[http start] " + (Get-Date -Format 'HH:mm:ss')) -Encoding UTF8
$l = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Any, $port)
$l.Start()
while ($true) {
    try {
        $c = $l.AcceptTcpClient()
        $st = $c.GetStream()
        $buf = New-Object byte[] 4096
        $st.ReadTimeout = 3000
        $n = 0
        try { $n = $st.Read($buf, 0, $buf.Length) } catch { }
        $req = [System.Text.Encoding]::ASCII.GetString($buf, 0, $n)
        $path = '/p.ps1'
        if ($req -match '^GET\s+/([^\s?]+)') { $path = '/' + $Matches[1] }
        $name = Split-Path -Leaf $path
        $file = Join-Path $serveDir $name
        Add-Content -LiteralPath $log -Value ("[req] " + $path + " n=" + $n) -Encoding UTF8
        if (Test-Path -LiteralPath $file) {
            $body = [System.IO.File]::ReadAllBytes($file)
            $hdr = "HTTP/1.1 200 OK`r`nContent-Type: text/plain; charset=utf-8`r`nContent-Length: $($body.Length)`r`nConnection: close`r`n`r`n"
            $hb = [System.Text.Encoding]::ASCII.GetBytes($hdr)
            $st.Write($hb, 0, $hb.Length); $st.Write($body, 0, $body.Length)
        } else {
            $hb = [System.Text.Encoding]::ASCII.GetBytes("HTTP/1.1 404 Not Found`r`nContent-Length: 0`r`nConnection: close`r`n`r`n")
            $st.Write($hb, 0, $hb.Length)
        }
        $st.Flush(); $c.Close()
    } catch {
        Add-Content -LiteralPath $log -Value ("[err] " + $_.Exception.Message) -Encoding UTF8
    }
}