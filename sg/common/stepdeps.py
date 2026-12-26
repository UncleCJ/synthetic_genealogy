"""What a pipeline step read, so an unchanged step can be skipped.

pipeline.py runs each step through `python3 -m sg.common.stepdeps TRACE --
CMD...`: an audit hook notes every file the step opens, every folder it
lists, every database it connects to and the repository's modules it
imports, and writes them to TRACE when the step ends. After a step succeeds
the pipeline keeps a fingerprint of those inputs (size, mtime, sha256) and
the files it wrote in `output/.pipeline_steps.json`; next run a step whose
command is the same, whose inputs have the same content and whose outputs
still exist is skipped. Content, not mtime, decides: a step that rewrites the
same bytes does not make the steps after it run.

The record sits in the data folder, which every checkout (the main one and
each worktree) shares, so files in the repository are kept relative to it
("repo:sg/..."), and checked against the checkout running now; data files
and the family config are kept absolute.

Unvalidated edges: reads outside Python (a subprocess, a C library opening
files itself), web answers not kept in a cache file, and a file whose
absence a step only tested with exists() are not seen; `--all` reruns
everything.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import runpy
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, NotRequired, TypeAlias, TypedDict

from sg.common import atomic, webcache
from sg.common.config import ROOT, Config

MANIFEST = ".pipeline_steps.json"
REPO = "repo:"      # a key relative to the running checkout's root
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC

FileStamp: TypeAlias = list[Any]     # [size, mtime_ns, sha256]: a list, as JSON keeps it


class Trace(TypedDict):
    """What a step touched, as _trace writes it."""
    reads: list[str]
    writes: list[str]
    dirs: list[str]


class Step(TypedDict):
    """A step's entry in the manifest; the keys are record keys (_ours)."""
    inputs: dict[str, FileStamp | None]
    dirs: dict[str, str | None]          # folder -> hash of its listing
    outputs: list[str]
    cmd: NotRequired[list[str]]          # added by pipeline.py, with `ran`
    ran: NotRequired[str]
    unasked: NotRequired[int]            # questions to web services left for a run with the network


Manifest: TypeAlias = dict[str, Step]   # step name -> entry


def manifest_path(cfg: Config) -> Path:
    return cfg["data_dir"].layer("output") / MANIFEST


