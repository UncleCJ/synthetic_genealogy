"""Fetch IIIF regions politely, cached on disk. Limited scope (POC).
sg fetch SERIES first last region size outdir
region: full | x,y,w,h (pixels) ; size: full | w, (e.g. 1600,)
The server is IIIF level 1: no pct: regions. Man page: docs/man/fetch.1.md."""
import sys
import time
from pathlib import Path

from sg.common import web

REF = "https://sok.riksarkivet.se/"


def get(series, n, region="full", size="full", outdir=Path("img")):
    key = f"{series}_{n:05d}"
    out = outdir / f"{key}_{region.replace(':', '').replace(',', '-')}_{size.replace(',', '')}.jpg"
    if out.exists():
        return out, False
    url = f"https://lbiiif.riksarkivet.se/v2/arkis!{key}/{region}/{size}/0/default.jpg"
    r = web.get(url, headers={"Referer": REF})
    if not r.ok:
        raise web.Refused(r.status, url)
    out.write_bytes(r.body)
    return out, True


if __name__ == "__main__":
    if len(sys.argv) != 7 or not (sys.argv[2].isdigit() and sys.argv[3].isdigit()) \
            or int(sys.argv[2]) > int(sys.argv[3]):
        raise SystemExit(__doc__)
    s, a, b, region, size, od = sys.argv[1:7]
    od = Path(od); od.mkdir(parents=True, exist_ok=True)
    for n in range(int(a), int(b) + 1):
        try:
            p, fresh = get(s, n, region, size, od)
            print(n, p.name, p.stat().st_size)
            if fresh:
                time.sleep(1.0)
        except Exception as e:
            print(n, "ERR", e)
