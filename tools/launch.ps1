[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)]
    [int]$Port = 8765,
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$turbocutRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $turbocutRoot '.venv\Scripts\python.exe'
$stateDir = Join-Path $turbocutRoot '.launcher'
$stateFile = Join-Path $stateDir 'server.json'

function Test-TurboCut([int]$ServerPort) {
    try {
        return (Invoke-RestMethod -Uri "http://127.0.0.1:$ServerPort/healthz" -TimeoutSec 2 -ErrorAction Stop).ok -eq $true
    } catch { return $false }
}

function Find-Port([int]$PreferredPort) {
    foreach ($candidate in $PreferredPort..([Math]::Min(65535, $PreferredPort + 20))) {
        $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $candidate)
        try {
            $listener.Start()
            return $candidate
        } catch [Net.Sockets.SocketException] {
            continue
        } finally {
            $listener.Stop()
        }
    }
    throw 'Não há uma porta livre para abrir esta instalação do TurboCut.'
}

$hash = [Security.Cryptography.SHA256]::Create()
$rootBytes = [Text.Encoding]::UTF8.GetBytes($turbocutRoot.ToLowerInvariant())
$mutexName = 'Local\TurboCut-' + [BitConverter]::ToString($hash.ComputeHash($rootBytes)).Replace('-', '')
$hash.Dispose()
$mutex = [Threading.Mutex]::new($false, $mutexName)
$locked = $false
try {
    try { $locked = $mutex.WaitOne(45000) }
    catch [Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) { throw 'Outra janela está iniciando o TurboCut.' }
    if (-not (Test-Path -LiteralPath $python)) { throw 'A preparação do TurboCut precisa ser concluída pelo instalador.' }
    New-Item -ItemType Directory -Force -Path $stateDir | Out-Null

    $running = $false
    if (Test-Path -LiteralPath $stateFile) {
        try {
            $saved = Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
            $server = Get-Process -Id $saved.pid -ErrorAction Stop
            $running = ([string]$server.StartTime.ToUniversalTime().Ticks -eq $saved.started) -and (Test-TurboCut $saved.port)
        } catch { $running = $false }
    }
    if ($running) {
        $serverPort = $saved.port
    } else {
        $serverPort = Find-Port $Port
        $machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
        $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
        $env:Path = "$env:Path;$machinePath;$userPath"
        $env:TURBOCUT_HOST = '127.0.0.1'
        $env:TURBOCUT_PORT = [string]$serverPort
        $env:PYTHONUTF8 = '1'
        $stderr = Join-Path $stateDir 'server.err.log'
        $stdout = Join-Path $stateDir 'server.log'
        $launch = @{FilePath=$python; ArgumentList=@('-m','studio.server'); WorkingDirectory=$turbocutRoot
                    WindowStyle='Hidden'; PassThru=$true; RedirectStandardError=$stderr; RedirectStandardOutput=$stdout}
        $server = Start-Process @launch
        $deadline = [DateTime]::UtcNow.AddSeconds(35)
        do {
            if ($server.HasExited) { throw "O TurboCut não conseguiu iniciar. Detalhes em $stderr" }
            $running = Test-TurboCut $serverPort
            if (-not $running) { Start-Sleep -Milliseconds 500 }
        } while (-not $running -and [DateTime]::UtcNow -lt $deadline)
        if (-not $running) { throw "O TurboCut ainda não respondeu. Detalhes em $stderr" }
        @{pid = $server.Id; started = [string]$server.StartTime.ToUniversalTime().Ticks; port = $serverPort} |
            ConvertTo-Json -Compress | Set-Content -LiteralPath $stateFile -Encoding utf8
    }
    $url = "http://127.0.0.1:$serverPort/app"
    if ($NoBrowser) { Write-Output $url } else { Start-Process $url }
} catch {
    if (-not $NoBrowser) {
        Add-Type -AssemblyName System.Windows.Forms
        [Windows.Forms.MessageBox]::Show($_.Exception.Message, 'TurboCut') | Out-Null
    }
    throw
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
