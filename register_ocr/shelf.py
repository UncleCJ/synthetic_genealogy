"""Keep archive volumes locally as a human-readable shelf (sketch, unvalidated).

sg shelf fetch [--phases 1,3,4,6] [--only TEXT[,TEXT...]] [--floor-gb 15] [--root DIR]
sg shelf index [--root DIR]
sg shelf ocr [--follow] [--root DIR]
sg shelf htr [--follow] [--only TEXT] [--cited] [--root DIR]
sg shelf rush <viewer URL> [--floor-gb 15] [--root DIR]
sg shelf frontmatter [--root DIR]
sg shelf pages [--root DIR]
sg shelf prune [--apply] [--trash DIR] [--root DIR]   (prune.py)
sg shelf why [--backfill] [--root DIR]   (provenance.py)

Volumes come from the family's output/volume_refs.csv (ra_images =
Riksarkivet image-series id; the family is FAMILY_CONFIG, default
family.toml). Work runs breadth first, one phase over all volumes
before the next, in the order given (default 1,3,4,6: cited
and index pages first; then ocr, frontmatter, fetch --phases 8):
  1 manifest (IIIF v3: page labels, structure = parish/record/years ranges)
  2 images 1, 2 and the last one, full size: not in the default run
    (filming cards and inside covers; the outside and spine are in scout)
  3 cited images (image_no in volume_refs, or a cited page through
    Riksarkivet's page label) and the one after, breadth first in three
    passes over every volume: 3a the cited images, 3b the guesses for a
    cited page no label names and the second looks, 3c the image after
    each; each pass counts what is missing and prints k/N with an end
  4 index pages: canvases in structure ranges named register/index/...
  6 scout, 1000 px wide into scout/: the last three images before the
    first page number (cover, index), and spines (wide images, kept small
    to illustrate the volume)
  8 full size for the scouted images frontmatter.tsv classes as
    index (run `ocr` and `frontmatter` between 6 and 8); covers and
    spines stay at scout size
  7 unpaginated images between numbered pages (registers between books):
    not in the default run
  5 thumbnails (200 px wide), into thumbs/, of the pages between the
    first and last pertinent page (cited or index), a blurry stand-in
    for pages not kept at full size: not in the default run, and
    thumbs/ may be deleted to save space (about 6 kB an image)
Layout under ROOT (the shared store's archive/, `[shared] dir` in
family.toml; without one <data_dir>/archive; families.txt lists the
families using it):
  <Arkiv>/<ref> <serie> (<dates>) <id>/
      manifest.json.gz  volume.md  Bild 0060 - Sida 106.jpg ...
  structure.tsv (public structure only), pending-login.tsv, log.tsv
`ocr` runs Apple Vision (vision.swift, compiled once into ~/.cache/sg-vision)
on every full-size image without output yet, writing <volume>/ocr/<image>.vision.tsv
(box x y w h, then three candidates|confidence). --follow keeps polling
while fetch adds images, and stops after an idle day. Vision is the first
of two readers: it finds the lines and reads print; `htr` then reads the
handwriting on the same boxes with TrOCR (.trocr.tsv beside), running
htr.py in its own venv (~/.cache/sg-htr-venv, offline).
`frontmatter` sorts the unpaginated images that have Vision text into
target (filming cards: BEGIN/BÖRJAN, county and date), cover (few short
lines), index (many lines, most with digits) or other, into
frontmatter.tsv. Rough rules from one example volume, unvalidated.
Rerunnable: existing files are skipped. A 401 marks the volume as
login-only for this run (rest of it skipped) and lists the image in
pending-login.tsv. Polite: one request at a time, ~1/s, Referer as the
viewer sends it (CJ approved fair use, 2026-11-15)."""
import csv
import gzip
import hashlib
import json
import os
import re
import subprocess
import shutil
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1]
while not (MAIN / "family.toml").exists() and MAIN.parent != MAIN:
    MAIN = MAIN.parent  # a worktree: use the main checkout's family.toml
if not (MAIN / "family.toml").exists():
    MAIN = Path(__file__).resolve().parents[1]  # none found: name this checkout's in messages
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sg.common import config  # noqa: E402
from sg.records import riksarkivet  # noqa: E402
CONFIG = Path(os.environ.get("FAMILY_CONFIG") or MAIN / "family.toml")


def need_family():
    """Exit with config's message when there is no family config (the command-line tools call it)."""
    config.load(CONFIG)


# Importing never exits: a bare checkout (CI, tests) has no family.toml, so the
# repository's default data folder stands in until a tool runs (need_family).
_CFG = config.load(CONFIG) if CONFIG.exists() else None
DATA = Path(_CFG["data_dir"] if _CFG else config.ROOT / "data")
REFS = DATA / "output/volume_refs.csv"   # the family's citations
ROOT = config.shelf(_CFG) if _CFG else DATA / "archive"   # the shelf: [shared] dir's archive/, families.txt lists who uses it
HDR = {"Referer": "https://sok.riksarkivet.se/",
       "User-Agent": "synthetic-genealogy/0.1 (personal archive copy)"}
