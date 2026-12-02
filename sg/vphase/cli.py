"""
vphase(1): phase three full siblings from their raw DNA files.

    python3 -m sg.vphase demo [--out DIR] [--seed N] [--no-mother]
    python3 -m sg.vphase synth DIR [--seed N]
    python3 -m sg.vphase check KIT KIT KIT [--mother KIT] [--names A,B,C]
    python3 -m sg.vphase segments NAME=FILE ... [--out CSV]
    python3 -m sg.vphase relatives --gedcom FILE --proband ID --links CSV [--out CSV]
    python3 -m sg.vphase run KIT KIT KIT [--mother KIT] [--names A,B,C]
                         [--segments CSV --relatives CSV] [--dnapainter NAME=FILE ...]
                         [--map FILE_OR_DIR] [--holdout] [--gedmatch A,B,IBD_HTML,FIR_HTML ...]
                         [--out DIR] [--force]

Standalone: `vphase ...` or `python3 -m vphase ...`. Files: vphase-files(5).
"""
from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NotRequired, TypedDict

import numpy as np
import pandas as pd

from . import (anchors, check, dnapainter, gedcom, labels, model, place, plot, readers, report,
               synth, validate)
from .intervals import GeneticMap, overlap
from .model import Results

README = """\
vphase output
  report.html               start here: the painting, the claims, the matches
  grandparent_segments.csv  which grandparent each sibling carries, per parent (F/M)
  painting.png              the same as a picture
  matches.csv               each match: cM per grandparent, and the one it came through
  placed_segments.csv       each sibling's segments with side and grandparent
  dnapainter_<name>.txt     a DNA Painter profile backup per sibling (Import > backup)
  crossovers.csv            where each sibling's DNA switches grandparent
  copy_labels.csv           the raw copy labels before any relative names them
  claims.csv, verdicts.csv  the relatives' claims, and whether the rest agree
  holdout.csv               with --holdout: each relative against the others alone
Columns: vphase-files(5).
"""

# the tables write_outputs() writes as <name>.csv
TABLES = ("grandparent_segments", "verdicts", "claims", "copy_labels", "crossovers",
          "placed_segments", "matches")


class Outputs(TypedDict):
    """What write_outputs() wrote (the tables also as <name>.csv in `out`)."""
    out: Path
    paint: pd.DataFrame                 # labels.label()'s per-SNP painting
    stats: pd.DataFrame
    grandparent_segments: pd.DataFrame
    verdicts: pd.DataFrame
    claims: pd.DataFrame
    copy_labels: pd.DataFrame
    crossovers: pd.DataFrame
    placed_segments: NotRequired[pd.DataFrame]     # with segments.csv
    matches: NotRequired[pd.DataFrame]


def main(argv: Sequence[str] | None = None) -> int:
    a = parser().parse_args(argv)
    return a.func(a)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="vphase", description=(__doc__ or "").split("\n\n")[0].strip())
    sub = p.add_subparsers(required=True)
    d = sub.add_parser("demo", help="a synthetic family, phased and checked against the truth")
    d.add_argument("--out", default="vphase-demo")
    d.add_argument("--seed", type=int, default=1)
    d.add_argument("--no-mother", action="store_true", help="phase without the mother's kit")
    d.set_defaults(func=demo)
    s = sub.add_parser("synth", help="write a synthetic family: kits, segments, relatives, truth")
    s.add_argument("out")
    s.add_argument("--seed", type=int, default=1)
    s.set_defaults(func=lambda a: print_files(synth.write(synth.family(a.seed), a.out)))
    for name, func in (("check", run_check), ("run", run)):
        c = sub.add_parser(name, help="check the kits' relationships" if name == "check"
                           else "check, phase and name the grandparents")
        c.add_argument("kits", nargs=3, metavar="KIT")
        c.add_argument("--mother", help="the mother's raw kit (optional)")
        c.add_argument("--names", help="sibling names, comma-separated (default: file names)")
        c.set_defaults(func=func)
    _run_options(sub.choices["run"])
    _converters(sub)
    return p


