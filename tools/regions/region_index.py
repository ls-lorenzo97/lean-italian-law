"""Index every regional law: its status and the designations of its articles and commi.

  python3 -I tools/regions/region_index.py

Reads data/model/regions/*.jsonl.gz (the converters in tools/regions/) and writes
data/model/regions/index.pkl:

  acts[key]  an Act, as tools/state/index.py builds one: kind "legge.regionale" (or
             "regolamento.regionale"), status "live" or
             "repealed" (the source says the law is repealed in full), parts with the article map
  src[key]   the model file it comes from ("toscana")
  dn[(region, date, number)]   -> key
  yn[(region, year, number)]   -> [key, ...]

The status comes from the source (a law repealed in full: "(Legge abrogata da ...)" on
Demetra, "[Abrogata con ...]" and an empty body in the Tuscan files), not from the articles.
"""
import glob
import gzip
import json
import os
import pickle
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "state"))
import common  # noqa: E402
import index as stix  # noqa: E402  (tools/state/index.py)
import cite  # noqa: E402  (tools/cite.py)

INDEX = os.path.join(common.MODEL, "index.pkl")


def region_of(key: str) -> str:
    """"legge.regionale.emilia.romagna:1994-05-12;19" -> "emilia.romagna" (a regulation,
    "regolamento.regionale.piemonte:...", or "legge.statutaria.regionale.lombardia:...", too)."""
    m = (re.match(r"[a-z.]*?\.regionale\.([^:]+):", key) or re.match(r"legge\.statutaria\.([^:]+):", key)
         or re.search(r"\.(provincia\.[a-z]+):", key)  # "legge.provinciale.provincia.trento:1993-08-12;20"
         or re.match(r"[a-z.]*?\.regione\.([^:]+):", key))  # "decreto.presidente.regione.valle.d.aosta:1992-06-24;647"
    return m.group(1)


def kind_of(key: str) -> str:
    m = re.match(r"(.+)\.provincia\.[a-z]+:", key)
    if m:
        return m.group(1)  # "legge.provinciale", "decreto.presidente.provincia"
    m = re.match(r"(.+\.regione)\.[a-z.]+:", key)
    if m:
        return m.group(1)  # "decreto.presidente.regione"
    if ".regionale." not in key:
        return "legge.statutaria"  # "legge.statutaria.marche:2005-01-08;1"
    return key.split(".regionale.")[0] + ".regionale"


# words on another repeal, after the law's own (#66)
_ASIDE = re.compile(
    # "ad esclusione dell'art. 13, abrogato dal comma 2 del medesimo articolo" (l.r. Sardegna 21/1984), "tranne che per gli articoli 11,
    # 12 e 13, successivamente abrogati dall'art. 6 ..." (l.p. Trento 25/1980), "escluso l'art. 3, già abrogato ..." (l.p. 3/1979),
    # "eccetto l'art. 28, successivamente abrogato ..." (l.p. 62/1978)
    r"\b(?:(?:ad?|con)\s+(?:esclusione|eccezione)|fatta\s+eccezione|tranne|eccett[oaie]|esclus[oaie]|salvo)\s+(?:che\s+)?(?:per\s+)?"
    r"(?:d|(?:l['\u2019]|gli|il|i|la|le)\s*(?=art|comm|allegat|tabell))(?:[^.;]|\bartt?\.){0,90}?\babrogat(?!iv)[^.;]*"
    # "Le disposizioni abrogate con la suddetta legge continuano ad applicarsi" (l.r. Sardegna 15/1950), "le leggi abrogate dalla
    # medesima legge regionale" (l.r. Marche 22/1994)
    r"|\b(?:disposizioni(?:\s+legislative)?|norme|leggi)\s+(?:gi(?:\u00e0|a['\u2019])\s+)?abrogate\b[^.;,]*"
    # an earlier one: "La presente legge era già stata abrogata implicitamente dall'art. 26 ..." (l.r. Marche 16/1997), "La sua
    # precedente abrogazione da parte dell'art. 26 ... era subordinata a una condizione" (l.p. Trento 39/1983); of one comma: "Il secondo
    # comma era stato precedentemente abrogato, con decorrenza 1° luglio 1993, dall'art. 29 ..." (l.r. Puglia 17/1990, art. 8)
    r"|\b(?:presente\s+legge|disposizioni\b[^;]{0,400}?)\s+era(?:no)?\s+(?:gi(?:\u00e0|a['\u2019])\s+stat[aeio]|stat[aeio]\s+gi(?:\u00e0|a['\u2019]))\s+abrogat\w+"
    r"|\bprecedente\s+abrogazione\b"
    r"|(?<=[.;]\s)(?:il|i|la|le)\s+(?:\w+\s+)?(?:comm[ai]|letter[ae]|period[oi])\b[^.;]{0,40}?\s+era(?:no)?\s+stat[aeio]\s+(?:\w+\s+)?abrogat\w+"
    # a second one, of what was gone already: "Abrogata dalla legge regionale 4 settembre 1997, n. 36 salvo norma transitoria e
    # successivamente abrogata, salvo norma transitoria, dalla legge regionale 2 aprile 2015, n. 11" (l.r. Liguria 29/1985)
    r"|\be\s+successivamente\s+abrogat[oa]\b"
    # of the law that repealed this one: "dalla legge regionale 9 agosto 1991, n. 35, a sua volta abrogata dall'articolo 30 ..." (l.r.
    # Lazio 25/1986), "1° luglio 1996, n. 25, successivamente abrogata dall'articolo 43 ..." (l.r. Lazio 48/1978), "anche quest'ultima
    # abrogata dall'art. 33 ..." (l.r. Lazio 9/1974)
    r"|\ba\s+sua\s+volta\s+(?:[a-z]+\s+)?abrogat\w+|(?<=\d),\s+(?:successivamente|anche\s+quest['\u2019]ultima)\s+abrogata\b"
    # of one article: "L'art. 15 è da intendersi abrogato dall'art. 14 ..." (l.r. Puglia 29/1990)
    r"|(?<=[.;]\s)l['\u2019]\s*(?:art\.|articolo)\s*\d+(?:\s+(?:bis|ter|quater))?\s+(?:del\s[^;]{0,120}?)?(?:\u00e8|era)\s[^.;]{0,40}?abrogat\w+", re.I)


