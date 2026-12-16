"""How a step tells the pipeline it warned, did not apply, or failed.

    status.warn("3 places without coordinates", "run sg geocode")
    status.skip("no GEDCOM configured ([gedcom] in family.toml)")
    status.fail("no segment exports found", "list them under [segment_exports]")

Each is said by a line on stderr the pipeline reads (pipeline(1)): a step
that exits 0 is `ok`, or `warned` when it wrote a `warning:` line; one that
calls skip() exits with SKIPPED and is `skipped` with its reason; any other
exit is `failed`, with the last line of stderr as its error. Run by hand,
the same lines are plain messages. A message says what is wrong; the second
argument says what to do about it.
"""
from __future__ import annotations

import sys
from typing import Literal, NoReturn

Status = Literal["ok", "warned", "skipped", "failed"]
SKIPPED = 3                     # exit status of a step that does not apply
WARNING, SKIP, ERROR = "warning: ", "skipped: ", "error: "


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
