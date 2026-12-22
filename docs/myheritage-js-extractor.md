# Saving MyHeritage match cards as CSV

*På svenska: [myheritage-js-extractor.sv.md](myheritage-js-extractor.sv.md).*

MyHeritage no longer exports the match list, but its **DNA Matches** page
shows each match as a card: name, age, where from, the estimated
relationship, shared DNA and the largest segment. A short script, pasted
into the browser's DevTools console, reads the cards of the pages you are
on and saves them as one CSV file. It reads what the page already shows
you; it makes no requests of its own. It acts as you, at a human pace,
and gets past no gate: [source-terms.md](source-terms.md).

The script comes in two parts:

- **Page Notes**, a general core that keeps the rows and writes the CSV:
  [page-notes.js](page-notes.js). It knows no site; its home is the
  dotfiles repository, and this is a copy.
- **The MyHeritage rule**, which knows the cards:
  [myheritage-js-extractor.js](myheritage-js-extractor.js).

Both are beside this page, and `sg bookmarklet` makes one bookmark of
them (bookmarklet(1)).

## Running it

**For someone else, or without the console:** `uv run sg bookmarklet
--page > spara-dna-matchningar.html` makes a page in Swedish to send. It
holds a bookmark to drag to the bookmarks bar; a click on it in the match
list asks for a number of pages (at most 10), reads them and saves the
CSV, all in dialogs.

**With the console**, for longer runs and single pages:

1. Open **DNA → DNA Matches** in Chrome, Edge or Firefox, pick the kit,
   go to page 1, and keep the tab in front (a background tab slows its
   timers).
2. Click the **Page Notes** bookmark: it loads both files and starts a
   session for this kit as `notes`; clicking again keeps that session and
   its rows. One session per kit: for the next kit, export, go to its
   page 1 and start a fresh one, `window.notes = pageNotes.use("myheritage")`. To make the
   bookmark, once, from a copy of this repository, run
   `uv run sg bookmarklet | pbcopy`, then add a bookmark and paste that as
   its address; make it again when either file changes. Then open the console to give the
   commands below: `Cmd+Option+J` / `Ctrl+Shift+J` in Chrome and Edge,
   `Cmd+Option+K` / `Ctrl+Shift+K` in Firefox.

   Without the repository, paste the two files into the console instead,
   core first, each followed by Enter (Chrome and Firefox refuse the first
   paste until you type `allow pasting`), then start the session:
   `window.notes = pageNotes.use("myheritage")`. In Chrome and Edge a
   DevTools snippet (**Sources → Snippets**) keeps the pasted files for
   next time; run it with `Cmd+Enter` / `Ctrl+Enter`.
3. `notes.pages(10)` reads this page and the next nine, clicking Next with
   a pause of 3.5–6.5 seconds, and waits for each page's cards. A line per
   page says what it read. `notes.stop()` ends it after the current page;
   `notes.pages(5, 6)` goes on from page 6. To read only the page you are
   on, `notes.here(1)`; going on yourself, `notes.here(2)`, and so on. The
   number names the page, it does not count pages.
4. `notes.exportCsv()` saves `myheritage_dna_matches_D-<kit>_<date>.csv`,
   named after the kit by the first six characters of its id.

Reading the same page again replaces its rows; a match met twice is kept
once. Reloading the page ends the session, so export first. Go gently: a
few pages at a time, not the whole list in one run.

## What it reads

The rule reads the **Swedish** and the **English** site: it finds the
fields by their labels (`Gemensamt DNA` or `Shared DNA`, …) and refuses a
page with neither. A label it misses on every card is named in a
console warning. Values are
kept as the page shows them: decimal commas or points, units and the
match id's `dnamatch-` prefix stay in. The examples below are from the
Swedish site.

| Column | Example | From |
| --- | --- | --- |
| `page` | `1` | the page number given to `pages` or `here` |
| `match_id` | `dnamatch-D-0000…` | the card's selection box |
| `name` | `Anna Example` | the name on the card |
| `age` | `60-årsåldern` | after `Ålder:` |
| `location` | `Sverige` | after `Från:` (often empty) |
| `managed_by` | `DNA hanteras av dig` | who manages the kit |
| `relationship_type` | `Uppskattat släktskap` | or `Sannolikt släktskap` (tree-linked) |
| `relationship` | `Förälders brylling` | the line after it |
| `shared_percent` | `0,9%` | before `Gemensamt DNA` |
| `shared_cm` | `60,8 cM` | the same line |
| `shared_segments` | `4` | before `Gemensamma segment` |
| `largest_segment` | `25,1 cM` | before `Största segment` |
| `notes` | `Visas i ett släktträd` | the rest of the card, joined by ` \| ` |

The file is UTF-8 with a BOM. Send it untouched, privately: it names your
matches. The project reads it as a MyHeritage match list: intake
recognises it and drafts it as the kit's `match_list`.
