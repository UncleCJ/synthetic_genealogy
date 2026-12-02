"""
The project's run of the three-sibling phasing (sg.vphase): kits, map and
anchors from family.toml and data/, results into data/output.

sg.vphase decodes and names the copies; this module only gathers its inputs
(raw kits, the mother's if family.toml names one, the genetic map, shared-segment evidence, lineage
assertions from documented_anchors and optionally dnapainter_io) and writes
its outputs: per-assertion verdicts, grandparent segments (themselves
assertions, citing the assertions they rest on), copy labels, crossovers and
a painting PNG.

How it works: docs/genetics.md, "Phasing".
"""
import pandas as pd

from sg.common import config
from sg.common import lineage
from sg.common import outputs
from sg.vphase import labels, model, plot


def shared_segment_evidence(D, sibs):
    """Segments siblings share end to end with a match: soft evidence of the
    same copy there (sibling_consistency.ibd_intervals). Optional: None
    without placed_segments.csv."""
    if not outputs.has(D, "placed_segments.csv"):
        return None
    from sg.genetics import sibling_consistency as sc
    segs0 = outputs.read(D, "placed_segments.csv", dtype={"chrom": str})
    ibd = sc.ibd_intervals(sc.shared_pairs(segs0, sibs))
    print(f"shared-segment evidence: {len(ibd)} intervals")
    return ibd


def anchor_claims(cfg, D):
    """Documented relatives, tree links, optionally DNA Painter paintings
    ([phasing] anchors in family.toml), each a weighted vote."""
    from sg.common import assertions
    sources = config.anchor_sources(cfg)
    files = [assertions.FILES[s] for s in sources if outputs.has(D, assertions.FILES[s])]
    claims = assertions.read(D, sources)
    print("anchors:", ", ".join(f"{s} ({(claims.source_kind == s).sum()})" for s in sources))
    return claims, files


def write_outputs(cfg, D, results, sibs, mum, claims, paint, verdicts, provenance):
    segs = labels.to_segments(paint).assign(**provenance)
    outputs.write(D, "phasing_verdicts.csv", verdicts)
    outputs.write(D, "phasing_grandparent_segments.csv", segs)
    outputs.write(D, "phasing_copy_labels.csv", labels.copy_label_runs(results, sibs, mum, claims))
    outputs.write(D, "phasing_crossovers.csv",
                  pd.concat([r["crossovers"].assign(chrom=c) for c, r in results.items()]))
    plot.plot(segs, sibs, D / "phasing_grandparents.png",
              {k: config.display_name(cfg, k) for k in sibs},
              {c: lineage.color(c) for c in lineage.GRANDPARENTS})


def main():
    from sg.common import intervals
    cfg = config.load()
    D = cfg["data_dir"]
    kits = {k: D / f for k, f in cfg["raw_kits"]["children"].items()}
    sibs = list(kits)
    mother = D / cfg["raw_kits"]["mother"] if cfg["raw_kits"].get("mother") else None
    mum = model.load_raw(mother, "mum") if mother else None     # in the model itself, as side B
    ibd = shared_segment_evidence(D, sibs)
    gm = intervals.GeneticMap.load(cfg)
    print("genetic map:", gm)
    results = model.run(kits, genetic_map=gm, parent=mum, ibd=ibd)
    claims, files = anchor_claims(cfg, D)
    paint, verdicts, stats = labels.label(results, sibs, mum, claims)
    provenance = dict(
        asserted_by="sg.vphase (TEMPER=%s, map %s, mother %s, shared-segment evidence %s)"
                    % (model.TEMPER, gm.name, "in model" if mum is not None else "absent",
                       "on" if ibd is not None else "off"),
        source="raw kits: " + ", ".join(p.name for p in kits.values())
               + "; mother: " + (mother.name if mother else "none") + "; anchors: " + ", ".join(files))
    write_outputs(cfg, D, results, sibs, mum, claims, paint, verdicts, provenance)
    print(stats.to_string())
    src = verdicts.assertion_id.str.split(":").str[0].replace({"anchor": "documented"})
    print(pd.crosstab(src, verdicts.verdict).to_string())


if __name__ == "__main__":
    main()
