"""Motor de reglas: catálogo versionado en config/reglas.toml e implementaciones registradas.

Una regla es una función pura `funcion(certificacion, parametros)` que devuelve:

- None, si la certificación cumple o la regla no se aplica;
- el par (evidencia, motivo), o el trío (evidencia, motivo, método) si una parte de la regla usa
  otro método que el declarado, cuando encuentra el error;
- Duda(evidencia, motivo), cuando los patrones no bastan para decidir. Si la regla declara
  `respaldo_ia = true`, el caso queda como consulta para la IA local; si no, se alerta igual.

El motor agrega el identificador, la versión, el método, la severidad y el campo que declara el
catálogo, de modo que cada alerta quede rastreable hasta la regla que la creó.
"""
from dataclasses import dataclass
import re
import tomllib
from types import MappingProxyType
from typing import NamedTuple

from revisaia import config
from revisaia.modelos import Consulta, Hallazgo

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
class Duda:
    """Los patrones no permiten decidir: la IA resuelve si la regla tiene respaldo_ia."""
    evidencia: str
    motivo: str


class Revision(NamedTuple):
    hallazgos: list
    consultas: list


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
    orientacion: str = ""

    @property
    def control(self):
        return f"{self.id}.v{self.version}"

    @property
    def respaldo_ia(self):
        return bool(self.parametros.get("respaldo_ia"))


def _validar_patrones(ident, tabla):
    for nombre, valor in tabla.items():
        if nombre.startswith("patron"):
            try:
                re.compile(valor)
            except (re.error, TypeError) as exc:
                raise ValueError(f"Patrón inválido en {ident}.{nombre}: {exc}") from None


def _definicion(ident, tabla, comun):
    tabla = dict(tabla)
    faltan = [k for k in OBLIGATORIOS if k not in tabla]
    if faltan:
        raise ValueError(f"A la regla {ident} le falta: {', '.join(faltan)}")
    meta = {k: tabla.pop(k) for k in OBLIGATORIOS}
    activa = tabla.pop("activa", True)
    # Texto para la retroalimentación individual: no cambia la detección ni la versión.
    orientacion = str(tabla.pop("orientacion", "")).strip()
    if not isinstance(meta["version"], int) or meta["version"] < 1:
        raise ValueError(f"La versión de {ident} debe ser un entero positivo")
    if meta["metodo"] not in METODOS:
        raise ValueError(f"Método de {ident} no reconocido: {meta['metodo']}")
    if meta["severidad"] not in SEVERIDADES:
        raise ValueError(f"Severidad de {ident} no reconocida: {meta['severidad']}")
    if tabla.get("respaldo_ia") and not str(tabla.get("criterio_ia", "")).strip():
        raise ValueError(f"La regla {ident} tiene respaldo_ia y le falta criterio_ia")
    _validar_patrones(ident, tabla)
    return Definicion(ident, **meta, activa=bool(activa),
                      parametros=MappingProxyType({**comun, **tabla}), orientacion=orientacion)


def cargar(ruta=None):
    """Lee y valida el catálogo. Un error de configuración detiene la ingesta con su motivo."""
    with open(ruta or config.REGLAS, "rb") as archivo:
        datos = tomllib.load(archivo)
    comun = datos.pop("comun", {})
    _validar_patrones("comun", comun)
    catalogo = [_definicion(ident, tabla, comun) for ident, tabla in datos.items()]
    declaradas = {d.id for d in catalogo}
    if declaradas - set(IMPLEMENTACIONES):
        raise ValueError(f"Reglas sin implementación: {', '.join(sorted(declaradas - set(IMPLEMENTACIONES)))}")
    if set(IMPLEMENTACIONES) - declaradas:
        raise ValueError(f"Reglas fuera del catálogo: {', '.join(sorted(set(IMPLEMENTACIONES) - declaradas))}")
    return catalogo


def aplicar(certificacion, catalogo):
    """Aplica las reglas activas. Devuelve las alertas y las consultas que debe resolver la IA."""
    hallazgos, consultas = [], []
    for d in catalogo:
        if not d.activa:
            continue
        resultado = IMPLEMENTACIONES[d.id](certificacion, d.parametros)
        if not resultado:
            continue
        if isinstance(resultado, Duda):
            if d.respaldo_ia:
                consultas.append(Consulta(d.id, d.version, d.severidad, d.campo, resultado.evidencia,
                                          resultado.motivo, d.parametros["criterio_ia"].strip()))
                continue
            resultado = (resultado.evidencia, resultado.motivo)
        evidencia, motivo, *otro = resultado
        metodo = otro[0] if otro else d.metodo
        if metodo not in METODOS:
            raise ValueError(f"La regla {d.id} devolvió un método no reconocido: {metodo}")
        hallazgos.append(Hallazgo(d.id, d.version, metodo, d.severidad, d.campo, evidencia, motivo))
    return Revision(hallazgos, consultas)
