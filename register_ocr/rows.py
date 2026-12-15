"""The cited people's rows on the shelf: moves and remarks (sketch, unvalidated).

sg rows [ROOT] [--person MH:ID]   (ROOT: the shelf, default <data_dir>/archive;
the family is FAMILY_CONFIG, default family.toml)

Text only: works on the line files the shelf already holds (Vision's
ocr/<image>.vision.tsv, TrOCR's .trocr.tsv on the same boxes, cells.py's
.cols.tsv where read_pages ran) and reads no image. For each citation in
the family's volume_refs.csv on a page with line files:

- columns: printed headers in the top quarter name them (HEADERS below);
  a kind the page lacks comes from the volume's other pages (where it
  stands on three or more); each line goes to the nearest header by x;
- the person's rows: everyone cited on the page is placed at once; each
  line in the name column goes to the person whose name and birth (the
  birth against the tree's, read on the same height) it fits best, and a
  person keeps every line won at score 0.9 or more (one who left and came
  back stands in two rows), else their best line, as unsure. A row runs
  from halfway up to the previous name (a note starts above the name)
  down to the next name;
- every line in that row by column. Moved in/out are parsed into year and
  parish (cells.py's cells where they exist, else the lines); anything in
  another column than name, birth, moves, death, marriage or occupation is
  a remark (lyte, frejd, notes, reading, communion, vaccination, military,
  guardian; a line in the name column is a name, not a remark), as is
  any line with a word from WORDS (sinnessjuk, fattighjon,
  hospital, ...), fuzzily, in whichever column (on a page with no headers
  found, only those). A move to America is 'abroad'.

Writes moves_read.tsv, remarks_read.tsv and households_read.tsv (the Family
view's hints) into the family's output/ for rows found with score >= 0.9,
citations_read.tsv (one verdict a citation: does the page agree? the
person's line, the farm, or nothing; a page no label names is looked for
on shelf.py's guessed images), and cache/rows/rows.tsv (every citation
tried); prints the flagged remarks. Rerun any time.
--person prints that person's citation verdicts and rows, and writes nothing.
Man page: docs/man/rows.1.md."""
import csv
import difflib
import glob
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import shelf  # noqa: E402

DATA = shelf.DATA

# printed headers, loosely (Vision misreads print: "fräjd", "Jutlytad", "bivistat")
HEADERS = {
    "in": r"(hit|in|ink)fl[iy]?[tl]+ad|^inflytt|^hitkom",
    "out": r"(bort|ut|jut)fl[iy]?[tl]+ad|utfl[iy]?t",
    "name": r"\bnamn\b|personernas|personens för",
    "born": r"födelse|\bfödd?e?\b",
    "died": r"^död\b|dödsår|^död\.",
    "marriage": r"äktenskap|aktenskap|\bgift\b",
    "occupation": r"\byrke|embete",
    "lyte": r"\blyte|blinda|döfstum|dövstum|sinnessjuk|svagsint",
    "frejd": r"fr[äe]jd",
    "notes": r"anteckning|anmärkning|omständighet",
    "reading": r"\bläser|\blässer|cateches|katekes|kunskap",
    "communion": r"nattvard|b[ie]vistat|förhör",
    "vaccination": r"koppor|vaccin",
    "military": r"värnplikt",
    "guardian": r"omyndig|förmyndar",
}
MAIN_COLS = {"name", "born", "in", "out", "died", "marriage", "occupation"}

# words worth a flag wherever they stand: stem -> label
WORDS = {
    "sinnessjuk": "sinnessjuk", "sinnesslö": "sinnesslö", "svagsint": "svagsint", "idiot": "idiot",
    "blind": "blind", "döfstum": "dövstum", "dövstum": "dövstum", "krympling": "krympling",
    "vanför": "vanför", "ofärdig": "ofärdig", "fallandesot": "fallandesot", "epilept": "epilepsi",
    "hospital": "hospital", "asyl": "asyl", "sjukhus": "sjukhus", "sjuklig": "sjuklig",
    "fattighjon": "fattighjon", "fattig": "fattig", "inhyses": "inhyses", "understöd": "understöd",
    "oäkta": "oäkta", "straffad": "straffad", "fängelse": "fängelse", "dömd": "dömd",
    "rannsak": "rannsakad", "lösdrif": "lösdrivare", "lösdriv": "lösdrivare", "stöld": "stöld",
    "tjufnad": "stöld", "kyrkoplikt": "kyrkoplikt", "obefintlig": "obefintlig", "emigr": "emigrerad",
    "omyndig": "omyndig", "förmyndare": "förmyndare",
    "hittebarn": "hittebarn", "barnhus": "barnhusbarn", "fosterbarn": "fosterbarn",
    "utskrif": "utskriven", "utskriv": "utskriven", "intagen": "intagen", "intagit": "intagen",
}


