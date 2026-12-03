$ErrorActionPreference = 'Stop'
$port = 8766
$url = "http://127.0.0.1:${port}/"
$html = [IO.File]::ReadAllBytes((Join-Path $PSScriptRoot 'lunaris_motion5_usb_webcam.html'))
$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $port)
try {
    $listener.Start()
    Write-Host "Open $url in Google Chrome. Leave this window open."
    try { Start-Process 'chrome.exe' -ArgumentList $url }
    catch { Write-Host "Chrome did not open automatically. Open $url in Chrome." }

    while ($true) {
        $client = $listener.AcceptTcpClient()
        try {
            $client.ReceiveTimeout = 2000
            $client.SendTimeout = 4000
            $stream = $client.GetStream()
            # Consume the request headers before writing and closing the connection.
            # Cap the total size, and only serve the bundled HTML.
            $request = [Text.StringBuilder]::new()
            $complete = $false
            for ($i = 0; $i -lt 16384; $i++) {
                $byte = $stream.ReadByte()
                if ($byte -lt 0) { break }
                [void]$request.Append([char]$byte)
                if ($byte -eq 10 -and $request.Length -ge 4 -and
                    $request.ToString($request.Length - 4, 4) -eq "`r`n`r`n") {
                    $complete = $true
                    break
                }
            }
            $line = ($request.ToString() -split "`r`n", 2)[0]
            if ($complete -and $line -match '^(GET|HEAD) /(?:lunaris_motion5_usb_webcam\.html)? HTTP/1\.[01]$') {
                $headOnly = $Matches[1] -eq 'HEAD'
                $header = "HTTP/1.1 200 OK`r`nContent-Type: text/html; charset=utf-8`r`nContent-Length: $($html.Length)`r`nCache-Control: no-store`r`nConnection: close`r`n`r`n"
                $headerBytes = [Text.Encoding]::ASCII.GetBytes($header)
                $stream.Write($headerBytes, 0, $headerBytes.Length)
                if (-not $headOnly) { $stream.Write($html, 0, $html.Length) }
            } else {
                $headerBytes = [Text.Encoding]::ASCII.GetBytes("HTTP/1.1 404 Not Found`r`nContent-Length: 0`r`nConnection: close`r`n`r`n")
                $stream.Write($headerBytes, 0, $headerBytes.Length)
            }
        } catch [IO.IOException] {
            # Ignore browser connections that close before completing a request.
        } finally {
            $client.Dispose()
        }
    }
} finally {
    $listener.Stop()
}
