# RevisaIA en Windows

Abra **Abrir_RevisaIA.cmd**. El dashboard usa la base SQLite de la carpeta `datos_piloto` y escucha en la interfaz de red local de bucle invertido. Use la pestaña Ingestas para importar un Excel. Lee la primera hoja que tenga ID, observación y fecha de gestión o de última certificación.

## Planilla de entrada

La exportación del CINJ trae 13 columnas: ID, COMPETENCIA, APERCIBIMIENTO 1 a 4, NOTIFICADOR, ÚLT. CÓD. CERTIF., GLOSA CÓDIGO CERTIFICACIÓN, OBSERVACIÓN, FECHA ÚLTIMA CERTIFICACIÓN, FECHA INCORPORACIÓN y ZONA. Los encabezados se reconocen sin importar tildes, mayúsculas ni separadores. Solo ID, observación y fecha son obligatorias. Una regla que necesita una columna ausente no se aplica. Por ejemplo, sin COMPETENCIA no se revisan R02 ni R04.

**Seudonimización.** Al importar, el nombre del notificador se reemplaza por un código como `N-3F9A0C12B7`, calculado con HMAC-SHA256 y una clave local. Ni la base ni el JSONL guardan el nombre. El Excel original queda intacto en `datos_piloto\bronze`, por lo que esa carpeta debe tener acceso restringido. La clave está en el archivo `.env` del proyecto. Si no existe, la primera importación con notificadores la genera. Respalde el `.env`: con otra clave los códigos cambian, y el programa rechaza la importación para no asignar dos códigos a la misma persona. El análisis con IA recibe solo la glosa y la observación.

## Reglas

El catálogo está en `config\reglas.toml`. Cada regla declara versión, método (D determinística, T texto, IA), severidad, campo afectado y sus parámetros, por ejemplo los códigos, las competencias o las listas de términos que busca en la observación. Los términos no distinguen tildes ni mayúsculas, aceptan el plural, y con «*» al final aceptan cualquier terminación. Se pueden ajustar ahí sin modificar el código. Después de cambiar un parámetro, suba la versión de la regla: cada alerta guarda la regla y la versión que la generaron. El catálogo legible de todas las reglas está en `docs\CATALOGO_REGLAS.md`. Para comprobar que el catálogo y la taxonomía son válidos:

```powershell
.\.venv\Scripts\python -m revisaia reglas
```

Cada regla trae también una `orientacion`: cómo corregir el error, en el lenguaje de la retroalimentación individual. Cambiarla no cambia la detección ni exige subir la versión.

Las reglas se aplican al importar. Un lote ya importado conserva las alertas de la versión con que se revisó. Si el catálogo tiene un error, la importación se rechaza y el motivo aparece en el historial de Ingestas.

| Regla | Qué revisa |
|---|---|
| R01 | Gestión negativa (códigos A, B, 33, 298, 299 y 141) con apercibimiento marcado, o cuya observación nombra el documento o describe una entrega («entregué», «dejé») |
| R02 | Código D11 o D12 en materia penal |
| R03 | Observación vacía o sin palabras (excluye F2 a F5) |
| R04 | En penal, E1 a E3 sin apercibimiento 26, u otro código con ese apercibimiento |
| R05 | Tramitación positiva con una fecha escrita con «/» |
| R06 · IA | Tramitación positiva que no nombra el documento notificado |
| R07 | Tramitación positiva con una fecha igual o posterior a la incorporación, salvo la de un evento futuro («se cita… el 10-06-2026», «audiencia del…») |
| R08 | Tramitación positiva con una fecha de 10 años o más antes de la incorporación |
| R10 · IA | D2, D4, D10 o D16 con conserje, sin indicar que confirmó el domicilio y que se negó el acceso |
| R11 | A1, A2 o A21 sin consignar SII, cartografía o mapas; A2 exige dos mapas distintos |
| R13 · IA | Familia D16 sin indicar quién confirma o informa los supuestos legales |
| C01 | Coherencia entre glosa y observación (IA, comando `ia`). No se evalúa si la observación no tiene palabras: ese caso lo marca R03 |
| C02 | Fecha de certificación ausente o inválida |
| C03 | Fecha inexistente en la observación, como 31-02-2026 |
| C04 | Fecha posterior a la certificación, cuando R07 no se puede aplicar |
| C05 | Fecha escrita sin separadores, como 16012025 (no marca RUT, RIT, teléfonos ni números con dígito verificador) |
| C06 · IA | Tramitación positiva cuya glosa indica entrega a una persona («persona adulta», «mayor de edad»), sin indicar quién recibe |

