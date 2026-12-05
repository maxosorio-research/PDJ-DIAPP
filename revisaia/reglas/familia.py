"""Reglas de la materia de familia."""
from revisaia.reglas.comun import buscar, pertenece
from revisaia.reglas.motor import Duda, regla
from revisaia.reglas.observacion import tiene_palabras


@regla("R13")
def supuestos_legales_familia(c, p):
    """En familia con D16, la observación indica quién confirmó o informó los supuestos legales.
    Si ninguna expresión de la lista aparece, la IA decide si se dijo con otras palabras."""
    if c.codigo not in p["codigos"] or not pertenece(c.competencia, p["competencias"]):
        return None
    if not tiene_palabras(c.observacion) or buscar(c.observacion, p["expresiones"], negables=True):
        return None  # una observación vacía ya la marca R03
    return Duda(c.observacion.strip(), "La observación no indica quién confirma o informa que el "
                "notificado vive en el lugar.")
