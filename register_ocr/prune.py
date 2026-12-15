"""Trash the shelf images whose looking is done, keeping a note of it (sketch).

sg shelf prune [--apply] [--trash DIR] [--root DIR]

Fetch takes images it may not need: the guesses for a cited page no label
names, the second looks, and the image after each (phases 3b, 3c). Once
the citation check (citations_read.tsv) has found the row or the farm of
a cited page, in every family on the shelf, the images fetched for that
page alone were looked at and held nothing wanted. In a volume where
every cited page is so found, images with no current reason go too (an
earlier rule's guesses). Filming cards (frontmatter.tsv's target: film
start and end, "pages omitted" slates), full size and scouted, go in any
volume. Prune moves them to the Trash (DIR, default
~/.Trash/shelf-pruned-<time>, in the shelf's layout) and appends a line
per image to the volume's pruned.tsv: what it was fetched for, the
verdicts of the pages it was looked at for, its size and sha256. Their
read text (ocr/) stays, so their names can still be searched, and fetch
does not take a pruned image again (a citation that names the image
itself still does). Images are public at Riksarkivet and can be fetched
again.

Kept: a citation's own image, the image of a cited page by its label or
written number, the image the check read, index pages, covers, and any
image TrOCR has not read yet. Volumes fetched for other tools (sweep's
place searches, the old maps) have no citations and keep their pages.
Without --apply, a dry run: counts only."""
import csv
import hashlib
import os
import sys
import time
from collections import Counter
from pathlib import Path

import shelf

SETTLED = ("row found", "farm read")
CARD = "filming card"
UNKNOWN = "no current reason (an earlier guess, or by hand)"
NOTE = "pruned.tsv"   # shelf.pruned reads it
COLUMNS = ("image", "file", "bytes", "sha256", "fetched_for", "verdicts", "pruned")


def checks(fams):
    """{vid: [(cited page, image, verdict)]} over every family's citation check."""
    out = {}
    for d in fams:
        f = d / "output/citations_read.tsv"
        if f.exists():
            with open(f, encoding="utf-8") as fh:
                for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
                    out.setdefault(r["vid"], []).append((r["cited"], r["image"], r["verdict"]))
    return out


def read_images(fams):
    """{(vid, image)} a citation points at or the check read (site.cited_images), over every family."""
    from sg.site import cited_images
    return set().union(*(cited_images(d) for d in fams if (d / "output/volume_refs.csv").exists()))


def keep(v, read, index):
    """Image numbers of volume v that prune never takes (index: its frontmatter index images)."""
    n = len(v.canvases())
    front = v.unpaginated()[0]
    return ({i for vid, i in read if vid == v.id} | set(v.cites) | {i for i in v.paged().values() if i}
            | set(shelf.index_pages(v)) | index | set(front[-3:]) | {1, 2, n})


def served(v, rows):
    """({image: cited pages it was fetched or read for}, the same with the
    image after each added): guesses, second looks, a cited page's image
    and the image the check read."""
    direct = {}
    for p, imgs in {**v.guesses(), **v.second()}.items():
        for i in imgs:
            direct.setdefault(i, set()).add(str(p))
    for p, i in v.paged().items():
        if i:
            direct.setdefault(i, set()).add(str(p))
    for p, i, _ in rows:
        if i.isdigit():
            direct.setdefault(int(i), set()).add(p)
    after = {i: set(ps) for i, ps in direct.items()}
    for i, ps in direct.items():
        after.setdefault(i + 1, set()).update(ps)
    return direct, after


def fetched_for(v, n, direct):
    """Why fetch took image n: the cited pages it was a guess or second look for, or the image before it."""
    looks = {**v.guesses(), **v.second()}
    pages = sorted(str(p) for p, imgs in looks.items() if n in imgs)
    if pages:
        return "guess for p. " + ", ".join(pages)
    return f"after image {n - 1}" if n - 1 in direct or n - 1 in v.cited() else UNKNOWN


def verdicts(rows):
    """'p. 763: row found on image 388; ...', one per cited page, for pruned.tsv."""
    return "; ".join(sorted({f"p. {c}: {verdict} on image {i}" for c, i, verdict in rows}))


def read_by_trocr(img):
    """Has TrOCR read the image (its .trocr.tsv beside Vision's)?"""
    return (img.parent / "ocr" / (img.stem + ".trocr.tsv")).exists()


