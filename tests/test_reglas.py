"""Casos positivos y negativos de cada regla, y validación del catálogo."""
from pathlib import Path
import tempfile
import unittest

from openpyxl import load_workbook

from revisaia import config
from revisaia.ingesta import ingest
from revisaia.modelos import Certificacion
from revisaia.reglas import aplicar, cargar
from revisaia.reglas.comun import buscar
from tests.ayuda import BaseTemporal

CATALOGO = cargar()
CASA = "casa de un piso color blanco, número a la vista."
BASE = dict(fila=2, certificacion="X", competencia="PENAL", apercibimientos=(), codigo="D2",
            glosa="Notificación efectuada", observacion=f"Resolución de 29-05-2026, {CASA}",
            fecha="2026-06-03", fecha_texto="03-06-2026", fecha_incorporacion="2026-06-01")


def revisar(**campos):
    """Revisión de una certificación penal D2 limpia con los cambios indicados."""
    return aplicar(Certificacion(**{**BASE, **campos}), CATALOGO)


def reglas_de(**campos):
    """Reglas que alertan sin pasar por la IA."""
    return sorted(h.regla for h in revisar(**campos).hallazgos)


def consultas_de(**campos):
    """Reglas que los términos no resuelven y quedan para la IA."""
    return sorted(c.regla for c in revisar(**campos).consultas)


class BuscarTest(unittest.TestCase):
    def test_ignora_tildes_mayusculas_y_acepta_plural(self):
        self.assertEqual(buscar("Se notifican las RESOLUCIONES", ["resolución"]), ["RESOLUCIONES"])
        self.assertEqual(buscar("Conserjería del edificio", ["conserj*"]), ["Conserjería"])
        self.assertEqual(buscar("Resolutivo", ["resolución"]), [])

    def test_negacion(self):
        self.assertEqual(buscar("no se deja copia", ["se deja"], negables=True), [])
        self.assertEqual(buscar("nadie recibe", ["recibe"], negables=True), [])
        self.assertEqual(buscar("se deja copia", ["se deja"], negables=True), ["se deja"])
        self.assertEqual(buscar("no se deja copia", ["se deja"]), ["se deja"])

    def test_lista_vacia_no_coincide(self):
        self.assertEqual(buscar("texto", []), [])
        self.assertEqual(buscar("texto", [" "]), [])


