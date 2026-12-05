"""Rutas y parámetros: variables de entorno o, en su defecto, el archivo .env del proyecto."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"


def leer_env(ruta=None):
    """Lee pares NOMBRE=valor de un .env; ignora comentarios y líneas vacías."""
    try:
        lineas = Path(ruta or ENV).read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return {}
    valores = {}
    for linea in lineas:
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            nombre, valor = linea.split("=", 1)
            valores[nombre.strip()] = valor.strip().strip("\"'")
    return valores


def ajuste(nombre, defecto=None):
    """La variable de entorno tiene prioridad sobre el .env."""
    return os.environ.get(nombre) or leer_env().get(nombre) or defecto


def _carpeta(valor):
    ruta = Path(valor)
    return ruta if ruta.is_absolute() else ROOT / ruta


DATA = _carpeta(ajuste("REVISAIA_DATOS", "datos_piloto"))
MODEL = ajuste("REVISAIA_MODELO", "qwen2.5:7b-instruct")
MUESTRA = ROOT / "datos_ejemplo" / "Muestra_sintetica.xlsx"
MUESTRA_REGLAS = ROOT / "datos_ejemplo" / "Muestra_reglas.xlsx"
REGLAS = ROOT / "config" / "reglas.toml"
TAXONOMIA = ROOT / "config" / "taxonomia.toml"
