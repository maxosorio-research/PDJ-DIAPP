# RevisaIA · Arquitectura

Describe el programa tal como está construido al cierre del proyecto (diciembre de 2026). El uso diario está en [USO.md](USO.md), los criterios de cada regla en [CATALOGO_REGLAS.md](CATALOGO_REGLAS.md) y la hoja de ruta con las preguntas abiertas en [PLAN_PROGRAMA.md](PLAN_PROGRAMA.md).

```mermaid
flowchart TD
    A[Carga manual en el dashboard<br/>o comando importar] --> C[Registro del lote<br/>SHA-256]
    B[Programador de tareas<br/>comando diario] --> C
    C --> D[Bronze<br/>Excel original y JSONL]
    C --> E[Lectura de las 13 columnas<br/>seudonimización del notificador]
    E --> F[Motor de reglas<br/>config/reglas.toml]
    F -->|alertas D y T| G[(SQLite)]
    F -->|consultas de R06, R10, R13, C06| G
    G --> H[Etapa IA · Ollama local<br/>C01 y consultas]
    H -->|alertas IA| G
    G --> I[Bandeja · decisiones humanas]
    I --> G
    G --> J[Evaluación contra<br/>la revisión manual]
    G --> K[Reporte general<br/>y retroalimentación individual]
```

## Componentes

| Módulo | Responsabilidad |
|---|---|
| `revisaia/ingesta.py` | Lee la primera hoja con ID, observación y fecha; reconoce los encabezados sin importar tildes ni separadores; guarda el original y un JSONL seudonimizado en `bronze/<hash>`; aplica las reglas y registra cada entrega, repetida o rechazada, en la bitácora. El comando `diario` recorre una carpeta de entrada. |
| `revisaia/seudonimo.py` | Reemplaza el nombre del notificador por `N-` y 10 caracteres de HMAC-SHA256 con una clave local (`.env`). Cada lote guarda una huella de la clave para impedir que se mezclen códigos. |
| `revisaia/reglas/` | Motor y una función pura por regla. El catálogo TOML declara versión, método, severidad, campo, parámetros, criterio para la IA y orientación; el motor lo valida al cargarlo y rechaza la importación si tiene errores. |
| `revisaia/ia.py` | Cliente de Ollama con salida validada por Pydantic y evidencia literal obligatoria. Coherencia entre glosa y observación (C01, pauta `coherencia-2`) y consultas de las reglas con `respaldo_ia` (pauta `consulta-1`). Tres respuestas inválidas dejan el caso para revisión manual; si Ollama no responde, los casos siguen pendientes. |
| `revisaia/almacenamiento.py` | Esquema SQLite (WAL) y migración de bases anteriores. |
| `revisaia/taxonomia.py` | Tipos de error de la base de calidad y las reglas que los detectan (`config/taxonomia.toml`). |
| `revisaia/evaluacion.py` | Matriz de confusión por regla y por tipo de error, kappa, equidad por competencia y zona, y discrepancias caso a caso. |
| `revisaia/reportes/` | Reporte general en Excel y retroalimentación individual en HTML. |
| `revisaia/catalogo.py` | Genera el catálogo legible de reglas. |
| `revisaia/cli.py` | Comandos `importar`, `diario`, `ia`, `evaluar`, `reglas`, `reporte` y `catalogo`. |
| `app/dashboard.py` | Streamlit: Resumen, Ingestas, Bandeja, Análisis, Evaluación y Reportes. |

## Datos

| Tabla | Contenido |
|---|---|
| `lotes` | Hash del Excel, archivo, hoja, fecha de importación y huella de la clave de seudonimización. |
| `filas` | Una fila por certificación del lote: campos normalizados, notificador seudonimizado y estado de la coherencia (Pendiente, Completada, Sin dictamen o No evaluable). |
| `alertas` | Regla, versión, método (D, T o IA), severidad, campo, evidencia literal y motivo. Única por fila y control (`R07.v2`), lo que evita duplicados al reintentar. |
| `consultas` | Casos que los términos de una regla no resolvieron, con el criterio vigente al importar. Estados: Pendiente, Cumple, Incumple y Sin dictamen. |
| `decisiones` | Historial de confirmaciones, descartes y reclasificaciones con revisor, fecha y fundamento. La vista `bandeja` toma la última. |
| `ingestas` | Bitácora de entregas importadas, repetidas, rechazadas y escaneos diarios. |

La base y el archivo bronze viven en `datos_piloto` (o en `REVISAIA_DATOS`), fuera del control de versiones. Un lote importado conserva las alertas de la versión del catálogo con que se revisó; para aplicar una regla ajustada se importa otra vez la planilla, que crea otro lote si el archivo cambió.

## Principios

- **La persona decide.** El programa no modifica las certificaciones. Cada alerta pasa por la Bandeja y la retroalimentación individual solo usa las confirmadas.
- **Trazabilidad.** Cada alerta conserva lote, hoja, fila, regla, versión, método y evidencia; las de IA, además, modelo y pauta.
- **Costo creciente.** Primero las reglas determinísticas y de texto; la IA solo para la coherencia y para los casos que los términos no resuelven. La evaluación separa las alertas de reglas de las de IA.
- **Minimización.** El notificador se seudonimiza antes de guardar cualquier fila; la IA recibe solo el código de certificación, la glosa y la observación; el reporte general no identifica notificadores y el individual muestra solo el código propio.
- **Configuración sin código.** Términos, códigos, criterios y orientaciones se ajustan en TOML; cambiar un criterio sube la versión de la regla.

## Límites conocidos

- Los reportes y la evaluación son por lote. Un indicador acumulado por período necesita saber si cada Excel diario es una foto completa, solo novedades o correcciones (P6 y P12).
- R09 y R12 necesitan la dirección, que la exportación de 13 columnas no trae (P2).
- Todas las reglas son advertencias hasta que el CINJ defina cuáles bloquean (P4).
- El desempeño se midió con muestras sintéticas. La meta de 80 % de concordancia debe medirse con la muestra revisada por personas (P7).
