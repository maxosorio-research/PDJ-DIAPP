# Crea el entorno de RevisaIA desde cero y comprueba que funciona.
#
#   .\scripts\Instalar.ps1             crea .venv si no existe e instala las versiones exactas
#   .\scripts\Instalar.ps1 -Recrear    borra .venv y lo crea de nuevo
#
# No toca datos_piloto ni el archivo .env.
param([switch]$Recrear)
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz
$venv = Join-Path $raiz '.venv'
$python = Join-Path $venv 'Scripts\python.exe'

if ($Recrear -and (Test-Path $venv)) {
    Write-Host 'Borrando .venv'
    Remove-Item -Recurse -Force $venv
}
if (-not (Test-Path $python)) {
    Write-Host 'Creando .venv con Python 3.14'
    if (Get-Command py -ErrorAction SilentlyContinue) { & py -3.14 -m venv $venv }
    else { & python -m venv $venv }
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el entorno. Instale Python 3.14 desde python.org.' }
}
$version = & $python -c "import sys; print('%d.%d' % sys.version_info[:2])"
if ($version -ne '3.14') { throw "El entorno usa Python $version; se necesita 3.14. Use -Recrear." }

Write-Host 'Instalando dependencias (requirements-lock.txt)'
& $python -m pip install --disable-pip-version-check -q -r requirements-lock.txt
if ($LASTEXITCODE -ne 0) { throw 'Falló la instalación de dependencias.' }

Write-Host 'Comprobando el catálogo de reglas'
& $python -m revisaia reglas | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'El catálogo de reglas tiene un error.' }

Write-Host 'Ejecutando las pruebas'
& $python -m unittest -q
if ($LASTEXITCODE -ne 0) { throw 'Hay pruebas que fallan.' }

$modelo = & $python -c "from revisaia import config; print(config.MODEL)"
try {
    $tags = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5
    if ($tags.models.name -contains $modelo) { Write-Host "Ollama activo con el modelo $modelo" }
    else { Write-Warning "Ollama está activo pero falta el modelo. Instálelo con: ollama pull $modelo" }
} catch {
    Write-Warning "Ollama no responde. Las reglas funcionan igual; para la IA instale Ollama y ejecute: ollama pull $modelo"
}
Write-Host 'Listo. Abra el dashboard con Abrir_RevisaIA.cmd'
