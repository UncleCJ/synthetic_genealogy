# TREE-EDITS(7)

## NAME

tree-edits — where a change to the family tree goes, and how it survives the next export

## DESCRIPTION

MyHeritage is the master tree. Nothing here edits it; changes are kept
beside it, keyed so they survive a new export, and checked every run.
Three places, by what the change is:

| The change | Goes to | Tool | Page |
|---|---|---|---|
| MyHeritage says something wrong (page, volume, parish, birth, death) | `data/notes/errata.toml`, `[[fix]]` | your editor | errata(5) |
| A place string the rules read wrong (a misspelt parish, a namesake far off) | `data/notes/plac_map.toml`: `["<string as written>"]`, `place = "<id>"` (`parish:…`, a gazetteer place, or a Finnish `wikidata:Q…` from `gazetteer/parish_names_fi.tsv`) | your editor | `gazetteer.py` |
| A remark to see wherever a record, image, volume, person or place appears | `data/notes/errata.toml`, `[[note]]` | your editor | errata(5) |
| Something MyHeritage does not hold: a new source (letter, memoir, photo), an event from it, a citation, a DNA match linked to a person | the store, `data/store/tree_edits.json` | `sg tree_store` | tree_store(1) |
| A parent link you read in a record (baptism, household page naming the parents), or one a record contradicts | `data/notes/assertions.toml`, `[[relation]]` | your editor | `sg/records/relations.py` |
| A question, hypothesis or finding, with its reasoning | `data/notes/research/<id>.md` | `sg research_log` | `research/README.md` |

Rule of thumb: **correcting** something imported is an erratum; **adding**
something is a store edit. The store refuses to change or drop imported
rows and says so.

A `[[note]]` saying *to cite: …* is a fine first step when the source is
not yet transcribed; turn it into `add-source` and `cite` once it is.

## LIFE OF A CHANGE

1. You make it (errata.toml by hand; store edits by `tree_store.py`, each
   one appended to `data/store/tree_notes.md` with its `--why`).
2. Each run checks errata against the current export
   (`data/output/errata_report.md`): **applied**, **retired** (MyHeritage
   now agrees: fix it upstream at leisure, then delete the entry),
   **conflict** (MyHeritage says a third thing), **orphan** (the key is gone).
3. A new MyHeritage export: `sg tree_store import-tree` replaces the
   imported rows and replays every store edit from `tree_edits.json`.
   Citations of imported events find their event again by owner, tag, date
   and place, or by owner, tag and date alone when only one event fits (an
   export may rewrite the place text); one that cannot is kept on the
   person, noted in `tree_notes.md`.
4. `sg backup status` / the backup routine keeps `notes/` and the two store
   text files; `tree.sqlite` itself is rebuildable.

## WORKFLOW

    # 1. who and what
    sg store_query find "anna exempel"
    sg store_query person MH:I123
    # 2. the change (one of)
    $EDITOR data/notes/errata.toml
    sg tree_store add-source ... ; sg tree_store cite ...
    # 3. see it
    sg tree_store notes | tail
    sg pipeline          # errata report, family page

Set `export TREE_WHO=<your initials>` once per shell, so edits are signed.

## A NEW EXPORT

After fixing things in MyHeritage, export the tree again (by hand, or ask
a Claude session to do steps 2–7):

1. Download the GEDCOM into `data/input/`.
2. Rename it to the tree's pattern, `<tree>_<date>_<token>_A.ged`, e.g.
   `1234567-Example_2026-11-15_ab12cd_…_A.ged` (MyHeritage leaves out the
   tree and the date).
3. In `family.toml` `[gedcom]`: the new name in `file`, the old one first
   in `earlier`.
4. See what changed upstream:
   `sg gedcom_audit diff data/input/OLD.ged data/input/NEW.ged`
   (people by MyHeritage id: added, removed, names, births, deaths,
   parents, and who of the removed was re-entered under a new id).
   Then record the re-entered people, so everything keyed by their old
   id follows them (errata, store edits, identities):
   `sg gedcom_audit successors --keep` matches the new export
   against every `earlier` one (a person deleted in one export and
   re-entered a few exports later is found too) by given names (spelling
   folded: Gustaf/Gustav), birth and death dates, and above all shared
   parents, partners and children, and appends the pairs to
   `data/notes/successors.tsv` with status `auto`. Read the list; set a
   wrong pair to `no` (it is then never followed nor proposed again),
   a checked one to `yes`.
5. `sg pipeline` (the tree feeds the anchors too; `pipeline.py
   tree` for the records side only).
6. `data/output/errata_report.md`: delete **retired** entries; an
   **orphan** whose person you removed upstream is done, delete it too
   (one whose person was re-entered belongs in successors.tsv instead);
   look again at each **conflict**.
7. Refresh the archive shelf for the new citations: `sg shelf fetch`,
   `sg shelf ocr`, `sg shelf htr --cited`, then `table.py` and
   `rows.py` (shelf(1), table(1), rows(1)). TrOCR takes hours, so run the
   chain in the background.
8. Archive the export on Drive (the archive routine) and back up the
   notes.

## SEE ALSO

intro(1) (every tool), errata(5), tree_store(1), store_query(1), `docs/records.md` ("Errata",
"The tree store"), `research/README.md`
