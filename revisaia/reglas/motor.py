"""Motor de reglas: catálogo versionado en config/reglas.toml e implementaciones registradas.

Una regla es una función pura `funcion(certificacion, parametros)` que devuelve None o el par
(evidencia, motivo). El motor agrega el identificador, la versión, el método, la severidad y el
campo que declara el catálogo, de modo que cada alerta quede rastreable hasta la regla que la creó.
"""
from dataclasses import dataclass
import re
import tomllib
from types import MappingProxyType

from revisaia import config
from revisaia.modelos import Hallazgo

METODOS = ("D", "T", "IA")
SEVERIDADES = ("advertencia", "bloqueo")
OBLIGATORIOS = ("nombre", "version", "metodo", "severidad", "campo")
IMPLEMENTACIONES = {}


def regla(identificador):
    """Registra la función que implementa una regla del catálogo."""
    def registrar(funcion):
        IMPLEMENTACIONES[identificador] = funcion
        return funcion
    return registrar


@dataclass(frozen=True)
class Definicion:
    id: str
    nombre: str
    version: int
    metodo: str
    severidad: str
    campo: str
    activa: bool
    parametros: MappingProxyType

    @property
    def control(self):
        return f"{self.id}.v{self.version}"


def _definicion(ident, tabla, comun):
    tabla = dict(tabla)
    faltan = [k for k in OBLIGATORIOS if k not in tabla]
    if faltan:
        raise ValueError(f"A la regla {ident} le falta: {', '.join(faltan)}")
    meta = {k: tabla.pop(k) for k in OBLIGATORIOS}
    activa = tabla.pop("activa", True)
    if not isinstance(meta["version"], int) or meta["version"] < 1:
        raise ValueError(f"La versión de {ident} debe ser un entero positivo")
    if meta["metodo"] not in METODOS:
        raise ValueError(f"Método de {ident} no reconocido: {meta['metodo']}")
    if meta["severidad"] not in SEVERIDADES:
        raise ValueError(f"Severidad de {ident} no reconocida: {meta['severidad']}")
    for nombre, valor in tabla.items():
        if nombre.startswith("patron"):
            try:
                re.compile(valor)
            except re.error as exc:
                raise ValueError(f"Patrón inválido en {ident}.{nombre}: {exc}") from None
    return Definicion(ident, **meta, activa=bool(activa),
                      parametros=MappingProxyType({**comun, **tabla}))


def cargar(ruta=None):
    """Lee y valida el catálogo. Un error de configuración detiene la ingesta con su motivo."""
    with open(ruta or config.REGLAS, "rb") as archivo:
        datos = tomllib.load(archivo)
    comun = datos.pop("comun", {})
    catalogo = [_definicion(ident, tabla, comun) for ident, tabla in datos.items()]
    declaradas = {d.id for d in catalogo}
    if declaradas - set(IMPLEMENTACIONES):
        raise ValueError(f"Reglas sin implementación: {', '.join(sorted(declaradas - set(IMPLEMENTACIONES)))}")
    if set(IMPLEMENTACIONES) - declaradas:
        raise ValueError(f"Reglas fuera del catálogo: {', '.join(sorted(set(IMPLEMENTACIONES) - declaradas))}")
    return catalogo


def aplicar(certificacion, catalogo):
    hallazgos = []
    for d in catalogo:
        if not d.activa:
            continue
        resultado = IMPLEMENTACIONES[d.id](certificacion, d.parametros)
        if resultado:
            evidencia, motivo = resultado
            hallazgos.append(Hallazgo(d.id, d.version, d.metodo, d.severidad, d.campo,
                                      evidencia, motivo))
    return hallazgos
