"""
Compare two exports of one family tree, and look for redundancy in one.

    sg gedcom_audit diff OLD.ged NEW.ged
    sg gedcom_audit successors [--keep]
    sg gedcom_audit audit FILE.ged [--report OUT.md]

`diff` matches people by their MyHeritage ID (FACT or RIN "MH:I<n>"), so a
Gramps-cleaned export and a raw MyHeritage export of the same tree line up.
It reports people added and removed, and for people in both: changed
names, birth and death dates, and changed parents, and which removed
people were re-entered under a new id. Nothing is merged.

`successors` does the last for family.toml's tree against every earlier
export there, and with --keep appends the new pairs to
data/notes/successors.tsv, which errata, store edits and identities
follow (identity.py). A pair needs alike given names (spellings folded),
births within five years (ten when relatives are shared) and, mostly,
the same parents, partners or children; a re-entered couple pulls in
their re-entered children round by round. Candidates: read them, and
set a wrong one to `no` by hand. Unvalidated beyond two real exports.

    sg gedcom_audit cross THEIRS.ged PROBAND [OURS.ged OUR_PROBAND]

`cross` compares the ancestors of a match's tree (another vendor's
export, or one typed up by hand) with ours (family.toml's tree and
proband unless given): the same person in both (name and birth year,
birth parish beside it) with the relationship that would follow, then
the parishes and the non-patronymic surnames both ancestries hold, with
their years and lineage codes. PROBAND is an xref, a FACT value or a
name pattern. Candidates only: a name match is no identity
(glossary.md, Confirmed identity); confirm one by hand before `[[identity]]`. Unvalidated.

`audit` reports what tends to pile up in vendor exports:
- source records with the same title (e.g. one per Smart Match),
- citations repeated on one event (same source and page),
- events repeated on one person (same tag, date and place),
- possible duplicate people (`duplicates`), scored and ranked: a shared
  given name (Swedish, Finnish and Latin forms as one, _FORMS), the same
  sex, births and deaths within five years; points for the surname
  (patronymics by the father's name, Johansson ~ Juhonpoika; maiden and
  married names, a woman's husband's surname among them), exact dates,
  the birth parish, and the same relatives or ones named alike; points
  off for other patronymics or other parents. Siblings sharing a parent
  are left out (a namesake born after an elder one died). Estimated
  dates count half. Unvalidated beyond one tree,
- people without a MyHeritage ID (only for a tree that has some),
- families with the same couple, and children listed twice,
- children perhaps under the wrong union (`misplaced`): born after the
  mother's death, or more than ten months after the father's; born before
  the union's marriage while the parent's earlier partner was alive and
  married to them; a mother under 14 or over 50, a father under 14, at
  the birth. Each names the parent's other unions that could hold the
  child. Dates are read to the day where written; a vague one only
  counts when its whole range is on the wrong side. Candidates for a
  look, not errors: a premarital child of the new couple trips the
  second rule too.
- dates that cannot all be right (`incoherent`): a date with no year or
  an impossible day, death before birth, an age over 105, events before
  the birth or after the death, christening before birth, burial before
  death, a marriage before 15 or after a partner's death.

People are named by label and GEDCOM xref (@I12@), the id a tree from
any vendor has. --report writes every line, unabridged, as a Markdown
checklist (into the family's git-ignored output/).
"""
import difflib
import re
import sys
from collections import Counter, defaultdict

from sg.readers import gedcom_io as g
from sg.common import identity


def _mh(tree, i):
    return identity.mh_id(tree.people[i]["facts"])


def diff(old, new):
    a, b = g.Tree(old, keep_unlinked=True), g.Tree(new, keep_unlinked=True)   # the whole files
    am = {_mh(a, i): i for i in a.people if _mh(a, i)}
    bm = {_mh(b, i): i for i in b.people if _mh(b, i)}
    added = sorted(set(bm) - set(am), key=lambda k: int(k.split("I")[-1]))
    removed = sorted(set(am) - set(bm), key=lambda k: int(k.split("I")[-1]))
    changes = defaultdict(list)
    for k in set(am) & set(bm):
        p, q = a.people[am[k]], b.people[bm[k]]
        if (p["given"], p["surname"]) != (q["given"], q["surname"]):
            changes["name"].append((k, f"{p['given']} {p['surname']}", f"{q['given']} {q['surname']}"))
        for ev in ("birth", "death"):
            x, y = (p[ev] or {}), (q[ev] or {})
            if (x.get("date"), x.get("place")) != (y.get("date"), y.get("place")):
                if x.get("date") or y.get("date"):
                    changes[ev].append((k, f"{x.get('date','')} {x.get('place','')}".strip(),
                                        f"{y.get('date','')} {y.get('place','')}".strip()))
        pa = sorted(_mh(a, x) or x for x in a.parents(am[k]))
        pb = sorted(_mh(b, x) or x for x in b.parents(bm[k]))
        if pa != pb:
            changes["parents"].append((k, " + ".join(pa) or "-", " + ".join(pb) or "-"))
    return a, b, added, removed, changes


_SPELL = [("ph", "f"), ("th", "t"), ("ck", "k"), ("w", "v"), ("q", "k"), ("z", "s"), ("x", "ks")]


def _gkey(given):
    """Given names compared across spellings: Gustaf~Gustav, Frederica~Fredrika,
    Malkom~Malkolm stay close; the parenthesised variant MyHeritage keeps
    ("Peter (Petter) Magnus") is dropped."""
    s = _nkey(re.sub(r"\([^)]*\)", " ", given or ""))
    for x, y in _SPELL:
        s = s.replace(x, y)
    return re.sub(r"f\b", "v", s).strip()


