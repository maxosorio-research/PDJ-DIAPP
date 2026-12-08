"""Reglas sobre la fecha de certificación y las fechas citadas en la observación."""
from datetime import date
import re

from revisaia.fechas import extract_dates, valid_date
from revisaia.reglas.comun import dma, es_positiva, fechas_validas, posiciones, restar_anios
from revisaia.reglas.motor import regla


@regla("C02")
def fecha_certificacion(c, p):
    if not c.fecha:
        return c.fecha_texto, "Fecha ausente o inválida"
    return None


@regla("C03")
def fecha_imposible(c, p):
    imposibles = [d["texto"] for d in extract_dates(c.observacion) if not d["fecha"]]
    if imposibles:
        return ", ".join(imposibles), "La fecha no existe en el calendario."
    return None


SIN_SEPARADOR = re.compile(r"(?<![\w-])([0-3]\d)([01]\d)((?:19|20)\d{2})(?![\w-])")


@regla("C05")
def fecha_sin_separador(c, p):
    """Ocho dígitos seguidos que forman una fecha válida, como 16012025. Se ignoran los que
    preceden un término de `excluir_si_precede` (RUT, RIT, teléfono…) o llevan dígito
    verificador («16012025-K»)."""
    texto = c.observacion or ""
    excluidos = posiciones(texto, p["excluir_si_precede"])
    halladas = []
    for m in SIN_SEPARADOR.finditer(texto):
        if not valid_date(m.group(3), m.group(2), m.group(1)):
            continue
        if any(m.start() - p["ventana_exclusion"] <= fin <= m.start() for _, fin in excluidos):
            continue
        halladas.append(m.group(0))
    if halladas:
        return ", ".join(halladas), "Fecha escrita sin separadores. El formato esperado es DD-MM-AAAA."
    return None


def compara_con_incorporacion(c, p):
    """R07 y R08 se aplican a la tramitación positiva cuando hay fecha de incorporación."""
    return bool(c.fecha_incorporacion) and es_positiva(c.codigo, p)


@regla("C04")
def fecha_posterior_certificacion(c, p):
    """Respaldo de R07: compara con la fecha de certificación cuando R07 no se aplica."""
    if not c.fecha or compara_con_incorporacion(c, p):
        return None
    futuras = [d["texto"] for d in fechas_validas(c.observacion) if d["fecha"] > c.fecha]
    if futuras:
        return ", ".join(futuras), f"Fecha posterior a la gestión del {dma(c.fecha)}. Verificar contexto."
    return None


def fechas_de_eventos(texto, terminos, ventana):
    """Inicio de las fechas que anuncian un evento futuro: un término de la lista («cita»,
    «audiencia») termina a lo más `ventana` caracteres antes de la fecha, sin otra fecha entre
    ambos. Esas fechas no son las de un documento."""
    coincidencias = posiciones(texto, terminos)
    eventos, anterior = set(), 0
    if not coincidencias:
        return eventos
    for d in extract_dates(texto):
        desde = max(anterior, d["inicio"] - ventana)
        if any(desde <= fin <= d["inicio"] for _, fin in coincidencias):
            eventos.add(d["inicio"])
        anterior = d["fin"]
    return eventos


@regla("R07")
def fecha_posterior_incorporacion(c, p):
    if not compara_con_incorporacion(c, p):
        return None
    eventos = fechas_de_eventos(c.observacion, p["eventos_futuros"], p["ventana_evento"])
    tardias = [d["texto"] for d in fechas_validas(c.observacion)
               if d["fecha"] >= c.fecha_incorporacion and d["inicio"] not in eventos]
    if tardias:
        return ", ".join(tardias), (f"Fecha igual o posterior a la incorporación del "
                                    f"{dma(c.fecha_incorporacion)}. Verificar si es la fecha de un documento.")
    return None


@regla("R08")
def fecha_antigua(c, p):
    if not compara_con_incorporacion(c, p):
        return None
    limite = restar_anios(date.fromisoformat(c.fecha_incorporacion), p["anios"]).isoformat()
    antiguas = [d["texto"] for d in fechas_validas(c.observacion) if d["fecha"] <= limite]
    if antiguas:
        return ", ".join(antiguas), (f"Fecha con {p['anios']} años o más de antigüedad respecto de "
                                     f"la incorporación del {dma(c.fecha_incorporacion)}.")
    return None
