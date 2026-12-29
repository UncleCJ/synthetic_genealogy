"""
Who may have died, which source would say so, and what we have already
looked at.

A tree keeps the dead and forgets the rest: someone born in 1935 with no
death in the tree is not alive, only unlooked-at. This builds the work list
— everyone past `MIN_AGE` with no death recorded — says which sources could
cover each one's possible death years, and keeps a dated record of every
look, so that a search is made once and an answer, including "nothing
there", is kept.

**Absence is observed only inside a scope** (glossary, "Scope and panel").
A look that finds nothing is a result with provenance, not a blank: it names
the source, what was searched, and the day. A later run does not repeat it
until it goes stale, and a source that keeps growing (notices published
daily) goes stale after `STALE_YEARS`.

This tool fetches nothing. Several of these sites forbid automated search
in robots.txt or answer scripts with a captcha, and the one bulk source is
offline; so each row carries the terms to search with, the sites are opened
by hand, and the verdict comes back through `looked` or `found`. What a
`found` is worth: the death date goes to errata.toml as a fix for
MyHeritage, the master (errata(5)); a notice's signatures, which name the
children, are worth more than the date and belong in a note.

    sg deaths                   # the work list -> data/output/deaths.tsv
    sg deaths MH:I123           # one person: what to search, what we looked at
    sg deaths looked MH:I123 svenskagravar none
    sg deaths found MH:I123 "21 NOV 2010" --source familjesidan

Unvalidated: the coverage years below are what each source claims for
itself, not measured; a search by name and year is weak where a name is
common, so a hit is a candidate to confirm, never an identity. Each row
carries the full birth date for that confirming: a search can only be made
on the year, and two people of a name born the same year are common enough
that the first real batch met one.
"""
from __future__ import annotations

import csv
import io
import re
import sys
import tomllib
import urllib.parse
from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any, NamedTuple, TypeAlias

from sg.common import atomic, lineage, status

Person: TypeAlias = dict[str, Any]
Lookups: TypeAlias = dict[tuple[str, str], dict[str, str]]

MIN_AGE = 60            # younger than this, and no death is no question yet
LIVE = 120              # older than this, presumed dead without looking (familyview's rule)
STALE_YEARS = 3         # a growing source is worth asking again after this long
RESULTS = ("none", "found", "unsure")
SCOPE = "name and birth year"       # what a look covers: what terms() builds
TODAY = date.today()


class Source(NamedTuple):
    """One place a death can be looked for: what years it covers, what a
    hit gives, and how to search it. `url` is a template for the terms,
    empty where the site's search URL is not a stable GET (then the terms
    are pasted into its own box). `grows` marks a source that gains
    entries as people die, so a look at it goes stale."""
    id: str
    name: str
    covers: tuple[int | None, int | None]   # first and last death year it holds; None: no bound
    gives: str
    url: str = ""
    grows: bool = True
    note: str = ""


