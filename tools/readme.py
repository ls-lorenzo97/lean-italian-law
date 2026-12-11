"""Write README.md from the generated results. Every number comes from a file.

  python3 -I tools/readme.py
"""
import csv
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")
MODEL = os.path.join(ROOT, "data", "model")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from codes import BY_KEY  # noqa: E402  (the acts of the Codici collection)

NAMES = {"cost": "Costituzione (articles 1-139)", "cost-disp": "Costituzione, disposizioni transitorie e finali",
         "preleggi": "Disposizioni sulla legge in generale (preleggi)", "cc": "Codice civile",
         "cp": "Codice penale"}
ENACTED = {"cost": "", "cost-disp": "", "preleggi": "R.D. 16 marzo 1942, n. 262", "cc": "R.D. 16 marzo 1942, n. 262",
           "cp": "R.D. 19 ottobre 1930, n. 1398"}
SHORT = {"cc": "c.c.", "cp": "c.p.", "cost": "Cost.", "preleggi": "prel.",
         "cpc": "c.p.c.", "cpmp": "c.p.m.p.", "cpmg": "c.p.m.g.", "dacpm": "disp. coord. c.p.m.",
         "dacpc": "disp. att. c.p.c.", "dacc": "disp. att. c.c.", "cnav": "c. nav.", "regnav": "reg. nav. mar.",
         "cpost": "c. post.", "cpp": "c.p.p.", "dacpp": "disp. att. c.p.p.", "regcpp": "reg. c.p.p.",
         "cds": "c.d.s.", "regcds": "reg. c.d.s.", "ptrib": "D.Lgs. 546/1992", "privacy": "c. privacy",
         "cce": "c.c.e.", "cbc": "c.b.c.", "cpi": "c.p.i.", "cad": "c.a.d.", "nautica": "c. nautica",
         "consumo": "c. consumo", "cap": "c.a.p.", "tua": "D.Lgs. 152/2006", "cpo": "c.p.o.",
         "contratti06": "D.Lgs. 163/2006", "regcpi": "reg. c.p.i.", "com": "c.o.m.", "cpa": "c.p.a.",
         "cpaatt": "c.p.a. all. 2", "cpatrans": "c.p.a. all. 3", "cpacoord": "c.p.a. all. 4",
         "regcontratti": "D.P.R. 207/2010", "turismo": "c. turismo", "antimafia": "c. antimafia",
         "contratti16": "D.Lgs. 50/2016", "cgc": "c.g.c.", "cgcatt": "c.g.c. all. 2", "cgctrans": "c.g.c. all. 3",
         "cts": "c.t.s.", "protciv": "c. prot. civ.", "cci": "c.c.i.i.", "contratti23": "D.Lgs. 36/2023",
         "incentivi": "c. incentivi"}
KIND = {"regio.decreto": "R.D.", "decreto.del.presidente.della.repubblica": "D.P.R.", "decreto.legislativo": "D.Lgs.",
        "decreto": "D.M."}
MONTHS = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
          "novembre", "dicembre"]


def accents(s: str) -> str:
    """Normattiva writes "proprieta'" for "proprietà"."""
    return re.sub(r"([aeiou])'(?=\s|$|[,:;)])", lambda m: "àèìòù"["aeiou".index(m.group(1))], s)


def name(k: str) -> str:
    return NAMES.get(k) or accents(BY_KEY[k].title)


def enacted(k: str) -> str:
    if k in ENACTED:
        return ENACTED[k]
    r = BY_KEY[k]
    y, m, d = r.date.split("-")
    return f"{KIND[r.kind]} {int(d)} {MONTHS[int(m) - 1]} {y}, n. {r.number}"


def short(k: str) -> str:
    return SHORT.get(k, k)


def art(label: str) -> str:
    return label.replace(" ", "-")


def repeal_date(stub: str):
    """(year, month, day) of the first date in a repeal stub, or None."""
    m = re.search(r"\b(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(\d{4})\b", stub, re.I)
    return (int(m.group(3)), MONTHS.index(m.group(2).lower()) + 1, int(m.group(1))) if m else None


def repeal_act(stub: str) -> str:
    """'D.LGS. 27 MARZO 2026, N. 47' out of a longer stub."""
    m = re.search(r"(?:D\.LGS|D\.L|D\.P\.R|L|R\.D)\.\s[^,]*?\d{4},\s*N\.\s*\d+", stub)
    return m.group(0) if m else stub


