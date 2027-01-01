"""Write the front page, in English (README.md) and in Italian (README.it.md), with its pictures, and
CITATION.cff, which GitHub reads for its "Cite this repository" button.

Every number comes from a file under results/ or data/. The full reports are docs/codes.md
(tools/codes_doc.py), docs/state.md (tools/state/report.py) and docs/regions.md
(tools/regions/region_report.py); this page only gathers their headline numbers.

  python3 -I tools/readme.py          write README.md, README.it.md, REPRODUCE.md, CITATION.cff, assets/
  python3 -I tools/readme.py --check  exit 1 if any of them differs from what would be written
"""
import collections
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
R = os.path.join(ROOT, "results")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "regions"))
import charts  # noqa: E402
import region_report  # noqa: E402  (the Region of a citing act, and the Regions' names)

csv.field_size_limit(1 << 30)

MONTHS = {"en": ["January", "February", "March", "April", "May", "June", "July", "August", "September",
                 "October", "November", "December"],
          "it": ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre",
                 "ottobre", "novembre", "dicembre"]}
KIND = {"legge": "L.", "decreto.legge": "D.L.", "decreto.legislativo": "D.Lgs.",
        "decreto.del.presidente.della.repubblica": "D.P.R.", "regio.decreto": "R.D.",
        "regio.decreto.legge": "R.D.L.", "regio.decreto.legislativo": "R.D.Lgs.",
        "decreto.legislativo.luogotenenziale": "D.Lgs.Lgt.", "decreto.luogotenenziale": "D.Lgt.",
        "decreto.del.presidente.del.consiglio.dei.ministri": "D.P.C.M.", "decreto": "D.M."}

# the fault kinds, in the order the state and regional reports use
KINDS = ["act-repealed", "article-repealed", "article-missing", "comma-repealed", "comma-missing"]
KIND_NAME = {
    "en": {"act-repealed": "cites an act repealed in full", "article-repealed": "cites a repealed article",
           "article-missing": "cites an article the act never had", "comma-repealed": "cites a repealed comma",
           "comma-missing": "cites a comma the article does not have",
           "date": "impossible date", "deadline": "deadline already past on the day it was published",
           "repeat": "word written twice", "repeat-group": "group of words written twice",
           "citedate": "cites an act by a date that is not the act's", "noact": "cites an act that does not exist"},
    "it": {"act-repealed": "rinvia a un atto abrogato per intero", "article-repealed": "rinvia a un articolo abrogato",
           "article-missing": "rinvia a un articolo che l'atto non ha mai avuto",
           "comma-repealed": "rinvia a un comma abrogato", "comma-missing": "rinvia a un comma che l'articolo non ha",
           "date": "data impossibile", "deadline": "termine già scaduto il giorno della pubblicazione",
           "repeat": "parola scritta due volte", "repeat-group": "gruppo di parole scritto due volte",
           "citedate": "cita un atto con una data che non è la sua", "noact": "cita un atto che non esiste"},
}


# the tiers reported apart, in the order of docs/regions.md (tools/regions/region_report.APART)
TIERS = ["own repeal", "status not given", "original text", "cured", "spent", "expired", "named on purpose",
         "repeal in doubt", "lapsed", "probable", "unconfirmed"]
TIER_NAME = {
    "en": {"own repeal": "own repeal: the citing law itself repealed what it names, as a transitional or saving rule",
           "status not given": "status not given: the citing law's source does not say whether it is still in force",
           "original text": "original text: the citing law is in force, but its source gives only its original text",
           "cured": "cured: a clause of the law redirects the reference",
           "spent": "spent: a figure of a budget law for a year gone by, or a spending rule for years gone by",
           "expired": "expired: a rule that has run its course, such as a term gone by, a law about one municipality or "
                      "a rule for a time that is over, read one by one",
           "named on purpose": "named on purpose: a sentence that names the old law knowingly, for what was done under it, "
                               "because it is gone, to keep it in force or to explain it, read one by one",
           "repeal in doubt": "repeal in doubt: the source's note, or the act that repeals, shows the cited law repealed "
                              "only in part, on a condition, or not for the citing law",
           "lapsed": "lapsed: the cited decree-law lapsed unconverted",
           "probable": "probable: Normattiva lists the state act as repealed but serves it as in force",
           "unconfirmed": "unconfirmed: the article or comma is absent, but a reading did not confirm the reference "
                          "is wrong"},
    "it": {"own repeal": "abrogazione propria: la legge che cita ha abrogato essa stessa ciò che nomina, come norma "
                         "transitoria o di salvezza",
           "status not given": "stato non indicato: la fonte della legge che cita non dice se è ancora in vigore",
           "original text": "testo originario: la legge che cita è in vigore, ma la fonte ne dà solo il testo originario",
           "cured": "sanati: una clausola della legge reindirizza il rinvio",
           "spent": "esauriti: una cifra di una legge di bilancio per un anno passato, o una norma di spesa per anni "
                    "passati",
           "expired": "scaduti: una norma che non ha più nulla da regolare, come un termine scaduto, una legge su un solo "
                      "Comune o una norma temporanea il cui tempo è passato, letta una per una",
           "named on purpose": "citati di proposito: una frase che nomina la legge vecchia sapendo che è vecchia, per ciò "
                               "che si è fatto in base a essa, perché non c'è più, per tenerla in vigore o per spiegarla, "
                               "letta una per una",
           "repeal in doubt": "abrogazione incerta: la nota della fonte, o l'atto che abroga, mostra la legge citata "
                              "abrogata solo in parte, sotto condizione, o non per la legge che cita",
           "lapsed": "decaduti: il decreto-legge citato è decaduto senza conversione",
           "probable": "probabili: Normattiva indica l'atto statale come abrogato ma lo serve come vigente",
           "unconfirmed": "non confermati: l'articolo o il comma manca, ma la lettura non ha confermato che il rinvio "
                          "sia sbagliato"},
}


def gaps(regions, lang):
    """One sentence on what the regional sources lack, from results/regions/coverage.csv."""
    E = lang == "en"
    out = []
    for g in sorted(regions, key=lambda g: g["name"]):
        bits = []
        if not g["text_laws"]:
            bits.append("without article text" if E else "senza testo degli articoli")
        else:
            first, last = int(g["first"] or 0), int(g["last"] or 0)
            if first >= 1980 and last and last <= 2020:
                bits.append(f"{first}-{last}")
            elif first >= 1980:
                bits.append(f"from {first}" if E else f"dal {first}")
            elif last and last <= 2020:
                bits.append(f"to {last}" if E else f"fino al {last}")
            for years, least, en, it in ((g["empty"], 3, "no laws in", "nessuna legge negli anni"),
                                         (g["textless"], 10, "no text for the laws of", "nessun testo per le leggi degli anni")):
                runs = [e.strip() for e in (years or "").split(",") if e.strip()]
                if sum(int(e.split("-")[1]) - int(e.split("-")[0]) + 1 if "-" in e else 1 for e in runs) >= least:
                    bits.append(f"{en if E else it} {(' and ' if E else ' e ').join(runs)}")
        if bits:
            out.append(f"{g['name']} {', '.join(bits)}")
    if E:
        return "Gaps in the sources (`results/regions/coverage.csv`): " + "; ".join(out) + "."
    return "Lacune delle fonti (`results/regions/coverage.csv`): " + "; ".join(out) + "."


def n(x, lang):
    """1,234 in English, 1.234 in Italian."""
    s = f"{x:,}"
    return s.replace(",", ".") if lang == "it" else s


def pct(x, lang):
    s = f"{x * 100:.1f}%"
    return s.replace(".", ",") if lang == "it" else s


def sample_note(D, X, lang):
    """The second paragraph of the headline: how many of the state references a sample read one by one by
    Claude found to be errors to fix (results/state/sample.json, docs/state.md "Which faults are errors to fix")."""
    s = D["sample"]
    # the confirmed rows of the sample still in the fault tier, set against the tier the headline counts (sample.now)
    w = s["now"]
    c, a = w["shares"]["confirmed"], w["shares"]["confirmed, rule still applied"]
    every = c["k"] == s["verdicts"]["confirmed"]
    N = lambda x: n(int(round(x, -2)), lang)  # noqa: E731
    P = lambda x: pct(x, lang)  # noqa: E731
    link = "docs/state.md#which-faults-are-errors-to-fix"
    if lang == "en":
        return (f"> Not every one is an error to fix. A random sample of {s['n']} of the state references was read one "
                f"by one by Claude (an AI) against Normattiva's text in force on {day(s['read_on'], lang)}. "
                f"{s['verdicts']['confirmed']} were broken references in a rule that still has legal effect, "
                + ("all of them" if every else f"{c['k']} of them") + " still in the count above: about "
                f"{N(c['estimate'])} of the {n(X['state_faults'], lang)} ({N(c['estimate_low'])}-{N(c['estimate_high'])}), "
                f"or {P(c['of_tier'])} (95% interval {P(c['of_tier_low'])}-{P(c['of_tier_high'])}). "
                "References found after the sample was drawn are in that total and not in the estimate, which is on the "
                "low side. "
                f"About {N(a['estimate'])} of them are in rules still applied today, the others in rules overtaken in "
                "practice. Most of the rest sit in a rule that has spent its effect: a deadline gone by, a one-off "
                "measure, a closed set of past cases. The regional references have not been sampled. "
                f"[How the sample was read]({link}).")
    return (f"> Non tutti sono errori da correggere. Un campione casuale di {s['n']} rinvii statali è stato letto uno per "
            f"uno da Claude (un'IA) sul testo vigente di Normattiva il {day(s['read_on'], lang)}. "
            f"{s['verdicts']['confirmed']} erano rinvii rotti in una norma che ha ancora effetti giuridici, "
            + ("tutti" if every else f"{c['k']} dei quali") + " ancora nel conteggio qui sopra: circa "
            f"{N(c['estimate'])} dei {n(X['state_faults'], lang)} ({N(c['estimate_low'])}-{N(c['estimate_high'])}), "
            f"cioè il {P(c['of_tier'])} (intervallo al 95%: {P(c['of_tier_low'])}-{P(c['of_tier_high'])}). "
            "I rinvii trovati dopo l'estrazione del campione sono in quel totale e non nella stima, che quindi è per "
            "difetto. "
            f"Di questi, circa {N(a['estimate'])} stanno in norme applicate ancora oggi, gli altri in norme superate nei "
            "fatti. La maggior parte degli altri rinvii sta in una norma che ha esaurito i suoi effetti: un termine scaduto, "
            "un provvedimento una tantum, un insieme chiuso di casi passati. I rinvii regionali non sono stati "
            f"campionati. [Come è stato letto il campione]({link}) (in inglese).")