# In the order a genealogist should take them: the bulk source first (one
# pass answers hundreds), then the registers, then the notices, which cost
# a search each but name the survivors, then the negative evidence.
SOURCES: tuple[Source, ...] = (
    Source("dodbok", "Sveriges dödbok 1830–2020 (Släktforskarförbundet)", (1830, 2020),
           "death date, birth date, last parish and address", grows=False,
           note="offline (USB/DVD, bought once), searched in its own program; a closed "
                "dataset a stranger cannot follow us into, which is why we do not hold it. "
                "Listed because it is the one source that answers many people in one pass: "
                "without it the per-person sources are the route, and the misses stay misses."),
    Source("svenskagravar", "svenskagravar.se", (1900, None),
           "death date, cemetery and grave, often the spouse in the same grave",
           url="https://www.svenskagravar.se/search?query={terms}&parishId=&cemeteryId="
               "&graveNumber=&birthDate={born}&deathDate=&burialDate=",
           note="free, and it searches on the exact birth date, which no other source here "
                "does. Coverage is by kyrkogardsforvaltning, not by county or kommun, and "
                "only some of them are in: read its own list of them before believing a "
                "miss, because an absence from an uncovered forvaltning says nothing."),
    Source("familjesidan", "familjesidan.se", (2000, None),
           "the death notice: date, place, and the signatures, which name the children",
           url="https://www.familjesidan.se/cases?client=familjesidan&search={terms}"
               "&order_by=&direction=desc&view_type=list",
           note="free; one free-text box over the name and both dates. It requires every "
                "word, each matched anywhere as a substring, so 'Erna' also finds 'Stjerna' "
                "and a full birth date narrows without matching exactly: its parts are taken "
                "separately and may land in the death date instead. The listing prints birth "
                "and death dates, so a hit is checked without opening it."),
    Source("fonus", "fonus.se, minnessidor", (2000, None),
           "the death notice and memorial page",
           note="free; the name must be spelled exactly. Its search is not a stable GET."),
    Source("ratsit", "ratsit.se (folkbokföringen as it stands)", (None, None),
           "nobody: a person who was listed and no longer is has died or emigrated",
           grows=False,
           note="negative evidence only, and weak: a protected identity or a move abroad "
                "looks the same as a death. robots.txt forbids automated search; by hand only."),
    Source("kb", "tidningar.kb.se (Kungliga biblioteket)", (1830, 1926),
           "the notice as it was printed, with the family's own words",
           note="free text, free to read from home only for material over 100 years old; "
                "later issues are reading-room only, so this is a source for the old deaths, "
                "not for the recent ones."),
)
BY_ID = {s.id: s for s in SOURCES}

MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
GEDCOM_DATE = re.compile(rf"^(?:\d{{1,2}} )?(?:(?:{'|'.join(MONTHS)}) )?\d{{4}}$")
KIN_ORDER = ("self", "ancestor", "relative", "spouse of relative", "unlinked")
COLUMNS = ("rank", "id", "name", "born", "birth", "age", "kin", "branch",
           "found", "due", "looked", "terms", "also", "guess", "link")


# --- who to look for -------------------------------------------------------

def age(born: int | None, today: date = TODAY) -> int | None:
    return None if born is None else today.year - born


def worth_looking(person: Person, today: date = TODAY, min_age: int = MIN_AGE) -> bool:
    """True for someone the tree leaves alive who is old enough that a
    death is a real question: a birth year, no death, past `min_age`, and
    not so old that they are presumed dead without looking."""
    if person.get("death"):
        return False
    a = age((person.get("birth") or {}).get("year"), today)
    return a is not None and min_age <= a <= LIVE


def possible_years(person: Person, today: date = TODAY,
                   min_age: int = MIN_AGE) -> tuple[int, int]:
    """The years in which this person's death can fall: from the year they
    reached `min_age` (younger deaths are in the tree or in nobody's index)
    to today. A source is asked only if it covers part of this span."""
    born = (person.get("birth") or {}).get("year")
    return (born + min_age, today.year)


def covers(source: Source, span: tuple[int, int]) -> bool:
    """Does the source's coverage overlap the years a death could fall in?"""
    first, last = source.covers
    return (first is None or first <= span[1]) and (last is None or last >= span[0])


# --- what we have already looked at ----------------------------------------

def load_lookups(path: str | Path) -> Lookups:
    """notes/deaths.toml -> (person key, source id) -> the entry. The last
    entry for a pair wins, so a newer look replaces an older one."""
    path = Path(path)
    if not path.exists():
        return {}
    entries = tomllib.loads(path.read_text(encoding="utf-8")).get("looked", [])
    return {(e["key"], e["source"]): e for e in entries if e.get("key") and e.get("source")}


def stale(entry: Mapping[str, Any], source: Source, today: date = TODAY) -> bool:
    """A look worth making again: the source has grown since, and it has
    been more than STALE_YEARS. A closed source is never asked twice."""
    if not source.grows or entry.get("result") != "none":
        return False
    year = int(str(entry.get("date", ""))[:4] or 0)
    return bool(year) and today.year - year >= STALE_YEARS


