"""Catálogo de reglas legible: genera docs/CATALOGO_REGLAS.md desde config/reglas.toml y
config/taxonomia.toml, para que la contraparte revise los criterios sin leer el TOML."""
import tomllib

from revisaia import config, reglas
from revisaia.taxonomia import cargar_taxonomia

DESTINO = config.ROOT / "docs" / "CATALOGO_REGLAS.md"
METODOS = {"D": "Determinística", "T": "Texto", "IA": "IA"}
# Descripción de los parámetros; un parámetro nuevo se muestra con su nombre.
PARAMETROS = {
    "prefijos_positivos": "Tramitación positiva: códigos que comienzan con",
    "codigos_negativos": "Gestión negativa: códigos",
    "prefijos_negativos": "Gestión negativa: códigos que comienzan con",
    "documentos": "Documentos que se reconocen en la observación",
    "entrega": "Frases que describen una entrega (se ignoran si van negadas)",
    "codigos": "Se aplica a los códigos",
    "competencias": "Se aplica a las competencias",
    "excluir_codigos": "No se aplica a los códigos",
    "minimo_palabras": "Palabras de tres o más letras exigidas",
    "codigos_con_apercibimiento": "Códigos que exigen el apercibimiento 26",
    "patron_apercibimiento": "Expresión que reconoce el apercibimiento 26",
    "patron": "Expresión que se busca",
    "eventos_futuros": "Términos que anuncian un evento futuro (su fecha no se marca)",
    "ventana_evento": "Caracteres máximos entre el término y la fecha",
    "anios": "Años de antigüedad",
    "conserje": "Términos que indican al conserje",
    "confirma": "Términos de confirmación del domicilio (se ignoran si van negados)",
    "acceso": "Términos de negativa de acceso",
    "sii": "Términos que indican la consulta al SII",
    "mapas": "Mapas reconocidos (cada término cuenta como un mapa)",
    "minimo_mapas": "Mínimo de mapas distintos por código",
    "expresiones": "Expresiones que indican quién informa (se ignoran si van negadas)",
}
# Reglas de la hoja REGLAS que todavía no se implementan (preguntas del plan de desarrollo).
PENDIENTES = {
    "R09": "Conserje con número de departamento: necesita la dirección, que la exportación no trae (P2).",
    "R12": "Laboral positiva (fojas, supuestos legales, lugar y dirección): necesita la dirección (P2).",
}
OMITIR = {"respaldo_ia", "criterio_ia"}
META = {"nombre", "version", "metodo", "severidad", "campo", "orientacion", "activa"}


def _valor(v):
    if isinstance(v, list):
        return ", ".join(f"«{x}»" if isinstance(x, str) else str(x) for x in v) or "(ninguno)"
    if isinstance(v, dict):
        return ", ".join(f"{k}: {x}" for k, x in v.items())
    if isinstance(v, str):
        return f"`{v}`"
    return str(v)


def _parametros(tabla):
    return [f"- {PARAMETROS.get(k, k)}: {_valor(v)}" for k, v in tabla.items() if k not in OMITIR]


def markdown(ruta_reglas=None, ruta_taxonomia=None):
    catalogo = reglas.cargar(ruta_reglas)
    nombres = reglas.nombres(catalogo)
    tipos = cargar_taxonomia(nombres, ruta_taxonomia)
    with open(ruta_reglas or config.REGLAS, "rb") as archivo:
        crudo = tomllib.load(archivo)
    comun = crudo.pop("comun", {})
    tipos_de = {r: [t.nombre for t in tipos if r in t.reglas] for r in nombres}
    orientaciones = reglas.orientaciones(catalogo)
    lineas = [
        "# Catálogo de reglas de RevisaIA", "",
        "Generado desde `config/reglas.toml` y `config/taxonomia.toml` con "
        "`python -m revisaia catalogo`. No lo edite a mano: cambie el catálogo y vuelva a generarlo.",
        "", "Métodos: D compara campos estructurados; T busca términos en la observación; IA usa "
        "el modelo local. «T + IA» significa que, si los términos no resuelven el caso, decide la IA "
        "con el criterio indicado. Los términos no distinguen tildes ni mayúsculas, aceptan el plural "
        "y con «*» final aceptan cualquier terminación.", "",
        "| Regla | Nombre | Versión | Método | Severidad | Campo | Tipo de error |",
        "|---|---|---|---|---|---|---|"]
    for d in catalogo:
        metodo = d.metodo + (" + IA" if d.respaldo_ia else "")
        estado = "" if d.activa else " (desactivada)"
        lineas.append(f"| {d.id} | {d.nombre}{estado} | {d.version} | {metodo} | {d.severidad} | "
                      f"{d.campo} | {', '.join(tipos_de[d.id]) or '—'} |")
    for ident, nombre in reglas.EXTERNAS.items():
        lineas.append(f"| {ident} | {nombre} | — | IA | advertencia | observacion | "
                      f"{', '.join(tipos_de[ident]) or '—'} |")
    lineas += ["", "## Definiciones comunes", "", *_parametros(comun)]
    for d in catalogo:
        lineas += ["", f"## {d.id} · {d.nombre}", "",
                   f"Versión {d.version} · método {METODOS[d.metodo]}"
                   + (" con respaldo de IA" if d.respaldo_ia else "")
                   + f" · {d.severidad} · campo {d.campo}" + ("" if d.activa else " · desactivada")]
        propios = _parametros({k: v for k, v in crudo[d.id].items() if k not in META})
        if propios:
            lineas += ["", *propios]
        if d.respaldo_ia:
            lineas += ["", f"Criterio para la IA: {' '.join(d.parametros['criterio_ia'].split())}"]
        if orientaciones.get(d.id):
            lineas += ["", f"Orientación al notificador: {orientaciones[d.id]}"]
    for ident, nombre in reglas.EXTERNAS.items():
        lineas += ["", f"## {ident} · {nombre}", "",
                   "Método IA (etapa `ia`, pauta de coherencia en `revisaia/ia.py`). Compara el "
                   "resultado descrito en la observación con el que declara la glosa: coherente, "
                   "contradicción o ambiguo. No evalúa observaciones sin palabras.", "",
                   f"Orientación al notificador: {orientaciones[ident]}"]
    sin_reglas = [t.nombre for t in tipos if not t.reglas]
    lineas += ["", "## Pendientes", "",
               *[f"- {i} · {texto}" for i, texto in PENDIENTES.items() if i not in nombres],
               f"- Tipos de error sin cobertura automática: {', '.join(sin_reglas) or 'ninguno'}.", ""]
    return "\n".join(lineas)
