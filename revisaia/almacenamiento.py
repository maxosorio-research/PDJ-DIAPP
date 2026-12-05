"""Base SQLite local: esquema, conexión, migraciones, alertas y consultas a la IA."""
import sqlite3

from revisaia import config

VISTA_BANDEJA = """CREATE VIEW IF NOT EXISTS bandeja AS SELECT a.*,f.lote,f.fila,f.certificacion,
 f.competencia,f.codigo,f.notificador,f.glosa,f.observacion, coalesce(d.estado,'Pendiente') estado
 FROM alertas a JOIN filas f ON f.id=a.registro LEFT JOIN decisiones d
 ON d.id=(SELECT max(id) FROM decisiones WHERE alerta=a.id)"""

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS lotes(hash TEXT PRIMARY KEY, archivo TEXT, hoja TEXT,
 creado TEXT DEFAULT CURRENT_TIMESTAMP, huella TEXT);
CREATE TABLE IF NOT EXISTS filas(id INTEGER PRIMARY KEY, lote TEXT REFERENCES lotes,
 fila INTEGER, certificacion TEXT, glosa TEXT, observacion TEXT, fecha TEXT,
 ia TEXT, modelo TEXT, pauta TEXT, detalle TEXT, intentos INTEGER NOT NULL DEFAULT 0,
 competencia TEXT, codigo TEXT, apercibimientos TEXT, notificador TEXT,
 fecha_incorporacion TEXT, zona TEXT, UNIQUE(lote,fila));
CREATE TABLE IF NOT EXISTS alertas(id INTEGER PRIMARY KEY, registro INTEGER REFERENCES filas,
 control TEXT, evidencia TEXT, motivo TEXT, regla TEXT, version INTEGER, metodo TEXT,
 severidad TEXT, campo TEXT, UNIQUE(registro,control));
CREATE TABLE IF NOT EXISTS decisiones(id INTEGER PRIMARY KEY, alerta INTEGER REFERENCES alertas,
 estado TEXT, revisor TEXT, motivo TEXT, fecha TEXT DEFAULT CURRENT_TIMESTAMP);
{VISTA_BANDEJA};
CREATE INDEX IF NOT EXISTS decisiones_alerta ON decisiones(alerta,id);
CREATE TABLE IF NOT EXISTS ingestas(id INTEGER PRIMARY KEY, archivo TEXT, estado TEXT,
 detalle TEXT, fecha TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS consultas(id INTEGER PRIMARY KEY, registro INTEGER NOT NULL
 REFERENCES filas, regla TEXT NOT NULL, version INTEGER NOT NULL, severidad TEXT, campo TEXT,
 evidencia TEXT, motivo TEXT, criterio TEXT, estado TEXT NOT NULL DEFAULT 'Pendiente',
 intentos INTEGER NOT NULL DEFAULT 0, modelo TEXT, pauta TEXT, detalle TEXT,
 UNIQUE(registro,regla,version));
CREATE INDEX IF NOT EXISTS consultas_estado ON consultas(estado,id);
"""

# Columnas agregadas después de la primera versión: las bases anteriores las reciben al conectar.
COLUMNAS_NUEVAS = {
    "lotes": [("huella", "TEXT")],
    "filas": [("intentos", "INTEGER NOT NULL DEFAULT 0"), ("competencia", "TEXT"),
              ("codigo", "TEXT"), ("apercibimientos", "TEXT"), ("notificador", "TEXT"),
              ("fecha_incorporacion", "TEXT"), ("zona", "TEXT")],
    "alertas": [("regla", "TEXT"), ("version", "INTEGER"), ("metodo", "TEXT"),
                ("severidad", "TEXT"), ("campo", "TEXT")],
}

# Controles del prototipo anterior y su identificador en el catálogo de reglas.
CONTROLES_ANTERIORES = {
    "fecha_gestion.v1": ("C02.v1", "C02", 1, "D", "fecha"),
    "fecha_posterior.v1": ("C04.v1", "C04", 1, "D", "observacion"),
}
CONTROLES_IA = ("contradiccion", "ambiguo", "sin_dictamen")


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


def _faltantes(db):
    return [(tabla, columna, tipo) for tabla, columnas in COLUMNAS_NUEVAS.items()
            for columna, tipo in columnas if not has_column(db, tabla, columna)]


def migrate(db):
    """Lleva una base de una versión anterior al esquema actual."""
    if not _faltantes(db):
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        for tabla, columna, tipo in _faltantes(db):  # otro proceso pudo migrar mientras esperaba
            db.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {tipo}")
        for anterior, (control, regla, version, metodo, campo) in CONTROLES_ANTERIORES.items():
            db.execute("""UPDATE alertas SET control=?, regla=?, version=?, metodo=?,
                severidad='advertencia', campo=? WHERE control=?""",
                       (control, regla, version, metodo, campo, anterior))
        db.execute(f"""UPDATE alertas SET regla='C01', metodo='IA', severidad='advertencia',
            campo='observacion' WHERE regla IS NULL AND control IN
            ({",".join("?" * len(CONTROLES_IA))})""", CONTROLES_IA)
        db.execute("DROP VIEW IF EXISTS bandeja")
        db.execute(VISTA_BANDEJA)


def add_alert(db, row, control, evidence, reason, regla=None, version=None, metodo=None,
              severidad="advertencia", campo=None):
    db.execute("""INSERT INTO alertas(registro,control,evidencia,motivo,regla,version,metodo,
        severidad,campo) VALUES(?,?,?,?,?,?,?,?,?)""",
               (row, control, evidence, reason, regla, version, metodo, severidad, campo))


def add_finding(db, row, hallazgo):
    add_alert(db, row, hallazgo.control, hallazgo.evidencia, hallazgo.motivo, hallazgo.regla,
              hallazgo.version, hallazgo.metodo, hallazgo.severidad, hallazgo.campo)


def add_query(db, row, consulta):
    """Deja pendiente para la IA un caso que los términos de una regla no resolvieron."""
    db.execute("""INSERT INTO consultas(registro,regla,version,severidad,campo,evidencia,motivo,
        criterio) VALUES(?,?,?,?,?,?,?,?)""",
               (row, consulta.regla, consulta.version, consulta.severidad, consulta.campo,
                consulta.evidencia, consulta.motivo, consulta.criterio))
