"""Estructuras que comparten la ingesta y el motor de reglas."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Certificacion:
    """Una fila de la exportación, ya normalizada y seudonimizada.

    Un campo vale None cuando la planilla no trae esa columna, y "" cuando la trae vacía:
    las reglas que dependen de un campo ausente no se aplican.
    """
    fila: int
    certificacion: str = ""
    competencia: str | None = None
    apercibimientos: tuple[str, ...] | None = None
    notificador: str | None = None
    codigo: str | None = None
    glosa: str | None = None
    observacion: str = ""
    fecha: str | None = None
    fecha_texto: str = ""
    fecha_incorporacion: str | None = None
    zona: str | None = None


@dataclass(frozen=True)
class Hallazgo:
    regla: str
    version: int
    metodo: str
    severidad: str
    campo: str
    evidencia: str
    motivo: str

    @property
    def control(self):
        return f"{self.regla}.v{self.version}"


@dataclass(frozen=True)
class Consulta:
    """Caso que los patrones de una regla no resolvieron y que decide la IA local."""
    regla: str
    version: int
    severidad: str
    campo: str
    evidencia: str
    motivo: str
    criterio: str

    @property
    def control(self):
        return f"{self.regla}.v{self.version}"
