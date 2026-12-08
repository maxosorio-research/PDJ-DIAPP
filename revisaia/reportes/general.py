"""Reporte general de un lote por tipo de error, regla, campo, competencia y zona (actividad 3.1).

Cuenta como vigentes las alertas que nadie descartó: pendientes de revisión, confirmadas y
reclasificadas. Cada tabla separa además las confirmadas, para distinguir lo detectado de lo
validado por una persona. No incluye notificadores: eso es la retroalimentación individual.
"""
from collections import Counter, defaultdict
from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from revisaia.reportes.datos import CONFIRMADAS, info_lote, leer_alertas, porcentaje

ESTADOS = {"Pendiente": "Pendientes de revisión", "Confirmada": "Confirmadas",
           "Reclasificada": "Reclasificadas", "Descartada": "Descartadas"}


def _conteos(alertas):
    """Alertas vigentes, confirmadas, pendientes y descartadas de un grupo."""
    estados = Counter(a["estado"] for a in alertas)
    return {"Alertas vigentes": sum(v for k, v in estados.items() if k != "Descartada"),
            "Confirmadas": sum(estados[k] for k in CONFIRMADAS),
            "Pendientes de revisión": estados["Pendiente"],
            "Descartadas": estados["Descartada"]}


def _certificaciones(alertas):
    return len({a["registro"] for a in alertas if a["estado"] != "Descartada"})


def reporte_general(db, lote, nombres, tipos):
    info = info_lote(db, lote)
    filas = [dict(r) for r in db.execute("SELECT id,competencia,zona,ia FROM filas WHERE lote=?", (lote,))]
    total = len(filas)
    alertas = leer_alertas(db, lote)
    por_regla = defaultdict(list)
    for a in alertas:
        por_regla[a["regla"]].append(a)
    con_alerta = _certificaciones(alertas)
    estados = Counter(a["estado"] for a in alertas)
    consultas = db.execute("""SELECT count(*) FROM consultas c JOIN filas f ON f.id=c.registro
        WHERE f.lote=? AND c.estado='Pendiente'""", (lote,)).fetchone()[0]
    resumen = [
        ("Planilla", info["archivo"]), ("Hoja", info["hoja"]), ("Lote", info["hash"][:12]),
        ("Importado (UTC)", info["creado"]), ("Generado", datetime.now().strftime("%d-%m-%Y %H:%M")),
        ("Certificaciones revisadas", total),
        ("Certificaciones con alerta vigente", con_alerta),
        ("% de certificaciones con alerta vigente", porcentaje(con_alerta, total)),
        ("Alertas", len(alertas)),
        *[(nombre, estados[estado]) for estado, nombre in ESTADOS.items()],
        ("Consultas a la IA sin resolver", consultas),
        ("Filas sin dictamen de coherencia (C01)", sum(1 for f in filas if f["ia"] == "Pendiente")),
    ]

    reglas_conocidas = list(nombres) + sorted(set(por_regla) - set(nombres))
    reglas = [{"Regla": r, "Nombre": nombres.get(r, "Fuera del catálogo actual"),
               "Campo": ", ".join(sorted({a["campo"] or "—" for a in por_regla[r]})) or "—",
               "Certificaciones": _certificaciones(por_regla[r]),
               "% de certificaciones": porcentaje(_certificaciones(por_regla[r]), total),
               **_conteos(por_regla[r]),
               "Detectadas por IA": sum(1 for a in por_regla[r] if a["metodo"] == "IA")}
              for r in reglas_conocidas]

    con_tipo = {r for t in tipos for r in t.reglas}
    grupos_tipo = [(t.nombre, ", ".join(t.reglas) or "—", [a for a in alertas if a["regla"] in t.reglas])
                   for t in tipos]
    sin_tipo = [a for a in alertas if a["regla"] not in con_tipo]
    if sin_tipo:
        grupos_tipo.append(("Sin tipo de error", ", ".join(sorted({a["regla"] for a in sin_tipo})), sin_tipo))
    por_tipo = [{"Tipo de error": nombre, "Reglas": ids, "Certificaciones": _certificaciones(grupo),
                 "% de certificaciones": porcentaje(_certificaciones(grupo), total), **_conteos(grupo)}
                for nombre, ids, grupo in grupos_tipo]

    por_campo = defaultdict(list)
    for a in alertas:
        por_campo[a["campo"] or "(sin campo)"].append(a)
    campos = sorted(({"Campo": campo, "Certificaciones": _certificaciones(grupo),
                      "% de certificaciones": porcentaje(_certificaciones(grupo), total), **_conteos(grupo)}
                     for campo, grupo in por_campo.items()), key=lambda f: -f["Alertas vigentes"])

    def por_grupo(campo, titulo):
        ids = defaultdict(set)
        for f in filas:
            ids[f[campo] or "(sin dato)"].add(f["id"])
        tablas = []
        for grupo, registros in sorted(ids.items()):
            propias = [a for a in alertas if a["registro"] in registros]
            tablas.append({titulo: grupo, "Certificaciones": len(registros),
                           "Con alerta vigente": _certificaciones(propias),
                           "% con alerta": porcentaje(_certificaciones(propias), len(registros)),
                           **_conteos(propias)})
        return tablas

    detalle = [{"Fila": a["fila"], "Certificación": a["certificacion"], "Competencia": a["competencia"],
                "Código": a["codigo"], "Regla": a["regla"], "Nombre": nombres.get(a["regla"], ""),
                "Campo": a["campo"], "Método": a["metodo"], "Severidad": a["severidad"],
                "Estado": a["estado"], "Evidencia": a["evidencia"], "Motivo": a["motivo"]}
               for a in alertas]
    return {"lote": lote, "resumen": resumen, "tipos": por_tipo, "reglas": reglas, "campos": campos,
            "competencia": por_grupo("competencia", "Competencia"), "zona": por_grupo("zona", "Zona"),
            "detalle": detalle}


HOJAS = (("Tipos de error", "tipos"), ("Reglas", "reglas"), ("Campos", "campos"),
         ("Competencia", "competencia"), ("Zona", "zona"), ("Detalle", "detalle"))


def excel_general(reporte):
    """El reporte como planilla Excel: una hoja por tabla."""
    book = Workbook()
    hoja = book.active
    hoja.title = "Resumen"
    hoja.append(["Reporte general de RevisaIA"])
    hoja["A1"].font = Font(bold=True, size=14)
    for clave, valor in reporte["resumen"]:
        hoja.append([clave, valor])
    hoja.append([])
    hoja.append(["Alertas vigentes: pendientes de revisión, confirmadas y reclasificadas. "
                 "Los porcentajes se calculan sobre las certificaciones revisadas del lote."])
    hoja.column_dimensions["A"].width = 42
    hoja.column_dimensions["B"].width = 40
    encabezado = PatternFill("solid", fgColor="DDE5F0")
    for titulo, clave in HOJAS:
        hoja = book.create_sheet(titulo)
        filas = reporte[clave]
        if not filas:
            hoja.append(["Sin datos"])
            continue
        columnas = list(filas[0])
        hoja.append(columnas)
        for celda in hoja[1]:
            celda.font = Font(bold=True)
            celda.fill = encabezado
            celda.alignment = Alignment(wrap_text=True, vertical="top")
        for fila in filas:
            hoja.append([fila[c] for c in columnas])
        for i, columna in enumerate(columnas, 1):
            largo = max(len(str(columna)), *(len(str(f[columna] or "")) for f in filas))
            hoja.column_dimensions[hoja.cell(1, i).column_letter].width = min(max(largo + 2, 10), 60)
        hoja.freeze_panes = "A2"
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()
