"""
Riksarkivet volumes by reference code, through its open OAI-PMH service
(no key, no captcha):

    https://oai-pmh.riksarkivet.se/OAI/?verb=GetRecord
        &identifier=SE/VALA/00472/A II a/3&metadataPrefix=oai_ape_ead

A reference code is the parish archive (SE/VALA/00472) plus series and
volume (A II a/3). One record gives the volume's year range, a content
note (often the page span, read by `page_span`), the image series id (the
viewer is sok.riksarkivet.se/bildvisning/<id>; also a IIIF manifest,
counted by `image_count`) and the volume's catalogue (NAD) page. An
archive's own record (SE/VALA/00100) is its whole inventory, so `volume`,
`image_volume` and `resolve` read from that list; inventories are cached
beside the volume cache (`*_inventory.json`, not committed). Links by
reference code work only in a browser (captcha): for people, never lookups.
How it works: docs/records.md, "References and volumes".

Answers are cached (gazetteer/cache/riksarkivet.json, public); a missing
volume is cached as None. A parish's archive code is found by name through
data.riksarkivet.se/api/records. Sketch: tested on a handful of
Västergötland and Östergötland codes; series names follow the usual
kyrkoarkiv scheme, which some archives deviate from.

    sg riksarkivet "SE/VALA/00472/A II a/3"
    sg riksarkivet Gnosjö
"""
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import gzip
import xml.etree.ElementTree as ET
from pathlib import Path

OAI = "https://oai-pmh.riksarkivet.se/OAI/"
API = "https://data.riksarkivet.se/api/records"
UA = "synthetic-genealogy/0.1 (riksarkivet.py; research sketch)"
XLINK = "{http://www.w3.org/1999/xlink}"

# Series in a Swedish church archive (kyrkoarkiv). Volumes are cited as
# series/volume: "A II a/3" is the third volume of series A II a, never
# "A II" + "a 3".
SERIES = {
    "A I": "husförhörslängd", "A II a": "församlingsbok", "A II": "församlingsbok",
    "A III": "", "A II b": "församlingsbok (bilaga)",
    "B": "flyttningslängd", "B I": "inflyttningslängd", "B II": "utflyttningslängd",
    "C": "födelse- och dopbok", "C I": "födelse- och dopbok",
    "D": "konfirmationsbok", "D I": "konfirmationsbok",
    "E": "lysnings- och vigselbok", "E I": "lysnings- och vigselbok",
    "F": "död- och begravningsbok", "F I": "död- och begravningsbok",
    "H": "bilagor", "K": "räkenskaper", "L": "längder", "N": "kyrkostämma",
}


def series_name(series):
    return SERIES.get(series, "")


def refcode(archive, series, vol):
    return f"{archive}/{series}/{vol}" if archive and series and vol else ""


# A page span at the start of a volume's note: "1-300.", "I. 1 - 275. Södra
# delen.", "Uppslag 401-750.", "Volym 1. Uppslag 1-350.", "I. Fol. 1-200.".
SPAN = re.compile(r"^(?:(?:Volym|Bok)\s+\w+\.\s*)?(?:[IVX]+\.\s*)?"
                  r"(?:(Uppslag|Fol\.?|Folio|Sid(?:or|a)?\.?|s\.|Pag\.?)\s*)?"
                  r"(\d{1,4})\s*[-–]\s*(\d{1,4})(?![\d-])", re.I)


def page_span(note):
    """(first, last, unit) from the start of a volume's note, or None.
    unit is "uppslag" (numbered openings), "folio" or "page". Year spans
    (1918-1938) are not page spans; a span named as pages ("Sid 6351 -
    6600", a town numbering its books on) or past 2030 is."""
    m = SPAN.match((note or "").strip())
    if not m:
        return None
    a, b = int(m.group(2)), int(m.group(3))
    if b <= a or (not m.group(1) and 1500 <= a and b <= 2030 and b - a < 300):
        return None
    w = (m.group(1) or "").lower()
    unit = "uppslag" if w.startswith("uppslag") else "folio" if w.startswith("fol") else "page"
    return a, b, unit


