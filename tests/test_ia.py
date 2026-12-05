"""Etapa de IA con respuestas simuladas: no requiere Ollama."""
from contextlib import nullcontext
from io import BytesIO
import json
import unittest
from unittest import mock

from revisaia import config
from revisaia.ia import (MAX_INTENTOS, PAUTA_CONSULTA, PROMPT_VERSION, Dictamen, Veredicto, decide,
                         process_ai)
from revisaia.ingesta import ingest
from tests.ayuda import BaseTemporal

MUESTRA = config.MUESTRA.read_bytes()
MUESTRA_REGLAS = config.MUESTRA_REGLAS.read_bytes()


def dictamen(resultado):
    return lambda glosa, observacion, model: Dictamen(
        resultado=resultado, evidencia=observacion, motivo="Respuesta simulada")


class ProcesoIATest(BaseTemporal):
    def setUp(self):
        super().setUp()
        ingest(self.db, "muestra.xlsx", MUESTRA)

    def fila(self, id_=1):
        return self.db.execute("SELECT * FROM filas WHERE id=?", (id_,)).fetchone()

    def test_contradiccion_completa_la_fila_y_crea_alerta(self):
        with mock.patch("revisaia.ia.analyze", side_effect=dictamen("contradiccion")):
            self.assertEqual(process_ai(self.db, "modelo-prueba", 1), {"Completadas": 1})
        fila = self.fila()
        self.assertEqual((fila["ia"], fila["modelo"], fila["pauta"]),
                         ("Completada", "modelo-prueba", PROMPT_VERSION))
        self.assertEqual(self.scalar(
            "SELECT count(*) FROM alertas WHERE registro=1 AND control='contradiccion'"), 1)

    def test_coherente_no_crea_alerta(self):
        with mock.patch("revisaia.ia.analyze", side_effect=dictamen("coherente")):
            process_ai(self.db, "modelo-prueba", 1)
        self.assertEqual(self.fila()["ia"], "Completada")
        self.assertEqual(self.scalar("SELECT count(*) FROM alertas WHERE registro=1"), 0)

    def test_respuestas_invalidas_agotan_los_intentos(self):
        with mock.patch("revisaia.ia.analyze", side_effect=ValueError("inválida")):
            for _ in range(MAX_INTENTOS - 1):
                self.assertEqual(process_ai(self.db, "m", 1), {"Errores pendientes": 1})
            self.assertEqual(process_ai(self.db, "m", 1), {"Sin dictamen": 1})
        fila = self.fila()
        self.assertEqual((fila["ia"], fila["intentos"]), ("Sin dictamen", MAX_INTENTOS))
        self.assertEqual(self.scalar(
            "SELECT count(*) FROM alertas WHERE registro=1 AND control='sin_dictamen'"), 1)

    def test_ollama_no_disponible_detiene_sin_gastar_intentos(self):
        with mock.patch("revisaia.ia.analyze", side_effect=OSError("sin conexión")) as llamada:
            self.assertEqual(process_ai(self.db, "m"), {"Errores pendientes": 1})
        self.assertEqual(llamada.call_count, 1)
        fila = self.fila()
        self.assertEqual((fila["ia"], fila["intentos"]), ("Pendiente", 0))


def veredicto(cumple):
    return lambda criterio, codigo, glosa, observacion, model: Veredicto(
        cumple=cumple, evidencia=observacion, motivo="Respuesta simulada")