def _run_options(r: argparse.ArgumentParser) -> None:
    r.add_argument("--segments", help="segments.csv: who matches whom where")
    r.add_argument("--relatives", help="relatives.csv: matches of known lineage")
    r.add_argument("--dnapainter", action="append", default=[], metavar="NAME=FILE",
                   help="a sibling's DNA Painter backup, as more claims")
    r.add_argument("--map", metavar="FILE_OR_DIR",
                   help="genetic map, e.g. HapMap II GRCh37 (default: flat 1 cM per Mb)")
    r.add_argument("--holdout", action="store_true",
                   help="judge each relative against the others alone (one pass per relative)")
    r.add_argument("--gedmatch", action="append", default=[], metavar="A,B,IBD,FIR",
                   help="GEDmatch one-to-one pages of siblings A and B (default and FIR-only)")
    r.add_argument("--out", default="vphase-out")
    r.add_argument("--force", action="store_true", help="run even if the check finds problems")


def _converters(sub: argparse._SubParsersAction) -> None:
    """The commands that make vphase's input files from other formats."""
    g = sub.add_parser("segments", help="vendors' segment exports -> segments.csv")
    g.add_argument("files", nargs="+", metavar="NAME=FILE",
                   help="a tester's chromosome-browser export (FTDNA, MyHeritage)")
    g.add_argument("--out", default="segments.csv")
    g.set_defaults(func=to_segments)
    t = sub.add_parser("relatives", help="a GEDCOM tree and linked matches -> relatives.csv")
    t.add_argument("--gedcom", required=True)
    t.add_argument("--proband", required=True, help="one sibling's id in the tree (@I1@)")
    t.add_argument("--links", required=True, help="CSV with match, person (the tree id)")
    t.add_argument("--out", default="relatives.csv")
    t.set_defaults(func=to_relatives)


def to_segments(a: argparse.Namespace) -> int:
    parts = []
    for spec in a.files:
        name, _, path = spec.partition("=")
        parts.append(readers.read_segments(path, name))
        print(f"{name}: {len(parts[-1])} segments from {path}")
    pd.concat(parts, ignore_index=True).to_csv(a.out, index=False)
    print(f"-> {a.out}")
    return 0


def to_relatives(a: argparse.Namespace) -> int:
    rel = gedcom.relatives(gedcom.read(a.gedcom), a.proband, pd.read_csv(a.links, dtype=str))
    rel.to_csv(a.out, index=False)
    usable = rel.lineage.str.len() >= 2
    print(f"{usable.sum()} of {len(rel)} linked matches name a grandparent -> {a.out}")
    for match, lineage, note in rel[~usable][["match", "lineage", "note"]].itertuples(index=False):
        print(f"  {match}: {lineage or 'no common ancestor'} ({note})")
    return 0


def sibling_files(a: argparse.Namespace) -> dict[str, str]:
    names = a.names.split(",") if a.names else [Path(k).name.split(".")[0] for k in a.kits]
    if len(set(names)) != 3:
        raise SystemExit("three different sibling names needed (--names A,B,C)")
    return dict(zip(names, a.kits))


def run_check(a: argparse.Namespace) -> int:
    problems, notes = check.check(sibling_files(a), a.mother)
    print("\n".join(notes))
    for p in problems:
        print(f"PROBLEM: {p}")
    return 1 if problems else 0


def run(a: argparse.Namespace) -> int:
    sibs = sibling_files(a)
    kits = {k: model.load_raw(v, k) for k, v in sibs.items()}
    mum = model.load_raw(a.mother, "mum") if a.mother else None
    problems, notes = check.check(kits, mum)
    print("\n".join(notes))
    for p in problems:
        print(f"PROBLEM: {p}")
    if problems and not a.force:
        raise SystemExit("stopped: the kits do not look like three full siblings"
                         + (" and their mother" if mum is not None else "") + " (--force runs anyway)")
    gm = genetic_map(a.map)
    results = model.run(kits, genetic_map=gm, parent=mum)
    segs = read_segments(a)
    claims = gather_claims(a, list(sibs), segs)
    out = write_outputs(Path(a.out), results, list(sibs), mum, claims, segs)
    lines = summary(results, out, gm) + checks(a, results, list(sibs), mum, claims, out["out"])
    print("\n".join(lines))
    write_report(out, results, list(sibs), [*problems, *notes, *lines])
    print(f"-> {out['out'] / 'report.html'}  (README.txt lists the other files)")
    return 0


