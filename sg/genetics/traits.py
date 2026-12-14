"""
Trait painting: at known trait SNPs, which allele each grandparent passed
down, from the siblings' raw kits and the phasing's grandparent segments.

Reads the trait table (traits.tsv beside this module), the raw kits named in
family.toml (through sg.vphase's reader) and phasing_grandparent_segments.csv
(sg.genetics.phasing_labels' output). Writes output/traits.csv and traits.md, worded for readers new to genetics
(plain()): per trait SNP, each tested person's letters and what they
suggest, and the letter on each grandparent's copy, or "not known" where
the data leave it open.

How the alleles are found: each sibling carries one copy from a paternal
grandparent (FF or FM) and one from a maternal one (MF or MM); the painting
says which. Every assignment of alleles to the four grandparents that fits
every sibling's genotype (and the mother's: MF + MM) is kept; a grandparent's
allele is reported where all kept assignments agree. A grandparent whose copy
no sibling carries there stays open. Where the painting names no grandparent,
both are tried.

Sketch: checked on hand-made cases only; the table's rows are unchecked.
"""
import argparse
import itertools
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

import pandas as pd

from sg.vphase import model

TABLE = Path(__file__).with_name("traits.tsv")
GRANDPARENTS = ("FF", "FM", "MF", "MM")
SWEDISH = {"FF": "farfar", "FM": "farmor", "MF": "morfar", "MM": "mormor"}
SIDES = {"F": ("FF", "FM"), "M": ("MF", "MM")}
COMPLEMENT = str.maketrans("ACGT", "TGCA")

Genotype = tuple[str, str]
Labels = Mapping[tuple[str, str], str | None]      # (sibling, F/M) -> grandparent


def load_table(path: Path = TABLE) -> pd.DataFrame:
    return pd.read_csv(path, sep="\t", comment="#", dtype=str)


# --------------------------------------------------------------------------
# Per SNP: strand, painting, deduction
# --------------------------------------------------------------------------
def orient(genotypes: Mapping[str, Genotype], alleles: Genotype
           ) -> tuple[dict[str, Genotype], str]:
    """The genotypes on the table's strand, and a note: '' if they fit as
    read, 'flipped' if they fit once complemented, 'mismatch' otherwise.
    An A/T or C/G SNP reads the same on both strands: taken as read, noted
    'palindromic'."""
    seen = {a for g in genotypes.values() for a in g}
    if seen <= set(alleles):
        palindromic = set(alleles) == {a.translate(COMPLEMENT) for a in alleles}
        return dict(genotypes), "palindromic" if palindromic else ""
    flipped = {k: (g[0].translate(COMPLEMENT), g[1].translate(COMPLEMENT))
               for k, g in genotypes.items()}
    if {a for g in flipped.values() for a in g} <= set(alleles):
        return flipped, "flipped"
    return {}, "mismatch"


def painting_at(segs: pd.DataFrame, chrom: str, pos: int, sibs: Sequence[str]) -> dict[tuple[str, str], str | None]:
    """Which grandparent each sibling's paternal and maternal copy comes
    from at chrom:pos, None where no segment covers it."""
    here = segs[(segs.chrom == chrom) & (segs.start <= pos) & (segs.end >= pos)]
    out: dict[tuple[str, str], str | None] = {(s, p): None for s in sibs for p in SIDES}
    for row in here.itertuples(index=False):
        if (row.subject, row.parent) in out and row.lineage in GRANDPARENTS:
            out[(row.subject, row.parent)] = row.lineage
    return out


def deduce(sib_genotypes: Mapping[str, Genotype], labels: Labels, alleles: Genotype,
           mother: Genotype | None = None) -> dict[str, str | None] | None:
    """Each grandparent's allele where every consistent assignment agrees
    (None where open); None as a whole if no assignment fits."""
    fits = [dict(zip(GRANDPARENTS, a)) for a in itertools.product(alleles, repeat=4)
            if _fits(dict(zip(GRANDPARENTS, a)), sib_genotypes, labels, mother)]
    if not fits:
        return None
    return {g: fits[0][g] if all(f[g] == fits[0][g] for f in fits) else None
            for g in GRANDPARENTS}


def _fits(gp: Mapping[str, str], sib_genotypes: Mapping[str, Genotype], labels: Labels,
          mother: Genotype | None) -> bool:
    if mother is not None and sorted((gp["MF"], gp["MM"])) != sorted(mother):
        return False
    return all(_sib_fits(gp, sib, g, labels) for sib, g in sib_genotypes.items())


