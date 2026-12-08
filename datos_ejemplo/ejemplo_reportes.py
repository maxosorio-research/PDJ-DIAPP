"""Genera el ejemplo de reporte general y de retroalimentación individual con Muestra_reglas.

Trabaja en una carpeta temporal con una clave de seudonimización pública de demostración, de modo
que no toca datos_piloto ni el .env. Simula la revisión: las consultas a la IA y las decisiones de
la bandeja se resuelven según la hoja Referencia de la muestra, y C01 se da por coherente.
"""
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from openpyxl import load_workbook  # noqa: E402

from revisaia import config  # noqa: E402

CARPETA = Path(__file__).resolve().parent


def generar():
    tmp = Path(tempfile.mkdtemp(prefix="revisaia-ejemplo-"))
    config.DATA, config.ENV = tmp, tmp / ".env"
    os.environ["REVISAIA_CLAVE_SEUDONIMO"] = "clave-publica-de-demostracion"
    from revisaia import reglas
    from revisaia.almacenamiento import add_alert, connect
    from revisaia.ingesta import ingest
    from revisaia.reportes import (elegir_lote, excel_general, html_individual, notificadores,
                                   reporte_general, retroalimentacion)
    from revisaia.taxonomia import cargar_taxonomia

    book = load_workbook(config.MUESTRA_REGLAS, read_only=True)
    esperadas = {r[0]: set((r[1] or "").split(", ")) for r in list(book["Referencia"].values)[1:]}
    book.close()
    db = connect()
    try:
        ingest(db, config.MUESTRA_REGLAS.name, config.MUESTRA_REGLAS.read_bytes())
        with db:
            for c in db.execute("""SELECT c.*, f.certificacion FROM consultas c
                    JOIN filas f ON f.id=c.registro""").fetchall():
                incumple = c["regla"] in esperadas[c["certificacion"]]
                db.execute("UPDATE consultas SET estado=?, pauta='simulada' WHERE id=?",
                           ("Incumple" if incumple else "Cumple", c["id"]))
                if incumple:
                    add_alert(db, c["registro"], f"{c['regla']}.v{c['version']}", c["evidencia"],
                              c["motivo"], c["regla"], c["version"], "IA", c["severidad"], c["campo"])
            db.execute("UPDATE filas SET ia='Completada', pauta='simulada' WHERE ia='Pendiente'")
            for a in db.execute("SELECT id, certificacion, regla FROM bandeja").fetchall():
                estado = "Confirmada" if a["regla"] in esperadas[a["certificacion"]] else "Descartada"
                db.execute("INSERT INTO decisiones(alerta,estado,revisor,motivo) VALUES(?,?,?,?)",
                           (a["id"], estado, "revisor-demo", "Revisión simulada del ejemplo"))
        catalogo = reglas.cargar()
        nombres = reglas.nombres(catalogo)
        tipos = cargar_taxonomia(nombres)
        lote = elegir_lote(db)
        (CARPETA / "Reporte_general_ejemplo.xlsx").write_bytes(
            excel_general(reporte_general(db, lote, nombres, tipos)))
        datos = [retroalimentacion(db, lote, codigo, nombres, tipos, reglas.orientaciones(catalogo))
                 for codigo in notificadores(db, lote)]
        mayor = max(datos, key=lambda d: len(d["detalle"]))
        (CARPETA / "Retroalimentacion_ejemplo.html").write_text(html_individual(mayor), encoding="utf-8")
    finally:
        db.close()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    generar()
