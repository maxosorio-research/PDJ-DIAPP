"""Funciones de normalización y fechas del piloto de Prueba 2."""
from datetime import date, datetime
import re
import unicodedata

MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}


def normalized(value):
    return " ".join(unicodedata.normalize("NFC", str(value or "")).casefold().split())


def header_key(value):
    text = unicodedata.normalize("NFD", str(value or ""))
    text = "".join(char for char in text if unicodedata.category(char) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", text.casefold().replace("�", " ")).strip()


def iso(value):
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    for pattern in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, pattern).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"Fecha inválida: {value}")


def valid_date(year, month, day):
    try:
        return date(int(year), int(month), int(day)).isoformat()
    except ValueError:
        return None


def extract_dates(text):
    source = str(text or "")
    found = []
    seen = set()

    def add(match, year, month, day):
        key = (match.start(), match.group(0))
        if key not in seen:
            seen.add(key)
            found.append({"texto": match.group(0), "fecha": valid_date(year, month, day),
                          "inicio": match.start(), "fin": match.end()})

    for match in re.finditer(r"(?<!\d)([0-3]?\d)[-/.]([01]?\d)[-/.]((?:19|20)\d{2})(?!\d)", source):
        add(match, match.group(3), match.group(2), match.group(1))
    for match in re.finditer(r"(?<!\d)((?:19|20)\d{2})[-/.]([01]?\d)[-/.]([0-3]?\d)(?!\d)", source):
        add(match, match.group(1), match.group(2), match.group(3))
    words = re.compile(
        r"(?<!\d)([0-3]?\d)\s+de\s+(" + "|".join(MONTHS) +
        r")\s+(?:del?\s+)?((?:19|20)\d{2})(?!\d)", re.IGNORECASE)
    for match in words.finditer(source):
        add(match, match.group(3), MONTHS[match.group(2).casefold()], match.group(1))
    return sorted(found, key=lambda item: item["inicio"])


