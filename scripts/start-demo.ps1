<#
.SYNOPSIS
    Tập lệnh khởi động đồng thời Backend API, Worker định kỳ (D15) và Frontend (S11-01).
.DESCRIPTION
    Mặc định chạy trực tiếp trên máy ở chế độ production local (`next build` + `next start`).
    Dùng `-Dev` để chạy chế độ phát triển (`uvicorn --reload` + `next dev`).
    Dùng `-Docker` để dựng và chạy bằng Docker Compose (`backend` + `worker` + `frontend`).
#>
param(
    [switch]$Dev,
    [switch]$Docker,
    [switch]$SkipBuild,
    [switch]$SkipWorker,
    [int]$BackendPort = 5015,
    [int]$FrontendPort = 3000
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"

function Assert-CommandExists {
    param([string]$Name)
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Không tìm thấy lệnh '$Name'. Vui lòng cài đặt và thêm vào PATH trước khi chạy."
    }
}

$BackendEnv = Join-Path $BackendDir ".env"
$FrontendEnv = Join-Path $FrontendDir ".env.local"

if (-not (Test-Path $BackendEnv)) {
    throw "Thiếu file '$BackendEnv'. Hãy sao chép từ backend/.env.example và điền thông tin Supabase."
}
if (-not (Test-Path $FrontendEnv)) {
    throw "Thiếu file '$FrontendEnv'. Hãy sao chép từ frontend/.env.example và điền NEXT_PUBLIC_*."
}

if ($Docker) {
    Assert-CommandExists "docker"
    Write-Host "Khởi động bản demo local bằng Docker Compose (Backend + Worker + Frontend)..." -ForegroundColor Cyan
    Push-Location $RepoRoot
    try {
        $composeArgs = @("compose", "--env-file", $FrontendEnv, "up")
        if (-not $SkipBuild) {
            $composeArgs += "--build"
        }
        & docker @composeArgs
        exit $LASTEXITCODE
    }
    finally {
        Pop-Location
    }
}

Assert-CommandExists "uv"
Assert-CommandExists "node"
Assert-CommandExists "npm"

$Processes = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()

function Stop-ManagedProcesses {
    foreach ($proc in $Processes) {
        if ($null -ne $proc -and -not $proc.HasExited) {
            Write-Host "Đang dừng tiến trình PID $($proc.Id)..." -ForegroundColor Yellow
            try {
                # Dùng taskkill /T để dừng luôn tiến trình con (uvicorn/python) do uv mở
                & taskkill /PID $proc.Id /T /F *> $null
            }
            catch {
                Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
            }
        }
    }
}

try {
    Write-Host "[1/3] Kiểm tra dependencies backend..." -ForegroundColor Cyan
    Push-Location $BackendDir
    uv sync --locked --all-groups
    Pop-Location

    $uvicornArgs = @("run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "$BackendPort")
    if ($Dev) {
        $uvicornArgs += "--reload"
    }

    Write-Host "[2/3] Khởi động Backend API tại http://localhost:$BackendPort ..." -ForegroundColor Cyan
    $backendProc = Start-Process -FilePath "uv" -ArgumentList $uvicornArgs -WorkingDirectory $BackendDir -NoNewWindow -PassThru
    $Processes.Add($backendProc)

    if (-not $SkipWorker) {
        Write-Host "      Khởi động Worker định kỳ (D15)..." -ForegroundColor Cyan
        $workerProc = Start-Process -FilePath "uv" -ArgumentList @("run", "python", "-m", "app.worker", "--poll-seconds", "60") -WorkingDirectory $BackendDir -NoNewWindow -PassThru
        $Processes.Add($workerProc)
    }

    $healthUrl = "http://localhost:$BackendPort/health"
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        if ($backendProc.HasExited) {
            throw "Backend API đã thoát sớm với mã lỗi $($backendProc.ExitCode)."
        }
        try {
            $resp = Invoke-RestMethod -Uri $healthUrl -Method Get -TimeoutSec 2
            if ($resp.success -eq $true) {
                $ready = $true
                break
            }
        }
        catch {
            Start-Sleep -Seconds 1
        }
    }

    if (-not $ready) {
        throw "Backend API không phản hồi tại $healthUrl sau 30 giây."
    }
    Write-Host "      Backend API đã sẵn sàng ($healthUrl)." -ForegroundColor Green

    Write-Host "[3/3] Khởi động Frontend tại http://localhost:$FrontendPort ..." -ForegroundColor Cyan
    Push-Location $FrontendDir
    if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
        npm ci
    }
    if ($Dev) {
        npm run dev -- --port $FrontendPort
    }
    else {
        if (-not $SkipBuild) {
            npm run build
        }
        npm run start -- --port $FrontendPort
    }
    Pop-Location
}
finally {
    if ((Get-Location).Path -ne $RepoRoot) {
        Pop-Location -ErrorAction SilentlyContinue
    }
    Stop-ManagedProcesses
}
