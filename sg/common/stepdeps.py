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

Unvalidated edges: reads outside Python (a subprocess, a C library opening
files itself), web answers not kept in a cache file, and a file whose
absence a step only tested with exists() are not seen; `--all` reruns
everything.
"""
import hashlib
import json
import os
import runpy
import sys
from pathlib import Path

from sg.common.config import ROOT

MANIFEST = ".pipeline_steps.json"
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC


def manifest_path(cfg):
    return cfg["data_dir"].layer("output") / MANIFEST


def load(cfg):
    try:
        return json.loads(manifest_path(cfg).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(cfg, manifest):
    p = manifest_path(cfg)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=0), encoding="utf-8")
    os.replace(tmp, p)


# -- in the step's process ---------------------------------------------------------

def _trace(trace_file, argv):
    """Run argv (`-m module args` or `script args`) with reads recorded."""
    reads, writes, dirs, dbs = set(), set(), set(), set()

    def hook(event, args):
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

    def record():
        mods = {getattr(m, "__file__", None) for m in list(sys.modules.values())}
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


def _importing():
    """The event comes from the import system (it lists sys.path folders and
    opens sources; the modules imported are recorded at the end instead)."""
    f = sys._getframe(2)
    while f:
        if f.f_code.co_filename.startswith("<frozen importlib"):
            return True
        f = f.f_back
    return False


# -- in the pipeline -----------------------------------------------------------------

def _ours(p, roots):
    """A path inside the repository or data folder, absolute; None for the
    pipeline's own files (logs, lock, record) and compiled code."""
    p = Path(p)
    p = (Path.cwd() / p) if not p.is_absolute() else p
    p = Path(os.path.normpath(p))
    if "__pycache__" in p.parts or p.suffix == ".tmp" or _pipeline_own(p.name) \
            or p.parent.name == "logs" and p.name.startswith("pipeline_"):
        return None
    return str(p) if any(p.is_relative_to(r) for r in roots) else None


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _file(p, old=None):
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


def _pipeline_own(name):
    return name.startswith(".pipeline") or name == "pipeline_log.md"


def _listing(d):
    try:
        names = sorted(n for n in os.listdir(d) if not _pipeline_own(n))
    except OSError:
        return None
    return hashlib.sha256("\n".join(names).encode()).hexdigest()


def fingerprint(trace, roots, started_ns, old=None):
    """A step's entry for the manifest from its trace. A file the step
    changed while it ran (started_ns on) is its output even if it read it:
    the tree store the import steps rewrite, a cache it added answers to."""
    old = (old or {}).get("inputs", {})
    writes = {q for p in trace["writes"] if (q := _ours(p, roots))}
    reads = {q for p in trace["reads"] if (q := _ours(p, roots))}
    dirs = {q for p in trace["dirs"] if (q := _ours(p, roots))}
    writes |= {p for p in reads if _mtime(p) >= started_ns}
    return dict(inputs={p: _file(p, old.get(p)) for p in sorted(reads - writes)},
                dirs={d: _listing(d) for d in sorted(dirs)},
                outputs=sorted(writes))


def _mtime(p):
    try:
        return os.stat(p).st_mtime_ns
    except OSError:
        return -1


def changed(entry, cmd):
    """Why a step must run again, or "" when nothing it read has changed."""
    if not entry:
        return "not run before"
    if entry.get("cmd") != cmd:
        return "command changed"
    for p, fp in entry["inputs"].items():
        now = _file(p, fp)
        if (now and now[2]) != (fp and fp[2]):
            return f"{Path(p).name} changed"
    for d, h in entry["dirs"].items():
        if _listing(d) != h:
            return f"{Path(d).name}/ listing changed"
    for p in entry["outputs"]:
        if not os.path.exists(p):
            return f"{Path(p).name} missing"
    return ""


def roots(cfg):
    return [ROOT, Path(cfg["data_dir"]).resolve()]


def fresh(cfg, step):
    """True when the pipeline's last run of `step` is still current."""
    entry = load(cfg).get(step)
    return bool(entry) and not changed(entry, entry["cmd"])


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 3 or a[1] != "--":
        raise SystemExit("usage: python3 -m sg.common.stepdeps TRACE -- (-m MODULE | SCRIPT) [ARGS]")
    _trace(a[0], a[2:])
