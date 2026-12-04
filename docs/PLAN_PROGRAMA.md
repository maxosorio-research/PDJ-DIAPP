# RevisaIA · Plan para construir el programa completo

Versión del 04-12-2026. Complementa a [ARQUITECTURA.md](ARQUITECTURA.md), que describe la ingesta y el dashboard del prototipo actual. Este plan agrega lo que falta para cubrir las tareas del proyecto: el catálogo completo de reglas, la evaluación contra la revisión manual y los reportes.

Fuentes: ficha de diseño y factibilidad, `Actividades_por_objetivo.pptx`, hoja REGLAS de `ejemplo base.xlsx`, presentación de la Evaluación 2, chats `c1.txt` y `c2.txt` y el código de `revisaia.py`.

## 1. Tareas del programa y estado actual

| # | Tarea | Origen | Estado en el prototipo |
|---|---|---|---|
| T1 | Leer las exportaciones Excel del CINJ con sus 13 columnas | Ev. 2, lámina 7; hoja INPUT | Parcial: lee ID, glosa, observación y fecha |
| T2 | Seudonimizar al notificador y minimizar los datos | Ficha §9; Ev. 2, lámina 11 | Pendiente |
| T3 | Aplicar las reglas de validación del CINJ | Hoja REGLAS; actividades 1.2, 1.3 y 2.3 | 2 controles de fecha |
| T4 | Analizar la observación con IA local cuando las reglas no bastan | `c2.txt`; Ev. 2, lámina 8 | Coherencia entre glosa y observación (pauta `coherencia-2`) |
| T5 | Bandeja de revisión humana con historial de decisiones | Ficha §9, Responsabilidad | Implementada |
| T6 | Comparar las alertas con la revisión manual y medir desempeño | Actividades 2.2, 2.4 y 2.5; meta de 80 % de concordancia | Parcial: comando `evaluar` con datos sintéticos |
| T7 | Reporte general por tipo de error y campo | Actividad 3.1 | Parcial: gráfico por control |
| T8 | Retroalimentación individual a cada notificador | Actividades 3.2 y 3.3 | Pendiente |
| T9 | Ingesta diaria programada | `ARQUITECTURA.md` | Implementada |

## 2. Arquitectura

```mermaid
flowchart LR
    A[Excel exportado] --> B[Ingesta<br/>bronze + SHA-256]
    B --> C[Normalización<br/>columnas, fechas, códigos]
    C --> D[Seudonimización<br/>notificador → código]
    D --> E[Motor de reglas<br/>reglas.yaml versionado]
    E -->|casos que requieren interpretación| F[IA local<br/>Ollama + Pydantic]
    E --> G[(SQLite<br/>hallazgos)]
    F --> G
    G --> H[Bandeja de revisión]
    H -->|decisiones| G
    G --> I[Evaluación<br/>matriz de confusión]
    R[Referencia manual] --> I
    G --> J[Reportes<br/>general e individual]
```

Principios que se mantienen del prototipo: el original queda intacto en bronze, cada alerta conserva hoja, fila, regla y versión, la IA nunca corrige la certificación y toda alerta pasa por una persona.

Cada regla declara uno de tres métodos, en orden de costo:

- **D · Determinística.** Compara campos estructurados: código, materia, apercibimientos y fechas.
- **T · Texto.** Busca patrones o expresiones en la observación con listas configurables.
- **IA.** Se usa solo cuando el método T no resuelve el caso. La selección queda registrada para separar la cobertura de reglas de la cobertura de IA.

## 3. Catálogo de reglas

Las reglas R01 a R13 vienen de la hoja REGLAS. Las filas «fecha» y «materia laboral fojas y demanda» de esa hoja todavía no tienen criterio.

| ID | Regla | Campos | Método | Observaciones |
|---|---|---|---|---|
| R01 | Apercibimiento en gestión negativa | código, APER 1–4, observación | D + T | Mezcla códigos numéricos (33, 298, 299, 141) con prefijos A y B. Ver pregunta P1. |
| R02 | D11 y D12 en materia penal | código, competencia | D | Códigos no vigentes. Candidata a bloqueo. |
| R03 | Observación incompleta | observación, código | D | Excluye F2 a F5. |
| R04 | Apercibimiento 26 improcedente | código, competencia, APER | D | E1 a E3 en penal exigen APER 26; el resto no debe tenerlo. |
| R05 | Fecha escrita con «/» | observación, código | T | Formato esperado DD-MM-AAAA. |
| R06 | Documento no mencionado | observación, código D/E | T + IA | Resolución, demanda, liquidación, acta u otro documento. |
| R07 | Fecha posterior a la incorporación | observación, fecha de incorporación | D | La regla marca fechas **iguales o posteriores** a la incorporación. El control actual `fecha_posterior.v1` usa la fecha de gestión y solo marca posteriores. Debe ajustarse. |
| R08 | Fecha con 10 o más años de antigüedad | observación, fecha de incorporación | D | Tramitación positiva, todas las materias. |
| R09 | Conserje con número de departamento | observación, código, dirección | T | La exportación de 13 columnas no trae dirección. Ver pregunta P2. |
| R10 | Conserje sin confirmar domicilio o acceso | observación, código D2, D4, D10, D16 | T + IA | |
| R11 | Sin consignación SII o mapas | observación, código A1, A2, A21 | T | SII, cartografía, Google Maps, Mapcity o Waze. La glosa A2 exige dos mapas. |
| R12 | Laboral positiva | observación, código, dirección | T + IA | Fojas, supuestos legales (D9, D10, D14), lugar y dirección. Depende de P2. |
| R13 | Supuestos legales en Familia D16 | observación, competencia, código | T + IA | «confirma», «informa», «vive en el lugar», etc. |
| C01 | Coherencia entre glosa y observación | glosa, observación | IA | Ya implementada (`coherencia-2`). |
| C02 | Fecha ausente o inválida | fecha de certificación | D | Ya implementada (`fecha_gestion.v1`). |
| C03 | Fecha imposible en la observación | observación | D | Propuesta. `extract_dates` ya detecta fechas como 31-02-2025. |

