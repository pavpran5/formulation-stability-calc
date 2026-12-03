import re
import unicodedata


# the cache key for a name: so "AQUA", "Aqua " and "aqua" all find the same row
def normalize_name(text):
    text = unicodedata.normalize("NFKC", text)
    text = text.strip().lower()
    return re.sub(r"\s+", " ", text)


# a tidy name for display: same cleanup as normalize_name, but the casing is kept
def clean_name(text):
    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"\s+", " ", text.strip())
