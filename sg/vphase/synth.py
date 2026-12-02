"""
Synthetic three-sibling families with the truth kept: raw kits for the
siblings and the mother, one relative per grandparent with their segments,
and which grandparent each sibling carries where. For the demo, the tests
and trying the tool without anyone's DNA.

    fam = family(seed=1)
    files = write(fam, "demo/")     # kits, segments.csv, relatives.csv, truth.csv

Grandparents' haplotypes are random alleles (allele frequency 0.5, no
linkage disequilibrium), crossovers Poisson at 1 cM per Mb, no genotyping
errors: easier than real data, so the demo shows the method working, not
how well it works on real chips.
"""
from __future__ import annotations

import gzip
import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any, TypedDict

import numpy as np
import pandas as pd

from .intervals import runs_of
from .lineage import GRANDPARENTS, Parent
from .model import Ints

# the 22 autosomes at their GRCh37 lengths (Mb): a whole genome, so that
# kinship and crossover counts look like real families
LENGTHS = (249, 243, 198, 191, 181, 171, 159, 146, 141, 136, 135, 134, 115, 107, 103, 90,
           81, 78, 59, 63, 48, 51)
CHROMS = tuple((str(i + 1), mb * 1e6) for i, mb in enumerate(LENGTHS))
SIBS = ("anna", "bo", "cia")
ALLELES = ("AG", "CT", "AC", "GT")
MIN_SEGMENT = 7e6        # vendors list shared segments from about 7 cM


class SynthChrom(TypedDict):
    length: float                       # bp
    pos: Ints                           # SNP positions
    hap: Ints                           # (4, N) alleles 0/1 of F0 F1 M0 M1
    copies: dict[tuple[str, Parent], Ints]  # per (sibling, parent): which copy, 0/1 per SNP
    letters: np.ndarray                 # per SNP, the two alleles' letters ("AG")


class SynthFamily(TypedDict):
    sibs: list[str]
    chroms: dict[str, SynthChrom]
    rng: np.random.Generator            # drawn from again by relatives()


