"""Run the analysis chain in order and keep a log of what each step did.

    sg pipeline              # every step
    sg pipeline placement    # from a step onward (see STEPS)
    sg pipeline --only icw   # one step, whether or not its inputs changed
    sg pipeline --all        # every step, whether or not its inputs changed
    sg pipeline --keep-going # run every step, list the failed ones at the end
    sg pipeline --clean      # delete what the steps made (asks first), and stop
    sg pipeline --note TEXT  # one line in BUILD.json: what to look at in this build

A step runs only when something it read last time has changed (its command,
a file's content, a folder's listing, its own code), an output is missing, or
it left questions to web services unasked (SG_OFFLINE=1, web.py);
sg/common/stepdeps.py records what each step read.

Each step ends with a status (sg/common/status.py): ok, warned, skipped
or failed, with the reason, the first warning or the error. A step that
needs a part of family.toml the family lacks is skipped (NEEDS).

The log is written as it goes: `output/pipeline_log.md` is the current or
latest run (watch it with `sg serve`), and each run keeps its own file
in `output/logs/`. `output/BUILD.json` says which code made the output
(commit, branch, dirty or not), on what system, and each step's status. A lock file allows one run at a time. The log is private;
docs/pipeline.md shows an anonymised example.

Order matters: placement needs the painting, the consistency check needs
placement, and the phasing model uses the shared segments the previous
placement found (a first run on new data may want a second pass). Each step in
order: docs/pipeline.md.
"""
import json
import locale
import os
import platform
import subprocess
import sys
import threading
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from sg.common import atomic, config, rules, status, stepdeps, version, web

# (name, command, what it does)
STEPS = [
    ("tests", ["-m", "unittest", "discover", "-s", "tests", "-q"], "smoke tests on synthetic data"),
    ("painter", ["-m", "sg.readers.dnapainter_io"], "DNA Painter backups -> lineage assertions (a check, not an input, unless [phasing] anchors lists them)"),
    ("anchors", ["-m", "sg.genetics.documented_anchors"], "documented relatives and tree links -> weighted anchor assertions"),
    ("phasing", ["-m", "sg.genetics.phasing_labels"], "raw kits + mother -> inheritance HMM -> grandparent painting"),
    ("placement", ["-m", "sg.genetics.revelations"], "segment lists -> parent and grandparent per segment and match"),
    ("consistency", ["-m", "sg.genetics.sibling_consistency"], "segments siblings share vs the painting; short-block corrections"),
    ("placement2", ["-m", "sg.genetics.revelations"], "placement again, on the corrected painting"),
    ("copymodel", ["-m", "sg.genetics.copy_model"], "copy model from lineage assertions and copy labels; placement through it, compared with the painting's"),
    ("deep", ["-m", "sg.genetics.deep_labels", "--png"], "great-grandparent labels: coverage, claims, dissents; deep paintings"),
    ("icw", ["-m", "sg.genetics.icw_phasing"], "shared-match graphs vs the placement; candidates"),
    ("export", ["-m", "sg.views.dnapainter_export"], "painting -> DNA Painter backups and PNGs"),
    ("graph", ["-m", "sg.genetics.match_graph"], "merged shared-match graph with observability -> GEXF, PNGs"),
    ("prospects", ["-m", "sg.genetics.prospects"], "close matches not in the tree, with side and branch hints"),
    ("relatives", ["-m", "sg.genetics.relationship_check"], "confirmed relatives: expected (kinship) vs observed cM"),
    ("tree", ["-m", "sg.store.tree_store", "import-tree"], "the configured GEDCOM replaces the tree in the store (edits kept)"),
    ("store", ["-m", "sg.store.tree_store", "import-genetics", "pipeline"], "genetics into the tree store (edits kept)"),
    ("places", ["-m", "sg.store.tree_store", "import-places", "pipeline"], "gazetteer places into the tree store; events linked to places"),
    ("volumes", ["-m", "sg.records.volumes"], "record volumes, pages and farms -> archives.html, volume_refs.csv"),
    ("trees", ["-m", "sg.records.other_trees"], "other people's trees holding ours (MyHeritage sites, WikiTree managers) -> other_trees.csv"),
    ("residences", ["-m", "sg.records.residences"], "residence histories: gaps, moves, uncollated stays -> residences.csv"),
    ("geography", ["-m", "sg.views.geoview"], "filterable map of events and records -> geography.html, worklist.html"),
    ("family", ["-m", "sg.views.familyview"], "one person in focus: pedigree, close family, counts -> family.html"),
    ("genome", ["-m", "sg.views.genomeview"], "one donor's matches and their segments on the copies the copy model paints -> genome.html"),
    ("placerules", ["-m", "sg.views.places_rules"], "place-recognition rules, and which rule resolved each place string -> places_rules.html"),
    ("gedmatch", ["-m", "sg.readers.gedmatch_io"], "model vs GEDmatch one-to-one FIR/HIR (validation)"),
    ("research", ["-m", "sg.research_log"], "check research entries, write notes/research/INDEX.md"),
    ("home", ["-m", "sg.views.homeview"], "the home page: search people and parishes into the views -> index.html"),
    ("index", ["-m", "sg.serve", "--index"], "the list of all outputs -> outputs.html (browse with: sg serve)"),
]
# A fixed hash seed makes runs reproducible: several steps iterate sets of
# names (shared-match graphs), and ties then break the same way every run.
# SG_PIPELINE tells the test that runs a pipeline (test_first_run.py) not to
# run inside one.
ENV = dict(os.environ, PYTHONHASHSEED="0", SG_PIPELINE="1")
UNCHANGED = "inputs unchanged"      # the reason of a step skipped because its output still holds
NOISE = ("rows,", "shared by all", "exact duplicate", "DtypeWarning", "low_memory")