def load(cfg: Config) -> Manifest:
    try:
        return json.loads(manifest_path(cfg).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(cfg: Config, manifest: Manifest) -> None:
    atomic.write(manifest_path(cfg), json.dumps(manifest, ensure_ascii=False, indent=0))


def written(cfg: Config) -> list[Path]:
    """The files in output/ that the steps wrote, by their last runs' record.
    Other files there are not the pipeline's: pages read by OCR, review
    queues, what a tool run by hand left."""
    out = cfg["data_dir"].layer("output").resolve()
    named = {Path(_path(p)).resolve() for step in load(cfg).values() for p in step["outputs"]}
    return sorted(p for p in named if out in p.parents and p.is_file())


# -- in the step's process ---------------------------------------------------------

def _trace(trace_file: str, argv: Sequence[str]) -> None:
    """Run argv (`-m module args` or `script args`) with reads recorded."""
    reads: set[str] = set()
    writes: set[str] = set()
    dirs: set[str] = set()
    dbs: set[str] = set()

    def hook(event: str, args: tuple[Any, ...]) -> None:
        if event not in ("open", "os.listdir", "os.scandir", "sqlite3.connect") or _importing():
            return
        if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            mode, flags = args[1], args[2] or 0
            written = any(c in mode for c in "wax+") if mode else bool(flags & WRITE_FLAGS)
            (writes if written else reads).add(os.fsdecode(args[0]))
        elif event in ("os.listdir", "os.scandir") and isinstance(args[0], (str, bytes, os.PathLike)):
            dirs.add(os.fsdecode(args[0]))
        elif event == "sqlite3.connect" and isinstance(args[0], (str, bytes, os.PathLike)):
            dbs.add(os.fsdecode(args[0]))

    # the step's own source: run_module takes its module out of sys.modules
    # again before record() looks
    own = _module_file(argv[1]) if argv[0] == "-m" else argv[0]

    def record() -> None:
        mods = {getattr(m, "__file__", None) for m in list(sys.modules.values())} | {own}
        with open(trace_file, "w", encoding="utf-8") as f:     # before the hook sees it
            json.dump(dict(reads=sorted(reads | dbs | {m for m in mods if m}),
                           writes=sorted(writes), dirs=sorted(dirs)), f)

    sys.addaudithook(hook)
    try:
        if argv[0] == "-m":
            sys.argv = [argv[1], *argv[2:]]
            runpy.run_module(argv[1], run_name="__main__", alter_sys=True)
        else:
            sys.argv = list(argv)
            sys.path.insert(0, str(Path(argv[0]).resolve().parent))
            runpy.run_path(argv[0], run_name="__main__")
    finally:
        record()


def _module_file(name: str) -> str | None:
    spec = importlib.util.find_spec(name)
    if spec is None:
        raise SystemExit(f"stepdeps: no module {name}")
    return spec.origin


def _importing() -> bool:

    """The event comes from the import system (it lists sys.path folders and
    opens sources; the modules imported are recorded at the end instead)."""
    f = sys._getframe(2)
    while f:
        if f.f_code.co_filename.startswith("<frozen importlib"):
            return True
        f = f.f_back
    return False


# -- in the pipeline -----------------------------------------------------------------

def _ours(p: str | Path, roots: Sequence[Path]) -> str | None:
    """A path inside the data folder (absolute) or the repository (as
    "repo:<relative path>"); None for the pipeline's own files (logs, lock,
    record), compiled code, SQLite connect strings and anything outside the
    roots. Roots other than the repository (data folder, config file) are
    kept absolute even when they sit inside it."""
    if str(p).startswith((":memory:", "file:")):
        return None
    q = Path(os.path.normpath(Path.cwd() / p))       # an absolute p stays as it is
    if "__pycache__" in q.parts or q.suffix == ".tmp" or _pipeline_own(q.name) \
            or q.parent.name == "logs" and q.name.startswith("pipeline_"):
        return None
    if not any(q.is_relative_to(r) for r in roots):
        return None
    if q.is_relative_to(ROOT) and not any(q.is_relative_to(r) for r in roots if r != ROOT):
        return REPO + q.relative_to(ROOT).as_posix()
    return str(q)


def _path(key: str) -> Path:
    """A record key as a path in the checkout running now."""
    return ROOT / key[len(REPO):] if key.startswith(REPO) else Path(key)


def _sha(p: str | Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _file(p: str | Path, old: FileStamp | None = None) -> FileStamp | None:
    """[size, mtime_ns, sha256] of a file, None if it is missing; the hash is
    taken from `old` when size and mtime are the same."""
    try:
        st = os.stat(p)
    except OSError:
        return None
    if not os.path.isfile(p):
        return None
    if old and old[0] == st.st_size and old[1] == st.st_mtime_ns:
        return old
    return [st.st_size, st.st_mtime_ns, _sha(p)]


def _pipeline_own(name: str) -> bool:
    return name.startswith(".pipeline") or name == "pipeline_log.md"


def _listing(d: str | Path) -> str | None:
    try:
        names = sorted(n for n in os.listdir(d) if not _pipeline_own(n))
    except OSError:
        return None
    return hashlib.sha256("\n".join(names).encode()).hexdigest()


def fingerprint(trace: Trace, roots: Sequence[Path], started_ns: int,
                old: Step | None = None) -> Step:
    """A step's entry for the manifest from its trace. A file the step
    changed while it ran (started_ns on) is its output even if it read it:
    the tree store the import steps rewrite, a cache it added answers to."""
    stamps = old["inputs"] if old else {}
    writes = {q for p in trace["writes"] if (q := _ours(p, roots))}
    reads = {q for p in trace["reads"] if (q := _ours(p, roots))}
    dirs = {q for p in trace["dirs"] if (q := _ours(p, roots))}
    writes |= {p for p in reads if _mtime(_path(p)) >= started_ns}
    return Step(inputs={p: _file(_path(p), stamps.get(p)) for p in sorted(reads - writes)},
                dirs={d: _listing(_path(d)) for d in sorted(dirs)},
                outputs=sorted(writes))


def _mtime(p: str | Path) -> int:
    try:
        return os.stat(p).st_mtime_ns
    except OSError:
        return -1


def changed(entry: Step | None, cmd: list[str]) -> str:
    """Why a step must run again, or "" when nothing it read has changed."""
    if not entry:
        return "not run before"
    if entry.get("cmd") != cmd:
        return "command changed"
    for p, fp in entry["inputs"].items():
        now = _file(_path(p), fp)
        if (now and now[2]) != (fp and fp[2]):
            return f"{Path(p).name} changed"
    for d, h in entry["dirs"].items():
        if _listing(_path(d)) != h:
            return f"{Path(d).name}/ listing changed"
    for p in entry["outputs"]:
        if not os.path.exists(_path(p)):
            return f"{Path(p).name} missing"
    return ""


def roots(cfg: Config) -> list[Path]:
    """What counts as a step's input: the web caches too, wherever they are."""
    caches = webcache.folder()
    return [ROOT, Path(cfg["data_dir"]).resolve(), cfg["config_file"]] + ([caches] if caches != webcache.REPO else [])


def fresh(cfg: Config, step: str) -> bool:

    """True when the pipeline's last run of `step` is still current."""
    entry = load(cfg).get(step)
    return bool(entry) and not changed(entry, entry["cmd"])


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 3 or a[1] != "--":
        raise SystemExit("usage: python3 -m sg.common.stepdeps TRACE -- (-m MODULE | SCRIPT) [ARGS]")
    _trace(a[0], a[2:])
