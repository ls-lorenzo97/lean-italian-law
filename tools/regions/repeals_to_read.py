#!/usr/bin/env python3
"""The repeals that nobody has read: published faults on a law, an article or a comma of a Region whose repeal waits for an event, or leaves something
standing, in the words of the clause that repeals it or of the source's note.

A source marks a law as repealed from the day of the repealing act, and its note may say no more than that. The clause may say more: "Dalla data di
entrata in vigore del regolamento di cui all'articolo 32, sono abrogate ...", "ad esclusione dell'articolo 21", "sono fatte salve le disposizioni ...
espressamente richiamate nelle leggi stesse". Whether the event came, and whether the exception holds what a reference names, is for a reader to
find: the reading goes into data/region-repeal-reviews.json, and region_findings.py takes the faults it excuses out of the published ones.

For every published fault the clause is looked for in the repealing act, where the references file says that the act names the law: the comma that
repeals it, the other commi of that article that speak of the repeals, the comma that names the annex where the law is listed, the comma that says from
when the provisions of the clause have effect ("Le disposizioni di cui agli articoli 1 e 2 trovano applicazione dalla data di ..."), and any comma that
keeps the law. An article that the clause points to ("fatto salvo quanto previsto all'articolo 39, comma 8") is read for what it keeps. Where the source
names no repealing act, every act that repeals the law is read. Of a list only the words that lead to it, the item with the law and the sentences that
name no act are on the law. A clause counts when it has the words of an event with no day, of an exception, or of a law that goes on applying with no
last day (open_words). A repeal with no such clause is judged by its note.

Prints one block for each clause or note, with the laws and the number of published faults it bears on, and the number of repeals whose clause no saved
text shows. Needs data/model/regions (the laws, refs/ and findings.jsonl.gz). Writes nothing.

  python3 -I tools/regions/repeals_to_read.py
"""
import collections
import functools
import glob
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

REVIEWS = os.path.join(common.ROOT, "data", "region-repeal-reviews.json")
RESULTS = ("act-repealed", "article-repealed", "comma-repealed")
_MONTH = "|".join(common.MONTHS)

# --- the words of a clause that leave something open ---

_REPEALS = re.compile(r"\babrog", re.I)
_SENTENCE = re.compile(r"(?<=[\w)][\w)][\w)][\w)])\.\s+(?=[A-ZÈÀ])|(?<=\d)\.\s+(?=[A-ZÈÀ])")
_NUMBERED = re.compile(r"\d+\s*/\s*(?:19|20)?\d\d\b|(?:19|20)\d\d\W{0,3}n\w{0,2}\W{0,3}\d|\bn\.\s*\d+\s*(?:,\s*)?del", re.I)  # an act named by its number
# an article and what may stand for its apostrophe, which the texts of Puglia have lost: "dallentrata in vigore"
_TO = r"a(?:(?:lla|llo|lle|gli|i|l)\b|ll(?:['’]|(?=\w)))\s*"
_FROM = r"d(?:(?:alla|allo|alle|agli|ai|al)\b|all(?:['’]|(?=\w)))\s*"
# what a repeal may wait for: a day named by what happens on it
_HAPPENS = (r"(?:data|giorno|momento|termine|atto|scadenza|entrata|approvazione|adozione|emanazione|attuazione|costituzione|insediamento|attivazione|istituzione|"
            r"avvio|inizio|operativit|effettiv|trasferiment|verificarsi|esecutivit|pubblicazione|stipula|conclusione|completamento|nomina|decorrenza|"
            r"\w+\s+legislatura)")
_SINCE = re.compile(rf"(?:\ba\s+(?:decorrere|partire|far\s+data)|\b(?:decorrenza|effetto)(?:\s+a\s+(?:decorrere|partire))?|\bdecorr(?:e|ono|er[aà]|eranno)|"
                    rf"\bdecors[oi]\s[^.;:]{{1,40}}?(?:giorni|mesi|anni))\s+{_FROM}(?!\s*(?:art|comma))", re.I)
