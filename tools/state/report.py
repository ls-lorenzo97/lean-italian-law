"""The numbers docs/state.md reports, computed from results/state.

  python3 -I tools/state/report.py           print the block
  python3 -I tools/state/report.py --write   replace the block in docs/state.md

The block sits between the markers <!-- numbers --> and <!-- /numbers --> and
tests/test_state.py checks it matches this output, so the page cannot drift
from the files it describes.
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import findings as F  # noqa: E402
RESULTS = os.path.join(ROOT, "results", "state")
DOC = os.path.join(ROOT, "docs", "state.md")
START, END = "<!-- numbers -->", "<!-- /numbers -->"

RESULT_NAMES = {
    "act-repealed": "cites an act repealed in full",
    "act-lapsed": "cites a decree-law that lapsed unconverted",
    "article-repealed": "cites a repealed article",
    "article-missing": "cites an article the act never had",
    "comma-repealed": "cites a repealed comma",
    "comma-missing": "cites a comma the article does not have",
    "act-repeal-listed": "cites an act Normattiva lists as repealed but still serves as in force",
}
ORDER = ["act-repealed", "act-lapsed", "article-repealed", "article-missing", "comma-repealed", "comma-missing"]
TEXT_NAMES = {"date": "impossible date", "deadline": "deadline already passed on the day the words were published",
              "repeat": "word written twice"}


READ = ("article-missing", "comma-missing")  # results that count only once read (tools/state/findings.py)
REPEALS = ("act-repealed", "article-repealed", "comma-repealed")


def fmt(n: int) -> str:
    return f"{n:,}"


def read_in_full(rows: list) -> list:
    """The table of the results that are read one by one: how many the reading confirmed.
    Their fault tier holds only confirmed references, so no sample is drawn from it. A confirmed
    reference in a spent provision is reported apart (tools/state/apart.py): the sentence says how many."""
    out, apart = [], 0
    for res in READ:
        rs = [r for r in rows if r["result"] == res]
        if rs:
            ok = sum(1 for r in rs if r["tier"] != "unconfirmed")
            apart += sum(1 for r in rs if r["tier"] not in ("fault", "unconfirmed"))
            out.append(f"| {RESULT_NAMES[res]} | {fmt(len(rs))} | {fmt(ok)} | {fmt(len(rs) - ok)} |")
    if out:
        out = ["| Read in full | References read | Confirmed | Not confirmed |", "|---|--:|--:|--:|"] + out
    if apart:
        out += ["", f"{fmt(apart)} of the confirmed references sit in a spent provision and are reported apart, not as "
                    f"faults."]
    return out


# the tiers reported apart, in the order the table lists them
APART = (("cured", "cured: the dead text is cited, but a clause of the law redirects the reference"),
         ("spent", "spent: the citing provision is an entry of a budget act for a year gone by, or a spending rule for "
                   "named years gone by"),
         ("repeal in doubt", "repeal in doubt: Normattiva marks the cited provision as repealed, but its own note leaves part "
                             "of it in force, starts the repeal from an event it does not date, or says the repealing "
                             "provision was struck down (data/state-repeal-reviews.json)"),
         ("lapsed", "lapsed: mostly deliberate references within chains of reiterated decree-laws"),
         ("probable", "probable: Normattiva's own data disagree with themselves"),
         ("unconfirmed", "unconfirmed: the article or comma is absent from Normattiva's text, but a reading did not "
                         "confirm the reference is wrong (data/state-reviews.json)"))


def apart_table(rows: list) -> list:
    """The table of the references that are not counted as faults, by tier and result."""
    out = ["| Tier | Result | References | Citing provisions |", "|---|---|--:|--:|"]
    for tier, label in APART:
        for res in ORDER + ["act-repeal-listed"]:
            rs = [r for r in rows if r["tier"] == tier and r["result"] == res]
            if rs:
                out.append(f"| {label} | {RESULT_NAMES[res]} | {fmt(len(rs))} | "
                           f"{fmt(len({(r['citing'], r['article'], r['comma']) for r in rs}))} |")
    return out


def deferred(rows: list) -> str:
    """One sentence on the faults whose repeal is dated before the citing act: a repeal can
    take effect after it is enacted, so these are dated by a reading (tools/state/vigenza.py)."""
    rs = [r for r in rows if r["tier"] == "fault" and r["result"] in REPEALS and r["repeal_date"]
          and r["citing"].split(":")[-1].split(";")[0] > r["repeal_date"]]
    if not rs:
        return ""
    by = {k: sum(1 for r in rs if r["timing"] == k) for k in ("born broken", "broken later", "")}

    def be(n, one, many):
        return f"{fmt(n)} {one if n == 1 else many}"
    return (f"{fmt(len(rs))} of the faults cite a text whose repeal was enacted before the citing act. Read in the "
            f"text in force on the citing act's date (data/state-vigenza.json), {be(by['born broken'], 'was', 'were')} "
            f"already out of force (born broken), {be(by['broken later'], 'was', 'were')} still in force (the repeal "
            f"took effect later: broken later) and {be(by[''], 'is', 'are')} left without a timing.")


def cured_readings(rows: list, cures: dict) -> str:
    """One sentence on the cured references: how many the words of their clause cover, and how
    many only on a condition the clause sets (the reading of each clause: data/state-cures.json)."""
    n = {"covered": 0, "uncertain": 0}
    for r in rows:
        if r["tier"] == "cured" and r.get("cured_by"):
            f = dict(r, d=json.loads(r["d"]) if r["d"] else None,
                     target_comma=json.loads(r["target_comma"]) if r["target_comma"] else None)
            reading = F.clause_reading(cures, f, json.loads(r["cured_by"]))
            n[reading if reading == "covered" else "uncertain"] += 1
    if not n["covered"] + n["uncertain"]:
        return ""

    def be(k):
        return f"{fmt(k)} {'is' if k == 1 else 'are'}"
    return (f"Of the {fmt(n['covered'] + n['uncertain'])} cured references, {be(n['covered'])} covered by the plain "
            f"words of their redirect clause; for {fmt(n['uncertain'])} the clause sets a condition, or can be read more "
            f"narrowly, and that was not checked reference by reference (data/state-cures.json).")


def cited_dates(rows: list, counts: dict) -> list:
    """The table and sentences on the cited act's date (tools/state/citedates.py): the faults, the
    hints on what is wrong, and what was set aside."""
    faults = [r for r in rows if r["result"] == "date"]
    if not counts.get("citedate:checked"):
        return []
    n = {k: sum(1 for r in faults if k in r["likely"]) for k in ("number:", "year:")}
    typed = sum(1 for r in faults if "type" in json.loads(r["mismatch"]))

    aside = [(k, w) for k, w in (
        ("type", "name the date and number of an act of another type"),
        ("capitals", "are written in capitals (the titles that lists of acts to repeal quote)"),
        ("split number", "have a number whose digits run on past those read (\"n. 1.350\", \"n. 24-10\")"),
        ("none", "name a number and year under which Normattiva holds no act"),
        ("several", "name a number and year under which it holds more than one"),
        ("two series", "name a year in which the collection had two series of numbers, or its supplementary series"),
        ("own series", "name a decree of the President of the Council under a number the collection gives an act of "
                       "another type (the Presidency numbers its internal decrees apart)"),
    ) if counts.get(f"citedate:{k}")]
    clauses = [f"{fmt(counts[f'citedate:{k}'])} {w}" for k, w in aside]
    listed = "; ".join(clauses[:-1]) + ("; and " if len(clauses) > 1 else "") + clauses[-1] if clauses else "none"
    return ["| Citation of an act by type, date and number | Citations | Citing acts | Identities cited |",
            "|---|--:|--:|--:|",
            f"| the date is wrong: no act has that date and number, and the one act held under that number and year has "
            f"another day or month | {fmt(len(faults))} | {fmt(len({r['act'] for r in faults}))} | "
            f"{fmt(len({r['cited'] for r in faults}))} |",
            "",
            f"Of these, {fmt(typed)} name another type than the act held there, too. For {fmt(n['number:'])} the index "
            f"holds one act of the cited type made on the cited day under another number, so the number may be what "
            f"is wrong; for {fmt(n['year:'])}, one with the cited number and day in a year at most ten years off. "
            f"Checked: {fmt(counts['citedate:checked'])} citations by type, date and number. Set aside, not counted: "
            f"{listed}."]


def load_dates() -> list:
    path = os.path.join(RESULTS, "cited-dates.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def load():
    with open(os.path.join(RESULTS, "findings.csv"), newline="") as f:
        rows = list(csv.DictReader(f))
    with open(os.path.join(RESULTS, "text-faults.csv"), newline="") as f:
        texts = list(csv.DictReader(f))
    counts = json.load(open(os.path.join(RESULTS, "counts.json")))
    vp = os.path.join(RESULTS, "verdicts.json")
    verdicts = json.load(open(vp)) if os.path.exists(vp) else {"categories": {}}
    bp = os.path.join(RESULTS, "build-times.json")
    build = json.load(open(bp)) if os.path.exists(bp) else {}
    return rows, texts, counts, verdicts, build


def block() -> str:
    rows, texts, counts, verdicts, build = load()
    out = []
    if counts.get("corpus:all"):
        out.append(f"Corpus: {fmt(counts['corpus:all'])} acts ({fmt(counts.get('corpus:live', 0))} live, "
                   f"{fmt(counts.get('corpus:repealed', 0))} repealed in full, {fmt(counts.get('corpus:lapsed', 0))} "
                   f"decree-laws lapsed unconverted, {fmt(counts.get('corpus:repeal-listed', 0))} listed as repealed "
                   f"but served as in force). {fmt(counts.get('corpus:unreadable-files', 0))} files of the exports were "
                   f"not read as XML and are left out (see Limits).")
        out.append("")
    faults = [r for r in rows if r["tier"] == "fault"]
    out.append("| Fault | Born broken | Broken later | Timing unknown | Total | Citing provisions | Dead provisions |")
    out.append("|---|--:|--:|--:|--:|--:|--:|")
    tot = {"born broken": 0, "broken later": 0, "": 0}
    for res in ORDER:
        rs = [r for r in faults if r["result"] == res]
        if not rs:
            continue
        by = {k: sum(1 for r in rs if r["timing"] == k) for k in tot}
        for k in tot:
            tot[k] += by[k]
        citing = {(r["citing"], r["article"], r["comma"]) for r in rs}
        dead = {(r["target"], r["d"], r["target_comma"]) for r in rs}
        out.append(f"| {RESULT_NAMES[res]} | {fmt(by['born broken'])} | {fmt(by['broken later'])} | {fmt(by[''])} | "
                   f"{fmt(len(rs))} | {fmt(len(citing))} | {fmt(len(dead))} |")
    citing = {(r["citing"], r["article"], r["comma"]) for r in faults}
    dead = {(r["target"], r["d"], r["target_comma"]) for r in faults}
    acts = {r["citing"] for r in faults}
    out.append(f"| **all faults** | **{fmt(tot['born broken'])}** | **{fmt(tot['broken later'])}** | **{fmt(tot[''])}** | "
               f"**{fmt(len(faults))}** | **{fmt(len(citing))}** | **{fmt(len(dead))}** |")
    out.append("")
    out.append(f"The faults sit in {fmt(len(acts))} live acts. Judged references: {fmt(counts.get('judged:all', 0))} "
               f"({fmt(counts.get('judged:ok', 0))} to an article that is there, and to its comma where the "
               f"article's commi are numbered without doubt, "
               f"{fmt(counts.get('judged:ok-act', 0))} to a live act as a whole).")
    if deferred(rows):
        out.append("")
        out.append(deferred(rows))
    out.append("")
    out.append("Reported apart, not in the headline:")
    out.append("")
    out.extend(apart_table(rows))
    conditional = cured_readings(rows, F.load_cures())
    if conditional:
        out.append("")
        out.append(conditional)
    if read_in_full(rows):
        out.append("")
        out.extend(read_in_full(rows))
    out.append("")
    out.append("| Text fault | Occurrences | Acts |")
    out.append("|---|--:|--:|")
    for kind in ("date", "deadline", "repeat"):
        ts = [t for t in texts if t["kind"] == kind]
        out.append(f"| {TEXT_NAMES[kind]} | {fmt(len(ts))} | {fmt(len({t['act'] for t in ts}))} |")
    dates = cited_dates(load_dates(), counts)
    if dates:
        out.append("")
        out.extend(dates)
    cats = verdicts.get("categories", {})
    if cats:
        out.append("")
        out.append("| Sample | Population (distinct references / groups) | Read | Confirmed | Wilson 95% lower bound |")
        out.append("|---|--:|--:|--:|--:|")
        for cat in sorted(cats, key=lambda c: (c.split(":")[0] != "fault", c.split(":")[0] != "text", c)):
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
    a, b = doc.index(START) + len(START), doc.index(END)
    with open(DOC, "w", encoding="utf-8") as f:
        f.write(doc[:a] + "\n" + block() + "\n" + doc[b:])


if __name__ == "__main__":
    if "--write" in sys.argv:
        write()
    else:
        print(block())