def due(person: Person, key: str, lookups: Lookups, today: date = TODAY,
        min_age: int = MIN_AGE) -> list[Source]:
    """The sources to try for this person, in SOURCES order: those whose
    years cover a possible death and that we have not looked at, or whose
    look has gone stale. Nothing is due once a death is found. An `unsure`
    stops its own source and no other: asking it again will not resolve the
    doubt, but another source may."""
    if found_death(key, lookups):
        return []
    span = possible_years(person, today, min_age)
    out = []
    for s in SOURCES:
        if not covers(s, span):
            continue
        seen = lookups.get((key, s.id))
        if seen is None or stale(seen, s, today):
            out.append(s)
    return out


def found_death(key: str, lookups: Lookups) -> dict[str, str] | None:
    """The look that found this person's death, if one has. A death found
    anywhere ends the person: the question was whether they died, and it is
    answered, whatever the other sources would say."""
    return next((e for (k, _s), e in lookups.items()
                 if k == key and e.get("result") == "found"), None)


def looked_at(key: str, lookups: Lookups) -> str:
    """What has been asked about this person, for the row: "dodbok none
    2026-12-26; familjesidan found 2026-12-26"."""
    return "; ".join(f"{sid} {e.get('result', '?')} {e.get('date', '')}".strip()
                     for (k, sid), e in lookups.items() if k == key)


# --- the search terms ------------------------------------------------------

def surname_for(tree: Any, pid: str) -> tuple[str, str]:
    """The surname to search this person under, and where it came from:
    their own ("own"), else their father's ("father"), else none at all.

    A tree carries people with no surname — a child entered under the
    family's head, a woman entered by her given names. There is nothing to
    search on but the given name, so the father's surname stands in. It is
    a guess, and a weaker one for a woman, who is likelier to appear in a
    notice under a married name than under her father's.
    """
    person = tree.people[pid]
    if person.get("surname"):
        return person["surname"], "own"
    for parent in tree.parents(pid):
        other = tree.people.get(parent) or {}
        if other.get("sex") == "M" and other.get("surname"):
            return other["surname"], "father"
    return "", "none"


def _given(person: Person) -> str:
    """The one given name to search under: the call name where the tree
    records one, since a notice prints the name the family used."""
    return person.get("call") or (person.get("given") or "").split(" ")[0]


def lead_surname(person: Person, surname: str | None = None) -> str:
    """The surname a notice is likeliest to print, which is what the search
    leads with: a married name where the tree records one, because a notice
    names the woman as she died, not as she was born; else her own, or the
    stand-in `surname` from `surname_for`."""
    if married := person.get("married") or ():
        return married[0]
    return (person.get("surname") if surname is None else surname) or ""


def terms(person: Person, surname: str | None = None) -> str:
    """What to type into a search box: given name, surname and birth year,
    the surname being `lead_surname`'s."""
    born = (person.get("birth") or {}).get("year") or ""
    return " ".join(str(x) for x in (_given(person), lead_surname(person, surname), born) if x)


def other_terms(person: Person, surname: str | None = None) -> list[str]:
    """The same search under the other names this person is indexed by: the
    names `terms` did not lead with — a maiden name, any further married
    name — and the full given names where a call name was used."""
    born = (person.get("birth") or {}).get("year") or ""
    given = _given(person)
    lead = lead_surname(person, surname)
    own = (person.get("surname") if surname is None else surname) or ""
    rest = [*(person.get("married") or ()), own]
    out = [f"{given} {n} {born}".strip() for n in rest if n and n != lead]
    full = (person.get("given") or "").strip()
    if full and full != given:
        out.append(f"{full} {lead} {born}".strip())
    return out