def compact(code):
    """A reference code as copying damages it: no spaces, one case, and
    I, l and 1 (O and 0) alike."""
    return re.sub(r"\s+", "", code).lower().translate(str.maketrans("l1o", "ii0"))


def image_url(images, n):
    return f"https://sok.riksarkivet.se/bildvisning/{images}_{int(n):05d}"


def guess_image(page, pages, count):
    """The image a page is likely on, from its place in the volume's page
    span ("1-250") and image count: a guess (look a few images either side),
    0 when it can't be made."""
    m = re.match(r"(\d+)-(\d+)", pages or "")
    try:
        p, n = int(page), int(float(count))
    except (TypeError, ValueError):
        return 0
    if not m or not n:
        return 0
    a, b = int(m.group(1)), int(m.group(2))
    if not a <= p <= b:
        return 0
    return min(n, max(1, round(1 + (n - 1) * (p - a) / max(1, b - a))))


def page_images(labels):
    """{page: image} from a volume's IIIF canvas labels ("Bild 60 / Sida
    106-107"), images numbered from 1. Where Riksarkivet labels a spread by
    its left page only (every other number), a page missing between two
    labels is the right-hand page of the image labelled one lower."""
    lab = {}
    for i, text in enumerate(labels, 1):
        for x in re.findall(r"Sida\s+(\d+)", text):
            lab.setdefault(int(x), i)
    spread = {p + 1: lab[p] for p in lab if p + 1 not in lab and p + 2 in lab}
    return {**spread, **lab}


