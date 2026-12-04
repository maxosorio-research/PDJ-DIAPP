# RevisaIA

Prototipo académico de revisión preventiva de certificaciones judiciales del Centro Integrado de Notificaciones Judiciales (CINJ). Lee planillas Excel anonimizadas, aplica controles con reglas y con un modelo de lenguaje local (Ollama), y entrega las alertas a una bandeja de revisión humana. El programa no modifica las certificaciones: cada alerta la confirma o descarta una persona.

## Uso rápido (Windows)

Requisitos: Python 3.14 y, para el análisis semántico, Ollama con el modelo `qwen2.5:7b-instruct`.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m revisaia importar datos_ejemplo\Muestra_sintetica.xlsx
.\.venv\Scripts\python -m revisaia ia
.\.venv\Scripts\python -m revisaia evaluar
```

El dashboard se abre con `Abrir_RevisaIA.cmd`. Las pruebas se ejecutan con `.\.venv\Scripts\python -m unittest`.

| Variable | Uso | Valor por defecto |
|---|---|---|
| `REVISAIA_DATOS` | Carpeta de la base SQLite y del archivo bronze | `datos_piloto` |
| `REVISAIA_MODELO` | Modelo de Ollama | `qwen2.5:7b-instruct` |

## Estructura

| Ruta | Contenido |
|---|---|
| `revisaia/` | Ingesta, controles, análisis con IA, almacenamiento, evaluación y línea de comandos |
| `app/dashboard.py` | Interfaz Streamlit: resumen, ingestas, bandeja y análisis |
| `scripts/` | Registro de la ingesta diaria en el Programador de tareas |
| `datos_ejemplo/` | Muestra sintética de 20 certificaciones ficticias y su generador |
| `tests/` | Pruebas automáticas con datos sintéticos |
| `docs/` | [Uso](docs/USO.md), [arquitectura](docs/ARQUITECTURA.md) y [plan de desarrollo](docs/PLAN_PROGRAMA.md) |

## Datos

Este repositorio es público y solo contiene código, documentación y datos ficticios. Las bases institucionales, la base SQLite y los archivos originales se mantienen fuera del control de versiones; el `.gitignore` funciona como lista de permitidos para impedir que se agreguen por error.
