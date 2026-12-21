"""
Read FamilyTreeDNA Family Finder exports: the match list
("<kit>_Family_Finder_Matches_<date>.csv") and the chromosome browser
segments ("<kit>_Chromosome_Browser_Results_<date>.csv").

The segment file names a match only by "First Middle Last" with irregular
spacing; the match list has the parts separately. Both are whitespace-
normalised into `match_key`. Names that occur twice in a match list are
kept but flagged `ambiguous`, since their segments cannot be told apart.

Both readers also take older files where the tables on FTDNA's web pages
were copied into a spreadsheet and saved as CSV, one file per tab: a match
list (or one filtered "in common with" a match) with one "Name" column,
and the chromosome browser's table. For new files use the export: FTDNA's
terms forbid copying its pages (docs/source-terms.md). Which header is which column comes from the
rule pack (rules/formats-ftdna.toml: `ftdna-matches`, `ftdna-segments`),
where the page's headers are synonyms of the export's; `_web_cells` mends
the page's cell formats, so a pasted file comes out like an exported one,
minus what the page does not show (match date, bucket). Pasted names carry a
title ("Mr. "), as some exported names do (in "Full Name", or as the
first name); the key drops it everywhere, so lists and segments join.
FTDNA doesn't quote a name with a comma in it ("Example, Anna"): a row
with more fields than the header gives the extra ones back to the name,
the first column.

Segments come out in the same columns as dnapainter_io assertions
(subject, chrom, start, end, cM, snps, match) plus provenance, so both can
be queried together.
"""
import csv
import io
import re
from pathlib import Path

import pandas as pd

from sg.common import family_filter
from sg.common import identity
from sg.common import rules
from sg.common import textfix

_WS = re.compile(r"\s+")


_key = identity.ftdna_key     # the segment export writes a comma in a name as "-"


_TITLE = re.compile(r"^(mr|mrs|ms|miss|dr)\.\s+", re.I)
# fields (the packs' names) the web page writes with thousands separators
_NUMERIC = ["Shared DNA", "Longest Block", "start", "end", "cM", "snps"]


def _web_cells(df):
    """A pasted web table's cells in the export's formats."""
    df = df.replace({"\u2014": None, "\u2013": None})        # the page's dash for "none"
    for c in _NUMERIC:
        if c in df:
            df[c] = df[c].str.replace(",", "", regex=False).str.strip()
    for c, junk in (("Relationship Range", r"\s*Link on Family Tree\s*"),
                    ("Ancestral Surnames", r"\s*View Details\s*$")):
        if c in df:
            df[c] = df[c].str.replace(junk, "", regex=True).str.strip()
    return df


def read_matches(path, subject):
    m = textfix.fix_frame(pd.read_csv(path, encoding="utf-8-sig", dtype=str))
    m = _web_cells(m.rename(columns=rules.renamer("ftdna-matches")))
    if "First Name" in m:
        parts = m[["First Name", "Middle Name", "Last Name"]].fillna("")
        names = parts["First Name"] + " " + parts["Middle Name"] + " " + parts["Last Name"]
    else:                                     # pasted: one name column
        names = m["Full Name"]
    m["match_key"] = names.map(lambda x: _key(_TITLE.sub("", str(x).strip())))
    for c in ("Match Date", "X-Match", "Matching Bucket", "Linked Relationship"):
        if c not in m:
            m[c] = None
    m["ambiguous"] = m.match_key.duplicated(keep=False)
    m["shared_cM"] = pd.to_numeric(m["Shared DNA"], errors="coerce")
    m["longest_cM"] = pd.to_numeric(m["Longest Block"], errors="coerce")
    m["match_date"] = pd.to_datetime(m["Match Date"], errors="coerce")
    m["x_cM"] = pd.to_numeric(m["X-Match"].astype("string").str.extract(r"([\d.]+)")[0], errors="coerce")
    m["subject"] = subject
    m["source"] = Path(path).name
    return m


ENTRY_COLS = {"Full Name": "match", "Relationship Range": "relationship_range",
              "Suggested Relationship": "suggested_relationship", "Linked Relationship": "linked_relationship",
              "Email": "email", "Ancestral Surnames": "ancestral_surnames", "Y-DNA Haplogroup": "y_haplogroup",
              "mtDNA Haplogroup": "mt_haplogroup", "Notes": "notes", "Matching Bucket": "bucket"}


def entries(m):
    """A match list (read_matches) as match entries (kits.ENTRY fields)."""
    out = m.rename(columns=ENTRY_COLS)
    keep = ["subject", "match_key", "match_date", "shared_cM", "longest_cM", "x_cM", "source"]
    return out[[c for c in keep + list(ENTRY_COLS.values()) if c in out]]


def _table(path):
    """An export as strings: the CSV, or the same columns saved as an xlsx
    (first sheet)."""
    if Path(path).suffix.lower() == ".xlsx":
        from sg.readers.myheritage_io import xlsx_rows
        rows = xlsx_rows(path)
        return pd.DataFrame(rows[1:], columns=rows[0], dtype=str)
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    n = len(rows[0])
    mended = io.StringIO()                 # read_csv as ever, on rows of the header's width
    csv.writer(mended).writerows(
        [",".join(r[:len(r) - n + 1]), *r[len(r) - n + 1:]] if len(r) > n else r for r in rows)
    mended.seek(0)
    return pd.read_csv(mended, dtype=str)


def read_segments(path, subject):
    s = _web_cells(textfix.fix_frame(_table(path)).rename(columns=rules.renamer("ftdna-segments")))
    name = s["match"].map(lambda x: _TITLE.sub("", _WS.sub(" ", str(x)).strip()))
    out = pd.DataFrame(dict(
        subject=subject,
        match=name,
        match_key=name.map(_key),
        chrom=s["chrom"].str.strip(),
        start=pd.to_numeric(s["start"]),
        end=pd.to_numeric(s["end"]),
        cM=pd.to_numeric(s["cM"]),
        snps=pd.to_numeric(s["snps"]),
    ))
    out["source"] = Path(path).name
    return family_filter.drop_exact_duplicates(out, Path(path).name)


def _latest(d, pattern):
    # the data folder's own glob() looks across input/, output/, ... (config.py)
    files = sorted((d if hasattr(d, "layer") else Path(d)).glob(pattern))   # dates sort lexically
    if not files:
        raise FileNotFoundError(f"{d}/{pattern}")
    return files[-1]


def load_kit(data_dir, kit, subject):
    """Newest matches and segments for one kit (the two exports name their
    dates differently: 2026-11-08 vs 20261108), segments joined to match
    metadata."""
    m = read_matches(_latest(data_dir, f"{kit}_Family_Finder_Matches_*.csv"), subject)
    s = read_segments(_latest(data_dir, f"{kit}_Chromosome_Browser_Results_2*.csv"), subject)
    meta = m.drop_duplicates("match_key")[["match_key", "Full Name", "ambiguous",
                                           "shared_cM", "Matching Bucket"]]
    s = s.merge(meta, on="match_key", how="left")
    unjoined = s["Full Name"].isna().sum()
    if unjoined:
        print(f"{kit}: {unjoined} segments whose name is not in the match list")
    return m, s
