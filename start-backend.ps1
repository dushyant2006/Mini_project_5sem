Set-Location $PSScriptRoot

$names = @(
    "GEMINI_API_KEY",
    "GEMINI_MODEL",
    "CODEDRIFT_ADMIN_TOKEN",
    "CODEDRIFT_GITHUB_APP_ID",
    "CODEDRIFT_GITHUB_APP_PRIVATE_KEY_PATH"
)

foreach ($name in $names) {
    $value = [Environment]::GetEnvironmentVariable($name, "User")

    if (-not [string]::IsNullOrWhiteSpace($value)) {
        [Environment]::SetEnvironmentVariable(
            $name, $value, "Process"
        )
    }
}

$env:CODEDRIFT_PUBLIC_DEMO = "0"
$env:CODEDRIFT_LOCAL_AI = "1"
$env:CODEDRIFT_CACHE_ENABLED = "1"
$env:CODEDRIFT_ENABLE_LOCAL_NPM = "1"

Write-Host "Starting CodeDrift backend..."
Write-Host "Gemini configured: $([bool]$env:GEMINI_API_KEY)"

python -m uvicorn codedrift.api.v2_server:app --host 127.0.0.1 --port 8000 --no-proxy-headers
