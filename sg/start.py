"""From a family's files to the pages, by questions in Swedish or English.

    sg start                 # asks for the folder, or takes the one from last time
    sg start DATA_DIR        # a family's folder
    sg start --lang en       # or sv; else the computer's own language

For someone who has never seen family.toml: intake says what the files are,
the questions fill in what only the family knows (whose DNA, whom the tree
starts from), and the pipeline, serve and report do the rest. What it writes
carries a checksum: files edited by hand since, or written by hand, are left
as they are. The texts stand in start.toml. The tool's page: start(1).
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import locale
import os
import re
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import tomllib
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Any, Literal, NamedTuple, cast

from sg import check, pipeline, report
from sg.common import config, status, stepdeps
from sg.readers import intake
from sg.readers.intake import Answers, Item, Person
from sg.views import viewkit

Lang = Literal["sv", "en"]
TEXTS: dict[str, dict[str, str]] = tomllib.loads(
    Path(__file__).with_name("start.toml").read_text(encoding="utf-8"))
LANGUAGE = config.ROOT / ".last-language"    # git-ignored: the language chosen
STAMP = re.compile(r"# Written by sg start on \S+; checksum ([0-9a-f]{12})\n")
SHOWN = 9                            # people listed at a time
MISSING = 20                         # places or record books listed as not found


class Stop(Exception):
    """The user is done."""


class Talk:
    """The conversation, in one language."""

    def __init__(self, lang: Lang, read: Callable[[str], str] = input,
                 write: Callable[[str], object] = print) -> None:
        self.lang, self._read, self._write = lang, read, write

    def text(self, key: str, **filled: object) -> str:
        return TEXTS[key][self.lang].format(**filled)

    def say(self, key: str, **filled: object) -> None:
        self._write("\n" + self.text(key, **filled))

    def line(self, text: str) -> None:
        self._write(text)

    def ask(self, key: str, default: str = "", **filled: Any) -> str:
        """The answer, or the default at Enter; q stops."""
        shown = f" [{default}]" if default else ""
        said = self._read(f"\n{self.text(key, **filled)}{shown}: ").strip() or default
        if said.casefold() == "q":
            raise Stop
        return said

    def letter(self, key: str, allowed: str, **filled: Any) -> str:
        """One of these letters, or "" at Enter; j and y are Enter's yes."""
        while True:
            said = self.ask(key, **filled).casefold()
            if said in ("", "j", "ja", "y", "yes"):
                return ""
            if said[0] in allowed:
                return said[0]
            self.say("bad_choice")


class Silent(Talk):
    """Everyone's Enter: what the answers from last time give."""

    def __init__(self, lang: Lang) -> None:
        super().__init__(lang, lambda _: "", lambda _: None)


# ---- the language ----------------------------------------------------------


def language() -> Lang:
    """The first of Swedish and English in the computer's list, else English:
    the pages' rule too (views/pages/shared/texts.js)."""
    said = next((v for k in ("LC_ALL", "LC_MESSAGES", "LANG") if (v := os.environ.get(k))), "")
    if sys.platform == "darwin":               # Terminal's LANG follows the region, not the language
        done = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True, text=True)
        listed = re.findall(r"[A-Za-z]{2,}(?:-\w+)*", done.stdout)
        said = next((x for x in listed if x.split("-")[0].lower() in ("sv", "en")), listed[0] if listed else said)
    elif os.name == "nt":
        said = locale.getlocale()[0] or said    # "Swedish_Sweden" or "sv_SE"
    return "sv" if said.casefold().startswith(("sv", "swedish")) else "en"


def ask_language(t: Talk) -> None:
    """The language chosen last time, else the computer's to confirm or change."""
    kept = LANGUAGE.read_text(encoding="utf-8").strip() if LANGUAGE.exists() else ""
    if kept in ("sv", "en"):
        t.lang = cast(Lang, kept)
    elif t.letter("ask_language", "se"):
        switch(t)
    else:
        LANGUAGE.write_text(f"{t.lang}\n", encoding="utf-8")


def switch(t: Talk) -> None:
    """The other language, from here on and the next time."""
    t.lang = "en" if t.lang == "sv" else "sv"
    LANGUAGE.write_text(f"{t.lang}\n", encoding="utf-8")


# ---- the folder ------------------------------------------------------------


LAST = config.ROOT / ".last-folder"          # git-ignored: the folder from last time


