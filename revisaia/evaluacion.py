"""Evaluación de las alertas contra una revisión manual.

La hoja Referencia de una planilla trae la columna ID y, en cada certificación, las reglas o los
tipos de error que una persona marcó: columnas «Reglas esperadas» o «Tipos de error» (vea
config/taxonomia.toml). La unidad de evaluación es la combinación certificación × regla, o
certificación × tipo de error. Una consulta que la IA aún no resuelve queda como pendiente y no
se cuenta.

`evaluate` conserva la comparación de la muestra sintética de cuatro columnas.
"""
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
import re

from openpyxl import load_workbook

from revisaia.fechas import header_key
from revisaia.taxonomia import buscar_tipo

COLUMNA_REGLAS = "reglas esperadas"
COLUMNA_TIPOS = "tipos de error"
ID_REGLA = re.compile(r"[A-Z]\d{2}")


@dataclass(frozen=True)
class Referencia:
    """Marcas de la revisión manual por ID de certificación."""
    reglas: dict          # id → frozenset de reglas, si la hoja trae «Reglas esperadas»
    tipos: dict           # id → frozenset de identificadores de tipo, si trae «Tipos de error»

    @property
    def ids(self):
        return set(self.reglas) | set(self.tipos)


def _hoja_referencia(data):
    book = load_workbook(BytesIO(data), read_only=True, data_only=True)
    try:
        if "Referencia" not in book.sheetnames:
            return None
        return [list(r) for r in book["Referencia"].values]
    finally:
        book.close()


def es_referencia_por_regla(data):
    """True si la planilla trae una hoja Referencia con reglas o tipos de error esperados."""
    filas = _hoja_referencia(data)
    encabezados = {header_key(v) for v in (filas[0] if filas else [])}
    return bool(encabezados & {COLUMNA_REGLAS, COLUMNA_TIPOS})


def leer_referencia(data, tipos):
    filas = _hoja_referencia(data)
    if not filas:
        raise ValueError("La planilla no tiene una hoja Referencia")
    encabezados = [header_key(v) for v in filas[0]]
    if "id" not in encabezados:
        raise ValueError("La hoja Referencia necesita la columna ID")
    i_id = encabezados.index("id")
    i_reglas = encabezados.index(COLUMNA_REGLAS) if COLUMNA_REGLAS in encabezados else None
    i_tipos = encabezados.index(COLUMNA_TIPOS) if COLUMNA_TIPOS in encabezados else None
    if i_reglas is None and i_tipos is None:
        raise ValueError("La hoja Referencia necesita la columna «Reglas esperadas» o «Tipos de error»")
    reglas, marcados, problemas = {}, {}, []

    def celda(fila, i):
        return "" if i is None or i >= len(fila) or fila[i] is None else str(fila[i]).strip()

    for fila in filas[1:]:
        ident = celda(fila, i_id)
        if not ident:
            continue
        if ident in reglas or ident in marcados:
            raise ValueError(f"ID repetido en la hoja Referencia: {ident}")
        if i_reglas is not None:
            ids = {r.upper() for r in re.split(r"[,;\s]+", celda(fila, i_reglas)) if r}
            problemas += [r for r in ids if not ID_REGLA.fullmatch(r)]
            reglas[ident] = frozenset(ids)
        if i_tipos is not None:
            nombres = [t.strip() for t in re.split(r"[,;]", celda(fila, i_tipos)) if t.strip()]
            encontrados = [(n, buscar_tipo(tipos, n)) for n in nombres]
            problemas += [n for n, t in encontrados if t is None]
            marcados[ident] = frozenset(t.id for _, t in encontrados if t)
    if problemas:
        raise ValueError(f"Valores no reconocidos en la hoja Referencia: {', '.join(sorted(set(problemas)))}")
    return Referencia(reglas, marcados)


def buscar_lote(db, data, ids, lote=None):
    """El lote que corresponde a la referencia: el indicado, el de la misma planilla o el más
    reciente que contiene todos sus ID."""
    if lote:
        hallados = [r["hash"] for r in db.execute("SELECT hash FROM lotes WHERE hash LIKE ?", (lote + "%",))]
        if len(hallados) != 1:
            raise ValueError(f"El lote «{lote}» no existe o no es único")
        candidatos = hallados
    else:
        propio = sha256(data).hexdigest()
        candidatos = [r["hash"] for r in db.execute(
            "SELECT hash FROM lotes ORDER BY hash=? DESC, rowid DESC", (propio,))]
    for candidato in candidatos:
        presentes = {r[0] for r in db.execute("SELECT certificacion FROM filas WHERE lote=?", (candidato,))}
        if ids <= presentes:
            return candidato
        if lote:
            faltan = sorted(ids - presentes)
            raise ValueError(f"Faltan en el lote {len(faltan)} ID de la referencia, por ejemplo {faltan[0]}")
    raise ValueError("Ningún lote importado contiene todos los ID de la hoja Referencia. "
                     "Importe primero la planilla de certificaciones.")


