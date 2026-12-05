"""Una base creada por la versión anterior se actualiza al conectar sin perder decisiones."""
import sqlite3
import unittest

from revisaia import config
from revisaia.almacenamiento import connect
from tests.ayuda import CarpetaTemporal

ESQUEMA_FASE_0 = """
CREATE TABLE lotes(hash TEXT PRIMARY KEY, archivo TEXT, hoja TEXT,
 creado TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE filas(id INTEGER PRIMARY KEY, lote TEXT REFERENCES lotes,
 fila INTEGER, certificacion TEXT, glosa TEXT, observacion TEXT, fecha TEXT,
 ia TEXT, modelo TEXT, pauta TEXT, detalle TEXT, intentos INTEGER NOT NULL DEFAULT 0,
 UNIQUE(lote,fila));
CREATE TABLE alertas(id INTEGER PRIMARY KEY, registro INTEGER REFERENCES filas,
 control TEXT, evidencia TEXT, motivo TEXT, UNIQUE(registro,control));
CREATE TABLE decisiones(id INTEGER PRIMARY KEY, alerta INTEGER REFERENCES alertas,
 estado TEXT, revisor TEXT, motivo TEXT, fecha TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE VIEW bandeja AS SELECT a.*,f.lote,f.fila,f.certificacion,
 f.glosa,f.observacion, coalesce(d.estado,'Pendiente') estado
 FROM alertas a JOIN filas f ON f.id=a.registro LEFT JOIN decisiones d
 ON d.id=(SELECT max(id) FROM decisiones WHERE alerta=a.id);
CREATE TABLE ingestas(id INTEGER PRIMARY KEY, archivo TEXT, estado TEXT,
 detalle TEXT, fecha TEXT DEFAULT CURRENT_TIMESTAMP);
INSERT INTO lotes(hash,archivo,hoja) VALUES('h','a.xlsx','Hoja');
INSERT INTO filas(id,lote,fila,certificacion,glosa,observacion,fecha,ia)
 VALUES(1,'h',2,'X-1','Glosa','Obs del 06/11/2025','2025-11-05','Completada');
INSERT INTO alertas(id,registro,control,evidencia,motivo) VALUES
 (1,1,'fecha_posterior.v1','06/11/2025','Fecha posterior'),
 (2,1,'contradiccion','Obs','Motivo IA');
INSERT INTO decisiones(alerta,estado,revisor,motivo) VALUES(1,'Confirmada','rev','ok');
"""


class MigracionTest(CarpetaTemporal):
    def test_base_anterior_se_actualiza(self):
        with sqlite3.connect(config.DATA / "revisaia.sqlite") as antigua:
            antigua.executescript(ESQUEMA_FASE_0)
        antigua.close()
        db = connect()
        self.addCleanup(db.close)
        alertas = [tuple(r) for r in db.execute(
            "SELECT id, control, regla, version, metodo, campo FROM alertas ORDER BY id")]
        self.assertEqual(alertas, [(1, "C04.v1", "C04", 1, "D", "observacion"),
                                   (2, "contradiccion", "C01", None, "IA", "observacion")])
        bandeja = db.execute("SELECT estado, codigo, regla FROM bandeja WHERE id=1").fetchone()
        self.assertEqual(tuple(bandeja), ("Confirmada", None, "C04"))
        # Una segunda conexión no repite la migración.
        connect().close()
        self.assertEqual(db.execute("SELECT count(*) FROM alertas").fetchone()[0], 2)


if __name__ == "__main__":
    unittest.main()