_ON = re.compile(rf"\b{_FROM}(?={_HAPPENS})|(?:^|[.;:]\s*|\babrogat[aoie],?\s+)(?:{_TO}|con\s+(?:l['’]|(?:il|lo|la|i|gli|le)\b)\s*)(?={_HAPPENS})"
                 rf"|\b(?:a|in)\s+seguito\s+(?:{_TO}|{_TO.replace('a', 'de', 1)})(?!\s*abrogazion)"
                 r"|\bdecorrenza\s+(?:di\s+cui|ivi|indicat|previst|stabilit)"
                 r"|\b(?:a\s+(?:decorrere|partire|far\s+data)|con\s+(?:decorrenza|effetto))\s*$", re.I)  # a note that ends there
# a day that is known: a date or a year, or the one on which the act itself, or an act named by its number, is published or comes into force
_KNOWN = re.compile(rf"(?:(?:data|giorno)\s+del(?:l['’])?\s*)?(?:primo\s+|\d{{1,2}}[°º]?\s*)(?:{_MONTH}|[./-]\s*\d{{1,2}}\s*[./-])\s*(?:19|20)\d\d"
                    r"|(?:\w+\s+){0,3}(?:19|20)\d\d\b"
                    r"|(?:(?:data|giorno|\w+esimo|successivo|stesso|quello|di|al?|alla|della?)\s+){0,8}(?:su[ao]\s+(?:entrata|pubblicazione)|quello\s+della\s+pubblicazione\s*(?:$|[.;:,)])"
                    r"|(?:dell['’])?(?:entrata\s+in\s+vigore|pubblicazione|attuazione)\s+d\w+\s+(?:present[ei]|quest[aoi]|legge\s+medesima)\b)"
                    r"|(?:data\s+di\s+)?entrata\s+in\s+vigore\s+d\w+['’]?\s*(?:(?:predett|citat|medesim|stess)[ao]\s+)?(?:l\.|legge|r\.|reg|decreto|d\.|dpg)"
                    rf"(?:(?!di\s+cui|previst|artic)[^;:]){{0,60}}?(?:{_NUMBERED.pattern})", re.I)
_EXCEPT = re.compile(r"\b(?:ad?|con(?:\s+l['’])?|fatta)\s*(?:eccezione|esclusione)\b|\btranne\b|\beccett(?:o|uat[aoie]|uando)\b|\blimitatamente\b"
                     r"|\bparzialmente\b|\b(?:non|salvo\s+(?:per\s+)?quanto)\s+espressamente\s+richiamat"
                     r"|\besclus[aoie](?:\s+dall['’]abrogazione|(?=\s+(?:l['’]|(?:il|lo|la|i|gli|le)\b)))", re.I)
_TEXT = (r"[\s'’,]+(?:disposizion|prevision|norm[ae]\b|legg[ei]\b|articol|artt?\.|comm[ai]\b|letter[ae]\b|titol[oi]\b|cap[oi]\b|period|punt[oi]\b|allegat|"
         r"tabell|alinea\b|l\.\s?[rp]\.|applicazion|disciplin)")
_OF_A_TEXT = re.compile(rf"(?:[\s'’,]+\w+){{0,5}}?{_TEXT}", re.I)  # "ad eccezione del primo comma", "di quanto previsto dall'articolo 5"
_A_TEXT = re.compile(rf"(?:[\s'’,]+\w+){{0,2}}?{_TEXT}", re.I)  # "sono fatte salve le altre disposizioni", not "gli effetti prodotti dalle disposizioni"
# "fatto salvo quanto previsto dall'articolo 8, commi 2 e 3 della medesima legge regionale": of the law that is repealed
_OF_ITSELF = re.compile(r"\bsalv[aeio]\s+(?:quanto|il\s+disposto|le\s+(?:previsioni|disposizioni))\b[^.;:]{0,60}?\bart[^.;:]{0,80}?\b(?:medesim|stess)[ao]\s+(?:legge|l\.)", re.I)
_KEEPS = re.compile(r"\b(?:rest(?:a|ano)|riman(?:e|gono))\s+(?:in\s+vigore|applicabil|confermat|disciplinat)"
                    r"|\bcontinua(?:no)?\s+ad?\s+(?:applicar(?:si|e)\b|trovare\s+applicazione|avere\s+efficacia|essere\s+(?:applicat|disciplinat)\w)"
                    r"|\bconservano?\s+(?:la\s+loro\s+)?efficacia|\bin\s+quanto\s+compatibil"
                    r"|\b(?P<saves>rest(?:a|ano)\s+(?:ferm|salv)[aeio]|fatt[aeio]\s+salv[aeio]|ferm[aeio]\s+restando)\b", re.I)
