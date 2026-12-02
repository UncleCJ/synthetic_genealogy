"""Printed register pages as tables: every row, cell by cell (sketch, unvalidated).

python3 table.py [ROOT] [--series "A II a"] [--volume ID]   (ROOT: the shelf,
default <data_dir>/archive)

Text only, from the line files the shelf holds (rows.read_lines: TrOCR's
text where it read a box, Vision's otherwise). Made for printed forms
(församlingsböcker, A II a), whose columns stay put through a volume:

- columns: writers start each entry at the left edge of its cell, so the
  left edges of the text lines pile up at the column starts across the
  volume's pages; each pile is a column (volume_columns). A printed
  header (rows.HEADERS) standing over a column names it; an unnamed
  column whose cells are mostly numbers is 'date';
- rows: a line in the name column (the leftmost column holding words)
  starts a row; a row runs halfway to the next name line on either side;
- cells: every other line goes to the row its middle falls in and the
  column its left edge falls in, joined top to bottom.

- birth: the column whose cells most often read as a date before the
  volume's first year ('yy d/m', A II a's way; moves in and out fall
  within the volume's years) is the birth column, a column headed born
  first (born_column). Its cell is parsed into a date, the century the
  latest that is not after the volume's last year, and a place: the
  words after the date, or the next column's when the date stands
  alone (born).
- birthplace: the place as a parish (or town) through the gazetteer,
  read as a register of the volume's own parish writes it ("ibm" for
  that parish, its name misread, namesakes in its county:
  Gazetteer.written_parish).

Writes <volume>/table.tsv on the shelf: image, row, y (the name line's
top, page fraction), born (yyyy-mm-dd, or yyyy), born_place (as read),
born_parish (the gazetteer's parish or town, '' when none), then one column per template column, headed 'c<n>:<label>' (the label ''
when neither a header nor the content names it; the birth column's
'born'). Public records only, like the rest of the shelf.
"""
import glob
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import rows    # noqa: E402
import shelf   # noqa: E402
from sg.records import gazetteer   # noqa: E402  (shelf puts the repository on the path)

BIN = 0.01      # left edges are counted in bins of this width
MERGE = 0.025   # piles closer than this are one column
LETTERS = re.compile(r"[A-Za-zÅÄÖåäöÉéÜü]")
DATE = re.compile(r"^\D{0,3}\d{1,4}(\s+\d{1,2}/\d{1,2})?\b")
BIRTH = re.compile(r"(?<![\d/])(\d{2,4})[\s.,]+(\d{1,2})\s*/\s*(\d{1,2})(?![\d/])")
YEAR = re.compile(r"^\D{0,2}(1[5-9]\d{2})\b|^\D{0,2}(\d{2})\s+\d{1,2}\s*$")   # '1927'; '35 15', the slash lost


def body(lines, top=0.12):
    """Lines below the printed head (rows.page_heads' lowest header, else
    `top`), one text line high at most."""
    heads = rows.page_heads(lines)
    y0 = max((y for *_, y in heads), default=top)
    return [l for l in lines if l[1] > y0 and l[3] < 0.06]


def piles(xs, min_share=0.03):
    """Column starts: the bins of left edges that stand out (a local
    maximum of the smoothed count, holding at least `min_share` of the
    lines), merged when closer than MERGE."""
    c = Counter(round(x / BIN) for x in xs)
    smooth = {b: c[b - 1] + c[b] + c[b + 1] for b in c}
    floor = max(5, min_share * len(xs))
    peaks = sorted(b for b, n in smooth.items()
                   if n >= floor and n > smooth.get(b - 1, 0) and n >= smooth.get(b + 1, 0))
    out = []
    for b in peaks:
        if out and (b - out[-1]) * BIN < MERGE:
            if smooth[b] > smooth[out[-1]]:
                out[-1] = b
            continue
        out.append(b)
    return [round(b * BIN, 3) for b in out]


