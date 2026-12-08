from contextlib import closing
import csv
from io import StringIO

import streamlit as st
import streamlit.components.v1 as components

from revisaia import config
from revisaia.almacenamiento import connect
from revisaia.evaluacion import buscar_lote, es_referencia_por_regla, evaluar_reglas, leer_referencia
from revisaia.ia import process_ai
from revisaia.ingesta import INGEST_ERRORS, ingest, reject
from revisaia.reglas import EXTERNAS, cargar, nombres, orientaciones
from revisaia.reportes import (excel_general, html_individual, notificadores, reporte_general,
                               retroalimentacion)
from revisaia.taxonomia import cargar_taxonomia

st.set_page_config(page_title="RevisaIA · CINJ", layout="wide")
st.title("RevisaIA")
page = st.radio("Vista", ["Resumen", "Ingestas", "Bandeja", "Análisis", "Evaluación", "Reportes"], horizontal=True)
try:
    CATALOGO = cargar()
    RULE_NAMES = nombres(CATALOGO)
    TIPOS = cargar_taxonomia(RULE_NAMES)
    ORIENTACIONES = orientaciones(CATALOGO)
except (OSError, ValueError) as exc:
    RULE_NAMES, TIPOS, ORIENTACIONES = dict(EXTERNAS), [], {}
    st.warning(f"El catálogo de reglas o la taxonomía tienen un error y las importaciones se rechazarán: {exc}")
METRICAS = {k: st.column_config.NumberColumn(format="%.2f")
            for k in ("precision", "sensibilidad", "f1", "acuerdo", "kappa", "tasa_alerta")}


def table(db, sql, params=()):
    return [dict(row) for row in db.execute(sql, params)]


def rule_label(alert):
    name = RULE_NAMES.get(alert["regla"], "")
    return f"{alert['control']} · {name}" if name else alert["control"]


def as_csv(rows):
    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), delimiter=";")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8-sig")