_REFERENCES = re.compile(r"\brichiamat|\brinvi(?:ano|i)\b", re.I)  # of what other laws cite
_POINTER = re.compile(r"\s*quanto\s+(?:previsto|disposto|stabilito)\b", re.I)
# "fatto salvo quanto previsto all'art. 39, comma 8": an exception that stands in another place of the act
_POINTS = re.compile(r"\b(?:salv|ferm)[aeio](?:\s+restando)?\s+(?:quanto|il\s+disposto|le\s+(?:previsioni|disposizioni))\b((?:[^.;:]|(?<=\bart)\.|(?<=\bartt)\.){0,200})", re.I)
_ARTICLES = re.compile(r"\bart(?:icol[oi]|t?\.)\s*((?:\d+|[\s,]|\b(?:da|a|e|ed|bis|ter|quater)\b){1,30})", re.I)
# a rule with a last day, or for cases of the past
_PASSING = re.compile(r"\b(?:fino|sino)\s+a|\bfinch[eé]\b|\brapporti\s+(?:\w+\s+){0,2}(?:sorti|instaurati|in\s+essere)|\bprocediment|\bprocedur|\bdomand|\bistanz|"
                      r"\brichiest|\bin\s+corso\b|\bpendent|\banterior|\bgià\s+\w+t[aeio]\b", re.I)


def _event(s: str) -> str:
    """The words from which the repeal of a sentence starts, when they give no day; "" when there are none."""
    for start in (_SINCE, _ON):
        for m in start.finditer(s):
            if not _KNOWN.match(s, m.end()):
                return s[m.start():m.end() + 80]
    return ""


def _exception(s: str) -> str:
    """The words that leave a text out of the repeal of a sentence, or that limit the repeal to some matter."""
    for m in _EXCEPT.finditer(s):
        if _OF_A_TEXT.match(s, m.end()) or _REPEALS.search(re.split("[:;]", s[:m.end()])[-1]):
            return s[max(0, m.start() - 40):m.end() + 120]
    m = _OF_ITSELF.search(s)
    return s[max(0, m.start() - 40):m.end() + 40] if m else ""


def _kept(s: str) -> str:
    """The words of a sentence that keep a law, or part of it, with no last day."""
    for m in _KEEPS.finditer(s):
        lasting = not _PASSING.search(s) and (not m["saves"] or _A_TEXT.match(s, m.end()) and not _POINTER.match(s, m.end()))
        if lasting or _REFERENCES.search(s):
            return s[max(0, m.start() - 40):m.end() + 120]
    return ""


def open_words(t: str) -> str:
    """The words around an event with no day, an exception or a law that goes on applying; "" when the clause leaves nothing open. Of an event or an
    exception only the sentences that speak of a repeal count, or all of them where none does (an item of a list)."""
    sentences = _SENTENCE.split(t)
    on = [s for s in sentences if _REPEALS.search(s)] or sentences
    return next(filter(None, [f(s) for f, of in ((_event, on), (_exception, on), (_kept, sentences)) for s in of]), "")


# --- the words of a comma that are on one law ---

_QUOTED = re.compile(r"“[^”]*”|«[^»]*»|\"[^\"]*\"")
_ITEM = re.compile(r"\n(?=\s*(?:[-–−•]|\w{1,4}[.)]|\d+\s))")  # a line of an annex: "\n10. legge provinciale 31 gennaio 1977, n. 11"


@functools.lru_cache(None)
def _number(target: str):
    """A pattern of the ways to write the number of a law beside its year: "14 febbraio 1996, n. 3", "n. 3 del 1996", "3/96"."""
    year, n = re.match(r"[^:]+:(\d{4})[^;]*;(.+)", target).groups()
    n, short = re.escape(n), rf"(?:{year}|{year[2:]})(?!\d)"
    day = rf"\d{{1,2}}[°º]?\s*(?:{_MONTH}|[./-]\s*\d{{1,2}}\s*[./-])\s*"
    return re.compile(rf"(?<![\w./-]){n}\s*/\s*{short}|(?<!\d){short}\W{{0,3}}n\w{{0,2}}\W{{0,3}}{n}(?![\w/-])"
                      rf"|(?<![\w./-]){n}\W{{0,3}}del(?:l['’]\s*anno)?\s+(?:{day})?{year}", re.I)


