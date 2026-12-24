"""Read saved GEDmatch one-to-one comparison pages and use them to check the
phasing model.

The compare page, saved as HTML, lists segments as rows of "chr start end cM
SNPs" (GRCh37). Two saves per sibling pair: the default comparison ("IBD")
and the one restricted to fully identical regions ("FIR"); together they give
GEDmatch's NIR / HIR / FIR call. `agreement(results, sibs, comparisons)`
compares it with the model's pairwise state (sg.vphase.model.run results),
weighted by base pairs.

In family.toml:

    [[gedmatch_pair]]
    a = "anna"
    b = "bertil"
    ibd = "vp2020/GEDmatch Anna-Bertil-full.html"
    fir = "vp2020/GEDmatch FIR Anna-Bertil.html"

How it works: docs/genetics.md, "Phasing".
"""
import numpy as np

from sg.common import outputs
from sg.vphase.readers import ROW, read_one_to_one  # noqa: F401 (moved there)
from sg.vphase.validate import _inside, gedmatch_agreement as agreement  # noqa: F401


if __name__ == "__main__":
    from sg.common import config, status
    from sg.genetics import sibling_consistency as sc
    from sg.vphase import model as vp
    cfg = config.load()
    D = cfg["data_dir"]
    comps = [dict(a=p["a"], b=p["b"], ibd=read_one_to_one(D / p["ibd"]), fir=read_one_to_one(D / p["fir"]))
             for p in cfg.get("gedmatch_pair", [])]
    if not comps:
        status.skip("no [[gedmatch_pair]] in notes/accessions.toml: no saved comparisons to check against")
    kits = {k: D / f for k, f in cfg["raw_kits"]["children"].items()}
    mum = vp.load_raw(D / cfg["raw_kits"]["mother"], "mum")
    segs = outputs.read(D, "placed_segments.csv", dtype={"chrom": str})
    from sg.common import intervals
    res = vp.run(kits, genetic_map=intervals.GeneticMap.load(cfg, quiet=True), parent=mum,
                 ibd=sc.ibd_intervals(sc.shared_pairs(segs, list(kits))))
    tot = agreement(res, list(kits), comps)
    allc = sum(tot.values())
    print(f"bp agreement with GEDmatch NIR/HIR/FIR: {np.trace(allc) / allc.sum():.1%}")
    for k, c in tot.items():
        print(f"  {k}: {np.trace(c) / c.sum():.1%}  (rows GEDmatch NIR/HIR/FIR, columns model, Mb) "
              f"{np.round(c / 1e6).astype(int).tolist()}")
