"""Reportes de un lote: el general por tipo de error y campo (actividad 3.1) y la
retroalimentación individual por notificador seudonimizado (actividades 3.2 y 3.3)."""
from revisaia.reportes.datos import elegir_lote
from revisaia.reportes.general import excel_general, reporte_general
from revisaia.reportes.individual import html_individual, notificadores, retroalimentacion

__all__ = ["elegir_lote", "excel_general", "html_individual", "notificadores", "reporte_general",
           "retroalimentacion"]
