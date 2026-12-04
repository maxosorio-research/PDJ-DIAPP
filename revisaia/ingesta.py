"""Registro de entregas Excel: lectura, archivo bronze, controles de fecha y escaneo diario."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import os
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile

from openpyxl import load_workbook

from revisaia import config
from revisaia.almacenamiento import add_alert
from revisaia.fechas import extract_dates, header_key, iso

INGEST_ERRORS = (OSError, ValueError, BadZipFile, KeyError)


def archive(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name, path)


def read_excel(data):
    book = load_workbook(BytesIO(data), data_only=True, read_only=True)
    try:
        for sheet in book:
            rows = iter(sheet.values)
            headers = [header_key(v) for v in next(rows, ())]
            aliases = {
                "id": ("id",),
                "glosa": ("glosa codigo certificacion", "glosa"),
                "observacion": ("observaciones", "observacion", "glosa y observacion"),
                "fecha": ("fecha gestion", "fecha ultima certificacion"),
            }
            columns = {key: next((headers.index(a) for a in names if a in headers), None)
                       for key, names in aliases.items()}
            if any(columns[k] is None for k in ("id", "observacion", "fecha")):
                continue
            records = []
            for number, row in enumerate(rows, 2):
                if not any(v is not None for v in row):
                    continue
                item = {key: str(row[i]).strip() if i is not None and row[i] is not None else ""
                        for key, i in columns.items()}
                item["fila"] = number
                records.append(item)
            return sheet.title, records
        raise ValueError("Falta una hoja con ID, observación y fecha de gestión o certificación")
    finally:
        book.close()


def reject(db, name, exc):
    """Registra en la bitácora una entrega rechazada y devuelve el motivo."""
    reason = str(exc) or type(exc).__name__
    with db:
        db.execute("INSERT INTO ingestas(archivo,estado,detalle) VALUES(?,'Rechazado',?)",
                   (name, reason))
    return reason


def ingest(db, name, data):
    digest = sha256(data).hexdigest()
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM lotes WHERE hash=?", (digest,)).fetchone():
            state = "Repetido"
        else:
            sheet, records = read_excel(data)
            archive(config.DATA / "bronze" / digest / "original.xlsx", data)
            lines = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
            archive(config.DATA / "bronze" / digest / "filas.jsonl", lines.encode())
            db.execute("INSERT INTO lotes(hash,archivo,hoja) VALUES(?,?,?)", (digest, name, sheet))
            for r in records:
                try:
                    date = iso(r["fecha"])
                except ValueError:
                    date = None
                selected = bool(r["glosa"] and r["observacion"])
                row = db.execute("""INSERT INTO filas(lote,fila,certificacion,glosa,observacion,fecha,ia)
                    VALUES(?,?,?,?,?,?,?)""", (digest, r["fila"], r["id"], r["glosa"],
                    r["observacion"], date, "Pendiente" if selected else "No evaluable")).lastrowid
                if not date:
                    add_alert(db, row, "fecha_gestion.v1", r["fecha"], "Fecha ausente o inválida")
                else:
                    future = [d["texto"] for d in extract_dates(r["observacion"])
                              if d["fecha"] and d["fecha"] > date]
                    if future:
                        add_alert(db, row, "fecha_posterior.v1", ", ".join(future),
                                  f"Fecha posterior a la gestión del {date}. Verificar contexto.")
            state = "Importado"
        db.execute("INSERT INTO ingestas(archivo,estado,detalle) VALUES(?,?,?)", (name,state,digest))
    return state


def daily(db, folder):
    folder.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    for path in sorted(folder.glob("*.xlsx")):
        if path.name.startswith("~$"):
            continue
        try:
            counts[ingest(db, path.name, path.read_bytes())] += 1
        except INGEST_ERRORS as exc:
            reject(db, path.name, exc)
            counts["Rechazado"] += 1
    with db:
        db.execute("INSERT INTO ingestas(archivo,estado,detalle) VALUES(?,'Escaneo diario',?)",
                   (str(folder), json.dumps(counts)))
    return dict(counts)
