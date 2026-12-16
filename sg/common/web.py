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

Caching stays with each caller (its own cache file or folder): what is
kept, and under which key, is the caller's knowledge. Nothing here
writes files.
"""
from __future__ import annotations

import gzip
import json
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


def _wait_turn(host: str, pace: float | None) -> None:
    gap = PACE.get(host, DEFAULT_PACE) if pace is None else pace
    with _lock:
        wait = _last.get(host, 0.0) + gap - time.monotonic()
    if wait > 0:
        time.sleep(wait)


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
    Unreachable when every try failed."""
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    host = urllib.parse.urlsplit(url).hostname or ""
    h = {"User-Agent": user_agent(), "Accept-Encoding": "gzip", **(headers or {})}
    err: Exception | None = None
    for attempt in range(tries):
        _wait_turn(host, pace)
        said: Message | None = None
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                return Response(r.status, _body(_read(r, limit), r.headers), r.headers)
        except urllib.error.HTTPError as e:
            with e:
                if 400 <= e.code < 500 and e.code not in RETRY:
                    return Response(e.code, _body(e.read(), e.headers), e.headers)
            err, said = e, e.headers
        except (OSError, ValueError) as e:      # lost connection, timeout, a broken gzip
            err = e
        finally:
            _done(host)
        if attempt + 1 < tries:
            time.sleep(_backoff(attempt, said))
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