def guess_note(surname: str, source: str, person: Person) -> str:
    """What to say about a search name that is not the person's own, so a
    miss recorded against it is read for what it is worth."""
    if source == "own":
        return ""
    if source == "none":
        return "no surname in the tree and no father to borrow one from: nothing to search on"
    weaker = (", and a married name is likelier for a woman"
              if person.get("sex") == "F" and not person.get("married") else "")
    return f"no surname in the tree; {surname} is the father's, a guess{weaker}"


def iso_born(person: Person) -> str:
    """The birth date as YYYY-MM-DD, which is the string a hit is judged by
    and the one some sources search on. Empty where the tree gives no exact
    day — "about", "before", "after", or a bare year — since then there is
    no date to match."""
    parts = ((person.get("birth") or {}).get("date") or "").split()
    if len(parts) != 3 or not parts[0].isdigit():
        return ""
    day, month, year = parts
    if month.upper() not in MONTHS or not year.isdigit():
        return ""
    return f"{year}-{MONTHS.index(month.upper()) + 1:02d}-{int(day):02d}"


def link(source: Source, search: str, born: str = "") -> str:
    """The ready-made search URL, where the source has a stable one. `born`
    fills a source's birth-date field; a template without one ignores it."""
    if not source.url:
        return ""
    return source.url.format(terms=urllib.parse.quote_plus(search), born=born)


def first_link(todo: Iterable[Source], search: str, born: str = "") -> str:
    """A row's one link: the first source due that has a stable search URL,
    which is not the first source due — the sources that answer best are
    the ones a script cannot reach."""
    return next((link(s, search, born) for s in todo if s.url), "")


# --- the work list ---------------------------------------------------------

def rows(tree: Any, kin: Mapping[str, tuple[str, str, str]], lookups: Lookups,
         today: date = TODAY, min_age: int = MIN_AGE) -> list[dict[str, Any]]:
    """One row per person worth looking for, nearest and oldest first.

    The order is the coverage argument: closeness first, because an
    ancestor's death dates a generation and a stranger's dates nothing,
    then age, because the older the person the likelier the death. A row
    with nothing due is kept, so the list also says who has been covered.
    The order within a person is not a promise that every source will be
    asked: the one with the widest coverage is offline and closed, so the
    list is worked by hand from the free ones, slower and with gaps.
    """
    out = []
    for pid, person in tree.people.items():
        if not worth_looking(person, today, min_age):
            continue
        key = f"person:{_key_id(tree, pid)}"
        kind, branch, _codes = kin.get(pid, ("unlinked", "", ""))
        born = (person["birth"] or {}).get("year")
        todo = due(person, key, lookups, today, min_age)
        name, name_from = surname_for(tree, pid)
        search = terms(person, name)
        out.append(dict(
            id=_key_id(tree, pid), name=f"{person['given']} {person['surname']}".strip(),
            born=born, birth=(person["birth"] or {}).get("date") or "",
            age=age(born, today), kin=kind, branch=branch,
            found=(hit or {}).get("note", "") if (hit := found_death(key, lookups)) else "",
            due=" ".join(s.id for s in todo), looked=looked_at(key, lookups),
            terms=search, also="; ".join(other_terms(person, name)),
            guess=guess_note(name, name_from, person),
            link=first_link(todo, search, iso_born(person)),
            # oldest first within a kin class: the earlier the birth year, the
            # likelier the death and the more sources have had time to record it
            _sort=(KIN_ORDER.index(kind) if kind in KIN_ORDER else len(KIN_ORDER),
                   born if born is not None else 9999)))
    out.sort(key=lambda r: r.pop("_sort"))
    for n, r in enumerate(out, 1):
        r["rank"] = n
    return out


def _key_id(tree: Any, pid: str) -> str:
    """How errata and the lookups name a person: the MyHeritage id, else
    the xref (identity.repoint follows re-entered people from there)."""
    return next((f for f in tree.people[pid]["facts"] if f.startswith("MH:")), pid)


def write_tsv(rows_: Sequence[Mapping[str, Any]], path: str | Path) -> None:
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, COLUMNS, delimiter="\t", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows_)
    atomic.write(Path(path), out.getvalue())


