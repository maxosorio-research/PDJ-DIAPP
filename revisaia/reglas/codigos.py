"""Reglas sobre el código de certificación, la competencia y los apercibimientos."""
import re

from revisaia.reglas.comun import buscar, es_negativa, pertenece
from revisaia.reglas.motor import regla


@regla("R01")
def gestion_negativa(c, p):
    """Una gestión negativa o en tramitación no lleva apercibimientos ni describe una entrega:
    la observación no nombra el documento ni usa frases como «entregué» o «dejé»."""
    if not es_negativa(c.codigo, p):
        return None
    if c.apercibimientos:
        return (", ".join(c.apercibimientos),
                f"El código {c.codigo} es de gestión negativa y no admite apercibimientos.", "D")
    entrega = buscar(c.observacion, p["entrega"], negables=True)
    if entrega:
        return ", ".join(entrega), (f"El código {c.codigo} es de gestión negativa, pero la "
                                    "observación describe una entrega.")
    documentos = buscar(c.observacion, p["documentos"])
    if documentos:
        return ", ".join(documentos), (f"El código {c.codigo} es de gestión negativa, pero la "
                                       "observación nombra el documento.")
    return None


@regla("R02")
def codigo_no_vigente(c, p):
    if c.codigo in p["codigos"] and pertenece(c.competencia, p["competencias"]):
        return c.codigo, f"El código {c.codigo} ya no está vigente en materia {c.competencia.lower()}."
    return None


@regla("R04")
def apercibimiento_26(c, p):
    """Los códigos indicados exigen el apercibimiento 26 en las competencias indicadas, y
    los demás códigos de esas competencias no pueden tenerlo marcado."""
    if c.apercibimientos is None or not c.codigo or not pertenece(c.competencia, p["competencias"]):
        return None
    marcados = [a for a in c.apercibimientos if re.search(p["patron_apercibimiento"], a, re.I)]
    exigido = c.codigo in p["codigos_con_apercibimiento"]
    if exigido and not marcados:
        return c.codigo, f"El código {c.codigo} exige marcar el apercibimiento 26."
    if marcados and not exigido:
        return ", ".join(marcados), f"El código {c.codigo} no admite el apercibimiento 26."
    return None