# words between the repeal and the act: "abrogata, unitamente alle sue successive modifiche ed integrazioni, dall'art. 72"; "abrogata a
# decorrere dalla data del 1 ottobre 2002 per il personale ..., ai sensi dell'articolo 43" (#66)
_BETWEEN = (r"abrogat[oaie]\s*(?:\([^)]{1,80}\)|,?\s*(?:unitamente|insieme|salvo|a\s+decorrere|a\s+far\s+(?:data|tempo)|con\s+(?:effetto|decorrenza)|"
            r"a\s+partire|dalla\s+data|dal(?:l['’]|\s+)\d|in\s+modo\s+indiretto|(?:im|es)plicitamente|totalmente)\b(?:(?!\.\s+(?!in\s+base)[A-Z]|\bin\s+base\s+al?\s)[^;]){0,260}?),?\s*(?<!\bprevisto\s)(?:")
_ART = r"(?=(?:artt?\.|articol|(?:\w+\s+)?comma|allegat|numer|lett|l\.|legge|combinato))"
AFTER_WORDS = [re.compile(_BETWEEN + by + ")" + _ART, re.I) for by in (
    r"(?:dall|ai\s+sensi\s+dell|per\s+effetto\s+dell|in\s+base\s+alle\s+disposizioni\s+dell)['’]\s*|(?:dal|dalla|dallo|dai|dagli|ai\s+sensi\s+del(?:la)?|per\s+(?:il|effetto\s+del))\s+",
    r"di\s+cui\s+all['’]\s*")]


def on_the_repeal(note: str) -> str:
    """A note with the words on another repeal blanked out, at the same length (#66)."""
    first = re.search(r"\babrogat", note, re.I)
    # only after the repeal itself: "Ad esclusione dell'articolo 18, i restanti articoli sono stati abrogati, ... dalla l.r. 36/1997"
    return _ASIDE.sub(lambda m: "_" * len(m.group(0)) if m.start() > first.start() else m.group(0), note)


_REPEALED_BY = re.compile(r"(?<!\bha\s)abrogat\w*\s*,?\s*(?:(?:l['’]\s*)?articolo\s+|(?:il\s+)?comma\s+)?"
                          r"(?:dall['’]|(?:con|da|dal|dalla|dai|dagli|ai\s+sensi|per\s+effetto\s+d\w+(?!['’\s]*abrogazione))(?=\W|l\.))", re.I)


