# RevisaIA

Prototipo académico de revisión preventiva de certificaciones judiciales del Centro Integrado de Notificaciones Judiciales (CINJ). Lee las planillas Excel de certificaciones, seudonimiza al notificador, aplica un catálogo versionado de reglas y un modelo de lenguaje local (Ollama) para los casos que las reglas no resuelven, y entrega las alertas a una bandeja de revisión humana. Mide el desempeño de cada regla contra una revisión manual. El programa no modifica las certificaciones: cada alerta la confirma o descarta una persona.

## Uso rápido (Windows)

Requisitos: Python 3.14 y, para el análisis semántico, Ollama con el modelo `qwen2.5:7b-instruct`.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m revisaia importar datos_ejemplo\Muestra_sintetica.xlsx
.\.venv\Scripts\python -m revisaia importar datos_ejemplo\Muestra_reglas.xlsx
.\.venv\Scripts\python -m revisaia ia
.\.venv\Scripts\python -m revisaia evaluar
.\.venv\Scripts\python -m revisaia evaluar datos_ejemplo\Muestra_reglas.xlsx
.\.venv\Scripts\python -m revisaia reglas
```

El dashboard se abre con `Abrir_RevisaIA.cmd`. Las pruebas se ejecutan con `.\.venv\Scripts\python -m unittest`. El detalle está en [docs/USO.md](docs/USO.md).

Las variables pueden definirse en Windows o en un archivo `.env` (vea [.env.example](.env.example)).

| Variable | Uso | Valor por defecto |
|---|---|---|
| `REVISAIA_DATOS` | Carpeta de la base SQLite y del archivo bronze | `datos_piloto` |
| `REVISAIA_MODELO` | Modelo de Ollama | `qwen2.5:7b-instruct` |
| `REVISAIA_CLAVE_SEUDONIMO` | Clave HMAC para seudonimizar al notificador | se genera en `.env` en la primera importación |

## Estructura

| Ruta | Contenido |
|---|---|
| `revisaia/` | Ingesta, seudonimización, almacenamiento, análisis con IA, taxonomía, evaluación y línea de comandos |
| `revisaia/reglas/` | Motor de reglas y una implementación por regla |
| `config/reglas.toml` | Catálogo de reglas: versión, método, severidad, parámetros y criterio para la IA |
| `config/taxonomia.toml` | Tipos de error de la base de calidad y las reglas que los detectan |
| `app/dashboard.py` | Interfaz Streamlit: resumen, ingestas, bandeja, análisis y evaluación |
| `scripts/` | Registro de la ingesta diaria en el Programador de tareas |
| `datos_ejemplo/` | Muestras sintéticas (4 y 13 columnas) con sus generadores y respuestas esperadas |
| `tests/` | Pruebas automáticas con datos sintéticos |
| `docs/` | [Uso](docs/USO.md), [arquitectura](docs/ARQUITECTURA.md) y [plan de desarrollo](docs/PLAN_PROGRAMA.md) |

## Datos

Este repositorio es público y solo contiene código, documentación y datos ficticios. Las bases institucionales, la base SQLite y los archivos originales se mantienen fuera del control de versiones; el `.gitignore` funciona como lista de permitidos para impedir que se agreguen por error.
