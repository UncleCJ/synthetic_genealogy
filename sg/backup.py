"""Which hand-kept private files changed since they were last backed up.

Tracks the Drive-folder backup: what was backed up, with which checksum, and
what has changed since. What is backed up, and where it goes: docs/privacy-workflow.md,
"Backing up the private side" (family.toml, data/notes/**, the store's edit
files, PRIVATE_NOTES.md, and for reading only the small Markdown reports
and docs/concepts.md, glossary.md, decisions.md, roadmap.md and
CHANGELOG.md).

    sg backup status    # new / changed / unchanged since the last backup
    sg backup mark      # record the current files as backed up
    sg backup mark FILE # ... only these

    sg backup snapshot          # output/ + notes/ as one dated zip
    sg backup snapshot --input  # ... and the downloads in input/ too
    sg backup snapshot --archive  # ... and the family's cited shelf volumes
    sg backup snapshot --archive --cited  # ... only their cited images
    sg backup snapshot --to DIR

A snapshot is for reading the results elsewhere, not the backup of record. It is
written to --to, else `[backup] snapshot_dir` in family.toml, else
data/snapshots/. On the other computer unzip it and run
`python3 serve.py --dir .` inside the unzipped folder. The record of the last backup is
data/cache/backup_state.json (private); the upload itself is done by hand or
through the Drive connector.
"""
import hashlib
import json
import os
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from sg.common import config

ROOT = config.ROOT
# Rebuilt reports copied to Drive for reading (small Markdown only).
REPORTS = ("revelations.md", "prospects.md", "relationship_check.md",
           "icw_report.md", "errata_report.md")
# Public docs copied beside PRIVATE_NOTES.md for claude.ai chats.
DOCS = ("docs/concepts.md", "docs/glossary.md", "docs/decisions.md",
        "docs/roadmap.md", "CHANGELOG.md")


def files(cfg):
    D = Path(cfg["data_dir"])
    # the config actually loaded: FAMILY_CONFIG names another family's
    # family.toml, backed up to that family's own folder
    other = os.environ.get("FAMILY_CONFIG")
    out = {"family.toml": (Path(other) if other else ROOT / "family.toml", "config")}
    if not other and (ROOT / "PRIVATE_NOTES.md").exists():
        out["PRIVATE_NOTES.md"] = (ROOT / "PRIVATE_NOTES.md", "Claude")
    if not other:   # public docs, copied for chats that cannot reach GitHub
        for name in DOCS:
            out[name] = (ROOT / name, "Claude")
    notes = D / "notes"
    if notes.is_dir():
        for p in sorted(notes.rglob("*")):
            if p.is_file() and p.name not in ("INDEX.md", ".DS_Store"):
                rel = p.relative_to(D)
                out[str(rel)] = (p, str(Path(*rel.parts[:-1])))
    for name in ("tree_edits.json", "tree_notes.md"):
        p = D / "store" / name
        if p.exists():
            out[f"store/{name}"] = (p, "store")
    for name in REPORTS:
        p = D / "output" / name
        if p.exists():
            out[f"output/{name}"] = (p, "reports")
    return out


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def state_path(cfg):
    return Path(cfg["data_dir"]) / "cache" / "backup_state.json"


def load_state(cfg):
    p = state_path(cfg)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def status(cfg):
    st = load_state(cfg)
    rows = []
    for key, (p, folder) in files(cfg).items():
        old = st.get(key, {}).get("sha256")
        kind = "new" if old is None else ("changed" if old != sha(p) else "unchanged")
        rows.append((kind, key, folder, p.stat().st_size, st.get(key, {}).get("at", "")))
    for key in st:
        if key not in files(cfg):
            rows.append(("gone locally", key, st[key].get("folder", ""), 0, st[key].get("at", "")))
    return rows


def mark(cfg, only=None):
    st = load_state(cfg)
    now = datetime.now().isoformat(timespec="minutes")
    for key, (p, folder) in files(cfg).items():
        if only and key not in only and str(p) not in only:
            continue
        st[key] = dict(sha256=sha(p), size=p.stat().st_size, folder=folder, at=now)
    state_path(cfg).parent.mkdir(parents=True, exist_ok=True)
    state_path(cfg).write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8")
    return len(st)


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


def _add_script(z, name, text, executable=False):
    info = zipfile.ZipInfo(name, date_time=datetime.now().timetuple()[:6])
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = (0o100755 if executable else 0o100644) << 16
    z.writestr(info, text)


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


