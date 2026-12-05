"""Genera certificaciones ficticias con las 13 columnas de la exportación y las reglas que cada
una debe activar. Los nombres, códigos de causa y textos son inventados."""
from pathlib import Path

from openpyxl import Workbook

ENCABEZADOS = ["ID", "COMPETENCIA", "APERCIBIMIENTO 1", "APERCIBIMIENTO 2", "APERCIBIMIENTO 3",
               "APERCIBIMIENTO 4", "NOTIFICADOR", "ÚLT. CÓD. CERTIF.", "GLOSA CÓDIGO CERTIFICACIÓN",
               "OBSERVACIÓN", "FECHA ÚLTIMA CERTIFICACIÓN", "FECHA INCORPORACIÓN", "ZONA"]
POSITIVA = "Notificación efectuada"
NEGATIVA = "Notificación fallida"
CASA = "casa de un piso color blanco, reja negra, número a la vista."

# (competencia, apercibimiento 1, código, observación, fecha certificación, fecha incorporación,
#  reglas esperadas, propósito)
CASOS = [
    ("PENAL", "", "D2", f"Resolución de fecha 29-05-2026, {CASA}", "03-06-2026", "01-06-2026", "", "sin errores"),
    ("PENAL", "", "D11", f"Resolución de fecha 29-05-2026, {CASA}", "03-06-2026", "01-06-2026", "R02", "código no vigente en penal"),
    ("FAMILIA", "", "D12", f"Resolución de fecha 29-05-2026, {CASA}", "03-06-2026", "01-06-2026", "", "R02 solo en penal"),
    ("PENAL", "", "D2", "...", "03-06-2026", "01-06-2026", "R03", "observación sin palabras"),
    ("PENAL", "", "D2", "", "03-06-2026", "01-06-2026", "R03", "observación vacía"),
    ("PENAL", "", "F3", "x", "03-06-2026", "01-06-2026", "", "R03 excluye F2 a F5"),
    ("PENAL", "", "E1", f"Resolución de fecha 29-05-2026, {CASA}", "03-06-2026", "01-06-2026", "R04", "E1 penal sin apercibimiento 26"),
    ("PENAL", "ART. 26 CPP", "E1", f"Resolución de fecha 29-05-2026, {CASA}", "03-06-2026", "01-06-2026", "", "E1 penal con apercibimiento 26"),
    ("PENAL", "ART. 26 CPP", "D1", f"Resolución de fecha 29-05-2026, {CASA}", "03-06-2026", "01-06-2026", "R04", "apercibimiento 26 en otro código"),
    ("FAMILIA", "", "E2", f"Resolución de fecha 29-05-2026, {CASA}", "03-06-2026", "01-06-2026", "", "R04 solo en penal"),
    ("PENAL", "", "D2", f"Resolución de fecha 29/05/2026, {CASA}", "03-06-2026", "01-06-2026", "R05", "fecha con barra"),
    ("PENAL", "", "B5", "Domicilio cerrado, resolución de fecha 29/05/2026.", "03-06-2026", "01-06-2026", "", "R05 solo en tramitación positiva"),
    ("LABORAL", "", "D2", f"Resolución de fecha 01-06-2026, {CASA}", "03-06-2026", "01-06-2026", "R07", "fecha igual a la incorporación"),
    ("LABORAL", "", "D2", f"Resolución de fecha 31 de mayo del 2026, {CASA}", "03-06-2026", "01-06-2026", "", "un día antes de la incorporación"),
    ("COBRANZA", "", "D3", f"Resolución de fecha 15-03-2016, {CASA}", "03-06-2026", "01-06-2026", "R08", "más de diez años"),
    ("COBRANZA", "", "D3", f"Resolución de fecha 02-06-2016, {CASA}", "03-06-2026", "01-06-2026", "", "menos de diez años"),
    ("PENAL", "", "D2", f"Resolución de fecha 31-02-2026, {CASA}", "03-06-2026", "01-06-2026", "C03", "fecha inexistente"),
    ("PENAL", "", "D2", f"Resolución de fecha 29-05-2026, {CASA}", "sin fecha", "01-06-2026", "C02", "fecha de certificación inválida"),
    ("PENAL", "", "D2", f"Resolución de fecha 05-06-2026, {CASA}", "03-06-2026", "", "C04", "sin incorporación: compara con la certificación"),
    ("PENAL", "", "B5", "Domicilio cerrado, resolución de fecha 05-06-2026.", "03-06-2026", "01-06-2026", "C04", "R07 no aplica a la tramitación negativa"),
]


def create(path):
    book = Workbook()
    sheet = book.active
    sheet.title = "Certificaciones"
    sheet.append(ENCABEZADOS)
    truth = book.create_sheet("Referencia")
    truth.append(["ID", "Reglas esperadas", "Propósito"])
    for i, (materia, aper, codigo, obs, fecha, incorporacion, esperadas, proposito) in enumerate(CASOS, 1):
        ident = f"REGLA-{i:03}"
        glosa = POSITIVA if codigo[0] in "DE" else NEGATIVA
        notificador = f"Funcionario Ficticio {'ABC'[i % 3]}"
        sheet.append([ident, materia, aper, "", "", "", notificador, codigo, glosa, obs, fecha,
                      incorporacion, f"ZONA {i % 4 + 1}"])
        truth.append([ident, esperadas, proposito])
    book.save(path)


if __name__ == "__main__":
    create(Path(__file__).with_name("Muestra_reglas.xlsx"))
