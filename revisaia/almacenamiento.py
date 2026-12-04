"""Base SQLite local: esquema, conexión, migraciones y registro de alertas."""
import sqlite3

from revisaia import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS lotes(hash TEXT PRIMARY KEY, archivo TEXT, hoja TEXT,
 creado TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS filas(id INTEGER PRIMARY KEY, lote TEXT REFERENCES lotes,
 fila INTEGER, certificacion TEXT, glosa TEXT, observacion TEXT, fecha TEXT,
 ia TEXT, modelo TEXT, pauta TEXT, detalle TEXT, intentos INTEGER NOT NULL DEFAULT 0,
 UNIQUE(lote,fila));
CREATE TABLE IF NOT EXISTS alertas(id INTEGER PRIMARY KEY, registro INTEGER REFERENCES filas,
 control TEXT, evidencia TEXT, motivo TEXT, UNIQUE(registro,control));
CREATE TABLE IF NOT EXISTS decisiones(id INTEGER PRIMARY KEY, alerta INTEGER REFERENCES alertas,
 estado TEXT, revisor TEXT, motivo TEXT, fecha TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE VIEW IF NOT EXISTS bandeja AS SELECT a.*,f.lote,f.fila,f.certificacion,
 f.glosa,f.observacion, coalesce(d.estado,'Pendiente') estado
 FROM alertas a JOIN filas f ON f.id=a.registro LEFT JOIN decisiones d
 ON d.id=(SELECT max(id) FROM decisiones WHERE alerta=a.id);
CREATE INDEX IF NOT EXISTS decisiones_alerta ON decisiones(alerta,id);
CREATE TABLE IF NOT EXISTS ingestas(id INTEGER PRIMARY KEY, archivo TEXT, estado TEXT,
 detalle TEXT, fecha TEXT DEFAULT CURRENT_TIMESTAMP);
"""


def connect():
    config.DATA.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(config.DATA / "revisaia.sqlite", timeout=60)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript(SCHEMA)
    migrate(db)
    return db


def has_column(db, table, column):
    return any(row["name"] == column for row in db.execute(f"PRAGMA table_info({table})"))


def migrate(db):
    """Agrega a las bases de versiones anteriores las columnas que el código espera."""
    if has_column(db, "filas", "intentos"):
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not has_column(db, "filas", "intentos"):
            db.execute("ALTER TABLE filas ADD COLUMN intentos INTEGER NOT NULL DEFAULT 0")


def add_alert(db, row, control, evidence, reason):
    db.execute("INSERT INTO alertas(registro,control,evidencia,motivo) VALUES(?,?,?,?)",
               (row, control, evidence, reason))
