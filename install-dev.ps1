# MCDX CLI – installazione di mcdx su Windows (senza WSL)
#
#   irm https://github.com/memcodex/mcdx/releases/latest/download/install-dev.ps1 | iex
#   powershell -ExecutionPolicy Bypass -File install-dev.ps1 [-Archivio mcdx-dev.tar.gz]
#
# Installa in %LOCALAPPDATA%\mcdx (strumenti di MCDX Sites e un ambiente Python suo) e il comando mcdx
# (aggiunto al PATH dell'utente). Nessun privilegio di amministratore, nessun dato inviato a nessuno.
# Servono Python 3.9+ (python.org o Microsoft Store), OpenSSH (già in Windows 10/11) e Git for Windows.
# Per toglierlo: elimina %LOCALAPPDATA%\mcdx e %APPDATA%\mcdx, e la voce dal PATH dell'utente.
param(
  [string]$Archivio = "",
  [string]$Url = "https://github.com/memcodex/mcdx/releases/latest/download/mcdx-dev.tar.gz"
)
$ErrorActionPreference = "Stop"

function Ok($m) { Write-Host "==> $m" -ForegroundColor Green }
function Avviso($m) { Write-Host "!! $m" -ForegroundColor Yellow }
function Muori($m) { Write-Host "Errore: $m" -ForegroundColor Red; exit 1 }

# Python: il launcher py, poi python
$py = $null
foreach ($c in @(@("py", "-3"), @("python"))) {
  try {
    $exe = $c[0]; $arg = @($c | Select-Object -Skip 1)
    & $exe @arg -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" 2>$null
    if ($LASTEXITCODE -eq 0) { $py = $c; break }
  } catch {}
}
if (-not $py) { Muori "Serve Python 3.9 o più recente: https://www.python.org/downloads/ (spunta 'Add python.exe to PATH')." }
if (-not (Get-Command ssh -ErrorAction SilentlyContinue)) { Avviso "Manca OpenSSH: serve solo per collegarsi al server (Impostazioni → Sistema → Funzionalità facoltative → Client OpenSSH). I comandi sul computer funzionano anche senza." }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Avviso "Manca Git for Windows: serve per pubblicare i siti con git (https://git-scm.com)." }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { Avviso "Manca Node.js: serve per provare e compilare i progetti Astro (https://nodejs.org)." }
if (-not (Get-Command tar -ErrorAction SilentlyContinue)) { Muori "Manca tar (c'è da Windows 10 1803 in poi)." }

$dest = Join-Path $env:LOCALAPPDATA "mcdx"
$nuova = "$dest.nuova"
$tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("mcdx-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
try {
  if (-not $Archivio) {
    Ok "Scarico mcdx"
    $Archivio = Join-Path $tmp "mcdx-dev.tar.gz"
    Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $Archivio
  }
  if (-not (Test-Path $Archivio)) { Muori "Archivio non trovato: $Archivio" }
  if (Test-Path $nuova) { Remove-Item -Recurse -Force $nuova }
  New-Item -ItemType Directory -Force -Path $nuova | Out-Null
  tar -xzf $Archivio -C $nuova --strip-components=1
  if ($LASTEXITCODE -ne 0 -or -not (Test-Path (Join-Path $nuova "mcdx.py"))) { Muori "Archivio non valido." }

  # aggiornamento: l'ambiente Python già pronto si tiene (niente pypi.org)
  $vecchio = Join-Path $dest "venv\Scripts\python.exe"
  $tieni = $false
  if (Test-Path $vecchio) { & $vecchio -c "import bs4, yaml" 2>$null; $tieni = ($LASTEXITCODE -eq 0) }
  if (-not $tieni) {
    Ok "Preparo l'ambiente Python (BeautifulSoup, PyYAML)"
    $exe = $py[0]; $arg = @($py | Select-Object -Skip 1)
    & $exe @arg -m venv (Join-Path $nuova "venv")
    if ($LASTEXITCODE -ne 0) { Muori "Ambiente Python non creato." }
    $vpy = Join-Path $nuova "venv\Scripts\python.exe"
    & $vpy -m pip install -q --disable-pip-version-check beautifulsoup4 pyyaml
    if ($LASTEXITCODE -ne 0) { Muori "Installazione di BeautifulSoup e PyYAML non riuscita (pypi.org raggiungibile?)." }
  } else {
    Ok "Ambiente Python già pronto: lo tengo"
    Move-Item (Join-Path $dest "venv") (Join-Path $nuova "venv")
  }

  if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
  Move-Item $nuova $dest
  $bin = Join-Path $dest "bin"
  New-Item -ItemType Directory -Force -Path $bin | Out-Null
  # il comando: mcdx.cmd chiama il Python dell'ambiente (il percorso finale, dopo lo spostamento)
  Set-Content -Encoding ASCII -Path (Join-Path $bin "mcdx.cmd") -Value "@echo off`r`nset PYTHONUTF8=1`r`n`"$dest\venv\Scripts\python.exe`" `"$dest\mcdx.py`" %*"
  # lo stesso comando per Git Bash (che non usa i .cmd senza estensione): script sh con percorsi a barre
  $d = $dest -replace '\\', '/'
  [System.IO.File]::WriteAllText((Join-Path $bin "mcdx"), "#!/bin/sh`nexport PYTHONUTF8=1`nexec `"$d/venv/Scripts/python.exe`" `"$d/mcdx.py`" `"`$@`"`n")

  $path = [Environment]::GetEnvironmentVariable("Path", "User")
  if (-not (($path -split ";") -contains $bin)) {
    [Environment]::SetEnvironmentVariable("Path", (($path.TrimEnd(";") + ";" + $bin).TrimStart(";")), "User")
    Avviso "Aggiunto $bin al PATH: apri un nuovo terminale per usare mcdx."
  }
  $env:Path = "$env:Path;$bin"
  Ok ("Installato: " + (& (Join-Path $bin "mcdx.cmd") version | Select-Object -First 1))
  Write-Host ""
  Write-Host "  Poi:  mcdx server add studio admin@ip-del-tuo-server"
  Write-Host "        mcdx template il-template\ sito\   e   mcdx push dominio.it sito\"
} finally {
  Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
}
