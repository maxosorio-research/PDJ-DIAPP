"""Casos positivos y negativos de cada regla, y validación del catálogo."""
from pathlib import Path
import tempfile
import unittest

from openpyxl import load_workbook

from revisaia import config
from revisaia.ingesta import ingest
from revisaia.modelos import Certificacion
from revisaia.reglas import aplicar, cargar
from tests.ayuda import BaseTemporal

CATALOGO = cargar()
CASA = "casa de un piso color blanco, número a la vista."


def reglas_de(**campos):
    """Reglas activadas por una certificación penal D2 limpia con los cambios indicados."""
    base = dict(fila=2, certificacion="X", competencia="PENAL", apercibimientos=(), codigo="D2",
                glosa="Notificación efectuada", observacion=f"Resolución de 29-05-2026, {CASA}",
                fecha="2026-06-03", fecha_texto="03-06-2026", fecha_incorporacion="2026-06-01")
    return sorted(h.regla for h in aplicar(Certificacion(**{**base, **campos}), CATALOGO))


class ReglasTest(unittest.TestCase):
    def test_certificacion_limpia(self):
        self.assertEqual(reglas_de(), [])

    def test_r02_codigo_no_vigente_en_penal(self):
        self.assertEqual(reglas_de(codigo="D11"), ["R02"])
        self.assertEqual(reglas_de(codigo="D12"), ["R02"])
        self.assertEqual(reglas_de(codigo="D11", competencia="Familia"), [])
        self.assertEqual(reglas_de(codigo="D11", competencia=None), [])

    def test_r03_observacion_incompleta(self):
        for texto in ("", "   ", "...", "x", "123-45", "xxxxxx", "s/n"):
            with self.subTest(texto=texto):
                self.assertEqual(reglas_de(observacion=texto), ["R03"])
        self.assertEqual(reglas_de(observacion="Resolución"), [])
        self.assertEqual(reglas_de(observacion="...", codigo="F2"), [])
        self.assertEqual(reglas_de(observacion="...", codigo="F5"), [])

    def test_r04_apercibimiento_26(self):
        self.assertEqual(reglas_de(codigo="E1"), ["R04"])
        self.assertEqual(reglas_de(codigo="E3", apercibimientos=("ART. 26 CPP",)), [])
        self.assertEqual(reglas_de(codigo="D1", apercibimientos=("Art. 26",)), ["R04"])
        self.assertEqual(reglas_de(codigo="D1", apercibimientos=("ART. 260",)), [])
        self.assertEqual(reglas_de(codigo="E1", competencia="Laboral"), [])
        self.assertEqual(reglas_de(codigo="E1", apercibimientos=None), [],
                         "sin columnas de apercibimiento la regla no se aplica")

    def test_r05_fecha_con_barra(self):
        self.assertEqual(reglas_de(observacion=f"Resolución de 29/05/2026, {CASA}"), ["R05"])
        self.assertEqual(reglas_de(observacion=f"Resolución de 29/05, {CASA}"), ["R05"])
        self.assertEqual(reglas_de(observacion=f"Resolución de 29/05/2026, {CASA}", codigo="B5"), [])
        self.assertEqual(reglas_de(observacion=f"Resolución de 29/05/2026, {CASA}", codigo=None), [])

    def test_r07_fecha_igual_o_posterior_a_la_incorporacion(self):
        self.assertEqual(reglas_de(observacion=f"Resolución de 01-06-2026, {CASA}"), ["R07"])
        self.assertEqual(reglas_de(observacion=f"Resolución de 2 de junio de 2026, {CASA}"), ["R07"])
        self.assertEqual(reglas_de(observacion=f"Resolución de 31 de mayo del 2026, {CASA}"), [])

    def test_r08_fecha_con_diez_anios_o_mas(self):
        self.assertEqual(reglas_de(observacion=f"Resolución de 01-06-2016, {CASA}"), ["R08"])
        self.assertEqual(reglas_de(observacion=f"Resolución de 02-06-2016, {CASA}"), [])
        self.assertEqual(reglas_de(observacion=f"Resolución de 01-06-2016, {CASA}",
                                   codigo="A1", glosa="Notificación fallida"), [])

    def test_r07_y_r08_requieren_fecha_de_incorporacion(self):
        self.assertEqual(reglas_de(observacion=f"Resolución de 01-06-2016, {CASA}",
                                   fecha_incorporacion=None), [])

    def test_c02_fecha_de_certificacion(self):
        self.assertEqual(reglas_de(fecha=None, fecha_texto="ayer"), ["C02"])

    def test_c03_fecha_inexistente(self):
        self.assertEqual(reglas_de(observacion=f"Resolución de 31-02-2026, {CASA}"), ["C03"])
        self.assertEqual(reglas_de(observacion=f"Resolución de 29-02-2024, {CASA}"), [])

    def test_c04_respaldo_de_r07(self):
        posterior = f"Resolución de 05-06-2026, {CASA}"
        self.assertEqual(reglas_de(observacion=posterior), ["R07"], "R07 cubre el caso")
        self.assertEqual(reglas_de(observacion=posterior, fecha_incorporacion=None), ["C04"])
        self.assertEqual(reglas_de(observacion=posterior, codigo="B5"), ["C04"])
        self.assertEqual(reglas_de(observacion=f"Resolución de 03-06-2026, {CASA}",
                                   fecha_incorporacion=None), [])

    def test_hallazgo_lleva_los_datos_del_catalogo(self):
        [h] = aplicar(Certificacion(fila=2, codigo="D11", competencia="Penal", fecha="2026-06-03",
                                    observacion="Entregué copia de la resolución."), CATALOGO)
        self.assertEqual((h.control, h.metodo, h.severidad, h.campo, h.evidencia),
                         ("R02.v1", "D", "advertencia", "codigo", "D11"))


