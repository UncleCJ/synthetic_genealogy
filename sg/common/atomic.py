"""Replace a file whole, so a reader or a parallel session never sees half
of it: write a temporary file beside it, then rename it over the old one.

    atomic.write(cache_path, json.dumps(cache))     # text, as UTF-8
    atomic.write(path, pickle.dumps(result))        # bytes as they are

The temporary name carries the process id, so two sessions saving the same
shared cache never write into one temporary file; the last rename wins.
"""
from __future__ import annotations

import os
from pathlib import Path


def write(path: Path, data: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)      # a new family's cache/
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    if isinstance(data, str):
        tmp.write_text(data, encoding="utf-8")
    else:
        tmp.write_bytes(data)
    os.replace(tmp, path)
