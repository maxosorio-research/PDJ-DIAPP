"""Utilidades que comparten las reglas."""
from datetime import date
from functools import lru_cache
import re
import unicodedata

from revisaia.fechas import extract_dates, normalized

# Una negación inmediatamente antes del término lo anula: «no se deja», «nadie recibe».
NEGACION = re.compile(r"\b(?:no|sin|ni|nunca|nadie)\s+(?:(?:se|le|lo|la|les|los|las|me)\s+)*$")


def es_positiva(codigo, p):
    """Tramitación positiva: códigos que comienzan con los prefijos de [comun]."""
    return bool(codigo) and codigo.startswith(tuple(p["prefijos_positivos"]))


def es_negativa(codigo, p):
    """Gestión negativa o en tramitación: códigos o prefijos de [comun]."""
    return bool(codigo) and (codigo in p["codigos_negativos"]
                             or codigo.startswith(tuple(p["prefijos_negativos"])))


def plano(texto):
    """Minúsculas sin tildes, con un carácter por cada carácter del original."""
    return "".join(unicodedata.normalize("NFD", ch.lower())[0] for ch in texto)


@lru_cache(maxsize=256)
def _expresion(terminos):
    """Un término es una palabra o frase; con «*» final acepta cualquier terminación.
    Sin «*» acepta el plural en -s o -es."""
    partes = []
    for termino in terminos:
        base = re.escape(plano(termino.strip().rstrip("*"))).replace(r"\ ", r"\s+")
        partes.append(base + (r"\w*" if termino.strip().endswith("*") else r"(?:e?s)?"))
    return re.compile(r"(?<!\w)(?:" + "|".join(partes) + r")(?!\w)")


def posiciones(texto, terminos, negables=False):
    """Inicio y fin de cada coincidencia con algún término, sin importar tildes ni mayúsculas.
    Con negables=True se descartan las precedidas por una negación."""
    terminos = tuple(t for t in terminos if t.strip())
    if not texto or not terminos:
        return []
    llano = plano(texto)
    return [(m.start(), m.end()) for m in _expresion(terminos).finditer(llano)
            if not (negables and NEGACION.search(llano[max(0, m.start() - 30):m.start()]))]


def buscar(texto, terminos, negables=False):
    """Fragmentos literales del texto que coinciden con algún término."""
    return [texto[i:j] for i, j in posiciones(texto, terminos, negables)]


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
