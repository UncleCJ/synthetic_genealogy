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
import re

import pandas as pd

from .lineage import via

LINE = re.compile(r"^\s*(\d+)\s+(@[^@]+@\s+)?(\S+)\s?(.*)$")


def read(path):
    """{"people": {id: {"name", "sex", "famc": [...]}}, "families": {id:
    {"husb", "wife"}}} from a GEDCOM file."""
    people, families, cur = {}, {}, None
    for raw in open(path, encoding="utf-8-sig", errors="replace"):
        m = LINE.match(raw.rstrip("\r\n"))
        if not m:
            continue
        level, xref, tag, value = int(m[1]), (m[2] or "").strip(), m[3], m[4].strip()
        if level == 0:
            cur = (people.setdefault(xref, dict(name="", sex="", famc=[])) if tag == "INDI" else
                   families.setdefault(xref, dict(husb=None, wife=None)) if tag == "FAM" else None)
        elif level == 1 and cur is not None:
            _field(cur, tag, value)
    return dict(people=people, families=families)


def _field(rec, tag, value):
    if tag == "NAME" and not rec.get("name"):
        rec["name"] = re.sub(r"\s+", " ", value.replace("/", " ")).strip()
    elif tag == "SEX":
        rec["sex"] = value[:1]
    elif tag == "FAMC":
        rec["famc"].append(value)
    elif tag in ("HUSB", "WIFE"):
        rec[tag.lower()] = value


def parents(tree, pid):
    """[(father or None, mother or None)] per family the person is a child of."""
    out = []
    for f in tree["people"].get(pid, {}).get("famc", []):
        fam = tree["families"].get(f, {})
        out.append((fam.get("husb"), fam.get("wife")))
    return out


def ancestors(tree, pid, code=""):
    """{ancestor id: [codes]} including the person ("" code), by every path."""
    out = {pid: [code]}
    for father, mother in parents(tree, pid):
        for p, step in ((father, "F"), (mother, "M")):
            if p:
                for a, codes in ancestors(tree, p, code + step).items():
                    out.setdefault(a, []).extend(codes)
    return out


def lineage(tree, proband, pid):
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


def relatives(tree, proband, links):
    """links: match, person. Returns relatives.csv rows (match, lineage,
    note); links whose person is missing or unrelated get an empty lineage."""
    proband, rows = _id(proband), []
    for r in links.itertuples():
        pid = _id(r.person)
        known = pid in tree["people"]
        code = lineage(tree, proband, pid) if known else ""
        note = (f"GEDCOM: {tree['people'][pid]['name']} ({pid})" if known
                else f"GEDCOM: {pid} not in the tree")
        rows.append(dict(match=r.match, lineage=code, note=note))
    return pd.DataFrame(rows, columns=["match", "lineage", "note"])


def _id(x):
    x = str(x).strip()
    return x if x.startswith("@") else f"@{x}@"
