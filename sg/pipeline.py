"""Run the analysis chain in order and keep a log of what each step did.

    sg pipeline              # every step
    sg pipeline placement    # from a step onward (see STEPS)
    sg pipeline --only icw   # one step, whether or not its inputs changed
    sg pipeline --all        # every step, whether or not its inputs changed
    sg pipeline --keep-going # run every step, list the failed ones at the end

A step runs only when something it read last time has changed (its command,
a file's content, a folder's listing, its own code) or an output is missing;
sg/common/stepdeps.py records what each step read.

The log is written as it goes: `output/pipeline_log.md` is the current or
latest run (watch it with `sg serve`), and each run keeps its own file
in `output/logs/`. A lock file allows one run at a time. The log is private;
docs/pipeline.md shows an anonymised example.

Order matters: placement needs the painting, the consistency check needs
placement, and the phasing model uses the shared segments the previous
placement found (a first run on new data may want a second pass). Each step in
order: docs/pipeline.md.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime

from sg.common import config, stepdeps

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
ENV = dict(os.environ, PYTHONHASHSEED="0")
NOISE = ("rows,", "shared by all", "exact duplicate", "DtypeWarning", "low_memory")


def _alive(pid):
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
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, p)


# Steps that need a part of family.toml a family may not have: without it
# they do not apply (skipped, not failed). The painting comes from three
# siblings' raw kits; with fewer donors placement reads an empty painting.
NEEDS = {"phasing": "raw_kits", "consistency": "raw_kits", "placement2": "raw_kits",
         "gedmatch": "raw_kits"}


def _step(name, cmd, env, cfg, manifest, force):
    """Run one step, traced (sg.common.stepdeps), unless it does not apply
    (NEEDS) or nothing it read last time has changed. Returns (status,
    seconds, output lines, why it ran or was skipped)."""
    if NEEDS.get(name) and NEEDS[name] not in cfg:
        return "skipped", 0.0, [], f"no [{NEEDS[name]}] in family.toml"
    why = "asked" if force else stepdeps.changed(manifest.get(name), cmd)
    if not why:
        return "skipped", 0.0, [], "inputs unchanged"
    out = cfg["data_dir"].layer("output")
    trace = out / ".pipeline_trace.json"
    t0, started_ns = time.time(), time.time_ns()
    p = subprocess.run([sys.executable, "-m", "sg.common.stepdeps", str(trace), "--", *cmd],
                       capture_output=True, text=True, env=env, cwd=config.ROOT)
    dt = time.time() - t0
    lines = [l for l in (p.stdout + ("\n" + p.stderr if p.returncode else "")).splitlines()
             if l.strip() and not any(n in l for n in NOISE)]
    if p.returncode:
        manifest.pop(name, None)
        return f"FAILED ({p.returncode})", dt, lines, why
    entry = stepdeps.fingerprint(json.loads(trace.read_text(encoding="utf-8")),
                                 stepdeps.roots(cfg), started_ns, manifest.get(name))
    manifest[name] = dict(entry, cmd=cmd, ran=f"{datetime.now():%Y-%m-%d %H:%M}")
    stepdeps.save(cfg, manifest)
    trace.unlink(missing_ok=True)
    return "ok", dt, lines, why


def run(names, keep_going=False, force=()):
    """Run the steps in order, skipping a step whose inputs are unchanged
    since its last run (those in `force` always run). The log is rewritten
    after every step (and says which step is running), so it can be watched
    while the run goes: output/pipeline_log.md is the current or latest run,
    and every run also keeps its own file, output/logs/pipeline_<date>_<time>.md.
    With keep_going a failed step does not stop the run (a family without raw
    kits fails at the painting and everything reading it); the failed steps
    are listed at the end. Returns the names of the failed steps."""
    cfg = config.load()
    out = cfg["data_dir"].layer("output")
    logs = out / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    lock = _lock(out)
    started = datetime.now()
    manifest = stepdeps.load(cfg)
    files = [out / "pipeline_log.md", logs / f"pipeline_{started:%Y-%m-%d_%H%M%S}.md"]
    todo = [s for s in STEPS if s[0] in names]
    head = (f"# Pipeline run {started:%Y-%m-%d %H:%M:%S}\n\n"
            f"Steps: {', '.join(n for n, *_ in todo)}. Earlier runs: `logs/`.\n")
    parts, ok, status_line, failed = [], 0, "", []
    try:
        for i, (name, cmd, what) in enumerate(todo, 1):
            _write(files, head + f"\n**Status: running** step {i} of {len(todo)}: {name} "
                          f"({what}), since {datetime.now():%H:%M:%S}\n\n" + "\n".join(parts))
            status, dt, lines, why = _step(name, cmd, ENV, cfg, manifest, name in force)
            body = "\n".join(lines[-25:])
            parts.append(f"## {name}: {what}\n\n`python3 {' '.join(cmd)}`, {dt:.0f} s, {status} ({why})\n"
                         + ("\n```\n" + body + "\n```\n" if body else ""))
            print(f"{name:12s} {status:10s} {dt:6.0f} s  {why if status == 'skipped' else what}")
            if status.startswith("FAILED"):
                print(body)
                failed.append(name)
                if not keep_going:
                    status_line = f"**Status: stopped** at step {name} (failed)"
                    break
                continue
            ok += 1
        else:
            status_line = f"**Status: finished** {datetime.now():%H:%M:%S}, {ok} of {len(todo)} steps ok"
            if failed:
                status_line += f"; failed: {', '.join(failed)}"
    except KeyboardInterrupt:
        status_line = "**Status: interrupted**"
        raise
    finally:
        _write(files, head + f"\n{status_line or '**Status: stopped**'} "
                             f"({(datetime.now() - started).seconds // 60} min)\n\n" + "\n".join(parts))
        lock.unlink(missing_ok=True)
    print(f"log -> {files[0]} (and {files[1].name})")
    if failed and keep_going:
        print(f"failed: {', '.join(failed)}")
    return failed


if __name__ == "__main__":
    names = [n for n, *_ in STEPS]
    a = sys.argv[1:]
    keep, every = "--keep-going" in a, "--all" in a
    a = [x for x in a if x not in ("--keep-going", "--all")]
    unknown = [x for x in (a[1:] if a[:1] == ["--only"] else a[:1]) if x not in names]
    if unknown or len(a) > 1 and a[0] != "--only":
        raise SystemExit(f"unknown step or argument: {' '.join(unknown or a[1:])}\n"
                         f"usage: pipeline.py [--keep-going] [--all] [STEP | --only STEP...]\n"
                         f"steps: {' '.join(names)}")
    force = set(names) if every else set()
    if a[:1] == ["--only"]:
        names = a[1:]
        force = set(names)
    elif a:
        names = names[names.index(a[0]):]
    sys.exit(1 if run(names, keep_going=keep, force=force) else 0)
