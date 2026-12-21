"""View sketch (2026-12-21), unvalidated: match counts on the pedigree, the
overlay in docs/design/views.md (the family page). Not a pipeline step.

Reads the family's outputs and writes two pages beside them:

- match_counts_mockup.html: six generations running right, the proband at
  the right, a bubble per ancestor for the matches whose line passes
  through, a ring where a line ends; click an ancestor for its matches.
- family_matches_mockup.html: the same overlay on the family page's own
  pedigree, the page's code untouched. Built from the family page as a
  snapshot holds it (site.family_page: recent volumes' read text left
  out), so either page can go into a snapshot.

The matches: those joined through the tree (assertions_tree.csv, cM from
placed_matches.csv) and, when present, a donor's own list of common
ancestors stated by hand (notes/<donor>_mcra_vs_tree.csv: name, company,
cM, the donor's lineage code, verdict), counted only where the tree has not joined
the same match. Names are matched on first and last word, which is crude.

Run with the family's config:  uv run python3 experiments/match_counts/build.py
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from sg import site
from sg.common import config, lineage
from sg.views import viewkit

GENS = 6                     # the proband and five generations up
HERE = Path(__file__).parent


def norm(name: str) -> str:
    return " ".join(name.lower().replace("name:", "").split())


def rows(p: Path) -> list[dict[str, str]]:
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def tree_matches(out: Path) -> dict[str, dict]:
    """One entry per match joined through the tree: its MRCA codes (one
    person or a couple), donors, and the endogamy weight on its join."""
    cms = {norm(r["match_key"]): (r["shared_cM"], r["platform"])
           for r in rows(out / "placed_matches.csv")} if (out / "placed_matches.csv").exists() else {}
    ms: dict[str, dict] = {}
    for r in rows(out / "assertions_tree.csv"):
        k = norm(r["match_key"])
        if k not in ms:
            ev = r["evidence"]
            br = re.search(r"\[([FM ]+)\]\s*$", ev)
            endo = re.search(r"endogamy at (\w+) \(([\d.]+)\)", ev)
            kind = re.match(r"tree \(([^):,]+)", ev)
            mrca = re.search(r"MRCA (.*?) @I", ev)
            cm, plat = cms.get(k, ("", ""))
            ms[k] = {"name": r["match"], "codes": br.group(1).split() if br else [r["lineage"]],
                     "w": min(float(endo.group(2)), 1.0) if endo else 1.0,
                     "endo": endo.group(1) if endo else "", "kind": kind.group(1) if kind else "tree",
                     "mrca": mrca.group(1) if mrca else "", "donors": set(), "src": "tree",
                     "cM": cm, "plat": plat or r["source"].split("(")[-1].split()[0]}
        ms[k]["donors"].add(r["subject"])
    return ms


def stated_matches(data_dir: Path, joined: dict[str, dict]) -> list[dict]:
    """A donor's own list; a match the tree joined is counted there, with
    the stated code kept beside it when the two disagree."""
    res: list[dict] = []
    for p in sorted(data_dir.glob("*_mcra_vs_tree.csv")):     # DataDir: any layer
        donor = p.name.split("_")[0]
        for r in rows(p):
            t = norm(r["name"]).split()
            same = [k for k in joined if t and k.split()[0] == t[0] and k.split()[-1] == t[-1]]
            if same:
                m = joined[same[0]]
                if not any(c.startswith(r[donor]) or r[donor].startswith(c) for c in m["codes"]):
                    m["differs"] = r[donor]
                continue
            res.append({"name": r["name"], "codes": [r[donor]], "w": 1.0, "endo": "",
                        "kind": "stated, not joined" if r["verdict"] != "agree" else "stated",
                        "mrca": "", "donors": {donor}, "src": "stated", "cM": r["cM"], "plat": r["company"]})
    return res


def via(codes: list[str]) -> str:
    """The deepest code every MRCA code passes through (k for 2k, 2k+1)."""
    p = codes[0]
    for c in codes[1:]:
        while not c.startswith(p):
            p = p[:-1]
    return p


def matches(out: Path, data_dir: Path) -> tuple[list[dict], int]:
    joined = tree_matches(out)
    ms = list(joined.values()) + stated_matches(data_dir, joined)
    for i, m in enumerate(ms):
        m.update(id=i, donors=sorted(m["donors"]), via=via(m["codes"]), couple=len(m["codes"]) == 2,
                 cM=f"{float(m['cM']):.0f}" if m["cM"] else "")
    return ms, len(joined)


def all_codes(gens: int) -> list[str]:
    out, level = [""], [""]
    for _ in range(gens - 1):
        level = [c + s for c in level for s in "FM"]
        out += level
    return out


def tree_page(people: list, root: str, ms: list[dict]) -> str:
    by: dict[str, dict] = {}
    for r in people:
        entry = {"nm": r[1], "b": r[3], "d": r[4]}
        if r[0] == root:
            by[""] = entry
        for c in r[5] or []:
            by[c] = entry
    codes = all_codes(GENS)
    data = {"anc": {c: by.get(c) for c in codes}, "matches": ms, "gens": GENS,
            "col": {c: [lineage.color(c), lineage.color(c, pale=True)] for c in codes},
            "proband": by.get("") or {"nm": "", "b": "", "d": ""}}
    return (HERE / "tree.html").read_text(encoding="utf-8").replace("__DATA__", json.dumps(data, ensure_ascii=False))


def family_overlay_page(page: str, people: list, root: str, ms: list[dict]) -> str:
    codes = {r[0]: r[5] for r in people if r[5]}
    codes[root] = [""]
    data = {"codes": codes, "matches": ms, "root": root,
            "col": {c: lineage.color(c) for cs in codes.values() for c in cs if c}}
    overlay = (HERE / "family_overlay.html").read_text(encoding="utf-8")
    return page.replace("</body>", overlay.replace("__OVERLAY__", json.dumps(data, ensure_ascii=False)) + "</body>")


def main() -> None:
    cfg = config.load()
    out = config.path(cfg, "family.html").parent
    page = site.family_page(cfg, site.recent_volumes(Path(cfg["data_dir"]))).decode("utf-8")
    _, D, _ = viewkit.embedded(page)
    ms, n_joined = matches(out, cfg["data_dir"])
    (out / "match_counts_mockup.html").write_text(tree_page(D["people"], D["root"], ms), encoding="utf-8")
    (out / "family_matches_mockup.html").write_text(family_overlay_page(page, D["people"], D["root"], ms),
                                                    encoding="utf-8")
    print(f"{len(ms)} matches ({n_joined} joined, {len(ms) - n_joined} stated) -> "
          f"{out}/match_counts_mockup.html, family_matches_mockup.html")


if __name__ == "__main__":
    main()
