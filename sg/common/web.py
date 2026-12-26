"""One web client for every module that fetches: who we are, how often we
ask, how long we wait, and when we try again.

    r = web.get(url, {"q": "Exempelby"})      # Response: status, body, headers
    data = web.get_json(url, params)          # the body as JSON; Refused on 4xx
    rows = web.sparql(query, endpoint)        # SPARQL results as plain dicts

- **User-Agent:** one for the project, naming the code's version and the
  repository (`version.current()`), so a service sees which release asks.
- **Pacing per host:** requests to one host are at least PACE seconds
  apart (DEFAULT_PACE for a host not listed), counted from the end of the
  last one; the sum of all modules is what a service sees.
- **Timeouts:** `timeout` for the socket, and a whole download given up
  after `limit` seconds, since a trickling body can outlast any socket
  timeout.
- **Retries:** a lost connection, 408, 429 and 5xx are tried again,
  `tries` times in all, waiting Retry-After when the server says, else
  5, 10, 20 … seconds (at most 300); then Unreachable. Another 4xx is an
  answer: get() returns it, get_json() raises Refused.
- Gzip is asked for and undone.
- **Offline:** with SG_OFFLINE=1 nothing is asked: get() raises Offline (an
  Unreachable) at once and counts the question as `unasked`, by which the
  pipeline knows which steps to run again with the network.
- **Counts:** per host, requests, retries, refusals, failures, bytes,
  seconds in requests and seconds waiting (pacing and back-off). When a
  process that fetched exits, one `web: ` line per host goes to stderr
  (`host requests=… retried=… …`); the pipeline reads them into BUILD.json
  (read()), and a tool run by hand shows them.

Caching stays with each caller (public answers in the web caches,
webcache.py): what is kept, and under which key, is the caller's
knowledge. Nothing here writes files.
"""
from __future__ import annotations

import atexit
import gzip
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from email.message import Message
from typing import Any

from sg.common import version

# Seconds between requests to one host. Nominatim's policy asks for at most
# one a second; the rest is courtesy, as each module had it before.
PACE = {
    "www.wikidata.org": 1.0, "query.wikidata.org": 1.0, "qlever.cs.uni-freiburg.de": 1.0,
    "nominatim.openstreetmap.org": 1.1, "api.openstreetmap.org": 1.0, "tora.entryscape.net": 1.0,
    "api.wikitree.com": 1.0, "www.wikitree.com": 1.0,
    "oai-pmh.riksarkivet.se": 0.5, "data.riksarkivet.se": 0.5, "sok.riksarkivet.se": 0.5,
    "lbiiif.riksarkivet.se": 0.5,
}
DEFAULT_PACE = 1.0
RETRY = (408, 429)                      # client errors worth trying again


class Unreachable(RuntimeError):
    """No answer after every try (the network, or the server, is down)."""


class Offline(Unreachable):
    """Not asked: SG_OFFLINE is set."""


class Refused(RuntimeError):
    """The server answered with a client error (4xx) that a retry won't change."""

    def __init__(self, status: int, url: str):
        super().__init__(f"{url}: HTTP {status}")
        self.status = status


@dataclass(frozen=True)
class Response:
    status: int
    body: bytes
    headers: Message

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300

    def text(self) -> str:
        return self.body.decode("utf-8")

    def json(self) -> Any:
        return json.loads(self.body)


def user_agent() -> str:
    return f"synthetic-genealogy/{version.current().label.replace('/', '-')} (+{version.REPO})"


_last: dict[str, float] = {}            # host -> when its last request ended
_lock = threading.Lock()

# host -> counts; seconds are rounded when said
COUNTS = ("requests", "retried", "refused", "failed", "bytes", "seconds", "waited", "unasked")
stats: dict[str, dict[str, float]] = {}


def _count(host: str, **add: float) -> None:
    with _lock:
        c = stats.setdefault(host, dict.fromkeys(COUNTS, 0))
        for k, v in add.items():
            c[k] += v


def offline() -> bool:
    """Whether to do with the answers already saved (SG_OFFLINE=1)."""
    return os.environ.get("SG_OFFLINE") == "1"


def unasked(url: str) -> None:
    """Count a question left for a run with the network, for a caller that
    knows without calling get()."""
    _count(urllib.parse.urlsplit(url).hostname or "", unasked=1)


def _sleep(host: str, seconds: float) -> None:
    if seconds > 0:
        time.sleep(seconds)
        _count(host, waited=seconds)


def _wait_turn(host: str, pace: float | None) -> None:
    gap = PACE.get(host, DEFAULT_PACE) if pace is None else pace
    with _lock:
        wait = _last.get(host, 0.0) + gap - time.monotonic()
    _sleep(host, wait)


