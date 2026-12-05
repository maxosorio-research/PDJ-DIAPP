"""Utilidades que comparten las reglas."""
from datetime import date

from revisaia.fechas import extract_dates, normalized


def es_positiva(codigo, p):
    """Tramitación positiva: códigos que comienzan con los prefijos de [comun]."""
    return bool(codigo) and codigo.startswith(tuple(p["prefijos_positivos"]))


def pertenece(valor, opciones):
    """Compara sin distinguir mayúsculas ni espacios repetidos."""
    return normalized(valor) in {normalized(o) for o in opciones}


def fechas_validas(texto):
    return [d for d in extract_dates(texto) if d["fecha"]]


def dma(fecha_iso):
    """2026-06-01 → 01-06-2026, el formato que usan las certificaciones."""
    return date.fromisoformat(fecha_iso).strftime("%d-%m-%Y")


def restar_anios(fecha, anios):
    try:
        return fecha.replace(year=fecha.year - anios)
    except ValueError:  # 29 de febrero en un año no bisiesto
        return fecha.replace(year=fecha.year - anios, day=28)