def _alive(pid):
    if os.name == "nt":                 # there os.kill(pid, 0) is a Ctrl-C to it
        done = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        return str(pid) in done.stdout.split()
    try:
        os.kill(pid, 0)
        return True
    except (OSError, ValueError):
        return False


def _lock(out):
    """One run at a time: output/.pipeline.lock holds the running pid; a
    lock left by a run that died is taken over."""
    lock = out / ".pipeline.lock"
    for _ in range(2):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"{os.getpid()} {datetime.now():%Y-%m-%d %H:%M:%S}\n".encode())
            os.close(fd)
            return lock
        except FileExistsError:
            pid, _, since = lock.read_text().partition(" ")
            if pid.strip().isdigit() and _alive(int(pid)):
                raise SystemExit(f"another pipeline run is going (pid {pid.strip()}, since {since.strip()}); "
                                 f"watch output/pipeline_log.md")
            lock.unlink(missing_ok=True)
    raise SystemExit("could not take the pipeline lock")


def _write(paths, text):
    """Replace each file whole (write a temporary file, then rename), so a
    reader never sees half a log."""
    for p in paths:
        atomic.write(p, text)


# Steps that need a part of family.toml a family may not have: without it
# they do not apply (skipped, not failed). The painting comes from three
# siblings' raw kits; with fewer donors placement reads an empty painting.
# Without segment exports nothing is placed, without shared-match files
# there is nothing for icw to weigh, and without a GEDCOM there is no tree
# for the records and views to read.
RAW, SEG, ICW, TREE = "raw_kits", "segment_exports", "icw", "gedcom"
NEEDS = {"phasing": (RAW,), "consistency": (RAW,), "placement2": (RAW,), "gedmatch": (RAW,),
         "placement": (SEG,), "copymodel": (SEG,), "deep": (SEG,), "icw": (SEG, ICW), "export": (SEG,),
         "graph": (SEG,), "prospects": (SEG,), "store": (SEG,),
         "relatives": (TREE, SEG), "tree": (TREE,), "volumes": (TREE,), "trees": (TREE,),
         "residences": (TREE,), "geography": (TREE,), "family": (TREE,), "genome": (TREE, SEG)}


def lacking(name, cfg):
    """The parts of family.toml a step needs (NEEDS) and `cfg` lacks."""
    return [k for k in NEEDS.get(name, ()) if not cfg.get(k)]


def _missing(name, cfg):
    """Why a step does not apply to this family, or None."""
    parts = lacking(name, cfg)
    if not parts:
        return None
    where = " or notes/accessions.toml" if set(parts) & set(config.ACCESSIONS) else ""
    return f"no {', '.join(f'[{k}]' for k in parts)} in family.toml{where}"


RECORDS = ("BUILD.json", "pipeline_log.md", "report.txt", stepdeps.MANIFEST)     # of the runs themselves


