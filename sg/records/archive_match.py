"""A named volume's parish -> its parish archive at Riksarkivet (sketch).

For a citation that names parish, series and volume when neither the tree
nor Riksarkivet's search by name gives the parish archive. Candidates come
from the parish list (gazetteer/parish_names.tsv, Wikidata's archive codes,
P5324): the parish groups the name may mean (parish_names.Names), through a
town's congregations ("Halmstad" -> Halmstads församling; "Göteborgs Haga"
-> Haga) or an old spelling. Several archives are told apart by county,
never guessed: first the county letter the citation writes ("Halmstad
(N)": Hallands län), then the counties of the same person's other parish
archives. An archive whose county Wikidata does not give is taken only
when it is the one archive left. Every choice says how (`how`), and one
that stays open says which archives it was between, for the archive
resolution report (volumes.write_resolution) and a hand decision in
gazetteer/parishes.toml.

Unvalidated beyond three family trees. The county is today's, so a parish
that moved county may be narrowed wrongly; the volume's years are checked
against the citation's after the volume is found (volumes.attach_volumes).
"""
import re
from collections import Counter

from sg.records import gazetteer
from sg.records import parish_names

LETTER = re.compile(r"\(([A-Z]{1,2})\)")


def county_letter(*texts):
    """The county a citation's county letter names ("Halmstad (N) AI:50"), or ""."""
    for t in texts:
        for m in LETTER.finditer(t or ""):
            if m[1] in gazetteer.LAN_CODES:
                return gazetteer.LAN_CODES[m[1]]
    return ""


def archive_counties(names):
    """{archive code: its parish's county (folded), or ""} over the parish list."""
    out = {}
    for r in names.items.values():
        if r.get("archive"):
            c = parish_names._county_key(r.get("county"))
            out[r["archive"]] = out.get(r["archive"]) or c
    return out


def groups(names, name):
    """Parish groups a written name may mean, trying a town's own congregation,
    the name without its town and an old spelling when the name alone finds none."""
    found = names.candidates(name)
    if not found and names.is_town(name):
        for k in (f"{name}s stadsförsamling", f"{name}s församling", f"{name} stadsförsamling"):
            if found := names.candidates(k):
                break
    m = parish_names.TOWN_PREFIX.match(parish_names.bare(name))
    if not found and m and m["town"].lower() not in parish_names.NOT_TOWN:
        found = names.candidates(m["rest"], towns=[m["town"]])
    if not found:
        loose = names.loose(name)
        found = {g: names.members(g) for g in loose} if len(loose) == 1 else {}
    return found


def candidates(names, name, county_of):
    """{archive code: folded county or ""} the parish name may stand for."""
    return {names.items[q]["archive"]: county_of.get(names.items[q]["archive"], "")
            for g in groups(names, name) for q in names.members(g) if names.items[q].get("archive")}


def narrow(cands, county):
    """The one archive a written county leaves: its own county first, then the
    counties it stands for today; None when none or several fit."""
    every = parish_names.counties_of(county)
    for tier in ({parish_names._county_key(county)} & every, every):
        fit = [a for a, c in cands.items() if c and c in tier]
        if len(fit) == 1:
            return fit[0]
        if len(fit) > 1:
            return None
    return None


def choose(cands, letter="", person=()):
    """(archive or None, how) from the candidates and the county evidence."""
    if len(cands) == 1:
        return next(iter(cands)), "parish list"
    if not cands:
        return None, "not in the parish list"
    if not letter and not person:
        return None, "between " + ", ".join(f"{a} ({c or '?'})" for a, c in sorted(cands.items())) + ", no county to tell"
    if letter and (a := narrow(cands, letter)):
        return a, f"parish list, county letter ({letter})"
    fits = [a for county in person for a in [narrow(cands, county)] if a]
    if len(set(fits)) == 1:
        return fits[0], f"parish list, the person's other parishes ({', '.join(person)})"
    open_ = [a for a, c in cands.items() if not c]
    if len(open_) == 1 and not any(c in {parish_names._county_key(x) for x in (letter, *person) if x}
                                   for c in cands.values()):
        return open_[0], "parish list, the one archive without a county"
    return None, "between " + ", ".join(f"{a} ({c or '?'})" for a, c in sorted(cands.items()))


def person_counties(rows, county_of, archive_of=None):
    """{person: [counties of their parish archives, the commonest first, ties kept]}.
    A row's archive: its reference code's, else archive_of(row) (the parish's, as found)."""
    seen = {}
    for r in rows:
        code = r.get("ra_code") or r.get("archive_code") or (archive_of(r) if archive_of else "") or ""
        c = county_of.get("/".join(code.split("/")[:3]), "")
        if c:
            seen.setdefault(r["person"], Counter())[c] += 1
    out = {}
    for p, n in seen.items():
        top = n.most_common()
        out[p] = [c for c, k in top if k == top[0][1]]
    return out
