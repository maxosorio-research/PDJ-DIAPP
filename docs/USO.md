# RevisaIA en Windows

Abra **Abrir_RevisaIA.cmd**. El dashboard usa la base SQLite de la carpeta `datos_piloto` y escucha en la interfaz de red local de bucle invertido. Use la pestaña Ingestas para importar un Excel. Lee la primera hoja que tenga ID, observación y fecha de gestión o de última certificación.

## Planilla de entrada

La exportación del CINJ trae 13 columnas: ID, COMPETENCIA, APERCIBIMIENTO 1 a 4, NOTIFICADOR, ÚLT. CÓD. CERTIF., GLOSA CÓDIGO CERTIFICACIÓN, OBSERVACIÓN, FECHA ÚLTIMA CERTIFICACIÓN, FECHA INCORPORACIÓN y ZONA. Los encabezados se reconocen sin importar tildes, mayúsculas ni separadores. Solo ID, observación y fecha son obligatorias. Una regla que necesita una columna ausente no se aplica. Por ejemplo, sin COMPETENCIA no se revisan R02 ni R04.

**Seudonimización.** Al importar, el nombre del notificador se reemplaza por un código como `N-3F9A0C12B7`, calculado con HMAC-SHA256 y una clave local. Ni la base ni el JSONL guardan el nombre. El Excel original queda intacto en `datos_piloto\bronze`, por lo que esa carpeta debe tener acceso restringido. La clave está en el archivo `.env` del proyecto. Si no existe, la primera importación con notificadores la genera. Respalde el `.env`: con otra clave los códigos cambian, y el programa rechaza la importación para no asignar dos códigos a la misma persona. El análisis con IA recibe solo la glosa y la observación.

## Reglas

El catálogo está en `config\reglas.toml`. Cada regla declara versión, método (D determinística, T texto, IA), severidad, campo afectado y sus parámetros, por ejemplo los códigos o las competencias a los que se aplica. Se pueden ajustar ahí sin modificar el código. Después de cambiar un parámetro, suba la versión de la regla: cada alerta guarda la regla y la versión que la generaron. Para comprobar que el catálogo es válido:

```powershell
.\.venv\Scripts\python -m revisaia reglas
```

Las reglas se aplican al importar. Un lote ya importado conserva las alertas de la versión con que se revisó. Si el catálogo tiene un error, la importación se rechaza y el motivo aparece en el historial de Ingestas.

| Regla | Qué revisa |
|---|---|
| R02 | Código D11 o D12 en materia penal |
| R03 | Observación vacía o sin palabras (excluye F2 a F5) |
| R04 | En penal, E1 a E3 sin apercibimiento 26, u otro código con ese apercibimiento |
| R05 | Tramitación positiva con una fecha escrita con «/» |
| R07 | Tramitación positiva con una fecha igual o posterior a la incorporación |
| R08 | Tramitación positiva con una fecha de 10 años o más antes de la incorporación |
| C01 | Coherencia entre glosa y observación (IA, comando `ia`) |
| C02 | Fecha de certificación ausente o inválida |
| C03 | Fecha inexistente en la observación, como 31-02-2026 |
| C04 | Fecha posterior a la certificación, cuando R07 no se puede aplicar |

## Prueba con datos ficticios

`datos_ejemplo\Muestra_sintetica.xlsx` tiene veinte filas con cuatro columnas y una hoja Referencia con las respuestas esperadas de fecha y de IA. `datos_ejemplo\Muestra_reglas.xlsx` tiene las 13 columnas y un caso positivo y uno negativo por regla; su hoja Referencia indica qué reglas debe activar cada fila. Ambas miden el funcionamiento en estos ejemplos. La evaluación institucional requiere una muestra independiente revisada por personas.

Ejecute desde PowerShell en la carpeta del proyecto:

```powershell
.\.venv\Scripts\python -m revisaia importar datos_ejemplo\Muestra_sintetica.xlsx
.\.venv\Scripts\python -m revisaia importar datos_ejemplo\Muestra_reglas.xlsx
.\.venv\Scripts\python -m revisaia ia
.\.venv\Scripts\python -m revisaia evaluar
```

`evaluar` usa la muestra sintética si no se indica otra planilla con hoja Referencia.

El modelo predeterminado es qwen2.5:7b-instruct. Ollama debe estar activo en el equipo. El argumento `--modelo` o la variable REVISAIA_MODELO permite seleccionar otro modelo instalado. La aplicación guarda el archivo original, el JSONL y las decisiones de revisión en disco local. REVISAIA_DATOS permite elegir otro directorio y mantener el piloto separado de la demostración. Ambas variables pueden definirse también en `.env` (vea `.env.example`).

## Ingesta diaria

El comando siguiente escanea la carpeta de entrada y luego procesa los casos pendientes. Publique las planillas con extensión temporal y cámbiela a .xlsx al terminar la copia. Una entrega corregida constituye otro lote. Consulte cada lote por separado.

```powershell
.\.venv\Scripts\python -m revisaia diario .\datos_piloto\entrada
```

Para programar la ejecución, elija la carpeta definitiva y el horario local de Windows. El ejemplo registra la tarea para la cuenta actual, que debe tener acceso a la carpeta y a Ollama durante la ejecución.

```powershell
.\scripts\Programar_ingesta.ps1 -Hora '08:30' -Carpeta '.\datos_piloto\entrada'
```

El historial de Ingestas registra archivos repetidos, escaneos vacíos y rechazos con su motivo, tanto de la carga manual y del comando `importar` como del escaneo diario. Una nueva ejecución reintenta el análisis pendiente. Cuando el modelo entrega una respuesta inválida, la fila gasta un intento. Tras tres intentos queda como Sin dictamen y pasa a la bandeja con el control sin_dictamen para revisión manual. Si Ollama no responde o agota el tiempo de espera, por ejemplo porque otro programa lo ocupa, la ejecución se detiene y la fila conserva sus intentos. El dashboard distingue las filas revisadas por reglas de aquellas que tienen un dictamen del modelo. La bandeja muestra la regla, su versión, la severidad y el campo de cada alerta, y conserva el historial de confirmaciones, descartes y reclasificaciones.

Una base creada por una versión anterior se actualiza sola al abrirla: agrega las columnas nuevas y renombra los controles antiguos (`fecha_gestion.v1` pasa a C02.v1 y `fecha_posterior.v1` a C04.v1) sin perder las decisiones.

Para recrear el entorno use Python 3.14, ejecute `python -m venv .venv` y luego `.\.venv\Scripts\python -m pip install -r requirements.txt`. Los comandos se ejecutan desde la carpeta del proyecto. Las pruebas automáticas se corren con `.\.venv\Scripts\python -m unittest`. Las muestras sintéticas se regeneran con `datos_ejemplo\muestra.py` y `datos_ejemplo\muestra_reglas.py`.
