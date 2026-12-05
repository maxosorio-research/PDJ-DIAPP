"""Tipos de error de la base de calidad y las reglas que los detectan (config/taxonomia.toml)."""
from dataclasses import dataclass
import tomllib

from revisaia import config
from revisaia.fechas import header_key


@dataclass(frozen=True)
class Tipo:
    id: str
    nombre: str
    reglas: tuple


def cargar_taxonomia(reglas_validas, ruta=None):
    """Lee y valida la taxonomía: cada tipo tiene nombre y solo usa reglas conocidas."""
    with open(ruta or config.TAXONOMIA, "rb") as archivo:
        datos = tomllib.load(archivo)
    tipos = []
    for ident, tabla in datos.items():
        nombre, reglas = tabla.get("nombre"), tabla.get("reglas")
        if not isinstance(nombre, str) or not nombre.strip() or not isinstance(reglas, list):
            raise ValueError(f"El tipo de error {ident} necesita nombre y una lista de reglas")
        desconocidas = sorted(set(reglas) - set(reglas_validas))
        if desconocidas:
            raise ValueError(f"El tipo de error {ident} usa reglas desconocidas: {', '.join(desconocidas)}")
        tipos.append(Tipo(ident, nombre.strip(), tuple(reglas)))
    return tipos


def buscar_tipo(tipos, texto):
    """Reconoce un tipo por su identificador o su nombre, sin distinguir tildes ni mayúsculas."""
    clave = header_key(texto)
    return next((t for t in tipos if clave in (header_key(t.id), header_key(t.nombre))), None)