def _sib_fits(gp: Mapping[str, str], sib: str, genotype: Genotype, labels: Labels) -> bool:
    fathers = [f] if (f := labels.get((sib, "F"))) else list(SIDES["F"])
    mothers = [m] if (m := labels.get((sib, "M"))) else list(SIDES["M"])
    return any(sorted((gp[f], gp[m])) == sorted(genotype) for f in fathers for m in mothers)


# --------------------------------------------------------------------------
# The table
# --------------------------------------------------------------------------
def kit_genotypes(kits: Mapping[str, Path], rsids: Sequence[str]) -> pd.DataFrame:
    """rsid -> chrom, pos and one 'XY' genotype column per kit (NaN: not on
    the chip or a no-call)."""
    frames = []
    for name, path in kits.items():
        k = model.load_raw(path, name).reindex(list(rsids))
        frames.append(pd.DataFrame({"chrom": k[f"chrom_{name}"], "pos": k[f"pos_{name}"],
                                    name: k[f"a1_{name}"] + k[f"a2_{name}"]}))
    out = frames[0]
    for f in frames[1:]:
        out[f.columns[-1]] = f.iloc[:, -1]
        out["chrom"], out["pos"] = out.chrom.fillna(f.chrom), out.pos.fillna(f.pos)
    return out


def trait_rows(table: pd.DataFrame, geno: pd.DataFrame, segs: pd.DataFrame,
               sibs: Sequence[str], mother: str | None) -> pd.DataFrame:
    rows = []
    for t in table.itertuples(index=False):
        g = geno.loc[t.rsid]
        row = dict(rsid=t.rsid, gene=t.gene, trait=t.trait, effect_allele=t.effect_allele,
                   effect=t.effect, checked=t.checked)
        people = [*sibs, *([mother] if mother else [])]
        called = {p: (g[p][0], g[p][1]) for p in people if isinstance(g.get(p), str)}
        if not called:
            rows.append(row | dict(note="not on the chips"))
            continue
        alleles = (t.effect_allele, t.other_allele)
        oriented, note = orient(called, alleles)
        row |= {p: "".join(oriented[p]) if p in oriented else "" for p in people}
        row["chrom"], row["pos"] = str(g.chrom), int(g.pos)
        if note == "mismatch":
            rows.append(row | dict(note="alleles differ from the table"))
            continue
        labels = painting_at(segs, row["chrom"], row["pos"], sibs)
        found = deduce({s: oriented[s] for s in sibs if s in oriented}, labels, alleles,
                       oriented.get(mother) if mother else None)
        if found is None:
            rows.append(row | dict(note="genotypes and painting disagree"))
            continue
        rows.append(row | {k: v or "" for k, v in found.items()} | dict(note=note))
    cols = ["rsid", "gene", "trait", "chrom", "pos", "effect_allele",
            *sibs, *([mother] if mother else []), *GRANDPARENTS, "effect", "note", "checked"]
    return pd.DataFrame(rows).reindex(columns=cols).astype({"pos": "Int64"})


# --------------------------------------------------------------------------
# Plain language: every value of trait_rows(), worded for the family
# --------------------------------------------------------------------------
NOTES = {
    "": "",
    "flipped": "read on the other DNA strand and turned to match",
    "palindromic": "which DNA strand was read cannot be told from the letters; taken as read",
    "not on the chips": "not measured by these DNA tests",
    "alleles differ from the table": "the test's letters differ from the table's: not used",
    "genotypes and painting disagree": "the letters and the grandparent map disagree here: not used",
}
CHECKED = {"yes": "letters and direction confirmed in public databases",
           "alleles": "letters confirmed; direction from the literature, not confirmed"}