def cleanable(cfg):
    """What --clean deletes: the files the steps wrote in output/, the runs'
    records and the store's database, which the next run builds again. The
    rest stays: input, notes, caches, the edits (tree_edits.json), logs/ and
    whatever else is in output/."""
    out, db = cfg["data_dir"].layer("output"), cfg["data_dir"].layer("store") / "tree.sqlite"
    more = [out / n for n in RECORDS] + [db, db.with_name(db.name + "-journal")]
    return stepdeps.written(cfg) + [p for p in more if p.is_file()]


def clean(cfg):
    """Delete cleanable(); returns how many files. Refuses (RuntimeError)
    when the store holds edits not saved beside it, and (SystemExit) while a
    run is going."""
    from sg.store import tree_store
    out, db = cfg["data_dir"].layer("output"), cfg["data_dir"].layer("store") / "tree.sqlite"
    out.mkdir(parents=True, exist_ok=True)
    lock = _lock(out)
    try:
        if db.exists():
            store = tree_store.Store(db)
            try:
                store.edits_are_saved()
            finally:
                store.db.close()                # Windows deletes no open file
        files = cleanable(cfg)
        for p in files:
            p.unlink(missing_ok=True)
        return len(files)
    finally:
        lock.unlink(missing_ok=True)


def _ask_clean():
    cfg = config.load()
    data = Path(cfg["data_dir"])
    files = cleanable(cfg)
    if not files:
        print("nothing to clean")
        return
    print("\n".join(f"  {os.path.relpath(p, data)}" for p in files))
    if input(f"Delete these {len(files)} files in {data}? The next run makes them again. [y/N] ").strip().lower() \
            not in ("y", "yes"):
        print("nothing deleted")
        return
    try:
        print(f"deleted {clean(cfg)} files; `sg pipeline` builds them again")
    except RuntimeError as e:
        status.fail(str(e))


def unasked(entry: stepdeps.Step | None) -> bool:
    """Whether a step's last run left questions to a web service unasked."""
    return bool(entry and entry.get("unasked"))


def _traced(cmd, trace, env):
    """Run a step's command traced (sg.common.stepdeps): (exit status,
    stdout, stderr). Its progress lines are printed as they come, and are
    not part of what it said."""
    p = subprocess.Popen([sys.executable, "-m", "sg.common.stepdeps", str(trace), "--", *cmd],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=config.ROOT)
    out, err = [], []
    reader = threading.Thread(target=lambda: out.extend(p.stdout), daemon=True)
    reader.start()
    with p:
        try:
            for ln in p.stderr:
                if status.read_progress(ln):
                    print(f"  {ln.rstrip()}", flush=True)
                else:
                    err.append(ln)
        except KeyboardInterrupt:       # the step got it too: let it save its answers
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
            raise
        reader.join()
    return p.returncode, "".join(out), "".join(err)


def _step(name, cmd, env, cfg, manifest, force):
    """Run one step, traced (sg.common.stepdeps), unless it does not apply
    (NEEDS) or nothing it read last time has changed. Returns a StepResult: its
    status (sg.common.status) and why it ran or was skipped."""
    if missing := _missing(name, cfg):
        return StepResult(name, "skipped", reason=missing)
    last = manifest.get(name) or {}
    why = "asked" if force else stepdeps.changed(manifest.get(name), cmd)
    if not why and unasked(last) and not web.offline():
        why = "questions left unasked last time"
    if not why:
        reason = UNCHANGED
        if last.get("status") == "warned":
            reason += f"; last run warned: {last.get('warning', '')}"
        return StepResult(name, "skipped", reason=reason)
    out = cfg["data_dir"].layer("output")
    trace = out / ".pipeline_trace.json"
    t0, started_ns = time.time(), time.time_ns()
    code, stdout, stderr = _traced(cmd, trace, env)
    dt = time.time() - t0
    asked = web.read(stderr)            # said last, at exit: not the error
    state, said, warnings = status.read(code, "\n".join(
        ln for ln in stderr.splitlines() if not ln.startswith(web.PREFIX)))
    shown = stdout + ("\n" + stderr if state == "failed" else
                        "".join(f"\n{status.WARNING}{w}" for w in warnings)
                        + "".join(f"\n{ln}" for ln in stderr.splitlines() if ln.startswith(web.PREFIX)))
    lines = [l for l in shown.splitlines() if l.strip() and not any(n in l for n in NOISE)]
    result = StepResult(name, state, dt, why, lines=lines, warnings=warnings, web=asked)
    if state in ("failed", "skipped"):
        manifest.pop(name, None)
        stepdeps.save(cfg, manifest)
        if state == "failed":
            result.error = said
            result.exit = code
        else:
            result.reason = said
        return result
    entry = stepdeps.fingerprint(json.loads(trace.read_text(encoding="utf-8")),
                                 stepdeps.roots(cfg), started_ns, manifest.get(name))
    manifest[name] = dict(entry, cmd=cmd, ran=f"{datetime.now():%Y-%m-%d %H:%M}", status=state,
                          **({"warning": said} if said else {}),
                          **({"unasked": left} if (left := _left(asked)) else {}))
    stepdeps.save(cfg, manifest)
    trace.unlink(missing_ok=True)
    return result


