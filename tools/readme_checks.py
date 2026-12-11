"""README section for the further checks (comma references, dates, deadlines,
repeated words). Every number comes from results/checks/.

Called by tools/readme.py; returns a list of Markdown lines (empty when the
checks have not been generated).
"""
import csv
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results", "checks")
SHORT = {"cc": "c.c.", "cp": "c.p.", "cost": "Cost.", "cost-disp": "Cost. disp. trans.", "preleggi": "prel."}


def fmt(n: int) -> str:
    return f"{n:,}"


def section() -> list:
    p = os.path.join(R, "counts.json")
    if not os.path.exists(p):
        return []
    c = json.load(open(p))
    faults = list(csv.DictReader(open(os.path.join(R, "comma-faults.csv"))))
    reps = [r for r in csv.DictReader(open(os.path.join(R, "repeated-words.csv"))) if r["fault"] == "yes"]
    dl = [r for r in csv.DictReader(open(os.path.join(R, "deadlines.csv"))) if r["expired_at_publication"] == "yes"]
    from checks_verdicts import coverage
    cov = coverage(R) if os.path.exists(os.path.join(R, "verdicts.json")) else None
    L = ["### Further checks: commi, dates, deadlines, repeated words\n",
         "The same method, one level down and in the text itself. Each candidate goes to the kernel as data "
         "(the comma it names, the date as written, the two words and what separates them, as Unicode code "
         "points), and the definitions in [`ItLaw/Checks`](ItLaw/Checks) decide which are faults. "
         + ("They run over every act of the corpus" if c.get("acts") else "")
         + (f", and the date and repeated-word checks also over the {c['cited_acts']} texts it cites "
            "(see [Citations of other laws](#citations-of-other-laws))" if c.get("cited_acts") else "")
         + (". " if c.get("acts") else "")
         + "Every list below is a theorem proved by `decide +kernel` "
         "([`GenChecks`](GenChecks), axiom audit in `AuditChecks.lean`: only `propext`).\n",
         "| Check | Checked | Faults |\n|---|---:|---:|",
         f"| Reference to a comma that does not exist | {fmt(c['comma_refs_judged'])} comma references | {c['missing_comma']} |",
         f"| Reference to a repealed comma | (same) | {c['repealed_comma']} |",
         f"| Impossible date (31 aprile, 29 febbraio 1900) | {fmt(c['dates'])} dates | {c['impossible_dates']} |",
         f"| Deadline already past when the act was made | {fmt(c['deadlines'])} deadlines | {c['deadlines_expired']} |",
         f"| Same word twice in a row | {fmt(c['repeat_candidates'])} candidates | {c['repeated_words']} |",
         ""]
    if faults:
        L.append("| id | Citing | Cites | Problem |\n|---:|---|---|---|")
        for f in faults:
            prob = "comma does not exist" if f["kind"] == "missingComma" else "comma repealed"
            cites = "its own" if f["reference"] == "self" else f"art. {f['target_article']}"
            L.append(f"| {f['id']} | {SHORT.get(f['citing_act'], f['citing_act'])} art. {f['citing_article'].replace(' ', '-')} | "
                     f"{cites} comma {f['comma']} | {prob} (the article has {f['commi_in_target']}) |")
        L.append("")
    for r in reps:
        L.append(f"- Repeated word: {SHORT.get(r['act'], r['act'])} art. {r['article']}: \"{r['words']}\".")
    for r in dl:
        L.append(f"- Deadline past at publication: {SHORT.get(r['act'], r['act'])} art. {r['article']}: {r['deadline']}.")
    if reps or dl:
        L.append("")
    L.append("How the comma count is read: from the AKN `<paragraph>` numbers, or from the labels \"1.\", "
             "\"1-bis.\" at line starts when Normattiva gives an article as one block, otherwise from blank lines plus "
             "single line breaks after a full stop. A count in doubt is not judged: numbers that skip (1, 3), "
             "labels written wrongly (\"2 Le parti\", \"2-bis) Le utenze\"), list items printed as blocks, a "
             "capital after a list item, or a sentence break inside an amended passage, where Normattiva sometimes "
             f"joins two commi ({c['articles_comma_count_uncertain']} articles here, "
             f"{c['comma_refs_not_judged']} references set aside). "
             "Repeal stubs (\"COMMA ABROGATO DAL ...\") keep their place, so a reference to one is detected. "
             "A bare \"secondo comma\" is read as the citing article's own only when no other article is named "
             "earlier in the sentence; provisions that rewrite or repeal other acts are skipped, and so is a "
             "citation written before the cited act existed (the c.p.m.p. of 1941 citing the c.p.p. means the 1930 "
             "code).\n")
    L.append("A deadline is past at publication when it falls before the act's own date; any passage of an act, "
             "original or inserted later, was published on or after that date, so the test is sound but misses "
             "deadlines inserted by a later amendment after they had passed. In a provision that amends another "
             "act, the quoted words it replaces are left out and the new text is read; a cited act's tables are "
             "read cell by cell. Editorial notes are not the act and are not read "
             "([`docs/checks.md`](docs/checks.md)).\n")
    if c.get("articles_not_yet_in_force") is not None:
        L.append("Normattiva prints an amendment as soon as it is published, with a note giving its start. On the day "
                 f"of the download, {fmt(c['articles_not_yet_in_force'])} articles carry a note with a later start "
                 "([`results/checks/not-yet-in-force.csv`](results/checks/not-yet-in-force.csv)): their printed text "
                 "is not yet all in force. No fault above is read in one or points into one "
                 "(`tests/test_checks_verdicts.py`). References that will break when such amendments start are "
                 "discussed in [`docs/checks.md`](docs/checks.md).\n")
    if cov:
        n = sum(f for f, _, _ in cov.values())
        judged = sum(j for _, j, _ in cov.values())
        ok = sum(c for _, _, c in cov.values())
        if n:
            L.append(f"Every fault above was re-read against the text: **{ok} of {n} confirmed**"
                     + (f", {n - judged} not yet read" if judged < n else "")
                     + " (by Claude, not by a person; [`results/checks/verdicts.json`](results/checks/verdicts.json), "
                     "checked by `tests/test_checks_verdicts.py`).\n")
    return L
