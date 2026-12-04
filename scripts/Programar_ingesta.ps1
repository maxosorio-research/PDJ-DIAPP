param([Parameter(Mandatory)][datetime]$Hora, [Parameter(Mandatory)][string]$Carpeta)
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
$ruta = (Resolve-Path -LiteralPath $Carpeta).Path
$python = (Resolve-Path -LiteralPath (Join-Path $raiz '.venv\Scripts\python.exe')).Path
$accion = New-ScheduledTaskAction -Execute $python -WorkingDirectory $raiz -Argument ('-m revisaia diario "{0}"' -f $ruta)
$inicio = New-ScheduledTaskTrigger -Daily -At $Hora
$opciones = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'RevisaIA - Ingesta diaria' -Action $accion -Trigger $inicio -Settings $opciones -Description 'Procesa las planillas anonimizadas y analiza las observaciones con Ollama local.'
