"""One place for the keys that say who or what a row is about, and how far
each can be trusted.

A match row carries a `match_key`, made by its reader and stored as is
(the store, tree_edits.json and the anchors in family.toml refer to it):

    "D-<kit>"          MyHeritage match kit (from the DNA Match ID
                       "D-<donor kit>-D-<match kit>"): strong, the same
                       person in every donor's list
    "name:<name>"      MyHeritage one-to-many export, names only: weak
    "<name>"           FTDNA, the display name lower-cased (ftdna_key):
                       weak, names repeat and change ("A B" -> "A C B")

To join rows from different sources use name_key() on the display names;
key_strength() says how much a join on a key is worth. Trees and places:
mh_id(facts) gives the "MH:I<n>" id; "Parish/Name" is a gazetteer place,
"parish:<n>" a parish, "osm:<id>" an OpenStreetMap point, "wikidata:<Q>"
a parish abroad from a Wikidata list, "geonames:<id>" a village or house
abroad from a GeoNames dump (gazetteer.py, geocode.py, parish_names.py,
geonames.py).

Sketch: no fuzzy matching here (see prospects.loose_tree_hits); key strength
is a label, not yet a weight anyone uses.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Literal, TypeVar, overload

T = TypeVar("T")

_WS = re.compile(r"\s+")
# kit IDs are UUID-shaped, but not always hex (letters beyond F occur)
# A DNA Match ID; match cards saved as CSV prefix it "dnamatch-"
MH_PAIR = re.compile(r"^(?:dnamatch-)?(D-[0-9A-Z-]{36})-(D-[0-9A-Z-]{36})$", re.I)
MH_PAIR_IN = re.compile(r"D-[0-9A-Z-]{36}-(D-[0-9A-Z-]{36})", re.I)   # inside a URL or text


def name_key(s: object) -> str:
    """The join key for a display name: lower case, punctuation as spaces,
    the call-name star dropped ("Eva*" -> "eva"), spaces collapsed."""
    return _WS.sub(" ", re.sub(r"[^\w\s]", " ", str(s).replace("*", ""))).strip().lower()


# å ä ö (ø æ) are letters of their own; an accent on any other letter is a
# spelling a vendor may drop, so a looser key folds it away
NORDIC = "åäöøæ"


def loose_key(s: object) -> str:
    """name_key with the accents folded away, the Nordic letters kept:
    the key to join names a vendor may spell plainly ("Schér", "Scher")."""
    return "".join(c if c in NORDIC else unicodedata.normalize("NFD", c)[0]
                   for c in name_key(s))


# one t too: old records write "-doter", and folded keys drop double letters
PATRONYMIC = re.compile(r"(son|sen|dott?er|datt?er|dott?ir)$")


def common_surname(s: object) -> bool:
    """True for a name whose surname (last word) is patronymic (-son,
    -sen, -dotter): in a large Scandinavian tree a namesake of a living
    donor is then plausible, so a join on the name alone stays weak.
    Checked on one family: tree joins on other surnames were read against
    by the copy model on 10% of segments, patronymic ones on 28%."""
    w = name_key(s).split()
    return bool(w) and bool(PATRONYMIC.search(w[-1]))


def ftdna_key(s: object) -> str:
    """FTDNA's match_key: the display name lower-cased, with commas and
    hyphens as spaces (the segment export writes "Ancelet, Jr." as
    "Ancelet- Jr.")."""
    return _WS.sub(" ", re.sub(r"[,\-]", " ", str(s))).strip().lower()


def mh_match_id(identifier: object) -> str:
    """MyHeritage match kit from an "Identifier" column ("D-" prefixed)."""
    return "D-" + str(identifier).strip().upper()


def mh_pair(text: str | None) -> tuple[str, str] | tuple[None, None]:
    """(donor kit, match kit) from a DNA Match ID, or (None, None)."""
    m = MH_PAIR.match(str(text or "").strip())
    return (m.group(1).upper(), m.group(2).upper()) if m else (None, None)


def mh_match_in(text: str | None) -> str | None:
    """The match kit from a DNA Match ID anywhere in a text (e.g. a DNA
    Painter evidence URL), or None."""
    m = MH_PAIR_IN.search(str(text or ""))
    return m.group(1).upper() if m else None


def key_strength(match_key: str | None) -> Literal["strong", "weak"]:
    """"strong" for a vendor kit id, "weak" for a name."""
    k = str(match_key or "")
    return "strong" if re.match(r"^D-[0-9A-Z-]{36}$", k, re.I) else "weak"


def mh_id(facts: Iterable[str]) -> str | None:
    """The "MH:I<n>" fact among a tree person's facts, or None."""
    return next((f for f in facts if str(f).startswith("MH:")), None)


# -- tree people re-entered under a new MyHeritage id -----------------------
# data/notes/successors.tsv, written by `sg gedcom_audit successors --keep`:
# one row per person deleted from the tree and entered again, so everything
# keyed by the old id (errata, store edits, identities) follows the person.
# status: auto (found by the matcher), yes (confirmed), no (rejected: never
# followed, never proposed again). Edit the status by hand.
SUCCESSOR_COLS = ("was", "now", "status", "score", "why", "between", "date")


def load_successors(path: str | Path) -> list[dict[str, str]]:
    """Rows of successors.tsv as dicts (keys SUCCESSOR_COLS); [] when there is none."""
    p = Path(path)
    if not p.exists():
        return []
    rows = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith(("#", "was\t")):
            rows.append(dict(zip(SUCCESSOR_COLS, line.split("\t"))))
    return rows


def successor_map(rows: Iterable[Mapping[str, str]]) -> dict[str, str]:
    """{old id: current id}, following chains (I1 -> I2 -> I3); rows marked
    "no" are left out."""
    step = {r["was"]: r["now"] for r in rows if r.get("status") != "no" and r.get("now")}
    out = {}
    for k in step:
        x, seen = k, {k}
        while x in step and step[x] not in seen:
            x = step[x]
            seen.add(x)
        out[k] = x
    return out


def successors_for(notes_dir: str | Path) -> dict[str, str]:
    """successor_map() of notes_dir/successors.tsv."""
    return successor_map(load_successors(Path(notes_dir) / "successors.tsv"))


_MH_REF = re.compile(r"MH:I\d+\b")


@overload
def repoint(value: str, smap: Mapping[str, str]) -> str: ...
@overload
def repoint(value: T, smap: Mapping[str, str]) -> T: ...
def repoint(value: object, smap: Mapping[str, str]) -> object:

    """value with every MH id in it replaced by its successor (strings only)."""
    if not smap or not isinstance(value, str):
        return value
    return _MH_REF.sub(lambda m: smap.get(m.group(0), m.group(0)), value)
