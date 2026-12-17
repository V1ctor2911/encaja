<#
.SYNOPSIS
  Instala dependencias y arranca Encaja (Flask + React) en Windows.

.DESCRIPTION
  1. Comprueba Python y Node.js.
  2. Backend: crea .venv, instala requirements.txt, crea .env con claves
     aleatorias si no existe y aplica las migraciones.
  3. Frontend: ejecuta npm install si hace falta.
  4. Abre Flask y Vite en dos ventanas y el navegador en http://localhost:5173.

  Usa "python -m pip" y "python -m flask" para evitar que Smart App Control
  bloquee pip.exe / flask.exe.

.PARAMETER SoloInstalar
  Instala y migra, pero no arranca los servidores.

.PARAMETER Pruebas
  Instala y ejecuta las pruebas del backend y del frontend.

.EXAMPLE
  .\arrancar.cmd
  .\arrancar.cmd -SoloInstalar
  .\arrancar.cmd -Pruebas
#>
param(
    [switch]$SoloInstalar,
    [switch]$Pruebas
)

$ErrorActionPreference = 'Stop'

$raiz     = Split-Path -Parent $PSScriptRoot
$backend  = Join-Path $raiz 'backend'
$frontend = Join-Path $raiz 'frontend'
$venvPy   = Join-Path $backend '.venv\Scripts\python.exe'

function Write-Paso($texto) { Write-Host "`n==> $texto" -ForegroundColor Cyan }
function Stop-ConError($texto) { Write-Host "ERROR: $texto" -ForegroundColor Red; exit 1 }

function Invoke-Comando {
    param([string]$Exe, [string[]]$Argumentos, [string]$Carpeta)
    Push-Location $Carpeta
    try {
        & $Exe @Argumentos
        if ($LASTEXITCODE -ne 0) { Stop-ConError "Falló: $Exe $($Argumentos -join ' ')" }
    } finally {
        Pop-Location
    }
}

function New-ClaveAleatoria {
    $bytes = New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    -join ($bytes | ForEach-Object { $_.ToString('x2') })
}

function Install-EncajaPango {
    # Reutiliza una instalación nativa si ya existe. Si falta, extrae solo
    # las bibliotecas y la configuración de fuentes del paquete de WeasyPrint.
    $destino = Join-Path $backend '.venv\pango'
    if ($env:WEASYPRINT_DLL_DIRECTORIES -or
        (Test-Path 'C:\msys64\ucrt64\bin\libpango-1.0-0.dll') -or
        (Test-Path (Join-Path $destino 'libpango-1.0-0.dll'))) { return }

    Write-Paso 'Backend: bibliotecas de WeasyPrint para Windows'
    $archivo = Join-Path $backend '.venv\weasyprint-windows-onedir.zip'
    $url = 'https://github.com/Kozea/WeasyPrint/releases/download/v70.0/weasyprint-windows-onedir.zip'
    $sha256 = 'ab1151f210b4e6bb7aa7a79e91a67e8ddb760094c107bfda55241b6aaefe7d53'
    Invoke-Comando 'curl.exe' @('-fsSL', '--max-time', '120', $url, '-o', $archivo) $backend
    if ((Get-FileHash -LiteralPath $archivo -Algorithm SHA256).Hash -ne $sha256) {
        Stop-ConError 'No se pudo verificar el paquete de WeasyPrint.'
    }
    New-Item -ItemType Directory -Force -Path $destino | Out-Null
    Invoke-Comando 'tar.exe' @(
        '-xf', $archivo, '-C', $destino, '--strip-components', '3',
        'onedir/weasyprint/_internal/lib*.dll', 'onedir/weasyprint/_internal/zlib1.dll',
        'onedir/weasyprint/_internal/etc/fonts'
    ) $backend
}

# --- 1. Requisitos -----------------------------------------------------------
Write-Paso 'Comprobando requisitos'
$python = Get-Command python.exe -ErrorAction SilentlyContinue
if (-not $python -or $python.Source -like '*\WindowsApps\python.exe') {
    $python = Get-Command py.exe -ErrorAction SilentlyContinue
}
if (-not $python -and -not (Test-Path $venvPy)) { Stop-ConError 'No se encuentra Python. Instálalo desde https://www.python.org.' }
$npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $npm) { Stop-ConError 'No se encuentra npm. Instala Node.js desde https://nodejs.org (20 o superior).' }
& node --version

