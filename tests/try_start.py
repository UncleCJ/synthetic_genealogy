"""Run a double-click start as a newcomer would, for real: on a computer
without uv it is fetched, then Enter at every question on a made-up family,
until the pages answer. CI does this on Windows and macOS.

    python tests/try_start.py        # standard library only
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 900                          # seconds; the first time fetches Python and the packages


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    folder = Path(tempfile.mkdtemp()) / "min familj"
    (folder / "input").mkdir(parents=True)
    source = (ROOT / "tests" / "test_first_run.py").read_text(encoding="utf-8")
    made_up: dict = {}
    exec(source[source.index("def _person"):source.index("def bring")], made_up)    # without its imports
    (folder / "input" / "tree.ged").write_text(made_up["TREE"], encoding="utf-8")
    (folder / "input" / "segments.csv").write_text(made_up["SEGMENTS"], encoding="utf-8")
    start = ["cmd", "/c", str(ROOT / "Start.cmd")] if os.name == "nt" else [str(ROOT / "Start.command")]
    env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    if os.environ.get("CI"):
        env["UV_PYTHON_PREFERENCE"] = "only-managed"     # fetch Python too, as for someone without one
    run = subprocess.Popen([*start, str(folder), "--lang", "sv"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, env=env, start_new_session=os.name != "nt")
    timer = threading.Timer(LIMIT, stop, [run])
    timer.start()
    page, began, said = None, time.time(), b""
    while chunk := os.read(run.stdout.fileno(), 65536):
        said += chunk
        sys.stdout.buffer.write(chunk)
        sys.stdout.flush()
        if said.endswith(b": "):         # a question: one Enter each, as cmd's own prompt
            run.stdin.write(b"\n")       # takes all that is typed ahead
            run.stdin.flush()
        if url := re.search(rb"http://127\.0\.0\.1:\d+/", said):
            page = urllib.request.urlopen(url[0].decode(), timeout=20).status
            break
    timer.cancel()
    stop(run)
    print(f"{time.time() - began:.0f} s; the home page answered {page}")
    record = folder / "output" / "BUILD.json"
    steps = json.loads(record.read_text(encoding="utf-8"))["steps"] if record.exists() else []
    failed = {s["name"]: s["error"] for s in steps if s["status"] == "failed"}
    if page != 200 or failed:
        raise SystemExit(f"failed: {failed or 'no page'}")


def stop(run: subprocess.Popen) -> None:
    """The start and everything under it."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(run.pid)], capture_output=True)
    else:
        try:
            os.killpg(run.pid, 15)
        except ProcessLookupError:
            pass


if __name__ == "__main__":
    main()
