"""Compara los resultados del lote ficticio con su hoja de referencia."""
from hashlib import sha256
import json

from openpyxl import load_workbook


def evaluate(db, path):
    digest = sha256(path.read_bytes()).hexdigest()
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        reference = {ident: (future, semantic) for ident, future, semantic in
                     list(book["Referencia"].values)[1:]}
    finally:
        book.close()
    rows = db.execute("""SELECT f.*, EXISTS(SELECT 1 FROM alertas a WHERE
        a.registro=f.id AND a.control='fecha_posterior.v1') posterior
        FROM filas f WHERE f.lote=?""", (digest,)).fetchall()
    if len(rows) != len(reference) or {r["certificacion"] for r in rows} != set(reference):
        raise ValueError("La muestra importada debe corresponder a la pauta")
    results = {}
    for name in ("Fecha posterior", "Contradicción semántica", "Derivación a revisión semántica"):
        stats = dict(aciertos_positivos=0, aciertos_negativos=0, falsas_alertas=0, omisiones=0,
                     pendientes=0, sin_dictamen=0)
        for row in rows:
            future, semantic = reference[row["certificacion"]]
            if name == "Fecha posterior":
                expected, actual = future, bool(row["posterior"])
            elif row["ia"] == "Completada":
                prediction = json.loads(row["detalle"])["resultado"]
                if name == "Contradicción semántica":
                    expected = semantic == "contradiccion"
                    actual = prediction == "contradiccion"
                else:
                    expected = semantic != "coherente"
                    actual = prediction != "coherente"
            else:
                stats["sin_dictamen" if row["ia"] == "Sin dictamen" else "pendientes"] += 1
                continue
            if expected:
                key = "aciertos_positivos" if actual else "omisiones"
            else:
                key = "falsas_alertas" if actual else "aciertos_negativos"
            stats[key] += 1
        results[name] = stats
    return results