def metricas(vp, fp, fn, vn):
    """Precisión, sensibilidad, F1, porcentaje de acuerdo y kappa de Cohen. None si no se puede
    calcular, por ejemplo la precisión de una regla sin alertas."""
    n = vp + fp + fn + vn
    acuerdo = (vp + vn) / n if n else None
    esperado = ((vp + fp) * (vp + fn) + (fn + vn) * (fp + vn)) / n ** 2 if n else None
    return {
        "precision": vp / (vp + fp) if vp + fp else None,
        "sensibilidad": vp / (vp + fn) if vp + fn else None,
        "f1": 2 * vp / (2 * vp + fp + fn) if vp + fp + fn else None,
        "acuerdo": acuerdo,
        "kappa": (acuerdo - esperado) / (1 - esperado) if n and esperado < 1 else None,
    }


def _matriz(unidades):
    """unidades: pares (esperado, predicho) con predicho None si está pendiente."""
    conteo = dict(vp=0, fp=0, fn=0, vn=0, pendientes=0)
    for esperado, predicho in unidades:
        if predicho is None:
            conteo["pendientes"] += 1
        else:
            conteo[{(True, True): "vp", (False, True): "fp", (True, False): "fn",
                    (False, False): "vn"}[(esperado, predicho)]] += 1
    return {**conteo, **metricas(conteo["vp"], conteo["fp"], conteo["fn"], conteo["vn"])}


def evaluar_reglas(db, lote, referencia, nombres, tipos):
    """Matriz de confusión por regla y por tipo de error, y control de equidad por competencia
    y zona, sobre las certificaciones de la referencia."""
    filas = {}
    for r in db.execute("SELECT id,certificacion,competencia,zona,ia FROM filas WHERE lote=?", (lote,)):
        if r["certificacion"] in referencia.ids:
            if r["certificacion"] in filas:
                raise ValueError(f"El ID {r['certificacion']} aparece más de una vez en el lote")
            filas[r["certificacion"]] = dict(r)
    alertas, metodos = defaultdict(set), defaultdict(lambda: defaultdict(int))
    evidencias = {}
    for a in db.execute("SELECT a.registro,a.regla,a.metodo,a.evidencia,a.motivo FROM alertas a "
                        "JOIN filas f ON f.id=a.registro WHERE f.lote=?", (lote,)):
        alertas[a["registro"]].add(a["regla"])
        metodos[a["regla"]][a["metodo"]] += 1
        evidencias.setdefault((a["registro"], a["regla"]), (a["evidencia"], a["motivo"]))
    pendientes = defaultdict(set)
    for c in db.execute("SELECT c.registro,c.regla FROM consultas c JOIN filas f ON f.id=c.registro "
                        "WHERE f.lote=? AND c.estado='Pendiente'", (lote,)):
        pendientes[c["registro"]].add(c["regla"])
    for f in filas.values():
        if f["ia"] == "Pendiente":
            pendientes[f["id"]].add("C01")

    def predicho(fila, reglas):
        if alertas[fila["id"]] & set(reglas):
            return True
        return None if pendientes[fila["id"]] & set(reglas) else False

    resultado = {"lote": lote, "filas": len(filas), "reglas": [], "tipos": [], "equidad": {},
                 "discrepancias": []}
    unidades_por_fila = defaultdict(list)
    if referencia.reglas:
        mencionadas = {r for marcadas in referencia.reglas.values() for r in marcadas}
        orden = list(nombres) + sorted(mencionadas - set(nombres))
        for regla in orden:
            unidades = []
            for ident, fila in filas.items():
                unidad = (regla in referencia.reglas[ident], predicho(fila, [regla]))
                unidades.append(unidad)
                unidades_por_fila[ident].append(unidad)
                if unidad[1] is not None and unidad[0] != unidad[1]:
                    evidencia, motivo = evidencias.get((fila["id"], regla), (None, None))
                    resultado["discrepancias"].append({
                        "id": ident, "regla": regla,
                        "tipo": "Falsa alerta (FP)" if unidad[1] else "Omisión (FN)",
                        "evidencia": evidencia, "motivo": motivo})
            alertas_regla = metodos.get(regla, {})
            resultado["reglas"].append({
                "regla": regla, "nombre": nombres.get(regla, "Sin implementar"), **_matriz(unidades),
                "alertas_ia": alertas_regla.get("IA", 0),
                "alertas_reglas": sum(v for k, v in alertas_regla.items() if k != "IA")})
        resultado["total"] = _matriz([u for us in unidades_por_fila.values() for u in us])
    for tipo in tipos:
        unidades = []
        for ident, fila in filas.items():
            esperado = (tipo.id in referencia.tipos.get(ident, ())
                        or bool(set(tipo.reglas) & referencia.reglas.get(ident, frozenset())))
            unidad = (esperado, predicho(fila, tipo.reglas))
            unidades.append(unidad)
            if not referencia.reglas:
                unidades_por_fila[ident].append(unidad)
        resultado["tipos"].append({"tipo": tipo.id, "nombre": tipo.nombre,
                                   "reglas": ", ".join(tipo.reglas) or "—", **_matriz(unidades)})
    for campo in ("competencia", "zona"):
        grupos = defaultdict(list)
        for ident, fila in filas.items():
            grupos[fila[campo] or "(sin dato)"].append(ident)
        resultado["equidad"][campo] = [{
            campo: grupo, "filas": len(ids),
            "con_alerta": sum(1 for i in ids if alertas[filas[i]["id"]]),
            "tasa_alerta": sum(1 for i in ids if alertas[filas[i]["id"]]) / len(ids),
            **{k: v for k, v in _matriz([u for i in ids for u in unidades_por_fila[i]]).items()
               if k in ("vp", "fp", "fn", "pendientes", "precision", "sensibilidad")},
        } for grupo, ids in sorted(grupos.items())]
    return resultado