def _relatives(t, i, mh):
    """Parents, partners and children of person i, as MyHeritage ids."""
    out = {("parent", mh(x)) for x in t.parents(i)} | {("child", mh(x)) for x in t.children(i)}
    if not hasattr(t, "_partners"):           # from the FAM records: FAMS may be missing
        t._partners = defaultdict(set)
        for fam in t.families.values():
            if fam["husb"] and fam["wife"]:
                t._partners[fam["husb"]].add(fam["wife"])
                t._partners[fam["wife"]].add(fam["husb"])
    out |= {("partner", mh(x)) for x in t._partners.get(i, ())}
    return {r for r in out if r[1]}


def _date(p, ev):
    return (p[ev] or {}).get("date") or ""


def _pair_score(p, q, rp, rq, known=None):
    """How alike two people are, and why. rp, rq: their relatives, already
    in the new tree's ids; known: the ids the new tree holds, so a parent
    that was itself re-entered counts as unknown, not as another parent.
    None when they cannot be the same person."""
    if {p["sex"], q["sex"]} <= {"M", "F"} and p["sex"] != q["sex"]:
        return None
    score, why = 0.0, []
    shared = rp & rq
    if shared:
        n = Counter(kind for kind, _ in shared)
        score += min(len(shared), 4)
        plural = dict(child="children", parent="parents", partner="partners")
        why.append("same " + ", ".join(plural[k] if c > 1 else k for k, c in n.items()))
    pp, qp = ({x for k, x in r if k == "parent"} for r in (rp, rq))
    if pp and qp and not pp & qp and (known is None or pp <= known):
        score -= 1.5
        why.append("other parents")
    gp, gq = _gkey(p["given"]), _gkey(q["given"])
    if not (gp and gq) and not shared:
        return None
    if gp and gq:
        ratio = difflib.SequenceMatcher(None, gp, gq).ratio()
        first = gp.split()[0] == gq.split()[0]
        if ratio < 0.5 and not first:
            return None
        score += ratio + (0.5 if first else 0)
        why.append("name " + ("same" if gp == gq else f"~{ratio:.2f}"))
    if p["surname"] and q["surname"] and _nkey(p["surname"]) == _nkey(q["surname"]):
        score += 0.25
    for ev in ("birth", "death"):
        x, y = (p[ev] or {}), (q[ev] or {})
        if x.get("year") and y.get("year"):
            gap = abs(x["year"] - y["year"])
            if gap > (10 if shared and ev == "birth" else 5):   # relatives vouch for a misread year
                return None
            if _date(p, ev) == _date(q, ev) and len(_date(p, ev)) > 4:
                score += 1.0
                why.append(f"{ev} date same")
            else:
                score += {0: 0.5, 1: 0.3, 2: 0.2}.get(gap, 0 if gap <= 5 else -0.5)
                why.append(f"{ev} ±{gap}")
    return round(score, 2), why


def successors(a, b, removed, added, seed=None, rounds=5, floor=2.5, margin=0.75):
    """Who among the people removed from export a was re-entered in export b
    under a new MyHeritage id. Each round scores every removed x added pair
    (same sex, births within five years, given names alike) by name, dates
    and shared relatives, mapping a's relatives through the pairs found so
    far, so a re-entered couple pulls in their re-entered children. A pair
    is taken when it is both sides' best, at least `floor`, and `margin`
    ahead of either side's runner-up. Returns [(old, new, score, why)] and
    the near misses [(old, [(new, score, why), ...])]. seed: pairs known
    already (successors.tsv), used for the relatives only. Candidates:
    confirm before relying on one."""
    seed, found = seed or {}, {}
    known = {_mh(b, i) for i in b.people} - set(added)
    def mh_a(x):
        k = _mh(a, x)
        return found.get(k) or seed.get(k, k)
    for _ in range(rounds):
        left = [k for k in removed if k not in found]
        free = [k for k in added if k not in found.values()]
        rel_b = {k: _relatives(b, b.id(k), lambda x: _mh(b, x)) for k in free}
        scores = defaultdict(dict)
        for k in left:
            p, rp = a.people[a.id(k)], _relatives(a, a.id(k), mh_a)
            for m in free:
                s = _pair_score(p, b.people[b.id(m)], rp, rel_b[m], known)
                if s:
                    scores[k][m] = s
        col = defaultdict(list)
        for k, row in scores.items():
            for m, (s, _) in row.items():
                col[m].append(s)
        new = {}
        for k, row in scores.items():
            ranked = sorted(row.items(), key=lambda x: -x[1][0])
            m, (s, _) = ranked[0]
            runner = max([r[1][0] for r in ranked[1:]] + [x for x in col[m] if x != s] + [0])
            if s >= floor and s - runner >= margin and s == max(col[m]):
                new[k] = m
        if not new:
            break
        found.update(new)
    pairs, misses = [], []
    rel = lambda t, k, f: _relatives(t, t.id(k), f)
    for k in removed:
        p, rp = a.people[a.id(k)], rel(a, k, mh_a)
        cand = [(m, *s) for m in added if m not in found.values() or found.get(k) == m
                for s in [_pair_score(p, b.people[b.id(m)], rp, rel(b, m, lambda x: _mh(b, x)), known)] if s]
        cand.sort(key=lambda c: -c[1])
        if k in found:
            m = found[k]
            pairs.append((k, m, *next((s, w) for x, s, w in cand if x == m)))
        elif cand and cand[0][1] >= 2:                 # name alone is 1.5: not worth a look
            misses.append((k, [c for c in cand[:3] if c[1] >= 2]))
    return pairs, misses


