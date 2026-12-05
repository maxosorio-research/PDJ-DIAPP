"""Reglas sobre el texto de la observación."""
import re

from revisaia.reglas.comun import buscar, es_positiva
from revisaia.reglas.motor import Duda, regla

# Una palabra tiene al menos tres letras y no repite una sola letra («xxx» no cuenta).
PALABRA = re.compile(r"[^\W\d_]{3,}")


def tiene_palabras(texto, minimo=1):
    return len([w for w in PALABRA.findall(texto or "") if len(set(w.casefold())) > 1]) >= minimo


@regla("R03")
def observacion_incompleta(c, p):
    if c.codigo in p["excluir_codigos"]:
        return None
    texto = c.observacion.strip()
    if not texto:
        return "(vacía)", "Observación vacía."
    if not tiene_palabras(texto, p["minimo_palabras"]):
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


@regla("R06")
def documento_no_mencionado(c, p):
    """La tramitación positiva indica qué documento se notificó. Si ningún término de la lista
    aparece, la IA decide si la observación lo nombra con otras palabras."""
    if not es_positiva(c.codigo, p) or not tiene_palabras(c.observacion):
        return None  # una observación vacía ya la marca R03
    if buscar(c.observacion, p["documentos"]):
        return None
    return Duda(c.observacion.strip(), "La observación no nombra el documento notificado "
                "(resolución, demanda, liquidación, acta u otro).")
