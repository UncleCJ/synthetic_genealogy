"""
vphase(1): phase three full siblings from their raw DNA files.

    python3 -m sg.vphase demo [--out DIR] [--seed N]
    python3 -m sg.vphase synth DIR [--seed N]
    python3 -m sg.vphase check KIT KIT KIT [--mother KIT] [--names A,B,C]
    python3 -m sg.vphase run KIT KIT KIT --mother KIT [--names A,B,C]
                         [--segments CSV --relatives CSV] [--dnapainter NAME=FILE ...]
                         [--out DIR] [--force]

Files: vphase-files(5). Positions use a flat map of 1 cM per Mb here (the
project passes a HapMap map to model.run).
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import anchors, check, dnapainter, labels, model, plot, synth

README = """\
vphase output
  grandparent_segments.csv  which grandparent each sibling carries, per parent (F/M)
  painting.png              the same as a picture
  crossovers.csv            where each sibling's DNA switches grandparent
  copy_labels.csv           the raw copy labels before any relative names them
  claims.csv, verdicts.csv  the relatives' claims, and whether the rest agree
Columns: vphase-files(5).
"""


def main(argv=None):
    a = parser().parse_args(argv)
    return a.func(a)


def parser():
    p = argparse.ArgumentParser(prog="vphase", description=__doc__.split("\n\n")[0].strip())
    sub = p.add_subparsers(required=True)
    d = sub.add_parser("demo", help="a synthetic family, phased and checked against the truth")
    d.add_argument("--out", default="vphase-demo")
    d.add_argument("--seed", type=int, default=1)
    d.set_defaults(func=demo)
    s = sub.add_parser("synth", help="write a synthetic family: kits, segments, relatives, truth")
    s.add_argument("out")
    s.add_argument("--seed", type=int, default=1)
    s.set_defaults(func=lambda a: print_files(synth.write(synth.family(a.seed), a.out)))
    for name, func in (("check", run_check), ("run", run)):
        c = sub.add_parser(name, help="check the kits' relationships" if name == "check"
                           else "check, phase and name the grandparents")
        c.add_argument("kits", nargs=3, metavar="KIT")
        c.add_argument("--mother", required=name == "run")
        c.add_argument("--names", help="sibling names, comma-separated (default: file names)")
        c.set_defaults(func=func)
    r = sub.choices["run"]
    r.add_argument("--segments", help="segments.csv: who matches whom where")
    r.add_argument("--relatives", help="relatives.csv: matches of known lineage")
    r.add_argument("--dnapainter", action="append", default=[], metavar="NAME=FILE",
                   help="a sibling's DNA Painter backup, as more claims")
    r.add_argument("--out", default="vphase-out")
    r.add_argument("--force", action="store_true", help="run even if the check finds problems")
    return p


def sibling_files(a):
    names = a.names.split(",") if a.names else [Path(k).name.split(".")[0] for k in a.kits]
    if len(set(names)) != 3:
        raise SystemExit("three different sibling names needed (--names A,B,C)")
    return dict(zip(names, a.kits))


def run_check(a):
    problems, notes = check.check(sibling_files(a), a.mother)
    print("\n".join(notes))
    for p in problems:
        print("PROBLEM:", p)
    return 1 if problems else 0


def run(a):
    sibs = sibling_files(a)
    kits = {k: model.load_raw(v, k) for k, v in sibs.items()}
    mum = model.load_raw(a.mother, "mum")
    if run_check_on(kits, mum) and not a.force:
        raise SystemExit("stopped: the kits do not look like three full siblings and their "
                         "mother (--force runs anyway)")
    results = model.run(kits, parent=mum)
    claims = gather_claims(a, list(sibs))
    out = write_outputs(Path(a.out), results, list(sibs), mum, claims)
    report(results, out)
    return 0


def run_check_on(kits, mum):
    problems, notes = check.check(kits, mum)
    print("\n".join(notes))
    for p in problems:
        print("PROBLEM:", p)
    return problems


def gather_claims(a, sibs):
    parts = []
    if a.segments and a.relatives:
        segs = pd.read_csv(a.segments, dtype={"chrom": str, "subject": str, "match": str})
        parts.append(anchors.from_relatives(segs, pd.read_csv(a.relatives), sibs, parent="mum"))
    for spec in a.dnapainter:
        name, _, path = spec.partition("=")
        parts.append(dnapainter.claims(path, name))
    claims = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(
        columns=["assertion_id", "kind", "subject", "chrom", "start", "end", "match", "lineage"])
    if not len(claims):
        print("no relatives given (--segments and --relatives, or --dnapainter): the sides "
              "are named from the mother, the grandparents stay unnamed")
    return claims


def write_outputs(out, results, sibs, mum, claims):
    out.mkdir(parents=True, exist_ok=True)
    paint, verdicts, stats = labels.label(results, sibs, mum, claims)
    segs = labels.to_segments(paint)
    tables = dict(grandparent_segments=segs, verdicts=verdicts, claims=claims,
                  copy_labels=labels.copy_label_runs(results, sibs, mum),
                  crossovers=pd.concat([r["crossovers"].assign(chrom=c) for c, r in results.items()]))
    for name, df in tables.items():
        df.to_csv(out / f"{name}.csv", index=False)
    plot.plot(segs, sibs, out / "painting.png")
    (out / "README.txt").write_text(README)
    return dict(out=out, paint=paint, verdicts=verdicts, stats=stats)


def report(results, out):
    n = sum(len(r["crossovers"]) for r in results.values())
    span = sum((r["pos"][-1] - r["pos"][0]) / 1e6 for r in results.values())
    print(f"crossovers: {n} (expected about {6 * span / 100:.0f} for three children "
          f"over these {len(results)} chromosomes)")
    v = out["verdicts"]
    if len(v):
        print("claims:", ", ".join(f"{k} {n}" for k, n in v.verdict.value_counts().items()))
    print(f"named: {out['paint'].grandparent.ne('').mean():.0%} of the siblings' DNA")
    print(f"-> {out['out']}/  (start with painting.png; README.txt lists the files)")


def demo(a):
    out = Path(a.out)
    print(f"writing a synthetic family (seed {a.seed}) to {out}/family/")
    fam = synth.family(a.seed)
    f = synth.write(fam, out / "family")
    args = parser().parse_args(["run", *[str(f[s]) for s in fam["sibs"]], "--mother", str(f["mum"]),
                                "--names", ",".join(fam["sibs"]), "--segments", str(f["segments"]),
                                "--relatives", str(f["relatives"]), "--out", str(out)])
    run(args)
    print(f"against the simulated truth: {agreement(out, synth.truth(fam)):.1%} of the named DNA "
          "has the right grandparent")
    return 0


def agreement(out, truth):
    """Share of named SNP tracks whose grandparent is the true one."""
    paint = pd.read_csv(out / "grandparent_segments.csv", dtype={"chrom": str})
    ok = tot = 0
    for t in paint[paint.lineage != "?"].itertuples():
        tt = truth[(truth.chrom == t.chrom) & (truth.sibling == t.subject) & (truth.parent == t.parent)]
        cover = np.clip(np.minimum(tt.end, t.end) - np.maximum(tt.start, t.start), 0, None)
        ok += cover[tt.grandparent == t.lineage].sum()
        tot += cover.sum()
    return ok / tot if tot else float("nan")


def print_files(files):
    for name, path in files.items():
        print(f"{name:10} {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