def formatear(resultado):
    """Tabla de texto para la línea de comandos."""
    def num(v):
        return "—" if v is None else f"{v:.2f}"

    lineas = [f"Lote {resultado['lote'][:12]} · {resultado['filas']} certificaciones de la referencia"]
    for titulo, filas, clave in (("Por regla", resultado["reglas"], "regla"),
                                 ("Por tipo de error", resultado["tipos"], "nombre")):
        if not filas:
            continue
        lineas += ["", titulo, f"{'':26} {'VP':>4} {'FP':>4} {'FN':>4} {'VN':>4} {'Pend':>5} "
                   f"{'Prec':>5} {'Sens':>5} {'F1':>5} {'Kappa':>6}"]
        for f in filas + ([{clave: "Total", **resultado["total"]}] if clave == "regla" else []):
            lineas.append(f"{str(f[clave])[:26]:26} {f['vp']:>4} {f['fp']:>4} {f['fn']:>4} {f['vn']:>4} "
                          f"{f['pendientes']:>5} {num(f['precision']):>5} {num(f['sensibilidad']):>5} "
                          f"{num(f['f1']):>5} {num(f['kappa']):>6}")
    if resultado["discrepancias"]:
        lineas += ["", "Discrepancias con la referencia (casos para ajustar las reglas)"]
        for d in resultado["discrepancias"]:
            detalle = f" · {d['evidencia']}" if d["evidencia"] else ""
            lineas.append(f"{d['id']:14} {d['regla']:4} {d['tipo']}{detalle}"[:110])
    return "\n".join(lineas)


def evaluate(db, path):
    """Muestra sintética de cuatro columnas: fecha posterior y dictámenes de coherencia."""
    digest = sha256(path.read_bytes()).hexdigest()
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        reference = {ident: (future, semantic) for ident, future, semantic in
                     list(book["Referencia"].values)[1:]}
    finally:
        book.close()
    rows = db.execute("""SELECT f.*, EXISTS(SELECT 1 FROM alertas a WHERE
        a.registro=f.id AND a.regla='C04') posterior
        FROM filas f WHERE f.lote=?""", (digest,)).fetchall()
    if len(rows) != len(reference) or {r["certificacion"] for r in rows} != set(reference):
        raise ValueError("La muestra importada debe corresponder a la pauta")
    results = {}
    for name in ("Fecha posterior", "Contradicción semántica", "Derivación a revisión semántica"):
        stats = dict(aciertos_positivos=0, aciertos_negativos=0, falsas_alertas=0, omisiones=0,
                     pendientes=0, sin_dictamen=0)
        for row in rows:
            future, semantic = reference[row["certificacion"]]
            if name == "Fecha posterior":
                expected, actual = future, bool(row["posterior"])
            elif row["ia"] == "Completada":
                prediction = json.loads(row["detalle"])["resultado"]
                if name == "Contradicción semántica":
                    expected = semantic == "contradiccion"
                    actual = prediction == "contradiccion"
                else:
                    expected = semantic != "coherente"
                    actual = prediction != "coherente"
            else:
                stats["sin_dictamen" if row["ia"] == "Sin dictamen" else "pendientes"] += 1
                continue
            if expected:
                key = "aciertos_positivos" if actual else "omisiones"
            else:
                key = "falsas_alertas" if actual else "aciertos_negativos"
            stats[key] += 1
        results[name] = stats
    return results
