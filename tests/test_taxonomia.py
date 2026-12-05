from pathlib import Path
import tempfile
import unittest

from revisaia.reglas import cargar, nombres
from revisaia.taxonomia import buscar_tipo, cargar_taxonomia

NOMBRES = nombres(cargar())


class TaxonomiaTest(unittest.TestCase):
    def test_cada_regla_tiene_un_tipo_de_error(self):
        tipos = cargar_taxonomia(NOMBRES)
        self.assertEqual({r for t in tipos for r in t.reglas}, set(NOMBRES))

    def test_reconoce_el_tipo_por_nombre_o_identificador(self):
        tipos = cargar_taxonomia(NOMBRES)
        self.assertEqual(buscar_tipo(tipos, "QUIÉN INFORMA O RECIBE").id, "quien_informa")
        self.assertEqual(buscar_tipo(tipos, "fechas_futuras").id, "fechas_futuras")
        self.assertIsNone(buscar_tipo(tipos, "Inventado"))

    def test_rechaza_reglas_desconocidas_y_tipos_incompletos(self):
        for texto, mensaje in (("[x]\nnombre = 'X'\nreglas = ['R99']\n", "R99"),
                               ("[x]\nreglas = ['R01']\n", "nombre")):
            with self.subTest(mensaje=mensaje), tempfile.TemporaryDirectory() as carpeta:
                ruta = Path(carpeta) / "taxonomia.toml"
                ruta.write_text(texto, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, mensaje):
                    cargar_taxonomia(NOMBRES, ruta)


if __name__ == "__main__":
    unittest.main()
