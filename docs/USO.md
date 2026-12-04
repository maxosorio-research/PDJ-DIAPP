# RevisaIA en Windows

Abra **Abrir_RevisaIA.cmd**. El dashboard usa la base SQLite de la carpeta `datos_piloto` y escucha en la interfaz de red local de bucle invertido. Use la pestaña Ingestas para importar un Excel anonimizado. La aplicación espera una hoja con ID, observación y fecha de gestión o última certificación. Para comparar el relato con el resultado también necesita una columna de glosa. Lee la primera hoja compatible.

## Prueba con datos ficticios

La planilla `datos_ejemplo\Muestra_sintetica.xlsx` tiene veinte filas y una hoja Referencia con las respuestas esperadas. Son diez escenarios repetidos con distintos identificadores para comprobar el procesamiento por fila. La comparación mide el funcionamiento en estos ejemplos. La evaluación institucional requiere una muestra independiente revisada por personas.

Ejecute desde PowerShell en la carpeta del proyecto:

```powershell
.\.venv\Scripts\python -m revisaia importar datos_ejemplo\Muestra_sintetica.xlsx
.\.venv\Scripts\python -m revisaia ia
.\.venv\Scripts\python -m revisaia evaluar
```

`evaluar` usa la muestra sintética si no se indica otra planilla con hoja Referencia.

El modelo predeterminado es qwen2.5:7b-instruct. Ollama debe estar activo en el equipo. El argumento `--modelo` o la variable REVISAIA_MODELO permite seleccionar otro modelo instalado. La IA recibe la glosa y la observación tal como aparecen en la planilla. Prepare datos anonimizados antes de importarlos. La aplicación guarda el archivo original, el JSONL y las decisiones de revisión en disco local. REVISAIA_DATOS permite elegir otro directorio y mantener el piloto separado de la demostración.

## Ingesta diaria

El comando siguiente escanea la carpeta de entrada y luego procesa los casos pendientes. Publique las planillas con extensión temporal y cámbiela a .xlsx al terminar la copia. Una entrega corregida constituye otro lote. Consulte cada lote por separado.

```powershell
.\.venv\Scripts\python -m revisaia diario .\datos_piloto\entrada
```

Para programar la ejecución, elija la carpeta definitiva y el horario local de Windows. El ejemplo registra la tarea para la cuenta actual, que debe tener acceso a la carpeta y a Ollama durante la ejecución.

```powershell
.\scripts\Programar_ingesta.ps1 -Hora '08:30' -Carpeta '.\datos_piloto\entrada'
```

El historial de Ingestas registra archivos repetidos, escaneos vacíos y rechazos con su motivo, tanto de la carga manual como del escaneo diario. Una nueva ejecución reintenta el análisis pendiente. Cuando el modelo entrega una respuesta inválida, la fila gasta un intento. Tras tres intentos queda como Sin dictamen y pasa a la bandeja con el control sin_dictamen para revisión manual. Si Ollama no responde o agota el tiempo de espera, por ejemplo porque otro programa lo ocupa, la ejecución se detiene y la fila conserva sus intentos. El dashboard distingue las filas revisadas por reglas de aquellas que tienen un dictamen del modelo. La bandeja conserva el historial de confirmaciones, descartes y reclasificaciones.

Para recrear el entorno use Python 3.14, ejecute `python -m venv .venv` y luego `.\.venv\Scripts\python -m pip install -r requirements.txt`. Los comandos se ejecutan desde la carpeta del proyecto. Las pruebas automáticas se corren con `.\.venv\Scripts\python -m unittest`.