def repeal_part(note: str) -> str:
    """The part of a long note that says who repealed ("Articolo prima sostituito con ..., ed ora
    abrogato con l.r. 6 dicembre 2017, n. 68, art. 12."): the index keeps 160 characters."""
    # the last "abrogato con / da / dall'articolo", not an "abrogate" inside a quoted title ("è stata
    # abrogata dall'articolo 3 della legge regionale 5 dicembre 2005, n. 21 "Riordino normativo ed
    # abrogazione espressa di leggi tacitamente abrogate ...")
    t = on_the_repeal(note or "")
    # nor "l.r. 4 giugno 1996, n. 18, che ha abrogato, dalla data di costituzione del coordinamento ..., la l.r. 12 maggio 1982, n. 18"
    hits = (sorted((m for p in (_REPEALED_BY, *AFTER_WORDS) for m in p.finditer(t)), key=lambda m: m.start())
            or list(re.finditer(r"abrogat(?!iv)", t, re.I)))  # not "fermi restando gli effetti abrogativi"
    if len(note or "") > 150 and hits:
        return note[max(0, hits[-1].start() - 30):]
    return note


# the notes of the regions hold several statements, on the law, the article and its parts: "Legge abrogata dalla l.r. 13/99,
# art. 37 Comma abrogato dal terzo comma dell'art. 1, l.r. 22 dicembre 1997, n. 22"
_PART = (r"(?:comm[ai]|letter[ae]|lett\.|parol[ae]|punt[oi]|numer[oi]|period[oi]|rubrica|aline[ae]|trattin[oi]|capovers[oi]|fras[ei])")
_THE = r"(?:(?:il|lo|la|i|gli|le)\s+|l['’]\s*)?"
# "La legge n. 12 del 2005 è stata poi abrogata dall'art. 75 ...": the law that repealed this one, repealed in its turn
_OTHER = r"la\s+(?:citata\s+|suddetta\s+)?(?:legge|l\.\s*r\.)(?:\s+regionale)?\s+(?:n\.\s*)?\d"
_STATEMENT = re.compile(r"(?:(?<=[.;])\s+|\s+(?-i:(?=[A-Z])))(?=" + _THE + r"(?:(?!legge|articol)[a-zà]+\s+)?(?:" + _PART +
                        r"|articol[oi]|legge|provvedimento|regolamento|titolo|capo)\b(?:\s+[^\s,;]+){0,5}?\s+"
                        r"(?:abrogat|soppress|modificat|sostituit|aggiunt|inserit|introdott)|" + _OTHER + r"[^.;]{0,40}?\sabrogat)", re.I)
_OF_PART = re.compile(r"\W*" + _THE + r"(?:[a-zà]+\s+)?" + _PART + r"(?!\w)", re.I)
_OF_THE_LAW = re.compile(r"[.;:)]\s+(?:legge\s+)?abrogata\b", re.I)  # "Il comma 2 è stato abrogato ... Abrogata dall'art. 3, l.r. ..."
_OF_WHOLE = re.compile(r"\babrogazione\s+de(?:l\s+presente\s+articolo|lla\s+presente\s+legge)"
                       r"|\babrogato\s+(?:il\s+presente\s+articolo|la\s+presente\s+legge)", re.I)
# "La norma citata ha soppresso le parole finali"; "detto art. 14 è stato abrogato ...", of the law that changed the article
_NOT_IT = re.compile(r"\bha\s+soppresso\s+(?:le\s+parole|il\s+(?:comma|periodo))"
                     r"|\bdett[oa]\s+(?:art\.|articolo|legge)(?:\s+[^\s,;]+){1,6}\s+abrogat\w+", re.I)
_LAW = re.compile(r"\W*" + _OTHER + r"*(?:\s*/\s*|\s+del\s+)(?:\d\d)?\d\d\b", re.I)
# "Articolo abrogato dall'art. 30 ... Successivamente è stato abrogato dall'art. 22 ...": an article goes once
_GONE = re.compile(r"\W*(?:il\s+presente\s+)?articolo\s+(?:è\s+stato\s+)?(?:(?:già|prima|dapprima)\s+)?(?:abrogat|soppress)", re.I)
_SUBJECT = re.compile(r"\W*(?:(?:il|la)\s+presente\s+)?(?:articolo|legge|provvedimento|abrogat[oa])\b", re.I)
_AFTER = re.compile(r"(?<=[.;])\s+(?:successivamente|peraltro|pertanto|l['’]\s*inter[oa]|la\s+presente\s+legge)\b.*", re.I)
# "Legge già abrogata dall'art. 18 della l.r. 6/88, è stata richiamata in vigore dalla l.r. 10/93" (l.r. Puglia 22/1979)
_BACK = re.compile(r"\brichiamat\w+\s+in\s+vigore|\brivive\b", re.I)
# "è stata abrogata dal primo comma dell'art. 23, L.R. 11 marzo 1988, n. 11 e, successivamente, dall'allegato B ..."
_TWICE = re.compile(r"\babrogata\b(?:(?!abrogat)[^;]){0,120}?\be,?\s+successivamente,?\s+da", re.I)


