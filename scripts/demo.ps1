param([switch]$NoBrowser)

$ErrorActionPreference = 'Stop'
$demoPort = 8000
$demoUrl = "http://127.0.0.1:$demoPort/"
$bundleId = 'cf5000-demo-v1'
$bundle = "artifacts/demo/$bundleId"
$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'

function Test-DemoReady {
    try {
        $metadata = Invoke-RestMethod -Uri "${demoUrl}api/demo" -TimeoutSec 2
        if ($metadata.bundle_id -ne $bundleId) { return $false }
        $page = Invoke-WebRequest -Uri $demoUrl -UseBasicParsing -TimeoutSec 2
        return $page.StatusCode -eq 200
    } catch {
        return $false
    }
}

function Open-Demo {
    Write-Host "Demo ready at $demoUrl"
    if (-not $NoBrowser) {
        try {
            Start-Process $demoUrl
        } catch {
            Write-Warning 'Open the URL above in your browser.'
        }
    }
}

function Test-DemoPython {
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { return $false }
    try {
        & $python -c 'import pers.demo.api, uvicorn' 2>$null | Out-Null
        return $LASTEXITCODE -eq 0
    } catch {
        return $false
    }
}

try {
    Set-Location -LiteralPath $projectRoot

    $listeners = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    if ($listeners.Port -contains $demoPort) {
        if (-not (Test-DemoReady)) {
            throw "Port $demoPort is occupied and the demo is unavailable. Check the process listening on that port."
        }
        Open-Demo
        exit 0
    }

    if (-not (Test-DemoPython)) {
        if (-not (Get-Command uv.exe -ErrorAction SilentlyContinue)) {
            throw 'Install uv and the Python version in .python-version, then run demo.cmd again.'
        }
        Write-Host 'Preparing the Python environment...'
        & uv.exe sync --locked --no-managed-python --cache-dir .cache/uv-demo
        if ($LASTEXITCODE -ne 0) { throw 'Python setup failed. See the uv output above.' }
    }

    if (-not (Test-Path -LiteralPath "$bundle/manifest.json" -PathType Leaf)) {
        if (Test-Path -LiteralPath $bundle) {
            throw "Bundle manifest is missing. Restore a complete bundle at $bundle."
        }
        Write-Host "Preparing $bundleId from local project artifacts..."
        & $python -m pers.cli package-demo --config "configs/demo/$bundleId.yaml"
        if ($LASTEXITCODE -ne 0) {
            throw 'Bundle setup failed. See the output above and check the local data and model files.'
        }
    }

    if (-not (Test-Path -LiteralPath 'frontend/dist/index.html' -PathType Leaf)) {
        if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
            throw 'Install Node.js 22.12 or newer with npm, then run demo.cmd again.'
        }
        Write-Host 'Building the frontend...'
        & npm.cmd --prefix frontend ci
        if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency setup failed. See the npm output above.' }
        & npm.cmd --prefix frontend run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed. See the npm output above.' }
    }

    Write-Host 'Starting the demo. Press Ctrl+C in this window to stop it.'
    $serveArgs = @('-m', 'pers.cli', 'serve-demo', '--bundle', $bundle, '--static', 'frontend/dist', '--port', $demoPort)
    $server = Start-Process -FilePath $python -WorkingDirectory $projectRoot -ArgumentList $serveArgs -NoNewWindow -PassThru
    try {
        $timeout = [System.Diagnostics.Stopwatch]::StartNew()
        while (-not $server.HasExited -and $timeout.Elapsed.TotalSeconds -lt 60) {
            if (Test-DemoReady) {
                Open-Demo
                $server.WaitForExit()
                if ($server.ExitCode -ne 0) { throw "The demo server exited with code $($server.ExitCode)." }
                exit 0
            }
            Start-Sleep -Milliseconds 500
        }
        throw 'The demo did not become ready. See the server output above.'
    } finally {
        if (-not $server.WaitForExit(2000)) { $server.Kill() }
    }
} catch {
    Write-Host "Demo error: $($_.Exception.Message)" -ForegroundColor Red
    if (-not $NoBrowser) { [void](Read-Host 'Press Enter to close') }
    exit 1
}
