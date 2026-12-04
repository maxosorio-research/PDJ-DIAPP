"""Etapa de IA con respuestas simuladas: no requiere Ollama."""
import unittest
from unittest import mock

from revisaia import config
from revisaia.ia import MAX_INTENTOS, PROMPT_VERSION, Dictamen, process_ai
from revisaia.ingesta import ingest
from tests.ayuda import BaseTemporal

MUESTRA = config.MUESTRA.read_bytes()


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


if __name__ == "__main__":
    unittest.main()
