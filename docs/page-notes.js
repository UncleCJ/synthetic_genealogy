// Page Notes: record structured rows from a page you have open, and save them as CSV.
// Loaded by a bookmarklet that holds it and the rules (sg bookmarklet), or pasted into the
// DevTools console followed by one or more rules.
// A rule knows one site: which rows to read, and which columns the CSV gets. This core knows
// none. Its home is the dotfiles repository (recipes/page-notes, not yet published there);
// this copy, for the MyHeritage rule beside it (myheritage-js-extractor.md), is changed only
// in this header. Copy changes to it from there, not the other way.
(() => {
  "use strict";

  const rules = Object.create(null);
  const clean = (value) => String(value ?? "")
    .replace(/[\u200E\u200F\u00A0]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  const lines = (el) =>
    (el?.innerText ?? "").split(/\r?\n/).map(clean).filter(Boolean);

  function csvCell(value) {
    let text = String(value ?? "");
    if (typeof value === "string" && /^(?:[\t\r\n]|\s*[=+\-@])/u.test(text)) {
      text = "'" + text;
    }
    return `"${text.replace(/"/g, '""')}"`;
  }

  function create(rule) {
    const snapshots = new Map();

    function collect() {
      const rows = [];
      const seen = new Set();
      for (const snapshot of snapshots.values()) {
        for (const row of snapshot) {
          const id = rule.key?.(row);
          if (id != null && id !== "") {
            if (seen.has(id)) continue;
            seen.add(id);
          }
          rows.push(row);
        }
      }
      return rows;
    }

    const api = {
      here(slot, context = {}) {
        const label = String(slot ?? "").trim();
        if (!label) throw new Error("Name this page's slot, e.g. here(1).");
        const rows = rule.read(document, label, context);
        if (!Array.isArray(rows) || !rows.length) {
          throw new Error("No rows found; previous captures are unchanged.");
        }
        snapshots.set(label, rows);
        return { slot: label, captured: rows.length, total: collect().length };
      },

      exportCsv() {
        const rows = collect();
        if (!rows.length) {
          console.warn("Nothing to export.");
          return;
        }
        const csv = [
          rule.columns.map(csvCell).join(","),
          ...rows.map((row) => rule.columns.map((name) => csvCell(row[name])).join(",")),
        ].join("\r\n");

        const url = URL.createObjectURL(new Blob(
          ["\uFEFF", csv], { type: "text/csv;charset=utf-8;" }
        ));
        const link = document.createElement("a");
        link.href = url;
        link.download = typeof rule.filename === "function" ? rule.filename(rows) : rule.filename;
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 30_000);
        return { exported: rows.length };
      },

      clear() {
        snapshots.clear();
      },
    };

    return Object.assign(api, rule.commands?.(api));
  }

  window.pageNotes = {
    // Install a rule; called by the rule files. filename is a string or a function of the rows.
    rule(id, rule) {
      if (typeof rule?.read !== "function" || !Array.isArray(rule.columns) || !rule.filename) {
        throw new Error(`Rule ${id} needs read(), columns and filename.`);
      }
      rules[id] = rule;
    },
    rules: () => Object.keys(rules),
    use(id) {
      const rule = rules[id];
      if (!rule) throw new Error(`Unknown rule: ${id}`);
      return create(rule);
    },
    // Text helpers for rules
    clean,
    lines,
  };
})();
