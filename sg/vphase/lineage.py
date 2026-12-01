"""Lineage codes: paths up the tree from the siblings, one letter per step,
F for father and M for mother ("MFF" is the mother's father's father).

    common_prefix(["FMF", "FMM"]) == "FM"
    via(codes)          the deepest node shared DNA must pass: a couple
                        MRCA ("FMF", "FMM") -> "FM"
    grandparent("MFM")  == "MF"; OTHER["MF"] == "MM"
"""
GRANDPARENTS = ("FF", "FM", "MF", "MM")
OTHER = {"FF": "FM", "FM": "FF", "MF": "MM", "MM": "MF"}


def common_prefix(codes):
    codes = [c for c in codes if c is not None]
    if not codes:
        return ""
    p = codes[0]
    for c in codes[1:]:
        while not c.startswith(p):
            p = p[:-1]
    return p


def via(codes):
    """The deepest code every path in `codes` passes through (their common
    prefix). For the two codes of a couple MRCA it is the couple's child on
    the siblings' line."""
    return common_prefix(list(codes))


def split(text):
    """Codes from a space-separated string ("FMF FMM" -> ["FMF", "FMM"])."""
    return [c for c in str(text or "").split() if c]


def grandparent(code):
    """The grandparent-level part of a code ("" if shallower)."""
    return code[:2] if code and len(code) >= 2 else ""


def side(code):
    return code[:1] if code else ""
