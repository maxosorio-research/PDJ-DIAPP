from datetime import date, datetime
import unittest

from revisaia.fechas import extract_dates, header_key, iso


class IsoTest(unittest.TestCase):
    def test_acepta_formatos_de_planilla(self):
        self.assertEqual(iso("05-11-2025"), "2025-11-05")
        self.assertEqual(iso("05/11/2025"), "2025-11-05")
        self.assertEqual(iso("2025-11-05 00:00:00"), "2025-11-05")
        self.assertEqual(iso(datetime(2025, 11, 5, 10, 30)), "2025-11-05")
        self.assertEqual(iso(date(2025, 11, 5)), "2025-11-05")

    def test_vacio_es_none(self):
        self.assertIsNone(iso(""))
        self.assertIsNone(iso(None))

    def test_rechaza_texto_no_fecha(self):
        with self.assertRaises(ValueError):
            iso("ayer")


class ExtractDatesTest(unittest.TestCase):
    def test_encuentra_formatos_numericos_y_en_palabras(self):
        texto = "Visitas el 15/11/2025, el 2025-11-08 y el 6 de noviembre de 2025."
        self.assertEqual([d["fecha"] for d in extract_dates(texto)],
                         ["2025-11-15", "2025-11-08", "2025-11-06"])

    def test_acepta_del_antes_del_anio(self):
        texto = "Resolución del 27 de Mayo del 2026 y del 29 de mayo 2026."
        self.assertEqual([d["fecha"] for d in extract_dates(texto)], ["2026-05-27", "2026-05-29"])

    def test_fecha_imposible_se_informa_sin_valor(self):
        [encontrada] = extract_dates("Resolución del 31-02-2025")
        self.assertEqual(encontrada["texto"], "31-02-2025")
        self.assertIsNone(encontrada["fecha"])

    def test_sin_fechas(self):
        self.assertEqual(extract_dates("Encontré el domicilio cerrado."), [])


class HeaderKeyTest(unittest.TestCase):
    def test_normaliza_tildes_y_separadores(self):
        self.assertEqual(header_key("FECHA ÚLTIMA CERTIFICACIÓN"), "fecha ultima certificacion")
        self.assertEqual(header_key("GLOSA_CODIGO_CERTIFICACION"), "glosa codigo certificacion")