def home() -> Path:
    """Where a family's folder goes by default: beside the code, but not
    among the downloads, where a zip is often unpacked."""
    beside, user = config.ROOT.parent, Path.home()
    return user / "Documents" if user / "Downloads" in (beside, *beside.parents) else beside


def known_folder() -> Path | None:
    """The configured family's folder, else the one from last time, else one
    where it goes by default, under either language's name (a new copy of
    the program)."""
    set_ = Path(os.environ.get("FAMILY_CONFIG", config.ROOT / "family.toml"))
    if set_.exists():
        return set_.resolve().parent
    last = [Path(LAST.read_text(encoding="utf-8").strip())] if LAST.exists() else []
    named = [home() / name for name in TEXTS["folder_name"].values()]
    return next((f for f in last + named if f.is_dir()), None)


def ask_folder(t: Talk) -> Path:
    while True:
        said = t.ask("ask_folder", str(home() / t.text("folder_name")))
        # a folder dragged into the terminal comes quoted, or with escaped spaces
        folder = Path(said.strip("'\"").replace("\\ ", " ")).expanduser().resolve()
        if folder == config.ROOT or config.ROOT in folder.parents:
            t.say("folder_in_code")
        elif folder.is_file():
            t.say("folder_is_file")
        else:
            return folder


