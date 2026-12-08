"""Catálogo de reglas: importar los módulos registra sus implementaciones en el motor."""
from revisaia.reglas import codigos, domicilio, familia, fechas, observacion  # noqa: F401
from revisaia.reglas.motor import Definicion, Duda, Revision, aplicar, cargar

# Reglas que no pasan por el motor: la coherencia la evalúa la etapa de IA (revisaia/ia.py).
EXTERNAS = {"C01": "Coherencia entre glosa y observación (IA)"}
ORIENTACIONES_EXTERNAS = {"C01": "Revise que la observación respalde el resultado del código "
                                 "informado; si la diligencia fue fallida o parcial, use el código "
                                 "que corresponda."}


def nombres(catalogo):
    """Identificador → nombre de todas las reglas que pueden crear alertas: R01… y luego C01…"""
    todas = {**{d.id: d.nombre for d in catalogo}, **EXTERNAS}
    return {k: todas[k] for k in sorted(todas, key=lambda k: (not k.startswith("R"), k))}


def orientaciones(catalogo):
    """Identificador → cómo corregir el error, para la retroalimentación individual."""
    return {**{d.id: d.orientacion for d in catalogo if d.orientacion}, **ORIENTACIONES_EXTERNAS}


__all__ = ["Definicion", "Duda", "EXTERNAS", "Revision", "aplicar", "cargar", "nombres",
           "orientaciones"]