class ConsultasIATest(BaseTemporal):
    """Consultas de las reglas con respaldo_ia (R06, R10 y R13 en Muestra_reglas)."""

    def setUp(self):
        super().setUp()
        ingest(self.db, "reglas.xlsx", MUESTRA_REGLAS)
        with self.db:
            self.db.execute("UPDATE filas SET ia='No evaluable'")  # aísla las consultas de C01
        self.total = self.scalar("SELECT count(*) FROM consultas")
        self.alertas = self.scalar("SELECT count(*) FROM alertas")

    def test_incumple_crea_alerta_ia_con_la_version_de_la_regla(self):
        with mock.patch("revisaia.ia.decide", side_effect=veredicto(False)):
            self.assertEqual(process_ai(self.db, "m"), {"Consultas resueltas": self.total})
        nuevas = self.db.execute("""SELECT a.control, a.metodo, c.regla, c.estado, c.pauta
            FROM alertas a JOIN consultas c ON c.registro=a.registro AND c.regla=a.regla""").fetchall()
        self.assertEqual(len(nuevas), self.total)
        for a in nuevas:
            self.assertEqual((a["control"], a["metodo"], a["estado"], a["pauta"]),
                             (f"{a['regla']}.v1", "IA", "Incumple", PAUTA_CONSULTA))

    def test_cumple_no_crea_alerta(self):
        with mock.patch("revisaia.ia.decide", side_effect=veredicto(True)):
            process_ai(self.db, "m")
        self.assertEqual(self.scalar("SELECT count(*) FROM consultas WHERE estado='Cumple'"), self.total)
        self.assertEqual(self.scalar("SELECT count(*) FROM alertas"), self.alertas)

    def test_respuestas_invalidas_agotan_los_intentos(self):
        with mock.patch("revisaia.ia.decide", side_effect=ValueError("inválida")):
            for _ in range(MAX_INTENTOS - 1):
                self.assertEqual(process_ai(self.db, "m", 1), {"Consultas con error": 1})
            self.assertEqual(process_ai(self.db, "m", 1), {"Consultas sin dictamen": 1})
        consulta = self.db.execute("SELECT * FROM consultas ORDER BY id LIMIT 1").fetchone()
        self.assertEqual((consulta["estado"], consulta["intentos"]), ("Sin dictamen", MAX_INTENTOS))
        alerta = self.db.execute("SELECT * FROM alertas WHERE registro=? AND regla=?",
                                 (consulta["registro"], consulta["regla"])).fetchone()
        self.assertEqual(alerta["metodo"], "IA")
        self.assertIn("Revisar manualmente", alerta["motivo"])

    def test_ollama_no_disponible_detiene_sin_gastar_intentos(self):
        with mock.patch("revisaia.ia.decide", side_effect=OSError("sin conexión")) as llamada:
            self.assertEqual(process_ai(self.db, "m"), {"Consultas con error": 1})
        self.assertEqual(llamada.call_count, 1)
        self.assertEqual(self.scalar("SELECT count(*) FROM consultas WHERE estado='Pendiente' "
                                     "AND intentos=0"), self.total)

    def test_el_limite_se_comparte_con_la_coherencia(self):
        with self.db:
            self.db.execute("UPDATE filas SET ia='Pendiente' WHERE id=1")
        coherente = lambda glosa, obs, model: Dictamen(resultado="coherente", evidencia=obs,
                                                       motivo="Respuesta simulada")
        with mock.patch("revisaia.ia.analyze", side_effect=coherente), \
                mock.patch("revisaia.ia.decide", side_effect=veredicto(True)):
            self.assertEqual(process_ai(self.db, "m", 2), {"Completadas": 1, "Consultas resueltas": 1})


class PreguntaTest(unittest.TestCase):
    """Formato de la consulta a Ollama, sin conexión real."""

    def test_decide_envia_el_criterio_y_exige_evidencia_literal(self):
        respuestas = [{"cumple": False, "evidencia": "inventada", "motivo": "No la cita."},
                      {"cumple": False, "evidencia": "Casa blanca.", "motivo": "No nombra el documento."}]
        enviados = []

        def urlopen(req, timeout):
            enviados.append(json.loads(req.data))
            contenido = json.dumps(respuestas[len(enviados) - 1])
            return nullcontext(BytesIO(json.dumps({"message": {"content": contenido}}).encode()))

        with mock.patch("revisaia.ia.urlopen", side_effect=urlopen):
            resultado = decide("Debe nombrar el documento.", "D2", "Notificación efectuada",
                               "Casa blanca. Reja negra.", "m")
        self.assertEqual((resultado.cumple, resultado.evidencia), (False, "Casa blanca."))
        self.assertIn("Debe nombrar el documento.", enviados[0]["messages"][0]["content"])
        self.assertEqual(json.loads(enviados[0]["messages"][1]["content"])["codigo"], "D2")
        self.assertEqual(enviados[1]["format"]["properties"]["evidencia"]["enum"],
                         ["Casa blanca.", "Reja negra."])


if __name__ == "__main__":
    unittest.main()