class CatalogoTest(unittest.TestCase):
    def cargar_texto(self, texto):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "reglas.toml"
            ruta.write_text(config.REGLAS.read_text(encoding="utf-8") + texto, encoding="utf-8")
            return cargar(ruta)

    def test_catalogo_del_proyecto_es_valido(self):
        self.assertEqual({d.id for d in CATALOGO},
                         {"R02", "R03", "R04", "R05", "R07", "R08", "C02", "C03", "C04"})

    def test_regla_desconocida(self):
        with self.assertRaisesRegex(ValueError, "sin implementación: R99"):
            self.cargar_texto("\n[R99]\nnombre='x'\nversion=1\nmetodo='D'\nseveridad='advertencia'\ncampo='x'\n")

    def test_valores_invalidos(self):
        texto = config.REGLAS.read_text(encoding="utf-8")
        for viejo, nuevo, mensaje in (
                ('metodo = "T"', 'metodo = "X"', "Método"),
                ('version = 1\nmetodo = "T"', 'version = 0\nmetodo = "T"', "versión"),
                ("patron = '(?<!", "patron = '(?<!(", "Patrón inválido")):
            with self.subTest(mensaje=mensaje), tempfile.TemporaryDirectory() as carpeta:
                ruta = Path(carpeta) / "reglas.toml"
                ruta.write_text(texto.replace(viejo, nuevo, 1), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, mensaje):
                    cargar(ruta)

    def test_regla_desactivada(self):
        texto = config.REGLAS.read_text(encoding="utf-8").replace(
            'codigos = ["D11", "D12"]', 'codigos = ["D11", "D12"]\nactiva = false')
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "reglas.toml"
            ruta.write_text(texto, encoding="utf-8")
            catalogo = cargar(ruta)
        self.assertEqual(aplicar(Certificacion(fila=2, codigo="D11", competencia="PENAL",
                                               fecha="2026-06-03", observacion="Entregué copia."),
                                 catalogo), [])


class MuestraReglasTest(BaseTemporal):
    """La muestra sintética de 13 columnas activa exactamente las reglas de su hoja Referencia."""

    def test_cada_fila_activa_sus_reglas(self):
        ingest(self.db, config.MUESTRA_REGLAS.name, config.MUESTRA_REGLAS.read_bytes())
        book = load_workbook(config.MUESTRA_REGLAS, read_only=True)
        try:
            esperado = {i: sorted(filter(None, (r or "").split(", ")))
                        for i, r, _ in list(book["Referencia"].values)[1:]}
        finally:
            book.close()
        obtenido = {i: [] for i in esperado}
        for fila in self.db.execute("""SELECT f.certificacion, a.regla FROM filas f
                JOIN alertas a ON a.registro=f.id ORDER BY a.regla"""):
            obtenido[fila["certificacion"]].append(fila["regla"])
        self.assertEqual(obtenido, esperado)
        cubiertas = {r for reglas in esperado.values() for r in reglas}
        self.assertEqual(cubiertas, {d.id for d in CATALOGO}, "cada regla tiene un caso positivo")


if __name__ == "__main__":
    unittest.main()
