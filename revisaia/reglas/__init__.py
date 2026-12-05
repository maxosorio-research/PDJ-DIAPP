"""Reglas de validación del CINJ. Importar este paquete registra todas las implementaciones."""
from revisaia.reglas import codigos, fechas, observacion  # noqa: F401  registran sus reglas
from revisaia.reglas.motor import Definicion, aplicar, cargar

__all__ = ["Definicion", "aplicar", "cargar"]
