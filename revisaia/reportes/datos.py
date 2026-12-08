"""Lectura de alertas y decisiones que comparten los reportes."""
from datetime import date

# Estado de una alerta según la última decisión de la bandeja.
CONFIRMADAS = ("Confirmada", "Reclasificada")


def elegir_lote(db, prefijo=None):
    """El lote cuyo hash comienza con el prefijo o, sin prefijo, el último importado."""
    if prefijo:
        hallados = [r[0] for r in db.execute("SELECT hash FROM lotes WHERE hash LIKE ?", (prefijo + "%",))]
        if len(hallados) != 1:
            raise ValueError(f"El lote «{prefijo}» no existe o no es único")
        return hallados[0]
    ultimo = db.execute("SELECT hash FROM lotes ORDER BY rowid DESC LIMIT 1").fetchone()
    if not ultimo:
        raise ValueError("No hay lotes importados")
    return ultimo[0]


def info_lote(db, lote):
    info = db.execute("SELECT hash,archivo,hoja,creado FROM lotes WHERE hash=?", (lote,)).fetchone()
    if not info:
        raise ValueError(f"El lote {lote[:12]} no existe")
    return dict(info)


def leer_alertas(db, lote):
    """Alertas del lote con su estado y la nota de la última decisión."""
    return [dict(r) for r in db.execute("""SELECT b.id,b.registro,coalesce(b.regla,b.control) regla,
        b.control,b.metodo,b.severidad,b.campo,b.evidencia,b.motivo,b.fila,b.certificacion,
        b.competencia,b.codigo,b.notificador,b.estado,f.fecha,f.zona,d.motivo nota
        FROM bandeja b JOIN filas f ON f.id=b.registro
        LEFT JOIN decisiones d ON d.id=(SELECT max(id) FROM decisiones WHERE alerta=b.id)
        WHERE b.lote=? ORDER BY b.fila,b.id""", (lote,))]


def porcentaje(parte, total):
    return round(100 * parte / total, 1) if total else None


def dma(fecha_iso):
    """2026-06-01 → 01-06-2026; deja igual un valor que no es una fecha ISO."""
    try:
        return date.fromisoformat(fecha_iso).strftime("%d-%m-%Y")
    except (TypeError, ValueError):
        return fecha_iso or ""