def volume_columns(vdir):
    """[(x start, label)]: the volume's column template (see the module
    docstring); [] with too few lines to tell."""
    xs, heads, cells = [], [], defaultdict(list)
    pages = [rows.read_lines(p) for p in sorted(glob.glob(f"{vdir}/ocr/*.vision.tsv"))]
    for lines in pages:
        heads += rows.page_heads(lines)
        xs += [l[0] for l in body(lines)]
    starts = piles(xs)
    if len(starts) < 3:
        return []
    for lines in pages:
        for l in body(lines):
            cells[column_of(l[0], starts)].append(l[4])
    named = {}
    for k, x, _ in heads:                     # a header names the column it stands over
        i = column_of(x, starts)
        named.setdefault(i, Counter())[k] += 1
    out = []
    for i, x in enumerate(starts):
        label = named[i].most_common(1)[0][0] if i in named else ""
        texts = cells.get(i, [])
        if not label and texts and sum(bool(DATE.match(t)) and len(LETTERS.findall(t)) < 3 for t in texts) > 0.6 * len(texts):
            label = "date"
        out.append((x, label))
    name = next((i for i, (x, lab) in enumerate(out) if lab == "name"), None)
    if name is None:                          # the leftmost column mostly holding words
        name = next((i for i in range(len(out)) if words_share(cells.get(i, [])) > 0.5), 0)
        out[name] = (out[name][0], "name")
    return out


def words_share(texts):
    return sum(len(LETTERS.findall(t)) >= 4 for t in texts) / max(1, len(texts))


def column_of(x, starts, slack=0.015):
    """The column whose start is the last at or left of x (with slack)."""
    i = 0
    for j, s in enumerate(starts):
        if x + slack >= s:
            i = j
    return i


def page_table(lines, cols):
    """[{'y': top, i: text}] one dict a row (see the module docstring)."""
    starts = [x for x, _ in cols]
    ni = next(i for i, (_, lab) in enumerate(cols) if lab == "name")
    bl = body(lines)
    names = sorted((l for l in bl if column_of(l[0], starts) == ni and len(LETTERS.findall(l[4])) >= 4
                    and not rows.HEADER.search(l[4])), key=lambda l: l[1])
    merged = []
    for l in names:                           # two boxes on one height are one name
        if merged and abs(l[1] - merged[-1][1]) < 0.5 * l[3]:
            continue
        merged.append(l)
    mids = [l[1] + l[3] / 2 for l in merged]
    out = [{"y": round(l[1], 3), ni: l[4]} for l in merged]
    for l in sorted(bl, key=lambda l: (l[1], l[0])):
        if l in merged or not mids:
            continue
        m = l[1] + l[3] / 2
        r = min(range(len(mids)), key=lambda i: abs(mids[i] - m))
        c = column_of(l[0], starts)
        out[r][c] = (out[r].get(c, "") + " / " + l[4]).strip(" /")
    return out


def born(text, end, place=""):
    """(yyyy-mm-dd or yyyy, place) from a birth cell, or ('', ''): the
    first of its lines that reads as 'yy d/m' (a year of three or four
    digits outside 1500-1999 read by its last two: TrOCR's '1018' for
    1918), else as a year alone ('1927', or 'yy d' with the slash lost);
    the century the latest not after end, the volume's last year (and 120
    years at most before it); the place the words after the date on that
    line, else, with nothing after the date, place (the next column's
    text)."""
    for seg in text.split(" / "):
        m = BIRTH.search(seg)
        if m:
            y, d, mo = int(m[1]), int(m[2]), int(m[3])
            if not (1 <= d <= 31 and 1 <= mo <= 12):
                continue
            y = y if 1500 <= y <= 1999 else y % 100
            date = f"{{}}-{mo:02d}-{d:02d}"
        elif (m := YEAR.match(seg)):
            y, date = int(m[1] or m[2]), "{}"
        else:
            continue
        if y < 100:
            y += (end - y) // 100 * 100
        if not end - 120 <= y <= end:
            continue
        rest = seg[m.end():]
        return date.format(y), where(rest) if LETTERS.search(rest) else where(place.split(" / ")[0])
    return "", ""


