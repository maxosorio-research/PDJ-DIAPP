"""Genera 20 certificaciones ficticias y su pauta esperada, sin datos judiciales."""
from datetime import date
from pathlib import Path
from openpyxl import Workbook


def create(path):
    book = Workbook()
    sheet = book.active
    sheet.title = "Certificaciones"
    sheet.append(["ID", "GLOSA_CODIGO_CERTIFICACION", "OBSERVACIONES", "FECHA_GESTION"])
    truth = book.create_sheet("Referencia")
    truth.append(["ID", "Alerta fecha esperada", "Dictamen semántico esperado"])
    cases = [
        ("Notificación efectuada", "Fue imposible notificar al destinatario.", False, "contradiccion"),
        ("Notificación efectuada", "Entregué la notificación personalmente.", False, "coherente"),
        ("Visita programada", "Se programó una visita para el 15/11/2025.", True, "coherente"),
        ("Notificación efectuada", "La visita quedó registrada.", False, "ambiguo"),
        ("Notificación fallida", "El destinatario recibió la notificación.", False, "contradiccion"),
        ("Notificación fallida", "El 06/11/2025 no hubo respuesta.", True, "coherente"),
        ("Notificación efectuada", "Entregué la cédula el 04/11/2025.", False, "coherente"),
        ("Notificación fallida", "Encontré el domicilio cerrado.", False, "coherente"),
        ("Notificación efectuada", "Se entregó la cédula el 6 de noviembre de 2025.", True, "coherente"),
        ("Notificación efectuada", "No hubo contacto en la visita del 2025-11-08.", True, "contradiccion"),
    ]
    for i in range(20):
        glosa, note, future, semantic = cases[i % len(cases)]
        identifier = f"DEMO-{i+1:03}"
        sheet.append([identifier, glosa, note, date(2025, 11, 5)])
        truth.append([identifier, future, semantic])
    book.save(path)


if __name__ == "__main__":
    create(Path(__file__).with_name("Muestra_sintetica.xlsx"))
