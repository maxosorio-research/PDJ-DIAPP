"""Utilidades compartidas: base temporal aislada y planillas sintéticas en memoria."""
from io import BytesIO
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

from openpyxl import Workbook

from revisaia import config
from revisaia.almacenamiento import connect


class BaseTemporal(unittest.TestCase):
    """Cada prueba usa su propia carpeta de datos; nunca toca datos_piloto."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="revisaia-prueba-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        patcher = mock.patch.object(config, "DATA", self.tmp)
        patcher.start()
        self.addCleanup(patcher.stop)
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