def show_folder(folder: Path) -> None:
    """Open the folder in the computer's file manager, where there is one."""
    if os.name == "nt":
        os.startfile(folder)
    else:
        try:
            subprocess.run(["open" if sys.platform == "darwin" else "xdg-open", str(folder)],
                           capture_output=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            pass


# ---- the files -------------------------------------------------------------


def received(t: Talk, folder: Path) -> intake.Draft:
    """What is in input/, once there is something to work with and the user
    agrees that it is all there."""
    inbox = folder / "input"
    inbox.mkdir(parents=True, exist_ok=True)
    while True:
        while not any(f.is_file() and not f.name.startswith(".") for f in inbox.rglob("*")):
            t.say("put_files", path=inbox)
            show_folder(inbox)
            t.ask("ask_files_there")
        t.say("looking")
        draft = intake.run(folder)
        t.say("found")
        for it in draft.items:
            t.line(f"  {it.found.origin.removeprefix('input/')}: {describe(t, it)}")
        if not any(it.role in ("newest", "partial") for it in draft.items):
            t.say("nothing_usable")
            t.say("put_files", path=inbox)
            t.ask("ask_files_there")
        elif not t.letter("ask_found", "r"):
            return draft


KIND_TEXT = {"segment list": "is_segments", "raw kit": "is_raw", "shared matches": "is_shared"}


def describe(t: Talk, it: Item) -> str:
    """What a file is, in the user's words."""
    if it.role == "duplicate":
        return t.text("is_copy")
    if it.role == "beside":
        return t.text("is_beside")
    if it.rule is None:
        return t.text("is_unknown")
    if it.kind == "tree":
        said = t.text("is_tree", n=len(intake.tree_people(it)))
    else:
        said = t.text(KIND_TEXT.get(it.kind or "", "is_matches"), platform=it.rule.platform)
        said += t.text("for_donor", who=it.donor or it.kit) if it.donor or it.kit else ""
    unused = it.role in ("older", "subset") or (it.role == "earlier" and it.kind != "segment list")
    return said + (t.text("is_older") if unused else t.text("is_earlier") if it.role == "earlier" else "")


# ---- the questions ---------------------------------------------------------


class Before:
    """The answers from last time, read back from what sg start wrote."""

    def __init__(self, folder: Path | None = None) -> None:
        self.family = _toml(folder / "family.toml") if folder else {}
        self.register = _toml(folder / "notes" / "accessions.toml") if folder else {}

    def donor(self, group: Sequence[Item]) -> str | None:
        """The name given for a kit's files, by the kit or a file's name."""
        people = self.family.get("people", {})
        for subj, name in self._raw():
            if any(it.kind == "raw kit" and it.target == name for it in group):
                return people.get(subj, {}).get("name")
        for entry in [*self.register.get("segment_exports", []), *self.register.get("icw", [])]:
            files = set(check._named("segment_exports", [entry])) | {entry.get("match_list")}
            if any(it.kit and it.kit == entry.get("kit") or it.target in files for it in group):
                name = people.get(entry["subject"], {}).get("name")
                return name if name != entry["subject"] else None       # a kit nobody was named for
        return None

    def _raw(self) -> Iterator[tuple[str, str]]:
        """Whose raw kit each file is: those phasing uses, then the others."""
        kits, people = self.family.get("raw_kits", {}), self.family.get("people", {})
        yield from kits.get("children", {}).items()
        yield from ((s, kits["mother"]) for s, p in people.items() if "mother" in kits and p.get("role") == "mother")
        yield from ((s, p["raw_kit"]) for s, p in people.items() if "raw_kit" in p)

    def unnamed(self, group: Sequence[Item]) -> bool:
        """Whether nobody was named for these files last time."""
        return intake.subject(group) in self.family.get("people", {})

    def person(self, donor: str) -> str | None:
        """The tree id a donor was linked to."""
        return next((p.get("mh") for p in self.family.get("people", {}).values() if p.get("name") == donor), None)

    @property
    def proband(self) -> str | None:
        return self.family.get("gedcom", {}).get("proband")


def _toml(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def interview(t: Talk, items: Sequence[Item], before: Before, again: bool = False) -> Answers:
    """What only the user knows. A donor's name is set on their files too,
    so that one person's kits from two companies go together. again: ask
    also what the files' names tell."""
    tree = intake.newest_tree(items)
    people = intake.tree_people(tree) if tree else []
    answers = Answers()
    in_files = [it.donor for it in items if it.donor]
    for it in intake.donor_items(items).values():
        if it.donor:
            answers.linked[it.donor] = link(t, it, people, before)
    name_donors(t, items, people, before, answers, again)
    one_name_each(items, answers, in_files)
    ask_filters(t, items, answers)
    if people:
        answers.start = ask_start(t, people, answers, before)
    return answers


def ask_filters(t: Talk, items: Sequence[Item], answers: Answers) -> None:
    """A panel whose name says it holds only those one match shares with:
    worth asking, since a yes makes it shared-match evidence and a wrong
    name would make a match nobody shares with. One question per panel."""
    asked: dict[str, str] = {}
    for it in items:
        if it.filtered_on and it.panel not in asked:
            asked[it.panel] = it.filtered_on
    for panel, name in asked.items():
        said = t.ask("ask_filtered", default=name, who=name, panel=panel)
        answers.filters[panel] = None if said.casefold() in ("n", "nej", "no") else said


def name_donors(t: Talk, items: Sequence[Item], people: Sequence[Person], before: Before,
                answers: Answers, again: bool) -> None:
    """Whose DNA it is, for the files that don't say: by last time's answer
    or the file's own name, else asked."""
    for group in intake.donor_groups(items):
        if any(it.donor for it in group):
            continue
        files = listed(t, [it.found.label for it in group])
        old = before.donor(group)
        person = next((p for p in people if old and p.id == before.person(old)), None)
        if not old and (told := in_file_name(group, answers, people)):
            old, person = told
            if not again:
                t.say("by_file_name", files=files, who=old)
                answers.linked.setdefault(old, person)
                for it in group:
                    it.donor = old
                continue
        if not old and not before.unnamed(group):
            person = by_initial(group, answers) or by_part_of_name(group, people)
        if group[0].kind == "raw kit":
            t.say("ask_whose_test", files=files)
        else:                                   # the list is full of others' names and DNA
            t.say("ask_whose_matches", files=files)
            if kit := next((it.kit for it in group if it.kit), None):
                t.line(t.text("same_kit", kit=kit))
        by_name = [(person, "why_name")] if person and not old else []
        said = pick(t, people, by_name + [(p, "why_dna") for p in answers.linked.values() if p], person, old)
        name = said.name if isinstance(said, Person) else said
        if not name:
            continue
        answers.linked[name] = said if isinstance(said, Person) else None
        for it in group:
            it.donor = name
    _same_kit(items)


def in_file_name(group: Sequence[Item], answers: Answers,
                 people: Sequence[Person]) -> tuple[str, Person | None] | None:
    """The one donor known so far, else the one person in the tree, whose
    full name stands in every file's name: in some only, it may be a match's
    ("in common with ...")."""
    names = _file_names(group)

    def there(name: str) -> bool:
        said = intake.slug(name)
        return "-" in said and all(f"-{said}-" in n for n in names)
    donors = [(d, p) for d, p in answers.linked.items() if there(d)]
    hits = donors or [(p.name, p) for p in people if there(p.name)]
    return hits[0] if len(hits) == 1 else None


def _file_names(group: Sequence[Item]) -> list[str]:
    """The files' names as slugs, without whom a kit was sent care of
    ("37_D_Example c_o Anna Example_Chrom_…")."""
    return [f"-{intake.slug(PurePosixPath(it.found.name).stem)}-".split("-c-o-")[0] + "-" for it in group]


def by_initial(group: Sequence[Item], answers: Answers) -> Person | None:
    """A guess to ask about: the one donor in the tree whose initial and a
    later name stand in a file's name, as FamilyTreeDNA names raw kits
    ("37_D_Example_Chrom_…")."""
    names = _file_names(group)

    def there(donor: str) -> bool:
        first, *later = intake.slug(donor).split("-")
        return any(f"-{first[0]}-{name}-" in n for name in later for n in names)
    hits = {p for d, p in answers.linked.items() if p and there(d)}
    return hits.pop() if len(hits) == 1 else None


def by_part_of_name(group: Sequence[Item], people: Sequence[Person]) -> Person | None:
    """A guess to ask about: the one person in the tree whose full name
    stands in every file's name, or its folder's or zip's; else
    the one whose first or call name and another name do, since a tree has
    middle and maiden names that a file leaves out."""
    named = [name + (f"/-{intake.slug(it.found.around[-1])}-" if it.found.around else "")
             for name, it in zip(_file_names(group), group)]
    words = [[set(part.split("-")) for part in n.split("/")] for n in named]

    def full(p: Person) -> bool:
        name = intake.slug(p.name)
        return "-" in name and all(f"-{name}-" in n for n in named)

    def part(p: Person) -> bool:
        names = p.name.split()
        called = {intake.slug(n) for i, n in enumerate(names) if i == 0 or n.endswith("*")}
        every = {w for n in names for w in intake.slug(n).split("-") if len(w) > 1}
        return all(any(called & w and len(every & w) > 1 for w in parts) for parts in words)
    for fits in (full, part):
        if hits := [p for p in people if p.name and fits(p)]:
            return hits[0] if len(hits) == 1 else None
    return None


def one_name_each(items: Sequence[Item], answers: Answers, in_files: Sequence[str]) -> None:
    """Donors linked to one person in the tree are one donor, whose files
    say a married name here and a maiden name there: under the first name
    the files give, else the first given."""
    names: dict[str, list[str]] = {}
    for name, person in answers.linked.items():
        if person:
            names.setdefault(person.id, []).append(name)
    for same in names.values():
        name = next((n for n in in_files if n in same), same[0])
        for it in items:
            if it.donor in same:
                it.donor = name
        for other in same:
            if other != name:
                del answers.linked[other]
    _same_kit(items)


def _same_kit(items: Sequence[Item]) -> None:
    """A match list that names no kit joins its donor's, from that company."""
    kit = {(it.rule.platform, it.donor): it.kit for it in items if it.rule and it.donor and it.kit}
    for it in items:
        if it.rule and it.donor and not it.kit:
            it.kit = kit.get((it.rule.platform, it.donor))
    intake.versions(items)
    intake.place(items)


def link(t: Talk, it: Item, people: Sequence[Person], before: Before) -> Person | None:
    """A file's donor in the tree: by last time's answer, for the name or
    for the kit under another name, or by a name only one person has, else
    asked."""
    donor = it.donor or ""
    if not people:
        return None
    last = before.person(donor) or before.person(before.donor([it]) or "")
    if was := next((p for p in people if p.id == last and p.name), None):
        return was
    if one := intake.by_name(people, donor):
        return one
    t.say("ask_link", who=donor)
    said = pick(t, people, [(p, "") for p in search(people, donor)[:SHOWN]], None, None, naming=False)
    return said if isinstance(said, Person) else None


def ask_start(t: Talk, people: Sequence[Person], answers: Answers, before: Before) -> Person:
    was = next((p for p in people if p.id == before.proband), None)
    donors = [p for p in answers.linked.values() if p]
    born = Counter(p.child_in for p in donors if p.child_in)         # most tested siblings first
    donors.sort(key=lambda p: -born[p.child_in])
    guesses = [(p, "why_dna") for p in donors] + [(people[0], "why_first")]
    t.say("ask_start")
    while True:
        said = pick(t, people, guesses, was or guesses[0][0], None, optional=False)
        if isinstance(said, Person):
            return said


def listed(t: Talk, names: Sequence[str]) -> str:
    """A few files by name; of many, the first and how many more."""
    return ", ".join(names) if len(names) <= 3 else t.text("and_more", first=names[0], n=len(names) - 1)


def pick(t: Talk, people: Sequence[Person], guesses: Iterable[tuple[Person, str]], default: Person | None,
         typed: str | None, optional: bool = True, naming: bool = True) -> Person | str | None:
    """A person in the tree by number or by searching, or a name that isn't
    in it (naming), or None. default and typed: last time's answer."""
    if not people:
        return t.ask("type_name", typed or "") or None
    shown = dict(guesses)
    if default and default not in shown:
        shown = {default: "why_before", **shown}
    choices = list(shown)[:SHOWN]
    while True:
        for i, p in enumerate(choices, 1):
            t.line(f"  {i}. {who(t, p)}" + (f"  ({t.text(shown[p])})" if shown.get(p) else ""))
        if optional:
            t.line(f"  0. {t.text('not_in_tree')}")
        at = str(choices.index(default) + 1) if default in choices else typed or ("0" if optional else "")
        said = t.ask("choose", at)
        if said == "0" and optional:
            return None
        if said.isdigit() and 1 <= int(said) <= len(choices):
            return choices[int(said) - 1]
        if typed and said == typed:
            return typed
        hits = search(people, said) if said and not (said.isdigit() and len(said) < 4) else []
        if hits:
            if len(hits) > SHOWN:
                t.say("many_hits", n=len(hits))
            choices, default = hits[:SHOWN], hits[0] if len(hits) == 1 else None
        elif not said or said.isdigit():
            t.say("bad_choice")
        else:
            t.say("no_hit", text=said)
            if naming and optional and not t.letter("ask_use_name", "n", text=said):
                return said


def search(people: Iterable[Person], text: str) -> list[Person]:
    """The people every word fits: the start of one of their names, or the
    birth year."""
    words = text.casefold().replace("/", " ").split()

    def fits(p: Person) -> bool:
        names = p.name.casefold().split()
        return all(w == p.born or any(n.startswith(w) for n in names) for w in words)
    return [p for p in people if words and fits(p)]


def who(t: Talk, p: Person) -> str:
    return (p.name or t.text("nameless")) + (f", {t.text('born', year=p.born)}" if p.born else "")


# ---- what is written -------------------------------------------------------


def drafts(folder: Path, items: Sequence[Item], answers: Answers) -> dict[Path, str]:
    """The two settings files, by the answers."""
    today = datetime.date.today()
    register = "".join(ln for ln in intake.draft_register(items, today, answers).splitlines(keepends=True)
                       if "drafted by sg intake" not in ln)
    return {folder / "notes" / "accessions.toml": register,
            folder / "family.toml": intake.draft_family(items, today, answers)}


def ours(path: Path) -> bool:
    """Whether a file is as sg start wrote it: its checksum fits."""
    text = path.read_text(encoding="utf-8")
    m = STAMP.match(text)
    return m is not None and m[1] == _sum(text[m.end():])


def _sum(body: str) -> str:
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]


def save(folder: Path, items: Sequence[Item], files: Mapping[Path, str]) -> None:
    """The readable copies, then the settings, stamped."""
    for it in items:
        if it.copy:
            (folder / it.copy).parent.mkdir(parents=True, exist_ok=True)
            (folder / it.copy).write_bytes(intake.readable_copy(it))
    for path, body in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# Written by sg start on {datetime.date.today()}; checksum {_sum(body)}\n{body}",
                        encoding="utf-8", newline="\n")


