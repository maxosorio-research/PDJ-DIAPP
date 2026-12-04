# RevisaIA · Ingesta diaria y dashboard local

Diseño del prototipo para revisar certificaciones del CINJ. Las fuentes de diseño son los chats c1.txt y c2.txt y el piloto Python de Prueba 2. Las etapas siguientes describen el comportamiento previsto.

```mermaid
flowchart TD
    A[Carga manual] --> C[Registrar entrega]
    B[Programador diario de Windows] --> D[Buscar Excel listos en la carpeta de entrada]
    D --> C
    C --> E[Bronze · Excel original y JSONL por fila]
    E --> F[Silver · Normalización y reglas CINJ]
    F --> G[Selección de observaciones para análisis semántico]
    G --> H[Ollama local y validación con Pydantic]
    F --> I[(SQLite · Resultados y trazabilidad)]
    H --> I
    I --> J[Streamlit · Bandeja de revisión]
    J --> K[Decisiones humanas]
    K --> I
    I --> L[Gold · Vistas SQL para el dashboard]
```

## Entradas y ejecución

El programa tendrá dos puntos de entrada. La carga manual desde Streamlit entregará el archivo a la misma función de registro que el comando diario. El Programador de tareas de Windows invocará el comando incluso cuando el dashboard esté cerrado. La carpeta, el horario y la zona horaria serán configurables. Para el piloto se propone America/Santiago.

1. **Descubrimiento.** En cada ejecución, buscar todos los Excel pendientes, incluidos los de días anteriores. El productor publicará cada archivo mediante un cambio de nombre al terminar la copia o mediante una señal de entrega acordada. El importador ignorará temporales de Office y archivos todavía en transferencia.
2. **Registro.** Copiar el Excel completo al archivo local Bronze, calcular su SHA-256 y registrar la entrega con una restricción única por fuente y huella. Dos entregas con el mismo contenido desde la misma fuente remiten al mismo lote. Un Excel corregido con el mismo nombre y distinto contenido constituye una nueva versión.
3. **Procesamiento.** Un trabajador reclama el lote en una transacción, conserva el vínculo hoja–fila y procesa por bloques. Cada etapa guarda su avance. Una ejecución interrumpida puede retomar el trabajo pendiente. Las escrituras de hallazgos serán únicas por fila, control y versión de análisis para evitar duplicados al reintentar.
4. **Fallos.** Un Excel ilegible o sin columnas obligatorias queda registrado para revisión con el motivo. Si Ollama está fuera de servicio, se conservan los controles determinísticos y se reintenta únicamente el análisis semántico pendiente. Una respuesta inválida del modelo se reintenta hasta tres veces; después el caso pasa a revisión humana. La bitácora distingue una ejecución sin entregas de una ejecución fallida.

## Almacenamiento y consultas

| Entidad | Responsabilidad |
|---|---|
| Ejecuciones de ingesta | Disparador, inicio, fin, estado y número de archivos descubiertos, nuevos, repetidos y rechazados. |
| Lotes y filas de origen | Fuente, huella, fecha de corte, ruta del original y referencia exacta a cada fila. |
| Certificaciones y versiones | Identificador institucional, valores normalizados y procedencia. Si dos entregas se solapan, conservar el historial y aplicar el criterio de vigencia acordado con el CINJ. |
| Análisis y alertas | Estado por etapa, regla o modelo utilizado, versión de pauta, evidencia y vínculo con la fila analizada. |
| Revisiones humanas | Confirmación, descarte o reclasificación con fecha, revisor y motivo. Cada decisión queda en el historial. |
| Vistas Gold | Consultas por fecha, tipo de error, lote y estado de revisión. Para indicadores de certificaciones, contar identificadores vigentes distintos. Los indicadores de actividad de ingesta sí cuentan entregas. |

Antes de activar indicadores acumulados se debe identificar si cada Excel contiene novedades, correcciones o una fotografía completa. Esa decisión determina cómo seleccionar la versión vigente y cómo interpretar registros ausentes. Mientras se confirma, el dashboard puede informar por lote.

## Interfaz gráfica en Streamlit

- **Resumen.** Mostrar la fecha de corte de los datos, la última ejecución correcta y la cobertura de reglas y de IA por separado. Para IA, mostrar casos completados sobre casos seleccionados e indicar cuántos siguen pendientes.
- **Ingestas.** Mostrar próximos horarios configurados, historial de ejecuciones, archivos incorporados o repetidos y motivos de rechazo. Permitir la carga manual y el reintento de una etapa pendiente mediante el mismo servicio.
- **Bandeja.** Filtrar por lote, tipo de error, prioridad y estado. Al abrir un caso, mostrar código, glosa, evidencia y origen de la alerta. Guardar la resolución del revisor.
- **Análisis.** Mostrar la evolución de errores confirmados y el desglose por campo o tipo. La vista individual usa el identificador seudonimizado del notificador. La muestra de referencia alimenta la evaluación de falsas alertas y errores omitidos.

La interfaz consultará vistas SQL y enviará acciones al servicio de revisión. La actualización de la pantalla solo relee el estado persistido. El archivo original tendrá acceso restringido y el modelo recibirá los campos seudonimizados necesarios para cada control.

## Secuencia de implementación y pruebas de aceptación

1. Encapsular la extracción, las reglas y la consulta local del piloto existente. Procesar un Excel manualmente y rastrear una alerta hasta su fila de origen.
2. Incorporar registro de lotes, trabajador y comando de ingesta. Probar dos ejecuciones simultáneas, un archivo repetido, un archivo corregido y la recuperación tras una interrupción.
3. Construir el dashboard sobre SQLite. Comprobar que una revisión cambia los indicadores correspondientes y que un fallo de Ollama se muestra como análisis pendiente.
4. Con la carpeta de entrega y el horario confirmados, configurar el disparador diario. Verificar la ingesta con la interfaz cerrada y la recuperación de entregas tras un día sin ejecución.