def keep_successors(cfg, keep=False):
    """Match the tree's current export against each earlier one in
    family.toml (newest first) for people re-entered under a new id, and
    with keep, append the new pairs to notes/successors.tsv. A person
    removed in one export and entered again some exports later is found
    too, since every earlier export is searched. Returns the new rows and
    the near misses."""
    import datetime as dt
    gc = cfg["gedcom"]
    inp = cfg["data_dir"].layer("input")
    table = cfg["data_dir"].layer("notes") / "successors.tsv"
    rows = identity.load_successors(table)
    b = g.Tree(inp / gc["file"], keep_unlinked=True)
    bm = {_mh(b, i) for i in b.people} - {None}
    taken = {r["now"] for r in rows if r.get("status") != "no"}
    seen = {r["was"] for r in rows}            # proposed before, whatever the verdict
    rejected = {(r["was"], r["now"]) for r in rows if r.get("status") == "no"}
    new, misses = [], []
    when = lambda f: (re.search(r"\d{4}-\d\d-\d\d_[^_]+", f) or [f])[0]   # date_token
    for old in gc.get("earlier", []):
        a = g.Tree(inp / old, keep_unlinked=True)
        resolve = identity.successor_map(rows + new)
        am = {_mh(a, i) for i in a.people} - {None}
        removed = sorted(k for k in am - bm if resolve.get(k, k) not in bm and k not in seen)
        # a new id taken by a later re-entry is still open to this export's
        # earlier id of the same person (I1 -> I2 -> I3 found as I1 -> I3)
        held = {r["now"] for r in rows + new if r.get("status") != "no" and r["was"] in am}
        added = sorted(bm - am - held)
        if not removed or not added:
            continue
        pairs, near = successors(a, b, removed, added, seed=resolve)
        for k, m, sc, why in pairs:
            if (k, m) in rejected:
                continue
            new.append(dict(was=k, now=m, status="auto", score=str(sc), why="; ".join(why),
                            between=f"{when(old)} → {when(gc['file'])}",
                            date=dt.date.today().isoformat(), label=(a.label(a.id(k)), b.label(b.id(m)))))
            taken.add(m)
            seen.add(k)
        misses += [(a.label(a.id(k)), [(b.label(b.id(m)), sc, w) for m, sc, w in c]) for k, c in near
                   if k not in seen]
        seen |= {k for k, _ in near}
    if keep and new:
        head = not table.exists()
        with open(table, "a", encoding="utf-8") as f:
            if head:
                f.write("# Tree people re-entered under a new MyHeritage id (identity.py); "
                        "status auto|yes|no, edit by hand\n" + "\t".join(identity.SUCCESSOR_COLS) + "\n")
            for r in new:
                f.write("\t".join(r[c] for c in identity.SUCCESSOR_COLS) + "\n")
    return new, misses


def _nkey(s):
    """A name compared across trees: spelling noise folded, C as K."""
    from sg.records import gazetteer
    return gazetteer.fold(identity.name_key(s)).replace("c", "k")


def _parish(place, names, memo):
    """The one parish group a place string names, or None."""
    if place not in memo:
        from sg.records import gazetteer
        memo[place] = None
        for part in gazetteer.plac_parts(place):
            c = names.candidates(part)
            if len(c) == 1:
                memo[place] = next(iter(c))
                break
    return memo[place]


def _proband(tree, ref):
    try:
        return tree.id(ref)
    except KeyError:
        hits = tree.find(ref)
        if len(hits) != 1:
            raise SystemExit(f"proband {ref!r}: {len(hits)} people match; give an xref")
        return hits[0]


def _ancestry(tree, proband, names, memo, depth):
    """One row per ancestor: keys, years, parishes, all lineage codes."""
    rows = {}
    for x, code in tree.ancestors(proband, max_depth=depth):
        if x in rows:
            rows[x]["codes"].append(code)
            continue
        p = tree.people[x]
        b, d = p["birth"] or {}, p["death"] or {}
        rows[x] = dict(id=x, label=tree.label(x), codes=[code],
                       given=_nkey((p["given"] or "").split(" ")[0]) if p["given"] else "",
                       surname=_nkey(p["surname"]), born=b.get("year"), died=d.get("year"),
                       parishes={q for q in (_parish(e.get("place"), names, memo)
                                             for e in (b, d) if e.get("place")) if q})
        rows[x]["birth_parish"] = _parish(b.get("place"), names, memo) if b.get("place") else None
    return list(rows.values())


