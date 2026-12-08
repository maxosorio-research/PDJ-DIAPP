"""Retroalimentación individual por notificador (actividades 3.2 y 3.3).

Identifica al notificador solo por su código seudonimizado y no muestra a nadie más: la
comparación con el equipo es un promedio. Por defecto cuenta solo las alertas que una persona
confirmó o reclasificó en la bandeja, para no devolver al notificador una falsa alerta.
"""
from collections import Counter
from datetime import datetime
from html import escape

from revisaia.reportes.datos import CONFIRMADAS, dma, info_lote, leer_alertas, porcentaje


def notificadores(db, lote):
    return [r[0] for r in db.execute("""SELECT DISTINCT notificador FROM filas WHERE lote=?
        AND coalesce(notificador,'')!='' ORDER BY notificador""", (lote,))]


def retroalimentacion(db, lote, codigo, nombres, tipos, orientaciones, incluir_pendientes=False):
    info = info_lote(db, lote)
    estados = CONFIRMADAS + (("Pendiente",) if incluir_pendientes else ())
    filas = [dict(r) for r in db.execute("""SELECT id,notificador,fecha FROM filas WHERE lote=?
        AND coalesce(notificador,'')!=''""", (lote,))]
    propias = [f for f in filas if f["notificador"] == codigo]
    if not propias:
        raise ValueError(f"El código {codigo} no tiene certificaciones en el lote")
    alertas = [a for a in leer_alertas(db, lote) if a["estado"] in estados and a["notificador"]]
    mias = [a for a in alertas if a["notificador"] == codigo]
    con_alerta = len({a["registro"] for a in mias})
    equipo = len({a["registro"] for a in alertas})
    fechas = sorted(f["fecha"] for f in propias if f["fecha"])
    tipo_de = {}
    for t in tipos:
        for r in t.reglas:
            tipo_de.setdefault(r, t.nombre)
    conteo = Counter(a["regla"] for a in mias)
    temas = [{"regla": r, "nombre": nombres.get(r, r), "tipo": tipo_de.get(r, "Otros"),
              "veces": n, "orientacion": orientaciones.get(r, "")}
             for r, n in sorted(conteo.items(), key=lambda x: (-x[1], x[0]))]
    detalle = [{"certificacion": a["certificacion"], "fecha": dma(a["fecha"]), "codigo": a["codigo"],
                "regla": a["regla"], "nombre": nombres.get(a["regla"], a["regla"]),
                "evidencia": a["evidencia"], "estado": a["estado"],
                "nota": a["nota"] if a["estado"] == "Reclasificada" else None}
               for a in sorted(mias, key=lambda a: (a["fecha"] or "", a["fila"], a["id"]))]
    return {"codigo": codigo, "planilla": info["archivo"], "lote": lote,
            "periodo": (dma(fechas[0]), dma(fechas[-1])) if fechas else None,
            "certificaciones": len(propias), "con_alerta": con_alerta,
            "porcentaje": porcentaje(con_alerta, len(propias)),
            "porcentaje_equipo": porcentaje(equipo, len(filas)),
            "notificadores": len({f["notificador"] for f in filas}),
            "temas": temas, "detalle": detalle, "incluye_pendientes": incluir_pendientes}


ESTILO = """
html{background:#fff;color-scheme:light}
body{font-family:"Segoe UI",Arial,sans-serif;color:#1f2933;background:#fff;max-width:860px;
 margin:32px auto;padding:0 24px;line-height:1.45}
h1{font-size:24px;margin:0 0 4px}h2{font-size:17px;margin:28px 0 8px;border-bottom:1px solid #d5dbe3;
 padding-bottom:4px}.meta{color:#52606d;font-size:13px}.cifras{display:flex;gap:12px;margin:20px 0}
.cifra{flex:1;border:1px solid #d5dbe3;border-radius:6px;padding:10px 14px}
.cifra b{display:block;font-size:22px}.cifra span{font-size:12px;color:#52606d}
.aviso{background:#fff4e5;border:1px solid #f0b429;border-radius:6px;padding:8px 12px;font-size:13px}
.tema{margin:10px 0 14px}.tema p{margin:2px 0}.tema .veces{color:#52606d;font-size:13px}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{border-bottom:1px solid #e4e7eb;
 text-align:left;padding:6px 8px;vertical-align:top}th{background:#f0f4f8}
td:nth-child(-n+3){white-space:nowrap}
.pie{margin-top:32px;color:#52606d;font-size:12px}
@media print{body{margin:0}.cifra,.aviso{break-inside:avoid}}
"""