@dataclass
class StepResult:
    """One step's result: its status (ok, warned, skipped, failed), seconds,
    why it ran or was skipped, its first error and its warnings."""
    name: str
    status: status.Status
    seconds: float = 0.0
    reason: str = ""
    error: str = ""
    exit: int = 0
    warnings: list[str] = field(default_factory=list)
    web: dict[str, dict[str, float]] = field(default_factory=dict)   # web.read(): counts by host
    lines: list[str] = field(default_factory=list)

    def summary(self, what):
        """The line the terminal shows."""
        said = self.error or (self.warnings[0] if self.status == "warned" and self.warnings else
                              self.reason if self.status == "skipped" else "")
        return f"{self.name:12s} {self.status:8s} {self.seconds:6.0f} s  {said or what}{_asked(self.web)}"

    def record(self):
        """The step as BUILD.json keeps it (no output lines)."""
        d = {"name": self.name, "status": self.status, "seconds": round(self.seconds, 1)}
        d.update({k: v for k, v in (("reason", self.reason), ("error", self.error),
                                    ("exit", self.exit), ("warnings", self.warnings[:10]),
                                    ("web", self.web)) if v})
        return d


def _left(counts):
    """The questions a step left unasked, over all hosts."""
    return round(sum(c.get("unasked", 0) for c in counts.values()))


def _asked(counts):
    """A step's web use, short, for its terminal line."""
    if not counts:
        return ""
    if left := _left(counts):
        return f" [web: {left} questions left unasked]"
    n = sum(c["requests"] for c in counts.values())
    waited = sum(c["waited"] for c in counts.values())
    return f" [web: {n} requests, {waited:.0f} s waiting]"


def build_record(started, results, state, note=None):
    """BUILD.json: which code built this output, on what system, and how each
    step went (pipeline(1), FILES)."""
    v = version.current()
    finished = datetime.now()
    return {
        "schema": 1,
        "status": state,
        "started": f"{started:%Y-%m-%dT%H:%M:%S}",
        "finished": None if state == "running" else f"{finished:%Y-%m-%dT%H:%M:%S}",
        "seconds": round((finished - started).total_seconds()),
        "note": note,
        "code": v.as_dict(),
        "system": {"os": platform.platform(), "python": platform.python_version(),
                   "locale": locale.setlocale(locale.LC_CTYPE),
                   "fs_encoding": sys.getfilesystemencoding()},
        "steps": [st.record() for st in results],
        "counts": dict(Counter(st.status for st in results)),
        "web": web.total([st.web for st in results]),
        "rules": rules.active().record(),
    }


def _state(results, finished):
    """The run's own status: the worst among its steps."""
    if not finished:
        return "running"
    seen = {st.status for st in results}
    return "failed" if "failed" in seen else "warned" if "warned" in seen else "ok"


