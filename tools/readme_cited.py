"""README section for the acts the corpus cites. Every number comes from a results file.

readme.py calls section(short) and appends the lines it returns; short(key) names a citing act.
"""
import csv
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")
SHORT = {"cc": "c.c.", "cp": "c.p.", "cost": "Cost.", "preleggi": "prel."}
TOP_ACTS = 25  # rows of the acts table; the rest are in results/cited-acts.csv
ALL_FAULTS = 60  # up to this many findings are listed one by one
KIND = {"toRepealed": "repealed", "annexOnly": "in the annex", "dangling": "no such article"}


def _art(label: str) -> str:
    return label.replace(" ", "-")


def _load(name: str):
    p = os.path.join(R, name)
    if not os.path.exists(p):
        return None
    return json.load(open(p)) if name.endswith(".json") else list(csv.DictReader(open(p)))


def finding(f: dict) -> tuple:
    """What a row of cited-faults.csv says, as cited-verdicts.json writes it: its kind, the citing article and the
    one it cites. The number of a row is no name for it: it moves when a citation is added before it (#27)."""
    return f["kind"], f"{f['citing_act']} {f['citing_article']}", f"{f['cited_act']} art. {f['cited_article']}"


def notes_of(verdicts: dict):
    """The note of the reading of a row of cited-faults.csv, or ""."""
    notes = {(r["kind"], r["citing"], r["cites"]): r.get("note", "") for r in verdicts.get("faults", {}).get("rows", [])}
    return lambda f: notes.get(finding(f), "")


def _n(x: int, one: str, many: str) -> str:
    return f"{x:,} {one if x == 1 else many}"


