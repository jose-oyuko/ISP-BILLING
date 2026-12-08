<#
.SYNOPSIS
  Shortcuts for everyday development tasks (Windows PowerShell).

.EXAMPLE
  .\scripts\dev.ps1 up          # build and start everything
  .\scripts\dev.ps1 test        # run the backend tests
  .\scripts\dev.ps1 test -k health
  .\scripts\dev.ps1 manage createsuperuser
#>
param(
    [Parameter(Position = 0)]
    [ValidateSet("up", "down", "logs", "ps", "test", "lint", "fmt", "migrate", "makemigrations", "manage", "shell", "help")]
    [string]$Command = "help",

    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Rest
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

if (-not (Test-Path ".env") -and $Command -ne "help") {
    Write-Host "No .env found. Creating one from .env.example (local development values)."
    Copy-Item ".env.example" ".env"
}

function Invoke-Backend([string[]]$CommandArgs) {
    docker compose run --rm web @CommandArgs
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

switch ($Command) {
    "up"             { docker compose up -d --build; docker compose ps }
    "down"           { docker compose down }
    "logs"           { docker compose logs -f @Rest }
    "ps"             { docker compose ps }
    "test"           { Invoke-Backend (@("pytest") + $Rest) }
    "lint"           { Invoke-Backend @("ruff", "check", "."); Invoke-Backend @("ruff", "format", "--check", ".") }
    "fmt"            { Invoke-Backend @("ruff", "check", "--fix", "."); Invoke-Backend @("ruff", "format", ".") }
    "migrate"        { Invoke-Backend @("python", "manage.py", "migrate") }
    "makemigrations" { Invoke-Backend (@("python", "manage.py", "makemigrations") + $Rest) }
    "manage"         { Invoke-Backend (@("python", "manage.py") + $Rest) }
    "shell"          { Invoke-Backend @("python", "manage.py", "shell") }
    default          { Get-Help $PSCommandPath -Detailed }
}
