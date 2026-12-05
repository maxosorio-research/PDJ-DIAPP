import os
import unittest
from unittest import mock

from revisaia import config
from revisaia.seudonimo import VARIABLE, clave, huella, seudonimo
from tests.ayuda import CarpetaTemporal


class SeudonimoTest(unittest.TestCase):
    def test_estable_e_insensible_a_tildes_y_mayusculas(self):
        self.assertEqual(seudonimo("Ana María Pérez", b"k"), seudonimo("  ANA MARIA PEREZ ", b"k"))
        self.assertRegex(seudonimo("Ana", b"k"), r"^N-[0-9A-F]{10}$")

    def test_depende_de_la_clave_y_del_nombre(self):
        self.assertNotEqual(seudonimo("Ana", b"k1"), seudonimo("Ana", b"k2"))
        self.assertNotEqual(seudonimo("Ana", b"k1"), seudonimo("Ana B", b"k1"))

    def test_vacio_queda_vacio(self):
        self.assertEqual(seudonimo("", b"k"), "")
        self.assertEqual(seudonimo("  ", b"k"), "")

    def test_la_huella_no_revela_la_clave(self):
        self.assertNotIn("secreta", huella(b"secreta"))
        self.assertEqual(huella(b"a"), huella(b"a"))


class ClaveTest(CarpetaTemporal):
    def test_primera_vez_la_genera_y_la_guarda(self):
        primera = clave()
        self.assertEqual(len(primera), 64)
        self.assertIn(f"{VARIABLE}={primera.decode()}", config.ENV.read_text(encoding="utf-8"))
        self.assertEqual(clave(), primera)

    def test_conserva_el_resto_del_env(self):
        config.ENV.write_text("REVISAIA_MODELO=otro", encoding="utf-8")
        clave()
        lineas = config.ENV.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lineas[0], "REVISAIA_MODELO=otro")
        self.assertTrue(lineas[-1].startswith(f"{VARIABLE}="))

    def test_la_variable_de_entorno_tiene_prioridad(self):
        config.ENV.write_text(f"{VARIABLE}=del-archivo\n", encoding="utf-8")
        self.assertEqual(clave(), b"del-archivo")
        with mock.patch.dict(os.environ, {VARIABLE: "del-entorno"}):
            self.assertEqual(clave(), b"del-entorno")


if __name__ == "__main__":
    unittest.main()