class ReglasTest(unittest.TestCase):
    def test_certificacion_limpia(self):
        self.assertEqual(revisar(), ([], []))

    def test_r01_gestion_negativa(self):
        negativa = dict(codigo="B5", glosa="Notificación fallida",
                        observacion="Domicilio cerrado, nadie responde.")
        self.assertEqual(reglas_de(**negativa), [])
        self.assertEqual(reglas_de(**{**negativa, "apercibimientos": ("ART. 44",)}), ["R01"])
        self.assertEqual(reglas_de(**{**negativa, "codigo": "33", "apercibimientos": ("X",)}), ["R01"])
        self.assertEqual(reglas_de(**{**negativa, "observacion": "Nadie responde, dejé aviso."}), ["R01"])
        self.assertEqual(reglas_de(**{**negativa, "observacion": "Se busca para notificar la demanda."}),
                         ["R01"])
        self.assertEqual(reglas_de(**{**negativa, "observacion": "Nadie recibe, no se deja aviso."}), [])
        self.assertEqual(reglas_de(**{**negativa, "apercibimientos": ("ART. 44",), "codigo": "F2"}), [])

    def test_r01_registra_el_metodo_de_cada_parte(self):
        negativa = dict(codigo="B5", observacion="Domicilio cerrado, dejé aviso.")
        [d] = revisar(**negativa, apercibimientos=("ART. 44",)).hallazgos
        [t] = revisar(**negativa).hallazgos
        self.assertEqual((d.metodo, t.metodo), ("D", "T"))

    def test_r02_codigo_no_vigente_en_penal(self):
        self.assertEqual(reglas_de(codigo="D11"), ["R02"])
        self.assertEqual(reglas_de(codigo="D12"), ["R02"])
        self.assertEqual(reglas_de(codigo="D11", competencia="Familia"), [])
        self.assertEqual(reglas_de(codigo="D11", competencia=None), [])

    def test_r03_observacion_incompleta(self):
        for texto in ("", "   ", "...", "x", "123-45", "xxxxxx", "s/n"):
            with self.subTest(texto=texto):
                self.assertEqual(reglas_de(observacion=texto), ["R03"])
                self.assertEqual(consultas_de(observacion=texto), [], "R06 no duplica a R03")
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
        self.assertEqual(reglas_de(observacion=f"Visita del 29/05/2026, {CASA}", codigo="B5"), [])
        self.assertEqual(reglas_de(observacion=f"Resolución de 29/05/2026, {CASA}", codigo=None), [])

    def test_r06_documento_no_mencionado(self):
        self.assertEqual(consultas_de(observacion=f"Notifiqué al requerido en {CASA}"), ["R06"])
        self.assertEqual(reglas_de(observacion=f"Notifiqué al requerido en {CASA}"), [])
        for documento in ("la demanda", "las liquidaciones", "el acta", "copia íntegra", "el OFICIO"):
            with self.subTest(documento=documento):
                self.assertEqual(consultas_de(observacion=f"Entregué {documento} en {CASA}"), [])
        self.assertEqual(consultas_de(observacion=f"Visita sin resultado, {CASA}", codigo="B5"), [],
                         "solo tramitación positiva")

    def test_r06_sin_respaldo_ia_alerta_directamente(self):
        texto = config.REGLAS.read_text(encoding="utf-8").replace(
            "respaldo_ia = true\ncriterio_ia = \"\"\"La observación indica qué documento",
            "respaldo_ia = false\ncriterio_ia = \"\"\"La observación indica qué documento", 1)
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "reglas.toml"
            ruta.write_text(texto, encoding="utf-8")
            catalogo = cargar(ruta)
        revision = aplicar(Certificacion(**{**BASE, "observacion": f"Notifiqué en {CASA}"}), catalogo)
        self.assertEqual([(h.regla, h.metodo) for h in revision.hallazgos], [("R06", "T")])
        self.assertEqual(revision.consultas, [])

    def test_r07_fecha_igual_o_posterior_a_la_incorporacion(self):
        self.assertEqual(reglas_de(observacion=f"Resolución de 01-06-2026, {CASA}"), ["R07"])
        self.assertEqual(reglas_de(observacion=f"Resolución de 2 de junio de 2026, {CASA}"), ["R07"])
        self.assertEqual(reglas_de(observacion=f"Resolución de 31 de mayo del 2026, {CASA}"), [])

    def test_r07_ignora_la_fecha_de_un_evento_futuro(self):
        for texto in ("Resolución de 29-05-2026, se cita a la víctima al servicio el 10-06-2026.",
                      "Resolución de 29-05-2026, queda citado a AUDIENCIA del 10-06-2026.",
                      "Resolución de 29-05-2026, debe comparecer el 10 de junio de 2026."):
            with self.subTest(texto=texto):
                self.assertEqual(reglas_de(observacion=texto), [])
        for texto in ("Resolución de 05-06-2026, cita al requerido.",  # la fecha va antes
                      "Se cita a audiencia; notifiqué la resolución de fecha 05-06-2026.",
                      "Audiencia del 10-06-2026 y resolución del 05-06-2026."):
            with self.subTest(texto=texto):
                self.assertEqual(reglas_de(observacion=texto), ["R07"])
        [h] = revisar(observacion="Audiencia del 10-06-2026 y resolución del 05-06-2026.").hallazgos
        self.assertEqual((h.evidencia, h.control), ("05-06-2026", "R07.v2"))

    def test_r08_fecha_con_diez_anios_o_mas(self):
        self.assertEqual(reglas_de(observacion=f"Resolución de 01-06-2016, {CASA}"), ["R08"])
        self.assertEqual(reglas_de(observacion=f"Resolución de 02-06-2016, {CASA}"), [])
        self.assertEqual(reglas_de(observacion=f"Visita del 01-06-2016, {CASA}",
                                   codigo="B1", glosa="Notificación fallida"), [])

    def test_r07_y_r08_requieren_fecha_de_incorporacion(self):
        self.assertEqual(reglas_de(observacion=f"Resolución de 01-06-2016, {CASA}",
                                   fecha_incorporacion=None), [])

    def test_r10_conserje(self):
        sin_constancia = "Resolución de 29-05-2026, se deja copia con el conserje."
        self.assertEqual(consultas_de(observacion=sin_constancia), ["R10"])
        self.assertEqual(consultas_de(observacion=sin_constancia, codigo="D3"), [], "solo D2, D4, D10, D16")
        completa = ("Resolución de 29-05-2026, el conserje confirma el domicilio y no permite el "
                    "acceso; se deja copia en conserjería.")
        self.assertEqual(consultas_de(observacion=completa), [])
        self.assertEqual(consultas_de(observacion=completa.replace("confirma", "no confirma")), ["R10"])
        [consulta] = revisar(observacion=completa.replace(" y no permite el acceso", "")).consultas
        self.assertIn("que se negó el acceso", consulta.motivo)
        self.assertNotIn("confirmó", consulta.motivo)
        self.assertEqual(consultas_de(observacion=f"Resolución de 29-05-2026, {CASA}"), [],
                         "sin conserje la regla no se aplica")

    def test_r11_sii_y_mapas(self):
        fallida = dict(codigo="A1", glosa="Notificación fallida")
        self.assertEqual(reglas_de(**fallida, observacion="Numeración inexistente."), ["R11"])
        self.assertEqual(reglas_de(**fallida, observacion="Numeración inexistente según SII."), [])
        self.assertEqual(reglas_de(**fallida, observacion="Se revisa la cartografía."), [])
        self.assertEqual(reglas_de(codigo="A2", observacion="Revisado en Google Maps."), ["R11"])
        self.assertEqual(reglas_de(codigo="A2", observacion="Revisado en Google Maps y Waze."), [])
        self.assertEqual(reglas_de(codigo="A2", observacion="Revisado en el mapa y en los mapas."),
                         ["R11"], "un mismo término cuenta como un mapa")
        self.assertEqual(reglas_de(codigo="A3", observacion="Numeración inexistente."), [])

    def test_r13_familia_d16(self):
        familia = dict(competencia="FAMILIA", codigo="D16")
        self.assertEqual(consultas_de(**familia), ["R13"])
        self.assertEqual(consultas_de(**familia, observacion=f"Resolución, la madre informa que "
                                                             f"vive allí, {CASA}"), [])
        self.assertEqual(consultas_de(**familia, observacion=f"Resolución, vecino no confirma, {CASA}"),
                         ["R13"])
        self.assertEqual(consultas_de(codigo="D16"), [], "solo en familia")
        self.assertEqual(consultas_de(**{**familia, "competencia": None}), [])

    def test_consulta_lleva_el_criterio_del_catalogo(self):
        [c] = revisar(competencia="FAMILIA", codigo="D16").consultas
        self.assertEqual((c.control, c.severidad, c.campo), ("R13.v1", "advertencia", "observacion"))
        self.assertIn("supuestos legales", c.criterio)

    def test_c02_fecha_de_certificacion(self):
        self.assertEqual(reglas_de(fecha=None, fecha_texto="ayer"), ["C02"])

    def test_c03_fecha_inexistente(self):
        self.assertEqual(reglas_de(observacion=f"Resolución de 31-02-2026, {CASA}"), ["C03"])
        self.assertEqual(reglas_de(observacion=f"Resolución de 29-02-2024, {CASA}"), [])

    def test_c04_respaldo_de_r07(self):
        posterior = f"Resolución de 05-06-2026, {CASA}"
        self.assertEqual(reglas_de(observacion=posterior), ["R07"], "R07 cubre el caso")
        self.assertEqual(reglas_de(observacion=posterior, fecha_incorporacion=None), ["C04"])
        self.assertEqual(reglas_de(observacion=f"Nueva visita el 05-06-2026, {CASA}", codigo="B5"),
                         ["C04"])
        self.assertEqual(reglas_de(observacion=f"Resolución de 03-06-2026, {CASA}",
                                   fecha_incorporacion=None), [])

    def test_c05_fecha_sin_separador(self):
        self.assertEqual(reglas_de(observacion=f"Resolución de fecha 29052026, {CASA}"), ["C05"])
        [h] = revisar(observacion="Resolución de fecha 29052026 y 01012026.").hallazgos
        self.assertEqual(h.evidencia, "29052026, 01012026")
        self.assertEqual(reglas_de(codigo="B5", observacion="Domicilio cerrado, visita del 29052026."),
                         ["C05"], "se aplica a todos los códigos")
        for texto in ("Resolución de 29-05-2026, imputado RUT 16012025-K.",
                      "Resolución de 29-05-2026, rut: 16012025, fono 29052026.",
                      "Resolución de 29-05-2026, causa 12345678 y teléfono 912345678.",
                      "Resolución de 29-05-2026, código 32132026 y folio 0101202612."):
            with self.subTest(texto=texto):
                self.assertEqual(reglas_de(observacion=texto), [])

    def test_c06_quien_recibe(self):
        adulta = dict(codigo="D3", glosa="Notifiqué entregando copia a persona adulta del domicilio")
        self.assertEqual(consultas_de(**adulta), ["C06"])
        self.assertEqual(reglas_de(**adulta), [], "sin términos decide la IA")
        for texto in (f"Resolución de 29-05-2026, recibe su HERMANA, {CASA}",
                      f"Resolución de 29-05-2026, la entrego a quien dijo ser la nana, {CASA}",
                      f"Resolución de 29-05-2026, la recibe la Conserje, {CASA}"):
            with self.subTest(texto=texto):
                self.assertEqual(consultas_de(**adulta, observacion=texto), [])
        self.assertEqual(consultas_de(), [], "la notificación por cédula no exige quién recibe")
        self.assertEqual(consultas_de(**{**adulta, "codigo": "B3"}), [], "solo tramitación positiva")
        self.assertEqual(consultas_de(**adulta, observacion="..."), [], "R03 marca la vacía")

    def test_hallazgo_lleva_los_datos_del_catalogo(self):
        [h] = aplicar(Certificacion(fila=2, codigo="D11", competencia="Penal", fecha="2026-06-03",
                                    observacion="Entregué copia de la resolución."), CATALOGO).hallazgos
        self.assertEqual((h.control, h.metodo, h.severidad, h.campo, h.evidencia),
                         ("R02.v1", "D", "advertencia", "codigo", "D11"))