def read_segments(a: argparse.Namespace) -> pd.DataFrame | None:
    if not a.segments:
        return None
    return pd.read_csv(a.segments, dtype={"chrom": str, "subject": str, "match": str})


def gather_claims(a: argparse.Namespace, sibs: Sequence[str], segs: pd.DataFrame | None) -> pd.DataFrame:
    parts = []
    if segs is not None and a.relatives:
        parts.append(anchors.from_relatives(segs, pd.read_csv(a.relatives), sibs, parent="mum"))
    for spec in a.dnapainter:
        name, _, path = spec.partition("=")
        parts.append(dnapainter.claims(path, name))
    claims = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(
        columns=["assertion_id", "kind", "subject", "chrom", "start", "end", "match", "lineage"])
    if not len(claims):
        print("no relatives given (--segments and --relatives, or --dnapainter): the "
              "grandparents stay unnamed")
    return claims


def write_outputs(out: Path, results: Results, sibs: Sequence[str], mum: pd.DataFrame | None,
                  claims: pd.DataFrame, match_segs: pd.DataFrame | None = None) -> Outputs:
    out.mkdir(parents=True, exist_ok=True)
    paint, verdicts, stats = labels.label(results, sibs, mum, claims)
    segs = labels.to_segments(paint)
    placed = place.segments(match_segs, segs, sibs) if match_segs is not None else None
    o = Outputs(out=out, paint=paint, stats=stats, grandparent_segments=segs, verdicts=verdicts,
                claims=claims, copy_labels=labels.copy_label_runs(results, sibs, mum, claims),
                crossovers=pd.concat([r["crossovers"].assign(chrom=c) for c, r in results.items()]))
    if placed is not None:
        o["placed_segments"], o["matches"] = placed, place.matches(placed)
    for name in TABLES:
        if name in o:
            o[name].to_csv(out / f"{name}.csv", index=False)
    for s in sibs:
        mine = placed[placed.subject == s] if placed is not None else None
        (out / f"dnapainter_{s}.txt").write_text(dnapainter.backup(s, segs[segs.subject == s], mine))
    plot.plot(segs, sibs, out / "painting.png")
    (out / "README.txt").write_text(README)
    return o


def genetic_map(path: str | None) -> GeneticMap:
    if not path:
        print("no --map: positions in cM at a flat 1 cM per Mb (coarser crossovers)")
        return GeneticMap.flat()
    gm = GeneticMap.read(path)
    print(f"genetic map: {gm}")
    return gm


def summary(results: Results, out: Outputs, gm: GeneticMap) -> list[str]:
    n = sum(len(r["crossovers"]) for r in results.values())
    span = sum(float(gm.length(c, r["pos"][0], r["pos"][-1])) for c, r in results.items() if gm.has(c))
    lines = [f"crossovers: {n} (expected about {6 * span / 100:.0f} for three children "
             f"over these {len(results)} chromosomes, map {gm.name})"]
    v = out["verdicts"]
    if len(v):
        lines.append("claims: " + ", ".join(f"{k} {n}" for k, n in v.verdict.value_counts().items()))
    if "side_from_claims" in out["stats"]:
        won = out["stats"].side_from_claims
        lines.append(f"sides from the claims (no mother's kit): {(won >= 0.75).sum()} of {len(won)} "
                     f"chromosomes clear (75% of the vote or more), {won.isna().sum()} without claims")
    lines.append(f"named: {out['paint'].grandparent.ne('').mean():.0%} of the siblings' DNA")
    m = out.get("matches")
    if m is not None:
        lines.append(f"matches: {(m.grandparent != '').sum()} of {len(m)} sorted to a grandparent")
    return lines


