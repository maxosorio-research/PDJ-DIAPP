from contextlib import redirect_stdout
from io import BytesIO, StringIO
import unittest

from openpyxl import load_workbook

from revisaia import config
from revisaia.cli import main
from revisaia.ingesta import ingest
from revisaia.reglas import cargar, nombres, orientaciones
from revisaia.reportes import (elegir_lote, excel_general, html_individual, notificadores,
                               reporte_general, retroalimentacion)
from revisaia.taxonomia import cargar_taxonomia
from tests.ayuda import BaseTemporal

CATALOGO = cargar()
NOMBRES = nombres(CATALOGO)
TIPOS = cargar_taxonomia(NOMBRES)
ORIENTACIONES = orientaciones(CATALOGO)


class ReportesTest(BaseTemporal):
    """Muestra_reglas con una revisión simulada: se confirman las alertas esperadas."""

    def setUp(self):
        super().setUp()
        ingest(self.db, config.MUESTRA_REGLAS.name, config.MUESTRA_REGLAS.read_bytes())
        self.lote = elegir_lote(self.db)
        book = load_workbook(config.MUESTRA_REGLAS, read_only=True)
        try:
            esperadas = {r[0]: set((r[1] or "").split(", ")) for r in list(book["Referencia"].values)[1:]}
        finally:
            book.close()
        with self.db:
            for a in self.db.execute("SELECT id,certificacion,regla FROM bandeja").fetchall():
                estado = "Confirmada" if a["regla"] in esperadas[a["certificacion"]] else "Descartada"
                self.db.execute("INSERT INTO decisiones(alerta,estado,revisor,motivo) VALUES(?,?,?,?)",
                                (a["id"], estado, "revisor-prueba", "Revisión simulada"))
            # Una alerta queda sin revisar y otra se reclasifica.
            self.pendiente = self.db.execute("SELECT id,notificador FROM bandeja WHERE regla='R05'").fetchone()
            self.db.execute("DELETE FROM decisiones WHERE alerta=?", (self.pendiente["id"],))
            self.reclasificada = self.db.execute("SELECT id,notificador FROM bandeja WHERE regla='R02'").fetchone()
            self.db.execute("INSERT INTO decisiones(alerta,estado,revisor,motivo) VALUES(?,?,?,?)",
                            (self.reclasificada["id"], "Reclasificada", "revisor-prueba",
                             "Corresponde a código mal usado"))
            # Una falsa alerta descartada.
            self.db.execute("""INSERT INTO alertas(registro,control,evidencia,motivo,regla,version,metodo,
                severidad,campo) SELECT id,'R05.v1','1/2','prueba','R05',1,'T','advertencia','observacion'
                FROM filas WHERE certificacion='REGLA-001'""")
            descartada = self.db.execute("SELECT max(id) FROM alertas").fetchone()[0]
            self.db.execute("INSERT INTO decisiones(alerta,estado,revisor,motivo) VALUES(?,?,?,?)",
                            (descartada, "Descartada", "revisor-prueba", "Falsa alerta"))

    def test_reporte_general(self):
        r = reporte_general(self.db, self.lote, NOMBRES, TIPOS)
        resumen = dict(r["resumen"])
        self.assertEqual(resumen["Certificaciones revisadas"], 42)
        total = self.scalar("SELECT count(*) FROM alertas")
        self.assertEqual(resumen["Alertas"], total)
        self.assertEqual((resumen["Descartadas"], resumen["Pendientes de revisión"],
                          resumen["Reclasificadas"]), (1, 1, 1))
        reglas = {f["Regla"]: f for f in r["reglas"]}
        self.assertEqual((reglas["R05"]["Alertas vigentes"], reglas["R05"]["Descartadas"],
                          reglas["R05"]["Pendientes de revisión"]), (1, 1, 1))
        self.assertEqual(reglas["R01"]["Confirmadas"], 3)
        self.assertEqual(set(reglas), set(NOMBRES), "todas las reglas, aunque no tengan alertas")
        fechas = next(t for t in r["tipos"] if t["Tipo de error"] == "Fechas mal escritas")
        self.assertEqual(fechas["Reglas"], "R05, C02, C03, C05")
        self.assertEqual(sum(f["Certificaciones"] for f in r["competencia"]), 42)
        self.assertEqual(len(r["detalle"]), total)
        self.assertNotIn("Notificador", r["detalle"][0], "el reporte general no identifica notificadores")

    def test_excel_general(self):
        libro = load_workbook(BytesIO(excel_general(reporte_general(self.db, self.lote, NOMBRES, TIPOS))))
        self.assertEqual(libro.sheetnames, ["Resumen", "Tipos de error", "Reglas", "Campos",
                                            "Competencia", "Zona", "Detalle"])
        self.assertEqual(libro["Reglas"]["A1"].value, "Regla")

    def test_retroalimentacion_solo_cuenta_lo_confirmado(self):
        codigos = notificadores(self.db, self.lote)
        self.assertEqual(len(codigos), 3)
        self.assertTrue(all(c.startswith("N-") for c in codigos))
        codigo = self.pendiente["notificador"]
        datos = retroalimentacion(self.db, self.lote, codigo, NOMBRES, TIPOS, ORIENTACIONES)
        estados = {d["estado"] for d in datos["detalle"]}
        self.assertLessEqual(estados, {"Confirmada", "Reclasificada"})
        self.assertEqual(datos["certificaciones"], self.scalar(
            "SELECT count(*) FROM filas WHERE notificador=?", (codigo,)))
        borrador = retroalimentacion(self.db, self.lote, codigo, NOMBRES, TIPOS, ORIENTACIONES,
                                     incluir_pendientes=True)
        self.assertEqual(len(borrador["detalle"]), len(datos["detalle"]) + 1)
        self.assertIn("Borrador", html_individual(borrador))
        self.assertNotIn("Borrador", html_individual(datos))

    def test_retroalimentacion_muestra_solo_el_codigo_propio(self):
        codigos = notificadores(self.db, self.lote)
        for codigo in codigos:
            with self.subTest(codigo=codigo):
                html = html_individual(retroalimentacion(self.db, self.lote, codigo, NOMBRES, TIPOS,
                                                         ORIENTACIONES))
                self.assertIn(codigo, html)
                for otro in set(codigos) - {codigo}:
                    self.assertNotIn(otro, html)
                self.assertNotIn("Funcionario Ficticio", html)
                self.assertNotIn("revisor-prueba", html)

    def test_retroalimentacion_trae_orientacion_y_nota(self):
        datos = retroalimentacion(self.db, self.lote, self.reclasificada["notificador"], NOMBRES, TIPOS,
                                  ORIENTACIONES)
        [r02] = [t for t in datos["temas"] if t["regla"] == "R02"]
        self.assertEqual(r02["tipo"], "Código mal usado")
        self.assertIn("D11 y D12", r02["orientacion"])
        html = html_individual(datos)
        self.assertIn("Nota del revisor: Corresponde a código mal usado", html)

    def test_codigo_desconocido(self):
        with self.assertRaisesRegex(ValueError, "no tiene certificaciones"):
            retroalimentacion(self.db, self.lote, "N-0000000000", NOMBRES, TIPOS, ORIENTACIONES)
        with self.assertRaisesRegex(ValueError, "no existe"):
            elegir_lote(self.db, "zzz")

    def test_comando_reporte(self):
        salida = self.tmp / "salida"
        with redirect_stdout(StringIO()):
            main(["reporte", "--salida", str(salida), "--lote", self.lote[:8]])
        self.assertTrue((salida / "reporte_general.xlsx").is_file())
        self.assertEqual(len(list((salida / "retroalimentacion").glob("N-*.html"))), 3)


class OrientacionesTest(unittest.TestCase):
    def test_cada_regla_tiene_orientacion(self):
        self.assertEqual(set(ORIENTACIONES), set(NOMBRES))
        self.assertTrue(all(len(t) > 20 for t in ORIENTACIONES.values()))


if __name__ == "__main__":
    unittest.main()