def statements(note: str) -> list:
    return _STATEMENT.split(re.sub(r"\s+", " ", note))


def of_another_law(statement: str, number: str, year: str) -> bool:
    """Whether a statement is on a law it names by number and year, and that is not the law of the note."""
    m = _LAW.match(statement)
    return bool(m) and re.findall(r"\d+", m.group(0)) not in ([number, year], [number, year[2:]])


def repeals_the_article(statement: str, number: str = "", year: str = "") -> bool:
    """Whether a statement of a note says that the article it is on, or its law, was repealed."""
    if _OF_WHOLE.search(statement):
        return True
    if _OF_PART.match(statement) or _BACK.search(statement) or of_another_law(statement, number, year):
        return False
    return bool(re.search(r"abrogat(?!iv)|abrogazione|soppress", _NOT_IT.sub("", statement), re.I))


def article_repeal(x: dict, law: str, number: str, year: str) -> str:
    """What the notes on an article of a law repealed in full say of its repeal, or "". All the articles of such a law
    are gone, so a note may as well say that one was reworded or lost a comma (#54). A statement on the article counts
    before one on the law, on whichever comma the source puts it. Where the source does not mark the article as repealed,
    only a statement whose subject is the article or the law is read ("Agenzia soppressa ..."). One on the law gives way
    where the law's own note tells of two repeals: the articles of l.r. Puglia 32/1977 have the second. "Articoli abrogati
    dall'art. 3, comma 5, della l.r. 2/1997", in the notes of article 48 of l.r. Trentino-Alto Adige 4/1993, is on the
    articles the source leaves out after it."""
    notes = [x["note"]] if x.get("note") else x.get("notes") or []
    said = [s for n in notes for s in statements(n) if repeals_the_article(s, number, year) and (x.get("x") or _SUBJECT.match(s))]
    own = ([s for s in said if re.match(r"\W*(?:il\s+presente\s+)?articolo\b", s, re.I)]
           or [n for c in x["c"] for n in c.get("notes") or [] if _GONE.match(n)][:1])
    return " ".join([_AFTER.sub("", re.sub(r"\s+", " ", s)) if _GONE.match(s) else s for s in own] or ([] if _TWICE.search(law) else said))


# "Art. 29" alone on a line of a comma, outside quotation marks, for an article the law does not have
# after its last one: the source ran the next article into the comma before it (Lazio, Campania)
_HEADING = re.compile(r"(?:^|\n)\s*(?:Art\.?|ARTICOLO|Articolo)\s*(\d+)\.?\s*(?=\n|$)")


_OMISSIS = re.compile(r"^\s*[(\[]?\s*omissis\s*[)\]]?[\s.]*$", re.I)


def merged_heading(arts: list, nums: set) -> bool:
    top = max(nums) if nums else 0
    for x in arts:
        for c in x["c"]:
            t = c.get("t") or ""
            for m in _HEADING.finditer(t):
                if int(m.group(1)) > top and not any(a <= m.start(1) < b for a, b in cite.quoted_spans(t)):
                    return True
    return False