# "regolamento regionale 10 maggio 2001, n. 10" is not l.r. Lazio 10/2001, which is of the same day
_KIND = re.compile(r"\b(?:(regolament|r\.\s?r\b|reg\b)|legg|l\.\s?[rp]\b|decret|d\.\s?p\b)", re.I)


def names(t: str, target: str) -> bool:
    """The text names the law, or the regulation, by its number and its year."""
    kinds = (_KIND.findall(t, max(0, m.start() - 80), m.start()) for m in _number(target).finditer(t))
    return any(not kind or bool(kind[-1]) == target.startswith("regolamento") for kind in kinds)


def _no_titles(t: str) -> str:
    """The text without the words in quotes and without what stands in brackets, the titles of the laws; an exception in brackets is kept, and so is a
    bracket that is not closed."""
    t = _QUOTED.sub(" ", t)
    out, i = [], 0
    while True:
        j = t.find("(", i)
        end = depth = 0
        for k in range(j, min(len(t), j + 600)) if j >= 0 else ():
            depth += (t[k] == "(") - (t[k] == ")")
            if not depth:
                end = k + 1
                break
        if not end:
            return "".join(out) + t[i:]
        out.append(t[i:end] if _EXCEPT.match(t, j + 1) else t[i:j])
        i = end


def said_of(t: str, target: str) -> str:
    """The words of a comma that are on the law: those that lead to a list, the items that name the law, and the sentences that name no act. All of it
    where no item names the law in a way that names() knows."""
    lines = [re.sub(r"\brecante\s*:", "recante", re.sub(r"\s+", " ", x)).strip() for x in _ITEM.split(_no_titles(t))]
    pieces = [(i, p.strip()) for x in lines for s in _SENTENCE.split(x) for i, p in enumerate(re.findall(r"[^:;]+[:;]?", s))]
    on = [p for i, p in pieces if names(p, target) or not _NUMBERED.search(p) or p.endswith(":") and not i and _REPEALS.search(p)]
    return " ".join(on if any(names(p, target) for _, p in pieces) else lines)


def reaches(t: str, target: str, article: int) -> bool:
    """The comma that repeals a law, or part of it, repeals this article: "\u00c8 abrogata la l.r. 20/2004 ..., a esclusione degli articoli 17 e 18" repeals
    neither of the two (l.r. Puglia 5/2010, art. 10)."""
    said = said_of(t, target)
    articles = {int(n) for m in _ARTICLES.finditer(said) for n in re.findall(r"\d+", m[1])}
    return not articles or article in articles and not _exception(said)


def _pointed(words: str, own) -> set:
    """The numbers of the articles that the exceptions of a clause point to; own, the number of its own article, for one that names only commi."""
    out = set()
    for m in _POINTS.finditer(words):
        out |= {int(n) for a in _ARTICLES.finditer(m[1]) for n in re.findall(r"\d+", a[1])} or {own}
    return out


def _pointer(note: str) -> str:
    """The words of a note that point to an exception in an article or a comma of the repealing act."""
    for m in _POINTS.finditer(note):
        if re.search(r"\bcomm[ai]\b|\bart(?:icol[oi]|t?\.)\s*\d", m[1].split(",")[0]):
            return note[max(0, m.start() - 40):m.end()]
    return ""


# --- the clauses of a repealing act ---

_LISTED = re.compile(r"\ballegat", re.I)  # "le leggi elencate nell'allegato B"
_THE_REPEAL = re.compile(r"\babrogazion", re.I)
# "Le disposizioni di cui agli articoli 1 e 2 trovano applicazione dalla data di ...": the day of a repeal in a comma that does not speak of it
_PROVISIONS = re.compile(r"\bdisposizioni\s+di\s+cui\s+a\w+\s+(?:(?P<commi>comm[ai])|articol[oi])\s+((?:\d+|[\s,]|\be\b){1,30})", re.I)
# reasons of the references file: a comma that repeals; the first two need not say "abrogato"
_IN_A_LIST = ("repeal list annex", "list under a repealing lead-in")
_REPEALING = (*_IN_A_LIST, "repealing comma")


