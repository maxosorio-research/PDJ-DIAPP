from contextlib import redirect_stdout
from io import BytesIO, StringIO
import unittest
from unittest import mock

from openpyxl import Workbook, load_workbook

from revisaia import config
from revisaia.cli import main
from revisaia.evaluacion import (buscar_lote, evaluar_reglas, evaluate, leer_referencia, metricas)
from revisaia.ia import Dictamen, Veredicto, process_ai
from revisaia.ingesta import ingest
from revisaia.reglas import cargar, nombres
from revisaia.taxonomia import cargar_taxonomia
from tests.ayuda import BaseTemporal

CATALOGO = cargar()
NOMBRES = nombres(CATALOGO)
TIPOS = cargar_taxonomia(NOMBRES)


def respuestas_esperadas():
    """Observación → dictamen esperado, según la hoja Referencia de la muestra."""
    book = load_workbook(config.MUESTRA, read_only=True)
    try:
        observaciones = {i: obs for i, _, obs, _ in list(book["Certificaciones"].values)[1:]}
        esperado = {i: sem for i, _, sem in list(book["Referencia"].values)[1:]}
    finally:
        book.close()
    return {observaciones[i]: esperado[i] for i in esperado}


def libro_referencia(encabezados, filas):
    book = Workbook()
    hoja = book.active
    hoja.title = "Referencia"
    hoja.append(encabezados)
    for fila in filas:
        hoja.append(fila)
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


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


class MetricasTest(unittest.TestCase):
    def test_valores_conocidos(self):
        m = metricas(vp=8, fp=2, fn=1, vn=89)
        self.assertAlmostEqual(m["precision"], 0.8)
        self.assertAlmostEqual(m["sensibilidad"], 8 / 9)
        self.assertAlmostEqual(m["f1"], 16 / 19)
        self.assertAlmostEqual(m["acuerdo"], 0.97)
        self.assertAlmostEqual(m["kappa"], (0.97 - 0.828) / (1 - 0.828))

    def test_sin_casos_positivos(self):
        m = metricas(vp=0, fp=0, fn=0, vn=10)
        self.assertEqual((m["precision"], m["sensibilidad"], m["f1"], m["kappa"]),
                         (None, None, None, None))
        self.assertEqual(m["acuerdo"], 1.0)
        self.assertEqual(set(metricas(0, 0, 0, 0).values()), {None})


