"""The sg command: every tool run by hand, by the name of its man page.

    sg                      # list the tools
    sg TOOL [ARGS ...]      # run one: sg volumes home Anna, sg pipeline --only icw

`uv sync` installs it into the project's .venv (on PATH through .envrc);
`uv run sg TOOL` works without, `python3 -m sg TOOL` from the repository
root. A tool's flags and files: its page in docs/man/ (index: intro(1)),
whose URL, at this version, follows `--help` and any error.
"""
import ast
import runpy
import sys
from pathlib import Path

from sg.common import status, version

ROOT = Path(__file__).resolve().parents[1]

# A tool's name -> its module, or a script by its path in the repository
# (register_ocr is a folder of scripts, not a package). Grouped as intro(1).
TOOLS = {
    # running and browsing
    "start": "sg.start",
    "intake": "sg.readers.intake",
    "check": "sg.check",
    "report": "sg.report",
    "pipeline": "sg.pipeline",
    "serve": "sg.serve",
    "backup": "sg.backup",
    "site": "sg.site",
    "taint": "sg.taint",
    "commits": "sg.commits",
    "branches": "sg.branches",
    "doclint": "sg.doclint",
    "baseline": "sg.baseline",
    # research and views
    "research_log": "sg.research_log",
    "match_view": "sg.views.match_view",
    "locus_view": "sg.views.locus_view",
    "ancestor_view": "sg.views.ancestor_view",
    "cluster_view": "sg.views.cluster_view",
    "edges": "sg.views.edges",
    "revelations": "sg.genetics.revelations",
    "traits": "sg.genetics.traits",
    "familyview": "sg.views.familyview",
    "home": "sg.views.homeview",
    "genomeview": "sg.views.genomeview",
    "geoview": "sg.views.geoview",
    "places_rules": "sg.views.places_rules",
    "showcase": "sg.views.showcase",
    # editing the tree
    "tree_store": "sg.store.tree_store",
    "store_query": "sg.store.store_query",
    "gedcom_io": "sg.readers.gedcom_io",
    "gedcom_audit": "sg.readers.gedcom_audit",
    # three-sibling phasing
    "vphase": "sg.vphase",
    # records and places
    "places": "sg.records.places",
    "riksarkivet": "sg.records.riksarkivet",
    "volumes": "sg.records.volumes",
    "other_trees": "sg.records.other_trees",
    "gazetteer": "sg.records.gazetteer",
    "geocode": "sg.records.geocode",
    "maplayers": "sg.views.maplayers",
    "residences": "sg.records.residences",
    "deaths": "sg.records.deaths",
    "textfix": "sg.common.textfix",
    "fetch": "register_ocr/fetch.py",
    "shelf": "register_ocr/shelf.py",
    "rows": "register_ocr/rows.py",
    "table": "register_ocr/table.py",
    "sweep": "register_ocr/sweep.py",
}


def main(argv=None):
    """Run the named tool with the rest of the arguments, or list them."""
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.split("\n\n")[0] + "\n")
        for name, target in TOOLS.items():
            print(f"  {name:13} {_summary(target)}")
        print(f"\nman pages: {version.man_url('intro')}")
        return 0
    name = argv[0].replace("-", "_")
    if name not in TOOLS:
        raise SystemExit(f"sg: no tool {argv[0]!r}; `sg` lists them")
    _run(name, TOOLS[name], argv[1:])
    return 0


def _run(name, target, args):
    """Run a tool as `python3 FILE` or `python3 -m MODULE` would, its usage
    naming it `sg NAME`. After --help or an error, the man page's URL."""
    sys.argv = [f"sg {name}", *args]
    helped = bool({"-h", "--help"} & set(args))
    try:
        if target.endswith(".py"):
            path = ROOT / target
            sys.path.insert(0, str(path.parent))
            runpy.run_path(str(path), run_name="__main__")
        else:
            runpy.run_module(target, run_name="__main__")
    except SystemExit as e:
        if helped or e.code not in (None, 0, status.SKIPPED):
            _man(name, e.code)
        raise
    if helped:
        _man(name, 0)


def _man(name, code):
    """Say where the tool's man page is: after its own message, on stderr
    when it failed."""
    url = version.man_url(name)
    if not url:
        return
    out = sys.stdout if code in (None, 0) else sys.stderr
    if isinstance(code, str):          # SystemExit("message"): say it first, as Python would
        print(code, file=sys.stderr)
        sys.exit(f"man page: {url}")
    print(f"man page: {url}", file=out)


def _summary(target, width=64):
    """The first sentence of a tool's docstring, cut to `width`, read
    without importing the tool."""
    path = ROOT / (target if target.endswith(".py") else target.replace(".", "/") + ".py")
    if not path.exists():
        path = path.with_suffix("") / "__init__.py"
    doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) or ""
    first = " ".join(doc.split("\n\n")[0].split()).split(". ")[0].rstrip(".")
    return first if len(first) <= width else first[:width].rsplit(" ", 1)[0] + " …"
