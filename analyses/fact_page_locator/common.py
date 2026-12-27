"""Helper copied from the project's herb-list kill-test (binomial name parsing only)."""
import re
import unicodedata


def strip_acc(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def binomial(name):
    """'Atractylodes macrocephalaKoidz.' -> 'atractylodes macrocephala'. Returns '' if no epithet."""
    if not name:
        return ""
    s = re.sub(r"\s[x×]\s", " ", " " + strip_acc(name).replace("×", " x ") + " ").strip()
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)          # glued author
    toks = re.findall(r"[A-Za-z][a-z\-]+", s)
    if len(toks) < 2 or not toks[0][0].isupper():
        return ""
    g, e = toks[0].lower(), toks[1].lower()
    if e in {"sp", "spp", "var", "subsp"}:
        return ""
    return f"{g} {e}"