def words(text):
    """Labels from WORDS found in a text: a token that starts with a stem,
    or is close to one (TrOCR's 'vinnesjuk' for 'sinnessjuk')."""
    found = []
    for t in re.findall(r"[a-zåäöü]+", text.lower()):
        if len(t) < 4:
            continue
        for stem, lab in WORDS.items():
            if lab in found:
                continue
            if t.startswith(stem) or (lab == "sinnessjuk" and len(t) >= 7 and t.endswith("sjuk")) or (len(t) >= 6 and len(stem) >= 6 and
                                      difflib.SequenceMatcher(None, t[:len(stem) + 1], stem).ratio() >= 0.8):
                found.append(lab)
    return found


# ---- line files

def read_lines(vision):
    """[(x, y, w, h, text, alt)]: TrOCR's text where it read the box, Vision's as alt."""
    def load(p):
        out = {}
        if Path(p).exists():
            for l in open(p, encoding="utf-8"):
                box, _, t = l.rstrip("\n").partition("\t")
                out[box] = t.split("  ")[0].rsplit("|", 1)[0].strip()
        return out
    v, t = load(vision), load(vision.replace(".vision.", ".trocr."))
    return [(*map(float, b.split()), t.get(b) or v[b], v[b] if b in t else "") for b in v]


def page_heads(lines, top=0.25):
    """[(kind, x centre, y bottom)] from printed headers in the top of the page."""
    out = []
    for x, y, w, h, t, alt in lines:
        if y > top:
            continue
        for k, rx in HEADERS.items():
            if re.search(rx, alt or t, re.I) or re.search(rx, t, re.I):
                out.append((k, x + w / 2, y + h))
                break
    return out


_VOL = {}


def volume_heads(vdir):
    """{kind: [x]} where a header stands on three pages or more (x rounded to 0.03)."""
    if vdir not in _VOL:
        seen = defaultdict(Counter)
        for p in glob.glob(f"{vdir}/ocr/*.vision.tsv"):
            for k, x, _ in set((k, round(x / 0.03) * 0.03, 0) for k, x, _ in page_heads(read_lines(p))):
                seen[k][x] += 1
        _VOL[vdir] = {k: [x for x, n in c.items() if n >= 3] for k, c in seen.items()}
    return _VOL[vdir]


def columns(lines, vdir):
    """[(kind, x centre)] for the page: its own headers, then the volume's
    for kinds it lacks."""
    own = page_heads(lines)
    cols = [(k, x) for k, x, _ in own]
    have = {k for k, _ in cols}
    for k, xs in volume_heads(vdir).items():
        if k not in have:
            cols += [(k, x) for x in xs]
    return cols, max((y for *_, y in own), default=0.12)


def kind_of(line, cols):
    x, y, w, h = line[:4]
    cx = x + min(w, 0.08) / 2
    return min(cols, key=lambda c: abs(c[1] - cx))[0] if cols else "?"


# ---- the person's row (name and birth scoring as the migration review had them)

MON = dict(jan=1, feb=2, mar=3, apr=4, maj=5, jun=6, jul=7, aug=8, sep=9, okt=10, nov=11, dec=12)


def birth(r):
    m = re.match(r"(\d{1,2}) (\w{3}) (\d{4})", r["born"] or "")
    if m:
        return int(m.group(3)), MON.get(m.group(2)), int(m.group(1))
    m = re.search(r"✻\D*(\d{4})", r["label"])
    return (int(m.group(1)), None, None) if m else None


# given names written in several forms: Latin, short and spelling forms
# count as one (each group's first form stands for all)
GIVEN = [g.split() for g in """
    johannes johan jan jöns | petrus per pehr petter peter | anders andreas | olof olaus ola
    lars laurentius | nils nicolaus | magnus måns | jonas jon | erik ericus | gustaf gustav
    karl carl carolus | svenning svening | jakob jacob jacobus | daniel | samuel
    katarina catharina kajsa cajsa karin carin | margareta margaretha greta | brita birgitta britta
    maria maja mari | kristina christina stina kerstin | elisabet elisabeth lisa lisken
    helena lena elin | ingrid ingri | ingeborg ingebor | johanna jana | lovisa louise lovise
    charlotta charlotte lotta | karolina carolina lina | gertrud gertrud | sara sarah | eva | anna""".split("|")]
def spell(w):
    """w as v, ph as f, th as t, ch, c and q as k, z as s, doubled letters single."""
    w = w.lower().rstrip(".")
    for a, b in (("ph", "f"), ("th", "t"), ("ch", "k"), ("w", "v"), ("q", "k"), ("z", "s"), ("c", "k")):
        w = w.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", w)


CANON = {spell(f): spell(g[0]) for g in GIVEN for f in g}


def norm(w):
    """A name token in a spelling-blind form (spell), a given name as its
    group's first form (GIVEN), the patronymic endings -dotter/-dr/-dtr
    as -dr and -son/-s as -s."""
    w = spell(w)
    w = CANON.get(w, w)
    return re.sub(r"(dot?ter|dtr|dr)$", "dr", re.sub(r"(son|s)$", "s", w))


PATRONYMIC = re.compile(r"(son|dotter|dr|dtr)\.?$", re.I)