INDEX_RE = re.compile(r"regist|index|innehåll|förteckn|alfabet", re.I)
COOKIE = None  # set from ROOT/cookie.txt if present (login, later)


def http(url, tries=6):
    h = dict(HDR)
    if COOKIE:
        h["Cookie"] = COOKIE
    for t in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h),
                                        timeout=90) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500 and e.code not in (408, 429):
                return e.code, b""   # a client error won't change on retry (400: size past the image)
            err = e
        except Exception as e:  # flaky 4G: back off and retry
            err = e
        time.sleep(min(300, 5 * 2 ** t))
    return 0, str(err).encode()


def sv(x):
    if isinstance(x, dict):
        for k in ("sv", "none", "en"):
            if k in x:
                return " ".join(x[k])
    return str(x)


def safe(s):
    return re.sub(r"[/:\\]", " ", s).strip()


class Vol:
    def __init__(s, root, vid, cites):
        s.root, s.id, s.cites = root, vid, cites
        s.m = None
        s.dir = None
        s.login = False

    def load(s):
        hit = list(s.root.glob(f"*/* {s.id}/manifest.json.gz"))
        if hit:
            s.dir = hit[0].parent
            s.m = json.loads(gzip.decompress(hit[0].read_bytes()))
        return s.m

    def meta(s):
        return {sv(d["label"]): sv(d["value"]) for d in s.m.get("metadata", [])}

    def place(s):
        md = s.meta()
        ref = md.get("Referenskod", "")
        tail = " ".join(ref.split("/")[3:]) or ref
        name = f"{tail} {md.get('Serie', '')} ({md.get('Datering', '')}) {s.id}"
        s.dir = s.root / safe(md.get("Arkiv", "okänt arkiv")) / safe(re.sub(r"\s+", " ", name))
        s.dir.mkdir(parents=True, exist_ok=True)

    def canvases(s):
        return s.m["items"]

    def paged(s):
        """{MyHeritage page: image whose Riksarkivet label is that page, else
        the image that page number is written on (pages.tsv), or None}
        (riksarkivet.page_images: a spread's right-hand page too)."""
        lab, wr = s.labels(), s.written()
        return {p: lab.get(p) or wr.get(p) for p in PAGED.get(s.id, ())}

    def written(s):
        """{page: image} from the numbers written on the pages
        (riksarkivet.written_pages, read from ROOT/pages.tsv once)."""
        if s.root not in WRITTEN:
            WRITTEN[s.root] = riksarkivet.written_pages(s.root)
        return WRITTEN[s.root].get(s.id, {})

    def labels(s):
        """{page: image} from Riksarkivet's labels (riksarkivet.page_images)."""
        if not hasattr(s, "_lab"):
            s._lab = riksarkivet.page_images(sv(c["label"]) for c in s.canvases())
        return s._lab

    def guesses(s):
        """{cited page no label names: [images that may hold it]}
        (riksarkivet.cited_guess), for rows.py to look for the person on."""
        n = len(s.canvases())
        return {p: riksarkivet.written_guess(s.written(), p, n) or riksarkivet.cited_guess(s.labels(), p, n)
                for p, img in s.paged().items() if not img}

    def by_written(s, page):
        """Is a cited page's image, or its guess, taken from the written
        page numbers rather than Riksarkivet's labels?"""
        return page not in s.labels() and (page in s.written() or bool(
            riksarkivet.written_guess(s.written(), page, len(s.canvases()))))

    def second(s):
        """{cited page: images around half of it}: a second look, in a
        volume labelled one page an image, at a labelled page whose own
        image left the person unsure (the `direct` verdict in
        citations_read.tsv): MyHeritage may count sides there too."""
        lab = s.labels()
        if not riksarkivet.folio(lab):
            return {}
        return {p: riksarkivet.side_window(lab, p // 2, len(s.canvases()))
                for p in UNSURE.get(s.id, ()) if p in lab}

    def sure(s):
        """{image: why} for the images a citation names: by number, or by page
        through Riksarkivet's label or the number written on it."""
        out = {n: f"cited image {n}" for n in s.cites}
        for p, n in s.paged().items():
            if n:
                out.setdefault(n, f"cited p. {p}")
        return out

    def looks(s):
        """{image: why} for the guesses for a cited page no label names and
        the second looks, beyond the sure images."""
        sure, out = s.sure(), {}
        for kind, got in (("guess for", s.guesses()), ("second look for", s.second())):
            for p, imgs in got.items():
                for n in imgs:
                    if n not in sure:
                        out.setdefault(n, f"{kind} p. {p}")
        return out

    def cited(s):
        """Images cited by number, by page through Riksarkivet's label, the
        guesses for a cited page no label names, and the second looks."""
        return (set(s.cites) | {n for n in s.paged().values() if n}
                | {n for g in (*s.guesses().values(), *s.second().values()) for n in g})

    def unpaginated(s):
        """(front, inner): image numbers before the first page number, and
        those without one between the first and last numbered page."""
        pg = [i for i, c in enumerate(s.canvases(), 1) if "Sida" in sv(c["label"])]
        if not pg:
            return list(range(1, min(10, len(s.canvases())) + 1)), []
        return (list(range(1, pg[0])),
                [i for i in range(pg[0], pg[-1]) if i not in set(pg)])

    def label(s, n):
        lab = sv(s.canvases()[n - 1]["label"])
        m = re.search(r"Sida\s+(\S+)", lab)
        return f"Bild {n:04d}" + (f" - Sida {safe(m.group(1))}" if m else "")

    def ranges(s):
        """Yield (path labels, first image, last image) for leaf ranges."""
        def walk(r, path):
            kids = [i for i in r.get("items", []) if i["type"] == "Range"]
            cans = [int(re.search(r"_(\d+)/canvas", i["id"]).group(1))
                    for i in r.get("items", []) if i["type"] == "Canvas"]
            p = path + [sv(r["label"])]
            if cans:
                yield p, min(cans), max(cans)
            for k in kids:
                yield from walk(k, p)
        for r in s.m.get("structures", []):
            yield from walk(r, [])


PHASE_WHY = {2: "front and back", 4: "index (structure)", 5: "thumbnail", 6: "scout",
             7: "unpaginated", 8: "index (frontmatter)"}
WRITTEN = {}  # shelf root -> riksarkivet.written_pages
PAGED = {}   # volume -> Counter of MyHeritage page numbers cited without an image
UNSURE = {}  # volume -> MyHeritage pages whose own image left the person unsure (rows.py)


def families(root):
    """Data folders of the families sharing the shelf (root/families.txt,
    one path a line); the current one is added on first use. The shelf
    holds public records only; which people cite them stays with each family."""
    f = root / "families.txt"
    have = [Path(x) for x in f.read_text(encoding="utf-8").split("\n") if x] if f.exists() else []
    if DATA.resolve() not in [p.resolve() for p in have]:
        have.append(DATA.resolve())
        root.mkdir(parents=True, exist_ok=True)
        f.write_text("".join(f"{p}\n" for p in have), encoding="utf-8")
    return have


def read_refs(root=None):
    """Cited images per volume and the volume's years, over every family
    on the shelf (volume.md, index, frontmatter cover them all); with
    root=None, the current family's only (what fetch and rush get)."""
    cites, years = {}, {}
    for d in families(root) if root else [DATA]:
        refs = d / "output/volume_refs.csv"
        for r in csv.DictReader(open(refs, encoding="utf-8")) if refs.exists() else ():
            v = r["ra_images"]
            if not v:
                continue
            cites.setdefault(v, Counter())
            years[v] = r["ra_years"]
            if r["image_no"].isdigit():
                cites[v][int(r["image_no"])] += 1
            elif r["page"].isdigit():
                PAGED.setdefault(v, Counter())[int(r["page"])] += 1
        read = d / "output/citations_read.tsv"
        for r in csv.DictReader(open(read, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE) if read.exists() else ():
            if r.get("direct") == "unsure" and r["cited"] == r["page"] and r["page"].isdigit():
                UNSURE.setdefault(r["vid"], set()).add(int(r["page"]))
        tsv = d / "cache/iiif/volumes.tsv"  # volumes opened by hand
        if tsv.exists():
            for r in csv.DictReader(open(tsv, encoding="utf-8"), delimiter="\t"):
                v = r["volume"]
                years.setdefault(v, (re.findall(r"1[5-9]\d\d", r["reference"]) or ["0"])[-1])
                cites.setdefault(v, Counter())
                if r["image"].isdigit():
                    cites[v][int(r["image"])] += 1
    return cites, years


def log(root, *f):
    with open(root / "log.tsv", "a", encoding="utf-8") as o:
        o.write("\t".join(map(str, (time.strftime("%F %T"),) + f)) + "\n")


def free_gb(root):
    return shutil.disk_usage(root).free / 1e9


def held(v, n, sub=""):
    """Whether image n is on the shelf (full size, or in sub/); one out of
    range or in a login-only volume counts as done (get_image skips it)."""
    if v.login or n < 1 or n > len(v.canvases()):
        return True
    name = v.label(n) + ".jpg"
    return (v.dir / name).exists() or bool(sub) and (v.dir / sub / name).exists()


FETCHED = "fetched.tsv"   # per volume: why each image was fetched (note_fetch; provenance.py backfills)
FETCH_COLUMNS = ("image", "file", "bytes", "why", "fetched")


def note_fetch(vdir, n, path, why, when=None):
    """Append a line to the volume's fetched.tsv: image, file (from the
    volume folder), bytes, why it was fetched, when."""
    f = vdir / FETCHED
    new = not f.exists()
    with open(f, "a", encoding="utf-8", newline="") as o:
        w = csv.writer(o, delimiter="\t", lineterminator="\n")
        if new:
            w.writerow(FETCH_COLUMNS)
        w.writerow([n, path.relative_to(vdir).as_posix(), path.stat().st_size, why,
                    when or time.strftime("%F %T")])


def fetched(vdir):
    """{file (from the volume folder): why} from the volume's fetched.tsv, the latest line winning."""
    f = vdir / FETCHED if vdir else None
    if not f or not f.exists():
        return {}
    with open(f, encoding="utf-8") as fh:
        return {r["file"]: r["why"] for r in csv.DictReader(fh, delimiter="\t")}


def why_kind(why):
    """A why without its numbers, for counting: 'backfilled: guess for p. 763' -> 'guess for'."""
    return re.sub(r"^backfilled: ", "", re.split(r" (?:p\. |image )?\d", why)[0])


def why_summary(vdir, top=3):
    """'12 cited, 30 second look for, 4 index (structure)': a volume's fetched.tsv counted by kind."""
    n = Counter(why_kind(w) for w in fetched(vdir).values())
    return ", ".join(f"{k} {w}" for w, k in n.most_common(top))


def get_image(v, n, floor, size="full", sub="", why=""):
    """Fetch image n of volume v into its folder (or sub/ at `size`), noting
    `why` in fetched.tsv; returns got, have, skip, full or errNNN."""
    if v.login or n < 1 or n > len(v.canvases()):
        return "skip"
    name = v.label(n) + ".jpg"
    out = v.dir / sub / name if sub else v.dir / name
    if sub and (v.dir / name).exists():
        return "have"
    out.parent.mkdir(exist_ok=True)
    if out.exists():
        return "have"
    if free_gb(v.root) < floor:
        return "full"
    url = f"https://lbiiif.riksarkivet.se/v2/arkis!{v.id}_{n:05d}/full/{size}/0/default.jpg"
    code, body = http(url)
    if code == 400 and size != "full":   # image narrower than the size asked: take it whole
        code, body = http(url.replace(f"/full/{size}/", "/full/full/"))
    if code == 200 and body[:2] == b"\xff\xd8":
        tmp = out.with_name(out.name + ".%d.part" % os.getpid())
        tmp.write_bytes(body)
        tmp.rename(out)
        note_fetch(v.dir, n, out, why or "unrecorded")
        time.sleep(1.0 if size == "full" else 0.5)
        return "got"
    if code == 401:
        v.login = True
        with open(v.root / "pending-login.tsv", "a", encoding="utf-8") as o:
            o.write(f"{v.id}\t{n}\t{v.dir.relative_to(v.root)}\n")
    log(v.root, "img", v.id, n, code, body[:80])
    time.sleep(1.0)
    return f"err{code}"


def get_manifest(v):
    code, body = http(f"https://lbiiif.riksarkivet.se/arkis!{v.id}/manifest")
    if code != 200:
        log(v.root, "manifest", v.id, code, body[:80])
        return code
    v.m = json.loads(body)
    v.place()
    (v.dir / "manifest.json.gz").write_bytes(gzip.compress(body))
    return code


def write_volume_md(v, years):
    md = v.meta()
    lines = [f"# {sv(v.m['label'])}", ""]
    lines += [f"- {k}: {val}" for k, val in md.items()]
    lines += [f"- Bilder: {len(v.canvases())}",
              f"- Bildvisning: https://sok.riksarkivet.se/bildvisning/{v.id}",
              f"- Citerade bilder: {', '.join(map(str, sorted(v.cites))) or '-'}",
              "- Citerade sidor utan bild (MyHeritage), bild enligt Riksarkivets"
              f" sidetikett: {', '.join(f'sida {p} → ' + (f'bild {n}' if n else 'ingen etikett') for p, n in sorted(v.paged().items())) or '-'}",
              "", "## Innehåll (struktur från Riksarkivet)", ""]
    for p, a, b in v.ranges():
        lines.append(f"- {' / '.join(p)}: bild {a}–{b}")
    (v.dir / "volume.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def only_volumes(vids, only):
    """The volumes among `vids` whose image-series id or the family's
    name for it ("Socken A I/8", volume_refs.csv's volume) contains one of
    the texts in `only`, case ignored; all of them without `only`. Stops
    when none does."""
    if not only:
        return list(vids)
    names = {}
    refs = DATA / "output/volume_refs.csv"
    for r in csv.DictReader(open(refs, encoding="utf-8")) if refs.exists() else ():
        if r["ra_images"]:
            names.setdefault(r["ra_images"], set()).add(r["volume"])
    texts = [t.lower() for t in only]
    out = [v for v in vids if any(t in x.lower() for t in texts for x in {v, *names.get(v, ())})]
    if not out:
        raise SystemExit(f"no volume of this family matches {', '.join(only)}")
    return out


def picks(vols, ph, pick):
    """[(volume, image, why)]: a phase's pick gives {image: why}, or images
    that take the phase's why (PHASE_WHY)."""
    jobs = []
    for v in vols:
        got = pick(v)
        jobs += [(v, n, why) for n, why in (got.items() if isinstance(got, dict)
                                             else ((n, PHASE_WHY.get(ph, f"phase {ph}")) for n in got))]
    return jobs


def fetch(root, phases, floor, only=()):
    cites, years = read_refs(root)   # volume.md lists every family's cited images
    # this family's volumes (those `only` names); public ones first within each phase, login-only ones after
    order = sorted(only_volumes(read_refs()[0], only), key=lambda v: (years[v][-4:] >= "1916", -sum(cites[v].values())))
    vols = [Vol(root, v, cites[v]) for v in order]
    tally = Counter()

    def report(ph):
        print(f"phase {ph}: {dict(tally)}", flush=True)
        log(root, "phase", ph, dict(tally))
        tally.clear()

    if 1 in phases:
        for v in vols:
            if v.load():
                write_volume_md(v, years)   # cited lists change with the tree
                tally["have"] += 1
                continue
            code = get_manifest(v)
            if code != 200:
                tally[f"err{code}"] += 1
                continue
            write_volume_md(v, years)
            tally["got"] += 1
            time.sleep(1.0)
        report(1)
        write_structure(root, vols)
    vols = [v for v in vols if v.m or v.load()]

    def run(ph, pick, **kw):
        """One pass: every volume's picks, counted first (what is not yet
        held), then fetched with k/N and an estimated end."""
        jobs = picks(vols, ph, pick)
        todo = [(v, n, why) for v, n, why in jobs if not held(v, n, kw.get("sub", ""))]
        print(time.strftime("%F %T"), f"phase {ph}: {len(todo)} to fetch of {len(jobs)} wanted "
              f"in {len({v.id for v, _, _ in todo})} volumes", flush=True)
        tally["have"] += len(jobs) - len(todo)
        t0 = time.time()
        for k, (v, n, why) in enumerate(todo, 1):
            r = get_image(v, n, floor, why=why, **kw)
            tally[r] += 1
            if r != "have" and r != "skip":
                rate = (time.time() - t0) / k
                print(time.strftime("%F %T"), f"phase {ph} {k}/{len(todo)}", r, v.dir.relative_to(root),
                      f"bild {n}", kw.get("sub", ""),
                      time.strftime("(done ~%H:%M)", time.localtime(time.time() + rate * (len(todo) - k))),
                      flush=True)
            if r == "full":
                report(ph)
                raise SystemExit(f"disk floor {floor} GB reached")
        report(ph)

    def scout(v):
        front = v.unpaginated()[0]
        spines = [n for n in front if is_spine(v, n)]
        return sorted(set(front[-3:]) | set(spines))

    wanted = {}
    if (root / "frontmatter.tsv").exists():
        for l in (root / "frontmatter.tsv").read_text(encoding="utf-8").splitlines()[1:]:
            f = l.split("\t")
            if f[5] == "index":
                wanted.setdefault(f[0], []).append(int(f[2]))

    def between(v):
        keep = v.cited() | set(index_pages(v))
        return range(min(keep), max(keep) + 1) if keep else []

    for ph in phases:   # in the order given
        if ph == 2:
            run(2, lambda v: sorted({1, 2, len(v.canvases())} - pruned(v.dir)))
        elif ph == 3:     # breadth first: every volume's sure images, then the looking around
            run("3a", lambda v: v.sure())
            run("3b", lambda v: {n: w for n, w in v.looks().items() if n not in pruned(v.dir)})
            run("3c", lambda v: {n + 1: f"after image {n}" for n in sorted(v.cited())
                                 if n + 1 not in v.cited() and n + 1 not in pruned(v.dir)})
        elif ph == 4:
            run(4, index_pages)
        elif ph == 5:
            run(5, between, size="200,", sub="thumbs")
        elif ph == 6:
            run(6, lambda v: sorted(set(scout(v)) - pruned(v.dir)), size="1000,", sub="scout")
        elif ph == 8:
            run(8, lambda v: wanted.get(v.id, []))
        elif ph == 7:
            run(7, lambda v: v.unpaginated()[1])


def pruned(vdir):
    """Image numbers trashed from a volume after their looking was done
    (its pruned.tsv, written by prune.py), for fetch to leave out."""
    f = vdir / "pruned.tsv" if vdir else None
    if not f or not f.exists():
        return set()
    with open(f, encoding="utf-8") as fh:
        return {int(r["image"]) for r in csv.DictReader(fh, delimiter="\t")}


def index_pages(v):
    return [n for p, a, b in v.ranges() if INDEX_RE.search(" ".join(p))
            for n in range(a, b + 1)]


def write_structure(root, vols):
    with open(root / "structure.tsv", "w", encoding="utf-8") as o:
        o.write("volume\treference\tarchive\tseries\tdates\timages\tsection\tfirst\tlast\n")
        for v in vols:
            if not v.m:
                continue
            md = v.meta()
            base = [v.id, md.get("Referenskod", ""), md.get("Arkiv", ""),
                    md.get("Serie", ""), md.get("Datering", ""), str(len(v.canvases()))]
            rs = list(v.ranges()) or [([], "", "")]
            for p, a, b in rs:
                o.write("\t".join(base + [" / ".join(p), str(a), str(b)]) + "\n")


def index(root):
    cites, years = read_refs(root)
    vols = [Vol(root, v, cites[v]) for v in cites]
    vols = [v for v in vols if v.load()]
    write_structure(root, vols)
    rows = ["# Arkivhylla", "", "| Arkiv | Volym | Bilder | Hämtade | Varför (fetched.tsv) |", "|---|---|---|---|---|"]
    for v in sorted(vols, key=lambda v: str(v.dir)):
        got = len(list(v.dir.glob("Bild *.jpg")))
        rel = v.dir.relative_to(root)
        rows.append(f"| {rel.parts[0]} | [{rel.parts[1]}](<{rel}/volume.md>) | {len(v.canvases())} | {got} | {why_summary(v.dir)} |")
    (root / "README.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(len(vols), "volumes indexed")


VISION_DIR = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "sg-vision"


def vision_exe():
    """vision.swift compiled once per version, shared by checkouts and shelves.

    Named by a hash of the source, not rebuilt on a checkout's new mtime:
    Vision prepares its models for each new binary (about 50 s on its first run)."""
    src = Path(__file__).with_name("vision.swift")
    exe = VISION_DIR / ("vision-" + hashlib.sha1(src.read_bytes()).hexdigest()[:12])
    if not exe.exists():
        VISION_DIR.mkdir(parents=True, exist_ok=True)
        tmp = exe.with_name(exe.name + ".%d.tmp" % os.getpid())
        subprocess.run(["swiftc", "-O", str(src), "-o", str(tmp)], check=True)
        tmp.rename(exe)
        for old in VISION_DIR.glob("vision-*"):
            if old != exe and not old.name.endswith(".tmp"):
                old.unlink()
    return exe


def vision(root, exe, img):
    """Vision text for one image into ocr/; the output path, or None."""
    out = img.parent / "ocr" / (img.stem + ".vision.tsv")
    if out.exists():
        return out
    out.parent.mkdir(exist_ok=True)
    r = subprocess.run([str(exe), str(img)], capture_output=True, text=True)
    if r.returncode:
        log(root, "ocr", img.relative_to(root), r.returncode, r.stderr[:80])
        return None
    tmp = out.with_name(out.name + ".%d.part" % os.getpid())
    tmp.write_text(r.stdout, encoding="utf-8")
    tmp.rename(out)
    return out


HTR_PY = Path.home() / ".cache/sg-htr-venv/bin/python"


def htr(root, flags):
    """The second pass: htr.py (TrOCR) in its own venv, offline, on ROOT."""
    if not HTR_PY.exists():
        raise SystemExit(f"no {HTR_PY}: set it up as in README.md (TrOCR)")
    env = dict(os.environ, HF_HUB_OFFLINE="1")
    cmd = [str(HTR_PY), str(Path(__file__).with_name("htr.py")), str(root), *flags]
    sys.exit(subprocess.run(cmd, env=env).returncode)


def ocr(root, follow):
    exe = vision_exe()
    idle = 0
    while True:
        done = 0
        for img in sorted(root.glob("*/*/Bild *.jpg")) + sorted(root.glob("*/*/scout/Bild *.jpg")):
            if (img.parent / "ocr" / (img.stem + ".vision.tsv")).exists():
                continue
            done += vision(root, exe, img) is not None
        print(time.strftime("%F %T"), "ocr", done, flush=True)
        if not follow:
            return
        idle = 0 if done else idle + 1
        if idle >= 144:
            return
        time.sleep(600)


def rush(root, url, floor):
    """One image now, from a viewer link (sok.riksarkivet.se/bildvisning/
    <id>_<n>, or an IIIF arkis!<id>_<n> URL): manifest and volume.md if
    new, the image full size, its Vision text. Stored as fetch and ocr do."""
    m = re.search(r"(?:bildvisning/|arkis!)(\w+?)_(\d+)", url)
    if not m:
        raise SystemExit("no <volume>_<image> in " + url)
    vid, n = m.group(1), int(m.group(2))
    cites, years = read_refs(root)
    v = Vol(root, vid, cites.get(vid, Counter()))
    if not v.load():
        code = get_manifest(v)
        if code != 200:
            raise SystemExit(f"manifest {vid}: HTTP {code} (401: login, cookie.txt)")
        write_volume_md(v, years)
    r = get_image(v, n, floor, why="rush: a viewer link")
    img = v.dir / (v.label(n) + ".jpg")
    if not img.exists():
        raise SystemExit(f"bild {n}: {r} (see log.tsv)")
    out = vision(root, vision_exe(), img)
    print(r, img.relative_to(root))
    if out:
        print(len(out.read_text(encoding="utf-8").splitlines()), "lines:", out.relative_to(root))


TARGET_RE = re.compile(r"\b(BEGIN|BÖRJAN|BORJAN|SLUT|END|FORTS|KONTROLL)\b|LÄN\b|\b(JAN|FEB|MAR|APR|MAY|MAJ|JUN|JUL|AUG|SEP|OCT|OKT|NOV|DEC) \d{1,2},? \d{4}")
CARD_RE = re.compile(r"\bSVAR\b|exponering|\bfax\b|\btel:|volymnummer|kamera:|imagelink|riksarkivet|skannad av", re.I)
FORM_RE = re.compile(r"barnhus|folkmängd|kassor|förvaltare", re.I)
TITLE_RE = re.compile(r"församlingsbok|husförhörs|\bbok\b", re.I)


def is_spine(v, n):
    c = v.canvases()[n - 1]
    return c.get("width", 0) > 2.5 * max(1, c.get("height", 1))


def classify(lines):
    """Vision lines [(x, y, w, h, text)] of an unpaginated image -> kind."""
    text = " ".join(t for *_, t in lines)
    hs = sorted(h for _, _, _, h, _ in lines)
    dig = sum(any(ch.isdigit() for ch in t) for *_, t in lines)
    if TARGET_RE.search(text) or CARD_RE.search(text) or (hs and hs[-1] > 0.3):
        return "target"
    if FORM_RE.search(text):
        return "form"
    if TITLE_RE.search(" ".join(t for *_, t in lines[:3])) and len(lines) <= 12:
        return "cover"
    if len(lines) >= 15 and dig >= 0.4 * len(lines):
        return "index"
    if 1 <= len(lines) <= 6:
        return "cover"
    return "other" if lines else "blank"


def frontmatter(root):
    cites, years = read_refs(root)
    rows = []
    for vid in cites:
        v = Vol(root, vid, cites[vid])
        if not v.load():
            continue
        front, inner = v.unpaginated()
        for n in front + inner:
            tsv = v.dir / "ocr" / (v.label(n) + ".vision.tsv")
            if not tsv.exists():
                tsv = v.dir / "scout" / "ocr" / (v.label(n) + ".vision.tsv")
            if not tsv.exists():
                continue
            lines = []
            for l in tsv.read_text(encoding="utf-8").splitlines():
                b, _, c = l.partition("\t")
                lines.append((*map(float, b.split()), c.split("|")[0]))
            top = " / ".join(t for *_, t in sorted(lines, key=lambda x: -x[3])[:3])
            rows.append([vid, v.meta().get("Referenskod", ""), str(n),
                         "front" if n in front else "inner", str(len(lines)),
                         "spine" if is_spine(v, n) else classify(lines), top.replace("\t", " ")])
    with open(root / "frontmatter.tsv", "w", encoding="utf-8") as o:
        o.write("volume\treference\timage\twhere\tlines\tkind\ttop text\n")
        o.writelines("\t".join(r) + "\n" for r in rows)
    print(Counter(r[5] for r in rows))


def read_numbers(tsv):
    """Numbers in the outer top corners of a page, and a number standing
    alone in the bottom band (some books write it there, under each side
    of a spread), years left out: [(number, left half?)]."""
    out = []
    for line in open(tsv, encoding="utf-8"):
        box, _, text = line.rstrip("\n").partition("\t")
        x, y, w, h = map(float, box.split())
        cx = x + w / 2
        text = text.split("  ")[0].rsplit("|", 1)[0]
        if y < 0.12 and (cx < 0.2 or cx > 0.8):
            nums = re.findall(r"\b\d{1,4}\b", text)
        elif y > 0.92:
            nums = re.findall(r"^\s*(\d{1,4})\.?\s*$", text)
        else:
            continue
        out += [(int(m), cx < 0.5) for m in nums if not 1500 <= int(m) <= 2000]
    return out


def pages(root):
    """pages.tsv: the page number written on each held image, fitted per
    volume from the numbers read in the top band. Each number votes for a
    line page = k * image + b (k 1 for one page an image, 2 for a spread,
    left page from the left half); runs of two or more images that agree
    win, so a single misreading is outvoted. Images between a run's first
    and last image get the fitted number even when nothing was read, from
    the strongest run, but never a page number a run read on another image."""
    rows = []
    for vd in sorted(p for p in root.glob("*/*") if (p / "manifest.json.gz").exists()):
        seen = {}
        for tsv in list(vd.glob("ocr/Bild *.vision.tsv")) + list(vd.glob("scout/ocr/Bild *.vision.tsv")):
            n = int(re.match(r"Bild (\d+)", tsv.name).group(1))
            m = re.search(r"Sida (\d+)", tsv.name)
            if n not in seen or tsv.parent.parent == vd:
                seen[n] = (m and int(m.group(1)), read_numbers(tsv))
        votes = {}
        for n, (_, nums) in seen.items():
            for c, left in nums:
                for k in (1, 2):
                    b = c - k * n - (0 if k == 1 or left else 1)
                    votes.setdefault((k, b), set()).add(n)
        runs, used = [], set()
        for (k, b), imgs in sorted(votes.items(), key=lambda kv: -len(kv[1])):
            imgs = imgs - used
            if len(imgs) < 2:
                break
            runs.append((k, b, imgs))
            used |= imgs
        # page -> the image it was read on, in a run or as Riksarkivet's label
        held = {k * i + b: i for k, b, imgs in reversed(runs) for i in imgs}
        confirmed = {i: lab for i, (lab, nums) in seen.items() if lab and any(c == lab for c, _ in nums)}
        held.update({lab: i for i, lab in confirmed.items()})

        def spans(k, b, imgs, n):
            """n is read in the run, or no confirmed label between the run's
            images either side of n contradicts the run."""
            if n in imgs:
                return True
            lo, hi = max(i for i in imgs if i < n), min(i for i in imgs if i > n)
            return not any(lo < m < hi and lab not in (k * m + b, k * m + b + k - 1)
                           for m, lab in confirmed.items())

        for n in sorted(seen):
            label, nums = seen[n]
            # the strongest run spanning n, unless its page was read on another image
            fit = [(k, b, imgs) for k, b, imgs in runs if min(imgs) <= n <= max(imgs)][:1]
            fit = [(k, b) for k, b, imgs in fit if spans(k, b, imgs, n)
                   and (n in imgs or held.get(k * n + b, n) == n)]
            page, verdict = "", "unread"
            if label and any(c == label for c, _ in nums):
                page, verdict = str(label), "agrees"
            elif fit:
                k, b = fit[0]
                page = str(k * n + b) + ("-%d" % (k * n + b + 1) if k == 2 else "")
                first = k * n + b
                read = any(c in (first, first + k - 1) for c, _ in nums)
                verdict = ("no label" if not label else "agrees" if label in (first, first + k - 1)
                           else "label differs") + \
                          ("" if read else ", fitted")
            elif nums:
                verdict = "read, no run"
            rows.append((vd.name.rsplit(" ", 1)[-1], n, label or "", page, verdict,
                         " ".join(str(c) for c, _ in nums[:6])))
    with open(root / "pages.tsv", "w", encoding="utf-8") as o:
        o.write("volume\timage\tra_label\twritten\tverdict\tnumbers_read\n")
        o.writelines("\t".join(map(str, r)) + "\n" for r in rows)
    print(Counter(r[4] for r in rows))


if __name__ == "__main__":
    need_family()
    a = sys.argv[1:]
    if not a or a[0] not in ("fetch", "rush", "index", "ocr", "htr", "frontmatter", "pages", "prune", "why"):
        raise SystemExit(__doc__)

    def opt(k, d):
        return a[a.index(k) + 1] if k in a else d
    root = Path(opt("--root", ROOT))
    root.mkdir(parents=True, exist_ok=True)
    if (root / "cookie.txt").exists():
        COOKIE = (root / "cookie.txt").read_text().strip()
    if a[0] == "rush":
        rush(root, a[1], float(opt("--floor-gb", "15")))
    elif a[0] == "index":
        index(root)
    elif a[0] == "frontmatter":
        frontmatter(root)
    elif a[0] == "pages":
        pages(root)
    elif a[0] == "why":
        import provenance
        provenance.run(root, "--backfill" in a)
    elif a[0] == "prune":
        import prune
        prune.prune(root, families(root), "--apply" in a, Path(opt("--trash", "")) if "--trash" in a else None)
    elif a[0] == "ocr":
        ocr(root, "--follow" in a)
    elif a[0] == "htr":
        htr(root, [x for i, x in enumerate(a[1:], 1)
                   if x != "--root" and a[i - 1] != "--root"])
    else:
        fetch(root, [int(x) for x in opt("--phases", "1,3,4,6").split(",")],
              float(opt("--floor-gb", "15")), [x for x in opt("--only", "").split(",") if x])
