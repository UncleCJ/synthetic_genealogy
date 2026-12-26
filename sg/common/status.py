"""How a step tells the pipeline it warned, did not apply, or failed.

    status.warn("3 places without coordinates", "run sg geocode")
    status.skip("no GEDCOM configured ([gedcom] in family.toml)")
    status.fail("no segment exports found", "list them under [segment_exports]")
    status.progress("places looked up", 300, 7000, minutes=6)

Each is said by a line on stderr the pipeline reads (pipeline(1)): a step
that exits 0 is `ok`, or `warned` when it wrote a `warning:` line; one that
calls skip() exits with SKIPPED and is `skipped` with its reason; any other
exit is `failed`, with the last line of stderr as its error. Run by hand,
the same lines are plain messages. A `progress:` line is shown while the step
runs and is not kept in its log (Clock says them, for a slow phase). A
message says what is wrong; the second argument says what to do about it.
"""
from __future__ import annotations

import re
import sys
import time
from typing import Literal, NamedTuple, NoReturn

Status = Literal["ok", "warned", "skipped", "failed"]
SKIPPED = 3                     # exit status of a step that does not apply
WARNING, SKIP, ERROR, PROGRESS = "warning: ", "skipped: ", "error: ", "progress: "


def _line(prefix: str, msg: str, todo: str | None) -> str:
    return prefix + msg + (f" ({todo})" if todo else "")


def warn(msg: str, todo: str | None = None) -> None:
    """The step goes on, and its result is usable but worth a look."""
    print(_line(WARNING, msg, todo), file=sys.stderr, flush=True)


def skip(reason: str) -> NoReturn:
    """The step does not apply to this family's data; nothing was written."""
    print(SKIP + reason, file=sys.stderr, flush=True)
    raise SystemExit(SKIPPED)


def fail(msg: str, todo: str | None = None) -> NoReturn:
    """The step cannot go on; `todo` says how to fix it."""
    raise SystemExit(_line(ERROR, msg, todo))


class Progress(NamedTuple):
    what: str
    done: int
    total: int
    minutes: int                # left, by the pace so far


_PROGRESS = re.compile(PROGRESS + r"(.*): (\d+) of (\d+), about (\d+) min left$")


def progress(what: str, done: int, total: int, minutes: int) -> None:
    """How far a slow step has come: a step that prints nothing for 40
    minutes is read as a hang, and was."""
    print(f"{PROGRESS}{what}: {done} of {total}, about {minutes} min left", file=sys.stderr, flush=True)


def read_progress(line: str) -> Progress | None:
    """What a progress line says, or None for any other line."""
    m = _PROGRESS.match(line.strip())
    return Progress(m[1], int(m[2]), int(m[3]), int(m[4])) if m else None


class Clock:
    """Seconds per phase of a step, so a slow run says where it went and how
    far it has come. Phases shorter than a second are dropped, the rest go
    into the step's own summary."""

    SAY = 10                  # seconds between lines while a phase is slow

    def __init__(self) -> None:
        self.t = self.last = time.monotonic()
        self.phases: dict[str, float] = {}

    def tick(self, done: int, total: int, what: str) -> None:
        """A progress line, while a phase runs long."""
        now = time.monotonic()
        if now - self.last < self.SAY or not done:
            return
        self.last = now
        progress(what, done, total, round((total - done) * (now - self.t) / done / 60))

    def mark(self, phase: str) -> None:
        now = time.monotonic()
        self.phases[phase] = round(now - self.t, 1)
        self.t = self.last = now

    def said(self) -> dict[str, float]:
        return {f"seconds, {k}": v for k, v in self.phases.items() if v >= 1}


def read(returncode: int, stderr: str) -> tuple[Status, str, list[str]]:
    """The status of a finished step: (status, reason or error,
    warnings)."""
    lines = [ln.strip() for ln in stderr.splitlines() if ln.strip()]
    warnings = [ln[len(WARNING):] for ln in lines if ln.startswith(WARNING)]
    if returncode == SKIPPED:
        reason = next((ln[len(SKIP):] for ln in reversed(lines) if ln.startswith(SKIP)), "")
        return "skipped", reason or "the step does not apply", warnings
    if returncode:
        return "failed", (lines[-1] if lines else f"exit status {returncode}"), warnings
    if warnings:
        n = len(warnings)
        return "warned", warnings[0] + (f" (and {n - 1} more)" if n > 1 else ""), warnings
    return "ok", "", warnings