def cross(theirs, their_proband, ours=None, our_proband=None, years=5, depth=12):
    """Candidate shared ancestors, shared parishes and shared surnames."""
    from sg.records import parish_names
    if ours is None:
        ours, our_proband = g.load()
    else:
        ours = g.Tree(ours)
    them = g.Tree(theirs, keep_unlinked=True)
    names, memo = parish_names.load(), {}
    a = _ancestry(ours, _proband(ours, our_proband), names, memo, depth)
    b = _ancestry(them, _proband(them, their_proband), names, memo, depth)
    same = []
    for x in a:
        for y in b:
            if not x["given"] or x["given"] != y["given"]:
                continue
            gap = abs(x["born"] - y["born"]) if x["born"] and y["born"] else None
            parish = x["birth_parish"] and x["birth_parish"] == y["birth_parish"]
            if gap is not None and gap > years:
                continue
            if x["surname"] != y["surname"] and not (parish and gap is not None and gap <= 1):
                continue                     # a woman under her husband's name: needs place and year
            if gap is None and not parish:
                continue
            ca, cb = min(x["codes"], key=len), min(y["codes"], key=len)
            same.append(dict(ours=x["label"], theirs=y["label"], our_codes=x["codes"],
                             their_codes=y["codes"], gap=gap,
                             parish=names.label(x["birth_parish"]) if parish else "",
                             relationship=g.relationship_name(len(ca), len(cb))))
    # the closest pair per line: one whose codes extend another pair's on both sides adds nothing
    pairs = {(c, d) for r in same for c in r["our_codes"] for d in r["their_codes"]}
    for r in same:
        r["above"] = len([1 for c in r["our_codes"] for d in r["their_codes"]
                          for c2, d2 in pairs if c != c2 and c.startswith(c2) and d.startswith(d2)
                          and len(c) - len(c2) == len(d) - len(d2)])
    same = [r for r in same if not r.pop("above")]
    same.sort(key=lambda r: (not r["parish"], r["gap"] if r["gap"] is not None else 99,
                             min(map(len, r["our_codes"]))))

    def spans(rows, key):
        out = defaultdict(list)
        for r in rows:
            for k in key(r):
                out[k].append(r)
        return out

    def summary(rs):
        ys = [y for r in rs for y in (r["born"], r["died"]) if y]
        span = f"{min(ys)}–{max(ys)}" if ys else "?"
        codes = sorted({min(r["codes"], key=len) for r in rs}, key=len)
        return f"{span} {', '.join(codes[:6])}" + (" …" if len(codes) > 6 else "")

    pa, pb = spans(a, lambda r: r["parishes"]), spans(b, lambda r: r["parishes"])
    parishes = [(names.label(q), summary(pa[q]), summary(pb[q])) for q in sorted(set(pa) & set(pb),
                key=lambda q: min(len(c) for r in pa[q] + pb[q] for c in r["codes"]))]
    surn = lambda r: [r["surname"]] if r["surname"] and not identity.PATRONYMIC.search(r["surname"]) else []
    sa, sb = spans(a, surn), spans(b, surn)
    surnames = [(s, summary(sa[s]), summary(sb[s])) for s in sorted(set(sa) & set(sb))]
    return dict(ancestors=(len(a), len(b)), same=same, parishes=parishes, surnames=surnames)


_MON = {m: i for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}


def _span(ev):
    """(earliest, latest) day of an event's GEDCOM date as date.toordinal(),
    None without a usable date. ABT/EST/CAL widen by a year; BEF and AFT
    leave the other end open."""
    import calendar
    import datetime as dt
    if not ev or not ev.get("date"):
        return None
    w = ev["date"].upper().replace("(", " ").split()
    q = w[0] if w and w[0] in ("ABT", "EST", "CAL", "BEF", "AFT", "BET", "FROM", "TO") else ""
    nums = []
    i = 0
    while i < len(w):                       # day? month? year, in that order
        if w[i].isdigit() and len(w[i]) == 4:
            y = int(w[i])
            m = _MON.get(w[i - 1]) if i >= 1 else None
            d = int(w[i - 2]) if m and i >= 2 and w[i - 2].isdigit() else None
            if d and m and not 1 <= d <= calendar.monthrange(y, m)[1]:
                d = None                    # an impossible day ("185 DEC 1837"): the month only
            lo = dt.date(y, m or 1, d or 1)
            hi = dt.date(y, m or 12, d or calendar.monthrange(y, m or 12)[1])
            nums.append((lo.toordinal(), hi.toordinal()))
        i += 1
    if not nums:
        return None
    lo, hi = min(x for x, _ in nums), max(x for _, x in nums)
    if q in ("ABT", "EST", "CAL"):
        lo, hi = lo - 365, hi + 365
    elif q == "BEF":
        lo = None
    elif q == "AFT":
        lo, hi = lo, None
    return lo, hi


def misplaced(t):
    """Children perhaps under the wrong union: list of dicts (child, name,
    xref, union, why, parents, candidates, partners), see the module
    docstring. child, union and candidates name the ids to work from; name,
    parents and partners are for a reader (worklistview.age_tasks)."""
    out = []
    unions = defaultdict(list)                  # parent -> unions they are a partner in
    for f in t.families.values():
        for q in (f["husb"], f["wife"]):
            if q:
                unions[q].append(f)
    span = lambda i, e: _span(t.people[i][e]) if i else None
    after = lambda a, b, gap=0: a and b and a[0] is not None and b[1] is not None and a[0] > b[1] + gap
    for f in t.families.values():
        m_start = _span(f.get("marriage"))
        for c, _ in f["children"]:
            b = span(c, "birth")
            if not b:
                continue
            why = []      # (reason, the parent whose other unions could hold the child)
            mother, father = f["wife"], f["husb"]
            if mother and after(b, span(mother, "death")):
                why.append(("born after the mother's death", father))
            if father and after(b, span(father, "death"), 300):
                why.append(("born over ten months after the father's death", mother))
            for par, via, who, lo_age, hi_age in ((mother, father, "mother", 14, 50), (father, mother, "father", 14, None)):
                pb = span(par, "birth")
                if pb and None not in pb and None not in b:
                    if b[1] < pb[0] + lo_age * 365:
                        why.append((f"the {who} under {lo_age} at the birth", via))
                    elif hi_age and b[0] > pb[1] + (hi_age + 1) * 365:
                        why.append((f"the {who} over {hi_age} at the birth", via))
            if m_start and m_start[0] is not None and b[1] is not None and b[1] < m_start[0]:
                for par in (father, mother):
                    for g in unions.get(par, []):
                        z = g["wife"] if par == g["husb"] else g["husb"]
                        gm = _span(g.get("marriage"))
                        if g is not f and z and gm and gm[1] is not None and b[0] is not None \
                                and gm[1] < b[0] and after(span(z, "death"), b):
                            why.append(("born before this marriage, while the parent's earlier partner lived", par))
            seen = set()
            for text, via in why:
                if text in seen:
                    continue
                seen.add(text)
                cands, partners = [], []
                for g in unions.get(via, []):
                    z = g["wife"] if via == g["husb"] else g["husb"]
                    gap = 0 if z == g["wife"] else 300
                    if g is not f and not (z and after(b, span(z, "death"), gap)):
                        cands.append(g["id"] + (f" ({t.label(z)})" if z else " (partner unrecorded)"))
                        partners.append(t.who(z) if z else "partner unrecorded")
                out.append(dict(child=t.label(c), name=t.who(c), xref=c, union=f["id"], why=text,
                                parents=" & ".join(t.who(q) for q in (father, mother) if q),
                                candidates=cands, partners=partners))
    return out