# --- 2. Backend --------------------------------------------------------------
Write-Paso 'Backend: entorno virtual'
if (-not (Test-Path $venvPy)) {
    Invoke-Comando $python.Source @('-m', 'venv', '.venv') $backend
}
& $venvPy --version

Write-Paso 'Backend: instalando dependencias'
Invoke-Comando $venvPy @('-m', 'pip', 'install', '--disable-pip-version-check', '-q', '-r', 'requirements.txt') $backend
Install-EncajaPango

$envFile = Join-Path $backend '.env'
if (-not (Test-Path $envFile)) {
    Write-Paso 'Backend: creando .env con claves aleatorias'
    $contenido = Get-Content (Join-Path $backend '.env.example') -Encoding UTF8 | ForEach-Object {
        if ($_ -match '^SECRET_KEY=$')         { "SECRET_KEY=$(New-ClaveAleatoria)" }
        elseif ($_ -match '^JWT_SECRET_KEY=$') { "JWT_SECRET_KEY=$(New-ClaveAleatoria)" }
        else { $_ }
    }
    # UTF-8 sin BOM para que python-dotenv lo lea bien.
    [System.IO.File]::WriteAllLines($envFile, $contenido, (New-Object System.Text.UTF8Encoding($false)))
} else {
    Write-Host '.env ya existe: se conserva.'
}

Write-Paso 'Backend: aplicando migraciones'
Invoke-Comando $venvPy @('-m', 'flask', '--app', 'wsgi', 'db', 'upgrade') $backend

# --- 3. Frontend -------------------------------------------------------------
$nodeModules = Join-Path $frontend 'node_modules'
$lock        = Join-Path $frontend 'package-lock.json'
$marca       = Join-Path $nodeModules '.package-lock.json'
$necesitaNpm = (-not (Test-Path $marca)) -or ((Get-Item $lock).LastWriteTime -gt (Get-Item $marca).LastWriteTime)
if ($necesitaNpm) {
    Write-Paso 'Frontend: npm install'
    Invoke-Comando 'npm.cmd' @('install', '--no-fund', '--no-audit') $frontend
} else {
    Write-Paso 'Frontend: dependencias al día'
}

# --- 4. Pruebas o arranque ---------------------------------------------------
if ($Pruebas) {
    Write-Paso 'Pruebas del backend'
    Invoke-Comando $venvPy @('-m', 'pytest', '-q') $backend
    Write-Paso 'Pruebas del frontend'
    Invoke-Comando 'npm.cmd' @('test') $frontend
    Write-Host "`nTodas las pruebas han pasado." -ForegroundColor Green
    exit 0
}

if ($SoloInstalar) {
    Write-Host "`nInstalación completa. Ejecuta .\arrancar.cmd para arrancar." -ForegroundColor Green
    exit 0
}

Write-Paso 'Arrancando Flask (http://localhost:5000) y Vite (http://localhost:5173)'
$cmdBackend  = "`$Host.UI.RawUI.WindowTitle = 'Encaja - Flask'; Set-Location '$backend'; `$env:FLASK_SKIP_DOTENV = '1'; & '$venvPy' -m flask --app wsgi run --debug --extra-files .env"
$cmdFrontend = "`$Host.UI.RawUI.WindowTitle = 'Encaja - React'; Set-Location '$frontend'; npm.cmd run dev"
Start-Process powershell -ArgumentList '-NoExit', '-ExecutionPolicy', 'Bypass', '-Command', $cmdBackend
Start-Process powershell -ArgumentList '-NoExit', '-ExecutionPolicy', 'Bypass', '-Command', $cmdFrontend

# Espera a que Flask responda antes de abrir el navegador.
$listo = $false
for ($i = 0; $i -lt 30 -and -not $listo; $i++) {
    Start-Sleep -Seconds 1
    try {
        Invoke-RestMethod 'http://localhost:5000/api/health' -TimeoutSec 2 | Out-Null
        $listo = $true
    } catch { }
}
if ($listo) {
    Start-Process 'http://localhost:5173'
    Write-Host "`nEncaja está en marcha. Cierra las dos ventanas para detenerlo." -ForegroundColor Green
} else {
    Write-Host "`nFlask no respondió en 30 s. Revisa la ventana 'Encaja - Flask'." -ForegroundColor Yellow
}
