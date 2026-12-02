"""Read DNA Painter profile backups into segment-origin assertions.

A backup is "<profile name><Male|Female>" followed by two JSON arrays
(painted segments, then groups) and a free-text description; a segment's
"group" indexes the groups array. A group name starts with a lineage code (a
path up from the profile owner, "MFM Sven Andersson / Inga Jansdotter" =
mother's father's mother's parents); groups without a code ("Cluster 7") are
kept as unplaced match segments.

Each row is one assertion ("<subject>'s DNA on chrom:start-end came down the
<lineage> path") with who asserted it, source and confidence. Nothing here
decides whether it is true.
"""
import pandas as pd

from sg.common import family_filter
from sg.vphase.dnapainter import LINEAGE, claims, lineage_of, read_backup  # noqa: F401 (moved there)


def assertions(path, subject, asserted_by="DNA Painter (manual)", close_family=()):
    """sg.vphase.dnapainter.claims, with matches whose whole name is in
    `close_family` (compared by family_filter.name_core) marked
    kind="close_family"."""
    return claims(path, subject, asserted_by,
                  is_close=family_filter.FamilyFilter(close_family).is_family)


def load_all(backups, **kw):
    """backups: {donor key: backup path}; kw as for assertions()"""
    return pd.concat([assertions(p, k, **kw) for k, p in backups.items()],
                     ignore_index=True)


if __name__ == "__main__":
    import sys
    from sg.common import config
    cfg = config.load()
    D = cfg["data_dir"]
    if not cfg.get("dnapainter"):            # optional: a family may not use DNA Painter
        print("no [dnapainter] backups in family.toml: nothing to read")
        sys.exit()
    df = load_all({k: D / f for k, f in cfg["dnapainter"].items()},
                  asserted_by=f"{cfg.get('owner', 'unknown')} (DNA Painter, manual)",
                  close_family=cfg.get("match_filter", {}).get("close_family", ()))
    if len(sys.argv) > 1:                      # an explicit file: just that
        out = sys.argv[1]
        df.to_csv(out, index=False)
    else:
        from sg.common import outputs
        out = outputs.write(D, "assertions_dnapainter.csv", df)
    print(df.groupby(["subject", "kind"]).size().unstack(fill_value=0))
    print(df[df.kind == "lineage"].groupby(["subject", "lineage"]).size()
          .unstack(fill_value=0))
    print("side conflicts:", df.side_conflict.sum(), "->", out)
    print("phasing anchors:", ", ".join(config.anchor_sources(cfg)),
          "" if "dnapainter" in config.anchor_sources(cfg) else "(DNA Painter: a check only)")