def token_score(a, b):
    """How well a read token b stands for the name token a: 1 for the same
    spelling (spell), 0.9 for another form of the same given name (GIVEN),
    0.85 for an abbreviation ('Joh.', 'Andersdr'), else the fuzzy ratio
    of the normalised forms. A patronymic reads only as one, a given name
    only as none (Anders is not Andersson, Johannes not Johansson), and a
    patronymic not as the father's given name alone (Magnusson is not
    Magnus; a misread ending such as 'Eriksdts' still counts). A word
    broken at the line's end ('Anders¬') is an abbreviation."""
    cut = b.endswith(("¬", "."))
    b = b.rstrip("¬")
    if PATRONYMIC.search(b) and not PATRONYMIC.search(a) and len(b.rstrip(".")) > 4:
        return 0.0
    if PATRONYMIC.search(a) and not PATRONYMIC.search(b) and not cut:
        stem = spell(re.sub(r"s?(son|dotter|dr|dtr)$", "", a, flags=re.I))
        if spell(b) in (stem, stem + "s") or norm(b) == norm(stem):
            return 0.0
    sa, sb = spell(a), spell(b)
    if sa == sb:
        return 1.0
    if len(sb) >= 3 and sa.startswith(sb) and (cut or len(sb) >= 4):
        return 0.85
    return max(difflib.SequenceMatcher(None, sa, sb).ratio(),        # name forms count at most 0.9
               min(0.9, difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()))


def name_score(name, t):
    toks = [x for x in re.findall(r"\w+", name) if len(x) > 2]
    tt = re.findall(r"\w+[.¬]?", t)
    return sum(max((token_score(a, b) for b in tt), default=0) for a in toks) / max(1, len(toks))


def name_tokens(name):
    return [x for x in re.findall(r"\w+", name) if len(x) > 2]


def given(name):
    """The given names: every token but the last (the surname)."""
    return " ".join([x for x in re.findall(r"\w+", name) if len(x) > 2][:-1])


def given_ok(name, t):
    """A given name read on the line (the surname alone is too common)."""
    giv = given(name).split()
    tt = re.findall(r"\w+[.¬]?", t)
    return not giv or any(token_score(a, b) >= 0.75 for a in giv for b in tt)


def birth_score(b, t):
    if not b:
        return 0
    y, mo, d = b
    nums = [int(x) for x in re.findall(r"\d+", t)]
    s = 0.5 if (y in nums or y % 100 in nums) else 0
    return s + (0.3 if d and d in nums and (not mo or mo in nums) else 0)


def name_lines(lines, cols, y0):
    """(body lines, those in the name column)."""
    nx = [x for k, x in cols if k == "name"]
    body = [l for l in lines if l[1] > y0 and l[3] < 0.08]

    def in_name(l):
        cx = l[0] + l[2] / 2
        return abs(cx - nx[0]) < 0.15 if nx else cx < 0.35
    return body, [l for l in body if in_name(l)]


def line_score(body, l, name, b):
    """The name fuzzily (each token's closest reading, name forms and
    abbreviations counted; a given name required) plus the birth read on
    the same height: partial readings still score, the threshold is the
    caller's. Given names alone, without the surname (a child, a
    patronymic left out), count less, only read closely (0.85) and with
    the birth read: the year for two given names or more, the year and day
    for one. The birth adds only to a name read at 0.55 or more, or, with
    its year and day read, to one given name read closely (a child by one
    name). None without a given name. (Joining the boxes of a name cell
    found more rows but mostly other people's: the line below is the next
    person.)"""
    text = l[4]
    if not given_ok(name, text):
        return None
    mid = l[1] + l[3] / 2
    same = " ".join(o[4] for o in body if abs(o[1] + o[3] / 2 - mid) < 0.6 * l[3] and o is not l)
    bs = birth_score(b, same + " " + l[4])
    g = given(name)
    sure = bs >= 0.8 or (bs >= 0.5 and len(g.split()) >= 2)    # one given name needs the day too
    giv = name_score(g, text) if sure and g else 0
    score = max(name_score(name, text), giv - 0.1 if giv >= 0.85 else 0)
    read = re.findall(r"\w+[.¬]?", text)
    close = bs >= 0.8 and any(token_score(x, y) >= 0.85 for x in (g.split() or name_tokens(name)) for y in read)
    return score + (bs if score >= 0.55 or close else 0)    # a birth does not lift a weak name

def row_of(body, names, l):
    """The lines of the row whose name line is l: from halfway up to the
    previous name line (a note starts at the top of the ruled cell, above
    the name) down to the next name line starting in the same place."""
    prev = [o[1] + o[3] / 2 for o in names if abs(o[0] - l[0]) < 0.06 and o[1] < l[1] - 0.7 * l[3]]
    nxt = [o[1] for o in names if abs(o[0] - l[0]) < 0.1 and o[1] > l[1] + 0.7 * l[3]]   # indented children too
    mid = l[1] + l[3] / 2
    top = min(max((max(prev) + mid) / 2 if prev else 0, l[1] - 0.04), l[1] - 0.3 * l[3])
    bot = max(min(min(nxt, default=1), l[1] + 0.08), l[1] + 1.2 * l[3])
    return [o for o in body if top <= o[1] + o[3] / 2 < bot]


