"""Genera certificaciones ficticias con las 13 columnas de la exportación y las reglas que cada
una debe activar. Los nombres, códigos de causa y textos son inventados.

La hoja Referencia indica, por ID, las reglas que una persona marcaría («Reglas esperadas») y las
que los términos no resuelven y se derivan a la IA local («Consultas IA»). Antes de ejecutar la IA,
las alertas son las reglas esperadas menos las consultas.
"""
from pathlib import Path

from openpyxl import Workbook

ENCABEZADOS = ["ID", "COMPETENCIA", "APERCIBIMIENTO 1", "APERCIBIMIENTO 2", "APERCIBIMIENTO 3",
               "APERCIBIMIENTO 4", "NOTIFICADOR", "ÚLT. CÓD. CERTIF.", "GLOSA CÓDIGO CERTIFICACIÓN",
               "OBSERVACIÓN", "FECHA ÚLTIMA CERTIFICACIÓN", "FECHA INCORPORACIÓN", "ZONA"]
POSITIVA = "Notificación efectuada"
NEGATIVA = "Notificación fallida"
CASA = "casa de un piso color blanco, reja negra, número a la vista."
RES = "Resolución de fecha 29-05-2026"
CERT, INC = "03-06-2026", "01-06-2026"

ADULTA = "Notifiqué entregando copia a persona adulta del domicilio"