def summary(t: Talk, items: Sequence[Item], answers: Answers) -> None:
    t.say("summary")
    if answers.start:
        t.line("  " + t.text("sum_start", who=who(t, answers.start)))
    for subj, it in intake.donor_items(items).items():
        person = answers.linked.get(it.donor or "")
        t.line("  " + (t.text("sum_linked", donor=it.donor, who=who(t, person)) if person else
                       t.text("sum_unlinked", donor=it.donor or subj)))
    roles = intake.family_roles(intake.donor_items(items), answers)
    children, mother = intake.sibling_kits(items, roles)
    if children:
        t.line("  " + t.text("sum_phasing", who=", ".join(it.donor or "" for it in [*children.values(),
                                                                                    *([mother] if mother else [])])))
    elif any(it.kind == "raw kit" for it in items):
        t.line("  " + t.text("sum_no_phasing"))


def set_up(t: Talk, folder: Path, again: bool = False) -> bool:
    """The settings, asked for and saved. Whether anything changed: not for
    a family set up by hand, or with the files and answers of last time."""
    files = [folder / "family.toml", folder / "notes" / "accessions.toml"]
    there = [f for f in files if f.exists()]
    if any(not ours(f) for f in there):
        t.say("by_hand", path=folder / "family.toml")
        return False
    before = Before(folder)
    if there and not again:
        t.say("looking")
        draft = intake.run(folder)
        same = drafts(folder, draft.items, interview(Silent(t.lang), draft.items, before))
        if all(f.exists() and STAMP.sub("", f.read_text(encoding="utf-8")) == body for f, body in same.items()):
            t.say("nothing_new")
            return False
    while True:
        draft = received(t, folder)
        answers = interview(t, draft.items, before, again)
        summary(t, draft.items, answers)
        if not t.letter("ask_save", "a"):
            save(folder, draft.items, drafts(folder, draft.items, answers))
            t.say("saved", path=folder)
            return True
        again = True


