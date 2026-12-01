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
import gzip
from pathlib import Path

import numpy as np
import pandas as pd

from .lineage import GRANDPARENTS

# the 22 autosomes at their GRCh37 lengths (Mb): a whole genome, so that
# kinship and crossover counts look like real families
LENGTHS = (249, 243, 198, 191, 181, 171, 159, 146, 141, 136, 135, 134, 115, 107, 103, 90,
           81, 78, 59, 63, 48, 51)
CHROMS = tuple((str(i + 1), mb * 1e6) for i, mb in enumerate(LENGTHS))
SIBS = ("anna", "bo", "cia")
ALLELES = ("AG", "CT", "AC", "GT")
MIN_SEGMENT = 7e6        # vendors list shared segments from about 7 cM


def family(seed=1, chroms=CHROMS, sibs=SIBS, spacing=20_000):
    """Positions, the four parental haplotypes (F0 F1 M0 M1: father's copies
    from his father and mother, then the mother's), each sibling's copy per
    parent along each chromosome (0: from that parent's father) and the
    alleles' letters."""
    rng = np.random.default_rng(seed)
    fam = dict(sibs=list(sibs), chroms={}, rng=rng)
    for chrom, length in chroms:
        pos = np.arange(spacing // 2, int(length), spacing)
        copies = {(s, par): _copy_track(rng, pos, length) for s in sibs for par in "FM"}
        fam["chroms"][chrom] = dict(
            length=length, pos=pos, hap=rng.integers(0, 2, (4, len(pos))), copies=copies,
            letters=np.array(ALLELES)[rng.integers(0, len(ALLELES), len(pos))])
    return fam


def _copy_track(rng, pos, length):
    """0/1 per position: which of the parent's two copies, switching at
    Poisson crossovers (1 per 100 Mb)."""
    xs = np.sort(rng.uniform(0, length, rng.poisson(length / 1e8)))
    return (rng.integers(2) + np.searchsorted(xs, pos)) % 2


def genotypes(fam, who):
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


def _letter(letters, allele):
    return np.array([pair[a] for pair, a in zip(letters, allele)])


def truth(fam):
    """Runs of which grandparent each sibling carries: sibling, parent,
    chrom, start, end, grandparent (FF, FM, MF or MM)."""
    rows = []
    for chrom, c in fam["chroms"].items():
        pos = c["pos"]
        for (s, par), track in c["copies"].items():
            for a, b in _runs(track):
                rows.append(dict(sibling=s, parent=par, chrom=chrom, start=int(pos[a]),
                                 end=int(pos[b]), grandparent=par + "FM"[track[a]]))
    return pd.DataFrame(rows)


def _runs(track):
    starts = np.flatnonzero(np.r_[True, track[1:] != track[:-1]])
    ends = np.r_[starts[1:], len(track)] - 1
    return zip(starts, ends)


def relatives(fam, stretches=40, others=12):
    """One relative per grandparent, sharing `stretches` random 15-40 Mb
    stretches of that grandparent's DNA, and `others` matches of unstated
    lineage (one to three stretches each, through a random grandparent) for
    the sorting to place. Returns (relatives table, segments table, true
    grandparent per match): each sibling shares the parts where they carry
    that grandparent (pieces under 7 Mb are not listed), the mother all of
    hers."""
    rng = fam["rng"]
    rels, segs, truth = [], [], []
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


def _stretches(fam, gp, name, n):
    rng, chroms, rows = fam["rng"], list(fam["chroms"]), []
    for _ in range(n):
        chrom = chroms[rng.integers(len(chroms))]
        width = rng.uniform(15e6, 40e6)
        start = rng.uniform(0, fam["chroms"][chrom]["length"] - width)
        rows += _shared(fam, chrom, gp, name, start, start + width)
    return rows


def _shared(fam, chrom, gp, name, start, end):
    c = fam["chroms"][chrom]
    pos, rows = c["pos"], []
    if gp[0] == "M":
        rows.append(dict(subject="mum", match=name, chrom=chrom, start=int(start), end=int(end),
                         cM=round((end - start) / 1e6, 1)))
    inside = (pos >= start) & (pos <= end)
    for s in fam["sibs"]:
        carries = inside & (c["copies"][(s, gp[0])] == "FM".index(gp[1]))
        for a, b in _runs(carries):
            if carries[a] and pos[b] - pos[a] >= MIN_SEGMENT:
                rows.append(dict(subject=s, match=name, chrom=chrom, start=int(pos[a]),
                                 end=int(pos[b]), cM=round((pos[b] - pos[a]) / 1e6, 1)))
    return rows


def write(fam, folder):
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


def _write_kit(fam, who, path):
    with gzip.open(path, "wt") as f:
        f.write("RSID,CHROMOSOME,POSITION,RESULT\n")
        for chrom, g in genotypes(fam, who).items():
            for i, (p, gt) in enumerate(zip(fam["chroms"][chrom]["pos"], g)):
                f.write(f"rs{chrom}_{i},{chrom},{p},{gt}\n")
    return path


def gedcom_text(fam, relative_names):
    """The family as GEDCOM: siblings @S1@.., parents, grandparents (@FF@..)
    and each relative (@R0@.., in GRANDPARENTS order) as that grandparent's
    child by a second partner, so a half-uncle or half-aunt through them."""
    out = ["0 HEAD", "1 GEDC", "2 VERS 5.5.1", "1 CHAR UTF-8"]
    indi = lambda i, name, sex, famc=None: out.extend(            # noqa: E731
        [f"0 {i} INDI", f"1 NAME {name}", f"1 SEX {sex}"] + ([f"1 FAMC {famc}"] if famc else []))
    fam_ = lambda f, h, w: out.extend([f"0 {f} FAM", f"1 HUSB {h}", f"1 WIFE {w}"])  # noqa: E731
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