def checks(a: argparse.Namespace, results: Results, sibs: Sequence[str], mum: pd.DataFrame | None,
           claims: pd.DataFrame, out: Path) -> list[str]:
    """Optional validation: --holdout, --gedmatch. Returns summary lines."""
    lines = []
    if a.holdout and len(claims):
        h = validate.holdout(results, sibs, mum, claims)
        h.to_csv(out / "holdout.csv", index=False)
        n = h[h.snps_named > 0]
        if len(n):
            lines.append(f"held out, each relative against the others: {(n.agrees >= 0.9).sum()} of "
                         f"{len(n)} agree on 90% or more; {(n.agrees < 0.5).sum()} mostly disagree")
    for spec in a.gedmatch:
        x, y, ibd, fir = spec.split(",")
        conf = validate.gedmatch_agreement(results, sibs, [validate.Comparison(
            a=x, b=y, ibd=readers.read_one_to_one(ibd), fir=readers.read_one_to_one(fir))])[(x, y)]
        lines.append(f"GEDmatch one-to-one {x}-{y}: {np.trace(conf) / conf.sum():.1%} of the bp agree")
    return lines


def write_report(out: Outputs, results: Results, sibs: Sequence[str], notes: Sequence[str]) -> None:
    (out["out"] / "report.html").write_text(report.page(
        results, sibs, out["grandparent_segments"], out["verdicts"], out.get("matches"), notes))


def demo(a: argparse.Namespace) -> int:
    out = Path(a.out)
    print(f"writing a synthetic family (seed {a.seed}) to {out}/family/")
    fam = synth.family(a.seed)
    f = synth.write(fam, out / "family")
    rel = out / "family" / "relatives_from_tree.csv"
    print("relatives from the family tree:")
    main(["relatives", "--gedcom", str(f["tree"]), "--proband", "@S1@", "--links", str(f["links"]),
          "--out", str(rel)])
    mother, segments = ["--mother", str(f["mum"])], f["segments"]
    if a.no_mother:                     # as if she had never tested: no kit, no match list
        mother, segments = [], out / "family" / "segments_without_mother.csv"
        seg = pd.read_csv(f["segments"])
        seg[seg.subject != "mum"].to_csv(segments, index=False)
    run(parser().parse_args(["run", *[str(f[s]) for s in fam["sibs"]], *mother,
                             "--names", ",".join(fam["sibs"]), "--segments", str(segments),
                             "--relatives", str(rel), "--holdout", "--out", str(out)]))
    print(f"against the simulated truth: {agreement(out, synth.truth(fam)):.1%} of the named DNA "
          f"has the right grandparent; {sorted_right(out, f['truth_matches'])}")
    return 0


def sorted_right(out: Path, truth_file: Path) -> str:
    m = pd.read_csv(out / "matches.csv").merge(pd.read_csv(truth_file), on="match",
                                                suffixes=("", "_true"))
    m = m[m.match.str.startswith("match_")]                 # the ones not given as relatives
    done = m[m.grandparent.notna()]
    return (f"{len(done)} of {len(m)} unnamed matches sorted, "
            f"{(done.grandparent == done.grandparent_true).sum()} to the right grandparent")


def agreement(out: Path, truth: pd.DataFrame) -> float:
    """Share of named SNP tracks whose grandparent is the true one."""
    paint = pd.read_csv(out / "grandparent_segments.csv", dtype={"chrom": str})
    ok = tot = 0
    for t in paint[paint.lineage != "?"].to_dict("records"):
        tt = truth[(truth.chrom == t["chrom"]) & (truth.sibling == t["subject"]) & (truth.parent == t["parent"])]
        cover = overlap(tt.start.to_numpy(), tt.end.to_numpy(), t["start"], t["end"])
        ok += cover[(tt.grandparent == t["lineage"]).to_numpy()].sum()
        tot += cover.sum()
    return ok / tot if tot else float("nan")


def print_files(files: Mapping[str, Path]) -> int:
    for name, path in files.items():
        print(f"{name:10} {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
