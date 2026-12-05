"""Reglas sobre el texto de la observación."""
import re

from revisaia.reglas.comun import es_positiva
from revisaia.reglas.motor import regla

# Una palabra tiene al menos tres letras y no repite una sola letra («xxx» no cuenta).
PALABRA = re.compile(r"[^\W\d_]{3,}")


@regla("R03")
def observacion_incompleta(c, p):
    if c.codigo in p["excluir_codigos"]:
        return None
    texto = c.observacion.strip()
    palabras = [w for w in PALABRA.findall(texto) if len(set(w.casefold())) > 1]
    if not texto:
        return "(vacía)", "Observación vacía."
    if len(palabras) < p["minimo_palabras"]:
        return texto, "La observación no contiene palabras que describan la diligencia."
    return None


@regla("R05")
def fecha_con_barra(c, p):
    if not es_positiva(c.codigo, p):
        return None
    encontradas = [m.group(0) for m in re.finditer(p["patron"], c.observacion)]
    if encontradas:
        return ", ".join(encontradas), "Fecha escrita con «/». El formato esperado es DD-MM-AAAA."
    return None
