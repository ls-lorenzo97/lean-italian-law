"""The numbers docs/regions.md reports, computed from results/regions.

  python3 -I tools/regions/region_report.py           print the block
  python3 -I tools/regions/region_report.py --write   replace the block in docs/regions.md

The block sits between <!-- numbers --> and <!-- /numbers -->; tests/test_regions.py checks it
matches this output.
"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "state"))
import common  # noqa: E402
import coverage  # noqa: E402

S = common.private("report")  # tools/state/report.py, a copy that reads results/regions
START, END = S.START, S.END

ROOT = os.path.dirname(os.path.dirname(HERE))
RESULTS = os.path.join(ROOT, "results", "regions")
DOC = os.path.join(ROOT, "docs", "regions.md")
NAMES = {"abruzzo": "Abruzzo", "basilicata": "Basilicata", "calabria": "Calabria", "campania": "Campania",
         "emilia-romagna": "Emilia-Romagna", "friuli-venezia-giulia": "Friuli-Venezia Giulia", "lazio": "Lazio",
         "liguria": "Liguria", "lombardia": "Lombardia", "marche": "Marche", "molise": "Molise", "piemonte": "Piemonte",
         "puglia": "Puglia", "sardegna": "Sardegna", "sicilia": "Sicilia", "toscana": "Toscana",
         "trentino-alto-adige": "Trentino-Alto Adige", "umbria": "Umbria", "valle-d-aosta": "Valle d'Aosta",
         "veneto": "Veneto", "provincia-trento": "Provincia di Trento", "provincia-bolzano": "Provincia di Bolzano"}


def region(key: str) -> str:
    """"legge.regionale.emilia.romagna:..." -> "emilia-romagna"; a state act -> "stato"."""
    m = (re.match(r"[a-z.]*?\.regionale\.([^:]+):", key) or re.match(r"legge\.statutaria\.([^:]+):", key)
         or re.search(r"\.(provincia\.[a-z]+):", key) or re.match(r"[a-z.]*?\.regione\.([^:]+):", key))
    return m.group(1).replace(".", "-") if m else "stato"


# the tiers reported apart, in the order the table lists them
APART = (("own repeal", "own repeal: the citing law itself repealed what it names (a deliberate transitional or saving rule)"),
         ("status not given", "status not given: the citing law's source (a bulletin's original text) does not say whether "
                              "it is still in force"),
         ("original text", "original text: the citing law is in force, but its source gives only its original text, which a "
                           "later law may have changed"),
         ("cured", "cured: a clause of the law redirects the reference"),
         ("spent", "spent: the citing provision is a figure of a budget law for a year gone by, or a spending rule for named "
                   "years gone by"),
         ("expired", "expired: the sentence that holds the reference has run its course, as a reading of it says: an act about "
                     "one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement or a "
                     "rule for years gone by, a rule for a time that is over (data/region-expired-reviews.json)"),
         ("named on purpose", "named on purpose: the sentence names the old law knowingly, as a reading of it says: for what was "
                              "done under it, because it is gone, to keep it in force or to say how it is to be read "
                              "(data/region-purpose-reviews.json)"),
         ("repeal in doubt", "repeal in doubt: the source's note, or the act that repeals, shows the cited law repealed only in part, on a "
                             "condition, or not for the citing law (data/region-repeal-reviews.json; for a state provision, "
                             "data/state-repeal-reviews.json)"),
         ("lapsed", "lapsed: a decree-law that lapsed unconverted"),
         ("probable", "probable: Normattiva lists the state act as repealed but serves it as in force"),
         ("unconfirmed", "unconfirmed: the article or comma is absent, but a reading did not confirm the reference is wrong "
                         "(data/region-reviews.json)"))


def coverage_rows() -> list:
    return coverage.read(os.path.join(RESULTS, "coverage.csv"))


def block() -> str:
    S.RESULTS = RESULTS
    rows, texts, counts, verdicts, build = S.load()
    fmt = S.fmt
    out = []
    regs = sorted({k.split(":")[1] for k in counts if k.startswith("corpus:") and k.count(":") == 2},
                  key=lambda g: NAMES.get(g.replace(".", "-"), g))
    out.append("| Region | Laws | In force | Repealed in full | Status not given | Texts checked | Faults | Citing provisions | Text faults |")
    out.append("|---|--:|--:|--:|--:|--:|--:|--:|--:|")
    faults = [r for r in rows if r["tier"] == "fault"]

    def line(name, c, fs, ts, bold=False):
        cells = [c("all"), c("live"), c("repealed"), c("unknown"), c("checked"), len(fs),
                 len({(r["citing"], r["article"], r["comma"]) for r in fs}), len(ts)]
        w = (lambda x: f"**{fmt(x)}**") if bold else fmt
        return f"| {name} | " + " | ".join(w(x) for x in cells) + " |"
    for g in regs:
        d = g.replace(".", "-")  # the counts name a Region by its file ("provincia.trento", "emilia-romagna")
        out.append(line(NAMES.get(d, g), lambda s: counts.get(f"corpus:{g}:{s}", 0),
                        [r for r in faults if region(r["citing"]) == d], [t for t in texts if region(t["act"]) == d]))
    out.append(line("**all**", lambda s: counts.get(f"corpus:{s}", 0), faults, texts, bold=True))
    out.append("")
    out.append("Texts checked: laws in force whose source gives their article text. A law whose status the "
               "source does not give (an original text from a bulletin) is checked too, but its faults are "
               "reported apart (\"status not given\"), and a reference to one of its articles is not judged."
               + (f" {counts['corpus:text']:,} of the {counts.get('corpus:all', 0):,} acts indexed come with article text."
                  if "corpus:text" in counts else ""))
    cov = coverage_rows()
    if cov:
        out.append("")
        out.append("| Region | Laws held | With text | First year | Last year | Years in between with no law | Years of laws without text | Numbers missing |")
        out.append("|---|--:|--:|--:|--:|---|---|--:|")
        for r in sorted(cov, key=lambda r: NAMES.get(r["region"].replace(".", "-"), r["region"])):
            out.append(f"| {NAMES.get(r['region'].replace('.', '-'), r['region'])} | {fmt(int(r['laws']))} | "
                       f"{fmt(int(r['with_text']))} | {r['first']} | {r['last']} | {r['empty_years']} | {r['textless_years']} | "
                       f"{fmt(int(r['missing_numbers']))} |")
        out.append("")
        out.append("What each source holds, counted on its laws (regulations and decrees are numbered apart): the first "
                   "and the last year with a law, the years in between with none, those whose laws are all without text, and the numbers missing below the "
                   "highest one of each year that is there. A law that is not held is not read, and a reference to it "
                   "is not judged.")
    out.append("")
    out.append("| Fault | Target | Born broken | Broken later | Timing unknown | Total | Dead provisions |")
    out.append("|---|---|--:|--:|--:|--:|--:|")
    for res in S.ORDER:
        for tgt, label in (("regional", "regional law"), ("state", "state act")):
            rs = [r for r in faults if r["result"] == res and (region(r["target"]) != "stato") == (tgt == "regional")]
            if not rs:
                continue
            by = {k: sum(1 for r in rs if r["timing"] == k) for k in ("born broken", "broken later", "")}
            out.append(f"| {S.RESULT_NAMES[res]} | {label} | {fmt(by['born broken'])} | {fmt(by['broken later'])} | "
                       f"{fmt(by[''])} | {fmt(len(rs))} | {fmt(len({(r['target'], r['d'], r['target_comma']) for r in rs}))} |")
    out.append("")
    out.append(f"Judged references: {fmt(counts.get('judged:all', 0))} ({fmt(counts.get('judged:ok', 0))} to an article or "
               f"comma that is there, {fmt(counts.get('judged:ok-act', 0))} to a live act as a whole).")
    if S.put_off(faults):
        out.append("")
        out.append(S.put_off(faults))
    out.append("")
    out.append("Reported apart, not in the headline:")
    out.append("")
    out.append("| Tier | Result | References | Citing provisions |")
    out.append("|---|---|--:|--:|")
    for tier, label in APART:
        for res in S.ORDER + ["act-repeal-listed"]:
            rs = [r for r in rows if r["tier"] == tier and r["result"] == res]
            if rs:
                out.append(f"| {label} | {S.RESULT_NAMES[res]} | {fmt(len(rs))} | "
                           f"{fmt(len({(r['citing'], r['article'], r['comma']) for r in rs}))} |")
    out.append("")
    out.append("| Text fault | Occurrences | Laws |")
    out.append("|---|--:|--:|")
    for kind in S.TEXT_NAMES:
        ts = [t for t in texts if t["kind"] == kind]
        out.append(f"| {S.TEXT_NAMES[kind]} | {fmt(len(ts))} | {fmt(len({t['act'] for t in ts}))} |")
    cats = verdicts.get("categories", {})
    if cats:
        out.append("")
        out.append("| Sample | Population (distinct references / groups) | Read | Confirmed | Wilson 95% lower bound |")
        out.append("|---|--:|--:|--:|--:|")
        for cat in sorted(cats):
            b = cats[cat]
            out.append(f"| {cat} | {fmt(b['population_rows'])} / {fmt(b['population_groups'])} | {b['read']} | "
                       f"{b['confirmed']} | {b['wilson95_lower']:.3f} |")
    if build:
        out.append("")
        out.append("| Stage | Wall time |")
        out.append("|---|--:|")
        for stage, secs in build.get("stages", {}).items():
            m, s = divmod(int(round(secs)), 60)
            out.append(f"| {stage} | {m} min {s:02d} s |")
        if build.get("machine"):
            out.append("")
            out.append(f"Measured on {build['machine']}. " + " ".join(build.get("notes", [])))
    return "\n".join(out)


def write() -> None:
    doc = open(DOC, encoding="utf-8").read()
    a, b = doc.index(S.START) + len(S.START), doc.index(S.END)
    with open(DOC, "w", encoding="utf-8") as f:
        f.write(doc[:a] + "\n" + block() + "\n" + doc[b:])


if __name__ == "__main__":
    if "--write" in sys.argv:
        write()
    else:
        print(block())