def summary(rows_: Sequence[Mapping[str, Any]]) -> str:
    """What the run found, by source: how many people each one is owed."""
    owed = {s.id: sum(1 for r in rows_ if s.id in (r["due"] or "").split()) for s in SOURCES}
    found = sum(1 for r in rows_ if r["found"])
    covered = sum(1 for r in rows_ if not r["due"] and not r["found"])
    lines = [f"{len(rows_)} people over {MIN_AGE} with no death in the tree; "
             f"{found} with a death found here and not yet carried upstream, "
             f"{covered} with every source they need already looked at"]
    lines += [f"  {sid:14} {n:5} to look up   {BY_ID[sid].name}" for sid, n in owed.items() if n]
    return "\n".join(lines)


# --- recording a look ------------------------------------------------------

def _q(s: str) -> str:
    """A TOML basic string."""
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def record(path: str | Path, key: str, source: str, result: str,
           note: str = "", when: date = TODAY) -> str:
    """Append one look to notes/deaths.toml and return what was written.
    Appending, rather than rewriting, keeps every hand-written entry and
    comment in the file exactly as it stands."""
    if source not in BY_ID:
        status.fail(f"no source {source!r}", f"one of: {', '.join(BY_ID)}")
    if result not in RESULTS:
        status.fail(f"no result {result!r}", f"one of: {', '.join(RESULTS)}")
    entry = ["[[looked]]", f"key = {_q(key)}", f"source = {_q(source)}",
             f"scope = {_q(SCOPE)}", f"result = {_q(result)}", f"date = {_q(when.isoformat())}"]
    if note:
        entry.append(f"note = {_q(note)}")
    text = "\n".join(entry) + "\n"
    path = Path(path)
    head = "" if path.exists() else _HEADER
    with path.open("a", encoding="utf-8") as f:
        f.write(head + "\n" + text)
    return text


_HEADER = """\
# Death lookups: every source asked about a person, and what it said,
# including "none" — absence is observed only inside a scope (deaths(1)).
# Written by `sg deaths looked` and `sg deaths found`; hand edits are kept.
"""


def errata_fix(path: str | Path, key: str, death: str, source: str,
               when: date = TODAY) -> str:
    """Append the death to errata.toml, the one way a correction reaches
    MyHeritage (errata(5)). `was` is empty: the export has no death today,
    which is what made this person a candidate."""
    if not GEDCOM_DATE.match(death.strip().upper().removeprefix("ABT ").removeprefix("BEF ")):
        status.fail(f"{death!r} is no GEDCOM date", 'write "21 NOV 2010", "NOV 2010" or "ABT 2010"')
    entry = ["[[fix]]", f"key = {_q(key)}", 'field = "death"', 'was = ""',
             f"now = {_q(death.strip().upper())}",
             f"source = {_q(BY_ID[source].name if source in BY_ID else source)}",
             f"date = {_q(when.isoformat())}"]
    text = "\n".join(entry) + "\n"
    with Path(path).open("a", encoding="utf-8") as f:
        f.write("\n" + text)
    return text


# --- one person ------------------------------------------------------------