def act_name(urn, lang):
    """"decreto.legge:2008-06-25;112" -> "D.L. 25 giugno 2008, n. 112"; a regional law -> "l.r. Marche ..."."""
    m = re.match(r"([a-z.]+):(\d{4})-(\d\d)-(\d\d);(\w+)", urn or "")
    if not m:
        return urn
    kind, y, mo, d, num = m.groups()
    date = f"{int(d)} {MONTHS['it'][int(mo) - 1]} {y}"
    reg = re.match(r"legge\.regionale\.(.+)", kind)
    if reg:
        name = region_report.NAMES.get(reg.group(1).replace(".", "-"), reg.group(1).title())
        return f"l.r. {name} {date}, n. {num}"
    prov = re.match(r"legge\.provinciale\.provincia\.(.+)", kind)
    if prov:
        return f"l.p. {prov.group(1).title()} {date}, n. {num}"
    return f"{KIND.get(kind, kind)} {date}, n. {num}"


def day(iso, lang):
    y, m, d = iso[:10].split("-")
    return f"{int(d)} {MONTHS[lang][int(m) - 1]} {y}"


TAX_CODES = "2027-01-01"  # the day the eight tax codes of 2024-2026 took the place of the old acts


def days(a, b, lang):
    """"9 and 10 December 2026", "9 e 10 dicembre 2026"; one date when both are the same day."""
    if a == b:
        return day(a, lang)
    ya, ma, da = a.split("-")
    if ya == b[:4] and ma == b[5:7]:
        return f"{int(da)} {'and' if lang == 'en' else 'e'} {day(b, lang)}"
    return f"{day(a, lang)} {'and' if lang == 'en' else 'e'} {day(b, lang)}"