def page_guess(lab, page, count, near=1):
    """Images that may hold a page no label names ({page: image} from
    page_images, count images in the volume): the image found by a line
    through the nearest labels on both sides of the page (or the two
    nearest on one side, past the first or last label), and `near` images
    either side. [] with fewer than two labels. A guess, to be read."""
    if len(lab) < 2 or page in lab:
        return []
    below = sorted((p for p in lab if p < page), reverse=True)
    above = sorted(p for p in lab if p > page)
    if below and above:
        a, b = below[0], above[0]
    else:                                  # one side: the nearest, and the nearest on another image
        side = below or above
        a, b = side[0], next((p for p in side if lab[p] != lab[side[0]]), side[0])
    if lab[a] == lab[b]:
        return []
    a, b = (min(p for p in lab if lab[p] == lab[x]) for x in (a, b))   # an image by its left page
    k = (lab[b] - lab[a]) / (b - a)                    # images a page: 1, or 0.5 for spreads
    n = int((lab[a] + k * (page - a) + 1e-9) // 1)      # a spread: its left page's image
    return [i for i in range(n - near, n + near + 1) if 1 <= i <= count]


def side_page(lab, page):
    """The Riksarkivet page a MyHeritage page past the last label may mean
    in a volume labelled one page an image (each opening numbered once):
    MyHeritage counts sides there, about twice the number, as Arkiv Digital
    does (MyHeritage's Swedish church images come from it), so an Arkiv
    Digital "Sida" reads the same way (pairs of
    citations agree within some 7 pages). None elsewhere. Unvalidated
    beyond those pairs: the citation check reads the guess."""
    if len(lab) >= 2 and page > last_label(lab) and folio(lab):
        return page // 2
    return None


STRAY = 20      # pages a lone end label may run ahead of the last before it is a stray


def last_label(lab):
    """The volume's last labelled page: the highest label, unless the label
    on the last labelled image jumps more than STRAY pages (and four a
    skipped image) above the one before, a lone number on a cover or a
    stray (Riksarkivet's "Sida 1004" after p. 503 on the next image)."""
    if len(lab) >= 3:
        (p0, i0), (p1, i1) = sorted(lab.items(), key=lambda kv: (kv[1], kv[0]))[-2:]
        if p1 > p0 + STRAY + 4 * (i1 - i0):
            return max(p for p in lab if p != p1)
    return max(lab)


def folio(lab):
    """Is the volume labelled one page an image (each opening numbered
    once), where MyHeritage may count sides?"""
    return len(lab) >= 2 and len(lab) <= 1.1 * len(set(lab.values()))


def side_window(lab, half, count):
    """Images around a halved page (8 below, 4 above: on the maintainer's tree the
    person's row was mostly at or below it); [] when no image fits."""
    n = lab.get(half) or next(iter(page_guess(lab, half, count, near=0)), None)
    return [i for i in range(n - 8, n + 5) if 1 <= i <= count] if n else []


def cited_guess(lab, page, count):
    """Images that may hold a cited page no label names: around the halved
    page where MyHeritage counts sides (side_page, side_window), else
    page_guess."""
    h = side_page(lab, page)
    return page_guess(lab, page, count) if h is None else side_window(lab, h, count)


def shelf_pages(root):
    """{image series: {page: image}} for every volume on the archive shelf
    (shelf(1)), from its manifest; a page no label names comes from the
    number written on the page (written_pages). {} without a shelf."""
    written = written_pages(root)
    return {vid: {**written.get(vid, {}), **page_images(_label(c["label"]) for c in items)}
            for vid, items in _manifests(root)}


def _either(caption):
    """A caption and its readings with one "X eller Y" alternative resolved:
    "göteborgs gustavi eller domkyrkoförsamlings kyrkoarkiv" also reads as
    "göteborgs domkyrkoförsamlings ..." and "göteborgs gustavi kyrkoarkiv"."""
    out = {caption}
    m = re.search(r"(\S+) eller (\S+)", caption)
    if m:
        out |= {caption[:m.start()] + m[2] + caption[m.end():], caption[:m.start()] + m[1] + caption[m.end():]}
    return out


def shelf_image_counts(root):
    """{image series: number of images} for every volume on the shelf, from
    its manifest. {} without a shelf."""
    return {vid: len(items) for vid, items in _manifests(root)}


def _manifests(root):
    """(image series, manifest items) for each volume on the shelf."""
    for m in Path(root).glob("*/*/manifest.json.gz"):
        try:
            items = json.loads(gzip.decompress(m.read_bytes()))["items"]
        except (OSError, ValueError, KeyError):
            continue
        yield m.parent.name.rsplit(" ", 1)[-1], items


def written_pages(root):
    """{image series: {page: image}} from the page numbers written on the
    pages (`shelf pages`: ROOT/pages.tsv, read or fitted in a run; a spread's
    "448-449" gives both pages). Where Riksarkivet labels images by count
    while the book numbers its sides, MyHeritage cites the written number.
    Only where the number differs from the label or there is none: one
    that agrees adds nothing, and would hide a cited page past the labels
    that MyHeritage counted by sides (side_page). {} without the file."""
    out = {}
    p = Path(root) / "pages.tsv"
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8").splitlines()[1:]:
        f = line.split("\t")
        if len(f) < 5 or not f[3] or not f[1].isdigit() or f[4].startswith("agrees"):
            continue
        for x in f[3].split("-"):
            if x.isdigit():
                out.setdefault(f[0], {}).setdefault(int(x), int(f[1]))
    return out


def written_guess(written, page, count, reach=12):
    """Images that may hold a page no label names, from the written page
    numbers nearest it (page_guess on written_pages), when one lies within
    `reach` pages: further off, another bound book may start. []
    otherwise."""
    if not written or page in written or min(abs(p - page) for p in written) > reach:
        return []
    return page_guess(written, page, count)


def _label(x):
    """A IIIF language map's Swedish text (else any)."""
    if isinstance(x, dict):
        for k in ("sv", "none", "en"):
            if k in x:
                return " ".join(x[k])
    return str(x)


def link(r):
    """The best Riksarkivet link for a citation row (volume_refs.csv
    columns): (url, how) with how "image" (the cited image), "≈image" (a
    guess from the page), "volume" (the image viewer) or "catalogue" (NAD);
    ("", "") when there is none. Riksarkivet's images are free, so these
    stand in for MyHeritage's and Arkiv Digital's paywalled links."""
    g = lambda k: str(r.get(k, "") or "")
    if g("image_id") and g("image_no"):
        return image_url(g("image_id"), int(float(g("image_no")))), "image"
    if g("ra_status") != "found":
        return "", ""
    n = guess_image(g("page"), g("ra_pages"), g("ra_image_count"))
    if n and g("ra_images"):
        return image_url(g("ra_images"), n), "≈image"
    if g("ra_viewer"):
        return g("ra_viewer"), "volume"
    return (g("ra_nad"), "catalogue") if g("ra_nad") else ("", "")


def _read(resp, limit=180):
    """A response body, given up (OSError, so the caller retries) when it
    takes longer than `limit` seconds in all: the socket timeout alone lets
    a trickling download run for hours (seen once, 2026-11-12)."""
    t0, parts = time.monotonic(), []
    while chunk := resp.read(65536):
        parts.append(chunk)
        if time.monotonic() - t0 > limit:
            raise TimeoutError(f"download took over {limit} s")
    return b"".join(parts)


# Record creators of a härad's parishes, by kind -> the word their archive's
# caption carries (docs/archive-sources.md, "By question").
CREATOR_KINDS = {"court": "häradsrätt", "tax": "fögderi"}


def harad_stem(harad):
    """"Västbo härad" -> "Västbo", "Frösåkers skeppslag" -> "Frösåkers": the
    name as archive captions use it ("Västbo häradsrätts arkiv")."""
    return re.sub(r"\s+(härad|skeppslag|tingslag)$", "", (harad or "").strip())


# A body beside the court, not the court itself: "Ägodelningsrättens vid
# X häradsrätt", "Expropriationsdomstolens för …", "Inskrivningsdomarens i …".
SIDE_BODY = re.compile(r"^\w+s (vid|för|i) ")


def names_harad(caption, stem):
    """Whether an archive caption names the härad by its own name: the
    stem, a genitive s allowed ("Marks häradsrätt" for Mark), and no other
    name glued to it ("Västra Hisings" is not Västra härad, "Södra Möre"
    not Möre)."""
    for m in re.finditer(rf"(?<!\w){re.escape(stem)}s?(?!\w)", caption):
        before = caption[:m.start()].split()
        after = caption[m.end():].split()
        if before and before[-1][:1].isupper() and not before[-1].endswith(","):
            continue
        if after and after[0][:1].isupper():
            continue
        return True
    return False


def archive_of(code):
    return "/".join(code.split("/")[:3])


class Riksarkivet:
    def __init__(self, cache=None):
        self.cache_path = Path(cache) if cache else None
        self.cache, self.inv = {}, {}
        if self.cache_path and self.cache_path.exists():
            self.cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
        self.inv_path = self.cache_path.with_name(self.cache_path.stem + "_inventory.json") \
            if self.cache_path else None
        if self.inv_path and self.inv_path.exists():
            self.inv = json.loads(self.inv_path.read_text(encoding="utf-8"))

    def save(self):
        if self.cache_path:
            # sorted, so parallel sessions' new entries land apart and merge
            self.cache_path.write_text(json.dumps(self.cache, ensure_ascii=False, indent=0,
                                                  sort_keys=True),
                                       encoding="utf-8")
            self.inv_path.write_text(json.dumps(self.inv, ensure_ascii=False, separators=(",", ":")),
                                     encoding="utf-8")

    def volume(self, code, offline=False):
        """Reference code -> dict(code, years, note, images, viewer,
        manifest, nad, pages) or None when Riksarkivet has no such volume.
        Read from the archive's inventory; entries cached before NAD links
        were kept are refreshed from it."""
        hit = self.cache.get(code, False)
        if offline or hit is None or (hit and "nad" in hit):
            return hit or None
        inv = self.inventory(archive_of(code))
        if inv is not None and code in inv:
            self.cache[code] = inv[code]
            return inv[code]
        if hit:                                   # gone from the inventory: keep what we had
            return hit
        v = self._record(code)
        self.cache[code] = v
        return v

    def inventory(self, archive, offline=False):
        """Archive reference code -> {volume code: volume dict}, or None if
        Riksarkivet has no record of the archive."""
        if archive in self.inv or offline:
            return self.inv.get(archive)
        raw = self._get(archive)
        out = None
        if raw is not None:
            root = ET.fromstring(raw)
            out = {}
            for c in root.iter():
                if c.tag.endswith("}c") and "volym" in (c.get("level"), c.get("otherlevel")):
                    v = _parse_unit(c)
                    if v:
                        out[v["code"]] = v
            self.cache[f"series:{archive}"] = _series_titles(root)
        self.inv[archive] = out
        return out

    def series_titles(self, archive, offline=False):
        """Archive reference code -> {series ("F II"): title ("Bouppteckningar
        och arvskiften")}. Cached apart from the inventory, so an inventory
        read before titles were kept is fetched once more."""
        key = f"series:{archive}"
        if key not in self.cache and not offline:
            raw = self._get(archive)
            self.cache[key] = _series_titles(ET.fromstring(raw)) if raw is not None else {}
        return self.cache.get(key, {})

    def imaged_series(self, archive, offline=False):
        """Archive reference code -> one dict per series that has images:
        series, title, volumes (all), imaged, years (first–last imaged)."""
        groups = {}
        for code, v in (self.inventory(archive, offline=offline) or {}).items():
            groups.setdefault(code[len(archive) + 1:].rsplit("/", 1)[0], []).append(v or {})
        titles = self.series_titles(archive, offline=offline)
        out = []
        for series, vols in groups.items():
            imaged = [v for v in vols if v.get("images")]
            if imaged:
                years = [int(y) for v in imaged for y in re.findall(r"\b1\d{3}\b", v.get("years", ""))]
                out.append(dict(series=series, title=titles.get(series, ""), volumes=len(vols),
                                imaged=len(imaged),
                                years=f"{min(years)}–{max(years)}" if years else ""))
        return out

    def resolve(self, code, offline=False):
        """A volume whose code differs from `code` only as copying damages
        one (compact), when exactly one in the archive's inventory does."""
        inv = self.inventory(archive_of(code), offline=offline) or {}
        hits = [v for c, v in inv.items() if compact(c) == compact(code)]
        return hits[0] if len(hits) == 1 else None

    def image_count(self, v, offline=False):
        """Number of images in the volume (canvases of its IIIF manifest),
        kept in the volume dict; None without a manifest."""
        if not v or not v.get("manifest"):
            return None
        if "image_count" in v or offline:
            return v.get("image_count")
        req = urllib.request.Request(v["manifest"], headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
        try:
            time.sleep(0.2)
            r = urllib.request.urlopen(req, timeout=60)
            raw = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            d = json.loads(raw)
            n = len(d["items"] if "items" in d else d["sequences"][0]["canvases"])
        except (OSError, ValueError, KeyError, IndexError):
            return None
        v["image_count"] = n
        if v["code"] in self.cache and self.cache[v["code"]] is not v:
            self.cache[v["code"]]["image_count"] = n
        return n

    def _record(self, code):
        raw = self._get(code)
        return _parse(code, raw) if raw is not None else None

    def _get(self, identifier):
        """The OAI-PMH record for a reference code, or None if it doesn't exist."""
        url = OAI + "?" + urllib.parse.urlencode(
            dict(verb="GetRecord", identifier=identifier, metadataPrefix="oai_ape_ead"))
        for attempt in range(4):
            time.sleep(0.5)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                raw = _read(urllib.request.urlopen(req, timeout=60))
                break
            except urllib.error.HTTPError as e:     # 404 + idDoesNotExist
                raw = e.read()
                if b"idDoesNotExist" in raw:
                    return None
                if 400 <= e.code < 500 and e.code != 429:
                    return None     # a request Riksarkivet will never answer (bad code)
                time.sleep(5 * (attempt + 1))
            except OSError:
                time.sleep(5 * (attempt + 1))
        else:
            raise RuntimeError(f"Riksarkivet unreachable for {identifier}")
        return None if b"idDoesNotExist" in raw else raw


    def image_volume(self, image_id, archives, offline=False):
        """The volume whose image series is `image_id`, among the volumes of
        `archives` (reference codes), or None. Riksarkivet's records list
        each volume's image series, so a bare image link is matched exactly,
        not guessed; the candidate archives come from the event it is cited
        for; each archive's inventory lists every volume."""
        for v in self.cache.values():               # seen already
            if isinstance(v, dict) and v.get("images") == image_id:
                return v
        for archive in archives:
            for code, v in (self.inventory(archive, offline=offline) or {}).items():
                if v.get("images") == image_id:
                    self.cache[code] = v
                    return v
        return None

    def archive_codes(self, parish, offline=False):
        """Parish name -> reference codes of archives captioned "<parish>
        kyrkoarkiv" or "<parish>s kyrkoarkiv" (one, normally; several if
        parishes share a name; a double name counts by either half, "Göteborgs
        Gustavi eller Domkyrkoförsamlings kyrkoarkiv"). Uses the open search
        API's PartOfArchive facet, so no Wikidata is needed."""
        key = f"archive:{parish}"
        if key in self.cache or offline:
            return self.cache.get(key, [])
        want = {f"{parish} kyrkoarkiv".lower(), f"{parish}s kyrkoarkiv".lower()}
        hits = self._api(text=parish, max=1)
        captions = [v["value"] for f in hits.get("facets", []) if f["name"] == "PartOfArchive"
                    for v in f["values"] if _either(v["value"].lower()) & want]
        codes = set()
        for cap in captions:
            r = self._api(text=parish, max=10, facet=f"PartOfArchive:{cap}")
            for item in r.get("items") or []:
                rc = item.get("metadata", {}).get("referenceCode", "")
                if rc.count("/") >= 2:
                    codes.add("/".join(rc.split("/")[:3]))
        self.cache[key] = sorted(codes)
        return self.cache[key]

    def archives_captioned(self, text, keep, offline=False):
        """Search text -> {caption: [archive reference codes]} for the
        archives (the search's PartOfArchive facet) whose caption `keep`
        accepts. Facets and codes are cached by text and caption."""
        key = f"captions:{text}"
        if key not in self.cache and not offline:
            hits = self._api(text=text, max=1)
            self.cache[key] = [v["value"] for f in hits.get("facets", [])
                               if f["name"] == "PartOfArchive" for v in f["values"]]
        return {cap: self._caption_codes(text, cap, offline)
                for cap in self.cache.get(key, []) if keep(cap)}

    def _caption_codes(self, text, caption, offline=False):
        key = f"codes:{caption}"
        if key in self.cache or offline:
            return self.cache.get(key, [])
        r = self._api(text=text, max=10, facet=f"PartOfArchive:{caption}")
        rcs = (item.get("metadata", {}).get("referenceCode", "") for item in r.get("items") or [])
        self.cache[key] = sorted({"/".join(rc.split("/")[:3]) for rc in rcs if rc.count("/") >= 2})
        return self.cache[key]

    def creator_archives(self, harad, offline=False):
        """Härad name ("Västbo härad") -> {kind: {caption: [codes]}} for the
        record creators of its parishes found by name: "court" (captions
        naming the härad and a häradsrätt, joint courts included), "tax"
        (naming it and a fögderi: häradsskrivare, kronofogde). Courts named
        only by domsaga, and fögderier named after another härad or a town,
        are missed: the result is candidates, not the full list."""
        stem = harad_stem(harad)
        if not stem:
            return {}
        out = {}
        for kind, word in CREATOR_KINDS.items():
            found = self.archives_captioned(
                f"{stem} {word}", lambda c, k=kind, w=word: w in c.lower() and names_harad(c, stem)
                and not (k == "court" and SIDE_BODY.match(c)), offline=offline)
            if found:
                out[kind] = found
        return out

    def _api(self, **params):
        url = API + "?" + urllib.parse.urlencode(params)
        for attempt in range(4):
            time.sleep(0.5)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                return json.load(urllib.request.urlopen(req, timeout=60))
            except urllib.error.HTTPError as e:
                if 400 <= e.code < 500 and e.code != 429:
                    return {}
                time.sleep(5 * (attempt + 1))
            except OSError:
                time.sleep(5 * (attempt + 1))
        raise RuntimeError(f"Riksarkivet search unreachable: {params}")


def _parse(code, raw):
    root = ET.fromstring(raw)
    if any(e.tag.endswith("error") for e in root.iter()):
        return None
    arch = next((e for e in root.iter() if e.tag.endswith("archdesc")), root)
    v = _parse_unit(arch, own=False)
    if v:
        v["code"] = code
    return v


def _parse_unit(el, own=True):
    """One volume's facts from its EAD element (an inventory's <c>, or a
    record's <archdesc>). With own, only the element's own <did> and
    notes are read, not those of units inside it."""
    def kids(e):
        return [d for k in e if not k.tag.endswith("}c") for d in k.iter()] if own else list(e.iter())
    did = next((k for k in el if k.tag.endswith("did")), None)
    if did is None:
        return None
    code = next((e.text for e in did if e.tag.endswith("unitid")), "") or ""
    date = next((e.text for e in did if e.tag.endswith("unitdate")), "") or ""
    notes = [" ".join("".join(p.itertext()).split())
             for e in kids(el) if e.tag.endswith(("odd", "scopecontent"))
             for p in e if p.tag.endswith("p")]
    note = " ".join(n for n in notes if n)
    out = dict(code=code.strip(), years=date.replace("--", "–"), note=note,
               images="", viewer="", manifest="", nad="", pages="")
    for e in did:
        if not e.tag.endswith("dao"):
            continue
        href, role = e.get(XLINK + "href", ""), e.get(XLINK + "role", "")
        if role == "MANIFEST":
            out["manifest"] = href
        m = re.search(r"bildvisning/(\w+)", href) or re.search(r"arkis!(\w+?)(?:_\d+)?/", href)
        if m and not out["images"]:
            out["images"] = m.group(1)
            out["viewer"] = f"https://sok.riksarkivet.se/bildvisning/{m.group(1)}"
    for e in kids(el):
        if e.tag.endswith("extref") and "Post i NAD" in "".join(e.itertext()):
            out["nad"] = e.get(XLINK + "href", "")
            break
    out["pages"] = span_text(note)
    return out


def _series_titles(root):
    """An inventory's series: {"F II": "Bouppteckningar och arvskiften"}."""
    out = {}
    for c in root.iter():
        if c.tag.endswith("}c") and c.get("level") == "series":
            did = next((k for k in c if k.tag.endswith("did")), None)
            if did is None:
                continue
            uid = next(("".join(e.itertext()).strip() for e in did if e.tag.endswith("unitid")), "")
            title = next((" ".join("".join(e.itertext()).split()) for e in did
                          if e.tag.endswith("unittitle")), "")
            if uid.count("/") >= 3:
                out[uid.split("/", 3)[3]] = title
    return out


def span_text(note):
    """A note's page span as volume_refs writes it ("1-300", "401-750
    uppslag"), or ""."""
    span = page_span(note)
    return f"{span[0]}-{span[1]}" + ("" if span[2] == "page" else f" {span[2]}") if span else ""


if __name__ == "__main__":
    if not sys.argv[1:] or sys.argv[1].startswith("-"):
        raise SystemExit("usage: riksarkivet.py <reference code | parish name> ...")
    ra = Riksarkivet(Path(__file__).resolve().parents[2] / "gazetteer" / "cache" / "riksarkivet.json")
    for c in sys.argv[1:]:
        if c.startswith("SE/"):
            print(json.dumps(ra.volume(c) or ra.resolve(c), ensure_ascii=False, indent=1))
        else:
            print(c, ra.archive_codes(c))
    ra.save()
