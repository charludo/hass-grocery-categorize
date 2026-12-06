import unicodedata


def normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.replace("&", " ").replace("-", " "))
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(plain.casefold().split())
