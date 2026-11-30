import unicodedata


def normalize_ward(value: str | None) -> str | None:
    if value is None or "\x00" in value:
        return None
    decomposed = unicodedata.normalize("NFD", value.casefold().replace("đ", "d"))
    folded = "".join(char for char in decomposed if not unicodedata.combining(char))
    normalized = " ".join(folded.split())
    for prefix in ("phuong ", "xa ", "p."):
        if normalized.startswith(prefix):
            normalized = normalized.removeprefix(prefix).lstrip()
            break
    return normalized or None