def stub_of(text: str) -> str:
    """'D.LGS. 27 MARZO 2026, N. 47' from a repeal stub; 'replaced by ...' for a replaced article."""
    m = re.match(r"(?:ARTICOLO|PROVVEDIMENTO) (ABROGATO|SOSTITUITO) (?:DALL'|DALLA|DALLE|DAL|DAI)\s*(.*)", text)
    if not m:
        m2 = re.search(r"(?:\bIL|\bLA)\s+(.*?)\s+HA\s+(?:CONFERMATO|DISPOSTO)", text, re.I)
        return m2.group(1) if m2 else text
    return ("replaced by " if m.group(1) == "SOSTITUITO" else "") + m.group(2).split(",  ")[0]


def nice_act(s: str) -> str:
    """'D.LGS. 27 MARZO 2026, N. 47' -> 'D.Lgs. 27 marzo 2026, n. 47'."""
    s = re.sub(r"\b(D\.LGS|D\.L|D\.P\.R|L|R\.D)\.", lambda m: {"D.LGS": "D.Lgs.", "D.L": "D.L.", "D.P.R": "D.P.R.",
                                                              "L": "L.", "R.D": "R.D."}[m.group(1)], s)
    s = re.sub(r"\b([A-Z]{4,})\b", lambda m: m.group(1).lower(), s)
    return s.replace(" N. ", " n. ")


def fmt(n: int) -> str:
    return f"{n:,}"


# results/counts.json "historical" reasons (tools/cite.py, tools/generate.py), as the README words them
HISTORICAL = {"amending comma": "in an amending comma", "repealing comma": "in a repealing comma",
              "source note after the rubric": "in a source note after the rubric",
              "source note in the heading": "in a source note in the heading", "source note": "in a source note",
              "redirect clause": "among the old references of a redirect clause", "quoted text": "in quoted words",
              "past measure under the repealed article": "naming a past measure taken under the repealed article",
              "repealed rules kept for pending matters": "keeping repealed rules on purpose for pending matters",
              "repealed by the citing act itself": "citing an article the citing act itself repealed"}


def state_section() -> list:
    """The README's pointer to docs/state.md, from results/state (empty until the state run exists)."""
    state = os.path.join(R, "state", "counts.json")
    if not os.path.exists(state):
        return []
    sc = json.load(open(state))
    with open(os.path.join(R, "state", "findings.csv"), newline="") as f:
        faults = [r for r in csv.DictReader(f) if r["tier"] == "fault"]
    born = sum(1 for r in faults if r["timing"] == "born broken")
    later = sum(1 for r in faults if r["timing"] == "broken later")
    return ["## All state law\n",
            f"The same checks run over every state act on Normattiva ({sc.get('corpus:all', 0):,} acts, "
            f"{sc.get('corpus:live', 0):,} of them live). {len(faults):,} references in live acts name an act, "
            f"article or comma that is repealed or absent: {born:,} named a text that was already out of "
            f"force on the citing act's date, {later:,} broke later, and the rest cannot be dated. Each one "
            "is a kernel theorem. "
            "Scope, method, samples and full tables: [`docs/state.md`](docs/state.md).\n"]


def headline() -> list:
    """The whole of the checks in one paragraph: the codes, every state act, every regional act."""
    sp, rp = os.path.join(R, "state", "counts.json"), os.path.join(R, "regions", "counts.json")
    if not (os.path.exists(sp) and os.path.exists(rp)):
        return []
    sc, rc = json.load(open(sp)), json.load(open(rp))
    return [f"Beyond the codes, the same checks run over every state act on Normattiva ({sc.get('corpus:all', 0):,} "
            f"acts since 1861) and every regional act ({rc.get('corpus:all', 0):,}, all 20 Regions and both autonomous "
            f"Provinces): {sc.get('tier:fault', 0) + rc.get('tier:fault', 0):,} references in the text in force name "
            "an act, article or comma that is repealed or absent, each stated and proved as a kernel theorem with no "
            "axiom beyond `propext` (see [All state law](#all-state-law) and [Regional law](#regional-law)).\n"]