# (competencia, apercibimiento 1, código, observación, fecha certificación, fecha incorporación,
#  reglas esperadas, consultas IA, propósito[, glosa]). Sin glosa se usa la positiva o la negativa.
CASOS = [
    ("PENAL", "", "D2", f"{RES}, {CASA}", CERT, INC, "", "", "sin errores"),
    ("PENAL", "", "D11", f"{RES}, {CASA}", CERT, INC, "R02", "", "código no vigente en penal"),
    ("FAMILIA", "", "D12", f"{RES}, {CASA}", CERT, INC, "", "", "R02 solo en penal"),
    ("PENAL", "", "D2", "...", CERT, INC, "R03", "", "observación sin palabras"),
    ("PENAL", "", "D2", "", CERT, INC, "R03", "", "observación vacía"),
    ("PENAL", "", "F3", "x", CERT, INC, "", "", "R03 excluye F2 a F5"),
    ("PENAL", "", "E1", f"{RES}, {CASA}", CERT, INC, "R04", "", "E1 penal sin apercibimiento 26"),
    ("PENAL", "ART. 26 CPP", "E1", f"{RES}, {CASA}", CERT, INC, "", "", "E1 penal con apercibimiento 26"),
    ("PENAL", "ART. 26 CPP", "D1", f"{RES}, {CASA}", CERT, INC, "R04", "", "apercibimiento 26 en otro código"),
    ("FAMILIA", "", "E2", f"{RES}, {CASA}", CERT, INC, "", "", "R04 solo en penal"),
    ("PENAL", "", "D2", f"Resolución de fecha 29/05/2026, {CASA}", CERT, INC, "R05", "", "fecha con barra"),
    ("PENAL", "", "B5", "Domicilio cerrado, visita del 29/05/2026 sin respuesta.", CERT, INC, "", "", "R05 solo en tramitación positiva"),
    ("LABORAL", "", "D2", f"Resolución de fecha 01-06-2026, {CASA}", CERT, INC, "R07", "", "fecha igual a la incorporación"),
    ("LABORAL", "", "D2", f"Resolución de fecha 31 de mayo del 2026, {CASA}", CERT, INC, "", "", "un día antes de la incorporación"),
    ("COBRANZA", "", "D3", f"Resolución de fecha 15-03-2016, {CASA}", CERT, INC, "R08", "", "más de diez años"),
    ("COBRANZA", "", "D3", f"Resolución de fecha 02-06-2016, {CASA}", CERT, INC, "", "", "menos de diez años"),
    ("PENAL", "", "D2", f"Resolución de fecha 31-02-2026, {CASA}", CERT, INC, "C03", "", "fecha inexistente"),
    ("PENAL", "", "D2", f"{RES}, {CASA}", "sin fecha", INC, "C02", "", "fecha de certificación inválida"),
    ("PENAL", "", "D2", f"Resolución de fecha 05-06-2026, {CASA}", CERT, "", "C04", "", "sin incorporación: compara con la certificación"),
    ("PENAL", "", "B5", "Domicilio cerrado, se agenda nueva visita para el 05-06-2026.", CERT, INC, "C04", "", "R07 no aplica a la tramitación negativa"),
    ("FAMILIA", "ART. 44 CPC", "B5", "Domicilio cerrado, nadie responde a los llamados.", CERT, INC, "R01", "", "gestión negativa con apercibimiento"),
    ("PENAL", "", "B3", "Se concurre en dos oportunidades sin encontrar al requerido; dejé aviso de visita con la vecina.", CERT, INC, "R01", "", "gestión negativa que describe una entrega"),
    ("PENAL", "", "B2", "Se concurre para notificar la demanda, domicilio desocupado.", CERT, INC, "R01", "", "gestión negativa que nombra el documento"),
    ("PENAL", "", "B2", "Domicilio desocupado según vecinos, nadie recibe y no se deja aviso.", CERT, INC, "", "", "R01 ignora las frases negadas"),
    ("PENAL", "", "D2", f"Notifiqué personalmente al requerido en {CASA}", CERT, INC, "R06", "R06", "sin documento: lo decide la IA"),
    ("PENAL", "", "D2", f"Entregué copia de lo resuelto en {CASA}", CERT, INC, "", "R06", "documento con otras palabras: lo decide la IA"),
    ("PENAL", "", "D2", f"{RES}, se deja copia con el conserje del edificio, departamento 41.", CERT, INC, "R10", "R10", "conserje sin confirmar domicilio ni acceso"),
    ("PENAL", "", "D2", f"{RES}, el conserje confirma que el requerido vive en el departamento 41 y no permite el acceso; se deja copia en conserjería.", CERT, INC, "", "", "conserje confirma y niega el acceso"),
    ("PENAL", "", "D4", f"{RES}, la conserje señala que la requerida reside en el departamento 12; el ingreso a los pisos está limitado a residentes, se deja copia en conserjería.", CERT, INC, "", "R10", "acceso negado con otras palabras: lo decide la IA"),
    ("PENAL", "", "A1", "Numeración inexistente en el sector, se recorre la calle completa.", CERT, INC, "R11", "", "sin SII ni mapas"),
    ("PENAL", "", "A1", "Numeración inexistente, verificado en SII y Google Maps.", CERT, INC, "", "", "con SII y mapa"),
    ("PENAL", "", "A2", "Dirección inexistente, verificada en Google Maps.", CERT, INC, "R11", "", "A2 exige dos mapas"),
    ("PENAL", "", "A2", "Dirección inexistente, verificada en Google Maps y Mapcity.", CERT, INC, "", "", "A2 con dos mapas"),
    ("FAMILIA", "", "D16", f"{RES}, {CASA}", CERT, INC, "R13", "R13", "familia D16 sin indicar quién informa"),
    ("FAMILIA", "", "D16", f"{RES}, su madre confirma que vive en el lugar, {CASA}", CERT, INC, "", "", "familia D16 con quién confirma"),
    ("PENAL", "", "D16", f"{RES}, {CASA}", CERT, INC, "", "", "R13 solo en familia"),
    ("PENAL", "", "D2", f"{RES}, se cita a la víctima a audiencia del 10-06-2026, {CASA}", CERT, INC, "", "", "R07 ignora la fecha de una citación"),
    ("PENAL", "", "D2", f"Resolución de fecha 29052026, {CASA}", CERT, INC, "C05", "", "fecha sin separadores"),
    ("PENAL", "", "D2", f"{RES}, imputado RUT 16012025-K, {CASA}", CERT, INC, "", "", "C05 ignora un RUT"),
    ("LABORAL", "", "D3", f"{RES}, {CASA}", CERT, INC, "C06", "C06", "entrega a una persona sin indicar quién: lo decide la IA", ADULTA),
    ("LABORAL", "", "D3", f"{RES}, recibe su hermana, {CASA}", CERT, INC, "", "", "entrega a la hermana", ADULTA),
    ("LABORAL", "", "D3", f"{RES}, recibe la dueña del local, {CASA}", CERT, INC, "", "C06", "quién recibe con otras palabras: lo decide la IA", ADULTA),
]


def create(path):
    book = Workbook()
    sheet = book.active
    sheet.title = "Certificaciones"
    sheet.append(ENCABEZADOS)
    truth = book.create_sheet("Referencia")
    truth.append(["ID", "Reglas esperadas", "Consultas IA", "Propósito"])
    for i, (materia, aper, codigo, obs, fecha, incorporacion, esperadas, consultas, proposito,
            *glosa) in enumerate(CASOS, 1):
        ident = f"REGLA-{i:03}"
        glosa = glosa[0] if glosa else POSITIVA if codigo[0] in "DE" else NEGATIVA
        notificador = f"Funcionario Ficticio {'ABC'[i % 3]}"
        sheet.append([ident, materia, aper, "", "", "", notificador, codigo, glosa, obs, fecha,
                      incorporacion, f"ZONA {i % 4 + 1}"])
        truth.append([ident, esperadas, consultas, proposito])
    book.save(path)


if __name__ == "__main__":
    create(Path(__file__).with_name("Muestra_reglas.xlsx"))