def run(names, keep_going=False, force=(), note=None):
    """Run the steps in order, skipping a step whose inputs are unchanged
    since its last run (those in `force` always run). The log and BUILD.json
    are rewritten after every step (and say which step is running), so they
    can be watched while the run goes: output/pipeline_log.md is the current or
    latest run, and every run also keeps its own file,
    output/logs/pipeline_<date>_<time>.md. With keep_going a failed step does
    not stop the run (a family without raw kits fails at the painting and
    everything reading it); the failed steps are listed at the end. Returns
    the names of the failed steps."""
    cfg = config.load()
    out = cfg["data_dir"].layer("output")
    logs = out / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    lock = _lock(out)
    started = datetime.now()
    manifest = stepdeps.load(cfg)
    files = [out / "pipeline_log.md", logs / f"pipeline_{started:%Y-%m-%d_%H%M%S}.md"]
    build = out / "BUILD.json"
    todo = [s for s in STEPS if s[0] in names]
    v = version.current()
    head = (f"# Pipeline run {started:%Y-%m-%d %H:%M:%S}\n\n"
            f"Code: {v.label}" + (f" on {v.branch}" if v.branch else "")
            + ("" if v.pinned else " (not on GitHub)") + ". "
            f"Steps: {', '.join(n for n, *_ in todo)}. Earlier runs: `logs/`.\n")
    print(f"code {v.label}" + (f" on {v.branch}" if v.branch else ""))
    parts, results, status_line, failed, done = [], [], "", [], False
    try:
        for i, (name, cmd, what) in enumerate(todo, 1):
            _write(files, head + f"\n**Status: running** step {i} of {len(todo)}: {name} "
                          f"({what}), since {datetime.now():%H:%M:%S}\n\n" + "\n".join(parts))
            _write([build], json.dumps(build_record(started, results, "running", note), indent=1) + "\n")
            st = _step(name, cmd, ENV, cfg, manifest, name in force)
            results.append(st)
            body = "\n".join(st.lines[-25:])
            said = st.error or st.reason
            parts.append(f"## {name}: {what}\n\n`python3 {' '.join(cmd)}`, {st.seconds:.0f} s, "
                         f"{st.status}" + (f" ({said})" if said else "") + "\n"
                         + ("\n```\n" + body + "\n```\n" if body else ""))
            print(st.summary(what))
            if st.status == "failed":
                print(body)
                failed.append(name)
                if not keep_going:
                    status_line = f"**Status: stopped** at step {name} (failed)"
                    break
        else:
            done = True
            counts = Counter(st.status for st in results)
            status_line = (f"**Status: finished** {datetime.now():%H:%M:%S}: "
                           + ", ".join(f"{counts[k]} {k}" for k in ("ok", "warned", "skipped", "failed")
                                       if counts[k]))
            if failed:
                status_line += f"; failed: {', '.join(failed)}"
    except KeyboardInterrupt:
        status_line = "**Status: interrupted**"
        raise
    finally:
        state = _state(results, True) if done or failed else "interrupted"
        _write([build], json.dumps(build_record(started, results, state, note), indent=1) + "\n")
        _write(files, head + f"\n{status_line or '**Status: stopped**'} "
                             f"({(datetime.now() - started).seconds // 60} min)\n\n" + "\n".join(parts))
        lock.unlink(missing_ok=True)
    print(f"log -> {files[0]} (and {files[1].name}); {build.name}: {state}")
    for host, c in web.total([st.web for st in results]).items():
        print(f"web: {host}: {c['requests']} requests in {c['seconds']:.0f} s, {c['waited']:.0f} s waiting"
              + (f", {c['retried']} retried" if c["retried"] else "") + (f", {c['failed']} failed" if c["failed"] else ""))
    warned = [st.name for st in results if st.status == "warned"]
    if warned:
        print(f"warned: {', '.join(warned)} (the log has each warning)")
    if warned or failed:
        print("`sg report` writes what went wrong as a text you can email, without names; it sends nothing")
    if failed and keep_going:
        print(f"failed: {', '.join(failed)}")
    return failed


if __name__ == "__main__":
    names = [n for n, *_ in STEPS]
    a = sys.argv[1:]
    if a == ["--clean"]:
        _ask_clean()
        sys.exit()
    keep, every = "--keep-going" in a, "--all" in a
    a = [x for x in a if x not in ("--keep-going", "--all")]
    note = None
    if "--note" in a:
        i = a.index("--note")
        if i + 1 >= len(a):
            raise SystemExit("--note needs a line of text: what to look at in this build")
        note = a[i + 1]
        del a[i:i + 2]
    unknown = [x for x in (a[1:] if a[:1] == ["--only"] else a[:1]) if x not in names]
    if unknown or len(a) > 1 and a[0] != "--only":
        raise SystemExit(f"unknown step or argument: {' '.join(unknown or a[1:])}\n"
                         f"usage: sg pipeline [--keep-going] [--all] [--note TEXT] [STEP | --only STEP...]\n"
                         f"       sg pipeline --clean\n"
                         f"steps: {' '.join(names)}")
    force = set(names) if every else set()
    if a[:1] == ["--only"]:
        names = a[1:]
        force = set(names)
    elif a:
        names = names[names.index(a[0]):]
    sys.exit(1 if run(names, keep_going=keep, force=force, note=note) else 0)
