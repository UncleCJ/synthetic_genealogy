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
import json
import re
from pathlib import Path

import pandas as pd

LINEAGE = re.compile(r"^([FM]+)\b")



def read_backup(path):
    text = Path(path).read_text(encoding="utf-8")
    start = text.index("[{")
    dec = json.JSONDecoder()
    segments, end = dec.raw_decode(text, start)
    groups, end2 = dec.raw_decode(text, end)
    header = text[:start]
    sex = next((s for s in ("Female", "Male") if header.endswith(s)), "")
    return dict(profile=header[: len(header) - len(sex)], sex=sex,
                segments=segments, groups=groups,
                description=text[end2:].strip())


def lineage_of(group):
    m = LINEAGE.match(group.get("name", "").strip())
    if m:
        return m.group(1)
    return {"pat": "F", "mat": "M"}.get(group.get("side"), "")


def claims(path, subject, asserted_by="DNA Painter (manual)", is_close=None):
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
            cM=pd.to_numeric(s.get("cM") or None, errors="coerce"),
            snps=pd.to_numeric(s.get("SNPs") or None, errors="coerce"),
            match=s["match"].strip(),
            kind="close_family" if close else ("lineage" if code else "unplaced"),
            lineage=code,
            ancestral_couple=LINEAGE.sub("", name).strip() if code else "",
            cluster=name,
            # the group's side flag and the code in its name can disagree
            # (e.g. "MMFM ..." flagged "both"); the code wins, the flag is kept
            painter_side=side_painter,
            side_conflict=bool(side_code and side_painter in ("pat", "mat")
                               and side_code != side_painter),
            certainty=pd.to_numeric(s.get("certainty"), errors="coerce"),
            evidence=s.get("notes", "").strip(),
            asserted_by=asserted_by,
            source=f"{Path(path).name} (profile '{b['profile']}')",
        ))
    return pd.DataFrame(rows)