# Forms of one given name, one name a line: Swedish, Finnish, Latin and
# short forms. Spelling noise (Gustaf~Gustav, doubled letters) is folded
# anyway (_gkey). Add forms as reviews find them.
_FORMS = """
johan johannes juho juhana jussi hans hannu jon jöns
mats mattias matias matti mathias mattis
anders antti antero
erik erkki eerik
henrik heikki hindrik
per pehr petter peter pekka pietari petrus
olof olov ola olle olli oluf
mikael michel mikko mickel
jakob jaakko
gustav kustaa kustavi
karl kaarle kalle
lars lauri lasse
nils niilo niklas
isak iisakki
abraham aapo
simon simo
tomas tuomas
josef jooseppi
mårten martti
jonas joonas
elias eelis
kristian risto
elisabet liisa lisa lisbet
maria maija maja mari marie
katarina kaisa karin kajsa katri kaarina
helena leena lena
brita birgitta riitta
margareta marketta greta maret
kristina stiina kerstin kirsti stina
eva eeva
sofia sohvi
"""
_FORM_OF = {}


def _canon(word):
    """A given name's comparison key, its forms (_FORMS) as one."""
    if not _FORM_OF:
        for line in _FORMS.split("\n"):
            ws = [_gkey(w) for w in line.split()]
            _FORM_OF.update((w, ws[0]) for w in ws)
    k = _gkey(word)
    return _FORM_OF.get(k, k)


_PLACEHOLDER = {"barn", "son", "doter", "poika", "tytär", "lapsi", "nn", "okänd", "okänt", "unknown", "n"}
_PATRO = re.compile(r"(son|sen|doter|dater|dotir|dtr|poika|tytär|tytar)$")


def _skey(surname):
    """A surname's comparison key: a patronymic as "pat:" and its father's
    given name (Johansson, Juhonpoika and Johansdotter meet), any other
    name folded."""
    k = _nkey(surname).replace(" ", "")
    m = _PATRO.search(k)
    if m and m.start() >= 2:
        root = k[:m.start()]
        _canon("")                                     # fills _FORM_OF
        for r in (root, root[:-1], root + "s"):        # the genitive: Juhon-, Anders-, Mat(t)s-
            if r in _FORM_OF:
                return "pat:" + _FORM_OF[r]
        return "pat:" + root
    return k


def _relkeys(t, i, partners):
    """Parents, partners and children of person i: as xrefs, and as
    (kind, first given name key) for relatives entered twice."""
    rel = [("parent", x) for x in t.parents(i)] + [("partner", x) for x in partners.get(i, ())] \
        + [("child", x) for x in t.children(i)]
    names = {(k, _canon(t.people[x]["given"].split()[0])) for k, x in rel if t.people[x]["given"]}
    return set(rel), names


def _given(p):
    """A person's given names as keys (_canon), and the patronymics a
    Finnish tree often writes among them ("Liisa Ollintytär", "Matti-
    Ollintytär") as surname keys (_skey); the surname itself, nicknames
    and numbers left out."""
    names, pats = [], set()
    sur = _nkey(p["surname"] or "")
    for word in (p["given"] or "").split():
        if _PATRO.search(_nkey(word)) and len(word) > 6:   # "Matti-Ollintytär": one patronymic
            pats.add(_skey(word.split("-")[-1]))
            continue
        for w in word.split("-"):
            k = _nkey(w)
            if re.search(r"[a-zåäö]", k) and k != sur and not w.startswith('"') and k not in _PLACEHOLDER:
                names.append(_canon(w))
    return [n for n in names if n], pats


def _year_gap(x, y):
    """Years between two events with years, and whether both dates are
    exact enough to compare (no EST/ABT/BEF/AFT)."""
    if not (x and y and x.get("year") and y.get("year")):
        return None, False
    vague = any(re.match(r"\s*(EST|ABT|CAL|BEF|AFT|BET|FROM)", e["date"].upper()) for e in (x, y))
    return abs(x["year"] - y["year"]), not vague


def _surname_score(p, q, sp, sq, pat_p, pat_q):
    """Points and reasons from surnames: sp, sq their keys (_skey, with
    maiden and married names), pat_p, pat_q patronymics among the given
    names."""
    score, why = 0.0, []
    main_p, main_q = _skey(p["surname"]), _skey(q["surname"])
    if pat_p and pat_q:                        # a patronymic among the given names (Finnish trees)
        if pat_p & pat_q:
            score += 0.5
            why.append("patronymic alike")
        else:
            score -= 1.0
            why.append("other patronymic")
    if main_p and main_p == main_q:
        score += 0.5 if main_p.startswith("pat:") else 1.0
        why.append("patronymic alike" if main_p.startswith("pat:") else "surname same")
    elif sp & sq:
        score += 0.75
        why.append("maiden/married name")
    elif main_p.startswith("pat:") and main_q.startswith("pat:"):
        score -= 1.0
        why.append("other patronymic")
    elif main_p and main_q and p["sex"] == "M":
        score -= 0.5
        why.append("other surname")
    return score, why


