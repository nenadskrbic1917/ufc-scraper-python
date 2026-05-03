import re


def _clean(text):
    """Remove Wikipedia citation markers and normalise whitespace."""
    text = re.sub(r'\[\d+\]', '', text)
    return re.sub(r'\s+', ' ', text).strip()
