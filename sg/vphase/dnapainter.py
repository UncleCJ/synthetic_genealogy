"""Read DNA Painter profile backups into claims (vphase-files(5)).

A backup is "<profile name><Male|Female>" followed by two JSON arrays
(painted segments, then groups) and a free-text description; a segment's
"group" indexes the groups array. A group name starts with a lineage code (a
path up from the profile owner, "MFM Sven Andersson / Inga Jansdotter" =
mother's father's mother's parents); groups without a code ("Cluster 7") are
kept as unplaced match segments.

Each row is one claim ("<subject>'s DNA on chrom:start-end came down the
<lineage> path") with who asserted it, source and confidence. Nothing here
decides whether it is true.
"""
from __future__ import annotations

import json
import math
import os
import re
from collections.abc import Callable, Hashable, Mapping
from pathlib import Path
from typing import Any, TypedDict

import pandas as pd

from .lineage import GRANDPARENTS
from .plot import COLORS

LINEAGE = re.compile(r"^([FM]+)\b")


class Backup(TypedDict):
    """A DNA Painter profile backup as read_backup() reads it."""
    profile: str
    sex: str                            # "Female", "Male" or ""
    segments: list[dict[str, Any]]      # painted segments, as DNA Painter writes them
    groups: list[dict[str, Any]]        # what a segment's "group" indexes
    description: str


def read_backup(path: str | os.PathLike[str]) -> Backup:
    text = Path(path).read_text(encoding="utf-8")
    start = text.index("[{")
    dec = json.JSONDecoder()
    segments, end = dec.raw_decode(text, start)
    groups, end2 = dec.raw_decode(text, end)
    header = text[:start]
    sex = next((s for s in ("Female", "Male") if header.endswith(s)), "")
    return Backup(profile=header[: len(header) - len(sex)], sex=sex,
                  segments=segments, groups=groups,
                  description=text[end2:].strip())


def lineage_of(group: Mapping[str, Any]) -> str:
    m = LINEAGE.match(group.get("name", "").strip())
    if m:
        return m.group(1)
    return {"pat": "F", "mat": "M"}.get(group.get("side"), "")


def claims(path: str | os.PathLike[str], subject: str, asserted_by: str = "DNA Painter (manual)",
           is_close: Callable[[str], bool] | None = None) -> pd.DataFrame:
    """One row per painted segment of the backup at `path`, for the sibling
    key `subject`. Matches for which is_close(name) is true (parents,
    siblings painted as matches) say nothing about lineage; they are kept
    but marked kind="close_family" so callers can drop them."""
    b = read_backup(path)
    rows = []
    for s in b["segments"]:
        g = b["groups"][int(s["group"])]
        name = g.get("name", "").strip()
        code = lineage_of(g)
        side_painter = g.get("side", "")
        side_code = {"F": "pat", "M": "mat"}.get(code[:1], "")
        close = bool(is_close and is_close(s["match"]))
        rows.append(dict(
            assertion_id=f"dnapainter:{Path(path).stem}:{s.get('id')}",
            subject=subject,
            chrom=str(s["chromosome"]).strip(),
            start=int(s["start"]), end=int(s["end"]),
            cM=pd.to_numeric(s.get("cM") or math.nan, errors="coerce"),     # "" or 0: none
            snps=pd.to_numeric(s.get("SNPs") or math.nan, errors="coerce"),
            match=s["match"].strip(),
            # blocks written by backup() are this phasing's own answer: kept,
            # but not a claim that could confirm itself on re-reading
            kind="close_family" if close else "phased" if name.endswith("phased copy")
            else ("lineage" if code else "unplaced"),
            lineage=code,
            ancestral_couple=LINEAGE.sub("", name).strip() if code else "",
            cluster=name,
            # the group's side flag and the code in its name can disagree
            # (e.g. "MMFM ..." flagged "both"); the code wins, the flag is kept
            painter_side=side_painter,
            side_conflict=bool(side_code and side_painter in ("pat", "mat")
                               and side_code != side_painter),
            certainty=pd.to_numeric(s.get("certainty", math.nan), errors="coerce"),
            evidence=s.get("notes", "").strip(),
            asserted_by=asserted_by,
            source=f"{Path(path).name} (profile '{b['profile']}')",
        ))
    return pd.DataFrame(rows)


# -- writing ---------------------------------------------------------------------

def backup(profile: str, blocks: pd.DataFrame, placed: pd.DataFrame | None = None,
           colors: Mapping[str, str] | None = None, sex: str = "", note: str = "vphase") -> str:
    """A DNA Painter profile backup for one sibling, to view (and correct) the
    phasing in DNA Painter: `blocks` (labels.to_segments rows of that sibling)
    as pale groups "FF phased copy"..., `placed` (place.segments rows of that
    sibling, optional) as groups "FF matches"... Group names start with the
    lineage code, so claims() reads the backup back."""
    colors = {**COLORS, **(colors or {})}
    groups: list[dict[str, Any]] = []
    gidx: dict[tuple[str, str], int] = {}
    out: list[dict[str, Any]] = []

    def group(code: str, kind: str) -> int:
        if (code, kind) not in gidx:
            gidx[(code, kind)] = len(groups)
            groups.append(dict(name=f"{code} {'phased copy' if kind == 'block' else 'matches'}",
                               side="pat" if code[0] == "F" else "mat",
                               color=_pale(colors[code]) if kind == "block" else colors[code],
                               notes=f"{note}: {kind}s, lineage relative to the siblings",
                               ancestor=1, order=len(groups), spec=""))
        return gidx[(code, kind)]

    for b in blocks[blocks.lineage.isin(GRANDPARENTS)].to_dict("records"):
        out.append(_painted(b, len(out) + 1, group(b["lineage"], "block"), cM="", SNPs=str(int(b["snps"])),
                            notes=f"{note}: phased block, {b['snps']} SNPs",
                            match=f"Phased {b['lineage']} block", certainty=2))
    if placed is not None:
        for s in placed[placed.grandparent.isin(GRANDPARENTS)].to_dict("records"):
            out.append(_painted(s, len(out) + 1, group(s["grandparent"], "match"), cM=f"{s['cM']:.1f}",
                                SNPs="", notes=f"{note}: {s['side_reason']}; on {s['grandparent']} "
                                               f"({s['purity']:.0%} of it)",
                                match=str(s["match"]), certainty=1))
    return (f"{profile}{sex}" + json.dumps(out, ensure_ascii=False, separators=(",", ":"))
            + json.dumps(groups, ensure_ascii=False, separators=(",", ":"))
            + f"Generated by {note}: phased blocks (pale) and sorted match segments.")


def _painted(seg: Mapping[Hashable, Any], id: int, group: int, **fields: Any) -> dict[str, Any]:
    """A painted segment as DNA Painter writes it: numbers as strings."""
    return dict(chromosome=str(seg["chrom"]), start=str(int(seg["start"])), end=str(int(seg["end"])),
                group=group, id=id, **fields)


def _pale(hex_color: str, mix: float = 0.6) -> str:
    """The colour mixed with white."""
    rgb = [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(c + (255 - c) * mix):02x}" for c in rgb)