def _dup_score(t, i, j, ctx):
    """How alike two people of one tree are, and why; None when they cannot
    be one person (other sex, a direct relation, births or deaths more
    than five years apart, a namesake sibling)."""
    p, q = t.people[i], t.people[j]
    if {p["sex"], q["sex"]} <= {"M", "F"} and p["sex"] != q["sex"]:
        return None
    (rp, np_), (rq, nq) = ctx["rel"][i], ctx["rel"][j]
    if j in {x for _, x in rp}:
        return None
    score, why = 0.0, []
    (gp, pat_p), (gq, pat_q) = ctx["given"][i], ctx["given"][j]
    common = set(gp) & set(gq)
    if not common:
        return None
    first = gp[0] in common or gq[0] in common        # a call name may be the second one
    score += (1.0 if first else 0.5) + (1.0 if gp == gq else 0.5 * len(common) / max(len(gp), len(gq)))
    why.append("given name same" if p["given"] == q["given"] else "given names alike" if gp == gq
               else "given names share " + "/".join(sorted(common)) + ("" if first else ", not the first"))
    for ev, cap in (("birth", 5), ("death", 5)):
        gap, exact = _year_gap(p[ev], q[ev])
        if gap is None:
            continue
        if gap > cap:
            return None
        if exact and gap == 0 and p[ev]["date"] == q[ev]["date"] and len(p[ev]["date"]) > 4:
            score += 1.5
            why.append(f"{ev} date same")
        else:
            score += {0: 0.75, 1: 0.5, 2: 0.25}.get(gap, 0) * (1 if exact else 0.5)
            why.append(f"{ev} ±{gap}" + ("" if exact else " (estimated)"))
            if exact and len(p[ev]["date"]) > 4 and len(q[ev]["date"]) > 4 and gap > 0:
                score -= 0.5
    sc, w = _surname_score(p, q, ctx["skeys"][i], ctx["skeys"][j], pat_p, pat_q)
    score += sc
    why += w
    pp, pq = ((p["birth"] or {}).get("place"), (q["birth"] or {}).get("place"))
    if pp and pq and _nkey(pp.split(",")[-1]) == _nkey(pq.split(",")[-1]):
        score += 0.5
        why.append("birth place alike")
    shared = rp & rq
    if shared:
        kinds = Counter(k for k, _ in shared)
        if kinds["parent"]:
            gap, _ = _year_gap(p["birth"], q["birth"])
            if not first or (gap and gap >= 2):     # siblings: other names, or an elder namesake
                return None                    # a namesake sibling: an elder one died young
            for a, b in ((p, q), (q, p)):
                if _span(a["death"]) and _span(b["birth"]) and _wholly_after(_span(b["birth"]), _span(a["death"])):
                    return None
        score += min(len(shared), 3)
        why.append("same " + ", ".join(sorted(kinds)))
    named = (np_ & nq) - {(k, _canon(t.people[x]["given"].split()[0])) for k, x in shared if t.people[x]["given"]}
    if named:
        score += min(0.5 * len(named), 1.5)
        why.append(", ".join(sorted({k for k, _ in named})) + " named alike")
    pa, qa = ({x for k, x in r if k == "parent"} for r in (rp, rq))
    pn, qn = ({n for k, n in r if k == "parent"} for r in (np_, nq))
    if pa and qa and not pa & qa and pn and qn and not pn & qn:
        score -= 1.0
        why.append("other parents")
    return round(score, 2), why


def _wholly_after(a, b):
    """Span a wholly after span b."""
    return a and b and a[0] is not None and b[1] is not None and a[0] > b[1]


def duplicates(t, other_surnames=None, floor=3.0):
    """Possible duplicate people in one tree: [(score, i, j, why)], best
    first. A pair shares a given name (its forms folded, _FORMS) and sex,
    has births and deaths within five years where both are known, and is
    scored by names (patronymics, maiden and married names), dates, birth
    place and relatives, the same ones or ones named alike. other_surnames:
    {xref: [surname]} from a person's other NAME records. Candidates only."""
    partners = defaultdict(set)
    for f in t.families.values():
        if f["husb"] and f["wife"]:
            partners[f["husb"]].add(f["wife"])
            partners[f["wife"]].add(f["husb"])
    other_surnames = other_surnames or {}
    ctx = dict(rel={i: _relkeys(t, i, partners) for i in t.people}, skeys={},
               given={i: _given(p) for i, p in t.people.items()})
    for i, p in t.people.items():
        names = [p["surname"], *p.get("married", []), *other_surnames.get(i, [])]
        if p["sex"] == "F":                    # her husband's name, written or not
            names += [t.people[x]["surname"] for x in partners.get(i, ())]
        ctx["skeys"][i] = {k for k in map(_skey, names) if k}
    block = defaultdict(list)
    for i, p in t.people.items():
        for w in set(ctx["given"][i][0]):
            block[w].append(i)
    seen, out = set(), []
    for ids in block.values():
        for a in range(len(ids)):
            for b in range(a + 1, len(ids)):
                i, j = sorted((ids[a], ids[b]))
                if (i, j) in seen:
                    continue
                seen.add((i, j))
                s = _dup_score(t, i, j, ctx)
                if s and s[0] >= floor:
                    out.append((s[0], i, j, s[1]))
    return sorted(out, key=lambda r: (-r[0], r[1]))


