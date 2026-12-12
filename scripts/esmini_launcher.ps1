param(
    [Parameter(Mandatory = $true)]
    [string]$EsminiPath
)

$ErrorActionPreference = "Stop"

$origin = "http://localhost:3000"
$api = "http://localhost:8000/api/v1"
$listener = [System.Net.HttpListener]::new()
$listener.Prefixes.Add("http://127.0.0.1:8765/")
$activeProcess = $null
$activeWorkspace = $null

function Send-JsonResponse {
    param(
        [System.Net.HttpListenerResponse]$Response,
        [int]$StatusCode,
        [string]$Message,
        [string]$RequestOrigin
    )

    if ($RequestOrigin -eq $origin) {
        $Response.Headers["Access-Control-Allow-Origin"] = $origin
        $Response.Headers["Vary"] = "Origin"
    }
    $Response.StatusCode = $StatusCode
    $Response.ContentType = "application/json; charset=utf-8"
    $body = [System.Text.Encoding]::UTF8.GetBytes(
        (@{ message = $Message } | ConvertTo-Json -Compress)
    )
    $Response.ContentLength64 = $body.Length
    $Response.OutputStream.Write($body, 0, $body.Length)
}

function Copy-ZipEntry {
    param(
        [System.IO.Compression.ZipArchive]$Archive,
        [string]$EntryName,
        [string]$Destination
    )

    $entry = $Archive.GetEntry($EntryName)
    if ($null -eq $entry) {
        throw "Scenario ZIP is missing $EntryName"
    }

    $source = $entry.Open()
    try {
        $target = [System.IO.File]::Create($Destination)
        try {
            $source.CopyTo($target)
        }
        finally {
            $target.Dispose()
        }
    }
    finally {
        $source.Dispose()
    }
}

if (-not (Test-Path -LiteralPath $EsminiPath -PathType Leaf)) {
    throw "esmini executable not found at $EsminiPath"
}

Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$EsminiPath = (Resolve-Path -LiteralPath $EsminiPath).Path
$listener.Start()
Write-Host "esmini launcher ready at http://127.0.0.1:8765/launch"
Write-Host "Close this PowerShell window to stop the launcher."

try {
    while ($listener.IsListening) {
        $context = $listener.GetContext()
        $request = $context.Request
        $response = $context.Response
        $requestOrigin = $request.Headers["Origin"]
        Write-Host ("{0} {1}, bytes={2}" -f $request.HttpMethod, $request.Url.AbsolutePath, $request.ContentLength64)

        try {
            if ($request.Url.AbsolutePath -ne "/launch" -or $requestOrigin -ne $origin) {
                Send-JsonResponse $response 403 "Request origin refused." $requestOrigin
                continue
            }

            if ($request.HttpMethod -eq "OPTIONS") {
                $response.StatusCode = 204
                $response.Headers["Access-Control-Allow-Origin"] = $origin
                $response.Headers["Access-Control-Allow-Methods"] = "POST"
                $response.Headers["Access-Control-Allow-Headers"] = "authorization, content-type"
                $response.Headers["Access-Control-Allow-Private-Network"] = "true"
                $response.Headers["Vary"] = "Origin"
                continue
            }

            if ($request.HttpMethod -ne "POST") {
                Send-JsonResponse $response 405 "Use POST to launch a scenario." $requestOrigin
                continue
            }
            $cameraView = $request.QueryString["camera"]
            if ([string]::IsNullOrWhiteSpace($cameraView)) { $cameraView = "chase" }
            $cameraModes = @{ chase = "fixed"; driver = "driver"; top = "top" }
            if (-not $cameraModes.ContainsKey($cameraView)) {
                Send-JsonResponse $response 400 "Choose chase, driver, or top camera." $requestOrigin
                continue
            }
            if ($activeProcess -and -not $activeProcess.HasExited) {
                Send-JsonResponse $response 409 "Close the open esmini window before launching another case." $requestOrigin
                continue
            }

            if ($activeWorkspace) {
                Remove-Item -LiteralPath $activeWorkspace -Recurse -Force
                $activeWorkspace = $null
            }
            if ($activeProcess) {
                $activeProcess.Dispose()
                $activeProcess = $null
            }

            if ($request.ContentType -ne "application/zip" -or
                $request.ContentLength64 -le 0 -or $request.ContentLength64 -gt 5000000) {
                throw "Expected a scenario ZIP smaller than 5 MB."
            }

            $workspaceName = "scenariominer-esmini-" + [guid]::NewGuid().ToString("N")
            $activeWorkspace = Join-Path $env:TEMP $workspaceName
            New-Item -ItemType Directory -Path $activeWorkspace | Out-Null
            $zipPath = Join-Path $activeWorkspace "scenario.zip"

            $archiveBytes = [byte[]]::new([int]$request.ContentLength64)
            $offset = 0
            while ($offset -lt $archiveBytes.Length) {
                $received = $request.InputStream.Read(
                    $archiveBytes,
                    $offset,
                    $archiveBytes.Length - $offset
                )
                if ($received -le 0) {
                    throw "The scenario ZIP upload ended unexpectedly."
                }
                $offset += $received
            }
            Write-Host ("Received ZIP: {0} bytes" -f $offset)

            $zipFile = [System.IO.File]::Create($zipPath)
            try {
                $zipFile.Write($archiveBytes, 0, $archiveBytes.Length)
            }
            finally {
                $zipFile.Dispose()
            }

            $archive = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
            try {
                $useFolder = $null -ne $archive.GetEntry("esmini/straight_road.xodr")
                $prefix = if ($useFolder) { "esmini/" } else { "" }
                $scenarioEntry = $archive.Entries |
                    Where-Object { $_.FullName.StartsWith($prefix) -and $_.FullName.EndsWith(".xosc") } |
                    Select-Object -First 1
                if ($null -eq $scenarioEntry) {
                    throw "Scenario ZIP does not contain an esmini XOSC file."
                }

                $roadPath = Join-Path $activeWorkspace "straight_road.xodr"
                $scenarioPath = Join-Path $activeWorkspace "scenario.xosc"
                Copy-ZipEntry $archive ($prefix + "straight_road.xodr") $roadPath
                Copy-ZipEntry $archive $scenarioEntry.FullName $scenarioPath
            }
            finally {
                $archive.Dispose()
            }
            Remove-Item -LiteralPath $zipPath -Force

            Write-Host "Starting esmini."
            $startInfo = [System.Diagnostics.ProcessStartInfo]::new()
            $startInfo.FileName = $EsminiPath
            $startInfo.WorkingDirectory = $activeWorkspace
            $startInfo.UseShellExecute = $true
            $startInfo.Arguments = '--osc "' + $scenarioPath +
                '" --pause --camera_mode ' + $cameraModes[$cameraView] +
                ' --window 80 80 1100 650 --logfile_path "' +
                (Join-Path $activeWorkspace "esmini.log") + '"'
            $activeProcess = [System.Diagnostics.Process]::Start($startInfo)
            if ($null -eq $activeProcess) {
                throw "Windows did not start esmini."
            }
            Start-Sleep -Milliseconds 500
            $activeProcess.Refresh()
            if ($activeProcess.HasExited) {
                throw "esmini exited before opening its viewer."
            }

            Send-JsonResponse $response 200 "esmini opened. Press Space in its window to start." $requestOrigin
        }
        catch {
            Write-Warning $_.Exception.Message
            $message = "Could not launch this scenario in esmini. Check the launcher window."
            Send-JsonResponse $response 502 $message $requestOrigin
        }
        finally {
            $response.Close()
        }
    }
}
finally {
    $listener.Stop()
    $listener.Close()
}