def shelf_parts(D, cited_only=False):
    """([(file, name in archive/)], ids of the volumes held back): the shelf's volumes
    this family cites (output/volume_refs.csv's ra_images; a shelf shared
    between families holds others' too), with their images, OCR and notes,
    and the shelf's public structure. Held back: the pages and their text
    of a volume whose years end within OPEN_AFTER years, which are behind
    Riksarkivet's login and stay private, whoever fetched them; its
    catalogue (volume.md, manifest) goes. Never the cookie or the logs.
    With cited_only, of the images (and their text) only those a citation
    points at (cited_images); no thumbnails or scouted covers."""
    root, refs = D / "archive", D / "output" / "volume_refs.csv"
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


def _family_page(cfg, private):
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


def _without_private(p, rel, private):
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


def snapshot(cfg, with_input=False, to=None, with_archive=False, cited_only=False):
    """Zip output/ (at the top), notes/ (as notes/), serve.py and its
    launchers (view.cmd, view.sh); with with_input also input/ (as
    input/), with with_archive the family's shelf (as archive/,
    shelf_parts; with cited_only its cited images only). Returns the zip's path and the number of files."""
    D = Path(cfg["data_dir"])
    dest = Path(to or cfg.get("backup", {}).get("snapshot_dir") or D / "snapshots").expanduser()
    dest.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    kind = "output" + ("+input" if with_input else "") + ("+cited" if with_archive and cited_only else "+archive" if with_archive else "")
    zp = dest / f"synthetic_genealogy_{kind}_{stamp}.zip"
    parts = [(D / "output", ""), (D / "notes", "notes/")] + ([(D / "input", "input/")] if with_input else [])
    tmp = zp.with_suffix(".zip.part")           # a synced folder never sees half a zip
    n = 0
    private = recent_volumes(D)
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for src, prefix in parts:
            if not src.is_dir():
                continue
            for p in sorted(src.rglob("*")):
                if p.is_file() and p.name != ".DS_Store":
                    rel = p.relative_to(src).as_posix()
                    kept = _without_private(p, rel, private) if prefix == "" and private else None
                    if kept is not None:
                        z.writestr(prefix + rel, kept)
                    elif prefix == "" and rel == "family.html" and private:
                        z.writestr("family.html", _family_page(cfg, private))
                    else:
                        z.write(p, prefix + rel)
                    n += 1
        if with_archive:
            files, held_back = shelf_parts(D, cited_only)
            for p, name in files:
                z.write(p, "archive/" + name, zipfile.ZIP_STORED if p.suffix == ".jpg" else zipfile.ZIP_DEFLATED)
            z.writestr("archive/held-back.tsv", "".join(v + "\n" for v in held_back))
            n += len(files) + 1
            print(f"archive: {len(files)} files; {len(held_back)} volume(s) within {OPEN_AFTER} years held back")
        z.write(Path(__file__).with_name("serve.py"), "serve.py")
        _add_script(z, "view.cmd", VIEW_CMD)
        _add_script(z, "view.sh", VIEW_SH, executable=True)
        z.writestr("README.txt", f"synthetic_genealogy snapshot, {stamp}. Private: names and DNA results.\n\n"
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
    tmp.replace(zp)
    return zp, n


def _main(argv):
    cfg = config.load()
    cmd = argv[0] if argv else "status"
    if cmd == "status":
        rows = status(cfg)
        todo = [r for r in rows if r[0] != "unchanged"]
        for kind, key, folder, size, at in sorted(rows, key=lambda r: (r[0] == "unchanged", r[1])):
            print(f"{kind:13} {key:55} -> {folder:16} {size:7} {('last ' + at) if at else ''}")
        print(f"{len(todo)} to back up, {len(rows) - len(todo)} unchanged")
    elif cmd == "snapshot":
        to = argv[argv.index("--to") + 1] if "--to" in argv[:-1] else None
        if argv[-1:] == ["--to"]:
            raise SystemExit("snapshot --to needs a folder")
        zp, n = snapshot(cfg, "--input" in argv, to, "--archive" in argv, "--cited" in argv)
        print(f"wrote {zp} ({n} files, {zp.stat().st_size / 1e6:.0f} MB)")
    elif cmd == "mark":
        print(f"recorded {mark(cfg, set(argv[1:]) or None)} files as backed up")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    _main(sys.argv[1:])
