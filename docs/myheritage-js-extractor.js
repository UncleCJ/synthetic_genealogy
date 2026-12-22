// MyHeritage DNA match list: a Page Notes rule (docs/myheritage-js-extractor.md).
// Terms: reads your kit's match list as the site shows it to you after you sign in yourself;
// the matches are other people, so the CSV stays private (docs/source-terms.md).
// Paste the Page Notes core (page-notes.js, beside this file) first, then this file, in the
// DevTools console of the match list, or save both as one snippet (myheritage-js-extractor.md).
//
//   window.notes = pageNotes.use("myheritage")
//   notes.pages(10)           // this page and the next nine, clicking Next with a pause
//   notes.here(1)             // or only the page you are on, as page 1; go on yourself, here(2) ...
//   notes.stop()              // ends a running pages() after the current page
//   notes.exportCsv()
//   notes.ask()               // all of it in dialogs instead: how many pages, read, save
//
// Reads the Swedish and English sites, telling them apart by their labels (LABELS below).
// Values are kept as the page shows them ("60,8 cM" or "60.8 cM", the match id with its
// "dnamatch-" prefix); turning them into numbers is left to the reader of the CSV.
((pageNotes) => {
  "use strict";
  if (typeof pageNotes?.rule !== "function") {
    throw new Error("Page Notes is not loaded: paste page-notes.js (beside this file) first, then this rule.");
  }
  const { clean, lines } = pageNotes;

  const CARD = '[data-automations="card"]';
  const MATCH_INPUT = 'input[name^="select_match_"]';
  const NEXT = '.pagination_component a.pagination_item_active[data-automations="next_icon"]';
  // One set per site language; a page is read by the set whose "shared" label it shows.
  const LABELS = {
    sv: {
      age: "Ålder:",
      from: "Från:",
      managed: "DNA hanteras av",
      // The tree-linked label has a plural, with several relationships; the estimated one has not
      relationship: ["Sannolikt släktskap", "Sannolika släktskap", "Uppskattat släktskap"],
      shared: "Gemensamt DNA",
      segments: "Gemensamma segment",
      largest: "Största segment",
      buttons: ["Lägg till etiketter", "DNA-matchningskvalitet?", "Granska DNA-matchning", "Visa släktträd"],
    },
    en: {
      age: "Age:",
      from: "From:",
      managed: "DNA managed by",
      relationship: ["Probable relationship", "Estimated relationship", "Probable relationships",
        "Estimated relationships"],
      shared: "Shared DNA",
      segments: "Shared segments",
      largest: "Largest segment",
      buttons: ["Add labels", "DNA Match quality?", "Review DNA Match", "View tree"],
    },
  };
  const PAUSE_MS = [3500, 6500];   // between pages in pages(); keep it above ~3 s on long runs
  const ASK_MAX = 10;              // pages in one ask()
  const ASK = {
    sv: {
      count: `Hur många sidor ska läsas, från den du ser nu? (1–${ASK_MAX})\n\n`
        + "Varje sida tar några sekunder. Låt fliken vara framme tills det är klart.",
      number: `Skriv ett tal från 1 till ${ASK_MAX}.`,
      running: "Läsningen pågår redan. Vänta tills den är klar.",
      saved: (n) => `Klart: ${n} matchningar sparade i en CSV-fil bland dina hämtade filer.`,
      problem: "Något gick fel. Skicka gärna den här texten vidare:",
    },
    en: {
      count: `How many pages to read, from the one you see now? (1–${ASK_MAX})\n\n`
        + "Each page takes a few seconds. Keep this tab in front until it is done.",
      number: `Give a number from 1 to ${ASK_MAX}.`,
      running: "Already reading. Wait until it is done.",
      saved: (n) => `Done: ${n} matches saved as a CSV file in your downloads.`,
      problem: "Something went wrong. Please pass this text on:",
    },
  };
  const NO_LIST = "Öppna DNA → DNA-matchningar på MyHeritage (på svenska eller engelska) och klicka igen.\n\n"
    + "Open DNA → DNA Matches on MyHeritage (in Swedish or English) and click again.";

  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const firstId = (doc) => doc.querySelector(`${CARD} ${MATCH_INPUT}`)?.name ?? "";
  const cardLines = (doc) => [...doc.querySelectorAll(CARD)].map((card) => lines(card));
  const languageOf = (texts) =>
    Object.keys(LABELS).find((l) => texts.some((ls) => ls.includes(LABELS[l].shared)));
  const before = (ls, label) => {
    const i = ls.indexOf(label);
    return i > 0 ? ls[i - 1] : "";
  };

  function readCard(card, slot, LABEL) {
    const ls = lines(card).filter((l) => !LABEL.buttons.includes(l));
    const starting = (label) => ls.find((l) => l.startsWith(label)) ?? "";
    const rel = ls.findIndex((l) => LABEL.relationship.includes(l));
    const shared = before(ls, LABEL.shared).match(/([\d.,]+\s*%)\s*\(([\d\s.,]+cM)\)/i);
    const largest = ls.indexOf(LABEL.largest);
    return {
      page: slot,
      match_id: (card.querySelector(MATCH_INPUT)?.name ?? "").replace("select_match_", ""),
      name: clean(card.querySelector(".profile_name")?.textContent),
      age: starting(LABEL.age).slice(LABEL.age.length).trim(),
      location: starting(LABEL.from).slice(LABEL.from.length).trim(),
      managed_by: starting(LABEL.managed),
      relationship_type: rel >= 0 ? ls[rel] : "",
      relationship: rel >= 0 ? ls[rel + 1] ?? "" : "",
      shared_percent: shared ? clean(shared[1]) : before(ls, LABEL.shared),
      shared_cm: shared ? clean(shared[2]) : "",
      shared_segments: before(ls, LABEL.segments),
      largest_segment: before(ls, LABEL.largest),
      notes: largest >= 0 ? ls.slice(largest + 1).join(" | ") : "",
    };
  }

  pageNotes.rule("myheritage", {
    // Named after the donor kits in the rows (the start of "D-<kit>"), so each kit's file differs
    filename: (rows) => {
      const kits = [...new Set(rows.map((row) => row.match_id.match(/^dnamatch-D-([0-9A-F]{6})/i)?.[1]))]
        .filter(Boolean);
      const date = new Date().toISOString().slice(0, 10);
      return `myheritage_dna_matches_${kits.map((k) => `D-${k}`).join("+") || "kit"}_${date}.csv`;
    },
    columns: ["page", "match_id", "name", "age", "location", "managed_by", "relationship_type",
      "relationship", "shared_percent", "shared_cm", "shared_segments", "largest_segment", "notes"],
    key: (row) => row.match_id,

    read(doc, slot) {
      const cards = [...doc.querySelectorAll(CARD)];
      if (!cards.length) throw new Error("No match cards: open DNA → DNA Matches first.");
      const texts = cardLines(doc);
      const language = languageOf(texts);
      if (!language) {
        const known = Object.values(LABELS).map((l) => `"${l.shared}"`).join(" or ");
        throw new Error(`No ${known} on the cards: a site language this rule does not know.`);
      }
      const LABEL = LABELS[language];
      const seen = (label) => texts.some((ls) => ls.some((l) => l === label || l.startsWith(label)));
      // Labels every page should show somewhere ("from" and the tree-linked relationship need not)
      const missing = [LABEL.age, LABEL.managed, LABEL.segments, LABEL.largest].filter((l) => !seen(l));
      if (!LABEL.relationship.some(seen)) missing.push(LABEL.relationship.join(" / "));
      if (missing.length) console.warn(`Read as "${language}"; labels on no card: ${missing.join(", ")}`);
      return cards.map((card) => readCard(card, slot, LABEL));
    },

    commands: (api) => {
      let stopping = false;
      return {
        stop() {
          stopping = true;
        },
        // This page and the next count - 1, numbered from start; stops early at the last page
        async pages(count, start = 1) {
          stopping = false;
          for (let i = 0; i < count; i++) {
            console.log(api.here(start + i));
            if (i === count - 1 || stopping) break;
            const next = document.querySelector(NEXT);
            if (!next) return console.log("No Next button: the last page.");
            const was = firstId(document);
            await sleep(PAUSE_MS[0] + Math.random() * (PAUSE_MS[1] - PAUSE_MS[0]));
            if (stopping) break;
            next.scrollIntoView({ block: "center" });
            next.click();
            const until = Date.now() + 15000;
            // A page in loading shows no cards: wait for a first card, and a new one
            while (!firstId(document) || firstId(document) === was) {
              if (Date.now() > until) {
                throw new Error(`Page ${start + i + 1} did not load; resume with notes.pages(n, ${start + i + 1}).`);
              }
              await sleep(300);
            }
            // Then until the cards stop coming: the same count twice, 800 ms apart
            let shown = -1;
            while (shown !== (shown = document.querySelectorAll(CARD).length)) await sleep(800);
          }
        },
        // Without the console: asks for a number of pages, reads them and saves the CSV, what was
        // read before a problem included
        async ask() {
          const text = ASK[languageOf(cardLines(document))];
          if (!text) return alert(NO_LIST);
          if (window.pageNotesAsking) return alert(text.running);
          const answer = prompt(text.count, "3");
          if (answer === null) return;
          const count = Number(answer);
          if (!Number.isInteger(count) || count < 1 || count > ASK_MAX) return alert(text.number);
          window.pageNotesAsking = true;
          let problem = "";
          try {
            await api.pages(count);
          } catch (error) {
            problem = `\n\n${text.problem}\n${error.message}`;
          } finally {
            window.pageNotesAsking = false;
          }
          alert(text.saved(api.exportCsv()?.exported ?? 0) + problem);
        },
      };
    },
  });
})(window.pageNotes);
