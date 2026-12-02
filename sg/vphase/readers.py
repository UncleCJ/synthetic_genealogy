"""
Vendors' segment lists as segments.csv rows (vphase-files(5)): subject,
match, chrom, start, end, cM, snps.

    segs = read_segments("anna_Chromosome_Browser_Results.csv", "anna")
    segs = one_to_one("GEDmatch anna-bo.html", "anna", "bo")

Validated against the project's own readers on one family: FTDNA chromosome
browser exports and MyHeritage shared-segment CSVs (Swedish UI). From
documentation only: MyHeritage's English column names. The project's
readers (sg.readers.ftdna_io, myheritage_io) also handle pasted web tables,
damaged characters (å/ä/ö), match keys and duplicates; these only read
columns, names as written.
"""
from __future__ import annotations

import html
import os
import re
from pathlib import Path

import pandas as pd

COLS: dict[str, str] = {   # vendor column -> ours; FTDNA, then MyHeritage (English, Swedish)
    "Match Name": "match", "Chromosome": "chrom", "Start Location": "start",
    "End Location": "end", "Centimorgans": "cM", "Centimorgans(cM)": "cM",
    "Matching SNPs": "snps",
    "Match name": "match", "SNPs": "snps",
    "Matchnamn": "match", "Namn på matchning": "match", "Kromosom": "chrom",
    "Starta plats": "start", "Startplats": "start", "Avsluta plats": "end",
    "Centimorgan": "cM", "Snp's": "snps",
}
TRIANGULATED = "All selected DNA Matches"      # MyHeritage one-to-many: not a person
_TITLE = re.compile(r"^(mr|mrs|ms|miss|dr)\.\s+", re.I)


def name(x: object) -> str:
    """A match name with spacing collapsed and a title ("Mr. ") dropped:
    the vendors space and title names differently between their files."""
    return _TITLE.sub("", re.sub(r"\s+", " ", str(x)).strip())


def read_segments(path: str | os.PathLike[str], subject: str) -> pd.DataFrame:
    """A chromosome-browser export (FTDNA, MyHeritage) for the tester
    `subject`: one row per segment, X kept (the phasing skips it)."""
    s = pd.read_csv(path, encoding="utf-8-sig", dtype=str).drop_duplicates()   # as received
    s = s.rename(columns={c: COLS[c.strip()] for c in s.columns if c.strip() in COLS})
    missing = {"match", "chrom", "start", "end", "cM"} - set(s.columns)
    if missing:
        raise ValueError(f"{path}: no column for {', '.join(sorted(missing))} "
                         f"(columns: {', '.join(s.columns)})")

    def num(c: str) -> pd.Series:
        return pd.to_numeric(s[c].str.replace(",", "", regex=False), errors="coerce")

    out = pd.DataFrame(dict(subject=subject, match=s["match"].map(name), chrom=s.chrom.str.strip(),
                            start=num("start"), end=num("end"), cM=num("cM"),
                            snps=num("snps") if "snps" in s else pd.NA))
    out = out[out.start.notna() & (out.match != TRIANGULATED)]     # repeated headers; groups
    return out.astype({"start": int, "end": int}).reset_index(drop=True)


ROW = re.compile(r"\b(\d{1,2}|X)\s+([\d,]+)\s+([\d,]+)\s+([\d.]+)\s+([\d,]+)\b")


def read_one_to_one(path: str | os.PathLike[str]) -> pd.DataFrame:
    """A saved GEDmatch one-to-one comparison page: its segment rows
    ("chr start end cM SNPs", GRCh37) as chrom, start, end, cM, snps."""
    t = html.unescape(re.sub(r"<[^>]+>", " ", Path(path).read_text(encoding="utf-8", errors="replace")))
    return pd.DataFrame([(c, int(s.replace(",", "")), int(e.replace(",", "")), float(cm),
                          int(n.replace(",", ""))) for c, s, e, cm, n in ROW.findall(t)],
                        columns=["chrom", "start", "end", "cM", "snps"])


def one_to_one(path: str | os.PathLike[str], subject: str, match: str) -> pd.DataFrame:
    """A GEDmatch one-to-one page as segments.csv rows of `subject` with `match`."""
    return read_one_to_one(path).assign(subject=subject, match=match)[
        ["subject", "match", "chrom", "start", "end", "cM", "snps"]]
