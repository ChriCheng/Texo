import re


DELIMITERS = ("", "$", "$$")
FORMAT_LABELS = tuple(f"{d}LaTeX{d}" for d in DELIMITERS)
_WRAPPERS = (("$$", "$$"), ("$", "$"), (r"\(", r"\)"), (r"\[", r"\]"))
# Consume escapes in pairs. A literal \$ or a row break \\[2pt] is not a
# math boundary. An unmatched final slash would escape the closing marker.
_BODY = re.compile(r"(?:[^\\$]|\\[^()\[\]])*")


def normalize_latex(latex):
    aliases = {r"\larr": r"\leftarrow", r"\infin": r"\infty"}
    return re.sub(r"\\[a-zA-Z]+|\\.", lambda match: aliases.get(match[0], match[0]), latex).strip()


def single_formula(text):
    """Return the body of one explicitly delimited formula, or None for prose/raw LaTeX."""
    text = text.strip()
    for opening, closing in _WRAPPERS:
        if len(text) >= len(opening) + len(closing) and text.startswith(opening) and text.endswith(closing):
            body = text[len(opening):-len(closing)]
            if _BODY.fullmatch(body):
                return body.strip()
    return None


def format_result(latex, delimiter=""):
    """Replace the outer markers, preserving any mixed or incomplete math verbatim."""
    text = latex.strip()
    body = single_formula(text)
    if body is None:
        if not _BODY.fullmatch(text):
            return text
        body = text
    body = normalize_latex(body)
    return f"{delimiter}{body}{delimiter}" if body else ""