# ---- the pages -------------------------------------------------------------


NEED_TEXT = {pipeline.TREE: "need_tree", pipeline.SEG: "need_segments"}      # what a view can lack


def promise(t: Talk, folder: Path) -> None:
    """The views these files give, and what the others would take."""
    have = check.look(folder).having("wired")
    given = check.views(check.steps(have))
    t.say("can_see")
    def shown(title: str) -> str:                          # as the pages' menu says it
        return viewkit.TEXTS["shared"][title] if t.lang == "sv" else title

    for title, (_, page) in given.items():
        t.line(f"  {shown(title):11} {t.text('view_' + page.removesuffix('.html'))}")
    others = {title: step for title, (step, _) in check.views(pipeline.NEEDS).items() if title not in given}
    if others:
        t.say("cannot_see")
    for title, step in others.items():
        t.line(f"  {shown(title):11} " + "; ".join(t.text(NEED_TEXT[k]) for k in pipeline.NEEDS[step] if k not in have))


# Every step but the program's own tests, which come first.
BUILT = [name for name, *_ in pipeline.STEPS if name != "tests"]


def build(t: Talk, folder: Path, new_files: bool) -> None:
    """Run the pipeline with the answers already saved, so that the pages
    come soon (look_up() asks the web while they are open), say how it went,
    and ask for the report when a step failed or a new file is a stranger."""
    t.say("building")
    failed = _see_through(t, folder, _pipeline(folder, offline=True))
    if failed is None:
        return
    t.say("built_partly", n=len(failed), steps=", ".join(failed)) if failed else t.say("built")
    strange = [it.found.label for it in intake.run(folder).items if it.rule is None and it.role == "unread"
               and (it.shape.rows or it.shape.lines)] if new_files else []
    if strange:
        t.say("strange", files=listed(t, strange))
    t.say("reported" if failed or strange else "report_there", path=_report(folder), address=report.ADDRESS)