def cols_cells(vision, l):
    """cells.py's in/out cells on the name line's height, if it read the page."""
    p = vision.replace(".vision.tsv", ".cols.tsv")
    if not Path(p).exists():
        return {}
    for row in open(p, encoding="utf-8"):
        if row.startswith("#"):
            continue
        box, *cs = row.rstrip("\n").split("\t")
        x, y, w, h = map(float, box.split())
        if abs((y + h / 2) - (l[1] + l[3] / 2)) < 0.6 * max(h, l[3]):
            return {k: v for k, v in (c.split("=", 1) for c in cs if "=" in c) if k in ("in", "out")}
    return {}


# ---- places in a move (the gazetteer's parishes, abbreviations expanded)

NAMES = {}
for r in csv.DictReader(open(Path(__file__).parents[1] / "gazetteer/parish_names.tsv", encoding="utf-8"), delimiter="\t"):
    for x in [r["label"]] + [a for a in r["aliases"].split("|") if a]:
        m = re.match(r"(.+?)s? (lands|stads)?(församling|socken)$", x.strip())
        base = (m.group(1) if m else x.strip()).lower()
        if len(base) >= 3:
            NAMES.setdefault(base, r["label"])
            w = base.split()
            if len(w) == 2 and w[0].endswith("s") and len(w[1]) >= 5 and w[1] not in ("norra", "södra", "östra", "västra"):
                NAMES.setdefault(w[1], r["label"])          # "jönköpings sofia" -> "sofia"
KEYS = list(NAMES)
ABBR = [(r"\bv\.\s*", "västra "), (r"\bö\.\s*", "östra "), (r"\bn\.\s*", "norra "), (r"\bs\.\s*", "södra "),
        (r"\b(sct|st|s:t|s:t\.)\s*", "s:t "), (r"\bl\.\s*", "lilla ")]
INTERNAL = re.compile(r"\b(fol|pag|p)\b\.?\s*\d+|\bn\.?\s?b\b|\bg\.?\s?b\b|\bf\.?\s?b\b", re.I)
FARM = re.compile(r"(gård|gården|backen|stugan|hult|näs|holm)$")   # farm endings, unless a parish by that name
HEADER = re.compile(r"boken [öo]f?ver|eller månad|överförd|öfverförd|boken över|obefintl|uppslag|år, dag", re.I)


def place(t):
    t = t.lower()
    for a, b in ABBR:
        t = re.sub(a, b, t)
    w = re.findall(r"[a-zåäöé:]+", t)
    best = (None, 0)
    for n in (2, 1):
        for i in range(len(w) - n + 1):
            s = " ".join(w[i:i + n])
            if len(s) < 4 or (FARM.search(s) and s not in NAMES):
                continue
            m = difflib.get_close_matches(s, KEYS, n=1, cutoff=0.82 if len(s) >= 8 else 0.88)
            if m:
                sc = difflib.SequenceMatcher(None, s, m[0]).ratio()
                if sc > best[1]:
                    best = (NAMES[m[0]], sc)
    return best[0]