class CatalogoTest(unittest.TestCase):
    def cargar_texto(self, texto):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "reglas.toml"
            ruta.write_text(texto, encoding="utf-8")
            return cargar(ruta)

    def test_catalogo_del_proyecto_es_valido(self):
        self.assertEqual({d.id for d in CATALOGO},
                         {"R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08", "R10", "R11",
                          "R13", "C02", "C03", "C04", "C05", "C06"})
        self.assertEqual({d.id for d in CATALOGO if d.respaldo_ia}, {"R06", "R10", "R13", "C06"})

    def test_regla_desconocida(self):
        with self.assertRaisesRegex(ValueError, "sin implementación: R99"):
            self.cargar_texto(config.REGLAS.read_text(encoding="utf-8") +
                              "\n[R99]\nnombre='x'\nversion=1\nmetodo='D'\nseveridad='advertencia'\ncampo='x'\n")

    def test_valores_invalidos(self):
        texto = config.REGLAS.read_text(encoding="utf-8")
        for viejo, nuevo, mensaje in (
                ('metodo = "D"', 'metodo = "X"', "Método"),
                ('version = 1\nmetodo = "D"', 'version = 0\nmetodo = "D"', "versión"),
                ("patron = '(?<!", "patron = '(?<!(", "Patrón inválido"),
                ("criterio_ia = ", "sin_criterio = ", "le falta criterio_ia")):
            with self.subTest(mensaje=mensaje):
                self.assertIn(viejo, texto)
                with self.assertRaisesRegex(ValueError, mensaje):
                    self.cargar_texto(texto.replace(viejo, nuevo, 1))

    def test_regla_desactivada(self):
        texto = config.REGLAS.read_text(encoding="utf-8").replace(
            'codigos = ["D11", "D12"]', 'codigos = ["D11", "D12"]\nactiva = false')
        catalogo = self.cargar_texto(texto)
        self.assertEqual(aplicar(Certificacion(fila=2, codigo="D11", competencia="PENAL",
                                               fecha="2026-06-03",
                                               observacion="Entregué copia de la resolución."),
                                 catalogo), ([], []))