def frontmatter_kinds(root):
    """{volume: {image: kind}} from frontmatter.tsv."""
    out = {}
    f = root / "frontmatter.tsv"
    for line in f.read_text(encoding="utf-8").splitlines()[1:] if f.exists() else ():
        x = line.split("\t")
        out.setdefault(x[0], {})[int(x[2])] = x[5]
    return out


def cards(vdir, vid, kinds, read):
    """Yield the filming cards of a volume (full size and scouted) no citation names."""
    for n, kind in sorted(kinds.get(vid, {}).items()):
        if kind == "target" and (vid, n) not in read:
            for img in sorted([*vdir.glob(f"Bild {n:04d}*.jpg"), *vdir.glob(f"scout/Bild {n:04d}*.jpg")]):
                yield vdir, img, n, CARD, ""


def looked_at(v, rows, read, kinds):
    """Yield a cited volume's images whose every cited page the check found."""
    ok = {}
    for p, _, verdict in rows:
        ok[p] = ok.get(p, True) and verdict.endswith(SETTLED)
    whole = all(ok.values())
    direct, after = served(v, rows)
    index = {n for n, k in kinds.get(v.id, {}).items() if k == "index"}
    kept = keep(v, read, index) | {n for n, k in kinds.get(v.id, {}).items() if k == "target"}
    for img in sorted(v.dir.glob("Bild *.jpg")):
        n = int(img.name[5:9])
        if n in kept or not read_by_trocr(img):
            continue
        pages = after.get(n, set())
        if pages and all(ok.get(p, False) for p in pages):
            yield v.dir, img, n, fetched_for(v, n, direct), verdicts(r for r in rows if r[0] in pages)
        elif not pages and whole:
            yield v.dir, img, n, shelf.fetched(v.dir).get(img.name, UNKNOWN), verdicts(rows)


def candidates(root, fams):
    """Yield (volume folder, image path, image number, fetched for, verdicts) for every image prune would take."""
    cites, _ = shelf.read_refs(root)
    seen, read, kinds = checks(fams), read_images(fams), frontmatter_kinds(root)
    for m in sorted(root.glob("*/*/manifest.json.gz")):
        vid = m.parent.name.rsplit(" ", 1)[-1]
        yield from cards(m.parent, vid, kinds, read)
        if vid in cites and seen.get(vid):
            v = shelf.Vol(root, vid, cites[vid])
            if v.load():
                yield from looked_at(v, seen[vid], read, kinds)


def note(vdir, img, n, why, said, stamp):
    """Append image n's line to the volume's pruned.tsv."""
    f = vdir / NOTE
    new = not f.exists()
    with open(f, "a", encoding="utf-8", newline="") as o:
        w = csv.writer(o, delimiter="\t", lineterminator="\n")
        if new:
            w.writerow(COLUMNS)
        w.writerow([n, img.relative_to(vdir).as_posix(), img.stat().st_size,
                    hashlib.sha256(img.read_bytes()).hexdigest(), why, said, stamp])


def prune(root, fams, apply=False, trash=None):
    """Note and move (with apply) or count every candidate; returns (images, bytes)."""
    stamp = time.strftime("%F %T")
    trash = trash or Path.home() / ".Trash" / f"shelf-pruned-{time.strftime('%Y%m%d-%H%M%S')}"
    count, size, why = 0, 0, Counter()
    for vdir, img, n, reason, said in candidates(root, fams):
        count += 1
        size += img.stat().st_size
        why[reason.split(" p. ")[0].split(" image")[0].split(" (")[0]] += 1
        if apply:
            note(vdir, img, n, reason, said, stamp)
            to = trash / img.relative_to(root)
            to.parent.mkdir(parents=True, exist_ok=True)
            os.replace(img, to)
    print(("trashed" if apply else "would trash"), count, f"images, {size / 1e9:.2f} GB", dict(why),
          f"into {trash}" if apply and count else "")
    return count, size


if __name__ == "__main__":
    a = sys.argv[1:]
    root = Path(a[a.index("--root") + 1]) if "--root" in a else shelf.ROOT
    prune(root, shelf.families(root), "--apply" in a,
          Path(a[a.index("--trash") + 1]) if "--trash" in a else None)