def section(short=None) -> list:
    short = short or (lambda k: SHORT.get(k, k))
    c = _load("cited-counts.json")
    if not c:
        return []
    acts = _load("cited-acts.csv") or []
    faults = _load("cited-faults.csv") or []
    v = _load("cited-verdicts.json") or {}
    rc = _load("cited-redirect-check.json")
    sa = c["set_aside"]
    note = notes_of(v)
    L = ["## Citations of other laws\n",
         f"The codes also cite articles of {c['acts']:,} other state acts: laws, decree-laws, legislative decrees, "
         "presidential and royal decrees. Each act is identified from the words of the citation (type, date and "
         "number, or the decree a *testo unico* was enacted by), downloaded from Normattiva's open-data API as "
         "consolidated AKN text, and parsed into the same article model. When a decree only approves an annexed text "
         "(the TULPS, the legge fallimentare), its citations mean the annexed text. The cited acts form a second "
         "Lean corpus, `Cited.corpus`, checked by the same kernel functions, with the fault lists stated as theorems "
         "proved by `decide +kernel` ([`Cited/Refs.lean`](Cited/Refs.lean)).\n",
         f"- **{c['cited_refs']:,}** citations of these acts were checked, against {c['articles']:,} articles.",
         f"- **{c['dangling']:,}** name an article that does not exist in the cited act.",
         f"- **{c['toRepealed']:,}** name an article Normattiva shows as repealed.",
         f"- **{c['annexOnly']:,}** name the decree for an article of the text it annexes: imprecise wording, not a "
         "broken reference. The kernel proves both halves: absent from the decree's own articles, present in the annex.",
         f"- Not checked here: {_n(sa['code'], 'citation names', 'citations name')} an act of the *Codici* collection "
         "that the main extractor set aside (they are in [`results/outside-corpus.csv`](results/outside-corpus.csv)), "
         f"{_n(sa['set_aside'], 'citation names', 'citations name')} an act that is not a state law or decree (EU "
         f"acts, treaties, regional laws, ministerial decrees) or an article that the cited act's file does not set out "
         "as an article (an article of a treaty the law ratifies, or of a decree-law that a law of one article "
         f"converts), {sa['unresolved']:,} name no act the resolver can identify, and "
         f"{sa.get('historical', 0):,} name a provision that is gone on purpose: they are in a comma that repeals or "
         "amends it, in quoted words, in a clause redirecting old references or in a source note, or the citing code "
         "itself repealed the article (a transitional reference to the regime it replaced). Each is "
         "listed with its reason in [`results/cited-set-aside.csv`](results/cited-set-aside.csv).\n"]
    if c.get("not_fetched"):
        nf = c["not_fetched"]
        below = set(nf) <= {x["cited"] for x in c.get("wrong_details") or []}
        L[-1] = L[-1].rstrip("\n") + (f" {_n(len(nf), 'act', 'acts')} could not be downloaded from Normattiva "
                                      f"under the cited type and date ({', '.join(nf[:6])}{', ...' if len(nf) > 6 else ''}"
                                      "); their citations are in the same file"
                                      + (", and what is wrong in them is proved below.\n" if below else ".\n"))
    wd, wn = c.get("wrong_details") or [], c.get("wrong_details_noted") or []

    def who(x):
        return ", ".join(f"{short(t.split(' ', 1)[0])} art. {_art(t.split(' ', 1)[1])}" for t in x["citing"]) or "?"

    def named(x):
        return x["cited"] + (f" dated {x['cited_date']}" if x["cited_date"] else "")
    if wd:
        L.append(f"{_n(len(wd), 'act', 'acts')} that the codes cite {'is' if len(wd) == 1 else 'are'} named by a type "
                 "or a date that the act Normattiva holds under the same number and year does not have: the citation's "
                 "details are wrong. Each held act was downloaded like the cited acts, and the kernel compares its "
                 "identity, read from its URN, with the one the citation's words give ([`Cited/Details.lean`]"
                 "(Cited/Details.lean), theorem `wrong`). The comparison rests on one assumption: the official "
                 "collection numbers acts in a single series per year (laws, decree-laws, legislative decrees and "
                 "regulations alike), so number and year name one act. It holds for each of these: Normattiva's "
                 "search on the number and year finds exactly one act (theorem `oneActEach`, from the answers "
                 "recorded in [`data/sources-held.json`](data/sources-held.json)).\n")
        meant = {(r["cited"], tuple(r["citing"])): r["meant"] for r in (v.get("wrong_details") or {}).get("rows", [])
                 if r.get("meant")}
        for x in wd:
            m = meant.get((x["cited"], tuple(x["citing"])))
            L.append(f"- {who(x)}: {named(x)}; the act under that number and year is the {x['normattiva']}: wrong "
                     f"{' and '.join(x['mismatch'])}." + (f" Read by Claude, not proved: the code most likely means "
                                                          f"the {m}." if m else ""))
        L.append("")
    if wn:
        L.append(f"Noted, not proved: {_n(len(wn), 'citation names', 'citations name')} an act Normattiva does not hold "
                 "under the cited type and date, without data to prove what is wrong:\n")
        for x in wn:
            L.append(f"- {who(x)}: {named(x)} ({x['reason']}).")
        L.append("")
    if faults:
        shown = faults if len(faults) <= ALL_FAULTS else [f for f in faults if note(f)]
        if len(shown) < len(faults):
            L.append(f"The {len(shown)} findings below carry a note from the reading; all {len(faults):,} are in "
                     "[`results/cited-faults.csv`](results/cited-faults.csv).\n")
        if shown:
            L.append("| id | Citing | Cites | Kind | What was found |\n|---:|---|---|---|---|")
            for f in shown:
                L.append(f"| C{f['id']} | {short(f['citing_act'])} art. {_art(f['citing_article'])} "
                         f"| {f['cited_act']} art. {f['cited_article']} | {KIND[f['kind']]} "
                         f"| {note(f)} |")
            L.append("")
    if rc:
        for a in rc["acts"]:
            verdict = ("has a general clause redirecting references to what it repealed"
                       if a["general_redirect_clause"] else "has no general clause redirecting references")
            L.append(f"- {a['act']} {verdict} ({a['where']}).")
        L.append("\nThese repealing acts were read by Claude in Normattiva's text; see "
                 "[`results/cited-redirect-check.json`](results/cited-redirect-check.json).\n")
    tc = c["tag_conflicts"]
    if tc:
        L.append(f"Normattiva's own link disagrees with the words in {_n(len(tc), 'citation', 'citations')}; the words "
                 "were followed" + (f" (the first 10 below, all in [`results/cited-counts.json`](results/cited-counts.json))"
                                    if len(tc) > 10 else "") + ":\n")
        for t in tc[:10]:
            cit, art = t["citing"].split(" ", 1)
            L.append(f"- {short(cit)} art. {_art(art)}: the text cites art. {t['article']} of "
                     f"{t['text_act']}, the link points to `{t['tag_act']}`.")
        L.append("")
    nb = c["numbering"]
    ob = {k: x["order_breaks"] for k, x in nb.items() if x["order_breaks"]}
    gp = {k: x["gaps"] for k, x in nb.items() if x["gaps"]}
    n_ob, n_gp = sum(len(x) for x in ob.values()), sum(len(x) for x in gp.values())
    num = (f"Numbering of the cited acts, proved the same way as for the codes: {n_ob:,} order breaks and {n_gp:,} "
           "suffix gaps" + (" (" + "; ".join(f"{k}: {', '.join(x)}" for k, x in {**ob, **gp}.items()) + ")"
                            if 0 < n_ob + n_gp <= 12 else ", listed in [`results/cited-counts.json`](results/cited-counts.json)"
                            if n_ob + n_gp else "") + ".")
    an = c["label_anomalies"]
    if an:
        num += (f" {len(an):,} article designations do not fit the four-part model ("
                + ", ".join(f"{a['act']} {a['num'].strip().rstrip('.')}" for a in an[:8])
                + (", ..." if len(an) > 8 else "") + ") and are left out"
                + ("." if c.get("anomalies_cited") else "; no citation names them."))
    L.append(num + "\n")
    s, fv = v.get("sample"), v.get("faults")
    if s and fv:
        wrong = s["drawn"] - s["correct"]
        L.append(f"Checked by Claude, not by a person: a random sample of {s['drawn']} checked citations (seed "
                 f"{s['seed']}) was read against the citing text and the cited article: **{s['correct']} of "
                 f"{s['drawn']} correct** (right act, right article; 95% lower bound {s['wilson95_lower']:.1%})"
                 + (f"; the {wrong} wrong ones are explained in the verdicts file" if wrong else "")
                 + f". {'All ' + format(fv['of'], ',') if fv['read'] == fv['of'] else format(fv['read'], ',') + ' of the ' + format(fv['of'], ',')} "
                 f"findings were re-read against the downloaded text: **{fv['confirmed']:,} of {fv['read']:,} "
                 "confirmed**. See [`results/cited-verdicts.json`](results/cited-verdicts.json).\n")
    top = sorted(acts, key=lambda a: -int(a["citations"]))[:TOP_ACTS]
    if len(top) < len(acts):
        L.append(f"The {len(top)} most cited of the {len(acts):,} texts (the {c['acts']:,} acts and their annexes); all are in "
                 "[`results/cited-acts.csv`](results/cited-acts.csv).\n")
    L.append("| Act | Part | Articles | Repealed | Citations | Consolidated to |\n|---|---|---:|---:|---:|---|")
    for a in top:
        d = a["consolidated_to"]
        d = f"{d[:4]}-{d[4:6]}-{d[6:]}" if d else "?"
        L.append(f"| {a['act']} | {a['part']} | {a['articles']} | {a['repealed']} | {a['citations']} | {d} |")
    L.append("")
    return L
