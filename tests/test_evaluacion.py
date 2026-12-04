import unittest
from unittest import mock

from openpyxl import load_workbook

from revisaia import config
from revisaia.evaluacion import evaluate
from revisaia.ia import Dictamen, process_ai
from revisaia.ingesta import ingest
from tests.ayuda import BaseTemporal


def respuestas_esperadas():
    """Observación → dictamen esperado, según la hoja Referencia de la muestra."""
    book = load_workbook(config.MUESTRA, read_only=True)
    try:
        observaciones = {i: obs for i, _, obs, _ in list(book["Certificaciones"].values)[1:]}
        esperado = {i: sem for i, _, sem in list(book["Referencia"].values)[1:]}
    finally:
        book.close()
    return {observaciones[i]: esperado[i] for i in esperado}


class EvaluacionTest(BaseTemporal):
    def test_dictamenes_correctos_no_dejan_errores(self):
        ingest(self.db, config.MUESTRA.name, config.MUESTRA.read_bytes())
        esperado = respuestas_esperadas()
        simulado = lambda glosa, obs, model: Dictamen(
            resultado=esperado[obs], evidencia=obs, motivo="Respuesta simulada")
        with mock.patch("revisaia.ia.analyze", side_effect=simulado):
            process_ai(self.db, "modelo-prueba")
        resultados = evaluate(self.db, config.MUESTRA)
        aciertos = {nombre: r["aciertos_positivos"] for nombre, r in resultados.items()}
        self.assertEqual(aciertos, {"Fecha posterior": 8, "Contradicción semántica": 6,
                                    "Derivación a revisión semántica": 8})
        for r in resultados.values():
            self.assertEqual((r["falsas_alertas"], r["omisiones"], r["pendientes"]), (0, 0, 0))

    def test_sin_ia_quedan_pendientes(self):
        ingest(self.db, config.MUESTRA.name, config.MUESTRA.read_bytes())
        resultados = evaluate(self.db, config.MUESTRA)
        self.assertEqual(resultados["Contradicción semántica"]["pendientes"], 20)

    def test_exige_que_la_muestra_este_importada(self):
        with self.assertRaises(ValueError):
            evaluate(self.db, config.MUESTRA)


if __name__ == "__main__":
    unittest.main()