def year(t, span):
    a, b = span
    for x in re.findall(r"\b\d{2,4}\b", t):
        y = int(x)
        if y < 100:
            for c in (a // 100 * 100, b // 100 * 100):
                if a - 1 <= c + y <= b + 1:
                    return c + y
        elif a - 1 <= y <= b + 1:
            return y
    return None


def move(t, span, known):
    t = "" if HEADER.search(t) else t.strip()
    lab, y = place(t), year(t, span)
    abroad = re.search(r"amer|amwic|amenik", t.lower())
    if abroad and not lab:
        lab = "Nordamerika"
    if not re.search(r"[a-zåäö0-9]{2}", t.lower()):
        v = "empty"
    elif INTERNAL.search(t) and not lab:
        v = "within the book"
    elif abroad:
        v = "abroad"
    elif lab:
        base = re.sub(r"s? (lands|stads)?(församling|socken)$", "", lab.lower())
        v = "known" if any(base in p or p in base for p in known) else "new"
    else:
        v = "unread"
    return dict(text=t, place=lab or "", year=y or "", verdict=v)


# ---- the pass

GOOD = 0.9   # a row counts as the person's from this score

# ---- the household around a row: the clerk's title before each name
# (loosely: OCR keeps "S.", "Pig.", "Hr", "d:o"). A name line with no
# member title starts a household (the head, or a farm owner "äg.").
TITLES = [
    (r"(s|son)\b", "son"), (r"(d|dotter|dr:|d:r)\b(?!:o)", "daughter"), (r"(h|hr|hu|hustr|hustru)\b", "wife"),
    (r"(dr|dräng|drg|drängen|tjenstedr)\b", "dräng"), (r"(p|pig|piga|pigan|tjenstep)\b", "piga"),
    (r"(tjenare|tjänare|tj)\b", "servant"), (r"(inh|inhys|inhyses)", "inhyses"),
    (r"(fosterb|fosters|fosterd|fost|fbarn)", "fosterbarn"), (r"(undant|und\.|födor)", "undantag"),
    (r"(svärfar|svärf)", "father-in-law"), (r"(svärmor|svärm)", "mother-in-law"),
    (r"(fadern|fader|far)\b", "father"), (r"(modern|moder|mor)\b", "mother"),
    (r"(änk|enk|änkan|enkan)", "widow"), (r"(br|bror|broder)\b", "brother"), (r"(syster|syst)\b", "sister"),
    (r"(barn|bn)\b", "child"), (r"(dotterson|dotterd|sonson|sond)", "grandchild"),
    (r"(d:o|do|dito|ditto)\b", "ditto"),
]
SERVANTS = {"dräng", "piga", "servant"}
ELDERS = {"father", "mother", "father-in-law", "mother-in-law", "undantag", "widow"}


def title(t):
    """The member title a name line starts with, or None (a head). One
    short stray token before it is skipped ("æ. d." reads as "d.")."""
    t = re.sub(r"^[\s\d.,:;/½¼¾\-–]+", "", t.lower())
    for u in (t, re.sub(r"^\S{1,2}[.,:]?\s+", "", t, count=1)):
        for rx, role in TITLES:
            if re.match(rx, u):
                return role
    return None


def title_of(l, body):
    """The title on name line l, or in a box just left of it on the same
    height (Vision reads "Dr." apart from the name)."""
    r = title(l[4])
    if r:
        return r
    mid = l[1] + l[3] / 2
    for o in body:
        if o is not l and abs(o[1] + o[3] / 2 - mid) < 0.6 * l[3] and 0 <= l[0] - (o[0] + o[2]) < 0.04 and o[2] < 0.05:
            r = title(o[4] + " x")
            if r:
                return r
    return None


def household(names, l, body=()):
    """The household around name line l, read down the name column: from
    the nearest line above without a member title to the line before the
    next one, or to a gap of a tenth of the page. Rough: a lost title splits a household, a name over two lines
    counts twice; "Dr." is dräng here, dotter in some hands (the reader
    knows the sex). {role, size, servants, elders: [(role, text)], lodgers},
    or None past 25 lines (not a household)."""
    col = sorted((o for o in names if abs(o[0] - l[0]) < 0.1 and
                  (o is l or len(re.findall(r"[A-Za-zÅÄÖåäö]", o[4])) >= 3)), key=lambda o: o[1])
    if l not in col:
        return None
    GAP = 0.1      # blank rows this tall end a household (servants after a smaller gap stay)
    roles = []
    for o in col:
        r = title_of(o, body)
        roles.append((roles[-1] if roles else None) if r == "ditto" else r)
    # a widow followed by her children, or first on the page, heads her household
    heads = {k for k, r in enumerate(roles) if r == "widow" and
             (k == 0 or (k + 1 < len(roles) and roles[k + 1] in ("son", "daughter", "child")))}
    for k in heads:
        roles[k] = None
    i = col.index(l)
    widow_head = i in heads
    a = i
    while a > 0 and roles[a] is not None and col[a][1] - col[a - 1][1] < GAP:
        a -= 1
    b = i + 1
    while b < len(col) and roles[b] is not None and col[b][1] - col[b - 1][1] < GAP:
        b += 1
    mem = list(zip(col[a:b], roles[a:b]))
    if len(mem) > 25:
        return None
    # a widow first in the household heads it (her children follow)
    role = "head, widow" if widow_head else roles[i] or ("head" if a == i else "")
    return dict(role=role, size=len(mem),
                servants=sum(r in SERVANTS for _, r in mem), lodgers=sum(r == "inhyses" for _, r in mem),
                elders=[(r, o[4]) for o, r in mem if r in ELDERS and o is not l])


def read_row(r, n, s, nl, name, row, cols, vision, known, names=(), body=()):
    """The person's row by column: moves parsed, remarks kept."""
    ys = re.findall(r"\d{4}", r["years"] or "")
    span = (int(ys[0]), int(ys[-1])) if ys else (1600, 2000)
    cells = cols_cells(vision, nl)
    by = defaultdict(list)
    for l in row:
        if l is not nl:
            by[kind_of(l, cols)].append(l)
    res = dict(mh_id=r["mh_id"], vid=r.get("ra_images", ""), name=name, volume=r["volume"], years=r["years"], page=r["page"], image=n,
               score=round(s, 2), name_read=nl[4], headers=" ".join(sorted({k for k, _ in cols})),
               moves=[], remarks=[], household=household(names, nl, body) if names else None)
    h = res["household"]
    if h:   # an elder is someone named, not the person (who may stand in two rows)
        h["elders"] = [(k, t) for k, t in h["elders"] if name_score(name, t) < 0.8 and
                       len([w for w in re.findall(r"[A-Za-zÅÄÖåäö]{3,}", t)]) >= 2]
    for k in ("in", "out"):
        t = cells.get(k) or " ".join(l[4] for l in by.get(k, []))
        res["moves"].append(dict(dir=k, **move(t, span, known)))
    for k, ls in by.items():
        for l in ls:
            if HEADER.search(l[4]) or HEADER.search(l[5]):
                continue                   # printed header text read into the row
            flag = words(l[4] + " " + l[5])
            if (k not in MAIN_COLS | {"?"} and l not in names and len(re.findall(r"[a-zåäöA-ZÅÄÖ]", l[4])) >= 3) or flag:
                res["remarks"].append(dict(column=k, flag=" ".join(flag), text=l[4], alt=l[5]))
    return res


def main(root, only=None):
    refs = list(csv.DictReader(open(shelf.REFS, encoding="utf-8")))
    known = defaultdict(set)
    for r in refs:
        for p in (r["parish"], r["event_place"]):
            if p:
                known[r["mh_id"]].add(p.lower())
    vols, checks, pages = cited_pages(root, refs)
    out, seen = [], {}       # seen: (mh_id, vid, image) -> (best score, name read, farm read, box, image file)
    for (vid, n), rs in pages.items():
        if only and only not in {r["mh_id"] for r in rs}:
            continue
        f = glob.glob(f"{vols[vid].dir}/ocr/Bild {n:04d}*.vision.tsv")
        if not f:
            continue
        lines = read_lines(f[0])
        jpg = Path(f[0]).parent.parent / Path(f[0]).name.replace(".vision.tsv", ".jpg")
        jpg = str(jpg.relative_to(root)) if jpg.exists() else ""
        for r in rs:
            seen[(r["mh_id"], vid, n)] = (0, "", farm_read(lines, r["farm"]), "", jpg)
        cols, y0 = columns(lines, vols[vid].dir)
        body, names = name_lines(lines, cols, y0)
        who = [(r, re.sub(r"\(.*?\)|MH:\S+|✻.*|†.*", "", r["label"]).strip()) for r in rs]
        # everyone cited on the page at once: each name line goes to the
        # person it fits best, so a namesake cannot claim another's row; a
        # person keeps every line won at GOOD or more (someone who left and
        # came back stands in two rows), else their best line, as unsure
        won, best = defaultdict(list), {}
        for l in names:
            sc = [(s, i) for i, (r, nm) in enumerate(who) if (s := line_score(body, l, nm, birth(r))) is not None]
            for s, i in sc:
                if i not in best or s > best[i][0]:
                    best[i] = (s, l)
            if sc:
                s, i = max(sc)
                if s >= GOOD:
                    won[i].append((s, l))
        for i, (r, nm) in enumerate(who):
            if i in best:
                k = (r["mh_id"], vid, n)
                box = " ".join(f"{v:.4f}" for v in best[i][1][:4])
                seen[k] = (round(best[i][0], 2), best[i][1][4], seen[k][2], box, jpg)
            if only and r["mh_id"] != only:
                continue
            for s, l in won.get(i) or ([best[i]] if i in best else []):
                out.append(read_row(r, n, s, l, nm, row_of(body, names, l), cols, f[0], known[r["mh_id"]], names, body))
    found = verdicts(checks, seen)
    chosen = {(c["mh_id"], c["vid"], c["image"]) for c in found}
    out = [x for x in out if (x["mh_id"], x["vid"], x["image"]) in chosen]   # a guess: the best image only
    if only:                           # one person: print, write nothing
        for c in found:
            if c["mh_id"] == only:
                print(c["volume"], "p.", c["cited"], "bild", c["image"] or "-", c["verdict"],
                      c["score"] or "", repr(c["name_read"]), repr(c["farm_read"]))
        for x in out:
            print(x["volume"], "p.", x["page"], "score", x["score"], repr(x["name_read"]), "|", x["headers"])
            for m in x["moves"]:
                print("   ", m["dir"], m["verdict"], m["year"], m["place"], repr(m["text"]))
            for m in x["remarks"]:
                print("   ", m["column"], f"[{m['flag']}]" if m["flag"] else "", repr(m["text"]), repr(m["alt"]))
            if x.get("household"):
                print("    household:", x["household"])
    else:
        write(out, found)
    return out


def cited_pages(root, refs):
    """(volumes, citation checks, {(vid, image): [cited rows]}): each
    citation in a shelf volume once, with the images that may hold it: the
    cited image, the image labelled with the cited page, or the guesses
    for a page no label names (Vol.guesses); everyone on an image together."""
    cites, _ = shelf.read_refs(root)
    vols, checks, pages, seen = {}, {}, defaultdict(list), set()
    for r in refs:
        vid = r["ra_images"]
        if not vid or not r["mh_id"]:
            continue
        if vid not in vols:
            v = shelf.Vol(root, vid, cites.get(vid, {}))
            vols[vid] = v if v.load() else None
        v = vols[vid]
        if not v or not (r["image_no"].isdigit() or r["page"].isdigit()):
            continue
        guess = False
        if r["image_no"].isdigit():
            ns = [int(r["image_no"])]
        elif v.paged().get(int(r["page"])):
            ns = [v.paged()[int(r["page"])]] + [n for n in v.second().get(int(r["page"]), [])
                                                 if n != v.paged()[int(r["page"])]]
        else:
            ns, guess = v.guesses().get(int(r["page"]), []), True
        ck = (r["mh_id"], vid, r["image_no"] or r["page"])
        if ck in checks:
            continue
        written = guess and v.by_written(int(r["page"]))
        half = shelf.riksarkivet.side_page(v.labels(), int(r["page"])) if guess and not written else None
        checks[ck] = dict(r=r, images=ns, guess=guess, half=half, written=written,
                          why=unlabelled(v.labels(), r["page"]) if guess else "")
        for n in ns:
            if (r["mh_id"], vid, n) not in seen:
                seen.add((r["mh_id"], vid, n))
                pages[(vid, n)].append(r)
    return vols, checks, pages


def unlabelled(lab, page):
    """Why a cited page has no guess: where it falls against the labels."""
    p = int(page)
    return ("no page labels" if len(lab) < 2 else "past the last label" if p > shelf.riksarkivet.last_label(lab)
            else "before the first label" if p < min(lab) else "no page label")


def farm_read(lines, farm):
    """The line text where the cited farm's name is read on the page (its
    first word of four letters or more, fuzzily), else ''."""
    w = next((x for x in re.findall(r"\w+", (farm or "").lower()) if len(x) >= 4), "")
    if not w:
        return ""
    for *_, t, alt in lines:
        for tok in re.findall(r"\w+", f"{t} {alt}".lower()):
            if len(tok) >= len(w) - 1 and difflib.SequenceMatcher(None, tok[:len(w) + 1], w).ratio() >= 0.8:
                return t
    return ""


def verdicts(checks, seen):
    """One line a citation: does the shelf's text agree with it? 'row found'
    (the person's name and birth at GOOD or more), 'farm read' (the farm,
    not the person), 'unsure' (a name line, below GOOD), 'not read'
    (neither), 'no text' (images not on the shelf or not OCR'd yet), or, for
    a page no label names and no guess: 'no page labels' (the volume has
    none), 'past the last label' (another numbering, or another volume),
    'before the first label', 'no page label'. A guessed page's
    verdict says so, on the guess that agrees best; 'counted by sides? p. N'
    where MyHeritage seems to count sides (riksarkivet.side_page), 'from the
    written page numbers' where the guess runs on from the numbers read on
    nearby pages (riksarkivet.written_guess), and on a
    labelled page whose image left the person unsure, when the images
    around half the page find the row (Vol.second). `direct` keeps the
    verdict on the cited image alone, which picks the second looks."""
    out = []
    for (mh, vid, cited), c in checks.items():
        r = c["r"]
        imgs = c["images"] if c["guess"] else c["images"][:1]
        verdict, n = judge(mh, vid, imgs, seen, c["why"])
        direct = "" if c["guess"] else verdict
        if c["guess"] and c["images"]:
            how = (f"counted by sides? p. {c['half']}" if c.get("half")
                   else "from the written page numbers" if c.get("written") else "page not labelled")
            verdict = f"{how}, guessed {c['images'][0]}-{c['images'][-1]}: {verdict}"
        elif len(c["images"]) > 1 and verdict != "row found":     # the second look: half the page
            v2, n2 = judge(mh, vid, c["images"][1:], seen, "")
            if v2 == "row found":
                half = int(r["page"]) // 2
                verdict, n = f"counted by sides? p. {half}, looked at {min(c['images'][1:])}-{max(c['images'][1:])}: {v2}", n2
        sc, name, farm, box, jpg = seen.get((mh, vid, n), (0, "", "", "", ""))
        out.append(dict(mh_id=mh, vid=vid, volume=r["volume"], page=r["page"], cited=cited, image=n, verdict=verdict,
                        direct=direct, score=sc, name_read=name, farm=r["farm"], farm_read=farm,
                        box=box, jpg=jpg, label=r.get("label", ""), born=r.get("born", ""), row=r.get("row", "")))
    return out


def judge(mh, vid, images, seen, why):
    """(verdict, image): the best read among images (see verdicts)."""
    cand = [(seen[(mh, vid, n)][0], bool(seen[(mh, vid, n)][2]), n) for n in images if (mh, vid, n) in seen]
    s, f, n = max(cand) if cand else (0, False, "")
    return (why or "no page label" if not images else "no text" if not cand else
            "row found" if s >= GOOD else "farm read" if f else "unsure" if s else "not read"), n


def write(out, found=()):
    good = [x for x in out if x["score"] >= 0.9]
    d = DATA / "cache/rows"
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "rows.tsv", "w", encoding="utf-8") as o:
        o.write("mh_id\tname\tvolume\tpage\timage\tscore\tname_read\theaders\tin\tout\tremarks\n")
        for x in out:
            mv = {m["dir"]: f"{m['verdict']}: {m['text']}" for m in x["moves"]}
            rm = " | ".join(f"{r['column']}{'!' if r['flag'] else ''}: {r['text']}" for r in x["remarks"])
            o.write("\t".join(str(v).replace("\t", " ") for v in (
                x["mh_id"], x["name"], x["volume"], x["page"], x["image"], x["score"], x["name_read"],
                x["headers"], mv["in"], mv["out"], rm)) + "\n")
    with open(DATA / "output/citations_read.tsv", "w", encoding="utf-8") as o:
        keys = ("mh_id", "vid", "volume", "page", "cited", "image", "verdict", "direct", "score",
                "name_read", "farm", "farm_read")
        o.write("\t".join(keys) + "\n")
        for c in found:
            o.write("\t".join(str(c[k]).replace("\t", " ") for k in keys) + "\n")
    review_queue(found)
    with open(DATA / "output/moves_read.tsv", "w", encoding="utf-8") as o:
        o.write("mh_id\tdir\tyear\tplace\ttext\tvolume\tpage\tverdict\n")
        for x in good:
            for m in x["moves"]:
                if m["verdict"] in ("known", "new", "abroad", "within the book"):
                    o.write("\t".join(str(v).replace("\t", " ") for v in (
                        x["mh_id"], m["dir"], m["year"], m["place"], m["text"], x["volume"], x["page"], m["verdict"])) + "\n")
    with open(DATA / "output/remarks_read.tsv", "w", encoding="utf-8") as o:
        o.write("mh_id\tcolumn\tflag\ttext\talt\tvolume\tpage\timage\n")
        for x in good:
            for m in x["remarks"]:
                o.write("\t".join(str(v).replace("\t", " ") for v in (
                    x["mh_id"], m["column"], m["flag"], m["text"], m["alt"], x["volume"], x["page"], x["image"])) + "\n")
    with open(DATA / "output/households_read.tsv", "w", encoding="utf-8") as o:
        o.write("mh_id\trole\tsize\tservants\tlodgers\telders\tvolume\tyears\tpage\tname_read\n")
        for x in good:
            h = x.get("household")
            if h:
                o.write("\t".join(str(v).replace("\t", " ").replace("|", "/") for v in (
                    x["mh_id"], h["role"], h["size"], h["servants"], h["lodgers"],
                    " | ".join(f"{r}: {t}" for r, t in h["elders"]).replace("\t", " "),
                    x["volume"], x["years"], x["page"], x["name_read"])) + "\n")
    print("citations:", dict(Counter(c["verdict"].split(": ")[-1] for c in found).most_common()),
          "of which guessed:", dict(Counter(c["verdict"].split(": ")[-1] for c in found
                                            if ": " in c["verdict"]).most_common()))
    print(len(out), "citations on pages with line files;", len(good), "with the row found (score >= 0.9)")
    hs = [x["household"] for x in good if x.get("household")]
    print("households:", len(hs), "roles:", dict(Counter(h["role"] for h in hs).most_common(12)),
          "with elders:", sum(bool(h["elders"]) for h in hs))
    print("moves:", dict(Counter(m["verdict"] for x in good for m in x["moves"])))
    print("remarks:", dict(Counter(m["column"] for x in good for m in x["remarks"])))
    print("\nflagged words, row found:")
    for x in good:
        for m in x["remarks"]:
            if m["flag"]:
                print(f"  {x['mh_id']:10} {x['name'][:26]:26} {x['volume'][:24]:24} p.{x['page']:>4} "
                      f"{m['column']:11} [{m['flag']}] {m['text'][:50]}")