def rows_of(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def theorems(path):
    """The theorems an axiom file names. A line of an audit is a name between quotes and what the theorem
    depends on. A name may end in a prime, so it runs to the last quote before those words."""
    names = []
    with open(path) as f:
        for line in f:
            if line.startswith("'"):
                end = max(line.rfind(tail) for tail in ("' depends on axioms:", "' does not depend on any axioms"))
                if end < 2:
                    raise ValueError(f"{path}: not a line of an axiom audit: {line.rstrip()!r}")
                names.append(line[1:end])
    return names


def load():
    """Everything the page says, as numbers."""
    D = {}
    D["codes"] = json.load(open(os.path.join(R, "counts.json")))
    D["checks"] = json.load(open(os.path.join(R, "checks", "counts.json")))
    D["cited"] = json.load(open(os.path.join(R, "cited-counts.json")))
    D["sc"] = json.load(open(os.path.join(R, "state", "counts.json")))
    D["rc"] = json.load(open(os.path.join(R, "regions", "counts.json")))
    D["sv"] = json.load(open(os.path.join(R, "state", "verdicts.json")))["categories"]
    D["rv"] = json.load(open(os.path.join(R, "regions", "verdicts.json")))["categories"]
    D["sf"] = rows_of(os.path.join(R, "state", "findings.csv"))
    D["sample"] = json.load(open(os.path.join(R, "state", "sample.json")))
    D["rf"] = rows_of(os.path.join(R, "regions", "findings.csv"))
    D["st"] = rows_of(os.path.join(R, "state", "text-faults.csv"))
    D["rt"] = rows_of(os.path.join(R, "regions", "text-faults.csv"))
    D["sd"] = rows_of(os.path.join(R, "state", "cited-dates.csv"))
    D["citations"] = json.load(open(os.path.join(R, "citations", "counts.json")))
    D["thm_names"] = {k: theorems(os.path.join(R, *p)) for k, p in
                      {"codes": ("axioms.txt",), "cited": ("cited-axioms.txt",), "checks": ("checks", "axioms.txt"),
                       "state": ("state", "axioms.txt"), "regions": ("regions", "axioms.txt")}.items()}
    D["thm"] = {k: len(names) for k, names in D["thm_names"].items()}
    src = json.load(open(os.path.join(ROOT, "data", "sources.json")))
    D["attribution"] = src["attribution"]
    D["codes_day"] = next(s for s in src["sources"] if s["id"] == "codici")["retrieved"][:10]
    win = json.load(open(os.path.join(ROOT, "data", "sources-state.json")))["windows"]
    D["state_days"] = (min(v["retrieved"] for v in win.values())[:10], max(v["retrieved"] for v in win.values())[:10])
    D["coverage"] = {r["region"].replace(".", "-"): r for r in rows_of(os.path.join(R, "regions", "coverage.csv"))}
    D["articles"] = sum(a["articles"] for a in D["codes"]["acts"].values())
    D["n_codes"] = 48
    return D


def derived(D):
    """The numbers the page prints, computed once for both languages."""
    sc, rc = D["sc"], D["rc"]
    sf = [r for r in D["sf"] if r["tier"] == "fault"]
    rf = [r for r in D["rf"] if r["tier"] == "fault"]
    X = {"sf": sf, "rf": rf}
    X["state_faults"], X["reg_faults"] = len(sf), len(rf)
    X["faults"] = len(sf) + len(rf)
    X["state_text"], X["reg_text"] = len(D["st"]), len(D["rt"])
    X["state_citedate"] = sum(1 for r in D["sd"] if r["result"] == "date")
    X["state_noact"] = sum(1 for r in D["sd"] if r["result"] == "no act")
    X["state_judged"], X["reg_judged"] = sc.get("judged:all", 0), rc.get("judged:all", 0)
    X["state_acts"], X["reg_acts"] = sc.get("corpus:all", 0), rc.get("corpus:all", 0)
    X["state_live"], X["reg_read"] = sc.get("corpus:live", 0), rc.get("corpus:checked", 0)
    X["state_cured"], X["reg_cured"] = sc.get("tier:cured", 0), rc.get("tier:cured", 0)
    X["reg_text_acts"] = rc["corpus:text"]
    X["state_apart_by"] = collections.Counter(r["tier"] for r in D["sf"] if r["tier"] != "fault")
    X["reg_apart_by"] = collections.Counter(r["tier"] for r in D["rf"] if r["tier"] != "fault")
    X["state_apart"], X["reg_apart"] = sum(X["state_apart_by"].values()), sum(X["reg_apart_by"].values())
    X["born"] = sum(1 for r in sf if r["timing"] == "born broken")
    X["later_state"] = sum(1 for r in sf if r["timing"] == "broken later")
    X["later_reg"] = sum(1 for r in rf if r["timing"] == "broken later")
    # a theorem that two audits name is one theorem: Audit.lean and AuditChecks.lean both name those of ItLaw/Checks
    X["thm_total"] = len({t for names in D["thm_names"].values() for t in names})
    X["thm_codes"] = len({t for k in ("codes", "cited", "checks") for t in D["thm_names"][k]})
    # by kind and timing
    X["state_by"] = {k: collections.Counter(r["timing"] for r in sf if r["result"] == k) for k in KINDS}
    X["reg_by"] = {k: collections.Counter(r["timing"] for r in rf if r["result"] == k) for k in KINDS}
    X["state_text_by"] = collections.Counter(t["kind"] for t in D["st"])
    X["reg_text_by"] = collections.Counter(t["kind"] for t in D["rt"])
    # the year the cited text was repealed
    by_year = collections.defaultdict(lambda: [0, 0])
    for i, rows in enumerate((sf, rf)):
        for r in rows:
            if r["repeal_date"][:4].isdigit():
                by_year[int(r["repeal_date"][:4])][i] += 1
    X["by_year"] = {y: tuple(v) for y, v in by_year.items()}
    X["dated"] = sum(sum(v) for v in by_year.values())
    X["before"] = sum(sum(v) for y, v in by_year.items() if y < FIRST)
    # the repealing acts that left the most references behind
    rep = collections.Counter(r["repealer"] for r in sf + rf if r["repealer"])
    X["repealers"] = rep.most_common(8)
    X["repealers_state"] = collections.Counter(r["repealer"] for r in sf if r["repealer"])
    X["repealers_reg"] = collections.Counter(r["repealer"] for r in rf if r["repealer"])
    # the Regions
    regs = sorted({k.split(":")[1] for k in rc if k.startswith("corpus:") and k.count(":") == 2})
    apart = collections.Counter(region_report.region(r["citing"]) for r in D["rf"] if r["tier"] != "fault")
    fault_by = collections.Counter(region_report.region(r["citing"]) for r in rf)
    text_by = collections.Counter(region_report.region(t["act"]) for t in D["rt"])
    X["regions"] = []
    for g in regs:
        d = g.replace(".", "-")
        cov = D["coverage"].get(d, {})
        X["regions"].append({"key": d, "name": region_report.NAMES.get(d, g), "all": rc.get(f"corpus:{g}:all", 0),
                             "text_laws": int(cov.get("with_text") or 0), "first": cov.get("first", ""),
                             "last": cov.get("last", ""), "empty": cov.get("empty_years", ""), "textless": cov.get("textless_years", ""),
                             "live": rc.get(f"corpus:{g}:live", 0), "read": rc.get(f"corpus:{g}:checked", 0),
                             "faults": fault_by.get(d, 0), "text": text_by.get(d, 0), "apart": apart.get(d, 0)})
    X["regions"].sort(key=lambda g: (-g["faults"], g["name"]))
    X["unread"] = [g for g in X["regions"] if not g["read"]]
    # file sizes for the results table
    X["rows"] = {}
    for p in ("state/findings.csv", "state/text-faults.csv", "state/cited-dates.csv", "state/acts.csv",
              "regions/findings.csv",
              "regions/text-faults.csv", "regions/acts.csv", "regions/repeal-clauses.csv", "faults.csv", "checks/comma-faults.csv",
              "cited-faults.csv", "historical.csv", "outside-corpus.csv"):
        X["rows"][p] = len(rows_of(os.path.join(R, p)))
    clauses = rows_of(os.path.join(R, "regions", "repeal-clauses.csv"))
    X["clauses"] = [sum(1 for c in clauses if (bool(c["article"]), bool(c["comma"])) == x) for x in ((False, False), (True, False), (True, True))]
    for corpus in D["citations"].values():
        X["rows"].update({f"citations/{file}": rows for file, rows in corpus["rows"].items()})
    return X


def sample_line(v, lang):
    if not v:
        return ""
    of = "of" if lang == "en" else "su"
    return f"{v['confirmed']} {of} {v['read']}"


# ---------------------------------------------------------------------------------------------------------------------
# the page, in two languages

def switch(lang):
    if lang == "en":
        return '<p align="center"><b>English</b> · <a href="README.it.md">Italiano</a></p>'
    return '<p align="center"><a href="README.md">English</a> · <b>Italiano</b></p>'


def picture(name, lang, alt, width=None):
    w = f' width="{width}"' if width else ""
    return (f'<picture>\n  <source media="(prefers-color-scheme: dark)" srcset="assets/{name}-{lang}-dark.svg">\n'
            f'  <img src="assets/{name}-{lang}-light.svg" alt="{alt}"{w}>\n</picture>')


def page(D, X, lang):
    E = lang == "en"
    N = lambda x: n(x, lang)  # noqa: E731
    K = KIND_NAME[lang]
    c, k, ci = D["codes"], D["checks"], D["cited"]
    L = []
    banner_alt = ("Italian law in Lean, Il diritto italiano in Lean" if E else
                  "Il diritto italiano in Lean, Italian law in Lean")
    L.append(f'<p align="center">\n  <img src="assets/banner-{lang}.svg" alt="{banner_alt}" width="880">\n</p>\n')
    L.append(switch(lang) + "\n")
    L.append("# Italian law in Lean\n" if E else "# Il diritto italiano in Lean\n")
    if E:
        L.append("Italian law, written in Lean 4, so that a proof checker can check what the law says about itself "
                 "and find where it fails.\n")
        L.append(f"The Constitution, the {D['n_codes']} acts of Normattiva's *Codici* collection, every state act "
                 f"on Normattiva since 1861 and the laws of the 20 Regions and the two autonomous Provinces are turned into "
                 "structured data: acts, articles, commi and the references between them. Then the Lean kernel checks "
                 "the references. Where a reference names an act, an article or a comma that is repealed or was never "
                 "there, this is stated as a theorem and proved.\n")
        L.append(f"> **{N(X['faults'])} references in Italian law in force point to text that is repealed or "
                 f"absent:** {N(X['state_faults'])} in state law and {N(X['reg_faults'])} in regional law. Each one is "
                 f"checked by the Lean kernel, in {N(X['thm_total'])} theorems that use no axiom beyond `propext`.\n>\n"
                 + sample_note(D, X, lang) + "\n")
    else:
        L.append("Il diritto italiano, scritto in Lean 4, perché un verificatore di dimostrazioni possa controllare "
                 "ciò che la legge dice di se stessa e trovare dove sbaglia.\n")
        L.append(f"La Costituzione, i {D['n_codes']} atti della raccolta *Codici* di Normattiva, ogni atto statale "
                 "presente su Normattiva dal 1861 e le leggi delle 20 Regioni e delle due Province autonome diventano dati "
                 "strutturati: atti, articoli, commi e i rinvii tra di essi. Poi il kernel di Lean controlla i rinvii. "
                 "Quando un rinvio indica un atto, un articolo o un comma abrogato o mai esistito, il fatto è "
                 "enunciato come teorema e dimostrato.\n")
        L.append(f"> **{N(X['faults'])} rinvii nel diritto italiano in vigore puntano a un testo abrogato o "
                 f"inesistente:** {N(X['state_faults'])} nelle leggi dello Stato e {N(X['reg_faults'])} nelle leggi "
                 f"regionali. Ciascuno è verificato dal kernel di Lean, in {N(X['thm_total'])} teoremi che non usano "
                 "assiomi oltre a `propext`.\n>\n" + sample_note(D, X, lang) + "\n")
    L.append(picture("chart-years", lang, "References to repealed text, by the year the text was repealed" if E else
                     "Rinvii a testo abrogato, per anno dell'abrogazione") + "\n")

    # --- at a glance
    L.append("## At a glance\n" if E else "## In sintesi\n")
    hdr = ("| | State law | Regional law | Total |" if E else "| | Leggi dello Stato | Leggi regionali | Totale |")
    L.append(hdr + "\n|---|--:|--:|--:|")
    glance = [
        ("Acts indexed" if E else "Atti indicizzati", X["state_acts"], X["reg_acts"]),
        ("Acts in force whose text is checked for faults" if E else "Atti in vigore il cui testo è controllato",
         X["state_live"], X["reg_read"]),
        ("References judged" if E else "Rinvii giudicati", X["state_judged"], X["reg_judged"]),
        ("**References to repealed or absent text**" if E else "**Rinvii a testo abrogato o inesistente**",
         X["state_faults"], X["reg_faults"]),
        ("Impossible dates, past deadlines, words written twice" if E else
         "Date impossibili, termini già scaduti, parole ripetute", X["state_text"], X["reg_text"]),
        ("Citations of an act by a wrong date" if E else "Citazioni di un atto con la data sbagliata",
         X["state_citedate"], None),
        ("Citations of an act that does not exist" if E else "Citazioni di un atto che non esiste",
         X["state_noact"], None),
        ("Reported apart, not counted above" if E else "Riportati a parte, non contati sopra",
         X["state_apart"], X["reg_apart"]),
        ("of which saved by a redirect clause" if E else "di cui salvati da una clausola di rinvio",
         X["state_cured"], X["reg_cured"]),
        ("Lean theorems checked by the kernel" if E else "Teoremi di Lean verificati dal kernel",
         D["thm"]["state"], D["thm"]["regions"]),
    ]
    for label, a, b in glance:
        bold = label.startswith("**")
        f = (lambda x: f"**{N(x)}**") if bold else N
        if b is None:  # not checked in regional law
            L.append(f"| {label} | {f(a)} | {'not checked' if E else 'non controllate'} | {f(a)} |")
        else:
            L.append(f"| {label} | {f(a)} | {f(b)} | {f(a + b)} |")
    L.append("")
    if E:
        L.append(f"On top of these, the {D['n_codes']} codes are read in depth, article by article and comma by comma, "
                 f"with the {N(ci['acts'])} other laws they cite: {N(X['thm_codes'])} more theorems "
                 f"([The codes, in depth](#the-codes-in-depth)). In all, {N(X['thm_total'])} theorems.\n")
    else:
        L.append(f"In più, i {D['n_codes']} codici sono letti a fondo, articolo per articolo e comma per comma, "
                 f"insieme alle {N(ci['acts'])} altre leggi che citano: altri {N(X['thm_codes'])} teoremi "
                 f"([I codici, a fondo](#i-codici-a-fondo)). In tutto, {N(X['thm_total'])} teoremi.\n")

    # --- highlights
    L.append("## Some of the findings\n" if E else "## Alcuni risultati\n")
    L.append("| Where | What the text says | What is wrong |\n|---|---|---|" if E else
             "| Dove | Cosa dice il testo | Cosa non va |\n|---|---|---|")
    for where, says, wrong_en, wrong_it in HIGHLIGHTS:
        says = says[0 if E else 1] if isinstance(says, tuple) else says
        where = where[0 if E else 1] if isinstance(where, tuple) else where
        L.append(f"| {where} | {says} | {wrong_en if E else wrong_it} |")
    L.append("")
    if E:
        L.append("Each row is a kernel theorem and was read against Normattiva's text; the full lists are in "
                 "[`docs/codes.md`](docs/codes.md).\n")
    else:
        L.append("Ogni riga è un teorema verificato dal kernel ed è stata riletta sul testo di Normattiva; gli elenchi "
                 "completi sono in [`docs/codes.md`](docs/codes.md) (in inglese).\n")

    # --- the repeals that left most references behind
    L.append("## Where the references to dead text come from\n" if E else
             "## Da dove vengono i rinvii a testo non più vigente\n")
    peak = max(X["by_year"], key=lambda y: sum(X["by_year"][y]))
    py = sum(X["by_year"][peak])
    if E:
        L.append(f"Most references broke after they were written: {N(X['later_state'])} of the "
                 f"{N(X['state_faults'])} in state law named a text that was in force when the citing act was made and "
                 f"was repealed later, and no one updated the reference. Only {N(X['born'])} were broken on the day "
                 f"they were written. The year {peak} alone, with the great simplification repeals, left "
                 f"{N(py)} references behind in state and regional law. The repealing acts that left the most:\n")
        L.append("| Repealing act | References still pointing to what it repealed |\n|---|--:|")
    else:
        L.append(f"Quasi tutti i rinvii si sono rotti dopo essere stati scritti: {N(X['later_state'])} dei "
                 f"{N(X['state_faults'])} nelle leggi dello Stato indicavano un testo che era in vigore quando l'atto è "
                 f"stato emanato ed è stato abrogato in seguito, senza che nessuno aggiornasse il rinvio. Solo "
                 f"{N(X['born'])} erano rotti già il giorno in cui sono stati scritti. Il solo {peak}, l'anno delle "
                 f"grandi abrogazioni di semplificazione, ne ha lasciati {N(py)} tra leggi dello Stato e regionali. Gli "
                 "atti abroganti che ne hanno "
                 "lasciati di più:\n")
        L.append("| Atto abrogante | Rinvii che puntano ancora a ciò che ha abrogato |\n|---|--:|")
    for urn, cnt in X["repealers"]:
        L.append(f"| {act_name(urn, lang)} | {N(cnt)} |")
    L.append("")

    # --- state law
    L.append("## State law\n" if E else "## Le leggi dello Stato\n")
    a, b = D["state_days"]
    if E:
        L.append(f"Every act in Normattiva's open data: {N(X['state_acts'])} acts from 1861 to 2026, "
                 f"{N(X['state_live'])} of them in force, downloaded on {days(a, b, lang)}. References "
                 "are read only in the commi in force of live acts, and judged only when their words name one act and "
                 "one provision.\n")
        if b < TAX_CODES:
            L.append("These texts are older than the new tax codes. Since 1 January 2027 eight of them stand in the place of the income "
                     "tax code (D.P.R. 917/1986), of most of the VAT decree (D.P.R. 633/1972) and of other tax acts, and say that "
                     "references to what they repeal are to be read as references to their own articles. Until the texts are downloaded "
                     "again, the old acts are judged here as they were in December 2026 ([docs/state.md](docs/state.md)).\n")
        L.append("| Kind | Already dead when written | Broke later | Timing unknown | Total |\n|---|--:|--:|--:|--:|")
    else:
        L.append(f"Ogni atto degli open data di Normattiva: {N(X['state_acts'])} atti dal 1861 al 2026, "
                 f"{N(X['state_live'])} dei quali in vigore, scaricati il {days(a, b, lang)}. I rinvii "
                 "sono letti solo nei commi in vigore degli atti vigenti, e giudicati solo quando le parole indicano un "
                 "atto e una disposizione precisi.\n")
        if b < TAX_CODES:
            L.append("Questi testi sono anteriori ai nuovi testi unici fiscali. Dal 1\u00b0 gennaio 2027 otto testi unici prendono il posto del testo "
                     "unico delle imposte sui redditi (D.P.R. 917/1986), di gran parte del decreto IVA (D.P.R. 633/1972) e di altri atti "
                     "tributari, e dicono che i rinvii a ci\u00f2 che abrogano si intendono fatti ai loro articoli. Finch\u00e9 i testi non "
                     "saranno scaricati di nuovo, gli atti vecchi sono giudicati qui come erano nel dicembre 2026 "
                     "([docs/state.md](docs/state.md)).\n")
        L.append("| Tipo | Già morto quando scritto | Rotto in seguito | Data incerta | Totale |\n|---|--:|--:|--:|--:|")
    tot = [0, 0, 0]
    for kd in KINDS:
        by = X["state_by"][kd]
        v = [by.get("born broken", 0), by.get("broken later", 0), by.get("", 0)]
        tot = [x + y for x, y in zip(tot, v)]
        L.append(f"| {K[kd]} | {N(v[0])} | {N(v[1])} | {N(v[2])} | {N(sum(v))} |")
    L.append(f"| **{'all' if E else 'totale'}** | **{N(tot[0])}** | **{N(tot[1])}** | **{N(tot[2])}** | "
             f"**{N(sum(tot))}** |\n")
    tb, ab = X["state_text_by"], X["state_apart_by"]
    if E:
        L.append(f"Also found: {N(tb['date'])} impossible dates (\"31 febbraio\"), {N(tb['deadline'])} deadlines "
                 f"already past on the day they were published, {N(tb['repeat'])} words and {N(tb['repeat-group'])} groups "
                 f"of words written twice (\"su un su un\"), {N(X['state_citedate'])} citations that name an act by a "
                 "date it does not have (\"legge 9 agosto 1990, n. 241\": act 241 of 1990 is the law of 7 August), and "
                 f"{N(X['state_noact'])} of an act that does not exist (\"legge 26 giugno 1990, n. 1651\": the acts of "
                 "1990 end at number 461). Reported apart, "
                 f"not counted above: {N(X['state_cured'])} references whose dead text a redirect clause of the law "
                 f"points elsewhere, {N(ab['spent'])} that sit in a budget entry or a spending rule for years gone "
                 f"by, {N(ab['expired'])} in a rule that has run its course by its own words (an act about one case, "
                 "a term gone by, a class of past cases closed fifty years ago or more, a staff agreement for past "
                 f"years, a rule for named years gone by), {N(ab['repeal in doubt'])} to a provision "
                 "whose repeal the source itself leaves open, "
                 "references to decree-laws that lapsed unconverted, and acts Normattiva lists as "
                 "repealed but still serves as in force. Method, tiers, samples and timings: "
                 "[`docs/state.md`](docs/state.md).\n")
    else:
        L.append(f"Trovati anche: {N(tb['date'])} date impossibili (\"31 febbraio\"), {N(tb['deadline'])} termini già "
                 f"scaduti il giorno della pubblicazione, {N(tb['repeat'])} parole e {N(tb['repeat-group'])} gruppi di "
                 f"parole scritti due volte (\"su un su un\"), {N(X['state_citedate'])} citazioni che indicano un atto "
                 "con una data che non è la sua (\"legge 9 agosto 1990, n. 241\": l'atto 241 del 1990 è la legge del 7 "
                 f"agosto) e {N(X['state_noact'])} di un atto che non esiste (\"legge 26 giugno 1990, n. 1651\": gli "
                 "atti del 1990 finiscono al numero 461). Riportati a "
                 f"parte, non contati sopra: {N(X['state_cured'])} rinvii il cui testo morto è reindirizzato da una "
                 f"clausola di rinvio della legge, {N(ab['spent'])} che stanno in una voce di bilancio o in una norma "
                 f"di spesa per anni ormai passati, {N(ab['expired'])} in una norma giunta al termine per le sue "
                 "stesse parole (un atto su un solo caso, un termine scaduto, una classe di casi passati chiusa da "
                 "cinquant'anni o più, un accordo sindacale per anni passati, una norma per anni indicati e ormai passati), "
                 f"{N(ab['repeal in doubt'])} a una disposizione la cui abrogazione "
                 "la fonte stessa lascia aperta, i rinvii a decreti-legge decaduti e gli atti che Normattiva indica "
                 "come abrogati ma serve ancora come vigenti. Metodo, livelli, campioni e tempi: "
                 "[`docs/state.md`](docs/state.md) (in inglese).\n")

    # --- regional law
    L.append("## Regional law\n" if E else "## Le leggi regionali\n")
    if E:
        L.append("Normattiva publishes no regional law, so each Region's laws come from its own Assembly's "
                 "database, or from the Gazzetta Ufficiale's series for the Regions where that site refused automated "
                 f"requests, downloaded in December 2026. Of the {N(X['reg_acts'])} laws, regulations and decrees "
                 f"indexed, {N(X['reg_text_acts'])} come with their article text, and the {N(X['reg_read'])} laws in force whose source gives their article text are the ones "
                 "checked for faults; the rest are read as the targets of references, or reported apart. A regional "
                 "reference to a state act is judged against Normattiva.\n")
    else:
        L.append("Normattiva non pubblica leggi regionali: le leggi di ogni Regione vengono dalla banca dati della "
                 "sua Assemblea, o dalla serie della Gazzetta Ufficiale per le Regioni il cui sito rifiuta le "
                 f"richieste automatiche, scaricate nel dicembre 2026. Dei {N(X['reg_acts'])} atti indicizzati "
                 f"(leggi, regolamenti e decreti), {N(X['reg_text_acts'])} hanno il testo degli articoli, e le "
                 f"{N(X['reg_read'])} leggi in vigore di cui la fonte dà il testo "
                 "degli articoli sono quelle controllate per gli errori; gli altri atti sono letti come destinazione "
                 "dei rinvii, o riportati a parte. Un rinvio regionale a un atto dello Stato è giudicato su Normattiva.\n")
    L.append(picture("chart-regions", lang, "References to repealed or absent text, by Region" if E else
                     "Rinvii a testo abrogato o inesistente, per Regione") + "\n")
    if E:
        L.append("| Region | Acts indexed | Laws checked | References to dead text | Text faults | Reported apart |\n"
                 "|---|--:|--:|--:|--:|--:|")
    else:
        L.append("| Regione | Atti indicizzati | Leggi controllate | Rinvii a testo morto | Errori nel testo | "
                 "Riportati a parte |\n|---|--:|--:|--:|--:|--:|")
    for g in sorted(X["regions"], key=lambda g: g["name"]):
        L.append(f"| {g['name']} | {N(g['all'])} | {N(g['read'])} | {N(g['faults'])} | "
                 f"{N(g['text'])} | {N(g['apart'])} |")
    L.append(f"| **{'all' if E else 'totale'}** | **{N(X['reg_acts'])}** | **{N(X['reg_read'])}** | **{N(X['reg_faults'])}** | **{N(X['reg_text'])}** | "
             f"**{N(sum(g['apart'] for g in X['regions']))}** |\n")
    orig_only = ", ".join(g["name"] for g in sorted(X["unread"], key=lambda g: g["name"]) if g["key"] != "lombardia")
    if E:
        L.append(f"For {orig_only} the source gives only the original text of each law, with no word on whether it is "
                 "still in force: their laws are read and what they cite is kept, but reported apart as \"status not "
                 "given\", never in the headline. Lombardia's catalogue says which laws are in force and has no text: their text "
                 "is the original one that the Gazzetta Ufficiale printed, which a later law may have changed, so what it "
                 "cites is reported apart too. A law of any of these Regions still counts as the target of other laws' "
                 "references where its status is known.\n")
        L.append("Where the source gives no status, what the Region's later laws repealed is read in their own words ([`results/regions/repeal-clauses.csv`]"
                 "(results/regions/repeal-clauses.csv)): {} whole acts, {} articles and {} commi. A reference to one of them is judged.\n".format(
                     *(N(x) for x in X["clauses"])))
    else:
        L.append(f"Per {orig_only} la fonte dà solo il testo originario di ogni legge, senza dire se è ancora in "
                 "vigore: le loro leggi sono lette e ciò che citano è conservato, ma riportato a parte come \"stato non "
                 "indicato\", mai nel totale. Il catalogo della Lombardia dice quali leggi sono in vigore e non ne ha il "
                 "testo: il testo è quello originario stampato dalla Gazzetta Ufficiale, che una legge successiva può aver "
                 "cambiato, e anche ciò che cita è riportato a parte. Una legge di una di queste Regioni conta comunque come "
                 "destinazione dei rinvii di altre leggi quando se ne conosce lo stato.\n")
        L.append("Dove la fonte non dà lo stato, ciò che le leggi successive della Regione hanno abrogato è letto nelle loro parole "
                 "([`results/regions/repeal-clauses.csv`](results/regions/repeal-clauses.csv)): {} atti interi, {} articoli e {} commi. "
                 "Un rinvio a uno di questi è giudicato.\n".format(*(N(x) for x in X["clauses"])))
    L.append(gaps(X["regions"], lang) + "\n")
    L.append(f"The {N(X['reg_apart'])} references reported apart, by reason:\n" if E else
             f"I {N(X['reg_apart'])} rinvii riportati a parte, per motivo:\n")
    L.append("| Reason | References |\n|---|--:|" if E else "| Motivo | Rinvii |\n|---|--:|")
    for tier in TIERS:
        if X["reg_apart_by"].get(tier):
            L.append(f"| {TIER_NAME[lang][tier]} | {N(X['reg_apart_by'][tier])} |")
    L.append(f"| **{'all' if E else 'totale'}** | **{N(X['reg_apart'])}** |\n")
    L.append("Sources, licences, method and samples: [`docs/regions.md`](docs/regions.md).\n" if E else
             "Fonti, licenze, metodo e campioni: [`docs/regions.md`](docs/regions.md) (in inglese).\n")

    # --- who cites whom
    refs, most = {k: v["references"] for k, v in D["citations"].items()}, D["citations"]["state"]["most cited"]
    apart = D["citations"]["regions"]["citing act"]["status not given"]
    seen = [D["citations"][c]["named in the texts read"][kind][k] for kind in ("article", "act") for c in ("state", "regions")
            for k in ("found", "named")]
    L.append("## Who cites a provision\n" if E else "## Chi cita una disposizione\n")
    if E:
        L.append("Before a rule is changed or repealed one asks what points to it. `results/citations/` has the references "
                 f"that were read and judged, not only those that fail: {N(refs['state'])} in state law and {N(refs['regions'])} "
                 f"in regional law ({N(apart)} of them in laws whose source does not say whether they are in force). A command says "
                 "which provisions cite an act, an article or a comma, with nothing to download:\n")
    else:
        L.append("Prima di cambiare o abrogare una norma ci si chiede che cosa vi rinvia. `results/citations/` contiene i "
                 f"rinvii letti e giudicati, non solo quelli che falliscono: {N(refs['state'])} nelle leggi dello Stato e "
                 f"{N(refs['regions'])} in quelle regionali ({N(apart)} in leggi di cui la fonte non dice se sono in vigore). Un "
                 "comando dice quali disposizioni citano un atto, un articolo o un comma, senza scaricare nulla:\n")
    L.append("```sh\npython3 -I tools/who_cites.py \"legge 23 agosto 1988, n. 400\" 17\n```\n")
    if E:
        L.append(f"The article that most acts of state law cite is article {most['article']} of {act_name(most['act'], lang)}: "
                 f"{N(most['acts'])} acts.\n")
        L.append("The tools miss some citations. In pieces of the texts drawn at random and read by an AI, "
                 "the tables have {} of {} citations of an article in state law and {} of {} in regional law; of the citations of a whole "
                 "act, with no article, {} of {} and {} of {} (the law that converted a decree-law is left out on purpose). So a "
                 "provision with no row is not proved to be cited by nobody. "
                 "Files, counts, causes and the sample read against the texts: "
                 "[`docs/citations.md`](docs/citations.md).\n".format(*seen))
    else:
        L.append(f"L'articolo citato da più atti dello Stato è l'art. {most['article']}, {act_name(most['act'], lang)}: "
                 f"{N(most['acts'])} atti.\n")
        L.append("Alcune citazioni sfuggono agli strumenti. In brani estratti a caso e letti da un'IA, le "
                 "tabelle hanno {} su {} citazioni di un articolo nelle leggi dello Stato e {} su {} in quelle regionali; delle citazioni "
                 "di un atto intero, senza articolo, {} su {} e {} su {} (la legge di conversione di un decreto-legge "
                 "è lasciata fuori di proposito). Una disposizione senza righe può quindi essere citata lo stesso. File, conteggi, cause e campione riletto sui testi: "
                 "[`docs/citations.md`](docs/citations.md) (in inglese).\n".format(*seen))

    # --- codes
    L.append("## The codes, in depth\n" if E else "## I codici, a fondo\n")
    comma_f = k["missing_comma"] + k["repealed_comma"]
    if E:
        L.append(f"The Constitution and the {D['n_codes']} acts of the *Codici* collection, {N(D['articles'])} "
                 "articles, from the Codice civile and the Codice penale to the codes of procedure and the codes of "
                 f"the last thirty years, downloaded on {day(D['codes_day'], lang)}.\n")
        L.append("| Check | Checked | Faults |\n|---|--:|--:|")
        L.append(f"| References to an article that does not exist | {N(c['checked_refs'])} article references | {N(c['dangling'])} |")
        L.append(f"| References to a repealed article | (same) | {N(c['toRepealed'])} |")
        L.append(f"| References to a comma that does not exist or is repealed | {N(k['comma_refs_judged'])} comma references | {N(comma_f)} |")
        L.append(f"| Citations of the {N(ci['acts'])} other laws the codes cite, to a repealed article | {N(ci['cited_refs'])} citations | {N(ci['toRepealed'])} |")
        L.append(f"| Citations that give a cited act the wrong type or date | | {N(len(ci['wrong_details']))} |")
        L.append(f"| Impossible dates | {N(k['dates'])} dates | {N(k['impossible_dates'])} |")
        L.append(f"| Deadlines already past when the act was made | {N(k['deadlines'])} deadlines | {N(k['deadlines_expired'])} |")
        L.append(f"| Words written twice | {N(k['repeat_candidates'])} candidates | {N(k['repeated_words'])} |\n")
        L.append("The kernel also checks each act's numbering (two articles 298-bis in the environment code, "
                 "an art. 2212-septiesdecies without its sexiesdecies in the military code), and a first rules slice "
                 "encodes the shares of an estate the Codice civile reserves to the family (artt. 537-544). Every "
                 "table, every fault and every reading: [`docs/codes.md`](docs/codes.md).\n")
    else:
        L.append(f"La Costituzione e i {D['n_codes']} atti della raccolta *Codici*, {N(D['articles'])} articoli, dal "
                 "Codice civile e dal Codice penale ai codici di procedura e ai codici degli ultimi trent'anni, "
                 f"scaricati il {day(D['codes_day'], lang)}.\n")
        L.append("| Controllo | Controllati | Errori |\n|---|--:|--:|")
        L.append(f"| Rinvii a un articolo che non esiste | {N(c['checked_refs'])} rinvii ad articoli | {N(c['dangling'])} |")
        L.append(f"| Rinvii a un articolo abrogato | (gli stessi) | {N(c['toRepealed'])} |")
        L.append(f"| Rinvii a un comma che non esiste o è abrogato | {N(k['comma_refs_judged'])} rinvii a commi | {N(comma_f)} |")
        L.append(f"| Citazioni delle {N(ci['acts'])} altre leggi citate dai codici, a un articolo abrogato | {N(ci['cited_refs'])} citazioni | {N(ci['toRepealed'])} |")
        L.append(f"| Citazioni che danno all'atto citato il tipo o la data sbagliati | | {N(len(ci['wrong_details']))} |")
        L.append(f"| Date impossibili | {N(k['dates'])} date | {N(k['impossible_dates'])} |")
        L.append(f"| Termini già scaduti quando l'atto è stato emanato | {N(k['deadlines'])} termini | {N(k['deadlines_expired'])} |")
        L.append(f"| Parole scritte due volte | {N(k['repeat_candidates'])} candidati | {N(k['repeated_words'])} |\n")
        L.append("Il kernel verifica anche la numerazione di ogni atto (due articoli 298-bis nel codice dell'ambiente, "
                 "un art. 2212-septiesdecies senza il suo sexiesdecies nel codice dell'ordinamento militare), e un "
                 "primo nucleo di regole codifica le quote di eredità che il Codice civile riserva ai familiari "
                 "(artt. 537-544). Ogni tabella, ogni errore e ogni lettura: [`docs/codes.md`](docs/codes.md) "
                 "(in inglese).\n")

    # --- how it works
    L.append("## How it works\n" if E else "## Come funziona\n")
    if E:
        L.append("1. **Structure.** A reader turns each act's official text (Akoma Ntoso XML from Normattiva and the "
                 "Regions, or the published text) into a Lean value: its articles in order, each with its designation "
                 "(`2645-ter`, `648-ter.1`, `314/2`), its commi and whether it is repealed.")
        L.append("2. **References.** Every reference is read from the words (\"articolo 52, secondo comma, del codice "
                 "penale\", \"artt. 1120, 1121 e 1136\", \"articoli da 2 a 5\"), resolved to one act and one provision, "
                 "and written as Lean data with the position where the target should be. A reference that cannot be "
                 "pinned down is set aside, never guessed.")
        L.append("3. **Proof.** For each group of acts a theorem states the exact list of references that fail, and "
                 "`decide +kernel` proves it: the kernel looks every target up and confirms that the listed ones are "
                 "repealed or absent and that every other judged reference is sound. No `sorry`, no `native_decide`, "
                 "core Lean only; the axiom audit finds nothing beyond `propext`.")
        L.append("4. **Reading.** A reference that names dead text on purpose (in a repealing or amending clause, a "
                 "quotation, a transitional rule, or one saved by a redirect clause) is not a fault. Each kind of "
                 "finding was sampled at random and read against the text to measure how often the reading is "
                 "right.\n")
    else:
        L.append("1. **Struttura.** Un lettore trasforma il testo ufficiale di ogni atto (XML Akoma Ntoso di "
                 "Normattiva e delle Regioni, o il testo pubblicato) in un valore Lean: i suoi articoli in ordine, "
                 "ciascuno con la sua designazione (`2645-ter`, `648-ter.1`, `314/2`), i suoi commi e se è abrogato.")
        L.append("2. **Rinvii.** Ogni rinvio è letto dalle parole (\"articolo 52, secondo comma, del codice "
                 "penale\", \"artt. 1120, 1121 e 1136\", \"articoli da 2 a 5\"), ricondotto a un atto e a una "
                 "disposizione precisi e scritto come dato Lean, con la posizione in cui dovrebbe trovarsi la "
                 "destinazione. Un rinvio che non si può determinare con certezza è messo da parte, mai indovinato.")
        L.append("3. **Dimostrazione.** Per ogni gruppo di atti un teorema enuncia l'elenco esatto dei rinvii che "
                 "falliscono, e `decide +kernel` lo dimostra: il kernel cerca ogni destinazione e conferma che quelle "
                 "elencate sono abrogate o inesistenti e che ogni altro rinvio giudicato è corretto. Niente `sorry`, "
                 "niente `native_decide`, solo il nucleo di Lean; la verifica degli assiomi non trova nulla oltre a "
                 "`propext`.")
        L.append("4. **Lettura.** Un rinvio che nomina di proposito un testo morto (in una clausola che abroga o "
                 "modifica, in una citazione, in una norma transitoria, o salvato da una clausola di rinvio) non è un "
                 "errore. Ogni tipo di risultato è stato campionato a caso e riletto sul testo, per misurare quanto "
                 "spesso la lettura è giusta.\n")

    # --- trust
    L.append("## How much to trust it\n" if E else "## Quanto fidarsi\n")
    if E:
        L.append("A theorem proves a statement about the text as it was read: that the cited provision is repealed "
                 "or absent in the source. Whether the reading is right was measured on random samples, read against "
                 "the text by Claude, the AI model that built this project, not by a person. Have a lawyer check a "
                 "sample before relying on any single result.\n")
        L.append("| Finding | State law: confirmed | Regional law: confirmed |\n|---|--:|--:|")
    else:
        L.append("Un teorema dimostra un enunciato sul testo così come è stato letto: che la disposizione citata è "
                 "abrogata o assente nella fonte. Quanto la lettura sia giusta è stato misurato su campioni casuali, "
                 "riletti sul testo da Claude, il modello di IA che ha costruito il progetto, non da una persona. "
                 "Prima di fare affidamento su un singolo risultato, fatene controllare un campione da un giurista.\n")
        L.append("| Risultato | Leggi dello Stato: confermati | Leggi regionali: confermati |\n|---|--:|--:|")
    for cat in ("fault:act-repealed", "fault:article-repealed", "fault:comma-repealed", "text:date", "text:deadline",
                "text:repeat", "text:repeat-group", "citedate:date", "citedate:no act"):
        kd = {"citedate:date": "citedate", "citedate:no act": "noact"}.get(cat) or cat.split(":")[1]
        reg = sample_line(D["rv"].get(cat), lang) or ("not checked" if E else "non controllate")
        L.append(f"| {K[kd]} | {sample_line(D['sv'].get(cat), lang)} | {reg} |")
    sw_ = D["sample"]["now"]
    sc_ = sw_["shares"]["confirmed"]
    sv_am = D["sc"].get("judged:article-missing", 0)
    sv_cm = D["sc"].get("judged:comma-missing", 0)
    if E:
        L.append("")
        L.append(f"References to an article or a comma that is absent are not sampled but read one by one: in state "
                 f"law, {N(sv_am)} references to an absent article and {N(sv_cm)} to an absent comma were read, and "
                 "only the confirmed ones count. In the codes, "
                 "117 of 120 citations drawn at random were read right, and every fault reported was re-read and "
                 "confirmed. Samples and their seeds: `results/*/verdicts.json`.\n")
        L.append(f"These samples measure the reading: that the words name that provision and that it is dead. "
                 f"Whether the reference is an error anyone should fix is a separate question, answered by a second "
                 f"sample of {D['sample']['n']} state references read against the text in force: about "
                 f"{pct(sc_['of_tier'], lang)} ({pct(sc_['of_tier_low'], lang)}-{pct(sc_['of_tier_high'], lang)}) of "
                 "those counted are, and most of the "
                 "others sit in a rule that has spent its effect "
                 "([`docs/state.md`](docs/state.md#which-faults-are-errors-to-fix)).\n")
    else:
        L.append("")
        L.append(f"I rinvii a un articolo o a un comma assente non sono campionati ma letti uno per uno: nelle leggi "
                 f"dello Stato sono stati letti {N(sv_am)} rinvii a un articolo assente e {N(sv_cm)} a un comma "
                 "assente, e contano solo quelli confermati. Nei "
                 "codici, 117 citazioni su 120 estratte a caso sono risultate lette correttamente, e ogni errore "
                 "riportato è stato riletto e confermato. Campioni e semi: `results/*/verdicts.json`.\n")
        L.append(f"Questi campioni misurano la lettura: che le parole indichino quella disposizione e che sia morta. "
                 f"Se il rinvio sia un errore da correggere è un'altra domanda, a cui risponde un secondo campione di "
                 f"{D['sample']['n']} rinvii statali letti sul testo vigente: lo è circa il {pct(sc_['of_tier'], lang)} "
                 f"di quelli contati ({pct(sc_['of_tier_low'], lang)}-{pct(sc_['of_tier_high'], lang)}), e la maggior "
                 "parte degli altri sta in una norma che "
                 "ha esaurito i suoi effetti ([`docs/state.md`](docs/state.md#which-faults-are-errors-to-fix), in "
                 "inglese).\n")

    # --- files
    L.append("## Results files\n" if E else "## I file dei risultati\n")
    files = [
        ("results/state/findings.csv", "every judged state finding: faults and the tiers reported apart, with the "
         "citing words", "ogni risultato statale giudicato: errori e livelli riportati a parte, con le parole che citano"),
        ("results/state/text-faults.csv", "dates, deadlines, repeated words and groups of words in state law",
         "date, termini, parole e gruppi di parole ripetuti nelle leggi dello Stato"),
        ("results/state/cited-dates.csv", "state law's citations of an act by a wrong date or of an act that does not exist, "
         "and those set aside", "le citazioni di un atto con la data sbagliata o di un atto che non esiste nelle leggi "
         "dello Stato, e quelle messe da parte"),
        ("results/state/acts.csv", "every act a state finding names, with its status and title",
         "ogni atto indicato da un risultato statale, con il suo stato e il titolo"),
        ("results/regions/findings.csv", "every judged regional finding", "ogni risultato regionale giudicato"),
        ("results/regions/text-faults.csv", "dates, deadlines, repeated words and groups of words in regional law",
         "date, termini, parole e gruppi di parole ripetuti nelle leggi regionali"),
        ("results/regions/acts.csv", "every act a regional finding names, with its status and title",
         "ogni atto indicato da un risultato regionale, con il suo stato e il titolo"),
        ("results/regions/repeal-clauses.csv", "what later regional laws repealed, where the source gives no status",
         "ciò che le leggi regionali successive hanno abrogato, dove la fonte non dà lo stato"),
        ("results/citations/state.csv", "who cites whom: every judged reference of a state act to another act",
         "chi cita chi: ogni rinvio giudicato di un atto dello Stato a un altro atto"),
        ("results/citations/state-own.csv", "the same for the references of a state act to its own articles",
         "lo stesso per i rinvii di un atto dello Stato ai propri articoli"),
        ("results/citations/regions.csv", "every judged reference of a regional act to another act",
         "ogni rinvio giudicato di un atto regionale a un altro atto"),
        ("results/citations/regions-own.csv", "the same for the references of a regional act to its own articles",
         "lo stesso per i rinvii di un atto regionale ai propri articoli"),
        ("results/faults.csv", "the codes: references to absent or repealed articles",
         "i codici: rinvii ad articoli inesistenti o abrogati"),
        ("results/checks/comma-faults.csv", "the codes: references to absent or repealed commi",
         "i codici: rinvii a commi inesistenti o abrogati"),
        ("results/cited-faults.csv", "the codes' citations of other laws that fail",
         "le citazioni di altre leggi nei codici che falliscono"),
    ]
    L.append("| File | Holds | Rows |\n|---|---|--:|" if E else "| File | Contiene | Righe |\n|---|---|--:|")
    for p, en, it in files:
        L.append(f"| [`{p}`]({p}) | {en if E else it} | {N(X['rows'][p[8:]])} |")
    L.append("")
    if E:
        L.append("The hand-read samples are in `results/*/verdicts.json`, the axiom audits in `results/*/axioms.txt`. "
                 "The sample read against the text in force is in `data/state-sample.json`, one reading per row with "
                 "its reason, and counted in `results/state/sample.json`. "
                 "Each row names its acts by their URN (`decreto.legge:2008-06-25;112`), the standard identifier of "
                 "Italian legal acts.\n")
    else:
        L.append("I campioni riletti sono in `results/*/verdicts.json`, le verifiche degli assiomi in "
                 "`results/*/axioms.txt`. Il campione letto sul testo vigente è in `data/state-sample.json`, una "
                 "lettura per riga con il suo motivo, e contato in `results/state/sample.json`. Ogni riga indica gli "
                 "atti con il loro URN "
                 "(`decreto.legge:2008-06-25;112`), l'identificativo standard degli atti normativi italiani.\n")

    # --- build
    L.append("## Build\n" if E else "## Compilazione\n")
    L.append("```sh\n"
             f"lake build                 # {'the codes, the laws they cite, the further checks' if E else 'i codici, le leggi che citano, gli altri controlli'}\n"
             f"lake build StateGen        # {'every state act' if E else 'ogni atto dello Stato'}\n"
             f"lake build RegionGen       # {'every regional act' if E else 'ogni atto regionale'}\n"
             "python3 -m pytest -q tests\n```\n")
    if E:
        L.append("Lean 4.36.0, core only, no dependencies. The state build takes about 21 minutes on 4 cores; no single "
                 "Lean process needs more than 3.5 GB. How to rebuild every generated file from the official sources: "
                 "[REPRODUCE.md](REPRODUCE.md).\n")
    else:
        L.append("Lean 4.36.0, solo il nucleo, nessuna dipendenza. La compilazione delle leggi dello Stato richiede circa "
                 "21 minuti su 4 core; nessun processo Lean supera i 3,5 GB. Come rigenerare ogni file dalle fonti "
                 "ufficiali: [REPRODUCE.md](REPRODUCE.md) (in inglese).\n")

    # --- limits
    orig = len(X["unread"])
    found, named = (sum(D["citations"][c]["named in the texts read"][kind][k] for c in ("state", "regions") for kind in ("article", "act"))
                    for k in ("found", "named"))
    L.append("## Limits\n" if E else "## Limiti\n")
    if E:
        L += ["- The text is the free consolidated text of Normattiva and of the Regions' databases, which is not "
              "the authentic text: only the Gazzetta Ufficiale and the regional bulletins are.",
              "- \"Repealed\" means the source shows the provision as repealed. A reference may still work through a "
              "transitional rule; references saved by a redirect clause are read and reported apart.",
              "- Only references whose words name one act and one provision are judged. Relative references "
              "(\"articolo precedente\") and letters of a comma (\"lettera c)\") are not checked, and the tools "
              f"miss some of the others: they have {found} of {named} citations in pieces drawn at random and read by an AI. The references "
              "found are a floor, not a census.",
              "- A comma reference is judged only where the article's commi can be counted without doubt.",
              f"- {NUM['en'][orig]} Regions and Provinces are read in the original text of their laws, because their sources give no "
              "other or their sites refuse automated requests: their findings are reported apart.",
              "- The regional sources have gaps, listed under Regional law: a law a source does not hold is not read, "
              "and a reference to it is not judged.",
              "- The \"spent\" tier and, in state law, the \"expired\" tier are rules on words, checked by sample: a "
              "budget entry or a term that hides a lasting rule can be in them, and so can a sentence whose term has "
              "passed but whose effect stands (a building listed on an application made by a date). A rule for named years "
              "gone by (\"per l'anno 1993\") only proposes a sentence, and a reading of it by Claude (an AI) decides "
              "(`data/state-expired-reviews.json`). In regional law all the rules of the \"expired\" tier only propose, and a "
              "reading decides (`data/region-expired-reviews.json`).",
              "- A reference to dead text is not always an error to fix. The \"spent\" tier takes out budget entries "
              "and spending rules for past years, the \"expired\" tier the rules that have run their course: an act "
              "about one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement "
              "for past years, a rule for named years gone by and, in regional law, a rule for a time that is over (\"until "
              "the new regulation\"). A rule that has run its course but that these patterns do not catch is still counted "
              "in the headline, and so is a sentence read as one that can go both ways. "
              "The sample in [docs/state.md](docs/state.md#which-faults-are-errors-to-fix) tells how many there are in "
              "state law; regional law has no such sample.",
              "- A law can name an old one on purpose, for what was done under it, because it is gone, to keep it in force "
              "or to explain it. In regional law a reading of the sentence by Claude (an AI) takes such a reference out of the "
              "headline (`data/region-purpose-reviews.json`), where the day of the repeal or the words propose the "
              "sentence. In state law nobody has read them yet: they are counted in the headline.\n"]
    else:
        L += ["- Il testo è quello consolidato e gratuito di Normattiva e delle banche dati regionali, che non è il "
              "testo ufficiale: lo sono solo la Gazzetta Ufficiale e i bollettini regionali.",
              "- \"Abrogato\" significa che la fonte indica la disposizione come abrogata. Un rinvio può ancora "
              "funzionare grazie a una norma transitoria; i rinvii salvati da una clausola di rinvio sono letti e "
              "riportati a parte.",
              "- Sono giudicati solo i rinvii le cui parole indicano un atto e una disposizione precisi. I rinvii "
              "relativi (\"articolo precedente\") e le lettere di un comma (\"lettera c)\") non sono controllati, e "
              f"altri sfuggono agli strumenti: in brani estratti a caso e letti da un'IA trovano {found} citazioni su {named}. I rinvii "
              "trovati sono un minimo, non un censimento.",
              "- Un rinvio a un comma è giudicato solo dove i commi dell'articolo si possono contare senza dubbi.",
              f"- {NUM['it'][orig]} tra Regioni e Province sono lette nel testo originario delle leggi, perché la fonte non ne dà "
              "altri o il sito rifiuta le richieste automatiche: i loro risultati sono riportati a parte.",
              "- Le fonti regionali hanno lacune, elencate sotto Le leggi regionali: una legge che la fonte non ha non "
              "è letta, e un rinvio a essa non è giudicato.",
              "- Il livello \"esauriti\" e, nelle leggi dello Stato, il livello \"scaduti\" sono regole sulle parole, "
              "verificate a campione: possono contenere una voce di bilancio o un termine che nasconde una norma "
              "durevole, e una frase il cui termine è passato ma il cui effetto resta (un immobile vincolato su domanda "
              "presentata entro una data). Una norma per anni indicati e ormai passati (\"per l'anno 1993\") è soltanto "
              "proposta, e decide la lettura fatta da Claude (un'IA) (`data/state-expired-reviews.json`). Nelle leggi "
              "regionali tutte le regole del livello \"scaduti\" propongono soltanto, e decide la lettura "
              "(`data/region-expired-reviews.json`).",
              "- Un rinvio a testo non più vigente non è sempre un errore da correggere. Il livello \"esauriti\" "
              "toglie le voci di bilancio e le norme di spesa per anni passati, il livello \"scaduti\" le norme "
              "che non hanno più nulla da regolare: un atto su un solo caso, un termine scaduto, una classe di casi "
              "passati chiusa da cinquant'anni o più, un accordo sindacale per anni passati, una norma per anni indicati e "
              "ormai passati e, nelle leggi regionali, una norma temporanea il cui tempo è passato (\"fino al nuovo "
              "regolamento\"). Una norma che non ha più nulla da regolare ma che queste regole non riconoscono è ancora contata "
              "nel numero in apertura, e così una frase che, letta, si può intendere in due modi. Il campione in "
              "[docs/state.md](docs/state.md#which-faults-are-errors-to-fix) dice quante sono nelle leggi dello Stato; per "
              "le leggi regionali un campione simile non c'è.",
              "- Una legge può nominarne di proposito una vecchia: per ciò che si è fatto in base a essa, perché non c'è più, "
              "per tenerla in vigore o per spiegarla. Nelle leggi regionali la lettura della frase fatta da Claude (un'IA) "
              "toglie questi rinvii dal numero in apertura (`data/region-purpose-reviews.json`), dove la propongono il giorno "
              "dell'abrogazione o le parole. Nelle leggi dello Stato nessuno li ha ancora letti: sono contati nel numero in "
              "apertura.\n"]

    # --- sources, credits, licence
    L.append("## Sources and licence\n" if E else "## Fonti e licenza\n")
    if E:
        L.append(f"**State law.** {D['attribution']} **Regional law.** Each Region's source, with its terms, is listed in "
                 "[`docs/regions.md`](docs/regions.md#sources) and in `data/sources-regions.json`, with the hash of "
                 "every file read. The laws themselves are official acts, outside copyright (l. 633/1941, art. 5).\n")
        L.append("**Method.** This is the Italian counterpart of Lexifina's "
                 "[lean-us-law](https://github.com/lexifina/lean-us-law) (US federal and state law) and Richardson Dackam's "
                 "[lean-canadian-law](https://github.com/richardsondx/lean-canadian-law) (Canadian federal law). "
                 "The code and the data here are independent work, written from scratch for Italian sources.\n")
        L.append("**How to cite.** If you use the code, the data or the findings, in an article, a paper, a product or "
                 "another repository, please cite:\n")
        L.append(f"> {cite_line()}\n")
        L.append(f"```bibtex\n{bibtex()}\n```\n")
        L.append("The \"Cite this repository\" button on GitHub gives the same citation, from "
                 "[`CITATION.cff`](CITATION.cff). The numbers change as the sources are read again: with a number, give "
                 "the commit or the day you read it. A text taken from a source also needs the source's own credit, "
                 "above.\n")
        L.append(f"**Licence of the code:** {LICENCE['en']}\n")
        L.append(f"**Licence of the findings and reports** (everything in `results/` and `docs/`): {LICENCE_DATA['en']}\n")
        L.append("Neither licence covers the texts and data taken from the sources, even where a finding quotes them: they "
                 "keep the sources' terms, above.\n")
    else:
        L.append(f"**Leggi dello Stato.** {D['attribution']} **Leggi regionali.** La fonte di ogni Regione, con le sue "
                 "condizioni, è elencata in [`docs/regions.md`](docs/regions.md#sources) e in "
                 "`data/sources-regions.json`, con l'impronta di ogni file letto. Le leggi sono atti ufficiali, "
                 "esclusi dal diritto d'autore (l. 633/1941, art. 5).\n")
        L.append("**Metodo.** È la controparte italiana di [lean-us-law](https://github.com/lexifina/lean-us-law) di "
                 "Lexifina (diritto federale e statale degli Stati Uniti) e di "
                 "[lean-canadian-law](https://github.com/richardsondx/lean-canadian-law) di Richardson Dackam "
                 "(diritto federale canadese). Il codice e i dati sono un lavoro indipendente, scritto da zero per le "
                 "fonti italiane.\n")
        L.append("**Come citare.** Chi usa il codice, i dati o i risultati, in un articolo, in uno studio, in un prodotto o "
                 "in un altro repository, è pregato di citare:\n")
        L.append(f"> {cite_line()}\n")
        L.append(f"```bibtex\n{bibtex()}\n```\n")
        L.append("Il pulsante \"Cite this repository\" di GitHub dà la stessa citazione, presa da "
                 "[`CITATION.cff`](CITATION.cff). I numeri cambiano quando le fonti sono rilette: accanto a un numero va "
                 "indicato il commit o il giorno in cui è stato letto. Per un testo preso da una fonte serve anche la "
                 "citazione della fonte, indicata sopra.\n")
        L.append(f"**Licenza del codice:** {LICENCE['it']}\n")
        L.append("**Licenza dei risultati e dei rapporti** (tutto ciò che è in `results/` e in `docs/`): "
                 f"{LICENCE_DATA['it']}\n")
        L.append("Nessuna delle due licenze riguarda i testi e i dati presi dalle fonti, anche dove un risultato li "
                 "riporta: restano sotto i termini delle fonti, indicati sopra.\n")
    return "\n".join(L)


# Findings shown on the front page: each is a row of results/faults.csv, results/cited-faults.csv or
# results/checks/*.csv, read against the text (docs/codes.md gives each with its reading).
HIGHLIGHTS = [
    ("Codice delle assicurazioni private, art. 344-decies",
     "\"l'aggiustamento per la volatilità di cui all'articolo 37-septies\"",
     "The code has no art. 37-septies: the volatility adjustment is art. 36-septies.",
     "Il codice non ha un art. 37-septies: l'aggiustamento per la volatilità è all'art. 36-septies."),
    ("Disp. att. c.p.c., art. 128",
     "\"a norma dell'art. 1633 secondo comma del Codice\"",
     "The Codice di procedura civile has no art. 1633; the rule meant is art. 163, second paragraph.",
     "Il Codice di procedura civile non ha un art. 1633; la norma voluta è l'art. 163, secondo comma."),
    ("Codice civile, art. 2409-octiesdecies",
     "\"provvede senza indugio a norma dell'articolo 2386\"",
     "D.Lgs. 47/2026 rewrote this article citing art. 2386, which the same decree repealed.",
     "Il D.Lgs. 47/2026 ha riscritto l'articolo citando l'art. 2386, che lo stesso decreto ha abrogato."),
    ("Disp. att. c.c., art. 111-septies",
     "\"nel termine previsto all'articolo 223-duodecies del codice\"",
     "The Codice civile has no art. 223-duodecies; the disp. att. c.c. do: the reference names the wrong act.",
     "Il Codice civile non ha un art. 223-duodecies, le disp. att. c.c. sì: il rinvio indica l'atto sbagliato."),
    (("Codice civile, art. 2625 (and artt. 2629-bis, 2635, 2638)",
      "Codice civile, art. 2625 (e artt. 2629-bis, 2635, 2638)"),
     "\"diffusi tra il pubblico in misura rilevante ai sensi dell'articolo 116 del testo unico di cui al decreto "
     "legislativo 24 febbraio 1998, n. 58\"",
     "TUF art. 116 was repealed by L. 21/2024 with no clause redirecting references; four articles of the Civil "
     "Code still point to it.",
     "L'art. 116 del TUF è stato abrogato dalla L. 21/2024 senza clausola di rinvio; quattro articoli del Codice "
     "civile vi rinviano ancora."),
    ("Norme in materia ambientale (D.Lgs. 152/2006)",
     ("two articles numbered 298-bis", "due articoli numerati 298-bis"),
     "One number for two different articles, in Parte V and in Parte VI.",
     "Lo stesso numero per due articoli diversi, nella Parte V e nella Parte VI."),
    ("Codice di procedura penale, art. 347",
     "\"anche anche\"",
     "A word written twice in the text in force.",
     "Una parola scritta due volte nel testo vigente."),
]

NUM = {"en": ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"],
       "it": ["Nessuna", "Una", "Due", "Tre", "Quattro", "Cinque", "Sei", "Sette", "Otto", "Nove", "Dieci"]}
FIRST = 1970  # the years chart starts here; the few repeals before it are counted in its subtitle

# who made this, and how to cite it: the front page and CITATION.cff both take it from here
CITE = {"given": "Lorenzo", "family": "Schiavone", "title": "Italian law in Lean",
        "released": "2026-12-11",  # the day the repository was made public
        "url": "https://github.com/ls-lorenzo97/lean-italian-law"}

LICENCE = {"en": f"[MIT](LICENSE), © 2026 {CITE['given']} {CITE['family']}: every copy of the code, or of a substantial "
                 "part of it, must keep this notice and the licence text.",
           "it": f"[MIT](LICENSE), © 2026 {CITE['given']} {CITE['family']}: ogni copia del codice, o di una sua parte "
                 "sostanziale, deve conservare questa nota e il testo della licenza."}
LICENCE_DATA = {"en": f"[CC BY 4.0](LICENSE-DATA), © 2026 {CITE['given']} {CITE['family']}: you may republish and adapt "
                      f"them, for any purpose, if you credit {CITE['given']} {CITE['family']} with the citation above, link "
                      "to the licence and say what you changed.",
                "it": f"[CC BY 4.0](LICENSE-DATA), © 2026 {CITE['given']} {CITE['family']}: si possono ripubblicare e "
                      f"adattare, per qualsiasi scopo, a condizione di citare {CITE['given']} {CITE['family']} come "
                      "indicato sopra, mettere il link alla licenza e dire che cosa è stato cambiato."}


def cite_line():
    return f"{CITE['given']} {CITE['family']}, *{CITE['title']}*, {CITE['released'][:4]}, {CITE['url']}"


def bibtex():
    return f"""@software{{schiavone_italian_law_in_lean,
  author = {{{CITE['family']}, {CITE['given']}}},
  title  = {{{CITE['title']}}},
  year   = {{{CITE['released'][:4]}}},
  url    = {{{CITE['url']}}}
}}"""


def citation_cff():
    return f"""cff-version: 1.2.0
message: "If you use this code, its data or its findings, please cite it as below."
title: "{CITE['title']}"
authors:
  - family-names: "{CITE['family']}"
    given-names: "{CITE['given']}"
date-released: "{CITE['released']}"
url: "{CITE['url']}"
repository-code: "{CITE['url']}"
"""


def reproduce():
    return """# Reproduce

Every file under `Gen/`, `Cited/`, `GenChecks/`, `StateGen/`, `RegionGen/`, `results/` and `docs/` is generated from
the official sources by the tools below. Downloads record the URL, the date and the SHA-256 of every file in
`data/sources*.json`; the raw files themselves are not committed (`data/raw/`, `data/model/`).

## The codes and the laws they cite

```sh
python3 -I tools/fetch.py           # download sources, record hashes in data/sources.json
python3 -I tools/akn.py             # parse into data/model/
python3 -I tools/cite.py            # extract citations
python3 -I tools/generate.py        # write Gen/** and results/**
python3 -I tools/gen_checks.py      # write GenChecks/** and results/checks/**
python3 -I tools/cited.py           # list the other laws the acts cite
python3 -I tools/fetch_cited.py     # download those laws
python3 -I tools/fetch_held.py      # the acts under the numbers of citations with wrong details
python3 -I tools/akn_cited.py       # parse them
python3 -I tools/generate_cited.py  # write Cited/** and results/cited*
lake build                          # the kernel checks the codes and the laws they cite
lake env lean Audit.lean            # axiom audit
lake env lean AuditChecks.lean      # axiom audit of the further checks
lake env lean AuditCited.lean       # axiom audit of the cited laws
python3 -I tools/codes_doc.py       # docs/codes.md
```

## Every state act

```sh
python3 -I tools/fetch_state.py --years 1861-2026            # yearly exports, text in force
python3 -I tools/fetch_state.py --mode O3 --years 1943-2026  # acts repealed in full, original text
python3 -I tools/fetch_collections.py                        # Normattiva's ready-made collections (the old years)
python3 -I tools/state/parse.py --jobs 4                     # parse into data/model/state/
python3 -I tools/state/parse.py --mode O3 --jobs 4           # the same for the acts repealed in full
python3 -I tools/state/index.py                              # one index of every act, article and comma
python3 -I tools/state/refs.py --jobs 4                      # read and judge every reference
python3 -I tools/state/texts.py --jobs 4                     # dates, deadlines, words written twice
python3 -I tools/state/citedates.py --jobs 4                 # the date of every act cited by type, date and number
python3 -I tools/state/findings.py                           # classify the findings
python3 -I tools/state/vigenza.py                            # repeals dated before the citing act: the text in force on its date
python3 -I tools/state/dates.py --replay                     # the dates on Normattiva's article pages, checked with no request (data/state-dates.jsonl)
python3 -I tools/state/findings.py                           # again, with those readings (data/state-vigenza.json, data/state-dates.jsonl)
python3 -I tools/state/gen_lean.py                           # write StateGen/** and results/state/**
lake build StateGen                                          # every state act
lake env lean AuditState.lean > results/state/axioms.txt     # axiom audit
python3 -I tools/state/sample.py                             # the sample read against the text in force (data/state-sample.json)
python3 -I tools/state/report.py --write                     # the numbers in docs/state.md
```

## Every regional act

```sh
python3 -I tools/regions/<region>.py fetch && ... convert    # each Region's source (docs/regions.md, Sources)
python3 -I tools/regions/gu_regioni.py texts lombardia veneto  # the texts that these two sources lack, from the Gazzetta Ufficiale
python3 -I tools/regions/region_index.py                     # one index of every regional act
python3 -I tools/regions/own_repeals.py                      # what the later laws of the Regions with no status repealed
python3 -I tools/regions/region_refs.py                      # read and judge every regional reference
python3 -I tools/regions/region_findings.py                  # classify them
python3 -I tools/regions/repeals_to_read.py                  # the clauses on their repeals that nobody has read yet
python3 -I tools/regions/region_texts.py                     # dates, deadlines, words written twice
python3 -I tools/regions/region_gen_lean.py                  # write RegionGen/** and results/regions/**
lake build RegionGen
lake env lean AuditRegions.lean > results/regions/axioms.txt
python3 -I tools/regions/region_report.py --write            # the numbers in docs/regions.md
```

## Who cites whom

```sh
python3 -I tools/citations.py             # results/citations/ and docs/citations.md, from the references of both
python3 -I tools/citations.py --draw 100  # the rows of the sample to read (data/citations-sample.json)
python3 -I tools/recall.py --draw 270     # the pieces of the texts to read (data/citations-recall.json)
```

## The front page and the tests

```sh
python3 -I tools/readme.py          # README.md, README.it.md, REPRODUCE.md and the pictures in assets/
python3 -I tools/social_preview.py  # assets/social-preview.png from the banner (needs Chrome or Chromium)
python3 -m pytest -q tests
```

Build times are in `results/build-log.txt` and `results/state/build-times.json`.
"""


def pictures(D, X):
    """{path: svg} for the banner and the charts, in both languages and both themes."""
    out = {}
    fmt = {"en": lambda x: n(x, "en"), "it": lambda x: n(x, "it")}
    acts = X["state_acts"] + X["reg_acts"]
    for lang in ("en", "it"):
        E = lang == "en"
        title, sub = (("Italian law in Lean", "Il diritto italiano in Lean") if E else
                      ("Il diritto italiano in Lean", "Italian law in Lean"))
        tag = ("State and regional law, checked by a proof checker" if E else
               "Le leggi dello Stato e delle Regioni, controllate da un verificatore di dimostrazioni")
        stats = [(fmt[lang](acts), "state and regional acts" if E else "atti statali e regionali"),
                 (fmt[lang](X["faults"]), "references to dead text" if E else "rinvii a testo non più vigente"),
                 (fmt[lang](X["thm_total"]), "theorems in Lean" if E else "teoremi in Lean")]
        out[f"assets/banner-{lang}.svg"] = charts.banner(title, sub, tag, stats)
        last = max(X["by_year"])
        yt = {"title": ("When the cited text was repealed" if E else "Quando il testo citato è stato abrogato"),
              "subtitle": (f"References to repealed text in the law in force, by the year of the repeal, {FIRST}-{last} "
                           f"({fmt[lang](X['before'])} more before {FIRST})" if E else
                           f"Rinvii a testo abrogato nel diritto in vigore, per anno dell'abrogazione, {FIRST}-{last} "
                           f"(altri {fmt[lang](X['before'])} prima del {FIRST})"),
              "legend": (["State law", "Regional law"] if E else ["Leggi dello Stato", "Leggi regionali"])}
        peak = max(X["by_year"], key=lambda y: sum(X["by_year"][y]))
        note = f"in {peak}" if E else f"nel {peak}"
        regs = [(g["name"], g["faults"] if g["read"] else None,
                 "original text only: reported apart" if E else "solo testo originario: riportati a parte")
                for g in X["regions"]]
        regs.sort(key=lambda r: (r[1] is None, -(r[1] or 0), r[0]))
        rt = {"title": ("References to repealed or absent text, by Region" if E else
                        "Rinvii a testo abrogato o inesistente, per Regione"),
              "subtitle": (f"In regional laws in force whose source gives the text in force: {fmt[lang](X['reg_faults'])} in all"
                           if E else f"Nelle leggi regionali in vigore di cui la fonte dà il testo vigente: {fmt[lang](X['reg_faults'])} in tutto")}
        for theme in ("light", "dark"):
            out[f"assets/chart-years-{lang}-{theme}.svg"] = charts.years_chart(
                X["by_year"], FIRST, last, yt, theme, lang, fmt[lang], note)
            out[f"assets/chart-regions-{lang}-{theme}.svg"] = charts.region_chart(regs, rt, theme, lang, fmt[lang])
    return out


def outputs():
    D = load()
    X = derived(D)
    files = {"README.md": page(D, X, "en"), "README.it.md": page(D, X, "it"), "REPRODUCE.md": reproduce(),
             "CITATION.cff": citation_cff()}
    files.update(pictures(D, X))
    return files


def main():
    check = "--check" in sys.argv[1:]
    stale = []
    for rel, text in outputs().items():
        path = os.path.join(ROOT, rel)
        text = text if text.endswith("\n") else text + "\n"
        old = open(path).read() if os.path.exists(path) else None
        if old == text:
            continue
        if check:
            stale.append(rel)
            continue
        os.makedirs(os.path.dirname(path) or ROOT, exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
    if stale:
        print("out of date:", ", ".join(stale))
        sys.exit(1)


if __name__ == "__main__":
    main()