with closing(connect()) as db:
    if page == "Ingestas":
        uploaded = st.file_uploader("Excel de certificaciones (el notificador se seudonimiza al importar)",
                                    type=["xlsx"])
        if st.button("Importar lote", disabled=uploaded is None):
            try:
                st.success(ingest(db, uploaded.name, uploaded.getvalue()))
            except INGEST_ERRORS as exc:
                st.error(reject(db, uploaded.name, exc))
        model = st.text_input("Modelo local", config.MODEL)
        limit = st.number_input("Máximo de casos por ejecución manual", 1, 1000, 5)
        st.caption("La IA revisa primero la coherencia entre glosa y observación (C01) y luego las "
                   "consultas de las reglas que los términos no resolvieron.")
        if st.button("Analizar pendientes con Ollama", disabled=not model.strip()):
            with st.spinner("Analizando observaciones"):
                counts = process_ai(db, model.strip(), limit)
            st.write(counts or "Sin casos pendientes.")
        st.dataframe(table(db, "SELECT fecha AS fecha_utc,archivo,estado,detalle FROM ingestas ORDER BY id DESC LIMIT 200"))
    else:
        lots = table(db, "SELECT hash,archivo,hoja FROM lotes ORDER BY rowid DESC")
        if not lots:
            st.info("Importa una planilla desde Ingestas para comenzar.")
            st.stop()
        lot = st.selectbox("Lote", lots, format_func=lambda x: f"{x['archivo']} · {x['hash'][:8]}")
        params = (lot["hash"],)
        if page == "Resumen":
            total, selected, completed = db.execute("""SELECT count(*), count(*) FILTER(WHERE ia!='No evaluable'),
                count(*) FILTER(WHERE ia='Completada') FROM filas WHERE lote=?""", params).fetchone()
            alerts, pending = db.execute("""SELECT count(*), count(*) FILTER(WHERE estado='Pendiente')
                FROM bandeja WHERE lote=?""", params).fetchone()
            queries = db.execute("""SELECT count(*) FROM consultas c JOIN filas f ON f.id=c.registro
                WHERE f.lote=? AND c.estado='Pendiente'""", params).fetchone()[0]
            cols = st.columns(5)
            for col, label, value, help in zip(
                    cols, ["Filas revisadas por reglas", "Coherencia IA (C01)", "Consultas IA pendientes",
                           "Alertas", "Por resolver"],
                    [total, f"{completed} / {selected}", queries, alerts, pending],
                    [None, "Filas con dictamen del modelo / filas con glosa y observación",
                     "Casos que los términos de las reglas con respaldo de IA no resolvieron", None, None]):
                col.metric(label, value, help=help)
            st.caption(f"Hoja de origen · {lot['hoja']}")
            left, right = st.columns(2)
            left.markdown("**Coherencia entre glosa y observación (C01)**")
            left.dataframe(table(db, "SELECT ia AS etapa_ia,count(*) AS filas FROM filas WHERE lote=? GROUP BY ia", params))
            right.markdown("**Consultas de reglas a la IA**")
            right.dataframe(table(db, """SELECT c.regla,c.estado,count(*) AS casos FROM consultas c
                JOIN filas f ON f.id=c.registro WHERE f.lote=? GROUP BY 1,2 ORDER BY 1,2""", params))
        elif page == "Bandeja":
            status = st.selectbox("Estado", ["Pendiente","Confirmada","Descartada","Reclasificada"])
            alerts = table(db, "SELECT * FROM bandeja WHERE lote=? AND estado=? ORDER BY fila,id",
                           (*params,status))
            if not alerts:
                st.info("Sin alertas en este estado.")
                st.stop()
            case = st.selectbox("Alerta", alerts, format_func=lambda x: f"Fila {x['fila']} · {x['certificacion']} · {rule_label(x)}")
            st.caption(" · ".join(str(v) for v in (
                rule_label(case), f"método {case['metodo']}" if case["metodo"] else None,
                case["severidad"], f"campo {case['campo']}" if case["campo"] else None) if v))
            for field, label in (("competencia", "Competencia"), ("codigo", "Código"),
                                 ("notificador", "Notificador"), ("glosa", "Glosa"),
                                 ("observacion", "Observación"), ("evidencia", "Evidencia"),
                                 ("motivo", "Motivo")):
                if case[field] is not None:
                    st.text(f"{label} · {case[field]}")
            with st.form(f"resolver-{case['id']}"):
                state = st.selectbox("Resolución", ["Confirmada","Descartada","Reclasificada"])
                reviewer = st.text_input("Identificador del revisor")
                note = st.text_input("Fundamento o nueva clasificación")
                if st.form_submit_button("Guardar decisión"):
                    if reviewer.strip() and note.strip():
                        with db:
                            db.execute("INSERT INTO decisiones(alerta,estado,revisor,motivo) VALUES(?,?,?,?)",
                                       (case["id"],state,reviewer.strip(),note.strip()))
                        st.rerun()
                    else:
                        st.error("Indica el revisor y el fundamento.")
            st.dataframe(table(db, "SELECT fecha,estado,revisor,motivo FROM decisiones WHERE alerta=? ORDER BY id DESC",
                               (case["id"],)))
        elif page == "Análisis":
            st.subheader("Alertas por regla y resolución")
            summary = table(db, """SELECT coalesce(regla,control) AS regla,estado,count(*) AS cantidad
                FROM bandeja WHERE lote=? GROUP BY 1,2 ORDER BY cantidad DESC""", params)
            if not summary:
                st.info("Este lote todavía no tiene alertas.")
                st.stop()
            st.bar_chart(summary, x="regla", y="cantidad", color="estado",
                         x_label="Regla", y_label="Alertas")
            st.dataframe(summary)
            st.subheader("Alertas por tipo de error de la base de calidad")
            por_regla = {r["regla"]: r["filas"] for r in table(db, """SELECT regla,
                count(DISTINCT registro) AS filas FROM bandeja WHERE lote=? GROUP BY regla""", params)}
            tipos = [{"tipo": t.nombre, "reglas": ", ".join(t.reglas) or "—",
                      "certificaciones": db.execute(f"""SELECT count(DISTINCT registro) FROM bandeja
                          WHERE lote=? AND regla IN ({",".join("?" * len(t.reglas)) or "NULL"})""",
                                                   (*params, *t.reglas)).fetchone()[0]}
                     for t in TIPOS]
            st.bar_chart(tipos, x="tipo", y="certificaciones", x_label="Tipo de error",
                         y_label="Certificaciones con alerta", horizontal=True)
            st.dataframe(tipos)
            sin_tipo = sorted(set(por_regla) - {r for t in TIPOS for r in t.reglas})
            if sin_tipo:
                st.caption(f"Reglas sin tipo de error en config/taxonomia.toml: {', '.join(sin_tipo)}")
        elif page == "Evaluación":
            st.caption("Compara las alertas del lote con una revisión manual. La hoja Referencia trae la "
                       "columna ID y, por certificación, «Reglas esperadas» o «Tipos de error».")
            uploaded = st.file_uploader("Planilla con hoja Referencia (si el lote importado no la trae)",
                                        type=["xlsx"])
            original = config.DATA / "bronze" / lot["hash"] / "original.xlsx"
            data = uploaded.getvalue() if uploaded else None
            if data is None and original.is_file() and es_referencia_por_regla(original.read_bytes()):
                data = original.read_bytes()
                st.caption("Se usa la hoja Referencia de la planilla importada.")
            if data is None:
                st.info("Sube la planilla de la revisión manual para evaluar este lote.")
                st.stop()
            try:
                referencia = leer_referencia(data, TIPOS)
                buscar_lote(db, data, referencia.ids, lot["hash"])
                result = evaluar_reglas(db, lot["hash"], referencia, RULE_NAMES, TIPOS)
            except (OSError, ValueError, KeyError) as exc:
                st.error(f"No se pudo evaluar: {exc}")
                st.stop()
            cols = st.columns(4)
            cols[0].metric("Certificaciones evaluadas", result["filas"])
            if result["reglas"]:
                total = result["total"]
                for col, label, key in zip(cols[1:], ["Precisión", "Sensibilidad", "Kappa"],
                                           ["precision", "sensibilidad", "kappa"]):
                    col.metric(label, "—" if total[key] is None else f"{total[key]:.2f}")
                if total["pendientes"]:
                    st.warning(f"{total['pendientes']} combinaciones certificación × regla esperan a la IA "
                               "y no se cuentan. Ejecute el análisis con Ollama desde Ingestas.")
                st.subheader("Matriz de confusión por regla")
                st.dataframe(result["reglas"], column_config=METRICAS, hide_index=True)
                st.download_button("Descargar CSV por regla", as_csv(result["reglas"]),
                                   f"evaluacion_reglas_{lot['hash'][:8]}.csv", "text/csv")
                st.subheader("Discrepancias con la referencia")
                if result["discrepancias"]:
                    st.caption("Falsas alertas y omisiones, caso a caso: son el insumo para ajustar "
                               "los términos y parámetros de config/reglas.toml (actividad 2.5).")
                    st.dataframe(result["discrepancias"], hide_index=True)
                else:
                    st.caption("Sin discrepancias en las combinaciones ya resueltas.")
            st.subheader("Por tipo de error")
            st.dataframe(result["tipos"], column_config=METRICAS, hide_index=True)
            st.subheader("Equidad")
            left, right = st.columns(2)
            left.dataframe(result["equidad"]["competencia"], column_config=METRICAS, hide_index=True)
            right.dataframe(result["equidad"]["zona"], column_config=METRICAS, hide_index=True)
            st.caption("VP: alerta correcta · FP: alerta sin error marcado · FN: error sin alerta · VN: sin "
                       "error ni alerta. Una muestra sintética mide el funcionamiento en esos ejemplos; la "
                       "evaluación institucional requiere la muestra revisada por personas (actividad 2.2).")
        else:
            st.subheader("Reporte general")
            st.caption("Alertas vigentes: pendientes de revisión, confirmadas y reclasificadas. Los "
                       "porcentajes se calculan sobre las certificaciones del lote.")
            general = reporte_general(db, lot["hash"], RULE_NAMES, TIPOS)
            resumen = dict(general["resumen"])
            cols = st.columns(4)
            for col, clave in zip(cols, ["Certificaciones revisadas", "Certificaciones con alerta vigente",
                                         "Confirmadas", "Pendientes de revisión"]):
                col.metric(clave, resumen[clave])
            st.dataframe(general["tipos"], hide_index=True)
            with st.expander("Por regla, campo, competencia y zona"):
                for titulo, clave in (("Reglas", "reglas"), ("Campos", "campos"),
                                      ("Competencia", "competencia"), ("Zona", "zona")):
                    st.markdown(f"**{titulo}**")
                    st.dataframe(general[clave], hide_index=True)
            st.download_button("Descargar reporte general (Excel)", excel_general(general),
                               f"reporte_general_{lot['hash'][:8]}.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            st.subheader("Retroalimentación individual")
            codigos = notificadores(db, lot["hash"])
            if not codigos:
                st.info("Este lote no trae la columna NOTIFICADOR.")
                st.stop()
            codigo = st.selectbox("Notificador (código seudonimizado)", codigos)
            borrador = st.checkbox("Incluir alertas pendientes de revisión (borrador)")
            datos = retroalimentacion(db, lot["hash"], codigo, RULE_NAMES, TIPOS, ORIENTACIONES, borrador)
            html = html_individual(datos)
            st.caption("Por defecto solo cuenta las alertas confirmadas o reclasificadas en la Bandeja. "
                       "Se puede imprimir como PDF desde el navegador.")
            st.download_button("Descargar retroalimentación (HTML)", html.encode("utf-8"),
                               f"retroalimentacion_{codigo}.html", "text/html")
            components.html(html, height=700, scrolling=True)