def _start(t: str, commi: set, articles: set) -> str:
    """The words from which the provisions of these commi of the same article, or of these articles, have effect, when a comma gives them no day."""
    for s in _SENTENCE.split(_no_titles(t)):
        m = _PROVISIONS.search(s)
        if m and {int(n) for n in re.findall(r"\d+", m[2])} & (commi if m["commi"] else articles):
            return _event(s[m.start():])
    return ""


def commi_on(act: dict, target: str, place, rows: list) -> list:
    """What the act says of the repeal of the law, or of its article place, in the order of the act: [{"art_e", "comma_e", "repeals", "words"}], with the
    open words of each comma or "". rows are the references of the act to the law, as _references() gives them; where none of them is a repeal, the
    clause is any comma that repeals and names the law by its number. A comma that says from when the provisions of the clause have effect is read with
    it. A comma that only names the law, and an article that the clause points to, are read for what they keep: "repeals" is False."""
    on = [r for r in rows if r[1] in (place, None)]
    named, listed = {r[0] for r in on}, {r[0] for r in on if r[2] in _IN_A_LIST}
    kept = {r[0] for r in rows} if place is None else named
    texts = [((a.get("d") or [None])[0], a["e"], c.get("e"), c.get("t") or "") for p in act["parts"] for a in p["articles"] for c in a.get("c") or []]
    clause = {(a, c) for _, a, c, t in texts if (a, c) in listed or (a, c) in named and _REPEALS.search(t)}
    if not any(r[2] in _REPEALING for r in on):
        clause |= {(a, c) for _, a, c, t in texts if _REPEALS.search(t) and names(t, target)}
    articles = {a for a, _ in clause}
    pointed = set().union(*(_pointed(said_of(t, target), n) for n, a, c, t in texts if (a, c) in clause)) - {None}
    out = []
    for n, a, c, t in texts:
        repeal = True
        if (a, c) in clause:
            words = open_words(said_of(t, target))
        elif _REPEALS.search(t) and (a in articles and (_THE_REPEAL.search(t) or not _NUMBERED.search(t)) or listed and _LISTED.search(t)):
            words = open_words(_no_titles(t))
        elif _KEEPS.search(t) and ((a, c) in kept or n in pointed):
            on = [s for s in _SENTENCE.split(said_of(t, target)) if (a, c) in kept or names(s, target) or not _NUMBERED.search(s)]
            repeal, words = False, next(filter(None, map(_kept, on)), "")
        elif _PROVISIONS.search(t):
            of = [(x, c) for p in act["parts"] for x in p["articles"] for c in x.get("c") or [] if (x["e"], c.get("e")) in clause]
            commi = {int(m[0]) for x, c in of if x["e"] == a and (m := re.match(r"\d+", c.get("n") or ""))}
            words = _start(t, commi, {x["d"][0] for x, _ in of if x.get("d")})
            if not words:
                continue
        else:
            continue
        out.append({"art_e": a, "comma_e": c, "repeals": repeal, "words": words})
    return out


# --- what is left to read ---

def _rows(path: str):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        yield from map(json.loads, f)


def _acts(keys: set) -> dict:
    """These laws of the model, by key."""
    out = {}
    for path in glob.glob(os.path.join(common.MODEL, "*.jsonl.gz")):
        if os.path.basename(path).startswith("findings"):
            continue
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                m = re.match(r'\{"key":\s*"([^"]+)"', line)
                if m and m[1] in keys:
                    out[m[1]] = json.loads(line)
    return out


def _references(targets: set) -> dict:
    """{law: {citing act: [(place, article or None, reason)]}} for these laws, from the references file."""
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for path in glob.glob(os.path.join(common.MODEL, "refs", "*.jsonl.gz")):
        if ".findings." in path or ".redirects." in path:
            continue
        for r in _rows(path):
            if r[4] in targets:
                out[r[4]][r[0]].append(((r[2], r[3]), tuple(r[6][:2]) if r[6] else None, r[12]))
    return out


