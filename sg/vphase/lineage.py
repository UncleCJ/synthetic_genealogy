"""Lineage codes: paths up the tree from the siblings, one letter per step,
F for father and M for mother ("MFF" is the mother's father's father).

    common_prefix(["FMF", "FMM"]) == "FM"
    via(codes)          the deepest node shared DNA must pass: a couple
                        MRCA ("FMF", "FMM") -> "FM"
    grandparent("MFM")  == "MF"; OTHER["MF"] == "MM"
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Literal, TypeAlias

Parent: TypeAlias = Literal["F", "M"]                    # a code's first letter
Grandparent: TypeAlias = Literal["FF", "FM", "MF", "MM"]  # its first two

GRANDPARENTS: tuple[Grandparent, ...] = ("FF", "FM", "MF", "MM")
# keyed by str: grandparent() of a code read from a file is only known to be one at run time
OTHER: dict[str, Grandparent] = {"FF": "FM", "FM": "FF", "MF": "MM", "MM": "MF"}


def common_prefix(codes: Iterable[str | None]) -> str:
    known = [c for c in codes if c is not None]
    if not known:
        return ""
    p = known[0]
    for c in known[1:]:
        while not c.startswith(p):
            p = p[:-1]
    return p


def via(codes: Iterable[str]) -> str:
    """The deepest code every path in `codes` passes through (their common
    prefix). For the two codes of a couple MRCA it is the couple's child on
    the siblings' line."""
    return common_prefix(codes)


def split(text: object) -> list[str]:
    """Codes from a space-separated string ("FMF FMM" -> ["FMF", "FMM"])."""
    return [c for c in str(text or "").split() if c]


def grandparent(code: str | None) -> str:
    """The grandparent-level part of a code ("" if shallower)."""
    return code[:2] if code and len(code) >= 2 else ""


def side(code: str | None) -> str:
    return code[:1] if code else ""
