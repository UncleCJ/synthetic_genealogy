"""A build of the views for an audience: which files, and which rows of
them, a reader may see (docs/decisions.md, "audience"; docs/data.md).

    sg site --for contributor --to DIR [--archive [--cited]] [--input]

writes the folder a snapshot zips (`sg backup snapshot`), ready for
`python3 serve.py --dir DIR` or any static server. The maintainer's own
build is data/output itself, served by `sg serve`.

The three rules, declared here together:

| Rule | Keeps out | me | contributor | public |
|---|---|---|---|---|
| licence | pages of a volume whose years end within OPEN_AFTER years (Riksarkivet's login), and the text read from them (READ_TABLES, the family page's hints) | kept | out | out |
| living | anything dated within OPEN_AFTER years; people born then become placeholders (siblings, the proband's chain) or go (decisions.md) | kept | kept | out |
| DNA | segments, matches, who matches whom, paintings | kept | kept | out |

Rows are kept out by the tables that carry them (READ_TABLES names each
table of read text and the columns to blank); an output table of read
text (`*_read.tsv`) not declared there stops the build, so a new one
cannot slip through. The living and DNA rules apply to the public build's home, family,
geography and archives pages (sg/public.py, decisions.md "The public
build's rule"); the DNA views, reports and work list are never in it.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

from sg.common import config, status, version

AUDIENCES = ("me", "contributor", "public")


# Double-click launchers in a snapshot: serve.py on the folder, browser
# opened. serve.py needs only Python; uv brings one (installed per user,
# no admin), else a Python already there. CRLF for cmd.exe.
VIEW_CMD = "\r\n".join([
    "@echo off",
    "rem Browse this snapshot: serve.py on this folder, then the browser opens.",
    "cd /d \"%~dp0\"",
    "where uv >nul 2>nul && (uv run --no-project python serve.py --dir . & goto :end)",
    "where py >nul 2>nul && (py -3 serve.py --dir . & goto :end)",
    "echo Python is needed. Install uv once (no admin needed), then run this again:",
    "echo     winget install --id=astral-sh.uv -e",
    "echo winget asks you to agree to its sources' terms (the Microsoft Store's):",
    "echo answer Y. It may add Microsoft's Visual C++ runtime. When it says the",
    "echo Path changed, close the window and double-click view.cmd again.",
    ":end",
    "pause", ""])
VIEW_SH = "\n".join([
    "#!/bin/sh",
    "# Browse this snapshot: serve.py on this folder, then the browser opens.",
    "cd \"$(dirname \"$0\")\" || exit 1",
    "if command -v uv >/dev/null 2>&1; then exec uv run --no-project python serve.py --dir .; fi",
    "exec python3 serve.py --dir .", ""])


OPEN_AFTER = 110      # Riksarkivet: records this old are open; younger ones need a login


def cited_images(D):
    """{(image series, image)} the family's citations point at: a citation's
    own image in the volume's series, the shelf's image for its page, and
    the image the citation check read (output/citations_read.tsv)."""
    import csv
    out = set()
    with open(D / "output" / "volume_refs.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            v = r.get("ra_images") or ""
            n = r["image_no"] if r.get("image_no") and r.get("image_id") == v else r.get("shelf_image") or ""
            if v and n.isdigit():
                out.add((v, int(n)))
    checks = D / "output" / "citations_read.tsv"
    if checks.exists():
        with open(checks, encoding="utf-8") as f:
            out |= {(r["vid"], int(r["image"])) for r in csv.DictReader(f, delimiter="\t") if r["image"].isdigit()}
    return out


def shelf_parts(D, cited_only=False, root=None):
    """([(file, name in archive/)], ids of the volumes held back): the shelf's volumes
    this family cites (output/volume_refs.csv's ra_images; a shelf shared
    between families holds others' too), with their images, OCR and notes,
    and the shelf's public structure. Held back: the pages and their text
    of a volume whose years end within OPEN_AFTER years, which are behind
    Riksarkivet's login and stay private, whoever fetched them; its
    catalogue (volume.md, manifest) goes. Never the cookie or the logs.
    With cited_only, of the images (and their text) only those a citation
    points at (cited_images); no thumbnails or scouted covers."""
    root, refs = root or D / "archive", D / "output" / "volume_refs.csv"
    if not root.is_dir() or not refs.exists():
        return [], []
    import csv
    import re
    with open(refs, encoding="utf-8") as f:
        cited = {r["ra_images"] for r in csv.DictReader(f) if r.get("ra_images")}
    last_open = datetime.now().year - OPEN_AFTER
    want = cited_images(D) if cited_only else set()
    files, held_back = [], []
    for vol in sorted(root.glob("*/*/")):
        if vol.name.rsplit(" ", 1)[-1] not in cited:
            continue
        years = re.findall(r"\((\d{4})(?:-(\d{4}))?\)", vol.name)
        recent = not years or int(years[-1][1] or years[-1][0]) > last_open
        vid = vol.name.rsplit(" ", 1)[-1]
        if recent:                    # its catalogue only; held-back.tsv lets the views mark it 🔒
            held_back.append(vid)
        for p in sorted(vol.rglob("*")):
            if not p.is_file() or p.name == ".DS_Store":
                continue
            page = p.name.startswith("Bild ") and p.name[5:9].isdigit()
            if recent and p.name not in ("volume.md", "manifest.json.gz"):
                continue
            if cited_only and page and (p.parent.name in ("thumbs", "scout") or (vid, int(p.name[5:9])) not in want):
                continue
            files.append((p, p.relative_to(root).as_posix()))
    for name in ("structure.tsv", "pending-login.tsv"):
        if (root / name).exists():
            files.append((root / name, name))
    return files, held_back


def family_page(cfg, private):
    """family.html built again without the read text of private volumes."""
    import tempfile
    from sg.views import familyview
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "family.html"
        familyview.build(cfg, path, private)
        return path.read_bytes()


def recent_volumes(D):
    """Names and image-series ids of the cited volumes whose years end within
    OPEN_AFTER years (volume_refs.csv): behind Riksarkivet's login, their
    pages and what was read from them stay out of a snapshot."""
    import csv
    import re
    refs = D / "output" / "volume_refs.csv"
    if not refs.exists():
        return set()
    last_open = datetime.now().year - OPEN_AFTER
    out = set()
    with open(refs, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            years = re.findall(r"\d{4}", r.get("years") or "")
            if r.get("volume") and years and int(years[-1]) > last_open:
                out |= {r["volume"], r.get("ra_images") or r["volume"]}
    return out


# output tables holding text read from the pages (rows.py): a row of a
# recent volume is dropped, or for the citation check keeps its verdict
READ_TABLES = {"citations_read.tsv": ("name_read", "farm_read"), "households_read.tsv": None,
               "moves_read.tsv": None, "remarks_read.tsv": None, "review/citations.tsv": None}


def without_private(p, rel, private):
    """The bytes of an output file for a snapshot: a READ_TABLES table
    without the read text of private volumes; None for any other file."""
    if rel not in READ_TABLES:
        return None
    import csv
    import io
    blank = READ_TABLES[rel]
    with open(p, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    if not rows:
        return None
    out = io.StringIO()
    w = csv.DictWriter(out, rows[0].keys(), delimiter="\t", quoting=csv.QUOTE_NONE,
                       escapechar="\\", lineterminator="\n")
    w.writeheader()
    for r in rows:
        vol = r.get("volume") or (r.get("key", "").split(" ") + ["", ""])[1]
        if vol in private:
            if not blank:
                continue
            r = {**r, **{k: "" for k in blank}}
        w.writerow(r)
    return out.getvalue().encode("utf-8")


Entry = tuple[str, "Path | bytes", bool]     # name in the build, its file or bytes, executable


def readme(stamp: str, with_input: bool, with_archive: bool) -> str:
    return (f"synthetic_genealogy build for a contributor, {stamp}. Private: names and DNA results.\n\n"
            "Browse:  double-click view.cmd (Windows), or run ./view.sh (macOS, Linux);\n"
            "         by hand: python3 serve.py --dir .   (then http://127.0.0.1:8000)\n"
            "Needs Python, or uv, which brings its own (per user, no admin):\n"
            "         winget install --id=astral-sh.uv -e   (Windows; in PowerShell or a\n"
            "         command prompt. winget asks you to agree to its sources' terms: answer\n"
            "         Y. It may add Microsoft's Visual C++ runtime. Then close that window\n"
            "         and double-click view.cmd again, as uv is found from a new one.)\n"
            "         https://docs.astral.sh/uv/   (other systems)\n"
            "The maps need the internet and the page served this way, not opened as a file.\n"
            "The pipeline's outputs are at the top, the hand-kept notes in notes/"
            + (", the downloads as received in input/" if with_input else "")
            + (", the cited archive volumes in archive/ (Riksarkivet's images, open"
               f" records older than {OPEN_AFTER} years)" if with_archive else "") + ".\n")


def undeclared_read_tables(out: Path) -> list[str]:
    """Output tables of text read from pages (*_read.tsv) that READ_TABLES
    does not declare: the licence rule cannot filter them, so a build stops."""
    return sorted(p.relative_to(out).as_posix() for p in out.rglob("*_read.tsv")
                  if p.relative_to(out).as_posix() not in READ_TABLES)


def entries(cfg, audience: str = "contributor", with_input: bool = False, with_archive: bool = False,
            cited_only: bool = False, stamp: str | None = None) -> Iterator[Entry]:
    """What a build for the audience holds: output/ at the top, notes/,
    input/ and the family's shelf as archive/ on request, serve.py with
    its launchers and a README. The licence rule applies to a contributor:
    read text of recent volumes left out, their pages held back."""
    if audience not in AUDIENCES:
        raise SystemExit(f"audience {audience!r}: one of {', '.join(AUDIENCES)}")
    if audience == "public":
        yield from public_entries(cfg)
        return
    D = Path(cfg["data_dir"])
    stray = undeclared_read_tables(D / "output")
    if stray and audience != "me":
        raise SystemExit("read text the licence rule does not know (declare it in site.READ_TABLES): "
                         + ", ".join(stray))
    private = recent_volumes(D) if audience != "me" else set()
    parts = [(D / "output", ""), (D / "notes", "notes/")] + ([(D / "input", "input/")] if with_input else [])
    for src, prefix in parts:
        if not src.is_dir():
            continue
        for p in sorted(src.rglob("*")):
            if not p.is_file() or p.name == ".DS_Store":
                continue
            rel = p.relative_to(src).as_posix()
            kept = without_private(p, rel, private) if prefix == "" and private else None
            if kept is not None:
                yield prefix + rel, kept, False
            elif prefix == "" and rel == "family.html" and private:
                yield "family.html", family_page(cfg, private), False
            else:
                yield prefix + rel, p, False
    if with_archive:
        files, held_back = shelf_parts(D, cited_only, config.shelf(cfg))
        for p, name in files:
            yield "archive/" + name, p, False
        yield "archive/held-back.tsv", "".join(v + "\n" for v in held_back).encode(), False
        print(f"archive: {len(files)} files; {len(held_back)} volume(s) within {OPEN_AFTER} years held back")
    yield "serve.py", Path(__file__).with_name("serve.py"), False
    yield "view.cmd", VIEW_CMD.encode(), False
    yield "view.sh", VIEW_SH.encode(), True
    stamp = stamp or datetime.now().strftime("%Y-%m-%d_%H%M")
    yield "README.txt", readme(stamp, with_input, with_archive).encode(), False


PUBLIC_VIEWS = {"index.html", "family.html", "geography.html", "archives.html"}   # the pages the public rule covers
RA_VIEWER = "https://sok.riksarkivet.se/bildvisning/"
_HOME_FILES = re.compile(r'<p><a href="outputs\.html">.*?</p>')   # the home page's links to local files


def _public_page(html: str) -> bytes:
    """A page without links to the views and files a public build lacks."""
    from sg.views import viewkit
    for f, _ in viewkit.VIEWS:
        if f not in PUBLIC_VIEWS:
            html = re.sub(rf'<a href="{re.escape(f)}"( class="on")?>[^<]*</a>', "", html)
    return _HOME_FILES.sub("", html).encode()


def public_entries(cfg) -> Iterator[Entry]:
    """The public build (decisions.md, "The public build's rule"): the home,
    family, geography and archives pages with sg/public.py's rule applied to
    their data, and the old maps that pass it; refused when the data still
    mentions a later year or a tainted word."""
    import tempfile
    from sg import public, taint
    from sg.views import familyview, homeview, viewkit
    last = datetime.now().year - OPEN_AFTER
    D = Path(cfg["data_dir"])
    out = D / "output"
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "family.html"
        full = familyview.build(cfg, path, recent_volumes(D))
        fam = public.family(full, last)
        familyview.write(path, fam)
        family_html = path.read_text(encoding="utf-8")
    open_, _ = public.plan(full, last)
    home = public.home(homeview.collect(cfg, out), fam, PUBLIC_VIEWS, last)
    pages = {"index.html": (homeview.page(home), home), "family.html": (family_html, fam)}
    for name, rule in (("geography.html", public.geography), ("archives.html", public.archives)):
        if (out / name).exists():
            head, data, tail = viewkit.embedded((out / name).read_text(encoding="utf-8"))
            data = rule(data, open_, last)
            pages[name] = (head + viewkit.pack_data(data) + tail, data)
    dd = cfg["data_dir"]
    maps = (dd.layer("cache") if hasattr(dd, "layer") else D / "cache") / "maps"
    layers, by_place = public.old_maps(
        json.loads((maps / "maps.json").read_text(encoding="utf-8")) if (maps / "maps.json").exists() else [],
        json.loads((maps / "oldmaps.json").read_text(encoding="utf-8")) if (maps / "oldmaps.json").exists() else {},
        last, RA_VIEWER)
    # parish names carry their own history ("före 1943 Svedvi"), not a
    # person's; geography's steps are pairs of row numbers, not years
    problems = [p for name, (_, data) in pages.items()
                for p in public.verify({k: v for k, v in data.items() if k not in ("parishes", "steps")}, last, name)]
    problems += public.verify([layers, by_place], last, "maps")
    words = taint.terms(cfg)
    for name, (_, data) in pages.items():
        text = json.dumps(data, ensure_ascii=False).split("],")
        problems += sorted({f"{name}: tainted: {w}" for *_, w in taint.hits(((name, i, t) for i, t in enumerate(text)), words)})
    if problems:
        raise SystemExit("public build refused:\n  " + "\n  ".join(problems))
    named = sum(1 for r in fam["people"] if not r[0].startswith("x"))
    print(f"public: {named} people open, {len(fam['people']) - named} placeholders, nothing after {last}")
    for name, (html, _) in pages.items():
        yield name, _public_page(html), False
    images = {m["img"] for m in layers} | {e["thumb"] for es in by_place.values() for e in es if e.get("thumb")}
    for img in sorted(images):
        if (maps / img).exists():
            yield "maps/" + img, maps / img, False
    yield "maps/maps.json", json.dumps(layers, ensure_ascii=False, indent=1).encode(), False
    yield "maps/oldmaps.json", json.dumps(by_place, ensure_ascii=False, indent=0).encode(), False
    print(f"public: {len(pages)} pages, {len(layers)} map layers and {len(by_place)} places' old maps")


def write(cfg, to: str | Path, audience: str = "contributor", **kw) -> int:
    """The build as a folder (emptied first if it holds an earlier build):
    files hard-linked where the disk allows, else copied. Returns the count."""
    dest = Path(to).expanduser().resolve()
    data = Path(cfg["data_dir"]).resolve()
    if dest == data or data in dest.parents and dest.parent != data / "snapshots":
        raise SystemExit(f"{dest}: inside the data folder; build elsewhere (or under snapshots/)")
    if dest.exists() and any(dest.iterdir()):
        if not (dest / "serve.py").exists():
            raise SystemExit(f"{dest}: not empty and not an earlier build")
        shutil.rmtree(dest)
    n = 0
    for name, src, executable in entries(cfg, audience, **kw):
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(src, bytes):
            target.write_bytes(src)
        else:
            try:
                os.link(src, target)
            except OSError:
                shutil.copy2(src, target)
        if executable:
            target.chmod(0o755)
        n += 1
    return n


def pinned_or_refuse(out: Path) -> None:
    """A public build's pages link to the code that made them, so its commit
    must be on GitHub: this checkout's, and that of the pipeline run whose
    pages it reuses (BUILD.json)."""
    v = version.current()
    if not v.pinned:
        status.fail(f"public build refused: this checkout's commit ({v.label}) is not on GitHub, "
                    "so the pages' source links would not show the code that made them",
                    "push it, then build again")
    record = out / "BUILD.json"
    code = json.loads(record.read_text(encoding="utf-8")).get("code", {}) if record.exists() else {}
    if code and not code.get("pinned"):
        status.fail(f"public build refused: the pipeline output was made by {code.get('label')}, "
                    "whose commit is not on GitHub",
                    "push that commit, or run the pipeline again from pushed code (sg pipeline --all volumes)")


def _main(argv: list[str]) -> None:
    def opt(flag: str) -> str | None:
        return argv[argv.index(flag) + 1] if flag in argv[:-1] else None
    to, audience = opt("--to"), opt("--for") or "contributor"
    if not to:
        raise SystemExit(__doc__)
    if audience == "public":
        pinned_or_refuse(config.load()["data_dir"].layer("output"))
    n = write(config.load(), to, audience, with_input="--input" in argv,
              with_archive="--archive" in argv, cited_only="--cited" in argv)
    how = ("open index.html, or publish the folder (GitHub Pages)" if audience == "public"
           else f"python3 serve.py --dir {to}")
    print(f"wrote {n} files to {Path(to).expanduser()} for {audience}; browse: {how}")


if __name__ == "__main__":
    _main(sys.argv[1:])
