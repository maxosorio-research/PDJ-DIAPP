"""Catálogo de reglas: importar los módulos registra sus implementaciones en el motor."""
from revisaia.reglas import codigos, domicilio, familia, fechas, observacion  # noqa: F401
from revisaia.reglas.motor import Definicion, Duda, Revision, aplicar, cargar

# Reglas que no pasan por el motor: la coherencia la evalúa la etapa de IA (revisaia/ia.py).
EXTERNAS = {"C01": "Coherencia entre glosa y observación (IA)"}


def nombres(catalogo):
    """Identificador → nombre de todas las reglas que pueden crear alertas: R01… y luego C01…"""
    todas = {**{d.id: d.nombre for d in catalogo}, **EXTERNAS}
    return {k: todas[k] for k in sorted(todas, key=lambda k: (not k.startswith("R"), k))}


__all__ = ["Definicion", "Duda", "EXTERNAS", "Revision", "aplicar", "cargar", "nombres"]