def act_of(a: dict):
    law = a.get("status_note") or ""
    number, year = str(a["number"]), a["date"][:4]
    if a["status"] == "repealed" and any(of_another_law(s, number, year) for s in statements(law)):
        law = " ".join(s for s in statements(law) if repeals_the_article(s, number, year)) or law
    told = [s for s in statements(law) if re.search(r"abrogat", s, re.I)]
    if a["status"] == "repealed" and told and all(_OF_PART.match(s) and not _OF_THE_LAW.search(s) for s in told):
        law = ""  # "comma abrogato dall'art. 1, lettera a), L.R. 31 agosto 1995, n. 58", the only note of l.r. Basilicata 18/1978 (#66)
    law = repeal_part(law)
    parts = []
    for p in a["parts"]:
        arts = []
        for x in p["articles"]:
            if a["status"] == "repealed":  # all its articles are gone, marked or not
                x = {**x, "note": repeal_part(article_repeal(x, law, number, year))}
            elif x.get("x"):
                x = {**x, "note": repeal_part(x["note"] if x.get("note") else " ".join(x.get("notes") or []))}
            # a repealed comma's note names the act that repealed it ("Abrogato." / "Comma abrogato
            # con l.r. ..."): the index keeps the note, not the stub
            x = {**x, "c": [{**c, "t": repeal_part(" ".join(c["notes"]))} if c.get("x") and c.get("notes") else c
                            for c in x["c"]]}
            if x.get("omissis") or (x["c"] and all(_OMISSIS.match(c.get("t") or "") for c in x["c"])):
                x = {**x, "c": []}  # "(Omissis)": the source leaves the text out, so its commi are not known
            # "5 ter)": a comma number with a bracket for the dot
            x["c"] = [{**c, "n": re.sub(r"\)\s*$", ".", c["n"])} if re.match(r"^\d+(?:\s*[a-z]+)?\s*\)\s*$", c.get("n") or "") else c
                      for c in x["c"]]
            arts.append({**x, "d": common.desig_of(x)})
        am = stix.article_map(arts)
        if a["status"] == "repealed":  # over the lines on its commi, which the map takes for the last step of a repeal
            said = {}
            for x in arts:  # of two articles with one number, the one with a note
                if x.get("d") and (x["note"] or tuple(x["d"]) not in said):
                    said[tuple(x["d"])] = x["note"][:160]
            am = {d: (gone, commi, said.get(d, note), cnotes) for d, (gone, commi, note, cnotes) in am.items()}
        for lo, hi, note in p.get("gone", []):
            note = repeal_part(note)
            # the articles of a title repealed in full (tools/regions/toscana.py): every plain number
            # between the article before the title and the article after it
            if hi is None:
                continue
            for k in range(lo + 1, hi):
                am.setdefault((k, 0, 0, 0), (True, {}, note[:160], {}))
        bad = sum(1 for x in arts if x.get("d") is None and not re.search(r"\bunic[oa]\b", x.get("n") or "", re.I))
        nums = {d[0] for d in am}
        if nums and not parts and set(range(1, max(nums) + 1)) - nums:
            # plain numbers missing below the last article: the source dropped some articles (Toscana
            # leaves out the chapters a later law repealed, "Legge parzialmente abrogata con ..."), so
            # an article not found may be one of them; refs.choose_part says "unknown", not "missing"
            bad += 1
        if not parts and merged_heading(arts, nums):
            bad += 1  # the source ran the next article into a comma: its articles are not all there
        parts.append((p["name"], am, len(arts), bad))
    if not any(n for _, _, n, _ in parts):
        parts = []  # no article text at the source (an old law kept as a scanned annex): refs.check says "unknown"
    if str(a.get("text") or "").startswith(("original", "originale")) or a["status"] not in ("live", "repealed"):
        # an original text (a bulletin's; Basilicata says "originale (elenco: Testo = Originale)"):
        # articles added since are not in it and repealed ones not marked, so a reference to an article of it is "unknown"; the law is checked as a whole
        parts = []
    return stix.Act(kind_of(a["key"]), a["date"], a["number"], a.get("title", ""), a["status"],
                    law, parts)


def merged(a: dict, b: dict):
    """A law the source splits over two pages (Lazio: "(artt. 1-90)" and "(artt. 91-209)"), as one law:
    the articles of both bodies in order, then the other parts. None for two different acts that
    share a key (another status or title)."""
    if a.get("status") != b.get("status") or (a.get("title") or "").lower()[:30] != (b.get("title") or "").lower()[:30]:
        return None
    body = [p for p in a["parts"] + b["parts"] if not p.get("name")]
    seen, arts = set(), []
    for p in body:
        for art in p["articles"]:
            d = common.desig(art["n"])
            if d and tuple(d) not in seen:
                seen.add(tuple(d))
                arts.append(art)
    arts.sort(key=lambda art: tuple(common.desig(art["n"])))
    rest = [p for p in a["parts"] + b["parts"] if p.get("name")]
    return {**a, "parts": [{**(body[0] if body else {}), "name": "", "articles": arts}] + rest}


_KEY = re.compile(r'"key":\s*"([^"]+)"')