class Readings:
    """data/region-repeal-reviews.json, as far as it says which repeals were read."""

    def __init__(self, path: str):
        doc = json.load(open(path, encoding="utf-8"))
        self.places = {(r["target"], None) for kind in ("partial", "conditional", "whole", "stands") for r in doc.get(kind, [])}
        self.places |= {(r["target"], tuple(r["article"])) for kind in ("provisions", "articles") for r in doc.get(kind, [])}
        settled = doc.get("settled", [])
        self.places |= {(r["target"], tuple(r["article"]) if r.get("article") else None) for r in settled if "clause" not in r}
        self.clauses = {(r.get("target"), *r["clause"]) for r in settled if "clause" in r}  # with a target, read for that law only
        self.citing = {r["target"]: set(r["citing"]) | set(r["not"]) for r in doc.get("kept_for", [])}

    def clause(self, target: str, by: str, c: dict) -> bool:
        return any((t, by, c["art_e"], c["comma_e"]) in self.clauses for t in (None, target))


def repeals(faults) -> dict:
    """The published faults on repealed texts of the Regions, by the text: {(law, article or None): {"citing": [...], "notes": {...}, "by": {...}}}."""
    out = {}
    for f in faults:
        if f["tier"] == "fault" and f["result"] in RESULTS and re.match(r"[^:]*\.(?:regionale|provinciale)[.:]", f["target"]):
            place = tuple(f["d"][:2]) if f["d"] and f["result"] != "act-repealed" else None
            r = out.setdefault((f["target"], place), {"citing": [], "notes": set(), "by": set()})
            r["citing"].append(f["citing"])
            r["notes"].add(f.get("detail") or "")
            r["by"].add(f.get("repealer"))
    return out


def clauses(target: str, place, by: set, refs: dict, acts: dict) -> list:
    """What the repealing acts say of the repeal of this text: [(act, comma as commi_on gives it)]."""
    out = []
    for key in sorted(k for k in by if k) or sorted(k for k, rows in refs.items() if any(why in _REPEALING for _, _, why in rows)):
        if key in acts:
            out += [(key, c) for c in commi_on(acts[key], target, place, refs.get(key, []))]
    return out


def unread() -> tuple:
    """The clauses and notes that leave something open and that no reading covers, with the law and the number of published faults each bears on, and the
    number of repeals whose clause no saved text shows, judged by the note alone."""
    known = Readings(REVIEWS)
    found = repeals(_rows(os.path.join(common.MODEL, "findings.jsonl.gz")))
    refs = _references({t for t, _ in found})
    acts = _acts({k for (t, _), r in found.items() for k in r["by"] | set(refs.get(t, ())) if k})
    out, blind = [], 0
    for (target, place), r in sorted(found.items(), key=lambda x: (x[0][0], x[0][1] or ())):
        citing = [c for c in r["citing"] if c not in known.citing.get(target, ())]
        if (target, place) in known.places or not citing:
            continue
        shown = clauses(target, place, r["by"], refs.get(target, {}), acts)
        said = [(by, c) for by, c in shown if c["words"]]
        unseen = not any(c["repeals"] for _, c in shown)
        blind += unseen
        base = {"target": target, "article": list(place) if place else None, "findings": len(citing)}
        out += [{**base, "by": by, **c} for by, c in said if not known.clause(target, by, c)]
        if not any(c["repeals"] for _, c in said):
            words = next(filter(None, (f(n) for f in ((open_words, _pointer) if unseen else (open_words,)) for n in sorted(r["notes"]))), "")
            out += [{**base, "by": None, "art_e": None, "comma_e": None, "words": words}] if words else []
    return out, blind


def main() -> None:
    left, blind = unread()
    blocks = collections.defaultdict(list)
    for x in left:
        blocks[(x["by"], x["art_e"], x["comma_e"]) if x["by"] else (x["target"], x["words"])].append(x)
    for key, xs in blocks.items():
        print(" ".join(filter(None, key)) if xs[0]["by"] else f"note of {key[0]}")
        for x in xs:
            print(f"  {x['target']}{' art. ' + '.'.join(map(str, x['article'])) if x['article'] else ''}: {x['findings']} published")
        print(f"  {xs[0]['words']}\n")
    repealed = {(x["target"], str(x["article"])) for x in left}
    print(f"{len(blocks)} clauses and notes to read, on {len(repealed)} repeals. No saved text shows the clause of {blind} repeals: their note was read.")


if __name__ == "__main__":
    main()
