"""Seudonimización del notificador: HMAC-SHA256 con una clave que solo existe en este equipo.

El mismo nombre produce el mismo código en todos los lotes, lo que permite la retroalimentación
individual sin guardar nombres. Sin la clave no es posible recalcular los códigos.
"""
import hashlib
import hmac
import secrets

from revisaia import config
from revisaia.fechas import header_key

VARIABLE = "REVISAIA_CLAVE_SEUDONIMO"


def clave():
    """Devuelve la clave local; la primera vez la genera y la guarda en el .env del proyecto."""
    valor = config.ajuste(VARIABLE)
    if not valor:
        valor = secrets.token_hex(32)
        previo = config.ENV.read_text(encoding="utf-8-sig") if config.ENV.exists() else ""
        separador = "\n" if previo and not previo.endswith("\n") else ""
        with open(config.ENV, "a", encoding="utf-8") as archivo:
            archivo.write(f"{separador}# Clave de seudonimización del notificador. No la comparta ni "
                          f"la borre: sin ella los códigos de los lotes nuevos cambian.\n"
                          f"{VARIABLE}={valor}\n")
    return valor.encode()


def huella(key):
    """Identifica la clave sin revelarla, para detectar un cambio de clave entre lotes."""
    return hashlib.sha256(b"revisaia-huella:" + key).hexdigest()[:12]


def seudonimo(nombre, key):
    texto = header_key(nombre)
    if not texto:
        return ""
    return "N-" + hmac.new(key, texto.encode(), hashlib.sha256).hexdigest()[:10].upper()