def referencia_muestra():
    """ID → (reglas esperadas, consultas IA) según la hoja Referencia de Muestra_reglas."""
    book = load_workbook(config.MUESTRA_REGLAS, read_only=True)
    try:
        filas = list(book["Referencia"].values)[1:]
    finally:
        book.close()
    lista = lambda texto: sorted(filter(None, (texto or "").split(", ")))
    return {i: (lista(esperadas), lista(consultas)) for i, esperadas, consultas, _ in filas}


class MuestraReglasTest(BaseTemporal):
    """La muestra sintética de 13 columnas activa exactamente las reglas de su hoja Referencia."""

    def test_cada_fila_activa_sus_reglas_y_consultas(self):
        ingest(self.db, config.MUESTRA_REGLAS.name, config.MUESTRA_REGLAS.read_bytes())
        referencia = referencia_muestra()
        alertas = {i: [] for i in referencia}
        consultas = {i: [] for i in referencia}
        for tabla, destino in (("alertas", alertas), ("consultas", consultas)):
            for fila in self.db.execute(f"""SELECT f.certificacion, t.regla FROM filas f
                    JOIN {tabla} t ON t.registro=f.id ORDER BY t.regla"""):
                destino[fila["certificacion"]].append(fila["regla"])
        self.assertEqual(consultas, {i: c for i, (_, c) in referencia.items()})
        self.assertEqual(alertas, {i: sorted(set(e) - set(c)) for i, (e, c) in referencia.items()})
        cubiertas = {r for esperadas, _ in referencia.values() for r in esperadas}
        self.assertEqual(cubiertas, {d.id for d in CATALOGO}, "cada regla tiene un caso positivo")


if __name__ == "__main__":
    unittest.main()