def review_queue(found):
    """output/review/citations.tsv: every citation with a name line read
    (row found or unsure), for checking by eye in serve.py's review page
    (serve(1)): the tree's person beside the line read, cropped from the
    image."""
    d = DATA / "output/review"
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "citations.tsv", "w", encoding="utf-8") as o:
        o.write("key\tgroup\tscore\ttitle\tdetail\tclaim\timage\tbox\tlink\n")
        for c in found:
            v = c["verdict"].split(": ")[-1]
            if v not in ("row found", "unsure") or not c["box"] or not c["jpg"]:
                continue
            how = "" if ": " not in c["verdict"] else ", guessed" if c["verdict"].startswith("page not") else ", by sides"
            detail = " · ".join(x for x in (c["born"] and f"born {c['born']}", c["farm"] and f"farm {c['farm']}",
                                            c["row"] and f"MyHeritage line {c['row']}",
                                            f"{c['volume']} p. {c['cited']}, Bild {c['image']}") if x)
            o.write("\t".join(str(x).replace("\t", " ") for x in (
                f"{c['mh_id']} {c['vid']} {c['cited']}", v + how, c["score"], c["label"], detail,
                f"this line is the person's: “{c['name_read']}”", "archive/" + c["jpg"], c["box"],
                f"archive/view.html#v={c['vid']}&n={c['image']}")) + "\n")


if __name__ == "__main__":
    shelf.need_family()
    a = sys.argv[1:]
    only = a[a.index("--person") + 1] if "--person" in a else None
    pos = [x for x in a if not x.startswith("--") and x != only]
    main(Path(pos[0]) if pos else shelf.ROOT, only)