_SKIP = {"CHAN", "_UPD"}
_AFTER_DEATH = {"BURI", "CREM", "PROB", "WILL", "OBIT", "EVEN", "NOTE", "SOUR", "OBJE"}
_DAY = re.compile(r"\b(\d{1,3}) (JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC) (\d{4})\b")


def incoherent(recs, t):
    """Dates that cannot all be right: [(xref, label, why)]. A date with no
    year or an impossible day; death before birth; an age over 105; an
    event before the birth or after the death (burial, probate and other
    events, EVEN, may come after); christening before birth, burial before
    death; a marriage before 15 or after a partner's death. A vague date
    only counts when its whole range is on the wrong side (_span). A parent
    born after the child is `misplaced`'s (under 14)."""
    import calendar
    out = []
    year = 365.25
    for r in recs:
        if r["tag"] not in ("INDI", "FAM"):
            continue
        x = r["xref"]
        evs = [(e["tag"], d["value"]) for e in r["sub"] if e["tag"] not in _SKIP
               for d in e["sub"] if d["tag"] == "DATE" and d["value"].strip()]
        for tag, date in evs:
            m = _DAY.search(date.upper())
            if not re.search(r"\d{3,4}", date):
                out.append((x, f"{tag} date has no year: {date!r}"))
            elif m and not 1 <= int(m[1]) <= calendar.monthrange(int(m[3]), _MON[m[2]])[1]:
                out.append((x, f"{tag} date has no such day: {date!r}"))
        if r["tag"] == "FAM":
            f = t.families.get(x)
            m = _span(f and f.get("marriage"))
            for par in (f["husb"], f["wife"]) if f and m else ():
                if not par:
                    continue
                b, d = _span(t.people[par]["birth"]), _span(t.people[par]["death"])
                if d and _wholly_after(m, d):
                    out.append((x, f"married after {t.label(par)}'s death"))
                elif b and None not in b and m[1] is not None and m[1] < b[0] + 15 * year:
                    out.append((x, f"{t.label(par)} married before 15"))
            continue
        p = t.people.get(x)
        if not p:
            continue
        b, d = _span(p["birth"]), _span(p["death"])
        if b and d and _wholly_after(b, d):
            out.append((x, f"death ({p['death']['date']}) before birth ({p['birth']['date']})"))
            continue
        if b and d and None not in b and None not in d and d[0] - b[1] > 105 * year:
            out.append((x, f"{int((d[0] - b[1]) / year)} years old at death"))
        for e in r["sub"]:
            dt = next((s["value"] for s in e["sub"] if s["tag"] == "DATE"), "")
            if e["tag"] in ("BIRT", "DEAT", *_SKIP) or not dt:
                continue
            s = _span({"date": dt})
            if not s:
                continue
            if b and _wholly_after(b, s):
                order = e["tag"] in ("CHR", "BAPM")
                out.append((x, f"{e['tag']} {dt} before the birth ({p['birth']['date']})"
                            + (" (dates out of order)" if order else "")))
            elif d and e["tag"] in ("BURI", "CREM") and _wholly_after(d, s):
                out.append((x, f"{e['tag']} {dt} before the death ({p['death']['date']})"))
            elif d and e["tag"] not in _AFTER_DEATH and _wholly_after(s, d):
                out.append((x, f"{e['tag']} {dt} after the death ({p['death']['date']})"))
            elif b and None not in b and s[0] is not None and s[0] - b[1] > 110 * year:
                out.append((x, f"{e['tag']} {dt}, {int((s[0] - b[1]) / year)} years after the birth"))
    return [(x, t.label(x) if x in t.people else x, why) for x, why in out]


def _other_surnames(recs):
    """{xref: surnames of a person's second and later NAME records}."""
    out = {}
    for r in recs:
        if r["tag"] == "INDI":
            names = [re.search(r"/([^/]*)/", s["value"]) for s in r["sub"] if s["tag"] == "NAME"][1:]
            out[r["xref"]] = [m[1].strip() for m in names if m and m[1].strip()]
    return out


def _who(t, i):
    """A person's label, with the xref when the label shows another id."""
    s = t.label(i)
    return s if s.endswith(i) else f"{s} {i}"


