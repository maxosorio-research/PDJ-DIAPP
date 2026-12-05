"""Reglas sobre la constancia del domicilio: conserje y verificación de direcciones."""
from revisaia.reglas.comun import buscar
from revisaia.reglas.motor import Duda, regla


@regla("R10")
def conserje(c, p):
    """Si la copia se deja con el conserje, la observación indica que este confirmó el domicilio
    y que se negó el acceso. Si falta alguna de las dos, la IA revisa si se dijo con otras
    palabras."""
    if c.codigo not in p["codigos"]:
        return None
    menciones = buscar(c.observacion, p["conserje"])
    if not menciones:
        return None
    faltan = []
    if not buscar(c.observacion, p["confirma"], negables=True):
        faltan.append("que confirmó el domicilio")
    if not buscar(c.observacion, p["acceso"]):
        faltan.append("que se negó el acceso")
    if not faltan:
        return None
    return Duda(menciones[0], f"Menciona al conserje, pero no indica {' ni '.join(faltan)}.")


@regla("R11")
def verificacion_sii_mapas(c, p):
    """Las búsquedas sin resultado consignan la verificación en SII, cartografía o mapas. Algunos
    códigos exigen un mínimo de mapas distintos, por ejemplo dos en A2."""
    if c.codigo not in p["codigos"]:
        return None
    sii = buscar(c.observacion, p["sii"])
    mapas = {t: buscar(c.observacion, [t]) for t in p["mapas"]}  # cada término es un mapa
    citados = [m for fragmentos in mapas.values() for m in fragmentos]
    distintos = sum(1 for fragmentos in mapas.values() if fragmentos)
    minimo = p["minimo_mapas"].get(c.codigo, 0)
    if not sii and not citados:
        return c.codigo, f"El código {c.codigo} exige consignar la verificación en SII, cartografía o mapas."
    if distintos < minimo:
        return (", ".join(citados) or c.codigo,
                f"El código {c.codigo} exige consignar {minimo} mapas distintos; la observación "
                f"menciona {distintos}.")
    return None