def html_individual(datos):
    """Informe imprimible: se abre en el navegador y puede guardarse como PDF."""
    e = lambda v: escape(str(v)) if v not in (None, "") else "—"
    periodo = (f" · Período {datos['periodo'][0]} a {datos['periodo'][1]}" if datos["periodo"] else "")
    partes = [
        "<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'>",
        f"<title>Retroalimentación {e(datos['codigo'])}</title><style>{ESTILO}</style></head><body>",
        "<h1>Retroalimentación individual</h1>",
        f"<div class='meta'>Código {e(datos['codigo'])} · Planilla {e(datos['planilla'])}{periodo} · "
        f"Generado el {datetime.now().strftime('%d-%m-%Y')}</div>",
    ]
    if datos["incluye_pendientes"]:
        partes.append("<p class='aviso'>Borrador: incluye alertas que nadie ha revisado todavía. "
                      "No lo entregue sin revisarlas en la bandeja.</p>")
    partes.append("<div class='cifras'>")
    for valor, texto in (
            (datos["certificaciones"], "certificaciones revisadas"),
            (f"{datos['con_alerta']} ({datos['porcentaje']} %)", "con algún aspecto por mejorar"),
            (f"{datos['porcentaje_equipo']} %", f"promedio del equipo ({datos['notificadores']} notificadores)")):
        partes.append(f"<div class='cifra'><b>{e(valor)}</b><span>{e(texto)}</span></div>")
    partes.append("</div>")
    if not datos["temas"]:
        partes.append("<p>No se registraron aspectos por mejorar en este período. Gracias por "
                      "mantener la calidad de sus certificaciones.</p>")
    else:
        partes.append("<h2>Qué revisar</h2>")
        for t in datos["temas"]:
            veces = "1 vez" if t["veces"] == 1 else f"{t['veces']} veces"
            partes.append(f"<div class='tema'><p><b>{e(t['nombre'])}</b> "
                          f"<span class='veces'>· {e(t['tipo'])} · {veces}</span></p>"
                          f"<p>{e(t['orientacion'])}</p></div>")
        partes.append("<h2>Certificaciones</h2><table><tr><th>Certificación</th><th>Fecha</th>"
                      "<th>Código</th><th>Aspecto</th><th>Fragmento de la observación</th></tr>")
        for d in datos["detalle"]:
            aspecto = e(d["nombre"]) + (f"<br><i>Nota del revisor: {e(d['nota'])}</i>" if d["nota"] else "")
            if d["estado"] == "Pendiente":
                aspecto += "<br><i>Pendiente de revisión</i>"
            partes.append(f"<tr><td>{e(d['certificacion'])}</td><td>{e(d['fecha'])}</td>"
                          f"<td>{e(d['codigo'])}</td><td>{aspecto}</td><td>{e(d['evidencia'])}</td></tr>")
        partes.append("</table>")
    partes.append("<p class='pie'>Informe formativo generado por RevisaIA. "
                  + ("Incluye alertas confirmadas o reclasificadas por un revisor y alertas pendientes. "
                     if datos["incluye_pendientes"] else
                     "Considera solo alertas confirmadas o reclasificadas por un revisor. ")
                  + "Identifica al notificador únicamente por su código seudonimizado.</p></body></html>")
    return "".join(partes)
