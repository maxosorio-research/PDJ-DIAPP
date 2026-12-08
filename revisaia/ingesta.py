"""Registro de entregas Excel: lectura, seudonimización, archivo bronze, reglas y escaneo diario."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import os
import re
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile

from openpyxl import load_workbook

from revisaia import config, reglas
from revisaia.almacenamiento import add_finding, add_query
from revisaia.fechas import header_key, iso
from revisaia.modelos import Certificacion
from revisaia.reglas.observacion import tiene_palabras
from revisaia.seudonimo import clave, huella, seudonimo

INGEST_ERRORS = (OSError, ValueError, BadZipFile, KeyError)

# Encabezados aceptados por campo, ya normalizados con header_key. La exportación del CINJ trae
# 13 columnas; solo ID, observación y fecha son obligatorias.
COLUMNAS = {
    "id": ("id",),
    "competencia": ("competencia", "materia"),
    "notificador": ("notificador",),
    "codigo": ("ult cod certif", "ultimo codigo certificacion", "cod certif",
               "codigo certificacion", "codigo"),
    "glosa": ("glosa codigo certificacion", "glosa"),
    "observacion": ("observaciones", "observacion", "glosa y observacion"),
    "fecha": ("fecha gestion", "fecha ultima certificacion", "fecha certificacion"),
    "fecha_incorporacion": ("fecha incorporacion",),
    "zona": ("zona",),
}
OBLIGATORIAS = ("id", "observacion", "fecha")
APERCIBIMIENTO = re.compile(r"aper(?:cibimiento)?\s*\d+")


def archive(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name, path)


def _celda(row, i):
    """None si la planilla no trae la columna; texto, posiblemente vacío, si la trae."""
    if i is None:
        return None
    value = row[i] if i < len(row) else None
    return "" if value is None else str(value).strip()


def read_excel(data):
    book = load_workbook(BytesIO(data), data_only=True, read_only=True)
    try:
        for sheet in book:
            rows = iter(sheet.values)
            headers = [header_key(v) for v in next(rows, ())]
            columns = {key: next((headers.index(a) for a in names if a in headers), None)
                       for key, names in COLUMNAS.items()}
            if any(columns[k] is None for k in OBLIGATORIAS):
                continue
            avisos = [i for i, h in enumerate(headers) if APERCIBIMIENTO.fullmatch(h)]
            records = []
            for number, row in enumerate(rows, 2):
                if not any(v is not None for v in row):
                    continue
                item = {key: _celda(row, i) for key, i in columns.items()}
                item["apercibimientos"] = ([v for v in (_celda(row, i) for i in avisos) if v]
                                           if avisos else None)
                item["fila"] = number
                records.append(item)
            return sheet.title, records
        raise ValueError("Falta una hoja con ID, observación y fecha de gestión o certificación")
    finally:
        book.close()


def seudonimizar(db, records):
    """Reemplaza el nombre del notificador por su código antes de guardar cualquier fila."""
    if not any(r["notificador"] for r in records):
        return None
    key = clave()
    actual = huella(key)
    if db.execute("SELECT 1 FROM lotes WHERE huella IS NOT NULL AND huella!=?", (actual,)).fetchone():
        raise ValueError("La clave de seudonimización no coincide con la de los lotes anteriores. "
                         "Restaure REVISAIA_CLAVE_SEUDONIMO en el archivo .env")
    for r in records:
        if r["notificador"] is not None:
            r["notificador"] = seudonimo(r["notificador"], key)
    return actual


def _fecha(value):
    try:
        return iso(value)
    except ValueError:
        return None


def certificacion(r):
    return Certificacion(
        fila=r["fila"], certificacion=r["id"], competencia=r["competencia"],
        apercibimientos=None if r["apercibimientos"] is None else tuple(r["apercibimientos"]),
        notificador=r["notificador"], codigo=None if r["codigo"] is None else r["codigo"].upper(),
        glosa=r["glosa"], observacion=r["observacion"], fecha=_fecha(r["fecha"]),
        fecha_texto=r["fecha"], fecha_incorporacion=_fecha(r["fecha_incorporacion"]), zona=r["zona"])


def reject(db, name, exc):
    """Registra en la bitácora una entrega rechazada y devuelve el motivo."""
    reason = str(exc) or type(exc).__name__
    with db:
        db.execute("INSERT INTO ingestas(archivo,estado,detalle) VALUES(?,'Rechazado',?)",
                   (name, reason))
    return reason


def ingest(db, name, data, catalogo=None):
    digest = sha256(data).hexdigest()
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM lotes WHERE hash=?", (digest,)).fetchone():
            state = "Repetido"
        else:
            catalogo = reglas.cargar() if catalogo is None else catalogo
            sheet, records = read_excel(data)
            fingerprint = seudonimizar(db, records)
            archive(config.DATA / "bronze" / digest / "original.xlsx", data)
            lines = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
            archive(config.DATA / "bronze" / digest / "filas.jsonl", lines.encode())
            db.execute("INSERT INTO lotes(hash,archivo,hoja,huella) VALUES(?,?,?,?)",
                       (digest, name, sheet, fingerprint))
            for r in records:
                c = certificacion(r)
                # Sin palabras no hay relato que comparar con la glosa: R03 ya lo marca.
                selected = bool(c.glosa) and tiene_palabras(c.observacion)
                row = db.execute("""INSERT INTO filas(lote,fila,certificacion,glosa,observacion,
                    fecha,ia,competencia,codigo,apercibimientos,notificador,fecha_incorporacion,zona)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
                    digest, c.fila, c.certificacion, c.glosa, c.observacion, c.fecha,
                    "Pendiente" if selected else "No evaluable", c.competencia, c.codigo,
                    None if c.apercibimientos is None else json.dumps(c.apercibimientos, ensure_ascii=False),
                    c.notificador, c.fecha_incorporacion, c.zona)).lastrowid
                revision = reglas.aplicar(c, catalogo)
                for hallazgo in revision.hallazgos:
                    add_finding(db, row, hallazgo)
                for consulta in revision.consultas:
                    add_query(db, row, consulta)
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
        db.execute("INSERT INTO ingestas(archivo,estado,detalle) VALUES(?,?,?)",
                   (str(folder), "Escaneo diario", json.dumps(counts)))
    return dict(counts)