def audit(path):
    recs = g.parse(path, keep_unlinked=True)
    out = {}
    titles = Counter(next((s["value"] for s in r["sub"] if s["tag"] in ("TITL", "ABBR")), "")
                     for r in recs if r["tag"] == "SOUR")
    titles.pop("", None)                       # untitled: nothing to compare
    out["source titles used by more than one source record"] = {t: n for t, n in titles.items() if n > 1}
    rep_cit, rep_ev, no_id, people = Counter(), Counter(), 0, 0

    def flat(n):            # a node and everything under it, as one comparable value
        return (n["tag"], n["value"], tuple(flat(s) for s in n["sub"] if s["tag"] not in ("_UPD", "CHAN")))

    for r in recs:
        if r["tag"] != "INDI":
            continue
        # citations: MyHeritage attaches them to the person (1 SOUR + PAGE),
        # Gramps to events; count both. A repeat = same source and page.
        cits = Counter()
        for e in r["sub"]:
            for s in ([e] if e["tag"] == "SOUR" else [x for x in e["sub"] if x["tag"] == "SOUR"]):
                cits[(e["tag"], s["value"], next((x["value"] for x in s["sub"] if x["tag"] == "PAGE"), ""))] += 1
        rep_cit["repeated"] += sum(n - 1 for n in cits.values() if n > 1)
        rep_cit["total"] += sum(cits.values())
        evs = Counter(flat(e) for e in r["sub"]
                      if e["tag"] not in ("NAME", "SEX", "FAMC", "FAMS", "RIN", "_UID", "_UPD", "FACT", "CHAN", "SOUR"))
        rep_ev["repeated"] += sum(n - 1 for n in evs.values() if n > 1)
        rep_ev["total"] += sum(evs.values())
        if not any(s["tag"] in ("RIN", "FACT") and s["value"].startswith("MH:") for s in r["sub"]):
            no_id += 1
        people += 1
    out["citations repeated on one person or event (same source and page)"] = f"{rep_cit['repeated']} of {rep_cit['total']}"
    out["events repeated on one person (identical including all details)"] = f"{rep_ev['repeated']} of {rep_ev['total']}"
    if no_id < people:                         # a tree from elsewhere has none: no news
        out["people without a MyHeritage ID"] = no_id
    t = g.Tree(path, keep_unlinked=True)
    out["possible duplicate people (scored, best first)"] = [
        f"{sc:.2f}  {_who(t, i)}  =  {_who(t, j)}: {'; '.join(why)}"
        for sc, i, j, why in duplicates(t, _other_surnames(recs))]
    couples = Counter((f["husb"], f["wife"]) for f in t.families.values() if f["husb"] and f["wife"])
    out["families with the same couple"] = sum(n - 1 for n in couples.values() if n > 1)
    out["children listed twice in one family"] = sum(len(f["children"]) - len({c for c, _ in f["children"]})
                                                    for f in t.families.values())
    out["children perhaps under the wrong union"] = [
        f"{m['child']} in {m['union']}: {m['why']}" + (f"; perhaps {', '.join(m['candidates'])}" if m["candidates"] else "")
        for m in misplaced(t)]
    out["dates that cannot all be right"] = [f"{who}: {why}" for _, who, why in incoherent(recs, t)]
    return out


def write_report(out, src, dest):
    """The audit in full as Markdown, for the tree's owner to work through."""
    from pathlib import Path
    lines = [f"# Tree review: {Path(src).name}", "",
             "Candidates for a look, not errors: each line names the people by",
             "GEDCOM xref (@I12@; the tree's own id) and says why it was flagged.", ""]
    for k, v in out.items():
        n = len(v) if isinstance(v, (list, dict)) else v
        lines += [f"## {k[0].upper()}{k[1:]}: {n}", ""]
        if isinstance(v, dict):
            lines += [f"- {c} × {t}" for t, c in sorted(v.items(), key=lambda x: -x[1])]
        elif isinstance(v, list):
            lines += [f"- [ ] {x if isinstance(x, str) else ' | '.join(x)}" for x in v]
        lines.append("")
    Path(dest).write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    if cmd == "diff":
        a, b, added, removed, ch = diff(*args)
        print(f"people: {len(a.people)} -> {len(b.people)}; added {len(added)}, removed {len(removed)}")
        for k in added[:40]:
            print("  added", b.label(b.id(k)))
        for k in removed[:40]:
            print("  removed", a.label(a.id(k)))
        for kind, rows in ch.items():
            print(f"{kind} changed: {len(rows)}")
            for k, x, y in rows[:25]:
                print(f"  {b.label(b.id(k))}: {x!r} -> {y!r}")
        pairs, _ = successors(a, b, removed, added)
        print(f"re-entered (new id, same person; `successors --keep` records them): {len(pairs)}")
        for k, m, sc, why in pairs:
            print(f"  {a.label(a.id(k))} => {m}  {sc}: {'; '.join(why)}")
    elif cmd == "successors":
        from sg.common import config
        new, misses = keep_successors(config.load(), keep="--keep" in args)
        print(f"re-entered under a new id: {len(new)} new" + (" (kept)" if "--keep" in args and new else ""))
        for r in new:
            print(f"  {r['was']} => {r['now']}  {r['score']}  {r['label'][0]}  =>  {r['label'][1]}: {r['why']}")
        print(f"near misses, not kept: {len(misses)}")
        for x, c in misses:
            print(f"  {x}  ?  " + " | ".join(f"{y} {sc}: {','.join(w)}" for y, sc, w in c))
    elif cmd == "cross":
        r = cross(*args[:4])
        print(f"ancestors: ours {r['ancestors'][0]}, theirs {r['ancestors'][1]}")
        print(f"possibly the same person: {len(r['same'])}")
        for s in r["same"][:40]:
            gap = "?" if s["gap"] is None else s["gap"]
            print(f"  {s['ours']} [{'/'.join(s['our_codes'])}] = {s['theirs']} [{'/'.join(s['their_codes'])}]"
                  f"  years ±{gap}{', born ' + s['parish'] if s['parish'] else ''} -> {s['relationship']}")
        for title, rows in (("parishes in both", r["parishes"]), ("surnames in both (not patronymic)", r["surnames"])):
            print(f"{title}: {len(rows)}")
            for k, x, y in rows[:40]:
                print(f"  {k}: ours {x} | theirs {y}")
    elif cmd == "audit":
        out = audit(args[0])
        if "--report" in args:
            dest = args[args.index("--report") + 1]
            write_report(out, args[0], dest)
            print(f"report: {dest}")
        for k, v in out.items():
            if isinstance(v, dict):
                print(f"{k}: {len(v)}")
                for t, n in sorted(v.items(), key=lambda x: -x[1])[:10]:
                    print(f"   {n} x {t[:90]}")
            elif isinstance(v, list):
                print(f"{k}: {len(v)}")
                for x in v[:15]:
                    print("   ", x if isinstance(x, str) else " | ".join(x))
            else:
                print(f"{k}: {v}")