Cobertura frente a los tipos de error de la base de calidad (1.382 observaciones de enero y marzo de 2025, Ev. 2, lámina 9):

| Tipo de error | % | Reglas |
|---|---|---|
| Quién informa o recibe | 27,6 | R10 y R13 solo para algunos códigos. Falta una regla general. |
| Fechas mal escritas | 22,3 | R05, C03 |
| Descripción del inmueble | 7,8 | Sin regla |
| Supuestos legales | 7,5 | R12, R13 |
| Fechas futuras | 7,2 | R07 |
| Código mal usado | 4,9 | R01, R02, R04, C01 |
| Documentos | 4,4 | R06 |
| Hora | 4,4 | Sin regla |
| Otros | 13,9 | — |

Los dos tipos más frecuentes suman 49,9 % y conviene priorizarlos en la actividad 1.3.

## 4. Estructura del repositorio

Estructura objetivo. Los elementos marcados con ✓ existen desde la Fase 0. En esa fase cada componente es un módulo (`ingesta.py`); pasa a ser un paquete (`ingesta/`) cuando crece.

```text
PDJ-DIAPP/
├── README.md                 ✓
├── requirements.txt          ✓ dependencias con versión fija
├── .gitignore                ✓ lista de permitidos: ningún dato institucional
├── Abrir_RevisaIA.cmd        ✓ abre el dashboard con doble clic
├── .env.example              # REVISAIA_DATOS, REVISAIA_MODELO, REVISAIA_CLAVE_SEUDONIMO
├── config/
│   ├── reglas.yaml           # id, nombre, versión, severidad, prioridad, códigos, materias, parámetros
│   ├── codigos.ejemplo.yaml  # estructura de los 45 códigos; el catálogo real queda fuera del repositorio
│   ├── taxonomia.yaml        # tipos de error de la base de calidad ↔ reglas
│   └── pautas/coherencia-2.md
├── revisaia/                 ✓ se ejecuta con `python -m revisaia`
│   ├── cli.py                ✓ importar · diario · ia · evaluar (luego reporte · reglas)
│   ├── config.py             ✓
│   ├── almacenamiento.py     ✓ esquema, migraciones, alertas (luego vistas Gold)
│   ├── ingesta.py            ✓ lectura, bronze, escaneo diario (luego seudonimización)
│   ├── fechas.py             ✓ normalización de fechas y encabezados
│   ├── ia.py                 ✓ cliente Ollama y validación de dictámenes
│   ├── evaluacion.py         ✓ comparación con la muestra (luego métricas y equidad)
│   ├── modelos.py            # Certificacion, Hallazgo (Pydantic)
│   ├── reglas/               # motor.py y un módulo por familia: apercibimientos, codigos,
│   │                         # observacion, fechas, domicilio, laboral, familia
│   └── reportes/             # reporte general y retroalimentación individual
├── app/dashboard.py          ✓ Streamlit
├── scripts/                  ✓ Programar_ingesta.ps1
├── datos_ejemplo/            ✓ solo planillas sintéticas y su generador
├── tests/                    ✓ pruebas con datos sintéticos; luego casos por regla
└── docs/                     ✓ ARQUITECTURA.md, USO.md, este plan (luego catálogo de reglas legible)
```

Se descartó por ahora el diseño `src/` con `pyproject.toml`: exigía instalar el paquete en el entorno, y el dashboard, la tarea programada y las pruebas funcionan igual ejecutándose desde la carpeta del proyecto.

Destino del código anterior (Fase 0, realizada el 04-12-2026):

| Archivo anterior | Destino |
|---|---|
| `revisaia.py` | `revisaia/almacenamiento.py`, `ingesta.py`, `ia.py`, `config.py` y `cli.py` |
| `fechas.py` | `revisaia/fechas.py` |
| `evaluar_muestra.py` | `revisaia/evaluacion.py` y comando `evaluar` |
| `dashboard.py` | `app/dashboard.py` |
| `muestra.py`, `Muestra_sintetica.xlsx` | `datos_ejemplo/` |
| `Programar_ingesta.ps1` | `scripts/` |
| `ARQUITECTURA.md`, `USO_RevisaIA.md`, `PLAN_PROGRAMA.md` | `docs/` (`USO_RevisaIA.md` pasa a `USO.md`) |
| `requirements-revisaia.txt` | `requirements.txt` |

