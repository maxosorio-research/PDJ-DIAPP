import unittest

from revisaia import config
from revisaia.ingesta import daily, ingest
from tests.ayuda import BaseTemporal, planilla

MUESTRA = config.MUESTRA.read_bytes()


class IngestaTest(BaseTemporal):
    def test_importa_la_muestra_y_archiva_el_original(self):
        self.assertEqual(ingest(self.db, "muestra.xlsx", MUESTRA), "Importado")
        self.assertEqual(self.scalar("SELECT count(*) FROM filas"), 20)
        self.assertEqual(self.scalar("SELECT count(*) FROM filas WHERE ia='Pendiente'"), 20)
        self.assertEqual(self.scalar(
            "SELECT count(*) FROM alertas WHERE control='fecha_posterior.v1'"), 8)
        [lote] = [r["hash"] for r in self.db.execute("SELECT hash FROM lotes")]
        self.assertEqual((self.tmp / "bronze" / lote / "original.xlsx").read_bytes(), MUESTRA)
        lineas = (self.tmp / "bronze" / lote / "filas.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lineas), 20)

    def test_la_alerta_se_rastrea_hasta_su_fila(self):
        ingest(self.db, "muestra.xlsx", MUESTRA)
        alerta = self.db.execute("""SELECT f.fila, f.certificacion, a.evidencia FROM alertas a
            JOIN filas f ON f.id=a.registro WHERE f.certificacion='DEMO-003'""").fetchone()
        self.assertEqual(tuple(alerta), (4, "DEMO-003", "15/11/2025"))

    def test_mismo_contenido_es_repetido(self):
        ingest(self.db, "muestra.xlsx", MUESTRA)
        self.assertEqual(ingest(self.db, "otro_nombre.xlsx", MUESTRA), "Repetido")
        self.assertEqual(self.scalar("SELECT count(*) FROM filas"), 20)

    def test_fecha_invalida_genera_alerta(self):
        datos = planilla(["ID", "GLOSA", "OBSERVACION", "FECHA GESTION"],
                         [["X-1", "Notificación efectuada", "Entregué la cédula.", "ayer"]])
        ingest(self.db, "fecha.xlsx", datos)
        fila = self.db.execute("SELECT fecha FROM filas").fetchone()
        self.assertIsNone(fila["fecha"])
        self.assertEqual(self.scalar("SELECT control FROM alertas"), "fecha_gestion.v1")

    def test_sin_glosa_no_se_deriva_a_ia(self):
        datos = planilla(["ID", "OBSERVACION", "FECHA GESTION"],
                         [["X-1", "Entregué la cédula.", "05-11-2025"]])
        ingest(self.db, "sin_glosa.xlsx", datos)
        self.assertEqual(self.scalar("SELECT ia FROM filas"), "No evaluable")

    def test_hoja_sin_columnas_obligatorias(self):
        with self.assertRaises(ValueError):
            ingest(self.db, "incompleta.xlsx", planilla(["ID", "OTRA"], [["X-1", "dato"]]))
        self.assertEqual(self.scalar("SELECT count(*) FROM lotes"), 0)


class DiarioTest(BaseTemporal):
    def test_escaneo_importa_rechaza_e_ignora_temporales(self):
        entrada = self.tmp / "entrada"
        entrada.mkdir()
        (entrada / "lote.xlsx").write_bytes(MUESTRA)
        (entrada / "roto.xlsx").write_bytes(b"no es un zip")
        (entrada / "~$lote.xlsx").write_bytes(b"temporal de Office")
        self.assertEqual(daily(self.db, entrada), {"Importado": 1, "Rechazado": 1})
        rechazo = self.db.execute(
            "SELECT archivo, detalle FROM ingestas WHERE estado='Rechazado'").fetchone()
        self.assertEqual(tuple(rechazo), ("roto.xlsx", "File is not a zip file"))
        self.assertEqual(self.scalar(
            "SELECT count(*) FROM ingestas WHERE estado='Escaneo diario'"), 1)

    def test_escaneo_vacio_queda_registrado(self):
        self.assertEqual(daily(self.db, self.tmp / "vacia"), {})
        self.assertEqual(self.scalar("SELECT detalle FROM ingestas"), "{}")


if __name__ == "__main__":
    unittest.main()
