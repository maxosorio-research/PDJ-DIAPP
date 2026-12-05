"""Utilidades compartidas: base temporal aislada y planillas sintéticas en memoria."""
from io import BytesIO
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

from openpyxl import Workbook

from revisaia import config
from revisaia.almacenamiento import connect
from revisaia.seudonimo import VARIABLE


class CarpetaTemporal(unittest.TestCase):
    """Carpeta de datos y .env propios: nunca toca datos_piloto ni la clave del proyecto."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="revisaia-prueba-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        entorno = {k: v for k, v in os.environ.items() if k != VARIABLE}
        for patcher in (mock.patch.object(config, "DATA", self.tmp),
                        mock.patch.object(config, "ENV", self.tmp / ".env"),
                        mock.patch.dict(os.environ, entorno, clear=True)):
            patcher.start()
            self.addCleanup(patcher.stop)


class BaseTemporal(CarpetaTemporal):
    """Además abre una base SQLite vacía en la carpeta temporal."""

    def setUp(self):
        super().setUp()
        self.db = connect()
        self.addCleanup(self.db.close)

    def scalar(self, sql, params=()):
        return self.db.execute(sql, params).fetchone()[0]


def planilla(encabezados, filas):
    """Devuelve los bytes de un Excel con una hoja."""
    book = Workbook()
    sheet = book.active
    sheet.append(encabezados)
    for fila in filas:
        sheet.append(fila)
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()
