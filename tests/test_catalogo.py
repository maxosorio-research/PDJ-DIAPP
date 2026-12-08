import unittest

from revisaia import catalogo
from revisaia.reglas import cargar, nombres


class CatalogoLegibleTest(unittest.TestCase):
    def test_documento_al_dia(self):
        """docs/CATALOGO_REGLAS.md debe regenerarse con `python -m revisaia catalogo` tras
        cambiar config/reglas.toml o config/taxonomia.toml."""
        self.assertEqual(catalogo.DESTINO.read_text(encoding="utf-8"), catalogo.markdown())

    def test_incluye_cada_regla_y_los_pendientes(self):
        texto = catalogo.markdown()
        for ident in nombres(cargar()):
            self.assertIn(f"## {ident} · ", texto)
        self.assertIn("- R09 · ", texto)
        self.assertIn("Descripción del inmueble", texto)


if __name__ == "__main__":
    unittest.main()