class EvaluacionReglasTest(BaseTemporal):
    """Matriz por regla sobre Muestra_reglas, cuya hoja Referencia marca las reglas esperadas."""

    def setUp(self):
        super().setUp()
        self.data = config.MUESTRA_REGLAS.read_bytes()
        ingest(self.db, config.MUESTRA_REGLAS.name, self.data)
        self.referencia = leer_referencia(self.data, TIPOS)

    def evaluar(self, referencia=None, data=None):
        referencia = referencia or self.referencia
        lote = buscar_lote(self.db, data or self.data, referencia.ids)
        return evaluar_reglas(self.db, lote, referencia, NOMBRES, TIPOS)

    def ia_correcta(self):
        """Simula una IA que responde según la hoja Referencia."""
        book = load_workbook(config.MUESTRA_REGLAS, read_only=True)
        try:
            filas = {r[0]: (r[7], r[9]) for r in list(book["Certificaciones"].values)[1:]}
            consultadas = {filas[i]: set((esperadas or "").split(", "))
                           for i, esperadas, consultas, _ in list(book["Referencia"].values)[1:]
                           if consultas}
        finally:
            book.close()
        criterios = {d.parametros["criterio_ia"].strip(): d.id for d in CATALOGO if d.respaldo_ia}

        def decide(criterio, codigo, glosa, obs, model):
            cumple = criterios[criterio] not in consultadas[(codigo, obs)]
            return Veredicto(cumple=cumple, evidencia=obs, motivo="Respuesta simulada")

        coherente = lambda glosa, obs, model: Dictamen(resultado="coherente", evidencia=obs,
                                                       motivo="Respuesta simulada")
        with mock.patch("revisaia.ia.decide", side_effect=decide), \
                mock.patch("revisaia.ia.analyze", side_effect=coherente):
            process_ai(self.db, "modelo-prueba")

    def test_antes_de_la_ia_las_consultas_quedan_pendientes(self):
        resultado = self.evaluar()
        por_regla = {f["regla"]: f for f in resultado["reglas"]}
        self.assertEqual(resultado["filas"], 42)
        self.assertEqual({r: por_regla[r]["pendientes"] for r in ("R06", "R10", "R13", "C06")},
                         {"R06": 2, "R10": 2, "R13": 1, "C06": 2})
        self.assertEqual(por_regla["C01"]["pendientes"],
                         self.scalar("SELECT count(*) FROM filas WHERE ia='Pendiente'"))
        for regla in ("R01", "R02", "R03", "R04", "R05", "R07", "R08", "R11", "C02", "C03", "C04", "C05"):
            with self.subTest(regla=regla):
                f = por_regla[regla]
                self.assertEqual((f["fp"], f["fn"], f["pendientes"]), (0, 0, 0))
                self.assertGreater(f["vp"], 0)
                self.assertEqual((f["precision"], f["sensibilidad"], f["kappa"]), (1.0, 1.0, 1.0))

    def test_con_ia_correcta_no_quedan_errores(self):
        self.ia_correcta()
        resultado = self.evaluar()
        self.assertEqual({k: resultado["total"][k] for k in ("fp", "fn", "pendientes")},
                         {"fp": 0, "fn": 0, "pendientes": 0})
        por_regla = {f["regla"]: f for f in resultado["reglas"]}
        self.assertEqual({r: (por_regla[r]["vp"], por_regla[r]["alertas_ia"]) for r in ("R06", "R10", "R13", "C06")},
                         {"R06": (1, 1), "R10": (1, 1), "R13": (1, 1), "C06": (1, 1)})
        self.assertEqual(por_regla["R01"]["alertas_reglas"], 3)
        for tipo in resultado["tipos"]:
            self.assertEqual((tipo["fp"], tipo["fn"], tipo["pendientes"]), (0, 0, 0), tipo["nombre"])

    def test_equidad_por_competencia_y_zona(self):
        equidad = self.evaluar()["equidad"]
        self.assertEqual({g["competencia"] for g in equidad["competencia"]},
                         {"PENAL", "FAMILIA", "LABORAL", "COBRANZA"})
        self.assertEqual(sum(g["filas"] for g in equidad["zona"]), 42)
        for grupo in equidad["zona"]:
            self.assertAlmostEqual(grupo["tasa_alerta"], grupo["con_alerta"] / grupo["filas"])

    def test_referencia_por_tipo_de_error_en_otra_planilla(self):
        self.db.execute("UPDATE filas SET ia='No evaluable'")
        self.db.commit()
        data = libro_referencia(["ID", "Tipos de error"], [
            ["REGLA-001", ""], ["REGLA-002", "Código mal usado"],
            ["REGLA-011", "fechas mal escritas"], ["REGLA-017", None]])
        referencia = leer_referencia(data, TIPOS)
        resultado = self.evaluar(referencia, data)
        self.assertEqual(resultado["reglas"], [], "sin reglas esperadas no hay matriz por regla")
        tipos = {t["tipo"]: t for t in resultado["tipos"]}
        self.assertEqual((tipos["codigo_mal_usado"]["vp"], tipos["codigo_mal_usado"]["vn"]), (1, 3))
        self.assertEqual((tipos["fechas_mal_escritas"]["vp"], tipos["fechas_mal_escritas"]["fp"]), (1, 1),
                         "C03 de REGLA-017 no estaba marcada")

    def test_referencias_invalidas(self):
        for encabezados, filas, mensaje in (
                (["ID", "Tipos de error"], [["REGLA-001", "Inventado"]], "no reconocidos"),
                (["ID", "Reglas esperadas"], [["REGLA-001", "R1"]], "no reconocidos"),
                (["ID", "Reglas esperadas"], [["REGLA-001", ""], ["REGLA-001", ""]], "repetido"),
                (["Clave", "Reglas esperadas"], [["REGLA-001", ""]], "columna ID"),
                (["ID", "Otra"], [["REGLA-001", ""]], "Reglas esperadas")):
            with self.subTest(mensaje=mensaje), self.assertRaisesRegex(ValueError, mensaje):
                leer_referencia(libro_referencia(encabezados, filas), TIPOS)
        ajena = libro_referencia(["ID", "Reglas esperadas"], [["OTRA-001", "R01"]])
        with self.assertRaisesRegex(ValueError, "Ningún lote"):
            buscar_lote(self.db, ajena, leer_referencia(ajena, TIPOS).ids)

    def test_regla_esperada_sin_implementar_cuenta_como_omision(self):
        data = libro_referencia(["ID", "Reglas esperadas"], [["REGLA-001", "R12"], ["REGLA-002", "R02"]])
        resultado = self.evaluar(leer_referencia(data, TIPOS), data)
        [r12] = [f for f in resultado["reglas"] if f["regla"] == "R12"]
        self.assertEqual((r12["nombre"], r12["fn"]), ("Sin implementar", 1))
        self.assertIn({"id": "REGLA-001", "regla": "R12", "tipo": "Omisión (FN)",
                       "evidencia": None, "motivo": None}, resultado["discrepancias"])

    def test_discrepancias_caso_a_caso(self):
        self.assertEqual(self.evaluar()["discrepancias"], [], "las consultas pendientes no cuentan")
        data = libro_referencia(["ID", "Reglas esperadas"], [["REGLA-002", ""], ["REGLA-001", "R02"]])
        resultado = self.evaluar(leer_referencia(data, TIPOS), data)
        por_tipo = {(d["id"], d["regla"]): d for d in resultado["discrepancias"]}
        self.assertEqual(por_tipo[("REGLA-002", "R02")]["tipo"], "Falsa alerta (FP)")
        self.assertEqual(por_tipo[("REGLA-002", "R02")]["evidencia"], "D11")
        self.assertEqual(por_tipo[("REGLA-001", "R02")]["tipo"], "Omisión (FN)")

    def test_comando_evaluar(self):
        salida = StringIO()
        with redirect_stdout(salida):
            main(["evaluar", str(config.MUESTRA_REGLAS)])
        self.assertIn("Por regla", salida.getvalue())
        self.assertIn("Por tipo de error", salida.getvalue())


if __name__ == "__main__":
    unittest.main()
