"""
A family tree (GEDCOM) to relatives.csv: for each match linked to a person
in the tree, the lineage their shared DNA must have come down.

    tree = read("tree.ged")
    rel = relatives(tree, proband="@I1@", links=pd.read_csv("links.csv"))

links.csv: `match` (as in segments.csv) and `person` (the tree's id, "@I12@"
or "I12"). The proband is one of the siblings. A match's lineage is the
path from the proband to the nearest ancestors they share ("MFM"); for a
couple, the path to the couple's child on the proband's line (`via`), so
cousins through both grandparents of a side get one letter and name no
grandparent. Reads only names, sex and family links (INDI, FAM: NAME, SEX,
FAMC, HUSB, WIFE, CHIL); the project's gedcom_io reads much more.
"""
from __future__ import annotations

import os
import re
from typing import TypedDict

import pandas as pd

from .lineage import via

LINE = re.compile(r"^\s*(\d+)\s+(@[^@]+@\s+)?(\S+)\s?(.*)$")


class Person(TypedDict):
    name: str
    sex: str                    # "M", "F", "U" or ""
    famc: list[str]             # the families the person is a child of


class Family(TypedDict):
    husb: str | None
    wife: str | None


class Tree(TypedDict):
    people: dict[str, Person]       # by id ("@I1@")
    families: dict[str, Family]


def read(path: str | os.PathLike[str]) -> Tree:
    """People (name, sex, the families they are a child of) and families
    (husband, wife) by id, from a GEDCOM file."""
    people: dict[str, Person] = {}
    families: dict[str, Family] = {}
    person: Person | None = None
    family: Family | None = None
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for raw in f:
            m = LINE.match(raw.rstrip("\r\n"))
            if not m:
                continue
            level, xref, tag, value = int(m[1]), (m[2] or "").strip(), m[3], m[4].strip()
            if level == 0:
                person = people.setdefault(xref, Person(name="", sex="", famc=[])) if tag == "INDI" else None
                family = families.setdefault(xref, Family(husb=None, wife=None)) if tag == "FAM" else None
            elif level == 1 and person is not None:
                _person_field(person, tag, value)
            elif level == 1 and family is not None:
                _family_field(family, tag, value)
    return Tree(people=people, families=families)


def _person_field(rec: Person, tag: str, value: str) -> None:
    if tag == "NAME" and not rec["name"]:
        rec["name"] = re.sub(r"\s+", " ", value.replace("/", " ")).strip()
    elif tag == "SEX":
        rec["sex"] = value[:1]
    elif tag == "FAMC":
        rec["famc"].append(value)


def _family_field(rec: Family, tag: str, value: str) -> None:
    if tag == "HUSB":
        rec["husb"] = value
    elif tag == "WIFE":
        rec["wife"] = value


def parents(tree: Tree, pid: str) -> list[tuple[str | None, str | None]]:
    """[(father or None, mother or None)] per family the person is a child of."""
    person = tree["people"].get(pid)
    out = []
    for f in person["famc"] if person else []:
        fam = tree["families"].get(f)
        out.append((fam["husb"], fam["wife"]) if fam else (None, None))
    return out


def ancestors(tree: Tree, pid: str, code: str = "") -> dict[str, list[str]]:
    """{ancestor id: [codes]} including the person ("" code), by every path."""
    out = {pid: [code]}
    for father, mother in parents(tree, pid):
        for p, step in ((father, "F"), (mother, "M")):
            if p:
                for a, codes in ancestors(tree, p, code + step).items():
                    out.setdefault(a, []).extend(codes)
    return out


def lineage(tree: Tree, proband: str, pid: str) -> str:
    """The lineage code of `pid`'s DNA relative to the proband: via() of the
    codes of the closest ancestors they share, by generations up from both
    (a couple: two codes); common ancestors further up, on other branches
    too (pedigree collapse), carry too little DNA to count. "" if none."""
    mine = ancestors(tree, proband)
    theirs = ancestors(tree, pid)
    shared = set(mine) & set(theirs)
    if not shared:
        return ""
    dist = {a: min(map(len, mine[a])) + min(map(len, theirs[a])) for a in shared}
    closest = min(dist.values())
    return via([min(mine[a], key=len) for a in shared if dist[a] == closest])


def relatives(tree: Tree, proband: str, links: pd.DataFrame) -> pd.DataFrame:
    """links: match, person. Returns relatives.csv rows (match, lineage,
    note); links whose person is missing or unrelated get an empty lineage."""
    proband, rows = _id(proband), []
    for r in links.to_dict("records"):
        pid = _id(r["person"])
        known = pid in tree["people"]
        code = lineage(tree, proband, pid) if known else ""
        note = (f"GEDCOM: {tree['people'][pid]['name']} ({pid})" if known
                else f"GEDCOM: {pid} not in the tree")
        rows.append(dict(match=r["match"], lineage=code, note=note))
    return pd.DataFrame(rows, columns=["match", "lineage", "note"])


def _id(x: object) -> str:
    x = str(x).strip()
    return x if x.startswith("@") else f"@{x}@"
