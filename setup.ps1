# Pythonist Reel Engine - one-command setup for Windows.
#   Usage (from the repo folder):   powershell -ExecutionPolicy Bypass -File .\setup.ps1
#   Flags:  -Cpu   install CPU-only PyTorch (no NVIDIA GPU)
#           -Venv  create and use a local .venv instead of the global Python
param([switch]$Cpu, [switch]$Venv)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

function Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Have($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}

# 1. Python ---------------------------------------------------------------
Step 'Checking Python 3.12+'
if (-not (Have python)) {
    if (Have winget) { winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements; Refresh-Path }
    else { throw 'Python not found. Install Python 3.12 from https://www.python.org/downloads/' }
}
$py = 'python'
if ($Venv) {
    if (-not (Test-Path .venv)) { python -m venv .venv }
    $py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
}
& $py --version

# 2. FFmpeg ---------------------------------------------------------------
Step 'Checking FFmpeg'
if (-not (Have ffmpeg)) {
    if (Have winget) { winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements; Refresh-Path }
    else { throw 'FFmpeg not found. Install it from https://www.gyan.dev/ffmpeg/builds/ and add it to PATH.' }
}
ffmpeg -version | Select-Object -First 1

# 3. Python packages ------------------------------------------------------
Step 'Installing Python packages'
& $py -m pip install --upgrade pip
$torchInstalled = (& $py -c "import importlib.util,sys;sys.stdout.write(str(importlib.util.find_spec('torch') is not None))")
if ($torchInstalled -ne 'True') {
    if ($Cpu) { & $py -m pip install torch==2.5.0 torchaudio==2.5.0 }
    else { & $py -m pip install torch==2.5.0 torchaudio==2.5.0 --index-url https://download.pytorch.org/whl/cu124 }
} else { Write-Host 'PyTorch already installed - keeping it.' }
& $py -m pip install -r requirements.txt

# 4. Node 22+ via fnm + HyperFrames --------------------------------------
Step 'Checking Node.js 22+ (fnm) and HyperFrames'
if (-not (Have fnm)) {
    if (Have winget) { winget install -e --id Schniz.fnm --accept-package-agreements --accept-source-agreements; Refresh-Path }
    else { throw 'fnm not found. Install it from https://github.com/Schniz/fnm' }
}
$hasNode22 = (fnm list) -match 'v(2[2-9]|[3-9]\d)\.'
if (-not $hasNode22) { fnm install 22 }
$nodeVer = ((fnm list) | Select-String -Pattern 'v(2[2-9]|[3-9]\d)\.\d+\.\d+' | ForEach-Object { $_.Matches[0].Value } | Select-Object -First 1)
Write-Host "Using Node $nodeVer for HyperFrames"
fnm exec --using=$nodeVer node --version
$hfOk = $false
try { fnm exec --using=$nodeVer hyperframes.cmd --version | Out-Null; $hfOk = ($LASTEXITCODE -eq 0) } catch { $hfOk = $false }
if (-not $hfOk) { fnm exec --using=$nodeVer npm install -g hyperframes }

# 5. Health check ---------------------------------------------------------
Step 'Running environment check'
& $py -m engine.doctor
Write-Host "`nSetup complete. Start the dashboard with:  python -m engine.dashboard" -ForegroundColor Green
