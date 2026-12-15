"""Why the shelf holds each image: count, and fill in what fetch did not note (sketch).

sg shelf why [--backfill] [--root DIR]

Fetch, rush and sweep note each image they take in the volume's
fetched.tsv (shelf.note_fetch): image, file, bytes, why, when. Images
taken before that have no line; --backfill gives each one, its why
worked out from today's rules and marked "backfilled: ...", its time
the file's: a citation's image or page, a guess or second look for a
cited page, the image after one, index pages (the manifest's structure
or frontmatter.tsv), filming cards and other front matter, the first
and last images, sweep's place searches (sweep/TAG.tsv and
TAG-extra.tsv, with a page's neighbours; other pages of a volume sweep
searched were read while locating), the old maps the gazetteer
cites (Riksarkivet image ids in gazetteer/), scouted and thumbnail
copies; else "unknown". Without --backfill, counts only: every image by
its why, noted or worked out. Rules change, so a backfilled why is
today's reading, not a record."""
import re
import sys
import time
from collections import Counter
from pathlib import Path

import shelf
import sweep

GAZETTEER = Path(__file__).resolve().parents[1] / "gazetteer"
MAP_ID = re.compile(r"(R\d{7})_(\d{5})")


def map_images():
    """{(volume, image)} the gazetteer cites as old maps."""
    out = set()
    for f in (GAZETTEER / "places.toml", GAZETTEER / "oldmaps.toml", GAZETTEER / "cache" / "geocode.json"):
        if f.exists():
            out |= {(m[1], int(m[2])) for m in MAP_ID.finditer(f.read_text(encoding="utf-8"))}
    return out


def sweep_images(root):
    """{(volume, image): tag} for sweep's matches and extras with a page either side."""
    out = {}
    sd = root / "sweep"
    for f in sorted(sd.glob("*.tsv")) if sd.is_dir() else ():
        tag = f.stem.removesuffix("-extra").removesuffix("-heads")
        if f.stem.endswith("-heads"):
            continue
        for vid, ns in sweep.wanted(sd, tag, 1).items():
            for n in ns:
                out.setdefault((vid, n), tag)
    return out


def kinds(root):
    """{volume: {image: frontmatter kind}}."""
    out = {}
    f = root / "frontmatter.tsv"
    for line in f.read_text(encoding="utf-8").splitlines()[1:] if f.exists() else ():
        x = line.split("\t")
        out.setdefault(x[0], {})[int(x[2])] = x[5]
    return out


class Rules:
    """Today's reasons for a volume's images, worked out once per volume."""

    def __init__(self, root):
        self.cites, _ = shelf.read_refs(root)
        self.maps, self.sweeps, self.kinds = map_images(), sweep_images(root), kinds(root)
        self.root = root
        self.sweep_volumes = {vid for vid, _ in self.sweeps}

    def volume(self, vdir, vid):
        """{image: why} for a volume's full-size images by today's rules."""
        v = shelf.Vol(self.root, vid, self.cites.get(vid, Counter()))
        out = {}
        if not v.load():
            return out
        n_img = len(v.canvases())
        index = set(shelf.index_pages(v))
        for n, why in [*v.sure().items(), *v.looks().items()]:
            out.setdefault(n, why)
        for n in sorted(v.cited()):
            out.setdefault(n + 1, f"after image {n}")
        for n, k in self.kinds.get(vid, {}).items():
            out.setdefault(n, {"index": "index (frontmatter)", "target": "filming card"}.get(k, f"front matter ({k})"))
        for n in index:
            out.setdefault(n, "index (structure)")
        for n in (1, 2, n_img):
            out.setdefault(n, "front and back")
        for (mid, n) in self.maps:
            if mid == vid:
                out.setdefault(n, "old map (gazetteer)")
        for (sid, n), tag in self.sweeps.items():
            if sid == vid:
                out.setdefault(n, f"sweep {tag}")
        return out


def images(vdir):
    """(image number, path) for every image in a volume folder and its scout/ and thumbs/."""
    for p in sorted([*vdir.glob("Bild *.jpg"), *vdir.glob("scout/Bild *.jpg"), *vdir.glob("thumbs/Bild *.jpg")]):
        if p.name[5:9].isdigit():
            yield int(p.name[5:9]), p


def reasons(root, rules=None):
    """Yield (volume folder, image, path, why, noted) for every image on the shelf."""
    rules = rules or Rules(root)
    for m in sorted(root.glob("*/*/manifest.json.gz")):
        vdir = m.parent
        noted = shelf.fetched(vdir)
        today = None
        for n, p in images(vdir):
            rel = p.relative_to(vdir).as_posix()
            if rel in noted:
                yield vdir, n, p, noted[rel], True
                continue
            if p.parent.name in ("scout", "thumbs"):
                yield vdir, n, p, {"scout": "scout", "thumbs": "thumbnail"}[p.parent.name], False
                continue
            if today is None:
                today = rules.volume(vdir, vdir.name.rsplit(" ", 1)[-1])
            vid = vdir.name.rsplit(" ", 1)[-1]
            yield vdir, n, p, today.get(n, "sweep: read while locating" if vid in rules.sweep_volumes else "unknown"), False


def run(root, backfill=False):
    count, size = Counter(), Counter()
    added = 0
    for vdir, n, p, why, noted in reasons(root):
        k = shelf.why_kind(why)
        count[k] += 1
        size[k] += p.stat().st_size
        if backfill and not noted:
            shelf.note_fetch(vdir, n, p, f"backfilled: {why}",
                             time.strftime("%F %T", time.localtime(p.stat().st_mtime)))
            added += 1
    for k, c in count.most_common():
        print(f"{c:7} {size[k] / 1e9:6.2f} GB  {k}")
    if backfill:
        print(added, "lines backfilled")
    return count


if __name__ == "__main__":
    a = sys.argv[1:]
    run(Path(a[a.index("--root") + 1]) if "--root" in a else shelf.ROOT, "--backfill" in a)
