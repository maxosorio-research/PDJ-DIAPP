from contextlib import closing
import streamlit as st
from revisaia.almacenamiento import connect
from revisaia.config import MODEL
from revisaia.ia import process_ai
from revisaia.ingesta import INGEST_ERRORS, ingest, reject
from revisaia.reglas import cargar

st.set_page_config(page_title="RevisaIA · CINJ", layout="wide")
st.title("RevisaIA")
page = st.radio("Vista", ["Resumen", "Ingestas", "Bandeja", "Análisis"], horizontal=True)
try:
    RULE_NAMES = {d.id: d.nombre for d in cargar()}
except (OSError, ValueError) as exc:
    RULE_NAMES = {}
    st.warning(f"El catálogo de reglas tiene un error y las importaciones se rechazarán: {exc}")
RULE_NAMES["C01"] = "Coherencia entre glosa y observación (IA)"


def table(db, sql, params=()):
    return [dict(row) for row in db.execute(sql, params)]


def rule_label(alert):
    name = RULE_NAMES.get(alert["regla"], "")
    return f"{alert['control']} · {name}" if name else alert["control"]


with closing(connect()) as db:
    if page == "Ingestas":
        uploaded = st.file_uploader("Excel de certificaciones (el notificador se seudonimiza al importar)",
                                    type=["xlsx"])
        if st.button("Importar lote", disabled=uploaded is None):
            try:
                st.success(ingest(db, uploaded.name, uploaded.getvalue()))
            except INGEST_ERRORS as exc:
                st.error(reject(db, uploaded.name, exc))
        model = st.text_input("Modelo local", MODEL)
        limit = st.number_input("Máximo de filas por ejecución manual", 1, 1000, 5)
        if st.button("Analizar pendientes con Ollama", disabled=not model.strip()):
            with st.spinner("Analizando observaciones"):
                counts = process_ai(db, model.strip(), limit)
            st.write(counts or "Sin observaciones pendientes.")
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
            cols = st.columns(4)
            for col, label, value in zip(cols, ["Filas revisadas por reglas", "IA completada / seleccionada",
                                               "Alertas", "Por resolver"], [total,f"{completed} / {selected}",alerts,pending]):
                col.metric(label, value)
            st.caption(f"Hoja de origen · {lot['hoja']}")
            st.dataframe(table(db, "SELECT ia AS etapa_ia,count(*) AS filas FROM filas WHERE lote=? GROUP BY ia", params))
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
        else:
            st.subheader("Alertas por regla y resolución")
            summary = table(db, """SELECT coalesce(regla,control) AS regla,estado,count(*) AS cantidad
                FROM bandeja WHERE lote=? GROUP BY 1,2 ORDER BY cantidad DESC""", params)
            if summary:
                st.bar_chart(summary, x="regla", y="cantidad", color="estado",
                             x_label="Regla", y_label="Alertas")
                st.dataframe(summary)
            else:
                st.info("Este lote todavía no tiene alertas.")
