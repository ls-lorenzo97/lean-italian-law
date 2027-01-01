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
  in_force[key]                -> the day on which the act came into force (in_force.py), where the source lets it be told

The status comes from the source (a law repealed in full: "(Legge abrogata da ...)" on
Demetra, "[Abrogata con ...]" and an empty body in the Tuscan files), not from the articles.
"""
import csv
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
import desig  # noqa: E402  (tools/desig.py)
import in_force  # noqa: E402
import own_notes  # noqa: E402

INDEX = os.path.join(common.MODEL, "index.pkl")
CLAUSES = os.path.join(common.ROOT, "results", "regions", "repeal-clauses.csv")
REPEAL_REVIEWS = os.path.join(common.ROOT, "data", "region-repeal-reviews.json")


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
    # abrogata dall'art. 33 ..." (l.r. Lazio 9/1974), "la quale a sua volta è stato abrogato ..." (r.r. Puglia 5/2020, art. 10)
    r"|\b(?:a\s+)?sua\s+volta\s*,?\s+(?:(?:\u00e8\s+)?[a-z]+\s+)?abrogat\w+"
    r"|(?<=\d),\s+(?:successivamente|anche\s+quest['\u2019]ultima)\s+abrogata\b"
    # of one article: "L'art. 15 è da intendersi abrogato dall'art. 14 ..." (l.r. Puglia 29/1990), "il solo art. 54 quater, eccettuato da
    # quest'abrogazione, è stato successivamente abrogato dall'art. 44 ..." (l.p. Trento 10/1993); of an article of the law that repealed:
    # "L'art. 13, comma 1 della legge provinciale sul volontariato 2025 è stato abrogato ..." (l.p. Trento 8/1992)
    r"|(?<=[.;]\s)(?:l['\u2019]\s*|il\s+solo\s+)(?:art\.|articolo)\s*\d+(?:\s+(?:bis|ter|quater))?(?:,\s+comma\s+\d+|,\s[^,;]{1,60},)?\s+"
    r"(?:del(?:la)?\s[^;]{0,120}?)?(?:\u00e8|era)\s[^.;]{0,40}?abrogat\w+", re.I)


# words between the repeal and the act: "abrogata, unitamente alle sue successive modifiche ed integrazioni, dall'art. 72"; "abrogata a
# decorrere dalla data del 1 ottobre 2002 per il personale ..., ai sensi dell'articolo 43" (#66); "abrogata - unitamente alla ... - dall'art. 15"
# (Basilicata); "abrogato in seguito all'abrogazione dell'intero Capo I dall'art. 1", "abrogato, agli effetti dell'art. 59 ..., dall'art. 20" (Sardegna);
# "abrogate, al pari della presente legge, dall'art. 17", "abrogata (unitamente alla ...) prima dall'art. 19 ..., in seguito dall'art. 12" (Basilicata)
_BETWEEN = (r"abrogat[oaie]\s*(?:\([^)]{1,80}\)|(?:,|-)?\s*(?:unitamente|insieme|salvo|a\s+decorrere|a\s+far\s+(?:data|tempo)|con\s+(?:effetto|decorrenza)|"
            r"a\s+partire|dalla\s+data|dal(?:l['’]|\s+)\d|in\s+modo\s+(?:indirett|tacit)o|(?:im|es)plicitamente|tacitamente|totalmente|"
            r"agli\s+effetti|ai\s+sensi\s+e\s+per\s+gli\s+effetti|in\s+seguito\s+all['’]\s*abrogazione|al\s+pari|ad?\s+(?:eccezione|esclusione))\b"
            r"(?:(?!\.\s+(?!in\s+base)[A-Z]|\bin\s+base\s+al?\s)[^;]){0,260}?),?\s*(?:prima\s+)?(?<!\bprevisto\s)(?:")
_ART = r"(?=(?:a?artt?\.|articol|(?:\w+\s+)?comma|allegat|numer|lett|l\.|legge|combinato))"
AFTER_WORDS = [re.compile(_BETWEEN + by + ")" + _ART, re.I) for by in (
    r"(?:dall|ai\s+sensi\s+dell|per\s+effetto\s+dell|in\s+base\s+alle\s+disposizioni\s+dell)['’]\s*|(?:dal|dalla|dallo|dai|dagli|ai\s+sensi\s+del(?:la)?|per\s+(?:il|effetto\s+del)|in\s+base\s+alle\s+disposizioni\s+del(?:la)?)\s+",
    r"di\s+cui\s+all['’]\s*")]
# "Articolo abrogato, a decorrere dal 1° gennaio 2026, con l.r. 8 agosto 2025, n. 45" (Toscana)
AFTER_WORDS.append(re.compile(r"abrogat[oaie]\s*,?\s*a\s+decorrere\s+dal[^;.,]{0,40},\s*con\s+(?=l\.)", re.I))
_BY = r"(?:dall['’]\s*|dall[ao]\s+|dal\s+)" + _ART
# "abrogato dall'art. 44, a decorrere da quanto previsto dall'art. 45, comma 4, della L.R. 6 dicembre 2012, n. 42", "abrogato a seguito dell'entrata in
# vigore dell'art. 1 della L.R. 19 novembre 2014, n. 35" (Liguria)
AFTER_WORDS.append(re.compile(r"abrogat[oaie]\s+(?:dall['’]\s*art\.\s*\d+\s*,\s*a\s+decorrere\s+da\s+quanto\s+previsto\s+dall['’]\s*|a\s+seguito\s+dell['’]\s*entrata\s+in\s+vigore\s+"
                              r"dell['’]\s*)(?=art)", re.I))
# "abrogato, così come previsto dall'art. 20, comma 2, della L.R. 9/2017" (Liguria), "abrogata in quanto incompatibile, come disposto dall'art.36" (Basilicata)
AFTER_WORDS.append(re.compile(r"abrogat[oaie]\s*,?\s*(?:in\s+quanto\s+incompatibile\s*,?\s*)?(?:cos(?:ì|i['’]?)\s+)?come\s+(?:previst|dispost|stabilit)o\s+" + _BY, re.I))
# what went with something else: "abrogati per effetto dell'abrogazione delle citate leggi operata dall'art. 13", "privo di efficacia a seguito
# dell'abrogazione della l.r. 9 gennaio 1995, n. 1, disposta dall'allegato A" (Calabria), "della sostituzione dei commi 5, 6, e 8 disposta dall'art. 9" (Sardegna)
AFTER_WORDS.append(re.compile(r"(?:abrogat[oaie]\s+per\s+effetto|\bpriv[oaie]\s+di\s+efficacia\s+a\s+seguito)\s+dell(?:['’]\s*abrogazione|a\s+sostituzione)\b[^;]{0,200}?"
                              r"\b(?:operata|disposta)\s+" + _BY, re.I))


def on_the_repeal(note: str) -> str:
    """A note with the words on another repeal blanked out, at the same length (#66). Where it has no other word for the repeal,
    "Articolo soppresso dall'art. 13, comma 2, L.R. 14 luglio 2006, n. 11" (l.r. Basilicata 11/1997) is read as "abrogato"."""
    if not re.search(r"abroga", note, re.I):
        note = re.sub(r"\bsoppress(?=[oaie]\b)", " abrogat", note, flags=re.I)
    first = re.search(r"\babrogat", note, re.I)
    # only after the repeal itself: "Ad esclusione dell'articolo 18, i restanti articoli sono stati abrogati, ... dalla l.r. 36/1997"
    return _ASIDE.sub(lambda m: "_" * len(m.group(0)) if m.start() > first.start() else m.group(0), note)


_REPEALED_BY = re.compile(r"(?<!\bha\s)abrogat\w*\s*,?\s*(?:(?:l['’]\s*)?articolo\s+|(?:il\s+)?comma\s+|sia\s+)?"
                          r"(?:dall['’]|(?:con|da|dal|dalla|dai|dagli|ai\s+sensi|per\s+effetto\s+d\w+(?!['’\s]*abrogazione))(?=\W|l\.))", re.I)


# "La Corte Costituzionale con sentenza n. 68/2011 ha dichiarato l'illegittimità ...", "Articolo dichiarato costituzionalmente illegittimo ..."
_ANNULLED = re.compile(r"(?:\bLa\s+Corte\s+costituzionale|(?-i:Articolo|Comma|Legge|Regolamento)\s+dichiarat[oa])\b"
                       r"(?:[^.;]|\.(?!\s+(?-i:[A-Z])))*?(?:illegittim|incostituzional)", re.I)


# "L'art. 33 della legge provinciale sugli interventi a favore dell'economia 2023 ha abrogato questa legge eccettuando ..." (l.p. Trento 6/1999);
# "L'art. 7, comma 2 della L.R. 10 gennaio 2013, n. 1 abroga l'intero articolo" (l.r. Calabria 3/1987)
REPEALED_THIS = re.compile(r"\bha(?:nno)?\s+abrogato\s+(?:quest[ao]|(?:il|la)\s+presente)\s+(?:articolo|legge|regolamento)\b|\babroga\s+l['’]\s*intero\s+articolo\b", re.I)


def repeal_part(note: str) -> str:
    """The part of a long note that says who repealed ("Articolo prima sostituito con ..., ed ora
    abrogato con l.r. 6 dicembre 2017, n. 68, art. 12."), or else that the Constitutional Court
    annulled the text: the index keeps the first stix.KEPT characters."""
    # the last "abrogato con / da / dall'articolo", not an "abrogate" inside a quoted title ("è stata
    # abrogata dall'articolo 3 della legge regionale 5 dicembre 2005, n. 21 "Riordino normativo ed
    # abrogazione espressa di leggi tacitamente abrogate ...")
    t = on_the_repeal(note or "")
    # nor "l.r. 4 giugno 1996, n. 18, che ha abrogato, dalla data di costituzione del coordinamento ..., la l.r. 12 maggio 1982, n. 18"
    hits = (sorted((m for p in (_REPEALED_BY, *AFTER_WORDS) for m in p.finditer(t)), key=lambda m: m.start())
            or list(re.finditer(r"abrogat(?!iv)|\babrogazione\s+da:", t, re.I)))  # not "fermi restando gli effetti abrogativi"
    if len(note or "") > 150 and hits:
        this = REPEALED_THIS.search(t)
        if this and not re.search(r"abrogat(?!iv)", t[:this.start()], re.I):  # its sentence, which begins with the act that repealed
            return note[max((m.end() for m in re.finditer(r"[.;]\s+(?=[A-Z\u00c8])", t[:this.start()])), default=0):]
        return note[max(0, hits[-1].start() - 30):]
    rulings = list(_ANNULLED.finditer(t)) if len(t) > 150 else []
    return note[rulings[-1].start():] if rulings else note


# "Legge abrogata dall'art. 55 ...; il solo art. 54 quater, eccettuato da quest'abrogazione, è stato successivamente abrogato dall'art. 44
# della l.p. 22 aprile 2014, n. 1 (...)" (l.p. Trento 10/1993)
_KEPT_THEN = re.compile(r"(?<=;\s)il\s+solo\s+(art\.\s*\d+(?:\s+[a-z]+)?),\s+eccettuato\s+da\s+quest['\u2019]abrogazione,.*", re.I | re.S)


def on_one_article(note: str) -> tuple:
    """(number, words) of the one article that the repeal of a law had kept and a later one took; (None, "") for any other note."""
    m = _KEPT_THEN.search(note or "")
    return (tuple(common.desig(m.group(1).capitalize())), m.group(0)) if m else (None, "")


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


# what a source writes in the place of a repealed text: "Abrogato.", "(Articolo abrogato dalla l.r. 12/2004)", "(Omissis)"
_IN_ITS_PLACE = re.compile(r"\W*(?:(?:(?:articol[oi]|art\.|comm[ai])\s+)?(?:abrogat|soppress)[oaie]\b|omissis\b|$)", re.I)


def in_its_place(text: str) -> str:
    """The text of a repealed article or comma where it speaks of the repeal, and "" for the provision's own words, which a
    source keeps struck through or in brackets: "[Il comma 2 dell'articolo 2 della l.r. 34/2003 è abrogato." (l.r. Lazio 9/2005,
    art. 68) does not say who repealed that article."""
    return text if _IN_ITS_PLACE.match(text) else ""


# "Articoli abrogati dall'art. 74, l.r. 11 dicembre 2001, n. 31. Gli artt. 6, 7, 8, 9, 10, 11, 12, 13, 14 e 15 erano già stati abrogati
# dall'art. 19, l.r. 5 settembre 1992, n. 46.", on l.r. Marche 25/1980 and on each of its articles
_SOME_BEFORE = re.compile(r"(?:^|(?<=[.;]\s))gli\s+(?:artt\.|articoli)\s+(\d[\d\s,ebistrqua]{0,120}?)\s+(?:di\s+quest[ao]\s+\w+\s+)?"
                          r"erano\s+(?:già\s+)?stati\s+abrogati\b", re.I)


def its_own(note: str, d=None) -> str:
    """What a note on several articles says of the one with the number d, or of the law: without the earlier repeal of some of
    them, or that repeal alone where d is one."""
    m = _SOME_BEFORE.search(note)
    if not m:
        return note
    some = {tuple(common.desig("Art. " + n.strip())) for n in re.split(r",|\be\b", m.group(1))}
    return note[m.start():] if d and tuple(d) in some else note[:m.start()].strip()


OR = " (oppure) "


def left_out(ranges: list) -> tuple:
    """(after, before, note) for the articles that the source leaves out because they were repealed, once for each place. Where the
    ones missing at one place were repealed by two acts the note has the words on both, with OR between them: of which of the two
    an article was, the source does not say."""
    notes = {}
    for lo, hi, note in ranges:
        notes.setdefault((lo, hi), {})[repeal_part(note)[:stix.KEPT]] = None
    return tuple((*place, OR.join(said)) for place, said in notes.items())


def act_of(a: dict):
    law = its_own(a.get("status_note") or "")
    number, year = str(a["number"]), a["date"][:4]
    if a["status"] == "repealed" and any(of_another_law(s, number, year) for s in statements(law)):
        law = " ".join(s for s in statements(law) if repeals_the_article(s, number, year)) or law
    told = [s for s in statements(law) if re.search(r"abrogat", s, re.I)]
    if a["status"] == "repealed" and told and all(_OF_PART.match(s) and not _OF_THE_LAW.search(s) for s in told):
        law = ""  # "comma abrogato dall'art. 1, lettera a), L.R. 31 agosto 1995, n. 58", the only note of l.r. Basilicata 18/1978 (#66)
    law = repeal_part(law)
    parts, body_gone = [], ()
    for p in a["parts"]:
        arts = []
        for x in p["articles"]:
            if x.get("note") and x["c"] and (x["c"][0].get("t") or "").startswith(x["note"]):
                x = {**x, "note": in_its_place(x["note"])}  # the converters give a repealed article without a note its own text
            d = common.desig_of(x)
            x = {**x, "note": its_own(x.get("note") or "", d), "notes": [its_own(n, d) for n in x.get("notes") or []]}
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
            arts.append({**x, "d": d})
        am = stix.article_map(arts, lambda c: c["t"] if c.get("notes") else in_its_place(c.get("t") or ""))
        if a["status"] == "repealed":  # over the lines on its commi, which the map takes for the last step of a repeal
            said = {}
            for x in arts:  # of two articles with one number, the one with a note
                if x.get("d") and (x["note"] or tuple(x["d"]) not in said):
                    said[tuple(x["d"])] = x["note"][:stix.KEPT]
            am = {d: (gone, commi, said.get(d, note), cnotes) for d, (gone, commi, note, cnotes) in am.items()}
        gone = left_out(p.get("gone", []))
        for lo, hi, note in gone:
            # the articles of a title repealed in full (tools/regions/toscana.py): every plain number between the article before
            # the title and the article after it. How many more there were, with a suffix or after the last article, the source does
            # not say. Trento prints every article that stands, so there any other number that is cited is one of them
            # (region_refs.choose_part). The page of Toscana shows of such a title the heading alone, and not an article that a
            # later law put there (5 bis in l.r. 3/1994)
            for k in range(lo + 1, hi or 0):
                am.setdefault((k, 0, 0, 0), (True, {}, note, {}))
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
        body_gone = gone if len(parts) == 1 else body_gone
    if not any(n for _, _, n, _ in parts):
        parts = []  # no article text at the source (an old law kept as a scanned annex): refs.check says "unknown"
    if str(a.get("text") or "").startswith(("original", "originale")) or a["status"] not in ("live", "repealed"):
        # an original text (a bulletin's; Basilicata says "originale (elenco: Testo = Originale)"):
        # articles added since are not in it and repealed ones not marked, so a reference to an article of it is "unknown"; the law is checked as a whole
        parts = []
    return stix.Act(kind_of(a["key"]), a["date"], a["number"], a.get("title", ""), a["status"],
                    law, parts, gone=body_gone if parts and region_of(a["key"]) == "provincia.trento" else ())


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


# 'In base all'art. 9 della l.p. 12 settembre 2008, n. 16 questa legge può essere citata usando solo il titolo breve "legge provinciale
# sulla scuola"' (a note of the site) and 'Questa legge è citata usando il seguente titolo breve: "legge provinciale sullo sport 2016"'
_SHORT_TITLE = re.compile(r"\btitolo\s+breve\b[^\"\u201c\u00ab\u201d\u00bb.;]{0,60}[\"\u201c\u00ab]([^\"\u201d\u00bb]{5,160})[\"\u201d\u00bb]", re.I)


def short_titles(act: dict) -> set:
    """The words by which a law of Trento is cited without its date and number, from its own notes and text; small letters, single
    blanks and straight apostrophes."""
    arts = [art for p in act["parts"] for art in p["articles"]]
    said = [*(act.get("notes") or []), *(n for art in arts for n in art.get("notes") or []), *(c.get("t") or "" for art in arts for c in art["c"])]
    return {" ".join(m.group(1).replace("\u2019", "'").lower().split()) for t in said for m in _SHORT_TITLE.finditer(t)}


def regulation_number(number: str) -> str:
    """The number of a regulation as it is compared, with no zero before it and no letters after: "0463/Pres." is 463, "10/R" is 10,
    "6-16/Leg" and "7-25/Legisl." are 6-16 and 7-25."""
    m = re.match(r"\s*0*(\d+)(?:\s*[-\u2013]\s*(\d+))?", str(number))
    return "-".join(g for g in m.groups() if g) if m else str(number)


_REGULATION = re.compile(r'"?(?:regolamento\.(?!consiglio)|decreto\.presidente\.)')


def regulations(keys) -> dict:
    """The regulations among the acts: "rdn", {(region, day, number): key} where one alone has the three, and "ryn",
    {(region, year, number): [keys]}. The decrees of a President that the sources give are regulations."""
    rdn, ryn = defaultdict(list), defaultdict(list)
    for k in keys:
        if _REGULATION.match(k):
            when, number = k.split(":", 1)[1].split(";", 1)
            n = regulation_number(number)
            rdn[region_of(k), when, n].append(k)
            ryn[region_of(k), when[:4], n].append(k)
    return {"rdn": {x: ks[0] for x, ks in rdn.items() if len(ks) == 1}, "ryn": dict(ryn)}


def build() -> dict:
    acts, src, short, days, unread = {}, {}, defaultdict(set), {}, {}

    def take(key, record):
        acts[key], days[key], unread[key] = act_of(record), in_force.day(record), in_force.unread(record)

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
                    first[k] = m
                    take(k, m)
                elif k in first and a.get("status") == "repealed" and first[k].get("status") != "repealed":
                    first[k] = a
                    take(k, a)  # two copies of one law, the newer saying it was repealed
                continue
            if k in twice:
                first[k] = a
            take(k, a)
            src[k] = slug
            for title in short_titles(a) if region_of(k) == "provincia.trento" else ():
                short[title].add(k)
            r = region_of(k)
            if not k.startswith(("legge.regionale.", "legge.provinciale.")):
                continue  # regulations have an index apart: one can have the day and the number of a law
            dn[(r, a["date"], str(a["number"]))] = k
            yn[(r, a["date"][:4], str(a["number"]))].append(k)
    read = {k: e["in_force"] for k, e in in_force.READ.items() if "in_force" in e}  # the model lacks some of these acts
    return {"acts": acts, "src": src, "dn": dn, "yn": dict(yn), **regulations(acts),
            "short": {t: min(ks) for t, ks in short.items() if len(ks) == 1}, "in_force": {**read, **days}, "unread": {k: words for k, words in unread.items() if words}}


def load(clauses: str | None = CLAUSES) -> dict:
    """The index, with the repeals of repeal-clauses.csv over it."""
    with open(INDEX, "rb") as f:
        ix = pickle.load(f)
    ix["acts"] = {k: stix.Act(*a) for k, a in ix["acts"].items()}
    ix["acts"] = with_clauses(ix["acts"], clause_rows(clauses))
    return ix


def clause_rows(clauses: str | None = CLAUSES) -> list:
    """The rows of repeal-clauses.csv; none without the file."""
    if not clauses or not os.path.exists(clauses):
        return []
    with open(clauses, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def clause_words(row: dict) -> str:
    """"dall'art. 30, comma 1, della l.r. 16 febbraio 2010, n. 11, a decorrere dal 1 gennaio 2011": what repealed, as the sources'
    notes write it."""
    day = lambda d: f"{int(d[8:])} {list(common.MONTHS)[int(d[5:7]) - 1]} {d[:4]}"  # noqa: E731
    date, number = row["by"].split(":", 1)[1].split(";", 1)
    place = re.sub(r"(?i)^(?:articolo|art)\b\.?\s*", "", row["by_article"]).strip(" .")
    comma = re.match(r"[\w -]*", row["by_comma"])[0].strip()
    of = (f"della l.{'p' if 'provincia' in row['by'] else 'r'}." if row["by"].startswith("legge.") else "del d.p.reg." if "friuli" in row["by"]
          else "del d.P.P." if row["by"].startswith("decreto.presidente.provincia.") else "del d.P.G.P." if row["by"].startswith("decreto.presidente.giunta.provinciale.")
          else "del r.r.")
    act = f"{of} {day(date)}, n. {number}"
    return f"dall'art. {place}" + f", comma {comma}," * bool(comma) + f" {act}" + (f", a decorrere dal {day(row['from'])}" if row["from"] else "")


def _comma(words: str) -> tuple:
    return desig.parse_comma(*re.match(r"(\d+)(?:-(\w+))?", words).groups())


def with_clauses(acts: dict, rows) -> dict:
    """The index with the repeals that a Region's own later laws wrote (tools/regions/own_repeals.py), on the laws whose source gives
    no status. Of their articles it holds only those (only_ended). The acts given stay as they are."""
    out = dict(acts)
    for row in rows:
        a = out.get(row["target"])
        if a is None or acts[row["target"]].status:
            continue
        said = clause_words(row)
        if not row["article"]:
            out[row["target"]] = a._replace(status="repealed", note=("Abrogata " if row["target"].startswith("legge.") else "Abrogato ") + said)
            continue
        arts, d = dict(a.parts[0][1]) if a.parts else {}, tuple(common.desig(row["article"]))
        gone, commi, note, cnotes = arts.get(d, (False, {}, "", {}))
        if row["comma"] and not gone:
            arts[d] = (False, {**commi, _comma(row["comma"]): True}, "", {**cnotes, _comma(row["comma"]): "Comma abrogato " + said})
        elif not gone:
            arts[d] = (True, {}, "Articolo abrogato " + said, {})
        out[row["target"]] = a._replace(parts=[("", arts, 0, 1)])
    return out


def only_ended(a) -> bool:
    """The articles held of the act are only those that later laws repealed, in whole or in part: of every other nothing is known."""
    return len(a.parts) == 1 and not a.parts[0][2]


def by_law(rows) -> dict:
    """What the clauses ended inside each law: {law: {article: None for the whole of it, or the commi}}."""
    out = {}
    for row in rows:
        if row["article"]:
            commi = out.setdefault(row["target"], {}).setdefault(tuple(common.desig(row["article"])), set())
            if not row["comma"]:
                out[row["target"]][tuple(common.desig(row["article"]))] = None
            elif commi is not None:
                commi.add(_comma(row["comma"]))
    return out


def marked(act: dict, ended: dict) -> dict:
    """The parsed act, with the articles and commi that the clauses ended marked as repealed: what they say cites nothing any more."""
    for a in act["parts"][0]["articles"] if act.get("key") in ended and act["parts"] else ():
        commi = ended[act["key"]].get(tuple(a.get("d") or ()), ())
        if commi is None:
            a["x"] = True
        for c in a["c"] if commi else ():
            if stix.comma_desig(c) in commi:
                c["x"] = True
    return act


# Sardegna's database shows repealed text in square brackets, with the editors' note ("Legge abrogata
# dall'art. 4, comma 4, legge regionale 20 ottobre 2016, n. 24 ...") on an article or a comma, and
# says the law is in force all the same (its validity is "approximated"): 437 such laws were read as
# live, and bracketed commi of live laws as text in force.
_LAW_REPEALED_NOTE = re.compile(r"\s*Legge\s+abrogata\b", re.I)


def bracketed(art: dict) -> list:
    """For each comma of an article, whether it stands inside "[ ... ]" (the bracket opened and closed
    within the article). A bracket closed before the end of a comma, with more words after it, holds a
    sentence and no comma."""
    out = [False] * len(art.get("c", []))
    start, depth, end = None, 0, None
    for i, c in enumerate(art.get("c", [])):
        t = (c.get("t") or "").strip()
        if start is None and t.startswith("["):
            start, depth, end = i, 0, None
        if start is None:
            continue
        for sign in re.findall(r"[\[\]]|[^\[\]]+", t):
            if depth <= 0 and re.search(r"\w", sign):  # words outside the brackets
                start = None
                break
            depth += {"[": 1, "]": -1}.get(sign, 0)
        if start is None:
            continue
        if t.rstrip(" .;,").endswith("]"):  # "... le imprese] .": l.r. 33/1988, art. 11
            end = i
        if end is not None and (depth <= 0 or i + 1 == len(out)):  # with a bracket too many, "[[", one stays open
            out[start:end + 1] = [True] * (end + 1 - start)
            start = None
    return out


# "Articolo sostituito dall'art. 2, comma 1, legge regionale 7 novembre 2012, n. 21 ... Il testo originario era ...": the brackets
# hold the words that the article had before another law wrote it anew
_ONLY_REPLACED = re.compile(r"\s*Articolo\s+(?:così\s+)?sostituito\b(?!.*(?:abrogat|soppress|illegittim))", re.I | re.S)
_OLD_WORDS = re.compile(r"\bIl\s+testo\s+(?:originario|previgente|precedente)\b.*", re.I | re.S)


def only_replaced(x: dict) -> bool:
    """Whether all that the notes say of an article in brackets is that another law wrote it anew."""
    notes = {_OLD_WORDS.sub("", n) for y in [x] + x.get("c", []) for n in (y.get("notes") or [])}
    return bool(notes) and all(_ONLY_REPLACED.match(n) for n in notes)


def sardegna_repeals(a: dict) -> dict:
    """The law as its brackets and notes say: repealed in full when a note says "Legge abrogata", a
    bracketed comma repealed, an article that was only replaced in force."""
    note = next((n for p in a.get("parts", []) for x in p.get("articles", [])
                 for y in [x] + x.get("c", []) for n in (y.get("notes") or []) if _LAW_REPEALED_NOTE.match(n)), None)
    if a.get("status") == "live" and note:
        a = {**a, "status": "repealed", "status_note": note}
    parts = []
    for p in a.get("parts", []):
        arts = []
        for x in p.get("articles", []):
            if a.get("status") == "live" and only_replaced(x):
                arts.append({**{k: v for k, v in x.items() if k != "x"}, "c": [{k: v for k, v in c.items() if k != "x"} for c in x["c"]]})
                continue
            br = bracketed(x)
            if any(b and not c.get("x") for b, c in zip(br, x.get("c", []))):
                x = {**x, "c": [{**c, "x": True} if b else c for b, c in zip(br, x["c"])]}
                if all(c.get("x") for c in x["c"]) and not x.get("x"):
                    # every comma in brackets: the article is gone
                    x = {**x, "x": True, "note": next((n for c in x["c"] for n in (c.get("notes") or [])), "")}
            arts.append(x)
        parts.append({**p, "articles": arts})
    return {**a, "parts": parts}


def repeal_reviews() -> tuple:
    """What a reading of the repealing acts found (data/region-repeal-reviews.json): the laws that were repealed, {key: note},
    also where the repeal leaves some articles or waits for an event, with "" for a law that stands whatever its note says; and
    the articles that were repealed while their source keeps the text, {key: {(number, suffix): note}}, or their commi, with the
    number and the rank of the comma after those of the article."""
    with open(REPEAL_REVIEWS, encoding="utf-8") as f:
        doc = json.load(f)
    articles = defaultdict(dict)
    for r in doc["articles"]:
        articles[r["target"]].update({(*r["article"], *c): r["note"] for c in r.get("commas", [[]])})
    whole = {r["target"]: r["note"] for kind in ("whole", "partial", "conditional") for r in doc[kind]}
    return {**whole, **{r["target"]: "" for r in doc["stands"]}}, dict(articles)


def normalise(whole: dict, articles: dict) -> None:
    """Rewrite the model file of each Region as the brackets and the notes of its source say (idempotent)."""
    for path in common.models():
        region, changed = os.path.basename(path)[:-len(".jsonl.gz")], {}
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for i, line in enumerate(f):
                if line.strip():
                    a = json.loads(line)
                    b = own_notes.read(sardegna_repeals(a) if region == "sardegna" else a, whole, articles.get(a["key"]))
                    b = own_notes.struck(b) if region == "basilicata" else b
                    if b != a:
                        changed[i] = json.dumps(b, ensure_ascii=False) + "\n"
        if changed:
            with gzip.open(path, "rt", encoding="utf-8") as f, gzip.open(path + ".tmp", "wt", encoding="utf-8") as o:
                o.writelines(changed.get(i, line) for i, line in enumerate(f))
            os.replace(path + ".tmp", path)
            print(f"{region}: {len(changed)} laws read again from their notes")


def main() -> None:
    normalise(*repeal_reviews())
    ix = build()
    with open(INDEX + ".tmp", "wb") as f:
        pickle.dump({**ix, "acts": {k: tuple(a) for k, a in ix["acts"].items()}}, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(INDEX + ".tmp", INDEX)
    from collections import Counter
    print(len(ix["acts"]), "regional laws", Counter((ix["src"][k], a.status) for k, a in ix["acts"].items()))


if __name__ == "__main__":
    main()
