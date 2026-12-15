[CmdletBinding()]
param(
    [ValidateSet('pt', 'en', 'ar')]
    [string]$Language = 'pt',
    [switch]$InstallPython,
    [switch]$NoStart
)

$ErrorActionPreference = 'Stop'
$turbocutRoot = Split-Path -Parent $PSScriptRoot

function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments)

    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Falha ao executar $Program. Código: $LASTEXITCODE."
    }
}

function Refresh-PackagePath {
    $machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    $winGetLinks = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links'
    $env:Path = "$env:Path;$machinePath;$userPath;$winGetLinks"
}

function Find-Python {
    # The pinned NumPy Windows wheels used by this setup support Python 3.11 through 3.13.
    $supportCheck = 'import sys; sys.exit(not (3, 11) <= sys.version_info[:2] <= (3, 13))'
    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($launcher) {
        foreach ($version in '-3.13', '-3.12', '-3.11') {
            & $launcher.Source $version -c $supportCheck 2>$null
            if ($LASTEXITCODE -eq 0) { return @($launcher.Source, $version) }
        }
    }

    $standard = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'
    $python = Get-Command python.exe -ErrorAction SilentlyContinue
    foreach ($candidate in @($standard, $python.Source)) {
        if ($candidate -and (Test-Path -LiteralPath $candidate) -and $candidate -notlike '*\WindowsApps\python.exe') {
            & $candidate -c $supportCheck 2>$null
            if ($LASTEXITCODE -eq 0) { return @($candidate) }
        }
    }
}

Push-Location -LiteralPath $turbocutRoot
try {
    Refresh-PackagePath
    $turbocutPython = Join-Path $turbocutRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $turbocutPython)) {
        $commands = @(Find-Python)
        if ($commands.Count -eq 0 -and $InstallPython -and (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
            Write-Host 'Instalando o Python pelo WinGet.'
            Invoke-Checked winget.exe @('install', '--id', 'Python.Python.3.13', '--exact', '--scope', 'user',
                '--silent', '--accept-package-agreements', '--accept-source-agreements', '--disable-interactivity')
            Refresh-PackagePath
            $commands = @(Find-Python)
        }
        if ($commands.Count -eq 0) {
            throw 'Instale o Python 3.11, 3.12 ou 3.13 e execute este script novamente.'
        }
        $venvArgs = @($commands | Select-Object -Skip 1) + @('-m', 'venv', '.venv')
        Invoke-Checked $commands[0] $venvArgs
    }

    if (-not (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue)) {
        if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
            throw 'Instale o FFmpeg e adicione sua pasta bin ao Path. Em seguida, execute este script novamente.'
        }
        Write-Host 'Instalando o FFmpeg pelo WinGet.'
        Invoke-Checked winget.exe @('install', '--id', 'Gyan.FFmpeg', '--exact', '--accept-package-agreements',
            '--accept-source-agreements', '--disable-interactivity')
        Refresh-PackagePath
        if (-not (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue)) {
            throw 'FFmpeg instalado. Abra um novo PowerShell e execute este script novamente para carregar o Path.'
        }
    }

    Write-Host "Preparando o TurboCut em $turbocutRoot"
    Invoke-Checked $turbocutPython @('-m', 'pip', 'install', '-r', 'requirements.txt')
    Invoke-Checked $turbocutPython @('-m', 'studio.fetch_model', $Language)

    if (-not $NoStart) {
        Write-Host 'Abra http://127.0.0.1:8765/app após iniciar o servidor.'
        Invoke-Checked $turbocutPython @('-m', 'studio.server')
    }
} finally {
    Pop-Location
}
