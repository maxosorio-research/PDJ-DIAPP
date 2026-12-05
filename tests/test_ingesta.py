from contextlib import redirect_stdout
import io
import unittest
from unittest import mock

from revisaia import config
from revisaia.cli import main
from revisaia.ingesta import daily, ingest
from tests.ayuda import BaseTemporal, planilla

MUESTRA = config.MUESTRA.read_bytes()


class IngestaTest(BaseTemporal):
    def test_importa_la_muestra_y_archiva_el_original(self):
        self.assertEqual(ingest(self.db, "muestra.xlsx", MUESTRA), "Importado")
        self.assertEqual(self.scalar("SELECT count(*) FROM filas"), 20)
        self.assertEqual(self.scalar("SELECT count(*) FROM filas WHERE ia='Pendiente'"), 20)
        self.assertEqual(self.scalar(
            "SELECT count(*) FROM alertas WHERE control='C04.v1'"), 8)
        self.assertEqual(self.scalar("SELECT count(*) FROM alertas"), 8)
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
        self.assertEqual(self.scalar("SELECT control FROM alertas"), "C02.v1")

    def test_sin_glosa_no_se_deriva_a_ia(self):
        datos = planilla(["ID", "OBSERVACION", "FECHA GESTION"],
                         [["X-1", "Entregué la cédula.", "05-11-2025"]])
        ingest(self.db, "sin_glosa.xlsx", datos)
        self.assertEqual(self.scalar("SELECT ia FROM filas"), "No evaluable")

    def test_hoja_sin_columnas_obligatorias(self):
        with self.assertRaises(ValueError):
            ingest(self.db, "incompleta.xlsx", planilla(["ID", "OTRA"], [["X-1", "dato"]]))
        self.assertEqual(self.scalar("SELECT count(*) FROM lotes"), 0)


ENCABEZADOS_CINJ = ["ID", "COMPETENCIA", "APERCIBIMIENTO 1", "APERCIBIMIENTO 2",
                    "APERCIBIMIENTO 3", "APERCIBIMIENTO 4", "NOTIFICADOR", "ÚLT. CÓD. CERTIF.",
                    "GLOSA CÓDIGO CERTIFICACIÓN", "OBSERVACIÓN", "FECHA ÚLTIMA CERTIFICACIÓN",
                    "FECHA INCORPORACIÓN", "ZONA"]


def fila_cinj(ident, notificador, codigo="D2", aper=None,
              observacion="Resolución de 29-05-2026, casa blanca."):
    return [ident, "PENAL", aper, None, None, None, notificador, codigo,
            "Notificación efectuada", observacion, "03-06-2026", "01-06-2026", "ZONA 3"]


class TreceColumnasTest(BaseTemporal):
    def test_lee_las_trece_columnas(self):
        ingest(self.db, "cinj.xlsx", planilla(ENCABEZADOS_CINJ, [
            fila_cinj("C-1", "Ana Pérez", " e1 ", "ART. 26 CPP")]))
        self.assertEqual(self.scalar("SELECT count(*) FROM alertas"), 0)
        fila = self.db.execute("SELECT * FROM filas").fetchone()
        self.assertEqual((fila["competencia"], fila["codigo"], fila["apercibimientos"], fila["fecha"],
                          fila["fecha_incorporacion"], fila["zona"]),
                         ("PENAL", "E1", '["ART. 26 CPP"]', "2026-06-03", "2026-06-01", "ZONA 3"))

    def test_el_nombre_del_notificador_no_se_guarda(self):
        ingest(self.db, "cinj.xlsx", planilla(ENCABEZADOS_CINJ, [
            fila_cinj("C-1", "Ana Pérez"), fila_cinj("C-2", "ANA PEREZ"), fila_cinj("C-3", "Luis Soto")]))
        codigos = [r["notificador"] for r in self.db.execute("SELECT notificador FROM filas ORDER BY id")]
        self.assertRegex(codigos[0], r"^N-[0-9A-F]{10}$")
        self.assertEqual(codigos[0], codigos[1], "tildes y mayúsculas no cambian el código")
        self.assertNotEqual(codigos[0], codigos[2])
        [lote] = [r["hash"] for r in self.db.execute("SELECT hash FROM lotes")]
        bronze = (self.tmp / "bronze" / lote / "filas.jsonl").read_text(encoding="utf-8")
        for nombre in ("Ana", "ANA", "Luis"):
            self.assertNotIn(nombre, bronze)
        volcado = "\n".join(self.db.iterdump())
        self.assertNotIn("Pérez", volcado)
        self.assertNotIn("Soto", volcado)

    def test_la_alerta_se_rastrea_hasta_hoja_fila_regla_y_version(self):
        ingest(self.db, "cinj.xlsx", planilla(ENCABEZADOS_CINJ, [
            fila_cinj("C-1", "Ana Pérez"), fila_cinj("C-2", "Ana Pérez", "D11")]))
        [alerta] = self.db.execute("""SELECT l.hoja, f.fila, f.certificacion, a.regla, a.version,
            a.control, a.metodo, a.campo, a.evidencia FROM alertas a JOIN filas f ON f.id=a.registro
            JOIN lotes l ON l.hash=f.lote""").fetchall()
        self.assertEqual(tuple(alerta), ("Sheet", 3, "C-2", "R02", 1, "R02.v1", "D", "codigo", "D11"))

    def test_cambio_de_clave_rechaza_el_lote(self):
        ingest(self.db, "a.xlsx", planilla(ENCABEZADOS_CINJ, [fila_cinj("C-1", "Ana Pérez")]))
        (self.tmp / ".env").write_text("REVISAIA_CLAVE_SEUDONIMO=otra\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "clave de seudonimización"):
            ingest(self.db, "b.xlsx", planilla(ENCABEZADOS_CINJ, [fila_cinj("C-2", "Ana Pérez")]))
        self.assertEqual(self.scalar("SELECT count(*) FROM lotes"), 1)

    def test_catalogo_con_error_rechaza_sin_importar(self):
        malo = self.tmp / "reglas.toml"
        malo.write_text("[R02]\nnombre = 'sin versión'\n", encoding="utf-8")
        with mock.patch.object(config, "REGLAS", malo), self.assertRaises(ValueError):
            ingest(self.db, "cinj.xlsx", planilla(ENCABEZADOS_CINJ, [fila_cinj("C-1", "Ana")]))
        self.assertEqual(self.scalar("SELECT count(*) FROM lotes"), 0)


class ComandoImportarTest(BaseTemporal):
    def test_archivo_danado_queda_registrado_como_rechazado(self):
        roto = self.tmp / "roto.xlsx"
        roto.write_bytes(b"no es un zip")
        salida = io.StringIO()
        with redirect_stdout(salida), self.assertRaises(SystemExit) as fin:
            main(["importar", str(roto)])
        self.assertEqual(fin.exception.code, 1)
        self.assertIn("Rechazado", salida.getvalue())
        self.assertEqual(self.scalar("SELECT detalle FROM ingestas WHERE estado='Rechazado'"),
                         "File is not a zip file")

    def test_muestra_importada_por_comando(self):
        salida = io.StringIO()
        with redirect_stdout(salida):
            main(["importar", str(config.MUESTRA)])
        self.assertEqual(salida.getvalue().strip(), "Importado")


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
