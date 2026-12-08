# RevisaIA · Plan para construir el programa completo

Versión del 08-12-2026. Complementa a [ARQUITECTURA.md](ARQUITECTURA.md), que describe el programa construido, y a [CATALOGO_REGLAS.md](CATALOGO_REGLAS.md), que detalla los criterios de cada regla. Este plan registra cómo se cubrieron las tareas del proyecto, en qué fase, y las preguntas que siguen abiertas.

Fuentes: ficha de diseño y factibilidad, `Actividades_por_objetivo.pptx`, hoja REGLAS de `ejemplo base.xlsx`, presentación de la Evaluación 2, chats `c1.txt` y `c2.txt` y el código de `revisaia.py`.

## 1. Tareas del programa y estado actual

| # | Tarea | Origen | Estado en el prototipo |
|---|---|---|---|
| T1 | Leer las exportaciones Excel del CINJ con sus 13 columnas | Ev. 2, lámina 7; hoja INPUT | Implementada (Fase 1) |
| T2 | Seudonimizar al notificador y minimizar los datos | Ficha §9; Ev. 2, lámina 11 | Implementada: HMAC-SHA256 con clave local (Fase 1) |
| T3 | Aplicar las reglas de validación del CINJ | Hoja REGLAS; actividades 1.2, 1.3 y 2.3 | Motor y catálogo versionado; R02, R03, R04, R05, R07, R08 y C02 a C04 (Fase 1); R01, R06, R10, R11 y R13 (Fase 2). Faltan R09 y R12 (P2). |
| T4 | Analizar la observación con IA local cuando las reglas no bastan | `c2.txt`; Ev. 2, lámina 8 | Coherencia entre glosa y observación (pauta `coherencia-2`) y consultas de R06, R10, R13 y C06 cuando sus términos no resuelven el caso (pauta `consulta-1`, Fase 2) |
| T5 | Bandeja de revisión humana con historial de decisiones | Ficha §9, Responsabilidad | Implementada |
| T6 | Comparar las alertas con la revisión manual y medir desempeño | Actividades 2.2, 2.4 y 2.5; meta de 80 % de concordancia | Matriz por regla y por tipo de error, kappa y equidad; comando `evaluar` y pestaña Evaluación (Fase 2), con las discrepancias caso a caso (Fase 3). Falta la muestra revisada (P7). |
| T7 | Reporte general por tipo de error y campo | Actividad 3.1 | Implementado: Excel por tipo de error, regla, campo, competencia y zona; comando `reporte` y pestaña Reportes (Fase 3) |
| T8 | Retroalimentación individual a cada notificador | Actividades 3.2 y 3.3 | Implementado: HTML imprimible por código seudonimizado, solo con alertas confirmadas, y ejemplo en `datos_ejemplo` (Fase 3). Ver P12. |
| T9 | Ingesta diaria programada | `ARQUITECTURA.md` | Implementada |

## 2. Arquitectura