def build() -> dict:
    acts, src = {}, {}
    dn, yn = {}, defaultdict(list)
    seen, twice = set(), set()  # keys a source gives more than once
    for path in common.models():
        for line in gzip.open(path, "rt", encoding="utf-8"):
            m = _KEY.search(line)
            if m:
                (twice if m.group(1) in seen else seen).add(m.group(1))
    first = {}
    for path in common.models():
        slug = os.path.basename(path)[:-len(".jsonl.gz")]
        for line in gzip.open(path, "rt", encoding="utf-8"):
            a = json.loads(line)
            k = a.get("key")
            if not k:
                continue
            if k in acts:
                m = merged(first[k], a) if k in first else None
                if m:
                    first[k], acts[k] = m, act_of(m)
                elif k in first and a.get("status") == "repealed" and first[k].get("status") != "repealed":
                    first[k], acts[k] = a, act_of(a)  # two copies of one law, the newer saying it was repealed
                continue
            if k in twice:
                first[k] = a
            acts[k], src[k] = act_of(a), slug
            if not k.startswith(("legge.regionale.", "legge.provinciale.")):
                continue  # regulations are indexed, but the words name a law by date and number
            r = region_of(k)
            dn[(r, a["date"], str(a["number"]))] = k
            yn[(r, a["date"][:4], str(a["number"]))].append(k)
    return {"acts": acts, "src": src, "dn": dn, "yn": dict(yn)}


def load() -> dict:
    with open(INDEX, "rb") as f:
        ix = pickle.load(f)
    ix["acts"] = {k: stix.Act(*a) for k, a in ix["acts"].items()}
    return ix


# Sardegna's database shows repealed text in square brackets, with the editors' note ("Legge abrogata
# dall'art. 4, comma 4, legge regionale 20 ottobre 2016, n. 24 ...") on an article or a comma, and
# says the law is in force all the same (its validity is "approximated"): 437 such laws were read as
# live, and bracketed commi of live laws as text in force.
_LAW_REPEALED_NOTE = re.compile(r"\s*Legge\s+abrogata\b", re.I)


def bracketed(art: dict) -> list:
    """For each comma of an article, whether it stands inside "[ ... ]" (the bracket opened and closed
    within the article)."""
    out = [False] * len(art.get("c", []))
    start = None
    for i, c in enumerate(art.get("c", [])):
        t = (c.get("t") or "").strip()
        if start is None and t.startswith("["):
            start = i
        if start is not None and t.endswith("]"):
            out[start:i + 1] = [True] * (i + 1 - start)
            start = None
    return out


def sardegna_repeals(a: dict) -> dict:
    """The law as its brackets and notes say: repealed in full when a note says "Legge abrogata", a
    bracketed comma repealed."""
    note = next((n for p in a.get("parts", []) for x in p.get("articles", [])
                 for y in [x] + x.get("c", []) for n in (y.get("notes") or []) if _LAW_REPEALED_NOTE.match(n)), None)
    if a.get("status") == "live" and note:
        a = {**a, "status": "repealed", "status_note": note}
    parts = []
    for p in a.get("parts", []):
        arts = []
        for x in p.get("articles", []):
            br = bracketed(x)
            if any(b and not c.get("x") for b, c in zip(br, x.get("c", []))):
                x = {**x, "c": [{**c, "x": True} if b else c for b, c in zip(br, x["c"])]}
                if all(c.get("x") for c in x["c"]) and not x.get("x"):
                    # every comma in brackets: the article is gone
                    x = {**x, "x": True, "note": next((n for c in x["c"] for n in (c.get("notes") or [])), "")}
            arts.append(x)
        parts.append({**p, "articles": arts})
    return {**a, "parts": parts}


def normalise() -> None:
    """Rewrite the Sardegna file as its brackets and notes say (idempotent)."""
    path = os.path.join(common.MODEL, "sardegna.jsonl.gz")
    if not os.path.exists(path):
        return
    n = 0
    with gzip.open(path, "rt", encoding="utf-8") as f, gzip.open(path + ".tmp", "wt", encoding="utf-8") as o:
        for line in f:
            if not line.strip():
                continue
            a = json.loads(line)
            b = sardegna_repeals(a)
            n += b != a
            o.write(json.dumps(b, ensure_ascii=False) + "\n")
    os.replace(path + ".tmp", path)
    print("sardegna:", n, "laws read again from their brackets and notes")


def main() -> None:
    normalise()
    ix = build()
    with open(INDEX + ".tmp", "wb") as f:
        pickle.dump({**ix, "acts": {k: tuple(a) for k, a in ix["acts"].items()}}, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(INDEX + ".tmp", INDEX)
    from collections import Counter
    print(len(ix["acts"]), "regional laws", Counter((ix["src"][k], a.status) for k, a in ix["acts"].items()))


if __name__ == "__main__":
    main()
