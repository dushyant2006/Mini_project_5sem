Set-Location $PSScriptRoot

Write-Host "Starting CodeDrift..." -ForegroundColor Green

if (-not (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process powershell -ArgumentList '-NoExit', '-Command', 'python -m uvicorn codedrift.api.v2_server:app --host 127.0.0.1 --port 8000' -WorkingDirectory $PSScriptRoot
}

if (-not (Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process powershell -ArgumentList '-NoExit', '-Command', 'npm run dev -- --strictPort' -WorkingDirectory "$PSScriptRoot\frontend"
}

Start-Sleep -Seconds 5

Start-Process "http://localhost:5173"

Write-Host "CodeDrift launched!" -ForegroundColor Green
