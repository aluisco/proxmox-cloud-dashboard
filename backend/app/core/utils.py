"""Utilidades pequeñas y sin dependencias."""
import re
import unicodedata


def slugify(value: str) -> str:
    """Convierte un texto en un slug seguro (a-z0-9-)."""
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    value = re.sub(r"[^\w\s-]", "", value).strip().lower()
    value = re.sub(r"[\s_-]+", "-", value)
    return value.strip("-")[:63] or "item"