def where(t):
    """The words of a place, up to the first digit: 'Södermanl.' from
    'Södermanl. 8', '' without three letters."""
    t = re.split(r"\d", t, maxsplit=1)[0].strip(" ,-/:;·").lstrip(".")
    return t if len(LETTERS.findall(t)) >= 3 else ""


def born_column(table, cols, span):
    """The birth column's index, or None: the one (a column headed born
    first) whose cells most often read as a date before the volume's first
    year, in a fifth of the rows at least."""
    a, b = span
    count = Counter()
    for r in table:
        for i, t in r.items():
            if isinstance(i, int) and cols[i][1] != "name":
                d, _ = born(t, b)
                if d and int(d[:4]) < a:
                    count[i] += 1
    best = sorted(count, key=lambda i: (cols[i][1] == "born", count[i]), reverse=True)
    best = [i for i in best if count[i] >= 0.2 * len(table)]
    return best[0] if best else None


def span_of(vdir):
    """The volume's years from its folder name, '(1939-1946)'."""
    ys = [int(y) for y in re.findall(r"\b(1[5-9]\d{2})\b", Path(vdir).name)]
    return (min(ys), max(ys)) if ys else (1500, 2000)


def home_parish(g, vdir):
    """The parish (or town) whose archive holds the volume, as the
    gazetteer names it; the archive's own spelling when it names none."""
    archive = Path(vdir).parent.name
    for a in (gazetteer.archive_alias(archive), archive.removesuffix(" kyrkoarkiv")):   # "Fors"
        p = g.written_parish(a)[0]
        if p:
            return p
    return gazetteer.archive_alias(archive)


def write(vdir, cols, g):
    pages = []
    for p in sorted(glob.glob(f"{vdir}/ocr/*.vision.tsv")):
        img = int(re.search(r"Bild (\d+)", p)[1])
        pages += [(img, k, r) for k, r in enumerate(page_table(rows.read_lines(p), cols), 1)]
    span = span_of(vdir)
    bi = born_column([r for *_, r in pages], cols, span)
    if bi is not None:
        cols = [(x, "born" if i == bi else "" if lab == "born" else lab) for i, (x, lab) in enumerate(cols)]
    head = ["image", "row", "y", "born", "born_place", "born_parish"] + [f"c{i + 1}:{lab}" for i, (_, lab) in enumerate(cols)]
    parsed, home, parishes = 0, home_parish(g, vdir), {}
    with open(Path(vdir) / "table.tsv", "w", encoding="utf-8") as o:
        o.write("\t".join(head) + "\n")
        for img, k, r in pages:
            b = born(r.get(bi, ""), span[1], r.get(bi + 1, "")) if bi is not None else ("", "")
            parsed += bool(b[0])
            if b[1] not in parishes:
                parishes[b[1]] = g.written_parish(b[1], home)[0] if b[1] else ""
            o.write("\t".join([str(img), str(k), str(r["y"]), *b, parishes[b[1]]] +
                              [r.get(i, "").replace("\t", " ") for i in range(len(cols))]) + "\n")
    return len(pages), parsed


def main(root, series="A II a", only=None):
    g = gazetteer.Gazetteer()
    for vdir in sorted(glob.glob(f"{root}/*/{series} *")):
        if only and not vdir.endswith(only):
            continue
        cols = volume_columns(vdir)
        if not cols:
            continue
        n, b = write(vdir, cols, g)
        print(f"{Path(vdir).name}: {len(cols)} columns ({' '.join(lab or '-' for _, lab in cols)}), {n} rows, {b} births")


if __name__ == "__main__":
    shelf.need_family()
    a = sys.argv[1:]
    opt = {k: a[a.index(k) + 1] for k in ("--series", "--volume") if k in a}
    pos = [x for x in a if not x.startswith("--") and x not in opt.values()]
    main(Path(pos[0]) if pos else shelf.ROOT, opt.get("--series", "A II a"), opt.get("--volume"))