## 5. Contratos entre componentes

**Regla.** Una función pura `evaluar(fila: Certificacion, p: Parametros) -> list[Hallazgo]`, registrada con su id. Los parámetros viven en `reglas.yaml`, de modo que la contraparte pueda ajustar listas de códigos o expresiones sin tocar código (actividades 1.4 y 2.5). Cambiar un parámetro sube la versión de la regla.

**Hallazgo.** `fila`, `regla`, `version`, `metodo` (D, T o IA), `severidad` (advertencia o bloqueo, actividad 1.3), `prioridad`, `campo_afectado`, `evidencia` (fragmento literal) y `motivo`. Si el método es IA, también `modelo` y `pauta`. La restricción única fila + regla + versión evita duplicados al reintentar.

**Seudonimización.** El nombre del notificador se reemplaza en la ingesta por HMAC-SHA256 con una clave local guardada en `.env`. El código es estable entre lotes, lo que permite la retroalimentación individual sin nombres. La tabla de correspondencia, si se necesita, queda solo en el equipo autorizado.

**Evaluación.** La unidad es la combinación certificación × tipo de error. Por regla se calculan verdaderos y falsos positivos, falsos negativos, precisión, sensibilidad, F1, porcentaje de acuerdo y kappa de Cohen. Se agregan tasas de alerta y precisión por materia y zona como control de equidad (Ev. 2, lámina 11).

Hay un límite metodológico. La base de calidad registra errores encontrados, pero no las certificaciones revisadas sin error, y cubre solo lo que alcanzó a revisarse. Sirve para estimar sensibilidad sobre esos casos. Para medir falsas alertas se necesita la muestra revisada manualmente de la actividad 2.2, donde cada certificación quede marcada con o sin error. La meta de 80 % de concordancia de la ficha debe definirse sobre esa muestra.

## 6. Datos y repositorio público

El repositorio `maxosorio-research/PDJ-DIAPP` es **público**. El `.gitignore` funciona como lista de permitidos: solo se versiona código, configuración, documentación y planillas sintéticas de `datos_ejemplo/`. Quedan fuera las bases del CINJ, los PDF, las presentaciones, `datos_piloto/`, `_archivo/`, la carpeta descargada de Drive, los `.sqlite` y `.env`. El catálogo real de códigos y glosas se mantiene local hasta que la contraparte autorice publicarlo.

## 7. Hoja de ruta

| Fase | Fechas | Contenido | Prueba de aceptación |
|---|---|---|---|
| 0 · Repositorio | 4 dic ✓ | Crear la estructura, mover el código sin cambiar su comportamiento, primer push | `python -m revisaia importar` y `python -m revisaia evaluar` sobre la muestra sintética dan el mismo resultado que antes |
| 1 · Esquema y reglas D | 6–8 dic | Lectura de las 13 columnas, seudonimización, motor de reglas, R02, R03, R04, R05, R07, R08 y C03 | Cada regla tiene casos sintéticos positivos y negativos. Cada alerta se rastrea hasta hoja, fila, regla y versión. |
| 2 · Reglas T, IA y evaluación | 8–11 dic | R01, R06, R10, R11 y R13 con patrones e IA de respaldo, taxonomía ↔ reglas, módulo y pestaña de evaluación | Matriz de confusión por regla sobre la muestra revisada. Insumo para las láminas de resultados de la Ev. 2 (12-12). |
| 3 · Ajuste y reportes | 12–15 dic | Ajuste de las reglas con menor desempeño (2.5), reporte general (3.1), formato y ejemplo de retroalimentación individual (3.2 y 3.3) | El reporte individual muestra solo el código seudonimizado. Insumo para la Ev. 3 (15-12). |
| 4 · Cierre | 16–22 dic | Documentación, catálogo de reglas legible, entorno reproducible | El entorno se recrea desde cero y las pruebas pasan. Insumo para el informe final (22-12). |

## 8. Preguntas abiertas para el CINJ y el equipo

- **P1.** ¿Cómo se corresponden los códigos numéricos de R01 (33, 298, 299, 141) con los códigos de letra (A1, D11, E2…)? ¿Cuál de los dos trae la columna ÚLT. CÓD. CERTIF.?
- **P2.** R09 y R12 necesitan la dirección. ¿Puede agregarse a la exportación o se dejan fuera del piloto?
- **P3.** ¿R07 y R08 se comparan siempre con la fecha de incorporación, o con la de certificación cuando falta?
- **P4.** ¿Qué reglas son bloqueo y cuáles advertencia, y con qué prioridad? (actividad 1.3)
- **P5.** ¿Qué criterio tienen las filas «fecha» y «materia laboral fojas y demanda» de la hoja REGLAS?
- **P6.** ¿Cada Excel diario es una foto completa, solo novedades o correcciones? (pendiente desde `ARQUITECTURA.md`)
- **P7.** ¿Quién revisa la muestra de referencia de la actividad 2.2 y de qué tamaño será?