**Respaldo con IA.** Las reglas marcadas con IA buscan primero sus términos. Si los encuentran, el caso queda resuelto sin IA. Si no, el caso queda como consulta pendiente y el comando `ia` (o el botón de Ingestas) le pregunta al modelo local si la observación cumple el criterio escrito en `criterio_ia`. Si no lo cumple, se crea la alerta con método IA y la misma versión de la regla. Con `respaldo_ia = false` esos casos se alertan directamente con método T, sin esperar a la IA. Las consultas siguen las mismas reglas de reintento que la coherencia: tres respuestas inválidas dejan la alerta para revisión manual, y si Ollama no responde quedan pendientes.

**Tipos de error.** `config\taxonomia.toml` agrupa las reglas en los tipos de error de la base de calidad (quién informa o recibe, fechas mal escritas, documentos…). El Análisis muestra las alertas por tipo, y la evaluación acepta una revisión manual marcada por tipo de error.

## Prueba con datos ficticios

`datos_ejemplo\Muestra_sintetica.xlsx` tiene veinte filas con cuatro columnas y una hoja Referencia con las respuestas esperadas de fecha y de IA. `datos_ejemplo\Muestra_reglas.xlsx` tiene las 13 columnas y casos positivos y negativos de cada regla. Su hoja Referencia indica qué reglas marcaría una persona en cada fila («Reglas esperadas») y cuáles se derivan a la IA («Consultas IA»). Ambas miden el funcionamiento en estos ejemplos. La evaluación institucional requiere una muestra independiente revisada por personas.

Ejecute desde PowerShell en la carpeta del proyecto:

```powershell
.\.venv\Scripts\python -m revisaia importar datos_ejemplo\Muestra_sintetica.xlsx
.\.venv\Scripts\python -m revisaia importar datos_ejemplo\Muestra_reglas.xlsx
.\.venv\Scripts\python -m revisaia ia
.\.venv\Scripts\python -m revisaia evaluar
.\.venv\Scripts\python -m revisaia evaluar datos_ejemplo\Muestra_reglas.xlsx
```

`evaluar` sin ruta compara la muestra de cuatro columnas. Con una planilla cuya hoja Referencia trae la columna ID y «Reglas esperadas» o «Tipos de error», entrega la matriz de confusión por regla y por tipo de error: verdaderos y falsos positivos, falsos negativos, verdaderos negativos, casos que esperan a la IA, precisión, sensibilidad, F1 y kappa de Cohen. Las reglas se escriben por su identificador (R01, C03) y los tipos por su nombre, separados por comas. Si la hoja Referencia está en otra planilla que la de certificaciones, se busca el lote más reciente que contiene todos sus ID; `--lote` permite indicar el comienzo del hash. Una regla esperada que el programa no implementa, como R12, aparece como error omitido.

La pestaña Evaluación del dashboard hace lo mismo para el lote elegido, agrega el control de equidad por competencia y zona y permite descargar la tabla por regla en CSV. Para la muestra revisada de la actividad 2.2 basta una planilla con las columnas ID y Reglas esperadas (o Tipos de error), con una fila por certificación revisada, incluidas las que no tienen errores.

Tanto el comando como la pestaña listan las **discrepancias** caso a caso: cada falsa alerta y cada omisión con su ID, regla y evidencia. Son el punto de partida para ajustar los términos y parámetros del catálogo (actividad 2.5). Después de un ajuste, suba la versión de la regla, importe otra vez la planilla de certificaciones y repita la evaluación.

