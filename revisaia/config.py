"""Rutas y parámetros, configurables con variables de entorno."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("REVISAIA_DATOS", ROOT / "datos_piloto"))
MODEL = os.environ.get("REVISAIA_MODELO", "qwen2.5:7b-instruct")
MUESTRA = ROOT / "datos_ejemplo" / "Muestra_sintetica.xlsx"