_ARGS = ("--keep-going", BUILT[0])           # from there on, what has changed: --only would force every step


class Build(NamedTuple):
    """A pipeline under way, and the build record's time before it began."""
    run: subprocess.Popen[str]
    before: int | None


def _record_time(folder: Path) -> int | None:
    record = folder / "output" / "BUILD.json"
    return record.stat().st_mtime_ns if record.exists() else None


def _pipeline(folder: Path, offline: bool = False) -> Build:
    before = _record_time(folder)               # read first: a quick run is soon done
    return Build(_run("sg.pipeline", *_ARGS, folder=folder, offline=offline), before)


def _see_through(t: Talk, folder: Path, build: Build, closing: threading.Event | None = None) -> list[str] | None:
    """Wait for a pipeline: the steps that failed, or None when it never
    got going (said, with its last words) or was told to stop."""
    record = folder / "output" / "BUILD.json"
    said = list(_progress(t, build.run, BUILT))
    if closing and closing.is_set():
        return None
    if _record_time(folder) in (None, build.before):
        t.say("not_built")
        for ln in said[-5:]:
            t.line(f"  {ln}")
        return None
    return [s["name"] for s in json.loads(record.read_text(encoding="utf-8"))["steps"] if s["status"] == "failed"]


def _report(folder: Path) -> Path:
    """The report, written at each build: the user may see what the program doesn't."""
    path = folder / "output" / "report.txt"
    path.write_text(report.write(folder), encoding="utf-8")
    return path