def regional_section() -> list:
    """The README's pointer to docs/regions.md, from results/regions (empty until the regional run exists)."""
    path = os.path.join(R, "regions", "counts.json")
    if not os.path.exists(path):
        return []
    rc = json.load(open(path))
    with open(os.path.join(R, "regions", "findings.csv"), newline="") as f:
        rows = list(csv.DictReader(f))
    faults = [r for r in rows if r["tier"] == "fault"]
    later = sum(1 for r in faults if r["timing"] == "broken later")
    texts = rc.get("text:date", 0) + rc.get("text:deadline", 0) + rc.get("text:repeat", 0)
    apart = rc.get("tier:status not given", 0) + rc.get("tier:original text", 0)
    return ["## Regional law\n",
            "Normattiva has no regional laws, so the laws of all 20 Regions and of the two autonomous Provinces "
            "were taken from their Assemblies' own databases, or from the Gazzetta Ufficiale's series for the "
            f"Regions where a site refused automated requests: {rc.get('corpus:all', 0):,} acts, laws, regulations "
            "and decrees (Lombardia's as a catalogue only, since its texts site refuses automated requests: its "
            "laws are checked as targets, not read). They are read with the state reader and judged against their Region's source or, for a "
            f"state act, against Normattiva. {len(faults):,} references in the text in force of live regional acts "
            f"name an act, article or comma that is repealed or absent ({later:,} broke after the citing words were "
            f"written), and {texts:,} dates, deadlines and repeated words are wrong. Each one is a kernel theorem. "
            f"Reported apart: {rc.get('tier:cured', 0):,} references that a redirect clause saves, and {apart:,} "
            "in laws whose source gives only their original text or no status. Sources, method, samples and full "
            "tables: [`docs/regions.md`](docs/regions.md).\n"]