def _done(host: str) -> None:
    with _lock:
        _last[host] = time.monotonic()


def _read(resp: Any, limit: float) -> bytes:
    """The body, given up (TimeoutError, so it is retried) after `limit`
    seconds in all."""
    t0, parts = time.monotonic(), []
    while chunk := resp.read(65536):
        parts.append(chunk)
        if time.monotonic() - t0 > limit:
            raise TimeoutError(f"download took over {limit:.0f} s")
    return b"".join(parts)


def _body(raw: bytes, headers: Message) -> bytes:
    return gzip.decompress(raw) if headers.get("Content-Encoding") == "gzip" else raw


def _backoff(attempt: int, headers: Message | None) -> float:
    after = (headers or {}).get("Retry-After", "")
    return float(after) if after.isdigit() else min(300.0, 5.0 * 2 ** attempt)


def get(url: str, params: Mapping[str, Any] | None = None, *, headers: Mapping[str, str] | None = None,
        timeout: float = 60, limit: float = 180, tries: int = 4, pace: float | None = None) -> Response:
    """GET `url` (with `params` as its query), paced and retried as above.
    Returns the response, a 4xx other than 408 and 429 included; raises
    Unreachable when every try failed, Offline when none may be made."""
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    host = urllib.parse.urlsplit(url).hostname or ""
    if offline():
        unasked(url)
        raise Offline(f"{host} not asked (SG_OFFLINE)")
    h = {"User-Agent": user_agent(), "Accept-Encoding": "gzip", **(headers or {})}
    err: Exception | None = None
    for attempt in range(tries):
        _wait_turn(host, pace)
        said: Message | None = None
        t0, size = time.monotonic(), 0
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                raw = _read(r, limit)
                size = len(raw)
                return Response(r.status, _body(raw, r.headers), r.headers)
        except urllib.error.HTTPError as e:
            with e:
                if 400 <= e.code < 500 and e.code not in RETRY:
                    raw = e.read()
                    size = len(raw)
                    _count(host, refused=1)
                    return Response(e.code, _body(raw, e.headers), e.headers)
            err, said = e, e.headers
        except (OSError, ValueError) as e:      # lost connection, timeout, a broken gzip
            err = e
        finally:
            _done(host)
            _count(host, requests=1, bytes=size, seconds=time.monotonic() - t0)
        if attempt + 1 < tries:
            _count(host, retried=1)
            _sleep(host, _backoff(attempt, said))
    _count(host, failed=1)
    raise Unreachable(f"{host} did not answer after {tries} tries ({err})")


def get_json(url: str, params: Mapping[str, Any] | None = None, **kw: Any) -> Any:
    """The answer as JSON; Refused on a client error."""
    r = get(url, params, **kw)
    if not r.ok:
        raise Refused(r.status, url)
    return r.json()


def sparql(query: str, endpoint: str, **kw: Any) -> list[dict[str, str]]:
    """A SPARQL SELECT's rows, each binding as its plain value."""
    kw.setdefault("timeout", 300)
    kw.setdefault("limit", 600)
    ans = get_json(endpoint, {"query": query}, headers={"Accept": "application/sparql-results+json"}, **kw)
    return [{k: v["value"] for k, v in row.items()} for row in ans["results"]["bindings"]]


# --- counts ------------------------------------------------------------------

PREFIX = "web: "
LINE = re.compile(r"^web: (\S+) (.*)$")


def say() -> list[str]:
    """One line per host this process asked: `web: host requests=12 …`."""
    with _lock:
        return [PREFIX + host + " " + " ".join(f"{k}={round(c[k], 1) if isinstance(c[k], float) else c[k]}"
                                               for k in COUNTS)
                for host, c in sorted(stats.items())]


def _at_exit() -> None:
    for line in say():
        print(line, file=sys.stderr, flush=True)


atexit.register(_at_exit)


def read(stderr: str) -> dict[str, dict[str, float]]:
    """The counts a finished process said, by host (say()'s lines)."""
    out: dict[str, dict[str, float]] = {}
    for ln in stderr.splitlines():
        if m := LINE.match(ln.strip()):
            out[m[1]] = {k: float(v) if "." in v else int(v)
                         for k, v in (kv.split("=", 1) for kv in m[2].split()) if k in COUNTS}
    return out


def total(per_step: list[dict[str, dict[str, float]]]) -> dict[str, dict[str, float]]:
    """Counts summed by host over several processes."""
    out: dict[str, dict[str, float]] = {}
    for counts in per_step:
        for host, c in counts.items():
            t = out.setdefault(host, dict.fromkeys(COUNTS, 0))
            for k in COUNTS:
                t[k] = round(t[k] + c.get(k, 0), 1)
    return out