def unasked(folder: Path) -> bool:
    """Whether the last build left questions to the web services unasked."""
    try:
        steps = json.loads((folder / "output" / stepdeps.MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return any(pipeline.unasked(s) for s in steps.values())


def look_up(t: Talk, folder: Path, build: Build, closing: threading.Event) -> None:
    """The pipeline once more, `build`, with the network, while the pages are
    open: the steps that left questions, and those that read them."""
    failed = _see_through(t, folder, build, closing)
    if failed is None:
        return
    _report(folder)
    t.say("looked_up_partly" if failed or unasked(folder) else "looked_up")


# The parts of a build, as the progress names them: up to and with each step.
PARTS = (("relatives", "part_dna"), ("residences", "part_tree"), (BUILT[-1], "part_pages"))


def _part(t: Talk, name: str) -> str:
    """The part of the build a step belongs to."""
    return t.text(next(part for last, part in PARTS if BUILT.index(name) <= BUILT.index(last)))


def _run(module: str, *args: str, folder: Path, offline: bool = False) -> subprocess.Popen[str]:
    env = dict(os.environ, FAMILY_CONFIG=str(folder / "family.toml"), PYTHONUNBUFFERED="1", PYTHONUTF8="1")
    if offline:
        env["SG_OFFLINE"] = "1"
    return subprocess.Popen([sys.executable, "-m", module, *args], cwd=config.ROOT, env=env, text=True,
                            encoding="utf-8", errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def _progress(t: Talk, run: subprocess.Popen[str], names: Sequence[str]) -> Iterator[str]:
    """The run's lines; in a terminal, the step under way, its minutes and
    how far it says it has come, since one that asks the web may take long."""
    done, since = 0, time.monotonic()           # a line comes when a step is done
    come: status.Progress | None = None
    over = threading.Event()

    def now() -> str:
        text = t.text("progress", part=_part(t, names[done]), i=done + 1, n=len(names), name=names[done],
                      min=int(time.monotonic() - since) // 60)
        return text + (t.text("progress_far", done=come.done, total=come.total, left=come.minutes) if come else "")

    def show() -> None:
        shown = ""
        while not over.wait(0.5):
            text = now() if done < len(names) else shown
            if text != shown:                   # padded over the longer one before
                print("\r" + text.ljust(len(shown)), end="", flush=True)
                shown = text
        if shown:
            print()

    assert run.stdout is not None
    shower = threading.Thread(target=show, daemon=True)
    if sys.stdout.isatty():
        shower.start()
    try:
        with run:
            for ln in run.stdout:
                if far := status.read_progress(ln):
                    come = far
                    continue
                yield ln.rstrip()
                if ln.split(" ")[0] in names:
                    come = None
                    done, since = done + 1, time.monotonic()
    finally:
        over.set()
        if shower.ident:
            shower.join()


def view(t: Talk, folder: Path) -> None:
    """Serve the pages and open the browser, until the user is done; what the
    build left unasked is looked up meanwhile."""
    if not (folder / "output" / "index.html").exists():
        t.say("no_pages")
        return
    run = _run("sg.serve", folder=folder)
    assert run.stdout is not None
    closing = threading.Event()
    asking: Build | None = None
    looking: threading.Thread | None = None
    try:
        for ln in run.stdout:
            if url := re.search(r"http://127\.0\.0\.1:\d+/", ln):
                t.say("viewing", url=url[0])
                if looking is None and unasked(folder):
                    t.say("network")
                    asking = _pipeline(folder)
                    looking = threading.Thread(target=look_up, args=(t, folder, asking, closing), daemon=True)
                    looking.start()
    except KeyboardInterrupt:
        closing.set()
        done_asking()                           # it reached the server and the pipeline too
        run.terminate()                         # in case it was still starting
        if asking and asking.run.poll() is None:
            t.say("look_up_later")
            _wait_or_stop(asking.run)
    run.communicate()
    if looking:
        looking.join()


def _wait_or_stop(run: subprocess.Popen[str]) -> None:
    """Let a pipeline that was told to stop save what it has."""
    try:
        run.wait(timeout=10)
    except subprocess.TimeoutExpired:
        run.terminate()


def done_asking() -> None:
    """No more Ctrl-C: uv may pass on a second one while we say goodbye."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


# ---- the run ---------------------------------------------------------------


class Standing(NamedTuple):
    """Where a family stands: when it was built, and of the places and the
    record books its tree names, all of them and those not found."""
    built: str
    places: list[str]
    unplaced: list[str]
    books: list[str]
    unfound: list[str]


def standing(folder: Path) -> Standing:
    when = _record_time(folder)
    placed = _places(folder / "store" / "tree.sqlite")
    books = _books(folder / "output" / "volume_refs.csv")
    return Standing(f"{datetime.datetime.fromtimestamp(when / 1e9):%Y-%m-%d %H:%M}" if when else "?",
                    list(placed), [p for p, found in placed.items() if not found],
                    list(books), [b for b, found in books.items() if not found])


def _places(store: Path) -> dict[str, bool]:
    """Each place the tree's events name, and whether it was found."""
    if not store.exists():
        return {}
    db = sqlite3.connect(store)
    try:
        return {place: bool(found) for place, found in db.execute(
            "select place, max(place_id is not null) from event where place <> '' group by place order by place")}
    except sqlite3.OperationalError:            # a build that stopped before the tree
        return {}
    finally:
        db.close()


def _books(refs: Path) -> dict[str, bool]:
    """Each record book the tree cites that Riksarkivet was to be asked
    about, and whether it was found there."""
    if not refs.exists():
        return {}
    with open(refs, encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r.get("ra_status")]
    books: dict[str, bool] = {}
    for r in rows:
        name = r["ra_code"] or r["volume"]
        books[name] = books.get(name, False) or r["ra_status"] == "found"
    return dict(sorted(books.items()))


def stale(folder: Path) -> bool:
    """Whether the settings were saved after the last build."""
    built = _record_time(folder)
    return built is None or any(f.exists() and f.stat().st_mtime_ns > built for f in (
        folder / "family.toml", folder / "notes" / "accessions.toml"))


def menu(t: Talk, folder: Path) -> str:
    """Where the family stands and what can be done: the letter chosen, ""
    for opening the pages."""
    at = standing(folder)
    t.say("standing", name=folder.name, built=at.built)
    if at.places:
        t.line(t.text("standing_places", n=len(at.places) - len(at.unplaced), total=len(at.places)))
    if at.books:
        t.line(t.text("standing_books", n=len(at.books) - len(at.unfound), total=len(at.books)))
    t.say("menu_open_ask" if unasked(folder) else "menu_open")
    t.line(t.text("menu"))
    return t.letter("menu_choose", "bracl")


def missing(t: Talk, folder: Path) -> None:
    """The places and record books not found, and the report."""
    at = standing(folder)
    for key, names in (("missing_places", at.unplaced), ("missing_books", at.unfound)):
        if names:
            t.say(key, n=len(names))
            for name in names[:MISSING]:
                t.line(f"  {name}")
            if len(names) > MISSING:
                t.line("  " + t.text("missing_more", n=len(names) - MISSING))
    if not at.unplaced and not at.unfound:
        t.say("nothing_missing")
    if unasked(folder):
        t.say("missing_unasked")
    t.say("report_there", path=_report(folder), address=report.ADDRESS)


def clean(t: Talk, folder: Path) -> bool:
    """What the program made deleted, once confirmed. Whether it was."""
    cfg = config.load(folder / "family.toml")
    if t.ask("ask_clean", n=len(pipeline.cleanable(cfg))).casefold() not in ("c", "y", "yes", "j", "ja"):
        return False
    try:
        t.say("cleaned", n=pipeline.clean(cfg))
        return True
    except (RuntimeError, OSError, SystemExit) as e:
        t.say("not_cleaned", error=e)
        return False


def start(t: Talk, folder: Path | None) -> None:
    t.say("hello")
    folder = folder or known_folder() or ask_folder(t)
    changed = set_up(t, folder)
    LAST.write_text(f"{folder}\n", encoding="utf-8")
    while True:
        built = (folder / "output" / "index.html").exists() and not changed and not stale(folder)
        try:
            if built:
                said = menu(t, folder)
            else:
                promise(t, folder)
                said = t.letter("ask_build", "al") or "b"
        except SystemExit as e:                  # settings edited by hand that don't hold together
            t.say("broken", error=e)
            return
        if said == "l":
            switch(t)
        elif said == "a":
            changed = set_up(t, folder, again=True) or changed
        elif said == "r":
            missing(t, folder)
        elif said != "c" or clean(t, folder):
            break
    if said:                                    # b, or c
        build(t, folder, changed)
    view(t, folder)
    t.say("next_time")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="sg start", description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("data_dir", type=Path, nargs="?", help="the family's folder (default: last time's, else asked for)")
    ap.add_argument("--lang", choices=("sv", "en"), help="Swedish or English (default: the computer's language)")
    a = ap.parse_args(argv)
    t = Talk(a.lang or language())
    try:
        if not a.lang:
            ask_language(t)
        start(t, a.data_dir.expanduser().resolve() if a.data_dir else None)
    except (Stop, EOFError, KeyboardInterrupt):
        done_asking()
        t.say("stopped")


if __name__ == "__main__":
    main(sys.argv[1:])
