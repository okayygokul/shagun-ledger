# Copy Hari's ai\*.py into src\, build + deploy the backend, then refresh the Prod stage so new routes go live.
#
#   powershell -ExecutionPolicy Bypass -File .\deploy.ps1                  (keeps the current login mode)
#   powershell -ExecutionPolicy Bypass -File .\deploy.ps1 -Login CognitoLogin
#   powershell -ExecutionPolicy Bypass -File .\deploy.ps1 -Login NoLogin
#
# The Gemini key is asked for once per PowerShell window and never written to any file.
param(
    [ValidateSet("NoLogin", "CognitoLogin", "")]
    [string]$Login = ""
)
$ErrorActionPreference = "Stop"
$Stack = "shagun-api"
Set-Location $PSScriptRoot

# Keep the login mode the stack already has, unless -Login was given.
if (-not $Login) {
    $Login = aws cloudformation describe-stacks --stack-name $Stack `
        --query "Stacks[0].Outputs[?OutputKey=='LoginMode'].OutputValue" --output text 2>$null
    if (-not $Login -or $Login -eq "None") { $Login = "NoLogin" }
}
Write-Host "Login mode: $Login" -ForegroundColor Cyan

if (-not $env:GEMINI_API_KEY) { $env:GEMINI_API_KEY = Read-Host "Paste the Gemini key" }

# Use Hari's latest AI code: copy ai\*.py (not agent.py) and its requirements into src\.
$Ai = Join-Path $PSScriptRoot "..\..\ai"
if (Test-Path $Ai) {
    Get-ChildItem $Ai -Filter *.py | Where-Object { $_.Name -ne "agent.py" } | ForEach-Object {
        Copy-Item $_.FullName (Join-Path $PSScriptRoot "src") -Force
        Write-Host "copied ai\$($_.Name) -> src\" -ForegroundColor DarkGray
    }
    Copy-Item (Join-Path $Ai "requirements.txt") (Join-Path $PSScriptRoot "src\requirements.txt") -Force
} else {
    Write-Host "ai folder not found; using the copies already in src\" -ForegroundColor Yellow
}

sam build
if ($LASTEXITCODE -ne 0) { throw "sam build failed" }

sam deploy --no-fail-on-empty-changeset --parameter-overrides "GeminiApiKey=$env:GEMINI_API_KEY" "Login=$Login"
if ($LASTEXITCODE -ne 0) { throw "sam deploy failed" }

# Make sure the Prod stage serves the newest routes (SAM sometimes leaves the old deployment live).
$ApiId = aws cloudformation describe-stack-resource --stack-name $Stack --logical-resource-id ServerlessRestApi `
    --query "StackResourceDetail.PhysicalResourceId" --output text
aws apigateway create-deployment --rest-api-id $ApiId --stage-name Prod `
    --description "deploy.ps1 $(Get-Date -Format s)" --query "id" --output text | Out-Null
Write-Host "Prod stage refreshed." -ForegroundColor Green

$Api = "https://$ApiId.execute-api.us-east-1.amazonaws.com/Prod"
Write-Host "API: $Api"
if ($Login -eq "NoLogin") {
    try {
        $g = Invoke-RestMethod "$Api/gifts"
        Write-Host "Check: /gifts works ($($g.count) gifts)." -ForegroundColor Green
    } catch { Write-Host "Check: /gifts failed: $_" -ForegroundColor Red }
} else {
    Write-Host "Login is ON: calls without a token now get 401 (that is expected)."
}
