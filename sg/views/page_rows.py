"""
The rows the family, genome and geography pages carry, a name for every field. A row
is a JSON array in the page (small, and the arrays are the format), a
NamedTuple here, and an object in the page's script: `script` hands the
same names to asRow and asRows there, so a field is added in one place.

Readers of a page's data (public.py, showcase.py, worklistview.py) take a row back with
`Person(*row)` and write it with `_replace`.

Imports no page writer.
"""
from __future__ import annotations

import json
from typing import Any, NamedTuple

# -- the family page -----------------------------------------------------------


class Person(NamedTuple):
    id: str
    name: str
    sex: str
    birth: int | None              # years; the dates as written are below
    death: int | None
    codes: list[str]               # lineage codes from the proband, one per path
    events: int
    citations: int
    matches: int                   # DNA matches whose path ends at them
    kits: int                      # matches linked to them by hand
    birth_date: str
    death_date: str
    dead: int = 0                  # 1: a death known, dated or not
    unknown: str = ""              # name parts the tree lacks: g given, s surname
    given_len: int = 0             # letters of `name` that are the given name


class Family(NamedTuple):
    id: str
    husband: str | None
    wife: str | None
    children: list[str]
    married: int | None
    married_date: str
    divorced: int | None


class LifeEvent(NamedTuple):
    tag: str                       # GEDCOM's, or a free event's own type
    date: str
    place: str
    value: str
    person: str | None             # whom `value` names (the page's derived events)
    parish: str


class Reference(NamedTuple):
    """A cited page of a volume, its citations counted together."""
    event: str
    date: str
    volume: str
    years: str
    page: str
    url: str
    tier: str
    parish: str
    count: int
    more: list[list[str]]          # other events citing the page: [event, date]
    urls: list[str]                # other links to it
    hint: str


class Move(NamedTuple):
    dir: str                       # in or out
    year: str
    place: str
    text: str
    volume: str
    page: str
    verdict: str


class Remark(NamedTuple):
    column: str
    flag: str
    text: str
    volume: str
    page: str


class Household(NamedTuple):
    role: str
    size: int
    servants: int
    lodgers: int
    elders: list[list[str]]        # [role, text]
    volume: str
    years: str
    page: str


class Added(NamedTuple):
    """What is kept beside MyHeritage: an erratum, a source or a note."""
    kind: str                      # fix, src or note
    date: str
    head: str
    text: str
    image: str


class OtherTree(NamedTuple):
    kind: str
    title: str
    people: int
    youngest: str
    link: str
    living: int
    dna_match: str


class LifeStep(NamedTuple):
    """A move on a life path (geoview.life_steps, life_steps.json)."""
    year: int
    date: str
    origin: str                    # the places' names
    place: str
    km: float
    approx: int                    # 1: an end is only a parish point
    labels: list[StepLabel]


class StepLabel(NamedTuple):
    """Where the family was at a step (lifepath.labels)."""
    kind: str
    relative: str                  # whom, by store id, or ""
    year: int | None
    relation: str                  # "uncle", "sister"


FAMILY = (Person, Family, LifeEvent, Reference, Move, Remark, Household, Added, OtherTree, LifeStep, StepLabel)

# -- the genome page -----------------------------------------------------------


class TreePerson(NamedTuple):
    """An ancestor or a match's person in the tree."""
    id: str                        # the family page's
    name: str
    birth: int | None
    death: int | None


class Block(NamedTuple):
    """A painted stretch of one copy (copy_model_blocks.csv)."""
    chrom: str
    side: str
    start_cm: float
    end_cm: float
    start: int                     # bp
    end: int
    code: str
    posterior: float


class Verdict(NamedTuple):
    """The copy model's verdict on an asserted segment."""
    donor: str
    model: str
    source: str
    match: str
    chrom: str
    start: int                     # bp
    code: str
    support: float
    verdict: str
    cM: float | None
    key: str                       # the match's, as the claim id has it


class Link(NamedTuple):
    """A match's link to the tree (genomeview.tree_links)."""
    kind: str
    ids: list[str]


class Match(NamedTuple):
    platform: int                  # its place in the page's P
    key: str
    name: str
    surnames: str
    link: Link | None


class MatchRow(NamedTuple):
    """One donor's match in the list."""
    match: int                     # its place in the page's M
    shared: float | None           # cM
    longest: float | None
    segments: int
    place: str                     # placement's branch, and its split
    split: str
    bucket: str
    range: str
    vendor_link: str               # the vendor's own tree link
    others: list[str]              # other donors who match them
    relationship: str
    path: str
    painted: str                   # the painting's branch, and its split
    painted_split: str
    entry: dict[str, Any] | None   # the match list's fields


class Segment(NamedTuple):
    match: int                     # its place in the page's M
    chrom: str
    start_cm: float
    end_cm: float
    start_mb: float
    end_mb: float
    cM: float
    parent: str
    grandparent: str
    reason: int                    # its place in the page's R
    painted: str = ""              # the painting's grandparent, and how sure
    painted_p: float | None = None
    if_paternal: str = ""          # its readings where the side is unknown
    if_maternal: str = ""


GENOME = (TreePerson, Block, Verdict, Link, Match, MatchRow, Segment)

# -- the geography page --------------------------------------------------------


class MapPerson(NamedTuple):
    id: str
    name: str
    surname: str
    kin: str
    branch: str
    lineage: str                   # codes, blank between them
    born: int | None
    died: int | None
    spouses: list[int]             # their places in the page's people
    unknown: str = ""              # name parts the tree lacks: g given, s surname


class Point(NamedTuple):
    """An event or a record of one person at one place. An int with a table
    is the string's place in that one of the page's tabs."""
    person: int                    # their place in the page's people
    type: int                      # tabs.t
    layer: int                     # tabs.l
    y0: int | None
    y1: int | None
    precision: int                 # tabs.d, the date's
    lat: float
    lon: float
    level: int                     # tabs.lv, the place's precision
    name: int                      # tabs.name
    parish: int                    # tabs.parish
    place: int                     # tabs.place
    date: str
    detail: str
    url: str
    stay: int                      # 1: residence entries gathered (stays.py), else 2
    entries: int                   # how many


class Step(NamedTuple):
    start: int                     # places in the page's rows
    end: int
    km: float
    approx: int                    # 1: an end is only a parish point


class LooseEnd(NamedTuple):
    """Where a path stops with no death recorded (lifepath.loose_end)."""
    point: int                     # the last one, its place in the page's rows
    year: int                      # last seen
    age: int | None
    left: str                      # "emigrated", "moved out" or ""
    volume: str                    # the household volume to open, "code (years)" or ""
    viewer: str
    status: str                    # open: a later volume exists; none; ?: no inventory cached
    lead: str                      # lifepath.lead: cited, household or ""
    note: str                      # the lead's page and who: "p. 55, mother Name"


GEOGRAPHY = (MapPerson, Point, Step, LooseEnd)


def script(kinds: tuple[Any, ...]) -> str:
    """The page's side: asRow('Person', array) and asRows('Person', arrays)
    give objects with the names above (a missing field is undefined)."""
    names = {k.__name__: k._fields for k in kinds}
    return (f"const ROWS={json.dumps(names, separators=(',', ':'))},"
            "asRow=(kind,r)=>{const o={};ROWS[kind].forEach((f,i)=>o[f]=r[i]);return o},"
            "asRows=(kind,rs)=>(rs||[]).map(r=>asRow(kind,r));")