def family(seed: int = 1, chroms: Iterable[tuple[str, float]] = CHROMS, sibs: Iterable[str] = SIBS,
           spacing: int = 20_000) -> SynthFamily:
    """Positions, the four parental haplotypes (F0 F1 M0 M1: father's copies
    from his father and mother, then the mother's), each sibling's copy per
    parent along each chromosome (0: from that parent's father) and the
    alleles' letters."""
    rng = np.random.default_rng(seed)
    fam = SynthFamily(sibs=list(sibs), chroms={}, rng=rng)
    parents: tuple[Parent, ...] = ("F", "M")
    for chrom, length in chroms:
        pos = np.arange(spacing // 2, int(length), spacing)
        copies = {(s, par): _copy_track(rng, pos, length) for s in fam["sibs"] for par in parents}
        fam["chroms"][chrom] = SynthChrom(
            length=length, pos=pos, hap=rng.integers(0, 2, (4, len(pos))), copies=copies,
            letters=np.array(ALLELES)[rng.integers(0, len(ALLELES), len(pos))])
    return fam


def _copy_track(rng: np.random.Generator, pos: Ints, length: float) -> Ints:
    """0/1 per position: which of the parent's two copies, switching at
    Poisson crossovers (1 per 100 Mb)."""
    xs = np.sort(rng.uniform(0, length, rng.poisson(length / 1e8)))
    return (rng.integers(2) + np.searchsorted(xs, pos)) % 2


def genotypes(fam: SynthFamily, who: str) -> dict[str, np.ndarray]:
    """Per chromosome, genotype strings ("AG") of a sibling or "mum"."""
    out = {}
    for chrom, c in fam["chroms"].items():
        hap, idx = c["hap"], np.arange(len(c["pos"]))
        if who == "mum":
            a, b = hap[2], hap[3]
        else:
            a, b = hap[c["copies"][(who, "F")], idx], hap[2 + c["copies"][(who, "M")], idx]
        letters = c["letters"]
        out[chrom] = np.char.add(_letter(letters, a), _letter(letters, b))
    return out


def _letter(letters: np.ndarray, allele: Ints) -> np.ndarray:
    return np.array([pair[a] for pair, a in zip(letters, allele)])


def truth(fam: SynthFamily) -> pd.DataFrame:
    """Runs of which grandparent each sibling carries: sibling, parent,
    chrom, start, end, grandparent (FF, FM, MF or MM)."""
    rows = []
    for chrom, c in fam["chroms"].items():
        pos = c["pos"]
        for (s, par), track in c["copies"].items():
            for a, b in runs_of(track):
                rows.append(dict(sibling=s, parent=par, chrom=chrom, start=int(pos[a]),
                                 end=int(pos[b]), grandparent=par + "FM"[track[a]]))
    return pd.DataFrame(rows)


def relatives(fam: SynthFamily, stretches: int = 40, others: int = 12
              ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """One relative per grandparent, sharing `stretches` random 15-40 Mb
    stretches of that grandparent's DNA, and `others` matches of unstated
    lineage (one to three stretches each, through a random grandparent) for
    the sorting to place. Returns (relatives table, segments table, true
    grandparent per match): each sibling shares the parts where they carry
    that grandparent (pieces under 7 Mb are not listed), the mother all of
    hers."""
    rng = fam["rng"]
    rels: list[dict[str, str]] = []
    segs: list[dict[str, Any]] = []
    truth: list[dict[str, str]] = []
    for gp in GRANDPARENTS:
        name = f"relative_{gp.lower()}"
        rels.append(dict(match=name, lineage=gp, note=f"synthetic, through {gp}"))
        truth.append(dict(match=name, grandparent=gp))
        segs += _stretches(fam, gp, name, stretches)
    for i in range(others):
        gp, name = GRANDPARENTS[rng.integers(4)], f"match_{i + 1:02d}"
        truth.append(dict(match=name, grandparent=gp))
        segs += _stretches(fam, gp, name, int(rng.integers(1, 4)))
    return pd.DataFrame(rels), pd.DataFrame(segs), pd.DataFrame(truth)


def _stretches(fam: SynthFamily, gp: str, name: str, n: int) -> list[dict[str, Any]]:
    rng, chroms = fam["rng"], list(fam["chroms"])
    rows: list[dict[str, Any]] = []
    for _ in range(n):
        chrom = chroms[rng.integers(len(chroms))]
        width = rng.uniform(15e6, 40e6)
        start = rng.uniform(0, fam["chroms"][chrom]["length"] - width)
        rows += _shared(fam, chrom, gp, name, start, start + width)
    return rows


def _shared(fam: SynthFamily, chrom: str, gp: str, name: str, start: float, end: float
            ) -> list[dict[str, Any]]:
    c = fam["chroms"][chrom]
    pos = c["pos"]
    rows: list[dict[str, Any]] = []
    if gp[0] == "M":
        rows.append(dict(subject="mum", match=name, chrom=chrom, start=int(start), end=int(end),
                         cM=round((end - start) / 1e6, 1)))
    inside = (pos >= start) & (pos <= end)
    for s in fam["sibs"]:
        par: Parent = "F" if gp[0] == "F" else "M"
        carries = inside & (c["copies"][(s, par)] == "FM".index(gp[1]))
        for a, b in runs_of(carries):
            if carries[a] and pos[b] - pos[a] >= MIN_SEGMENT:
                rows.append(dict(subject=s, match=name, chrom=chrom, start=int(pos[a]),
                                 end=int(pos[b]), cM=round((pos[b] - pos[a]) / 1e6, 1)))
    return rows


def write(fam: SynthFamily, folder: str | os.PathLike[str]) -> dict[str, Path]:
    """Kits as FTDNA-style CSVs (gzipped), segments.csv, relatives.csv,
    truth.csv, truth_matches.csv, and the family as tree.ged with links.csv
    (relatives to tree persons) in `folder`. Returns {name: path}."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    files = {}
    for who in fam["sibs"] + ["mum"]:
        files[who] = _write_kit(fam, who, folder / f"{who}.csv.gz")
    rel, segs, matches = relatives(fam)
    links = pd.DataFrame(dict(match=rel.match, person=[f"@R{i}@" for i in range(len(rel))]))
    files["tree"] = folder / "tree.ged"
    files["tree"].write_text(gedcom_text(fam, rel.match))
    for name, df in (("relatives", rel), ("segments", segs), ("truth", truth(fam)),
                     ("truth_matches", matches), ("links", links)):
        files[name] = folder / f"{name}.csv"
        df.to_csv(files[name], index=False)
    return files


def _write_kit(fam: SynthFamily, who: str, path: Path) -> Path:
    with gzip.open(path, "wt") as f:
        f.write("RSID,CHROMOSOME,POSITION,RESULT\n")
        for chrom, g in genotypes(fam, who).items():
            for i, (p, gt) in enumerate(zip(fam["chroms"][chrom]["pos"], g)):
                f.write(f"rs{chrom}_{i},{chrom},{p},{gt}\n")
    return path


def gedcom_text(fam: SynthFamily, relative_names: Iterable[str]) -> str:
    """The family as GEDCOM: siblings @S1@.., parents, grandparents (@FF@..)
    and each relative (@R0@.., in GRANDPARENTS order) as that grandparent's
    child by a second partner, so a half-uncle or half-aunt through them."""
    out = ["0 HEAD", "1 GEDC", "2 VERS 5.5.1", "1 CHAR UTF-8"]

    def indi(i: str, name: str, sex: str, famc: str | None = None) -> None:
        out.extend([f"0 {i} INDI", f"1 NAME {name}", f"1 SEX {sex}"] + ([f"1 FAMC {famc}"] if famc else []))

    def fam_(f: str, h: str, w: str) -> None:
        out.extend([f"0 {f} FAM", f"1 HUSB {h}", f"1 WIFE {w}"])

    for k, s in enumerate(fam["sibs"]):
        indi(f"@S{k + 1}@", s.title(), "U", "@FAM@")
    indi("@F@", "Father", "M", "@FAMF@")
    indi("@M@", "Mother", "F", "@FAMM@")
    fam_("@FAM@", "@F@", "@M@")
    fam_("@FAMF@", "@FF@", "@FM@")
    fam_("@FAMM@", "@MF@", "@MM@")
    for k, (gp, name) in enumerate(zip(GRANDPARENTS, relative_names)):
        male = gp[1] == "F"
        indi(f"@{gp}@", f"Grand{'father' if male else 'mother'} {gp}", "M" if male else "F")
        indi(f"@P{gp}@", f"Second partner of {gp}", "F" if male else "M")
        fam_(f"@FR{gp}@", *((f"@{gp}@", f"@P{gp}@") if male else (f"@P{gp}@", f"@{gp}@")))
        indi(f"@R{k}@", name.replace("_", " ").title(), "U", f"@FR{gp}@")
    return "\n".join(out + ["0 TRLR"]) + "\n"