def plain(rows: pd.DataFrame, table: pd.DataFrame, people: Mapping[str, str],
          grandparents: Mapping[str, str]) -> pd.DataFrame:
    """trait_rows() for readers new to genetics: the same values, with plain
    headings, a reading per person and per grandparent. people and
    grandparents: key or code -> display name."""
    t = table.set_index("rsid")
    out = []
    for r in rows.itertuples(index=False):
        row = r._asdict()
        info = t.loc[r.rsid]
        variant = f"{info.effect_allele} ({info.effect})"
        rec = {"Trait": r.trait, "Gene": r.gene, "SNP": r.rsid,
               "Chromosome": r.chrom, "Position": r.pos, "Variant counted": variant}
        for key, name in people.items():
            letters = row.get(key)
            n = letters.count(info.effect_allele) if isinstance(letters, str) and letters else None
            rec[f"{name}: letters"] = letters if n is not None else ""
            rec[f"{name}: copies of the variant"] = n if n is not None else ""
            rec[f"{name}: suggests"] = info[f"if_{n}"] if n is not None else ""
        measured = pd.notna(r.pos)
        for code, name in grandparents.items():
            a = row.get(code)
            rec[f"{name} passed down"] = (_allele_words(a, info) if isinstance(a, str) and a
                                          else "not known" if measured else "")
        rec["Note"] = NOTES.get(r.note if isinstance(r.note, str) else "", r.note)
        rec["How sure the table is"] = CHECKED.get(info.checked, info.checked)
        out.append(rec)
    return pd.DataFrame(out).astype({"Position": "Int64"})


def _allele_words(a: str, info: pd.Series) -> str:
    return f"{a} (the variant)" if a == info.effect_allele else f"{a} (not the variant)"


INTRO = """# Traits in our DNA

What a few well-known spots in our DNA say about visible traits, and which
grandparent passed each letter down.

How to read it: at each spot everyone has two letters, one from each
parent. "Copies of the variant" counts how many of the two are the letter
linked to the trait (0, 1 or 2). "Suggests" is what that usually means; it
is a tendency, not a certainty, and other genes take part. A grandparent's
letter is the one on the copy that grandparent gave our father or mother
(farfar and farmor to our father, morfar and mormor to our mother). "Not
known" means none of us inherited that grandparent's copy at that spot.

Visible traits only, no health traits. The table of traits is in the
project's `sg/genetics/traits.tsv`; the full data is in traits.csv beside
this page.
"""


def markdown(p: pd.DataFrame, people: Iterable[str], grandparents: Iterable[str]) -> str:
    """The plain table as a page: one section per trait SNP."""
    people, grandparents = list(people), list(grandparents)
    parts = [INTRO]
    for r in p.to_dict("records"):
        parts.append(f"\n## {r['Trait'].capitalize()}: {r['Gene']} ({r['SNP']})\n")
        parts.append(f"Counted variant: {r['Variant counted']}.")
        if r["Note"]:
            parts.append(f"Note: {r['Note']}.")
        parts.append(f"How sure the table is: {r['How sure the table is']}.\n")
        if r["Note"] == NOTES["not on the chips"]:
            continue
        parts.append("| Person | Letters | Copies of the variant | Suggests |\n|---|---|---|---|")
        for name in people:
            parts.append(f"| {name} | {r[f'{name}: letters']} | {r[f'{name}: copies of the variant']} "
                         f"| {r[f'{name}: suggests']} |")
        parts.append("\n| Grandparent | Passed down |\n|---|---|")
        for name in grandparents:
            parts.append(f"| {name} | {r[f'{name} passed down']} |")
    return "\n".join(parts) + "\n"


def main() -> None:
    from sg.common import config, outputs
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--table", type=Path, default=TABLE, help="trait table (TSV)")
    args = ap.parse_args()
    cfg = config.load()
    D = cfg["data_dir"]
    kits = {k: D / f for k, f in cfg["raw_kits"]["children"].items()}
    sibs = list(kits)
    mother = "mother" if cfg["raw_kits"].get("mother") else None
    if mother:
        kits[mother] = D / cfg["raw_kits"]["mother"]
    table = load_table(args.table)
    geno = kit_genotypes(kits, table.rsid.tolist())
    segs = outputs.read(D, "phasing_grandparent_segments.csv", dtype={"chrom": str})
    rows = trait_rows(table, geno, segs, sibs, mother)
    people = {k: config.display_name(cfg, k) for k in [*sibs, *([mother] if mother else [])]}
    if mother and people[mother] == mother:
        people[mother] = "Mother"
    names = {**config.GRANDPARENT_DEFAULTS, **cfg.get("grandparents", {})}
    gps = {c: f"{SWEDISH[c]} ({names[c]})" for c in GRANDPARENTS}
    p = plain(rows, table, people, gps)
    path = outputs.write(D, "traits.csv", p)
    page = path.with_suffix(".md")
    page.write_text(markdown(p, people.values(), gps.values()), encoding="utf-8")
    print(rows.drop(columns=["effect", "checked"]).to_string(index=False))
    print(f"\nwrote {path} and {page.name}")


if __name__ == "__main__":
    main()