## Reportes

El comando siguiente genera, para el último lote o el que indique `--lote`, el reporte general en Excel y un informe de retroalimentación por notificador. Se guardan en `datos_piloto\reportes\<lote>` o en la carpeta de `--salida`. Contienen datos institucionales: no los guarde en una carpeta versionada.

```powershell
.\.venv\Scripts\python -m revisaia reporte
```

- **Reporte general** (actividad 3.1): una hoja por tipo de error, regla, campo, competencia y zona, más el detalle de cada alerta. Cuenta como vigentes las alertas que nadie descartó en la Bandeja y separa las confirmadas, para distinguir lo detectado de lo validado. No identifica notificadores.
- **Retroalimentación individual** (actividades 3.2 y 3.3): un HTML imprimible por código seudonimizado, con lo que más se repite, cómo corregirlo y las certificaciones afectadas con el fragmento de la observación. Compara con el promedio del equipo sin mostrar otros códigos. Solo cuenta las alertas confirmadas o reclasificadas en la Bandeja, para no devolver falsas alertas; `--incluir-pendientes` genera un borrador marcado como tal.

La pestaña Reportes del dashboard muestra lo mismo y permite descargar ambos. `datos_ejemplo\Reporte_general_ejemplo.xlsx` y `datos_ejemplo\Retroalimentacion_ejemplo.html` son un ejemplo con la muestra sintética y una revisión simulada; se regeneran con `datos_ejemplo\ejemplo_reportes.py`.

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

El historial de Ingestas registra archivos repetidos, escaneos vacíos y rechazos con su motivo, tanto de la carga manual y del comando `importar` como del escaneo diario. Una nueva ejecución reintenta el análisis pendiente: primero la coherencia y luego las consultas de reglas. `--limite` cuenta ambos tipos de caso. Cuando el modelo entrega una respuesta inválida, la fila gasta un intento. Tras tres intentos queda como Sin dictamen y pasa a la bandeja con el control sin_dictamen para revisión manual. Si Ollama no responde o agota el tiempo de espera, por ejemplo porque otro programa lo ocupa, la ejecución se detiene y la fila conserva sus intentos. El dashboard distingue las filas revisadas por reglas de aquellas que tienen un dictamen del modelo. La bandeja muestra la regla, su versión, la severidad y el campo de cada alerta, y conserva el historial de confirmaciones, descartes y reclasificaciones.

Una base creada por una versión anterior se actualiza sola al abrirla: agrega las columnas y la tabla de consultas nuevas y renombra los controles antiguos (`fecha_gestion.v1` pasa a C02.v1 y `fecha_posterior.v1` a C04.v1) sin perder las decisiones.

## Instalación y mantenimiento

Para crear o recrear el entorno instale Python 3.14 y ejecute desde la carpeta del proyecto:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\Instalar.ps1
```

El script crea `.venv` si no existe, instala las versiones exactas de `requirements-lock.txt`, comprueba el catálogo, corre las pruebas e informa si Ollama tiene el modelo configurado. Con `-Recrear` borra `.venv` y lo crea de nuevo. No toca `datos_piloto` ni el `.env`. `requirements.txt` lista solo las dependencias directas; si las actualiza, regenere el archivo de versiones exactas con `.\.venv\Scripts\python -m pip freeze` y vuelva a correr las pruebas.

Las pruebas automáticas se corren con `.\.venv\Scripts\python -m unittest`. Las muestras sintéticas se regeneran con `datos_ejemplo\muestra.py` y `datos_ejemplo\muestra_reglas.py`, y el ejemplo de reportes con `datos_ejemplo\ejemplo_reportes.py`.

**Catálogo legible.** `docs\CATALOGO_REGLAS.md` resume cada regla, sus parámetros, el criterio para la IA y la orientación al notificador. Se genera desde `config\reglas.toml` y `config\taxonomia.toml` con `.\.venv\Scripts\python -m revisaia catalogo`. Después de cambiar cualquiera de los dos, regénerelo: una prueba falla si quedó desactualizado.