def main() -> None:
    counts = json.load(open(os.path.join(R, "counts.json")))
    faults = list(csv.DictReader(open(os.path.join(R, "faults.csv"))))
    cs = json.load(open(os.path.join(R, "cite-sample-verdicts.json")))
    fs = json.load(open(os.path.join(R, "faults-sample-verdicts.json")))
    cv_path = os.path.join(R, "codes-verdicts.json")
    cv = json.load(open(cv_path)) if os.path.exists(cv_path) else None
    sources = json.load(open(os.path.join(ROOT, "data", "sources.json")))
    build = open(os.path.join(R, "build-log.txt")).read() if os.path.exists(os.path.join(R, "build-log.txt")) else ""

    acts = counts["acts"]
    meta = {k: json.load(open(os.path.join(MODEL, f"{k}.json"))) for k in acts
            if os.path.exists(os.path.join(MODEL, f"{k}.json"))}
    models = {k: {art(a["label"]): a for a in m["articles"]} for k, m in meta.items()}
    n_acts = len(meta)
    n_suffixed = sum(1 for m in meta.values() for a in m["articles"] if any(a["desig"][1:]))
    total_articles = sum(a["articles"] for a in acts.values())
    cit = counts["citations"]
    codici = next(s for s in sources["sources"] if s["id"] == "codici")
    retrieved = codici["retrieved"][:10]

    rows = []
    for f in faults:
        if f["kind"] != "toRepealed":
            continue
        t = models[f["target_act"]].get(f["target_article"])
        rows.append((f, stub_of(t["text"]) if t else ""))
    dated = [(repeal_date(st), f, st) for f, st in rows if repeal_date(st)]
    year = max(d[0] for d, _, _ in dated) if dated else None
    recent = {}  # the repeals of the latest year, newest act first
    for d, f, st in sorted(dated, key=lambda x: x[0], reverse=True):
        if d[0] == year:
            recent.setdefault(repeal_act(st), []).append(f)

    L = []
    L.append("# Italian law in Lean\n")
    L.append(f"The Italian Constitution and the whole of Normattiva's *Codici* collection as Lean 4 values: {n_acts} acts, "
             "from the Codice civile and the Codice penale to the codes of procedure, the codes of the last thirty years "
             "and their implementing rules. Every article reference the extractor finds inside and between them is "
             "checked by the Lean kernel.\n")
    L += headline()
    L.append("This follows the method of Lexifina's formalization of US federal law and Richardson Dackam's "
             "formalization of Canadian federal law: official structured text becomes Lean data, and lists of "
             "faults are stated as theorems the kernel must prove. The code and data here are written from scratch "
             "for Italian sources.\n")

    L.append("## What is formalized\n")
    L.append("| Act | Enacted by | Text as of | Articles | Shown as repealed |\n|---|---|---|---:|---:|")
    for ctx, a in acts.items():
        asof = meta.get(ctx, {}).get("consolidated", "") if ctx not in ("cost", "cost-disp") else retrieved
        L.append(f"| {name(ctx)} | {enacted(ctx)} | {asof} | {fmt(a['articles'])} | {fmt(a['repealed'])} |")
    L.append(f"| **Total** | | | **{fmt(total_articles)}** | **{fmt(sum(a['repealed'] for a in acts.values()))}** |\n")
    L.append(f"Downloaded from Normattiva on {retrieved}: the *Codici* collection as one download of consolidated text in "
             f"AKN format ({codici['acts']} files; some hold more than one act, such as the two military penal codes or "
             "the annexes of the administrative and accounting procedure codes), and the Constitution article by "
             "article as in force that day. \"Text as of\" is the date Normattiva gives each consolidated text. "
             "Designations keep their full form: `2645-ter`, `648-ter.1`, `314/2`, `2212-septiesdecies`, `XIII`.\n")

    L.append("## How the checking works\n")
    L.append("1. **Structure.** Each act is a Lean list of articles in source order: designation "
             "(number, latin suffix rank, dot sub-number, slash index) and a repealed flag.")
    L.append("2. **References.** Each citation carries the cited designation and the position where the "
             "generator says it sits. The kernel looks up that position and compares. A citation that fails is "
             "reported as dangling only if the kernel also finds the designation nowhere in the target act, so a "
             "wrong position cannot fake a fault. Each shard states its exact fault lists as theorems proved by "
             "`decide +kernel`.")
    L.append("3. **Numbering.** For every act the kernel proves the designations strictly increase (no duplicates, "
             "no out-of-order articles) and that every `ter` has its `bis`, every `.2` its `.1`, or lists the "
             "exceptions as a theorem.\n")
    L.append("Citations in the old codes are mostly plain text, so they are **extracted by pattern** "
             "(\"articolo 52, secondo comma, del codice penale\", \"artt. 1120, 1121 e 1136\", \"articoli da 2 a 5\") "
             "and **resolved by proof**. The tagged AKN references are used where present and agree with the words. "
             "A citation is only attached to an act when the words in between are comma, letter or number "
             "qualifiers; anything less certain is set aside as unresolved rather than guessed.\n")
    L.append("The newer codes need a few more rules, each with tests: \"del codice\" in implementing rules means "
             "their parent code, and a bare number they lack is looked up there; citations inside a provision that "
             "amends or repeals another act, inside quotation marks, or in a bracketed source note are set aside; "
             "text written before a code was enacted does not cite it; a lettered list after \"del codice:\" belongs "
             "to that code.\n")
    ax = open(os.path.join(R, "axioms.txt")).read()
    n_thm = len(re.findall(r"^'", ax, re.M))
    other = set(re.findall(r"\[([^\]]*)\]", ax)) - {"propext"}
    L.append(f"No `sorry`, no `native_decide`, core Lean only (`v4.36.0`). Axiom audit of all {n_thm} theorems: "
             + ("only `propext`." if not other else f"axioms used: {', '.join(sorted(other | {'propext'}))}.") + "\n")

    L.append("## Results\n")
    L.append(f"- **{fmt(counts['checked_refs'])}** article references inside and between these {n_acts} acts were checked.")
    L.append(f"- **{counts['dangling']}** point to an article that does not exist (below).")
    L.append(f"- **{counts['toRepealed']}** point to an article Normattiva shows as repealed or replaced. "
             f"All are in [`results/faults.csv`](results/faults.csv).")
    if counts.get("historical"):
        hs = counts["historical"]
        L.append(f"- Not counted: **{fmt(cit['historical'])}** citations name a provision as it was, on purpose "
                 f"({counts['historical_of_repealed']} of them a repealed article), and are set aside as *historical*: "
                 + ", ".join(f"{n} {HISTORICAL.get(w, w)}" for w, n in sorted(hs.items(), key=lambda x: -x[1]))
                 + ". They are listed with their reason in [`results/historical.csv`](results/historical.csv); "
                 "the ones read one by one are in [`results/historical-readings.json`](results/historical-readings.json).")
    nb = counts["numbering"]
    gaps = sum(v["gaps"] for v in nb.values())
    L.append(f"- Numbering: {sum(v['order_breaks'] for v in nb.values())} order breaks and {gaps} suffix "
             f"gap{'s' if gaps != 1 else ''} across all acts ({fmt(n_suffixed)} articles carry a suffix or "
             f"sub-number; of the {fmt(sum(v['needs_pred'] for v in nb.values()))} that need a predecessor, "
             + ("all have one)." if not gaps else f"all but {gaps} have one)."))
    for a in counts["label_anomalies"]:
        L.append(f"- Source anomaly: {short(a['act'])} art. {art(a['article'])} is headed "
                 f"\"Art. {a['text_label']}.\" in its own text on Normattiva.")
    for a in counts.get("name_anomalies", []):
        L.append(f"- Source anomaly: Normattiva's file names {short(a['act'])} art. {art(a['article'])} "
                 f"\"art. {a['named']}\"; the article's own heading was followed.")
    L.append("")

    dangl = [f for f in faults if f["kind"] == "dangling"]
    notes = {(d["citing"], d["target"]): d["note"] for d in (cv or {}).get("dangling", [])}
    if dangl:
        L.append("### References to articles that do not exist\n")
        L.append("| Citing | Cites | What was found |\n|---|---|---|")
        for f in dangl:
            n = notes.get((f"{f['citing_act']} {art(f['citing_article'])}", f"{f['target_act']} {f['target_article']}"), "")
            L.append(f"| {short(f['citing_act'])} art. {art(f['citing_article'])} | {short(f['target_act'])} "
                     f"art. {f['target_article']} | {n} |")
        L.append("")
    if cv and cv.get("numbering"):
        L.append("### Numbering faults\n")
        for x in cv["numbering"]:
            L.append(f"- {name(x['act'])}: {x['fault']}. {x['note']}")
        L.append("")

    L.append("### References to repealed articles\n")
    rc_path = os.path.join(R, "redirect-check.json")
    rc = json.load(open(rc_path)) if os.path.exists(rc_path) else {}
    rcs = {c["act"]: c for c in rc.get("acts", [rc] if rc else [])}  # one check per repealing act
    if recent:
        L.append(f"**Left behind by the repeals of {year}.** {sum(len(v) for v in recent.values())} references "
                 f"still point to articles repealed in {year}.\n")
        for act, fl in recent.items():
            na = nice_act(act)
            para = f"*{na}* ({len(fl)} reference{'s' if len(fl) != 1 else ''})."
            c = rcs.get(na)
            if c and not c["general_redirect_clause"]:
                para += (f" That act has no general clause redirecting old references, so {'none of them is' if len(fl) > 1 else 'it is not'} "
                         f"saved by one (read by Claude in {c.get('read_in', 'its text')}; see "
                         "[`results/redirect-check.json`](results/redirect-check.json)).")
                for r in c["rows"]:
                    if "rewrote" in r["note"]:
                        c, t = r["citing"].split(" ", 1)[1], r["target"].split(" ", 1)[1]
                        para += (f" The decree wrote one of them itself: it rewrote art. {c} c.c. citing art. {t}, "
                                 "which it repealed in the same article.")
            else:
                para += (" Whether that act redirects old references with a general clause has not been checked; "
                         "if it does, these still work through it.")
            L.append(para + "\n")
            L.append("| Citing | Cites | Text |\n|---|---|---|")
            for f in fl:
                rng = " (via range)" if f["via_range"] == "yes" else ""
                L.append(f"| {short(f['citing_act'])} art. {art(f['citing_article'])} | "
                         f"{short(f['target_act'])} art. {f['target_article']}{rng} | "
                         f"...{f['citation_text'].split(' ', 1)[1][:90].rsplit(' ', 1)[0]}... |")
            L.append("")
    from collections import Counter
    pairs = Counter((f["citing_act"], f["target_act"]) for f, _ in rows)
    big = [(p, n) for p, n in pairs.most_common() if n >= 3]
    L.append(f"All {len(rows)} references to repealed articles, by act (pairs with fewer than 3 are summed in the "
             "last row; every row is in [`results/faults.csv`](results/faults.csv)):\n")
    L.append("| Citing act | Cites a repealed article of | References |\n|---|---|---:|")
    for (c, t), n in big:
        L.append(f"| {name(c)} | {'itself' if c == t else name(t)} | {n} |")
    rest = [(p, n) for p, n in pairs.items() if n < 3]
    if rest:
        L.append(f"| *{len(rest)} other pairs* | | {sum(n for _, n in rest)} |")
    L.append("")
    (c0, t0), n0 = pairs.most_common(1)[0]
    if acts[t0]["repealed"] == acts[t0]["articles"] and c0 != t0:
        whole = next((st for f, st in rows if f["target_act"] == t0), "")
        L.append(f"The largest group: {name(c0)} ({enacted(c0)}) still cites {name(t0)} ({enacted(t0)}), which "
                 f"Normattiva shows as repealed in full by {nice_act(repeal_act(whole))}; {n0} references. Transitional "
                 "rules may keep some of them meaningful; that was not checked.\n")
    L.append("\"Repealed\" here means Normattiva shows the article as repealed, replaced, or no longer provided "
             "after its book or title was rewritten. A repealing act may redirect old references with a general "
             "clause; only D.Lgs. 47/2026 has been checked for one. A citation of a range (\"articoli da 513 a "
             "517\") counts for every article in it and is marked in `results/faults.csv`.\n")

    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from readme_checks import section as further_checks
    L += further_checks()

    L.append("### How much to trust the extraction\n")
    L.append("Every check below was done by Claude, the AI model that built this project, not by a person. "
             "Have a lawyer spot-check a sample before relying on any result.\n")
    if cv:
        c2, pilot = cv["citation_samples"][-1], cv["citation_samples"][0]
        t2, t1 = cv["to_repealed_samples"][-1], cv["to_repealed_samples"][0]
        ch = t2.get("changed_after_draw", {})
        L.append(f"- Acts added from the *Codici* collection, citations: a random sample of {c2['total']} internal "
                 f"and cross-code citations (seed {c2['seed']}) was read against the text: **{c2['correct']} of "
                 f"{c2['total']} correct** (95% lower bound {c2['wilson95_lower']:.1%}). The causes of the "
                 f"{c2['total'] - c2['correct']} wrong ones were fixed after the draw, as was the one wrong citation "
                 f"of an earlier pilot of {pilot['read']}.")
        hv = cv.get("historical")
        if hv:  # the draw after the historical set-aside covers every act
            mv = hv["moved_out_of_toRepealed"]
            tp = cv["to_repealed_samples"][-2]
            L.append(f"- References to repealed articles: {t2['drawn']} of the {t2['pool_size']} now reported, from "
                     f"every act, were drawn at random (seed {t2['seed']}) and read: **{t2['confirmed']} of "
                     f"{t2['drawn']} confirmed** (95% lower bound {t2['wilson95_lower']:.1%}). Before the draw all "
                     f"{hv['reading']['read']} rows then reported were read in their clause; {len(mv)} left the count, "
                     f"each with a verdict: {sum(m['now'] == 'historical' for m in mv)} name the article on purpose "
                     f"(historical) and {sum(m['now'] != 'historical' for m in mv)} were wrong links, now fixed. "
                     f"Earlier draws on the added acts: {tp['confirmed']} of {tp['drawn']} confirmed (seed {tp['seed']}); "
                     f"the first, before the last fixes, found {t1['false']} false from {len(t1['false_causes'])} "
                     "causes (a table of contents read as citations, provisions that repeal other acts, a source "
                     f"note), all fixed with tests. All {len(dangl)} references to missing articles and all "
                     f"{len(cv['numbering'])} numbering faults were read too. "
                     "See [`results/codes-verdicts.json`](results/codes-verdicts.json).")
        else:
            L.append(f"- Acts added, references to repealed articles: {t2['drawn']} of the {t2['pool_size']} reported "
                     f"were drawn at random (seed {t2['seed']}): **{t2['confirmed']} of {t2['drawn']} confirmed** (95% "
                     f"lower bound {t2['wilson95_lower']:.1%}). A first draw of {t1['drawn']}, before the last fixes, "
                     f"found {t1['false']} false, from {len(t1['false_causes'])} causes (a table of contents read as "
                     "citations, provisions that repeal other acts, a source note), all fixed with tests. "
                     + (f"Since the draw the fixes added {len(ch['added']) + ch.get('added_by_later_fixes', {}).get('count', 0)} "
                        f"rows and removed {len(ch['removed'])} false one; each was read. " if ch else "")
                     + f"All {len(dangl)} references to missing articles and all {len(cv['numbering'])} numbering faults "
                     "were read too. See [`results/codes-verdicts.json`](results/codes-verdicts.json).")
    L.append(f"- First release (Constitution, preleggi, c.c., c.p.), citations: a random sample of {cs['total']} "
             f"extracted internal and cross-code citations (seed {cs['seed']}) was read against the text: "
             f"**{cs['correct']} of {cs['total']} correct** (95% lower bound {cs['wilson95_lower']:.1%}). "
             f"All {cs['total']} are still checked the same way, and each of the "
             f"{sum(a['count'] for a in cs.get('added_by_fixes', []))} citations the review fixes added was read too. "
             "See [`results/cite-sample-verdicts.json`](results/cite-sample-verdicts.json).")
    L.append(f"- First release, faults: {'all ' + str(fs['of']) if fs['drawn'] == fs['of'] else str(fs['drawn']) + ' of the ' + str(fs['of'])} "
             f"reported faults were re-read: **{fs['confirmed']} of {fs['drawn']} confirmed**, and all are still "
             "reported. See [`results/faults-sample-verdicts.json`](results/faults-sample-verdicts.json).")
    lf_path = os.path.join(R, "list-fix-verdicts.json")
    if os.path.exists(lf_path):
        lf = json.load(open(lf_path))
        e, sm, nf = lf["effect"], lf["sample"], lf["new_faults"]
        L.append(f"- Lists that go on after a comma list (\"articoli 22, commi 3 e 4, e 22-bis\"): reading them added "
                 f"{fmt(e['added'])} citations ({fmt(e['checked_added'])} checked), lost none and changed no target. "
                 f"A random sample of {sm['drawn']} of the newly checked ones (seed {sm['seed']}) was read: "
                 f"**{sm['correct']} of {sm['drawn']} correct** (95% lower bound {sm['wilson95_lower']:.1%}); every one "
                 f"added in the first release's acts was read too. All {nf['of']} references to repealed articles it "
                 f"added were read: **{nf['confirmed']} confirmed**. "
                 "See [`results/list-fix-verdicts.json`](results/list-fix-verdicts.json).")
    L.append("- Faults were read against the same Normattiva text the pipeline parsed, so these checks confirm the "
             "citations and the parsing, not the repeals themselves.")
    L.append(f"- Set aside, not checked: {fmt(cit['outsideCorpus'])} citations of other acts and "
             f"{fmt(cit['unresolved'])} unresolved ones (another act is named but not recognised, the wording "
             "is vague, or the citation sits in a provision that amends another act), listed in "
             "[`results/outside-corpus.csv`](results/outside-corpus.csv).\n")

    import sys  # citations of other laws (tools/generate_cited.py)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import readme_cited
    cited = readme_cited.section(short)
    if cited:
        L += cited[:1] + [f"These are the citations that all {n_acts} acts make of laws outside the *Codici* "
                          "collection; their citations of acts in the collection are checked with the codes above.\n"]
        L += cited[1:]

    src = open(os.path.join(ROOT, "ItLaw", "Rules", "Legittima.lean")).read()
    rows_r = re.findall(r'article := "(\d+)", family := ⟨(\w+), \.(\w+), (\w+)⟩, kids := (\d+), spouse := (\d+), '
                        r'asc := (\d+),\s*quote := "([^"]*)"', src)
    if rows_r:
        L.append("## A rules slice: forced heirship\n")
        L.append("[`ItLaw/Rules/Legittima.lean`](ItLaw/Rules/Legittima.lean) encodes the shares the Codice civile "
                 "reserves to spouse, children and ascendants (artt. 537-544), in twelfths of the estate. Every row "
                 "quotes its article, and `tools/check_quotes.py` checks each quote is Normattiva's exact text.\n")
        L.append("| Survivors | Children | Spouse | Ascendants | Free to dispose | Art. |\n|---|---:|---:|---:|---:|---|")
        kidw = {"none": "", "one": "one child", "many": "two or more children"}
        for art_no, sp, k, a, kk, ss, aa, q in rows_r:
            who = ", ".join(x for x in (("spouse" if sp == "true" else ""), kidw[k], ("ascendants" if a == "true" else "")) if x)
            free = 12 - int(kk) - int(ss) - int(aa)
            L.append(f"| {who} | {kk}/12 | {ss}/12 | {aa}/12 | {free}/12 | {art_no} |")
        L.append("")
        L.append("Proved for every family: the reserved shares never exceed the estate, and the testator can always "
                 "freely dispose of at least a quarter, which is reached with a spouse and two or more children, or with a spouse and ascendants. "
                 "Not modelled: rights of habitation (art. 540, second paragraph), the separated spouse (art. 548), "
                 "representation (art. 536, third paragraph).\n")
    L += state_section()
    L += regional_section()
    L.append("## Limits\n")
    L.append("- \"Repealed\" means Normattiva shows the article as repealed. Some references may still work through "
             "a general redirect clause in the repealing act (\"ogni richiamo a ... si intende riferito a ...\") or "
             "through transitional rules; for the codes above only D.Lgs. 47/2026 has been checked for one (it has "
             "none). The state and regional runs read the redirect clauses (docs/state.md, docs/regions.md).")
    L.append("- The acts added from the *Codici* collection were judged on random samples, not read in full.")
    L.append("- Recall of the citation extractor is not measured. Relative references (\"articolo precedente\", "
             "\"medesimo articolo\") are not handled.")
    if os.path.exists(os.path.join(R, "checks", "counts.json")):
        L.append("- Comma-level references are checked where the comma count can be read with confidence (see "
                 "Further checks); letter-level references (\"lettera c)\") are not checked yet.")
    else:
        L.append("- Checks stop at article level. Commi in the old codes are not marked up reliably, so comma-level "
                 "references are recorded but not checked.")
    L.append("- The text is Normattiva's free consolidated text, which is not the authentic text "
             "(only the Gazzetta Ufficiale is).\n")

    L.append("## Reproduce\n")
    L.append("```sh\npython3 -I tools/fetch.py      # download sources, record hashes in data/sources.json\n"
             "python3 -I tools/akn.py        # parse into data/model/\npython3 -I tools/cite.py       # extract citations\n"
             "python3 -I tools/generate.py   # write Gen/** and results/**\n"
             "python3 -I tools/gen_checks.py # write GenChecks/** and results/checks/**\n"
             "python3 -I tools/cited.py      # list the other laws the acts cite\n"
             "python3 -I tools/fetch_cited.py    # download those laws\n"
             "python3 -I tools/fetch_held.py     # the acts under the numbers of citations with wrong details\n"
             "python3 -I tools/akn_cited.py      # parse them\n"
             "python3 -I tools/generate_cited.py # write Cited/** and results/cited*\n"
             "lake build                     # the kernel checks the codes and the laws they cite\n"
             "lake env lean Audit.lean       # axiom audit\nlake env lean AuditChecks.lean  # axiom audit of the further checks\n"
             "lake env lean AuditCited.lean  # axiom audit of the cited laws\n"
             "python3 -I tools/fetch_state.py --years 1861-2026           # every state act: yearly exports, text in force\n"
             "python3 -I tools/fetch_state.py --mode O3 --years 1943-2026 # acts repealed in full, original text\n"
             "python3 -I tools/fetch_collections.py                       # Normattiva's ready-made collections (the old years)\n"
             "python3 -I tools/state/parse.py --jobs 4                    # parse into data/model/state/\n"
             "python3 -I tools/state/parse.py --mode O3 --jobs 4          # the same for the acts repealed in full\n"
             "python3 -I tools/state/index.py                             # one index of every act, article and comma\n"
             "python3 -I tools/state/refs.py --jobs 4                     # read and judge every reference\n"
             "python3 -I tools/state/texts.py --jobs 4                    # dates, deadlines, words written twice\n"
             "python3 -I tools/state/findings.py                          # classify the findings\n"
             "python3 -I tools/state/vigenza.py                           # repeals dated before the citing act: read the text in force on its date\n"
             "python3 -I tools/state/findings.py                          # again, with those readings (data/state-vigenza.json)\n"
             "python3 -I tools/state/gen_lean.py                          # write StateGen/** and results/state/**\n"
             "lake build StateGen                                         # every state act, built on its own (docs/state.md)\n"
             "lake env lean AuditState.lean > results/state/axioms.txt    # axiom audit of the state acts\n"
             "python3 -I tools/state/report.py --write                    # the numbers in docs/state.md\n"
             "python3 -I tools/regions/<region>.py fetch && ... convert   # each Region's source (docs/regions.md, Sources)\n"
             "python3 -I tools/regions/region_index.py                    # one index of every regional act\n"
             "python3 -I tools/regions/region_refs.py                     # read and judge every regional reference\n"
             "python3 -I tools/regions/region_findings.py                 # classify them\n"
             "python3 -I tools/regions/region_texts.py                    # dates, deadlines, words written twice\n"
             "python3 -I tools/regions/region_gen_lean.py                 # write RegionGen/** and results/regions/**\n"
             "lake build RegionGen && lake env lean AuditRegions.lean > results/regions/axioms.txt\n"
             "python3 -I tools/regions/region_report.py --write           # the numbers in docs/regions.md\n"
             "python3 -m pytest -q tests\n```\n")
    if build:
        L.append("Build times are in [`results/build-log.txt`](results/build-log.txt).\n")

    L.append("## Sources and licence\n")
    L.append(sources["attribution"] + "\n")
    L.append("Code licence: not chosen yet.\n")
    with open(os.path.join(ROOT, "README.md"), "w") as f:
        f.write("\n".join(L))


if __name__ == "__main__":
    main()