def report(person: Person, key: str, lookups: Lookups, today: date = TODAY,
           min_age: int = MIN_AGE, surname: tuple[str, str] = ("", "own")) -> str:
    """One person as text: who, the years to cover, what is left to ask.
    `surname` is `surname_for`'s answer, so the search name and any warning
    about it stand where they are read, before the searching."""
    span = possible_years(person, today, min_age)
    born = person["birth"] or {}
    name, name_from = surname if surname != ("", "own") else (person.get("surname") or "", "own")
    out = [f"{person['given']} {person['surname']} ({key}), born "
           f"{born.get('date') or born.get('year')}: a death would fall in {span[0]}–{span[1]}",
           f"  search: {terms(person, name)}",
           f"  a hit must carry the birth date {born.get('date') or born.get('year')}"
           + (f" ({iso})" if (iso := iso_born(person)) else "")]
    if note := guess_note(name, name_from, person):
        out.append(f"  ! {note}")
    if hit := found_death(key, lookups):
        out.append(f"  death found {hit.get('date', '')}: {hit.get('note') or 'see deaths.toml'}")
        out.append("  nothing further is due; the fix goes upstream through errata(5)")
        return "\n".join(out)
    out += [f"  also:   {t}" for t in other_terms(person, name)]
    for s in SOURCES:
        if not covers(s, span):
            continue
        seen = lookups.get((key, s.id))
        gone_stale = bool(seen) and stale(seen or {}, s, today)
        state = "not looked" if not seen else (
            f"looked {seen['date']}: {seen['result']}" + (" (stale)" if gone_stale else ""))
        out.append(f"  [{'x' if seen and not gone_stale else ' '}] {s.id:14} {state}")
        out.append(f"      {s.name} — {s.gives}")
        if s.note:
            out.append(f"      {s.note}")
        if url := link(s, terms(person, name), iso_born(person)):
            out.append(f"      {url}")
    return "\n".join(out)


# --- the command -----------------------------------------------------------

USAGE = """\
sg deaths [--age N]                        the work list -> data/output/deaths.tsv
sg deaths <person>                         one person: what to search, what we looked at
sg deaths looked <person> <source> <result> [note]
sg deaths found <person> <gedcom date> --source <source> [note]
"""


def _main(argv: Sequence[str]) -> None:
    from sg.common import config
    from sg.readers import gedcom_io
    if {"-h", "--help"} & set(argv):
        print(USAGE + "\nsources: " + ", ".join(BY_ID))
        raise SystemExit(0)
    argv, min_age = _age_flag(list(argv))
    cfg = config.load()
    deaths_file = config.path(cfg, "deaths.toml")
    lookups = load_lookups(deaths_file)
    tree, proband = gedcom_io.load(cfg)
    if argv and argv[0] in ("looked", "found"):
        _write(argv, tree, cfg, deaths_file)
        return
    if argv:
        pid = tree.id(argv[0])
        print(report(tree.people[pid], f"person:{_key_id(tree, pid)}", lookups,
                     min_age=min_age, surname=surname_for(tree, pid)))
        return
    kin = lineage.kinship(tree, proband)
    out = rows(tree, kin, lookups, min_age=min_age)
    path = config.path(cfg, "deaths.tsv")
    write_tsv(out, path)
    print(summary(out))
    print(f"wrote {path}")


def _age_flag(argv: list[str]) -> tuple[list[str], int]:
    if "--age" in argv:
        i = argv.index("--age")
        return argv[:i] + argv[i + 2:], int(argv[i + 1])
    return argv, MIN_AGE


def _write(argv: list[str], tree: Any, cfg: Mapping[str, Any], deaths_file: Path) -> None:
    """`looked` and `found`: record the look, and for a found death the
    errata fix that carries it upstream."""
    from sg.common import config
    verb, who, *rest = argv
    key = f"person:{_key_id(tree, tree.id(who))}"
    if verb == "looked":
        if len(rest) < 2:
            status.fail("looked needs a source and a result", USAGE)
        source, result, *note = rest
        print(record(deaths_file, key, source, result, " ".join(note)), end="")
        return
    source, rest = _source_flag(rest)
    if not rest:
        status.fail("found needs the death date", USAGE)
    death, *note = rest
    print(record(deaths_file, key, source, "found", " ".join(note) or f"death {death}"), end="")
    print(errata_fix(config.path(cfg, "errata.toml"), key, death, source), end="")


def _source_flag(argv: list[str]) -> tuple[str, list[str]]:
    if "--source" not in argv:
        status.fail("found needs --source", f"one of: {', '.join(BY_ID)}")
    i = argv.index("--source")
    return argv[i + 1], argv[:i] + argv[i + 2:]


if __name__ == "__main__":
    _main(sys.argv[1:])