```mermaid
flowchart LR
    A[Excel exportado] --> B[Ingesta<br/>bronze + SHA-256]
    B --> C[Normalización<br/>columnas, fechas, códigos]
    C --> D[Seudonimización<br/>notificador → código]
    D --> E[Motor de reglas<br/>reglas.toml versionado]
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
- **IA.** Se usa solo cuando el método T no resuelve el caso. La selección queda registrada para separar la cobertura de reglas de la cobertura de IA: el caso queda en la tabla `consultas` y, si la IA confirma el error, la alerta lleva método IA. Con `respaldo_ia = false` la regla alerta esos casos directamente con método T.

## 3. Catálogo de reglas

Las reglas R01 a R13 vienen de la hoja REGLAS. Las filas «fecha» y «materia laboral fojas y demanda» de esa hoja todavía no tienen criterio. Las marcadas con ✓ están implementadas en `revisaia/reglas/` y declaradas en `config/reglas.toml`. Tramitación positiva significa códigos D y E, según el catálogo de glosas.

| ID | Regla | Campos | Método | Observaciones |
|---|---|---|---|---|
| R01 ✓ | Apercibimiento en gestión negativa | código, APER 1–4, observación | D + T | Mezcla códigos numéricos (33, 298, 299, 141) con prefijos A y B. Ver pregunta P1. Alerta si hay apercibimiento (D), una frase de entrega no negada o el nombre de un documento (T). Ver pregunta P11. |
| R02 ✓ | D11 y D12 en materia penal | código, competencia | D | Códigos no vigentes. Candidata a bloqueo. |
| R03 ✓ | Observación incompleta | observación, código | D | Excluye F2 a F5. Se considera incompleta si no tiene ninguna palabra de tres o más letras distintas de una sola letra repetida («...», «x», «123», «xxxx»). |
| R04 ✓ | Apercibimiento 26 improcedente | código, competencia, APER | D | E1 a E3 en penal exigen APER 26; el resto no debe tenerlo. Se reconoce el 26 en cualquiera de las columnas APERCIBIMIENTO 1–4. Ver pregunta P8. |
| R05 ✓ | Fecha escrita con «/» | observación, código | T | Formato esperado DD-MM-AAAA. También detecta «29/05» sin año. |
| R06 ✓ | Documento no mencionado | observación, código D/E | T + IA | Lista de documentos en `[comun]`, compartida con R01. Sin coincidencias, decide la IA. No se aplica a observaciones sin palabras, que ya marca R03. La «coherencia temporal» de la hoja la cubren R07 y R08. |
| R07 ✓ | Fecha posterior a la incorporación | observación, fecha de incorporación | D | Marca fechas **iguales o posteriores** a la incorporación. Desde la v2 (Fase 3) ignora la fecha de un evento futuro: «cita», «audiencia», «comparecer» u otro término de `eventos_futuros` a lo más 30 caracteres antes de la fecha. Así desaparece la falsa alerta de una citación futura en la base de ejemplo. «Citación» no está en la lista porque suele nombrar el documento. Ver P13. |
| R08 ✓ | Fecha con 10 o más años de antigüedad | observación, fecha de incorporación | D | Tramitación positiva, todas las materias. |
| R09 | Conserje con número de departamento | observación, código, dirección | T | La exportación de 13 columnas no trae dirección. Ver pregunta P2. |
| R10 ✓ | Conserje sin confirmar domicilio o acceso | observación, código D2, D4, D10, D16 | T + IA | Se aplica solo si la observación menciona al conserje. Exige las dos constancias, confirmación y negativa de acceso; si falta alguna, decide la IA. Ver pregunta P10. |
| R11 ✓ | Sin consignación SII o mapas | observación, código A1, A2, A21 | T | SII, cartografía, Google Maps, Mapcity o Waze. La glosa A2 exige dos mapas distintos. Ver pregunta P9. |
| R12 | Laboral positiva | observación, código, dirección | T + IA | Fojas, supuestos legales (D9, D10, D14), lugar y dirección. Depende de P2. |
| R13 ✓ | Supuestos legales en Familia D16 | observación, competencia, código | T + IA | Expresiones de la hoja: «confirma», «informa», «información entregada por», «vive en el lugar», «supuestos legales». Sin coincidencias, decide la IA. |
| C01 ✓ | Coherencia entre glosa y observación | glosa, observación | IA | Pauta `coherencia-2`. Sus alertas usan los controles `contradiccion`, `ambiguo` y `sin_dictamen`. Desde la Fase 3 no se evalúan las observaciones sin palabras, que ya marca R03: el modelo las declaraba ambiguas. Con qwen2.5:7b-instruct queda una falsa contradicción en `Muestra_reglas` (una búsqueda fallida que «recorre la calle completa»); ajustar la pauta conviene hacerlo con la muestra revisada (P7). |
| C02 ✓ | Fecha ausente o inválida | fecha de certificación | D | Antes `fecha_gestion.v1`. |
| C03 ✓ | Fecha imposible en la observación | observación | D | Fechas como 31-02-2025. |
| C04 ✓ | Fecha posterior a la certificación | observación, fecha de certificación | D | Antes `fecha_posterior.v1`. Respaldo de R07: se aplica cuando falta la fecha de incorporación o el código no es de tramitación positiva, para no duplicar alertas. Ver pregunta P3. |
| C05 ✓ | Fecha escrita sin separadores | observación | T | Ocho dígitos que forman una fecha válida, como 16012025, en todos los códigos. No marca los precedidos por RUT, RIT, causa, teléfono u otro término de la lista ni los que llevan dígito verificador. Agregada tras la Fase 4 para el tipo «fechas mal escritas». |
| C06 ✓ | Entrega a una persona sin indicar quién recibe | glosa, observación, código | T + IA | Tramitación positiva cuya glosa indica entrega a una persona («persona adulta», «mayor de edad», «entregué copia a») o cuyo código está en la lista. Sin nombre, parentesco ni función de quien recibe, decide la IA. No se aplica a la notificación por cédula. La lista de códigos queda vacía hasta P14. |

Cobertura frente a los tipos de error de la base de calidad (1.382 observaciones de enero y marzo de 2025, Ev. 2, lámina 9):

| Tipo de error | % | Reglas |
|---|---|---|
| Quién informa o recibe | 27,6 | R10, R13 y C06. C06 depende de que la glosa o la lista de códigos indique entrega a una persona (P14). |
| Fechas mal escritas | 22,3 | R05, C02, C03, C05 |
| Descripción del inmueble | 7,8 | Sin regla |
| Supuestos legales | 7,5 | R13 (R12 pendiente de P2) |
| Fechas futuras | 7,2 | R07, C04 |
| Código mal usado | 4,9 | R01, R02, R04, C01 |
| Documentos | 4,4 | R06 |
| Hora | 4,4 | Sin regla |
| Otros | 13,9 | R03, R08, R11 |

Los dos tipos más frecuentes suman 49,9 % y conviene priorizarlos en la actividad 1.3. Esta correspondencia está en `config/taxonomia.toml`: el Análisis la usa para agrupar las alertas y la evaluación, para medir por tipo de error.

## 4. Estructura del repositorio

Estructura objetivo. Los elementos marcados con ✓ existen. Cada componente es un módulo (`ingesta.py`) y pasa a ser un paquete (`ingesta/`) cuando crece, como ocurrió con `reglas/`.

```text
PDJ-DIAPP/
├── README.md                 ✓
├── requirements.txt          ✓ dependencias directas con versión fija
├── requirements-lock.txt     ✓ versiones exactas de todas las dependencias
├── .gitignore                ✓ lista de permitidos: ningún dato institucional
├── Abrir_RevisaIA.cmd        ✓ abre el dashboard con doble clic
├── .env.example              ✓ REVISAIA_DATOS, REVISAIA_MODELO, REVISAIA_CLAVE_SEUDONIMO
├── config/
│   ├── reglas.toml           ✓ id, nombre, versión, método, severidad, campo, parámetros y criterio_ia
│   ├── taxonomia.toml        ✓ tipos de error de la base de calidad ↔ reglas
│   └── codigos.ejemplo.toml  # no se hizo: el catálogo real de códigos queda fuera del repositorio
├── revisaia/                 ✓ se ejecuta con `python -m revisaia`
│   ├── cli.py                ✓ importar · diario · ia · evaluar · reglas · reporte · catalogo
│   ├── catalogo.py           ✓ genera docs/CATALOGO_REGLAS.md
│   ├── config.py             ✓ variables de entorno y .env
│   ├── almacenamiento.py     ✓ esquema, migraciones, alertas (luego vistas Gold)
│   ├── ingesta.py            ✓ lectura de las 13 columnas, bronze, escaneo diario
│   ├── seudonimo.py          ✓ HMAC-SHA256 del notificador
│   ├── modelos.py            ✓ Certificacion, Hallazgo, Consulta
│   ├── fechas.py             ✓ normalización de fechas y encabezados
│   ├── ia.py                 ✓ cliente Ollama, pautas coherencia-2 y consulta-1, validación
│   ├── taxonomia.py          ✓ tipos de error ↔ reglas
│   ├── evaluacion.py         ✓ matriz por regla y por tipo, kappa, equidad, discrepancias
│   ├── reglas/               ✓ motor.py, comun.py y un módulo por familia: codigos, observacion,
│   │                         #   fechas, domicilio, familia (luego laboral)
│   └── reportes/             ✓ reporte general (Excel) y retroalimentación individual (HTML)
├── app/dashboard.py          ✓ Streamlit
├── scripts/                  ✓ Instalar.ps1 y Programar_ingesta.ps1
├── datos_ejemplo/            ✓ planillas sintéticas de 4 y 13 columnas con sus generadores
├── tests/                    ✓ pruebas con datos sintéticos y casos positivos y negativos por regla
└── docs/                     ✓ ARQUITECTURA.md, USO.md, CATALOGO_REGLAS.md y este plan
```

Se descartó por ahora el diseño `src/` con `pyproject.toml`: exigía instalar el paquete en el entorno, y el dashboard, la tarea programada y las pruebas funcionan igual ejecutándose desde la carpeta del proyecto. Por el mismo motivo la configuración usa TOML, que Python 3.14 lee sin dependencias, en lugar de YAML.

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

**Regla.** Una función pura `funcion(c: Certificacion, p: parametros) -> None | (evidencia, motivo) | Duda`, registrada con `@regla("R07")`. El motor agrega el identificador, la versión, el método, la severidad y el campo que declara `config/reglas.toml`, y construye el `Hallazgo`. Una regla con partes de distinto método devuelve el método como tercer elemento (R01). `Duda` indica que los términos no permiten decidir: si la regla declara `respaldo_ia`, el motor crea una `Consulta` con su `criterio_ia`; si no, alerta con método T. Los parámetros viven en ese archivo, de modo que la contraparte pueda ajustar listas de códigos, términos o expresiones sin tocar código (actividades 1.4 y 2.5); la tabla `[comun]` define la tramitación positiva, la gestión negativa y los documentos para todas. Cambiar un parámetro sube la versión de la regla. El motor valida el catálogo al cargarlo: una regla sin implementación, una implementación fuera del catálogo, un método o severidad desconocidos, una expresión regular inválida o un respaldo de IA sin criterio rechazan la importación con su motivo. En `Certificacion`, un campo vale None si la planilla no trae la columna, y la regla que lo necesita no se aplica.

**Consulta.** Caso pendiente para la IA en la tabla `consultas`: fila, regla, versión, evidencia y motivo de la duda, y el criterio vigente al importar. La etapa `ia` responde con la pauta `consulta-1` y un esquema Pydantic (cumple, evidencia literal, motivo). Si no cumple, crea la alerta con método IA y el control de la regla. Estados: Pendiente, Cumple, Incumple y Sin dictamen.

**Hallazgo.** `regla`, `version`, `metodo` (D, T o IA), `severidad` (advertencia o bloqueo, actividad 1.3), `campo`, `evidencia` (fragmento literal) y `motivo`. Se guarda en `alertas` con `control = regla.vVersión`. La hoja está en `lotes` y la fila en `filas`. Si el método es IA, el modelo y la pauta quedan en la fila. La restricción única fila + control evita duplicados al reintentar. La prioridad se agregará cuando se responda P4.

**Seudonimización.** El nombre del notificador se reemplaza en la ingesta por `N-` y los 10 primeros caracteres hexadecimales de HMAC-SHA256, con una clave local guardada en `.env`. La clave se genera en la primera importación con notificadores. El nombre se normaliza (sin tildes, mayúsculas ni espacios repetidos), así que el código es estable entre lotes y permite la retroalimentación individual sin nombres. Cada lote guarda una huella de la clave: si la clave cambia, la importación se rechaza para no mezclar códigos. El Excel original conserva los nombres en bronze, que debe tener acceso restringido. La tabla de correspondencia, si se necesita, queda solo en el equipo autorizado.

**Evaluación.** La unidad es la combinación certificación × regla, o certificación × tipo de error. La referencia es una hoja Referencia con la columna ID y «Reglas esperadas» o «Tipos de error». Por regla y por tipo se calculan verdaderos y falsos positivos, falsos negativos, verdaderos negativos, precisión, sensibilidad, F1, porcentaje de acuerdo y kappa de Cohen, y se separan las alertas de reglas de las de IA. Una consulta sin resolver queda como pendiente y no se cuenta. Se agregan tasas de alerta, precisión y sensibilidad por materia y zona como control de equidad (Ev. 2, lámina 11). Disponible en el comando `evaluar` y en la pestaña Evaluación, con descarga en CSV.

Hay un límite metodológico. La base de calidad registra errores encontrados, pero no las certificaciones revisadas sin error, y cubre solo lo que alcanzó a revisarse. Sirve para estimar sensibilidad sobre esos casos. Para medir falsas alertas se necesita la muestra revisada manualmente de la actividad 2.2, donde cada certificación quede marcada con o sin error. La meta de 80 % de concordancia de la ficha debe definirse sobre esa muestra.

## 6. Datos y repositorio público

El repositorio `maxosorio-research/PDJ-DIAPP` es **público**. El `.gitignore` funciona como lista de permitidos: solo se versiona código, configuración, documentación y planillas sintéticas de `datos_ejemplo/`. Quedan fuera las bases del CINJ, los PDF, las presentaciones, `datos_piloto/`, `_archivo/`, la carpeta descargada de Drive, los `.sqlite` y `.env`. El catálogo real de códigos y glosas se mantiene local hasta que la contraparte autorice publicarlo.

## 7. Hoja de ruta

| Fase | Fechas | Contenido | Prueba de aceptación |
|---|---|---|---|
| 0 · Repositorio | 4 dic ✓ | Crear la estructura, mover el código sin cambiar su comportamiento, primer push | `python -m revisaia importar` y `python -m revisaia evaluar` sobre la muestra sintética dan el mismo resultado que antes |
| 1 · Esquema y reglas D | 4 dic ✓ | Lectura de las 13 columnas, seudonimización, motor de reglas, R02, R03, R04, R05, R07, R08, C03 y C04 | Cada regla tiene casos sintéticos positivos y negativos (`tests/test_reglas.py` y `Muestra_reglas.xlsx`). Cada alerta se rastrea hasta hoja, fila, regla y versión. |
| 2 · Reglas T, IA y evaluación | 5 dic ✓ | R01, R06, R10, R11 y R13 con términos e IA de respaldo, taxonomía ↔ reglas, módulo y pestaña de evaluación | Matriz de confusión por regla sobre la muestra revisada. Probada con `Muestra_reglas.xlsx`; falta la muestra revisada por personas (P7). Insumo para las láminas de resultados de la Ev. 2 (12-12). |
| 3 · Ajuste y reportes | 8 dic ✓ | Ajuste de las reglas con menor desempeño (2.5), reporte general (3.1), formato y ejemplo de retroalimentación individual (3.2 y 3.3) | El reporte individual muestra solo el código seudonimizado (prueba `test_retroalimentacion_muestra_solo_el_codigo_propio`). Ajustes: R07 v2 y C01 sin observaciones vacías; en la base de ejemplo ya no queda la falsa alerta de R07. El ajuste con datos reales espera la muestra revisada (P7). Insumo para la Ev. 3 (15-12). |
| 4 · Cierre | 8 dic ✓ | Documentación, catálogo de reglas legible, entorno reproducible | El entorno se recrea desde cero y las pruebas pasan: `scripts\Instalar.ps1` en una copia limpia del repositorio instaló `requirements-lock.txt` y pasaron las 96 pruebas. `ARQUITECTURA.md` describe ahora el programa construido. Insumo para el informe final (22-12). |

## 8. Preguntas abiertas para el CINJ y el equipo

- **P1.** ¿Cómo se corresponden los códigos numéricos de R01 (33, 298, 299, 141) con los códigos de letra (A1, D11, E2…)? ¿Cuál de los dos trae la columna ÚLT. CÓD. CERTIF.?
- **P2.** R09 y R12 necesitan la dirección. ¿Puede agregarse a la exportación o se dejan fuera del piloto?
- **P3.** ¿R07 y R08 se comparan siempre con la fecha de incorporación, o con la de certificación cuando falta?
- **P4.** ¿Qué reglas son bloqueo y cuáles advertencia, y con qué prioridad? (actividad 1.3)
- **P5.** ¿Qué criterio tienen las filas «fecha» y «materia laboral fojas y demanda» de la hoja REGLAS?
- **P6.** ¿Cada Excel diario es una foto completa, solo novedades o correcciones? (pendiente desde `ARQUITECTURA.md`)
- **P7.** ¿Quién revisa la muestra de referencia de la actividad 2.2 y de qué tamaño será?
- **P8.** ¿Cómo aparece el apercibimiento 26 en las columnas APERCIBIMIENTO 1–4 de la exportación: «26», «ART. 26 CPP», «SI» en una columna propia u otra forma? La hoja REGLAS habla de «APER 26 = SI», pero la base de ejemplo trae esas columnas vacías. R04 busca hoy el número 26 en ellas (parámetro `patron_apercibimiento`).
- **P9.** En R11, ¿«la glosa A2 exige dos mapas» significa dos herramientas distintas (por ejemplo Google Maps y Mapcity)? ¿El SII cuenta como una de ellas? Hoy se exigen dos mapas distintos y el SII no cuenta como mapa.
- **P10.** En R10, ¿deben constar las dos cosas, que el conserje confirmó el domicilio y que se negó el acceso, o basta una? Hoy se exigen ambas.
- **P11.** En R01, ¿una gestión negativa no puede nombrar el documento en ningún caso, por ejemplo «se concurre para notificar la demanda»? Hoy se alerta, siguiendo la hoja REGLAS al pie de la letra.
- **P12.** ¿La retroalimentación individual se entrega con cada lote o por período, por ejemplo mensual? Un reporte por período necesita saber si cada Excel es una foto completa (P6), para no contar dos veces una certificación. ¿Quién revisa las alertas en la Bandeja antes de entregarla?
- **P13.** En R07, ¿qué otras expresiones anuncian un evento futuro en las observaciones (por ejemplo «agenda», «plazo», «vence»)? Hoy la lista es conservadora para no ocultar fechas de documentos mal escritas.
- **P14.** ¿Qué códigos de tramitación positiva corresponden a una entrega a una persona distinta del notificado y exigen indicar quién recibe? ¿Qué dicen sus glosas? C06 se activa hoy solo por la glosa («persona adulta», «mayor de edad», «entregué copia a»); en la base de ejemplo todas las filas son D2 por cédula y no le corresponde.
