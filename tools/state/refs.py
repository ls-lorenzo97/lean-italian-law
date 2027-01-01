"""Find and check every reference in the text in force of every state act.

  python3 -I tools/state/refs.py [--jobs 4] [--only 1993]

Needs data/model/state/index.pkl (tools/state/index.py). For each live
article of each act in force, reads its commi (not Normattiva's editorial
notes, not the preamble) and collects references two ways:

  tagged   Normattiva's own <ref> links (href /akn/it/act/<kind>/<issuer>/<date>/<n>#art_<d>-com<c>);
           a link is kept only if its words hold the article it names
  text     "articolo N", "artt. 3, 4 e 5", "articoli da 2 a 5", followed by
           comma/letter qualifiers and the act: a tag right after them, an
           act named by kind, date and number ("legge 23 agosto 1988, n. 400",
           "d.lgs. n. 50/2016"), a code by name, "presente decreto" (this act),
           "medesima legge" (the act named last before it, same kind), or
           nothing at all (this act: a bare "articolo 5")

Where the words and a tag disagree on the act, the reference is set aside
(unresolved): neither is trusted. Then each reference is checked against the
index:

  act lapsed          a decree-law never converted ("DECRETO DECADUTO")
  act repealed        the act is repealed in full
  article missing     the act has no article with that designation
  article repealed    the article is a repeal stub
  comma missing       the article numbers its commi and lacks that one
  comma repealed      the comma is a repeal stub

A reference is historical, not a fault, when it names a provision as it was
on purpose: in a comma that amends or repeals (and the act's
activeModifications say the article amends the cited act), in quoted words,
in a source note, among the old references of a redirect clause ("i
riferimenti all'articolo 5 ... si intendono riferiti ..."), or when the words
around it say so ("abrogato", "previgente", "nel testo anteriore").
Redirect clauses are also collected: a later finding on a provision that a
redirect clause names is listed as cured, not as a fault.

Every reference reported gets its key (tools/state/refkey.py), the name it
keeps from one run to the next:

  CITING[~annP][~artA][~comC]->TARGET[[~annQ]~artD[~comE]][#N]

"~annQ" is the text annexed to the act named in which the article named was found, and each finding
carries it as target_part (0 for the act's own articles, nothing where the article was placed in no
text: unplaced then says why, see place()). "#N" is written where the comma
names the same provision more than once, and
says which time this is, in the order of the words. Every reference read as
naming that provision counts, whatever came of checking it (ok, historical,
within a range, unresolved by a veto), so the number of one reference does
not depend on how the others are judged. One for which no act was read (its
words name none the tools know, or are taken for words of another act) is
not counted: it names no provision. Where the commi of an article carry no
label, the count runs over the article.

Writes, per window, data/model/state/refs/<window>.jsonl.gz (every checked
reference, one JSON array per line: the citing act, text, article id and
comma id; the act cited, its text, article and comma; how it was read; the
result; the labels printed on the citing article and comma, as the articles
of annexed texts have no id; what the words around it are) and .findings.jsonl.gz, and
.redirects.jsonl.gz.
"""
import argparse
import glob
import gzip
import json
import multiprocessing as mp
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import cite  # noqa: E402
import commilist  # noqa: E402
import index as ixm  # noqa: E402
import putoff  # noqa: E402
import refkey  # noqa: E402
import shortnames  # noqa: E402
import spellings  # noqa: E402
import statutes  # noqa: E402
from actref import parse_act, _ACT, _from_match  # noqa: E402
from desig import COMMA_NUM, LATIN, comma_place, next_comma, parse_comma, parse_desig  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
MODEL = os.path.join(ROOT, "data", "model", "state")
OUT = os.path.join(MODEL, "refs")

IX = None  # the index, loaded once in the parent and shared with the workers

SELF, UNRES, OUTSIDE = "@self", "@unresolved", "@outside"

# --- acts named by name ----------------------------------------------------------------
CC = "regio.decreto:1942-03-16;262"
CP = "regio.decreto:1930-10-19;1398"
CPC = "regio.decreto:1940-10-28;1443"
CPP = "decreto.del.presidente.della.repubblica:1988-09-22;447"
OLD_CPP = "regio.decreto:1930-10-19;1399"
CPP_IN_FORCE = "1989-10-24"
CPP_DELEGATED = "1974-04-03"  # l. 108/1974, the first to delegate it: since then "nuovo codice di procedura penale" is this one
# the days these codes were approved. In an act made before, the name means the code they replaced (c.c. and c.p.c. of
# 1865, c.p. of 1889, c.p.p. of 1913), which the tools do not look for: the reference is set aside as unresolved. An act
# made since names the new code, also before it came into force (r.d. 267/1942, r.d. 773/1931)
APPROVED = {CC: "1942-03-16", CPC: "1940-10-28", CP: "1930-10-19", OLD_CPP: "1930-10-19"}
KEPT_CODES = (CC, CPC, CP)  # their texts are kept up to date, and name the codes of today
# but for the articles that were not adapted to the code of criminal procedure of 1988: "uno dei segreti previsti negli articoli 351 e
# 352", "la causa di sospensione di cui all'art. 3", "la vendita coattiva ... nelle forme di cui all'articolo 625"
NOT_ADAPTED = {CPC: ((118, 0, 0, 0), (227, 0, 0, 0), (297, 0, 0, 0)), CP: ((501, 2, 0, 0),)}
# an act made after the approval of a code that still means the one before: "nei casi previsti dall'art. 314 del Codice penale, ...
# causando accidenti nella marcia dei treni" (art. 45)
STILL_BEFORE = {("regio.decreto:1931-01-08;148", CP)}
LAST_ARTICLE = {CC: 2147, CP: 498}  # of the codes of 1865 and 1889
# the rules on trials of minors and on the courts, made with the code of criminal procedure of 1988, and its three decrees of implementation
WITH_CPP = {"decreto.del.presidente.della.repubblica:1988-09-22;448", "decreto.del.presidente.della.repubblica:1988-09-22;449",
            "decreto.legislativo:1989-07-28;271", "decreto.legislativo:1989-07-28;272", "decreto.legislativo:1989-07-28;273"}
# articles of older acts that were written anew for that code, read one by one: nothing but their meaning tells
FOR_CPP = {
    "regio.decreto:1941-01-30;12": ((46, 0, 0, 0), (50, 2, 0, 0), (53, 0, 0, 0), (58, 0, 0, 0), (70, 0, 0, 0),
                                  (98, 0, 0, 0)),  # by d.P.R. 449/1988 and later, the preliminary investigations
    "legge:1969-10-07;742": ((2, 0, 0, 0),),  # evidence taken before the trial
    "decreto.del.presidente.della.repubblica:1972-10-26;633": ((52, 0, 0, 0),),  # professional secrets, art. 103
    "decreto.del.presidente.della.repubblica:1973-09-29;600": ((33, 0, 0, 0),),  # secrecy of the investigation, art. 329
    "legge:1975-07-26;354": ((18, 0, 0, 0), (51, 2, 0, 0)),  # talks with counsel, art. 104, and orders of execution, art. 655
    "legge:1975-12-22;685": ((81, 0, 0, 0), (95, 0, 0, 0)),
    "legge:1981-04-01;121": ((10, 0, 0, 0),),  # anonymous papers, art. 240
    "legge:1981-11-24;689": ((37, 0, 0, 0), (102, 0, 0, 0)),  # the register of offences, art. 335
    "legge:1986-12-23;898": ((2, 0, 0, 0),),  # penalties on request, art. 444
    "legge:1988-04-13;117": ((4, 0, 0, 0), (8, 0, 0, 0)),  # trials of judges, art. 11
    "decreto.del.presidente.della.repubblica:1988-07-15;574": ((14, 0, 0, 0), (15, 0, 0, 0), (19, 0, 0, 0)),
    "legge.provinciale.provincia.trento:1983-04-29;12": ((74, 0, 0, 0),),  # officers of the criminal police, art. 57
    "legge.regionale.lazio:1982-12-03;52": ((10, 0, 0, 0),),  # penalties on request, art. 444
    "legge.regionale.liguria:1987-02-16;3": ((6, 0, 0, 0),),  # the end of precautionary measures, art. 299 and 306
    "legge.regionale.piemonte:1987-11-05;55": ((16, 0, 0, 0),),  # officers of the criminal police, art. 57
}
# three codes with one short name, "codice dei contratti pubblici", and the day the second came into force
CONTRACTS = {2006: "decreto.legislativo:2006-04-12;163", 2016: "decreto.legislativo:2016-04-18;50",
             2023: "decreto.legislativo:2023-03-31;36"}
CONTRACTS_SHARED = "2016-04-19"


# "codice penale abrogato", "codice civile del 1865": the code before, or the year of the code itself
_FORMER = re.compile(r"\s+(?:abrogato\b(?!\s+(?:da|con|ai\s+sensi|a\s+norma|per))|(?:del\s+(?:\d{1,2}\s+[a-z]+\s+)?|\d{1,2}\s+[a-z]+\s+)(1[89]\d\d)\b)", re.I)
# "articoli 2817, n. 4, del", "articoli da 2850 a 2854 del", "articolo 407, comma 2, lettera a), del", "articolo 667, quarto comma, del"
_ITS_NUMBERS = re.compile(rf"\bart(?:icol[oi]|t?\.)\s+((?:(?:{'|'.join(LATIN)}|comm[ai]|nn|numer[oi]|lett|letter[ae]|da|del|della|[a-z]|"
                          r"(?:prim|second|terz|quart|quint|sest|settim|ottav|non|decim|ultim)[oi])\b|\d+(?!\d)|[\s.,)-])+)$", re.I)


def only_now(key: str, t: str, s: int) -> bool:
    """The article that the words before t[s:] give the code is one that the code before it did not have."""
    m = _ITS_NUMBERS.search(t, max(0, s - 120), s)
    return bool(m) and (any(int(n) > LAST_ARTICLE.get(key, 9999) for n in re.findall(r"\d+", m[1]))
                        or bool(re.search(rf"\d[\s-]*(?:{'|'.join(LATIN)})\b", m[1], re.I)))


def dated_code(key: str, ctx, t: str = "", s: int = 0, e: int = 0) -> str:
    """The code that the name t[s:e] meant on the day the citing act was made."""
    day = ctx.act.get("date") or "9999"
    former = _FORMER.match(t, e) if e else None
    if former and (key in APPROVED or key == CPP) and former[1] != key.split(":")[1][:4]:
        return OLD_CPP if key == CPP and (former[1] == "1930" or not former[1] and day >= "1988-09-22") else UNRES
    if ctx.key in KEPT_CODES:
        return OLD_CPP if key == CPP and tuple(ctx.art.get("d") or ()) in NOT_ADAPTED.get(ctx.key, ()) else key
    if key == CPP and day < CPP_IN_FORCE and not of_1988(ctx, t, s):
        key = OLD_CPP  # before 24 October 1989 "codice di procedura penale" is the 1930 code
    if (ctx.key, key) in STILL_BEFORE:
        return UNRES
    if key in APPROVED and day < APPROVED[key] and not put_in_later(ctx, t, s, APPROVED[key]) and not only_now(key, t, s):
        return UNRES
    return key


def cpp_by_number(t: str, s: int) -> str:
    """The code of criminal procedure that alone has an article the words before t[s:] give: "articolo 371-bis del" is the
    one of 1988, "articolo 165-ter del" that of 1930. The commas of the older code have no numbers."""
    m = _ITS_NUMBERS.search(t, max(0, s - 120), s)
    if not m:
        return ""
    for n in re.finditer(rf"(\d+)(?:[\s-]*({'|'.join(LATIN)})\b)?", m[1], re.I):
        d = (int(n[1]), LATIN[n[2].lower()] if n[2] else 0, 0, 0)
        new, old = (k in IX["acts"] and any(d in p[1] for p in IX["acts"][k].parts) for k in (CPP, OLD_CPP))
        if new != old:
            return CPP if new else OLD_CPP
    return CPP if re.search(r"\bcomm[ai]\s+\d", m[1], re.I) else ""


_CPP_NAME = re.compile(rf"(?:{cite.GEN})?codice\s+di\s+procedura\s+penale\b", re.I)


def of_1988(ctx, t: str, s: int) -> bool:
    """"codice di procedura penale" at t[s:], in an act made before the code of 1988 was in force, means that code."""
    d = tuple(ctx.art.get("d") or ())
    if ctx.key in WITH_CPP or d in FOR_CPP.get(ctx.key, ()):
        return True
    title = ctx.act.get("title") or ""
    rules = shortnames.CARRIES.search(title)
    if rules and _CPP_NAME.match(title, rules.end()) and ctx.act.get("date", "") >= CPP.split(":")[1][:10]:
        return True  # "Regolamento per l'esecuzione del codice di procedura penale" of 30 September 1989
    said = cpp_by_number(t, s)
    return said == CPP or not said and (put_in_later(ctx, t, s, CPP_IN_FORCE) or any(
        cpp_by_number(x, m.start()) == CPP for x in ctx.texts or [t] for m in _CPP_NAME.finditer(x)))


def put_in_later(ctx, t: str, s: int, since: str) -> bool:
    """t[s:] was put into an older act since a day. Its article was: the number has a suffix and no earlier act amended
    it. Or the words were: they stand in "((...))", Normattiva's mark of what the last act to amend an article put in, or
    take up an article that does ("((dell'articolo 847)) del Codice civile")."""
    amended = IX.get("amended", {}).get(ctx.key) if IX else None
    if not amended:
        return False
    annex, d = ixm.plain(IX["acts"][ctx.key].parts[ctx.part][0]) if ctx.part else "", tuple(ctx.art.get("d") or ())
    first, last = amended.get((annex, d), ("", ""))
    if first >= since and any(d[1:]):
        return True
    within = t in ctx.within
    t = ctx.marked.get(t, t)
    end = re.search(r"\)\)\s*(?:del(?:l[oa])?\s+|dell['\u2019]\s*)?$", t[:s])
    s = end.start() if end else s
    opened, closed = t.rfind("((", 0, s), t.rfind("))", 0, s)
    return last >= since and (opened > closed or within and closed < 0)


G = f"(?:{cite.GEN})?"
NAMED = [(re.compile(p, re.I), k) for p, k in [
    (rf"{G}codice\s+civile\b|c\.\s?c\.(?!\w)|cod\.\s?civ\.", CC),
    (rf"{G}codice\s+penale\s+(?:militare|per\s+l['\u2019]\s*esercito|per\s+la\s+marina)", OUTSIDE),  # 1869 military codes too
    (rf"{G}codice\s+penale\b|c\.\s?p\.(?![\w.])|cod\.\s?pen\.(?!\s*mil)", CP),
    (rf"{G}codice\s+di\s+procedura\s+civile\b|c\.\s?p\.\s?c\.|cod\.\s?proc\.\s?civ\.", CPC),
    (rf"{G}codice\s+di\s+procedura\s+penale\b|c\.\s?p\.\s?p\.|cod\.\s?proc\.\s?pen\.", CPP),
    (rf"{G}(?:presente\s+)?Costituzione\b|Cost\.", "@cost"),
    (rf"{G}(?:disposizioni\s+preliminari|disposizioni\s+sulla\s+legge\s+in\s+generale|preleggi)|disp\.\s?prel", UNRES),
    (rf"{G}disposizioni\s+(?:di\s+attuazione|transitorie|per\s+l'attuazione)|disp\.\s?att", UNRES),
    (rf"{G}presente\s+(?:legge|decreto|d\.\s?lgs|d\.\s?l\.|d\.\s?p\.\s?r|testo\s+unico|t\.\s?u\.|codice|regolamento|"
     r"provvedimento|atto|allegato|capo|titolo|sezione|parte|libro)\b", SELF),
    (rf"{G}(?:presente|stess[oa]|medesim[oa]|citat[oa]|predett[oa]|suddett[oa])\s+(?:convenzione|accordo|trattato|protocollo|"
     r"memorandum|patto|carta|statuto|intesa|direttiva|emendament)", OUTSIDE),
    (rf"{G}(?:stess[oa]|medesim[oa]|citat[oa]|predett[oa]|suddett[oa]|richiamat[oa]|menzionat[oa]|dett[oa])\s+"
     r"(?P<noun>legge|decreto[\s\-]+legge|decreto\s+legislativo|decreto\s+del\s+presidente\s+della\s+repubblica|decreto|d\.\s?lgs|d\.\s?l\.|d\.\s?p\.\s?r|testo\s+unico|"
     r"t\.\s?u\.|regolamento|codice|provvedimento|atto|direttiva|regio\s+decreto|r\.\s?d\.)", "@anaphora"),
    (rf"{G}(?P<noun>legge|decreto[\s\-]+legge|decreto\s+legislativo|decreto\s+del\s+presidente\s+della\s+repubblica|decreto|d\.\s?lgs\.?|d\.\s?l\.|"
     r"d\.\s?p\.\s?r\.?|regio\s+decreto|r\.\s?d\.)(?=\s+(?:n\.|n\u00b0|numero)\s*\d+\b(?!\s*(?:/|,?\s*del(?:l['\u2019])?\s*(?:anno\s+)?\d)))", "@anaphora"),
    (rf"{G}(?P<noun>legge|decreto[\s\-]+legge|decreto\s+legislativo|decreto|d\.\s?lgs\.?|d\.\s?l\.|d\.\s?p\.\s?r\.?|regio\s+decreto|r\.\s?d\.)\s+"
     r"(?:stess|medesim|predett|suddett|anzidett|(?:(?:sopra|so[pv]ra|sovra|pre|suc?)\s?)?citat|(?:sopra\s?|sum)?menzionat|richiamat)[oa]\b", "@anaphora"),
    (rf"{G}(?:legge|decreto[\s\-]+legge|decreto\s+legislativo)\s+(?:regionale|provinciale)", OUTSIDE),
    (rf"{G}(?:disposizioni|norme)\s+(?:di\s+attuazione|di\s+coordinamento|transitorie|di\s+esecuzione)\b", UNRES),
    (rf"{G}(?:regolamento|direttiva|decisione|trattato|convenzione|accordo|protocollo)\s*\(?(?:CE|CEE|UE|Euratom)\b", OUTSIDE),
    (rf"{G}(?:direttiva|trattato|convenzione|accordo|protocollo|statuto|carta|patto|memorandum|"
     r"intesa|scambio\s+di\s+note|atto\s+finale|emendament[oi]|annesso|appendice)\b", OUTSIDE),
    (rf"{G}(?:regolamento|decisione)\s*\(?(?:CE|CEE|UE|Euratom)", OUTSIDE),
    (rf"{G}(?:contratt[oi]\s+collettiv|accord[oi]\s+collettiv|(?-i:CCNL|C\.C\.N\.L\.)|contratto\s+nazionale|"
     r"accordo\s+(?:nazionale|integrativo)|disciplinare|bando|statuto\s+(?:della|del|dell|dei|speciale)|regolamento\s+(?:interno|comunale|"
     r"della\s+Camera|del\s+Senato|dell['\u2019]Unione|delegato|di\s+esecuzione\s+\(UE\))|Regolamento\s+\((?:UE|CE)\))", OUTSIDE),
]]
ACTISH = cite._ACTISH  # some act is named, but not one we can identify

# Acts cited by name: the codes of the first release (tools/codes.py) and the common testi unici.
from codes import REGISTRY  # noqa: E402
_AP = "['’]"
_TU_OF = r"testo\s+unico\s+(?:delle\s+disposizioni\s+legislative\s+)?in\s+materia\s+di"
TU = [
    (r"testo\s+unico\s+delle\s+imposte\s+sui\s+redditi|(?-i:TUIR)\b|t\.\s?u\.\s?i\.\s?r\.", "decreto.del.presidente.della.repubblica", "1986-12-22", "917"),
    (r"testo\s+unico\s+(?:delle\s+leggi\s+in\s+materia\s+bancaria|bancario)|t\.\s?u\.\s?bancario|(?-i:TUB)\b|t\.\s?u\.\s?b\.(?!\w)", "decreto.legislativo", "1993-09-01", "385"),
    (r"testo\s+unico\s+(?:delle\s+disposizioni\s+in\s+materia\s+di\s+intermediazione\s+finanziaria|della\s+finanza)|(?-i:TUF)\b|t\.\s?u\.\s?f\.",
     "decreto.legislativo", "1998-02-24", "58"),
    (rf"testo\s+unico\s+delle\s+leggi\s+sull{_AP}ordinamento\s+degli\s+enti\s+locali|testo\s+unico\s+degli\s+enti\s+locali|(?-i:TUEL)\b|t\.\s?u\.\s?e\.\s?l\.",
     "decreto.legislativo", "2000-08-18", "267"),
    (rf"testo\s+unico\s+delle\s+disposizioni\s+concernenti\s+la\s+disciplina\s+dell{_AP}immigrazione|testo\s+unico\s+sull{_AP}immigrazione",
     "decreto.legislativo", "1998-07-25", "286"),
    (rf"testo\s+unico\s+delle\s+disposizioni\s+legislative\s+e\s+regolamentari\s+in\s+materia\s+edilizia|testo\s+unico\s+(?:dell{_AP}|in\s+materia\s+)edilizi",
     "decreto.del.presidente.della.repubblica", "2001-06-06", "380"),
    (r"testo\s+unico\s+delle\s+disposizioni\s+legislative\s+e\s+regolamentari\s+in\s+materia\s+di\s+documentazione\s+amministrativa",
     "decreto.del.presidente.della.repubblica", "2000-12-28", "445"),
    (r"testo\s+unico\s+delle\s+leggi\s+di\s+pubblica\s+sicurezza|(?-i:TULPS)\b|t\.\s?u\.\s?l\.\s?p\.\s?s\.", "regio.decreto", "1931-06-18", "773"),
    (r"testo\s+unico\s+delle\s+disposizioni\s+legislative\s+e\s+regolamentari\s+in\s+materia\s+di\s+spese\s+di\s+giustizia|testo\s+unico\s+(?:in\s+materia\s+di|sulle)\s+spese\s+di\s+giustizia",
     "decreto.del.presidente.della.repubblica", "2002-05-30", "115"),
    (r"testo\s+unico\s+delle\s+disposizioni\s+legislative\s+in\s+materia\s+di\s+tutela\s+e\s+sostegno\s+della\s+maternit", "decreto.legislativo", "2001-03-26", "151"),
    (r"testo\s+unico\s+(?:delle|sulle)\s+leggi\s+sanitarie", "regio.decreto", "1934-07-27", "1265"),
    (r"testo\s+unico\s+delle\s+disposizioni\s+legislative\s+vigenti\s+in\s+materia\s+di\s+istruzione", "decreto.legislativo", "1994-04-16", "297"),
    (rf"testo\s+unico\s+(?:delle\s+disposizioni\s+concernenti\s+l{_AP}imposta|dell{_AP}imposta)\s+di\s+registro", "decreto.del.presidente.della.repubblica", "1986-04-26", "131"),
    (r"testo\s+unico\s+delle\s+disposizioni\s+legislative\s+e\s+regolamentari\s+in\s+materia\s+di\s+espropriazione", "decreto.del.presidente.della.repubblica", "2001-06-08", "327"),
    (r"testo\s+unico\s+delle\s+disposizioni\s+concernenti\s+lo\s+statuto\s+degli\s+impiegati\s+civili\s+dello\s+Stato", "decreto.del.presidente.della.repubblica", "1957-01-10", "3"),
    (r"testo\s+unico\s+(?:delle\s+disposizioni\s+legislative\s+)?(?:in\s+materia\s+di|delle|sulle)\s+accis", "decreto.legislativo", "1995-10-26", "504"),
    (rf"testo\s+unico\s+(?:delle\s+disposizioni\s+concernenti\s+)?(?:l{_AP})?imposta\s+sulle\s+successioni", "decreto.legislativo", "1990-10-31", "346"),
    (rf"testo\s+unico\s+delle\s+leggi\s+sull{_AP}ordinamento\s+della\s+Corte\s+dei\s+conti", "regio.decreto", "1934-07-12", "1214"),
    (rf"testo\s+unico\s+in\s+materia\s+di\s+societ(?:{_AP}|a|à)\s+a\s+partecipazione\s+pubblica", "decreto.legislativo", "2016-08-19", "175"),
    (r"testo\s+unico\s+(?:ambientale|in\s+materia\s+ambientale)", "decreto.legislativo", "2006-04-03", "152"),
    (r"testo\s+unico\s+(?:in\s+materia\s+di|sulla|della)\s+salute\s+e\s+sicurezza", "decreto.legislativo", "2008-04-09", "81"),
    (r"testo\s+unico\s+(?:delle\s+leggi\s+)?(?:sul|del)\s+pubblico\s+impiego", "decreto.legislativo", "2001-03-30", "165"),
    (r"statuto\s+dei\s+lavoratori", "legge", "1970-05-20", "300"),
    (r"statuto\s+(?:dei\s+diritti\s+)?del\s+contribuente", "legge", "2000-07-27", "212"),
    (r"legge\s+fallimentare", "regio.decreto", "1942-03-16", "267"),
    (r"ordinamento\s+penitenziario", "legge", "1975-07-26", "354"),
    # "del codice della crisi e dell'insolvenza": tools/codes.py has the name with "d'impresa"
    (rf"codice\s+della\s+crisi(?:\s+e\s+dell{_AP}insolvenza\b|(?=\s*(?:[,.;:)\u00bb]|$)))", "decreto.legislativo", "2019-01-12", "14"),
    (r"ordinamento\s+giudiziario(?!\s+(?:militare|della|del|in)\b)", "regio.decreto", "1941-01-30", "12"),
    (r"codice\s+postale(?:\s+e\s+delle\s+telecomunicazioni)?", "decreto.del.presidente.della.repubblica", "1973-03-29", "156"),
    (rf"testo\s+unico\s+(?:delle\s+leggi\s+)?sull(?:{_AP}|a\s+)istruzione\s+superiore", "regio.decreto", "1933-08-31", "1592"),
    (rf"testo\s+unico\s+delle\s+leggi\s+e\s+delle\s+norme\s+giuridiche\s+(?:sulla|nella)\s+rappresentanza\s+e\s+difesa\s+in\s+giudizio\s+dello\s+Stato"
     rf"(?:\s+e\s+sull{_AP}ordinamento\s+dell{_AP}\s?Avvocatura\s+dello\s+Stato)?", "regio.decreto", "1933-10-30", "1611"),
    (r"testo\s+unico\s+delle\s+disposizioni\s+legislative\s+in\s+materia\s+doganale", "decreto.del.presidente.della.repubblica", "1973-01-23", "43"),
    (r"legge\s+notarile", "legge", "1913-02-16", "89"),
    # the testi unici of the tax reform (l. 111/2023, art. 21)
    (r"testo\s+unico\s+delle\s+sanzioni\s+tributarie\s+amministrative\s+e\s+penali", "decreto.legislativo", "2024-11-05", "173"),
    (r"testo\s+unico\s+dei\s+tributi\s+erariali\s+minori", "decreto.legislativo", "2024-11-05", "174"),
    (r"testo\s+unico\s+della\s+giustizia\s+tributaria", "decreto.legislativo", "2024-11-14", "175"),
    (r"testo\s+unico\s+in\s+materia\s+di\s+versamenti\s+e\s+(?:di\s+)?riscossione", "decreto.legislativo", "2025-03-24", "33"),
    (rf"{_TU_OF}\s+imposta\s+sul\s+valore\s+aggiunto", "decreto.legislativo", "2026-01-19", "10"),
    (rf"{_TU_OF}\s+imposte\s+sui\s+redditi", "decreto.legislativo", "2026-06-19", "117"),
    (rf"{_TU_OF}\s+adempimenti\s+e\s+(?:di\s+)?accertamento", "decreto.legislativo", "2026-08-05", "141"),
]
# the names that an older act had, and that act where it is known: they say it in an act made before the day of the newer one
_DPR = "decreto.del.presidente.della.repubblica"
NAMED_BEFORE = {(_DPR, "1973-03-29", "156"): ("regio.decreto", "1936-02-27", "645"), ("regio.decreto", "1933-08-31", "1592"): ("regio.decreto", "1910-08-09", "795"),
                ("regio.decreto", "1941-01-30", "12"): None, ("regio.decreto", "1933-10-30", "1611"): None, (_DPR, "1973-01-23", "43"): None, ("legge", "1913-02-16", "89"): None}
NAMED_ACTS = [(re.compile(rf"(?:{cite.GEN})?(?:{p})", re.I), (k, d, n)) for p, k, d, n in TU]
for _c in REGISTRY:
    for _nm in _c.names:
        NAMED_ACTS.append((re.compile(rf"(?:{cite.GEN})?(?:{_nm})", re.I), (_c.kind, _c.date, _c.number)))
NAMED_ACTS.append((re.compile(rf"(?:{cite.GEN})?codice\s+dei\s+contratti\s+pubblici\b", re.I), None))  # 2006, 2016 or 2023

_HREF = re.compile(r"^/akn/it/act/([^/]*)/([^/]*)/([^/]*)/([^/!#]*)/?(?:!main)?(?:#(.*))?$")
_FRAG = re.compile(r"^art_(\d+)([a-z]*)(?:\.(\d+))?(?:-com(\d+)([a-z]*))?")
# "comma 3-bis", "comma 3 bis", "comma 3/bis" (#27)
_COMMA_LATIN = r"(?:(?:[\s\-]*|\s*/\s*)(" + "|".join(sorted(LATIN, key=len, reverse=True)) + r")\b)?"
_COMMA_TXT = re.compile(r"\b(?:al\s+|il\s+|del\s+)?comma\s+" + cite._FROM_COMMA + "(" + COMMA_NUM + ")" + _COMMA_LATIN, re.I)
_COMMI_TXT = re.compile(r"\bcommi\s+" + cite._FROM_COMMA + "(" + COMMA_NUM + ")" + _COMMA_LATIN, re.I)


def latin_rank(s: str) -> int:
    return LATIN.get((s or "").lower(), 0) if s else 0


def comma_rank(s: str):
    if not s:
        return 1
    r = LATIN.get(s.lower())
    return r


# --- resolution of act identities -----------------------------------------------------------

def resolve_key(kind: str, date, year, number) -> str | None:
    """The index key for an act named by kind, date (or only year) and number, or None."""
    acts = IX["acts"]
    if date:
        k = f"{kind}:{date};{number}"
        if k in acts:
            return k
        cands = IX["by_dn"].get((date, str(number)), [])
        if len(cands) == 1:
            return cands[0]
        same = [c for c in cands if acts[c].kind.split(".")[0] == kind.split(".")[0]]
        return same[0] if len(same) == 1 else None
    cands = IX["by_kyn"].get((kind, str(year), str(number)), [])
    return cands[0] if len(cands) == 1 else None


# after the word: "della Costituzione dell'Organizzazione internazionale del lavoro", "... della Repubblica Federativa del Brasile",
# "... europea", and "costituzione di parte civile", which is no constitution
_ITALIAN = re.compile(r"\s+della\s+[Rr]epubblica\b(?!\s+(?:di\b|del|(?!(?i:italiana)\b)[A-Z]|federa|popolare|socialista|democratica|islamica))")
_OF_ANOTHER = re.compile(r"\s+(?P<which>europea|federale|politica)\b|\s+(?:de(?:l(?:l[aeo])?|gli|i)\s+|dell['\u2019]\s*|di\s+)(?-i:(?P<name>[A-Z])|)", re.I)
_IN_A_TITLE = re.compile(r"[(\-\u2013\u2014]\s*$")  # "Art. 62 (Costituzione). - 1. ...", "Art. 65 - Costituzione. - ..."
_OF_IT = re.compile(r"\bdella\s+$", re.I)
# "articoli 31, paragrafo 2, e 33 della Costituzione" (d.P.R. 1717/1965): the one of the Universal Postal Union. The Italian one has no paragraphs
_IN_PARAGRAPHS = re.compile(r"\bart(?:icol[oi]|t?\.)\s*[\d\s,]+(?:ed?\s+)?par(?:agraf[oi]|\.)\s*(?:[\s,\d]|\b(?:ed?|o|bis|ter|paragraf[oi])\b|\bpar\.)*\bdella\s+$", re.I)
_POSTAL_UNION = re.compile(r"\bUnione\s+postale\b", re.I)  # its acts, annexed to the decrees that apply them, cite its own Constitution
_COST_WORD = re.compile(r"\bcostituzione\b|\bCost\b(?=[\s.,])", re.I)


def COST() -> str:
    """The index key of the Constitution."""
    return ixm.COST if ixm.COST in IX["acts"] else OUTSIDE


def constitution(t: str, s: int, e: int, ctx=None):
    """What the word t[s:e], "Costituzione" or "Cost.", names: the Constitution; OUTSIDE where the words after it say whose it
    is, and it is another, and in the text of a treaty, which may mean its own or the one of the other state, unless they say
    the Italian Republic's; None where it is no constitution at all."""
    if _ITALIAN.match(t, e):
        return COST()
    other, of_it = _OF_ANOTHER.match(t, e), _OF_IT.search(t[max(0, s - 8):s])
    if t[s:e].lower() == "costituzione" and _IN_A_TITLE.search(t[max(0, s - 4):s]):
        return None
    if other and not other["name"] and not other["which"]:  # what is made: "della costituzione dei fondi di scorta"
        if t[s] == "c" or not of_it:
            return None
        other = None  # "a norma dell'articolo 83 della Costituzione dei delegati della Regione"
    if other and t[s] == "c" and not of_it:
        return None  # "la costituzione dell'Ente"
    if other or _IN_PARAGRAPHS.search(t[max(0, s - 90):s]) or ctx is not None and own_constitution(ctx):
        return OUTSIDE
    return COST()


def own_constitution(ctx) -> bool:
    """Whether the text is one that may have a constitution of its own: a treaty, or an act of the Universal Postal Union."""
    return bool(ctx.part and (ctx.treaty or _POSTAL_UNION.search(ctx.act.get("title") or "")))


def constitution_link(t: str, s: int, e: int, ctx):
    """The same for a link to the Constitution on t[s:e]: by the word in it, or the first one after it in the clause."""
    m = _COST_WORD.search(t, s, e) or re.compile(r"[^;:(]{0,140}?(?P<word>" + _COST_WORD.pattern + ")", re.I).match(t, e)
    if not m:
        return OUTSIDE if own_constitution(ctx) else COST()
    return constitution(t, *m.span("word" if m.groupdict() else 0), ctx)


# Hooks for tools/regions/refs.py, which reads regional laws with this module: the links of the
# regional sources, and regional acts named in the words. None for state law.
HREF_HOOK = None  # href -> (key, frag, info) or None
ACT_HOOK = None   # (t, w, ctx, ci) -> (key, how, end) or None
TAG_COMMA_HOOK = None  # (t, s, e, comma) -> the comma a link may give, or None
NAMES_ACT_HOOK = None  # (note) -> whether it names an act in one of the forms of the regional sources
CITING = ("live", "repeal-listed")  # the statuses of the acts whose references are read


def href_act(href: str):
    """(key or OUTSIDE, frag, info) for a Normattiva link."""
    if href.startswith("="):  # put by coded_links: the act the words say, the article, what the link says
        key, frag, info = href[1:].split("|", 2)
        return key, frag, info
    if HREF_HOOK is not None:
        r = HREF_HOOK(href)
        if r is not None:
            return r
    m = _HREF.match(href)
    if not m:
        return OUTSIDE, "", href
    kind_raw, issuer, date, number, frag = m.groups()
    frag = frag or ""
    by_year = issuer == "stato" and re.fullmatch(r"\d{4}", date or "")  # ".../legge/stato/1953/87/!main": the day is not given (#49)
    if issuer in ("eu", "") or not (by_year or re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or "")) or not number.isdigit():
        if kind_raw == "costituzione":
            return COST(), frag, href
        return OUTSIDE, frag, href
    kind = re.sub(r"(?<=[a-z])([A-Z])", lambda x: "." + x.group(1).lower(), kind_raw).lower()
    key = resolve_key(kind, None if by_year else date, date[:4], number)
    return (key or OUTSIDE), frag, f"{kind}:{date};{number}"


def frag_target(frag: str):
    """(desig, comma) from "art_17-com3-leta", or None."""
    m = _FRAG.match(frag)
    if not m:
        return None
    num, lat, dot, cnum, clat = m.groups()
    rank = latin_rank(lat)
    if lat and not rank:
        return None
    d = (int(num), rank, int(dot or 0), 0)
    comma = None
    if cnum:
        if comma_rank(clat) is None:
            return None
        comma = parse_comma(cnum, clat)  # None for "com01bis": the link still names the article
    return d, comma


# --- one article ---------------------------------------------------------------------------

_PREP_ONLY = re.compile(r"^\s*(?:(?:del|dello|della|delle|dei|degli|di|al|allo|alla|alle|ai|agli|dal|dallo|dalla|"
                        r"dalle|dai|dagli|nel|nello|nella|nelle|nei|negli|con|il|lo|la|cui\s+al|cui\s+alla|"
                        r"di\s+cui\s+al|di\s+cui\s+alla)\s+|(?:dell|all|dall|nell)['’]\s*)*$", re.I)
_WORDSTART = re.compile(r"(?<![\w'’])\S")
_CONTEXT_HIST = re.compile(
    r"\babrogat[oaie]\b|\babrogar[ei]\b|\babrogando\b|\babrog(?:a|ano|ava|avano)\b|\bnon\s+convertit[oaie]\b|\bsoppress[oaie]\b|\bprevigent[ei]\b|\babolit[oaie]\b|\babrogazione\b|\bpregress[oaie]\b"
    r"|\bnel(?:la)?\s+(?:testo|formulazione|versione)\s+(?:(?:vigente\s+)?(?:anteriore|precedente|previgente|originari)|operante\s+prima)"
    r"|\b(?:vigente|in\s+vigore)\s+(?:prima|fino|anteriormente|alla\s+data)"
    r"|\bgi[aà]'?\s+(?:previst|disciplinat|contenut|recat)", re.I)
def sentence_start(t: str, at: int) -> int:
    """Where the sentence holding position at begins ("n. 3" and "D.L." do not end one)."""
    last = 0
    for m in re.finditer(r"[.;:]\s+(?=[A-Z\d(])|\n", t[:at]):
        w = re.search(r"(\w*)$", t[max(0, m.start() - 8):m.start()]).group(1).lower()
        if t[m.start()] == "." and (len(w) <= 1 or w in ("nn", "art", "artt", "lgs", "lett", "co", "dpr", "dl", "cost")):
            continue  # "n. 3", "D.L.", "art. 5"
        last = m.end()
    return last


_SAVING = re.compile(r"\brestano\s+(?:validi|salvi|fermi)\b|\b(?:fermi|salvi)\s+(?:restando\s+)?gli\s+effetti\b|\bfatt[ie]\s+salv[ie]\s+(?:gli\s+effetti|i\s+rapporti)|\bsono\s+fatt[ie]\s+salv"
                     r"|\bhanno\s+efficacia\s+(?:gli\s+atti|i\s+rapporti)|\bsostituiscono\s+quell[ei]\b|\bconservano\s+(?:validit|efficacia)", re.I)
_EFFECTS_SAVED_AFTER = re.compile(r"[\s,]*(?:convertit\w+[^,;]{0,80},\s*)?(?:i\s+cui|dei\s+quali\s+(?:gli|sono))\s+effetti\s+"
                                  r"(?:sono\s+)?(?:stati\s+)?(?:fatti\s+)?salv", re.I)
_SAVED_SUBJECT = re.compile(r"\batti\b|\bprovvediment[io]\b|\brapporti\s+giuridici\b|\beffetti\b", re.I)
_TRANSITIONAL = re.compile(
    r"continu\w+\s+ad?\s+applicarsi|continu\w+\s+ad?\s+(?:avere|produrre|essere)|restano\s+(?:validi|ferm[ie]|salv[ie]|in\s+vigore|efficaci)"
    r"|fatt[ie]\s+salv[ie]|ultrattiv|in\s+via\s+transitoria|transitori[oa]|fino\s+(?:alla\s+data|all['’]entrata|al\s+termine|all['’]adozione|"
    r"all['’]emanazione|alla\s+scadenza|al\s+completamento)|sino\s+(?:alla|all['’]|al)\b|(?:procediment|procedur|rapporti|"
    r"giudizi|contratti|gare|bandi)\w*\s+(?:gi[aà]'?\s+)?(?:in\s+corso|pendenti|avviat)|anteriormente\s+alla\s+data|"
    r"(?:adottat|emanat|rilasciat|conclus|stipulat)\w*\s+(?:prima|anteriormente)", re.I)


_ANAPHORA_NEAR = re.compile(r"\b(?:stess|medesim|suddett|predett|citat|richiamat)[oaie]\b[^.;:()]{0,40}$", re.I)
_ANNEX_BEFORE = re.compile(r"\b(?:tariffa|tabella|allegato|annesso|appendice|prospetto)[\w\s,.]{0,12}$", re.I)
_TREATY = re.compile(r"\b(?:ratifica|esecuzione|adesione)\b.{0,200}?\b(?:accord|convenzion|trattat|protocoll|memorandum|"
                     r"scambio\s+di\s+note|emendament|statut|carta|atto\s+finale|intes)", re.I | re.S)


class Ctx:
    """What one citing article knows while its commi are read."""

    def __init__(self, act: dict, part: int, art: dict, mod_dests: set):
        self.act, self.key, self.part, self.art = act, act["key"], part, art
        self.mentions = []  # (comma index, pos, key, kind) of acts named so far, for "medesima legge"
        self.said = {}  # (comma index, pos) of a mention: where its words end, the number of the act
        self.mod_dests = mod_dests  # acts this article amends (activeModifications)
        self.treaty = bool(_TREATY.search(act.get("title") or ""))
        self.texts = None  # the article's commi, cleaned, once read
        self.marked = {}  # each of them -> the same with Normattiva's "((...))", which clean blanks
        self.within = set()  # those that begin inside a mark
        self.names = None  # the short names that the act gives to others (shortnames.Names)
        self.place = (part, 0)  # where the article stands in the act
        self.quoted = {}  # comma index -> where it speaks for another act, between quotation marks

    def clean(self, raws: list) -> list:
        """The article's commi, cleaned."""
        texts = [clean(t) for t in raws]
        self.marked = dict(zip(texts, raws))
        # a mark can hold several commi, with "((" and "))" in commi of their own (l. 633/1941, art. 158)
        held = None  # the commi since a mark that is open
        for t, raw in zip(texts, raws):
            marks = re.findall(r"\(\(|\)\)", raw)
            if held is not None:
                held.append(t)
                if marks and marks[0] == "))":
                    self.within.update(held)
            if marks:
                held = [] if marks[-1] == "((" else None
        return texts


def kind_of_noun(noun: str):
    n = re.sub(r"\s+", " ", noun.lower())
    if re.match(r"legge[ -]+(?:reg|prov)|l\. ?[rp]|lr", n):
        return ("legge.regionale",)
    if n.startswith("legge"):
        return ("legge",)
    if re.match(r"decreto[\s\-]+legge|d\.\s?l\.", n):
        return ("decreto.legge", "regio.decreto.legge", "decreto.legge.luogotenenziale")  # "R. decreto-legge ... Lo stesso decreto-legge"
    if re.match(r"decreto legislativo|d\.\s?lgs", n):
        return ("decreto.legislativo",)
    if re.match(r"d\.\s?p\.\s?r|decreto del presidente della repubblica", n):
        return ("decreto.del.presidente.della.repubblica",)
    if re.match(r"regio|r\.\s?d", n):
        return ("regio.decreto",)
    if n.startswith("decreto"):
        return ("decreto",)  # any decree
    if n.startswith("direttiva"):
        return None
    return ()  # testo unico, regolamento, codice, provvedimento, atto: any act


_MONTHS = r"(?:gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)"
# "approvato con il regio decreto n. 2319, e modificato con i regi decreti 13 ottobre 1927, n. 2819; 20 settembre
# 1928, n. 3018; 31 ottobre 1929, n. 2483": the history of the text, item after item
_AMENDER_LIST = re.compile(r"(?:modificat|integrat)[oaie]\s*,?\s*(?:da\w*|con)\s*(?:i|gli|le)\s+(?:regi\s+)?(?:decreti(?:-legge)?|leggi)"
                           r"(?:\s+(?:regionali|provinciali))?\s+"
                           rf"(?:\d+\s+{_MONTHS}\s+\d{{4}}\s*,\s*n\.\s*\d+(?:\s*[;,]\s*(?:e\s+)?|\s+ed?\s+))*$", re.I)
# the codes' formula (tools/cite.py), and the older ones: "rimangono abrogati:", "vengono abrogate"
_REPEALS_OLD = re.compile(r"\b(?:rimangono|rimane|vengono|viene)\s+abrogat[oaie]\b|\bsi\s+intendono\s+abrogat[oaie]\b", re.I)


def trusted(commi: dict) -> bool:
    """The article's commi are numbered from 1 with latin ranks and no number is used twice (index.py
    marks a repeated number with the key (0, 0)): only then is a comma judged missing or repealed.
    tools/state/gen_lean.py certain() writes the same condition into the kernel's comma table."""
    return bool(commi) and max(commi)[0] >= 1 and all(k[1] >= 1 for k in commi)


def repeals(t: str) -> bool:
    return bool(cite._REPEALS.search(t) or _REPEALS_OLD.search(t))


_AMENDER = re.compile(r"(?:modificat|introdott|inserit|sostituit|aggiunt|integrat)[oaie]\s*,?\s*(?:da\w*['\u2019]?|con)\s*(?:il|la|l['\u2019]|i|gli|le|lo)?\s*$", re.I)


_MADE = re.compile(r"(?P<by>modificat|introdott|inserit|sostituit|aggiunt|integrat|convertit)[oaie]\b(?:[\s,]|"
                 r"\b(?:dal|dalla|dai|dalle|dagli|con|modificazioni|nella|in|il|la|i|gli|le|lo|e|ed|nonch[e\u00e9]|poi|successivamente|del|della)\b|"
                 r"\b(?:dall|dell|l)['\u2019]|\b(?:articol[oi]|artt?\.|comm[ai]|letter[ae]|numer[oi]|n\.)\s*[\w-]+\)?)*$", re.I)


# what stands between an act and "modificato dalla legge ...": "la disciplina introdotta dalla legge" is about no act named before
_AS_AMENDED = re.compile(r"(?:[\s,()\u2013-]|\b(?:articol[oi]|artt?\.|comm[ai]|letter[ae]|numer[oi])\s*[\w-]+|"
                         r"(?<!\w)(?:come|cos[i\u00ec]['\u2019]?|ed?|gi[a\u00e0]['\u2019]?|poi|da|ultimo|anche|quale|nel|nella|suo|sua|testo|formulazione|versione|vigente|"
                         r"risultante|successiv\w+|modific\w+|integrazioni|parzialmente|[e\u00e8]['\u2019]?|stat[oa]|n\.)(?!\w))*")
# after a title too: "legge n. 968, sulla concessione di indennizzi, modificata dalla legge n. 607"
_AS_LAST = re.compile(r"(?:(?!;|[a-z\u00e0-\u00f9]['\u2019]?\.\s+[A-Z]).)*(?:[,(]\s*|\b(?i:come|cos[i\u00ec]['\u2019]?|ultimo|successivamente)\s+)", re.S)


_IN_BRACKETS = re.compile(r"\s*\([^()]*\)")  # after an act, its title: "legge regionale n. 18 (Modificazioni alla legge regionale n. 75)"


def _made_by(t: str, at: int, ends: list) -> str:
    """What the act named at t[at] did to the one before it: "amended", "converted" or nothing. ends: where the acts named in t end."""
    start = max(0, at - 400)
    said = t[:start] + re.sub(r"\([^()]*\)", lambda m: " " * len(m[0]), t[start:at])
    for m in _ACT.finditer(t, start, at):  # "modificato dal d.lgs. n. 517 e dal d.lgs. n. 229": each of them
        said = said[:m.start()] + " " * (m.end() - m.start()) + said[m.end():]
    m = _MADE.search(said + re.match(r"(?:(?:da\w*|con|nella|dell[ao]?|del)\b)?", t[at:])[0], start)
    if not m or m["by"].lower() == "convertit":
        return m and "converted" or ""
    end = max((e for e in ends if e <= m.start()), default=None)
    return "amended" if end is not None and (_AS_AMENDED.fullmatch(said[end:m.start()]) or _AS_LAST.fullmatch(said[end:m.start()])) else ""


def _is(kind: str, kinds: tuple) -> bool:
    """Whether an act of this kind is one of the kinds a noun can say: "legge" is of a Region too, "decreto" any decree."""
    return kind in kinds or kinds == ("decreto",) and "decreto" in kind or kinds[:1] in (("legge",), ("legge.regionale",)) and kind.startswith(
        kinds[0] + ".") or kinds == ("legge.regionale",) and kind.startswith("legge.provinciale.")


# after "citata legge", "medesimo decreto": the day, or the number and the year, that say which of the acts named before it is
_ITS_DAY = re.compile(rf"\s*(?:del\s+|in\s+data\s+)?(?P<d>\d{{1,2}})\s*[°º]?\s+(?P<m>{_MONTHS})\s+(?P<y>\d{{4}})\b", re.I)
_ITS_NUMBER = re.compile(rf"\s*(?:(?:del\s+)?(?P<y1>\d{{4}})\s*,?\s*)?(?:n\.|n°|numero)\s*(?P<n1>\d+)(?:\s*(?:/|,?\s*del(?:l['\u2019])?\s*(?:anno\s+)?)(?P<y2>\d{{4}})\b)?|"
                         rf"\s+(?P<n2>\d+)\s*(?:/|del(?:l['\u2019])?\s*(?:anno\s+)?)(?P<y3>\d{{4}})\b|"
                         rf"\s+(?P<n3>\d+)\b(?!\s*(?:[/°º,]|del\b|{_MONTHS}))", re.I)


def its_day(t: str, pos: int = 0) -> str | None:
    """"[della citata legge] 10 agosto 1893": the day the words at t[pos] give, "1893-08-10"."""
    m = _ITS_DAY.match(t, pos)
    return m and f"{m['y']}-{_MONTHS[3:-1].split('|').index(m['m'].lower()) + 1:02d}-{int(m['d']):02d}"


def _day_named(ctx: Ctx, ci: int, pos: int, key: str) -> str:
    """The day of an act named at a place, or its year: of its key, or of its words where the collection does not hold it."""
    if key != OUTSIDE:
        return key.split(":")[1].split(";")[0]
    words = ctx.texts[ci][pos:ctx.said.get((ci, pos), (pos, None))[0]] if ci < len(ctx.texts) else ""
    m = re.search(rf"\d{{1,2}}\s*[°º]?\s+{_MONTHS}\s+\d{{4}}\b", words, re.I)
    return its_day(m[0]) if m else (re.findall(r"\b\d{4}\b", words) or [""])[-1]


def anaphora(ctx: Ctx, ci: int, pos: int, noun: str, number=None, said: str = "", when: str = ""):
    """"della medesima legge", "del decreto stesso": the last act of that kind named before it in the article, not one that only amended
    the act before it, nor one named in the words written into another act. With a number, "del decreto legislativo n. 152", or a day (when),
    "della citata legge 10 agosto 1893", the one act named before that has it; the year tells apart two of one number. The words "testo unico", "regolamento" say no kind and stay unresolved without a number. said is the whole
    of the words: "stessa" and "medesima" can be of the act that speaks, "citata" and "predetta" are not."""
    kinds = kind_of_noun(noun)
    if kinds is None:
        return OUTSIDE
    before = [x for x in ctx.mentions if (x[0], x[1]) < (ci, pos)]
    if number is not None or when:
        held = [x for x in before if x[2] != UNRES and (not kinds or _is(x[3] or "", kinds)) and (
            number is None or ctx.said.get(x[:2], (0, x[2].split(";")[-1]))[1] == number)]
        then = [x for x in held if when and _day_named(ctx, *x[:3]).startswith(when)]
        held = then if then or number is None else held
        keys = {x[2] for x in held}
        if number is not None and then and len(keys) == 2 and len({x[3] for x in held if x[3]}) == 1:
            keys -= {OUTSIDE}  # "d.P.R. 27 ottobre 1972, n. 633", and then "26 ottobre": a slip in the day
        return keys.pop() if len(keys) == 1 else UNRES
    within = _in_quotes(ctx, ci, pos)
    titles = [(c, *m.span()) for (c, _), (end, _) in ctx.said.items() if c < len(ctx.texts) and (m := _IN_BRACKETS.match(ctx.texts[c], end))]
    before = [x for x in before if _in_quotes(ctx, x[0], x[1]) == within and not any(
        c == x[0] and a <= x[1] < b and (c < ci or b <= pos) for c, a, b in titles)]
    itself = re.search(r"stess|medesim", said or "stess", re.I) and _is(ctx.key.split(":")[0], kinds)
    later = None  # the act that amended the one before it, where that is of another kind
    for mci, mpos, key, kind in reversed(before) if kinds else ():
        by = _made_by(ctx.texts[mci], mpos, [e for (c, p), (e, _) in ctx.said.items() if c == mci and p < mpos]) if mci < len(ctx.texts) else ""
        if by == "amended":  # "decreto legislativo n. 502, come modificato dal decreto legislativo n. 229"
            later = later or _is(kind or "", kinds) and ((mci, mpos), key) or None
        elif later or _is(kind or "", kinds):
            at, key = ((mci, mpos), key) if _is(kind or "", kinds) else later
            return UNRES if by == "converted" and at == (mci, mpos) or _another(ctx, at, (ci, pos), kinds, itself) else key
    return UNRES


# the words after "citato decreto", "medesima legge" that say another act than the last one named
_SAYS_ANOTHER = re.compile(
    r"\s*(?:del(?:l['\u2019])?\s*(?P<year>\d{4})\b(?!\s*,?\s*n\.)|(?:del\s+|in\s+data\s+)?\d|(?:inter)?ministerial|president|prefettizi|dirigenzial|direttorial|commissarial|assessoril|"
    r"delegat|attuativ|finanziari|costituzional|(?:delega|quadro)\b|di\s+(?:\w+(?:[zs]ione|mento)|nomina|rinvio|riforma|modifica|"
    r"revoca|rilascio|esercizio|bilancio|stabilit|contabilit|riordino|registro|guerra|esproprio)|"
    r"de(?:l|lla|llo|i|gli|lle)\s+(?:president|minist|capo|dirett|commissar|sindac|prefett|giunta|region|ragionier|governo|stato\b)|dell['\u2019]\s*(?:assessor|agenzi|autorit|intendent))", re.I)
_BACK = r"(?:stess|medesim|predett|suddett|anzidett|dett|(?:(?:sopra|so[pv]ra|sovra|pre|suc?)\s?)?citat|(?:sopra\s?|sum)?menzionat|richiamat|ripetut)[oa]"
_DECREE = r"decreto(?:[\s-]+legge|\s+legislativo|\s+del\s+presidente\s+della\s+repubblica)?"
# after the act named: its title in brackets, and the short name it is given
_ITS_TITLE = re.compile(r"\s*\([^()]*\)|[\s,(]*(?:(?:di|in)\s+seguito|d['\u2019]ora\s+in\s+(?:avanti|poi))[\w\s,]*?\b(?:(?:de)?nominat|indicat|definit|chiamat)[oa]\W+"
                        r"(?:legge|decreto)(?:\s+(?:regionale|provinciale|legislativo))?", re.I)
_DECREE_AGAIN = re.compile(rf"\b(?:{_BACK}\s+{_DECREE}|{_DECREE}\s+{_BACK})\b", re.I)
_A_DECREE = re.compile(r"\bdecret[oi]\b|\bd\.\s?m\.", re.I)
_A_LAW = re.compile(r"\blegg[ei]\s+(?:(?:regional|provincial|costituzional|statal|finanziari|delega|quadro)|\d|n\.|di\s+(?:conversione|bilancio|approvazione|ratifica|delega))", re.I)


def _in_quotes(ctx: Ctx, ci: int, pos: int):
    """The words written into another act that the place is in: (comma index, start, end), or None."""
    return next(((ci, a, b) for a, b in ctx.quoted.get(ci, ()) if a <= pos < b), None)


def _another(ctx: Ctx, start: tuple, end: tuple, kinds: tuple, itself: bool) -> bool:
    """Whether the words between two places name, with no number or in the plural, another act that the noun can mean, or (itself) the act
    that speaks: "dalla data di entrata in vigore della presente legge", "con decreto del Ministro". Words written into another act between
    the two do not count."""
    law = kinds[0].startswith("legge")
    for i in range(start[0], min(end[0] + 1, len(ctx.texts))):
        t = ctx.texts[i][:end[1]] if i == end[0] else ctx.texts[i]
        gone = [(mpos, mend) for (mci, mpos), (mend, _) in ctx.said.items() if mci == i and (i, mpos) >= start]
        gone += [(0, start[1])] * (i == start[0]) + ([] if _in_quotes(ctx, *end) else list(ctx.quoted.get(i, ())))
        for a, b in gone:
            title = _ITS_TITLE.match(ctx.texts[i], b)
            b = title.end() if title else b
            t = t[:a] + " " * (min(b, len(t)) - a) + t[b:]
        if itself and re.search(rf"\b(?:presente|quest[oa])\s+{'legge' if law else 'decreto'}\b", t, re.I):
            return True
        if law and _A_LAW.search(t) or kinds == ("decreto",) and _A_DECREE.search(_DECREE_AGAIN.sub(" ", t)):
            return True
    return False


_TEXT_NAME = re.compile(r"(?:(?:del|della|dello|dei|degli|delle|al|alla|il|lo|la|di)\s+|(?:dell|all)['’]\s*)?"
                        r"(?:testo\s+unico|t\.\s?u\.|codice|regolamento|disciplina|norme|ordinamento)\b", re.I)
_LINK = re.compile(r",?\s*(?:di\s+cui\s+(?:al|alla|all['\u2019])|approvat[oaie]\s+(?:con|col(?:la)?|dal|dalla)|"
                   r"(?:emanat|adottat)[oaie]\s+(?:con|col(?:la)?)|recat[oaie]\s+(?:dal|dalla))\s*", re.I)


_ACRONYM = re.compile(r"(?-i:\bTU[A-Z]{1,4})\b|\bt\.\s?u\.\s?[a-z]\.", re.I)


# "decreto legislativo di attuazione della legge n. 78 del 2022": the contracts code of 2023 before it had a number
_CODE_2023 = re.compile(r"(?:decreto\s+legislativo\s+)(?:recante\s+il\s+codice\s+)?di\s+attuazione\s+(?:dell['\u2019]articolo\s+1\s+)?"
                        r"della\s+legge\s+(?:21\s+giugno\s+2022,\s*)?n\.\s*78\b(?:\s+del\s+2022)?", re.I)


def cite_link(t: str, pos: int):
    """"del citato regolamento di cui al decreto ... n. 230 del 2000": the act after "di cui al"."""
    m = _LINK.match(t, pos)
    if not m:
        return None
    a = _CODE_2023.match(t, m.end())
    if a:
        return CONTRACTS[2023], ("text", CONTRACTS[2023]), a.end()
    a = _ACT.match(t, m.end())
    if not a:
        return None
    aid = _from_match(a)
    key = resolve_key(aid.kind, aid.date, aid.year, aid.number)
    return (key or OUTSIDE), ("text", aid.key), a.end()


# --- which act a code's name means ------------------------------------------------------
# Normattiva links a name to one act wherever it stands: "codice dei contratti pubblici" to the code of 2006, also
# where the words go on with the code of 2016 or of 2023.
_CODE_NAME = re.compile(r"\b(?:codice|testo\s+unico)\b", re.I)
# the words with which the title of another act begins like that of one known by name: "testo unico della finanza
# [locale]", "imposta di registro [e altri tributi indiretti]"
_OTHER_TITLE = re.compile(r"\s*(?:stradale|locale|militare(?:\s+di\s+(?:pace|guerra)|\s+marittimo)?|per\s+(?:l['\u2019]\s*esercito|la\s+marina)|economica\s+e\s+popolare|"
                          r"popolare(?:\s+ed\s+economica|\s+e\s+(?:sovvenzionata|economica))?|e\s+(?:di\s+|gli\s+)?altri\s+tributi\s+indiretti)\b", re.I)
_CONTRACTS_2006 = re.compile(r",?\s*(?:relativi\s+a|di)\s+lavori,?\s+servizi\s+e\s+forniture(?:\s+in\s+attuazione\s+delle\s+direttive\s+"
                             r"2004/17/CE\s+e\s+2004/18/CE)?", re.I)
# "norme di attuazione del codice di procedura penale, di cui al decreto legislativo 28 luglio 1989, n. 271": the act
# that follows is the one of the rules
_RULES_OF = re.compile(r"\b(?:regolament\w+|attuazione|attuativ[aei]|esecuzione|coordinamento|transitori[ea])\b(?:(?!\bart(?:icol|\.|t\.))[^;:.])"
                       r"{0,60}$", re.I)
_TITLE_OF = re.compile(r"[\s,]*(?:e\s+successiv[ei][^;:.()]{0,40},\s*)?(?:(?:recante|concernente|contenente)\s*:?\s*(?:il\s+)?|"
                       r"\(?\s*(?:nel|di)\s+seguito\s*:?\s*(?:(?:anche\s+)?(?:denominat|indicat|definit)[oa]\s*:?\s*)?(?:il\s+)?|\(\s*)"
                       r"(?:nuovo\s+)?[\"\u00ab\u201c]?\s*$", re.I)
_A_CODE = re.compile(r"\bcodic[ei]\b|\btest[oi]\s+unic[oi]\b", re.I)
# "«codice ...»: il decreto ...", "«codice ...»: il codice di cui al decreto ..."
_MEANS = re.compile(r"[\"\u00bb\u201d]?\s*(?::\s*(?:indica\s+)?(?:il\s+)?(?:codice\s+di\s+cui\s+al\s+)?|\(\s*)", re.I)
# "codice dei contratti pubblici ..., di cui agli articoli 4 e 17 del decreto legislativo 18 aprile 2016, n. 50"
_ITS_ARTICLES = re.compile(r",?\s*di\s+cui\s+a(?:ll['\u2019]\s*articolo|gli\s+articoli)\s+\d[\d\s,a-z-]{0,40}?\s(?=del\s)", re.I)
# the number of an article in a list, and the name after the list: "32, [36], da 59 a 65 e 106 del codice dei contratti pubblici"
_LIST_OF_CONTRACTS = re.compile(r"(?:(?!\bart(?:icol|t?\.)|\blegge\b|\bdecreto\b)[^;:.()]){0,200}?\b(codice\s+dei\s+contratti\s+pubblici)\b", re.I)


def titled(t: str, s: int):
    """The act whose title starts at s: "decreto legislativo 18 aprile 2016, n. 50 (Codice dei contratti pubblici)"."""
    before = [m for m in _ACT.finditer(t, max(0, s - 200), s)]
    return before[-1] if before and _TITLE_OF.fullmatch(t, before[-1].end(), s) else None


def coded_act(t: str, s: int, e: int, key: str, ctx):
    """The act the words mean where a link on t[s:e], a code's name, goes to key: key itself, another act, OUTSIDE or
    UNRES. The act named right after the name decides, or the one whose title the name is."""
    end, other = e, _OTHER_TITLE.match(t, e)
    full = _CONTRACTS_2006.match(t, e) if key == CONTRACTS[2006] else None
    if other or full:
        end = (other or full).end()
    named = None
    link = _LINK.match(t, end) or _MEANS.match(t, end)
    if link:
        if _CODE_2023.match(t, link.end()):
            return CONTRACTS[2023]
        named = _ACT.match(t, link.end())
    elif key == CONTRACTS[2006]:
        link = _ITS_ARTICLES.match(t, end)
        named = link and _ACT.match(t, link.end())
        aid = named and _from_match(named)
        if not (named and resolve_key(aid.kind, aid.date, aid.year, aid.number) in CONTRACTS.values()):
            named = None
    named = named or titled(t, s)
    if named is not None:
        aid = _from_match(named)
        k = resolve_key(aid.kind, aid.date, aid.year, aid.number)
        date, number = key.split(":")[1].split(";")
        if str(aid.number) == number or k is None and aid.date == date:
            return key  # the code itself, or a slip in the date or in the number
        k = k or resolve_key(aid.kind, None, (aid.date or "")[:4], aid.number)
        if k not in CONTRACTS.values() and _RULES_OF.search(t, max(0, s - 160), s):
            return key  # the act of the rules that carry the code out
        if aid.kind == "legge" or k and not _A_CODE.search(IX["acts"][k].title or ""):
            return key  # "la riforma del codice di procedura penale, di cui al decreto legislativo n. 150 del 2022", or
            # the law that delegates a code
        return k or OUTSIDE
    if other:
        return UNRES
    if key == CONTRACTS[2006] and not full and not _CONTRACTS_2006.search(t, s, e) and (ctx.act.get("date") or "") >= CONTRACTS_SHARED:
        return UNRES  # the name of three codes
    return key


# Normattiva reads "L." and two numbers as a law of a year: sums in lire ("L. 32 - 2ª Categoria", "L. 1300 IN 29"), the
# Official Journal ("GU n. L 336 del 31.12.1993", "Idem n. L 128/79", "GU L 14 del 1975"), a collective agreement ("C.C.N.L.
# 1994-1997"); and the day of "31/V/1974, n. 419" as the number of the act
_NO_LAW = re.compile(r"(?:l\.?|legge)(?:;|\s+e\b|\s*\d[\d.]*\s*(?:-|,|in\b))", re.I)


def no_law(t: str, s: int, e: int, info: str) -> bool:
    """Whether the words t[s:e] of a link that gives an act by its year alone name none, or another."""
    if not re.match(r"[a-z.]+:\d{4};", info):
        return False
    before = t[max(0, s - 12):s]
    return bool(re.search(r"\b\d{1,2}/[IVX]+/\d{4}\b", t[s:e]) or info.startswith("legge:") and (
        _NO_LAW.match(t, s) or re.search(r"\bc\.\s?c\.\s?n\.\s*$", before, re.I)
        or re.match(r"L\s+\d", t[s:e]) and re.search(r"\b(?:n\.|G\.?\s?U\.?(?:\s?C\.?\s?E\.?)?)\s*\[?$", before)))


def coded_links(t: str, tags: list, ctx) -> list:
    """The links of a comma, those on the name of a code sent to the act that the words around it say. A link whose words
    name an act by its number stays as it is."""
    out = []
    for s, e, h in tags:
        key, frag, info = href_act(h)
        if no_law(t, s, e, info):
            continue
        if key == ixm.COST:
            new = constitution_link(t, s, e, ctx)
            if new is None:
                continue
            h = h if new == key else f"={new}|{frag}|{info}"
        if key in IX["acts"] and not _ACT.search(t, s, e):
            new, name = key, None
            for name in _CODE_NAME.finditer(t, s, e):
                pass
            if name is not None and not re.search(r"\d", t[name.end():e]):
                new = coded_act(t, name.start(), e, key, ctx)
            elif name is None and key == CONTRACTS[2006]:
                name = _LIST_OF_CONTRACTS.match(t, e)
                new = coded_act(t, name.start(1), name.end(), key, ctx) if name else key
            if new == key and (key in APPROVED or key == CPP):
                # the code of the day, unless the words name an act with it (for "codice di procedura penale" one of 1988
                # or later), or say "nuovo" since the law that delegated the code of 1988
                link = name and _LINK.match(t, e)
                act = link and _ACT.match(t, link.end()) or name and titled(t, name.start())
                aid = act and _from_match(act)
                to_come = key == CPP and name and (ctx.act.get("date") or "") >= CPP_DELEGATED and re.search(r"\bnuovo\s+$", t[:name.start()], re.I)
                if not (to_come or act and (key != CPP or str(aid.date or aid.year) >= "1988")):
                    new = dated_code(key, ctx, t, name.start() if name else s, e if name else 0)
            if new != key:
                h = f"={new}|{frag}|{info}"
        out.append([s, e, h])
    return out


def act_at(t: str, w: int, tags: list, ctx: Ctx, ci: int):
    """The act named at word start w: (key, how, end) or None when no act starts here."""
    r = _act_at_word(t, w, tags, ctx, ci)
    if ctx.names and (r is None or (r[0], r[1][0]) in ((UNRES, "anaphora"), (OUTSIDE, "named"))) and not any(a <= w < b for a, b in ctx.quoted.get(ci, ())):
        return ctx.names.at((*ctx.place, ci), t, w) or r  # "della legge", where the act calls one so
    return r


def _act_at_word(t: str, w: int, tags: list, ctx: Ctx, ci: int):
    for ti, (s, e, h) in enumerate(tags):
        if w <= s <= w + 40 and _PREP_ONLY.match(t[w:s]):
            key, frag, info = href_act(h)
            said = act_at(t, w, [], ctx, ci)
            if said and said[0] == key and key not in (OUTSIDE, UNRES):
                return key, ("tag+text", ti, said[1][0]), max(e, said[2])  # the words name the act the link names (#15)
            return key, ("tag", ti), e
    if ACT_HOOK is not None:
        r = ACT_HOOK(t, w, ctx, ci)
        if r is not None:
            return r
    r = statutes.at(t, w, ctx)
    if r is not None:
        return (r[0] if r[0] == SELF or r[0] in IX["acts"] else OUTSIDE), *r[1:]
    m = _ACT.match(t, w)
    if m:
        aid = _from_match(m)
        key = resolve_key(aid.kind, aid.date, aid.year, aid.number)
        return (key or OUTSIDE), ("text", aid.key), m.end()
    for rx, kdn in NAMED_ACTS:
        am = rx.match(t, w)
        if am:
            # "codice ..., di cui al decreto legislativo ...": the decree decides; but an acronym names one
            # act, so in "articolo 106 TUB, di cui alla legge 23 novembre 1939" the law is another act's
            other = _OTHER_TITLE.match(t, am.end())
            link = None if _ACRONYM.search(am.group(0)) else cite_link(t, other.end() if other else am.end())
            if link:
                return link
            day = ctx.act.get("date") or "9999"
            while kdn in NAMED_BEFORE and day < kdn[1] and not put_in_later(ctx, t, w, kdn[1]):
                kdn = NAMED_BEFORE[kdn]
            if kdn is None or other or day < kdn[1] and kdn in NAMED_BEFORE.values():  # "testo unico della finanza locale" is not the one of finance
                return UNRES, ("named", am.group(0)), am.end()
            key = dated_code(f"{kdn[0]}:{kdn[1]};{kdn[2]}", ctx, t, w, am.end())
            if key == UNRES:
                return UNRES, ("earlier code", am.group(0)), am.end()  # a 1914 "Codice di procedura civile": 1865's
            if key == OLD_CPP:
                return OLD_CPP, ("named", am.group(0)), am.end()
            return (resolve_key(kdn[0], kdn[1], None, kdn[2]) or OUTSIDE), ("named", am.group(0)), am.end()
    for rx, key in NAMED:
        am = rx.match(t, w)
        if am:
            if key == "@anaphora":
                ex = _ACT.match(t, am.start("noun"))
                if ex:  # "della medesima legge 10 febbraio 1989, n. 48": the act is named in full
                    aid = _from_match(ex)
                    return (resolve_key(aid.kind, aid.date, aid.year, aid.number) or OUTSIDE), ("text", aid.key), ex.end()
                if re.match(r"\s*(?:regional|provincial)[ei]\b", t[am.end():am.end() + 20], re.I):
                    return OUTSIDE, ("named", am.group(0)), am.end()  # "medesima legge provinciale n. 13 del 1998"
                link = cite_link(t, am.end())
                if link:
                    return link
                num = _ITS_NUMBER.match(t, am.end())  # "della suddetta legge 1684", "del citato decreto n. 633 del 1972"
                year = num and (num["y1"] or num["y2"] or num["y3"]) or ""
                num = num and (num["n1"] or num["n2"] or num["n3"])
                more = am.end() == am.end("noun") and not num and _SAYS_ANOTHER.match(t, am.end())
                if more:  # "del citato decreto del Ministro della salute": not the last one named; "della citata legge del 1990" may be
                    said = spellings.act_at(t, w, int((ctx.act.get("date") or ctx.key.split(":")[1])[:4]), IX, resolve_key)
                    if said and said[0]:
                        return said[0], ("text", said[1]), said[2]
                    day = its_day(t, am.end())  # "della citata legge 10 agosto 1893"
                    if day:
                        return anaphora(ctx, ci, w, am.group("noun"), None, am.group(0), day), ("anaphora", am.group(0)), am.end()
                    key = anaphora(ctx, ci, w, am.group("noun"), None, am.group(0)) if more["year"] else UNRES
                    return key if more["year"] and f":{more['year']}-" in key else UNRES, ("anaphora", am.group(0)), am.end()
                key = anaphora(ctx, ci, w, am.group("noun"), num, am.group(0), year)
                said = key == UNRES and year and spellings.act_at(t, w, int((ctx.act.get("date") or ctx.key.split(":")[1])[:4]), IX, resolve_key)
                if said and said[0]:  # "del citato decreto del Presidente della Repubblica 309 del 1990", which was not named before
                    return said[0], ("text", said[1]), said[2]
                return (key, ("anaphora", am.group(0) + (" n. " + num if num else "")), am.end())
            if key == "@cost":
                key = constitution(t, _COST_WORD.search(t, am.start(), am.end() + 1).start(), am.end(), ctx)
                if key is None:
                    continue
                return key, ("named", "Cost."), am.end()
            if key == SELF:
                return SELF, ("named", am.group(0)), am.end()
            link = cite_link(t, am.end()) if key in APPROVED or key == CPP else None
            if link:
                return link  # "codice civile approvato con regio decreto 25 giugno 1865, n. 2358"
            key = dated_code(key, ctx, t, w, am.end())
            if key == UNRES:
                return UNRES, ("earlier code", am.group(0)), am.end()  # a 1914 "Codice di procedura civile": 1865's
            return key, ("named", am.group(0)), am.end()
    nm = _TEXT_NAME.match(t[w:w + 40])
    if nm:
        # the name of an act, then its decree: only within the name, before the clause goes on
        for lk in _LINK.finditer(t, w + nm.end(), min(len(t), w + 220)):
            between = t[w:lk.start()]
            if re.search(r";|:|,\s*(?:e|ed|o|nonch[eé]'?)\s|\b(?:che|sono|non|si)\b|\be['’]\s|\b[eè]\s+(?:stat|previst)"
                         # nor does a new article start in it: "Art. 204 testo unico - Art. 20 norme approvate con ...", but
                         # "del regolamento in esecuzione dell'articolo 2 della legge n. 406, approvato con ..."
                         r"|(?:[^\w\s'\u2019]|\b(?:ed?|o)\s+(?:\w+\s+|\w+['\u2019])?)\s*\bart(?:icol[oi]\b|t?\.)"
                         # the name ends where a clause or a new item starts: "del regolamento, al fine
                         # della corresponsione ...", "del testo unico e delle profumerie alcoliche"
                         r"|,\s*(?:al|ai|alla|per|ove|qualora|in\s+caso|secondo|salv[oaie]|fatt[oaie]\s+salv|ferm[oaie]|anche|purch[eé])\b"
                         r"|\s(?:e|ed|o)\s+(?:del|della|dello|dei|degli|delle|dell['’])", between, re.I):
                break
            a = _ACT.match(t, lk.end())
            if a:
                aid = _from_match(a)
                if aid.kind == "legge" and re.match(r"\s*di\s+cui", lk.group(0), re.I) and \
                        re.search(r"regolament|norme|disciplina", nm.group(0), re.I):
                    continue  # "regolamento ... degli enti pubblici di cui alla legge n. 70, approvato con decreto ...":
                    # a law provides for a regulation, the decree that approves it holds it
                aid_key = resolve_key(aid.kind, aid.date, aid.year, aid.number)
                return (aid_key or OUTSIDE), ("text", aid.key), a.end()
            r = spellings.act_at(t, lk.end(), int((ctx.act.get("date") or ctx.key.split(":")[1])[:4]), IX, resolve_key)
            if r and r[0]:  # "del regolamento di cui al decreto del Ministro delle finanze 31 maggio 1999, n. 164"
                return r[0], ("text", r[1]), r[2]
            if not _TEXT_NAME.match(t, lk.end()):  # "le norme recate dal regolamento di cui al decreto ...": its act is further on
                break
    r = spellings.act_at(t, w, int((ctx.act.get("date") or ctx.key.split(":")[1])[:4]), IX, resolve_key)
    # "del testo unico 31 agosto 1933, n. 1592", "della legge n. 833/78"; with no such act a link may still say which
    return r and ((r[0], ("text", r[1]), r[2]) if r[0] else (UNRES, ("actish", r[1]), r[2]))


_DATED = re.compile(r"\s*(?:\w+['\u2019]?\s*){1,4}?\d{1,2}[°º]?\s+(?:gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|"
                    r"settembre|ottobre|novembre|dicembre)\s+\d{4}\s*,?\s*n\.", re.I)


_NOT_OF = re.compile(r"\s*(?:al|alla|allo|ai|agli|alle|dal|dalla|dallo|dai|dagli|dalle|nel|nella|nello|nei|negli|nelle|"
                     r"con|per|in)\b|\s*(?:all|dall|nell)['\u2019]", re.I)


def qualifiers_end(window: str) -> int:
    """Where the qualifiers after a citation stop. In "dell'Accordo" the preposition belongs to the act's name."""
    q = cite._qualifiers_end(commilist.digits(window))  # "art. 2 - II comma - della legge"
    back = re.search(r"(?:\b(?:dell|all|dall|nell)['\u2019]\s*)$", window[:q], re.I)
    return back.start() if back else q


_ENDS_AND = re.compile(r"\b(?:nonch[eé]['\u2019]?|e|ed|o|ovvero|oppure)\s*$", re.I)
_LETTER_E = re.compile(r"\blett(?:er[ae]|\.)\s*(?:[a-z]\s*,\s*)*[eo]\s*$", re.I)  # "articolo 6, lettera e della legge": a letter


_SHORT_NAME = re.compile(r"(?<![\w'\u2019])(?=[dlr]\s?\.|dlgs\b|dpr\b)", re.I)


# "l'articolo 20, comma 1, come modificato dall'articolo 16 della presente legge": of the law that this one amends, and the words do not
# always say which that is
_BY_THIS_ACT = re.compile(
    r"\s*,?\s*(?:(?:cos[ìi]['\u2019]?\s+)?come|nel\s+testo)\s+(?:(?:da\s+ultimo|ultimamente|gi[àa]|cos[ìi]|ulteriormente|rispettivamente)\s+)*"
    r"(?:modificat|sostituit|introdott|inserit|aggiunt|integrat|novellat|riformulat)\w+\s+(?:(?:e|o|ed)\s+\w+\s+)?"
    r"(?:da[il]?|dalla|dallo|dalle|dagli|dall['\u2019]|con)\s*(?:[^.;:]{0,60}?\bpresent[ei]\b|precedent[ei]\s+(?:articol|comm)[oi]\b)", re.I)


def _bracket_closes(t: str, pos: int, gap: str) -> bool:
    """Whether the gap after an article closes a bracket that opened before it and that names an act: "l'articolo 27 (Vigilanza - legge
    n. 47, art. 4) del d.P.R. n. 380". A bracket after a letter or a number is its own: "lettera a) della legge"."""
    at = re.search(r"[()]", gap)
    if not at or at[0] == "(" or re.search(r"\b(?:lett(?:er[ae]|\.)|n\.|numer[oi])\s*\w+\s*$|\b[a-z]{1,2}\s*$", t[:pos + at.start()][-30:], re.I):
        return False
    opened = t.rfind("(", max(0, pos - 300), pos)
    return opened >= 0 and ")" not in t[opened:pos] and bool(_ACT.search(t, opened, pos))


def target_after(t: str, pos: int, tags: list, ctx: Ctx, ci: int):
    """The act a citation ending at pos belongs to: (key, how, gap, where the words that name the act stand)."""
    window = cite._window(t, pos)
    q = qualifiers_end(window)
    for s in _SHORT_NAME.finditer(window, 0, q):  # "art. 9, D.P.R. 11 febbraio 1961, n. 249": no letters of a comma, a name
        found = act_at(t, pos + s.start(), [], ctx, ci)
        if found and found[1][0] in ("text", "actish"):
            q = s.start()
            break
    gap = window[:q]
    w = pos + q
    if q < len(window):
        found = act_at(t, w, tags, ctx, ci)
        if found:
            key, how, end = found
            if _bracket_closes(t, pos, gap):
                return UNRES, ("chain", how), gap, None
            if _NOT_OF.match(t, w):
                # "dell'art. 30, comma 2, nonche' alla legge 7 agosto 1990, n. 253", "dall'articolo 193-bis
                # e dal decreto legislativo n. 197": an article belongs to an act after it only through
                # "del", "della", ...; "alla", "dal", "nel" start a new item
                return UNRES, ("chain", how), gap, None
            if re.search(r"\b(?:nonch[eé]['\u2019]?|e|ed|o|ovvero|oppure)\s+(?:al|alla|allo|ai|agli|alle|all['\u2019]|dal|dalla|dallo|dai|"
                         r"dagli|dalle|dall['\u2019]|nel|nella|nei|negli|nelle|nell['\u2019]|con|per|in)\s*$", gap, re.I):
                # "dell'art. 30, comma 2, nonche' alla legge 7 agosto 1990, n. 253": a new item, the
                # article belongs to the act before
                return UNRES, ("chain", how), gap, None
            if how[0] in ("text", "tag+text", "name") and _ENDS_AND.search(gap) and not _LETTER_E.search(gap):
                # "ai sensi del citato articolo 1 e della legge 22 ottobre 1971, n. 865": the law is a second
                # thing cited, and the article is of the act before it. A link on the law is the law's own
                return UNRES, ("chain", how), gap, None
            if re.search(r"\barticol[oi]\b|\bartt?\.", gap, re.I):
                # "dell'articolo 3, comma 1, e dell'articolo 4 del decreto ...": the act may
                # belong to the last article only (of_the_last)
                return UNRES, ("chain", how, key), gap, None
            return key, how, gap, (w, end)
        if ACTISH.match(window, q):
            return UNRES, ("actish", window[q:q + 60]), gap, None
        if _DATED.match(window, q):
            return UNRES, ("actish", window[q:q + 60]), gap, None
        if _BY_THIS_ACT.match(window, q):
            return UNRES, ("amended here", ""), gap, None
    elif len(window) == 240:
        return UNRES, ("long", ""), gap, None
    return SELF, ("bare", ""), gap, None


_OF = re.compile(r"(?:del|dello|della|dei|degli|delle|di)\b|dell['\u2019]", re.I)
_ACT_WORD = re.compile(r"(?<![\w'\u2019])(?=[dlrc]\s?\.|legge\b|decret|regi[oa]\b|dlgs\b|dpr\b|codice\b|testo\s+unico|t\.\s?u|costituzione\b)", re.I)
# the title of an act: "legge 7 agosto 1990, n. 241 (Nuove norme ...)", "... \u00abNuove norme ...\u00bb"
_ACT_TITLE = re.compile(r"\s*(?:\([^()]{0,300}\)|[\u00ab\u201c\"][^\u00bb\u201d\"\n]{0,300}[\u00bb\u201d\"])")
_JOIN = re.compile(r"[^\S\n]*(?:[,(]\s*)?")  # on a new line, with no comma before it, an article is another row
_COMMA = re.compile(r"[^\S\n]*,\s*")
_ARTICLE = re.compile(r"\bart(?:icol[oi]|t?\.)\s*\d", re.I)
_OTHER_ITEM = re.compile(r"[;:]|\d\s*\.\s|\b(?:dell|all|dall|nell)['\u2019]|\b(?:degli|agli|dagli|negli)\b", re.I)
_LIST_SPAN = 420  # how far back the act may be: its title and the articles before stand between


def act_before(t: str, pos: int, tags: list, ctx: Ctx, ci: int, first: bool = False):
    """The act named right before the article at pos, with no "della": "L. 7 agosto 1990, n. 241, art. 5", and for the articles
    that follow, "art. 5, comma 2, e art. 6". (key, how, start, end), or None. first: no article stands between, nor a bracket
    or a title alone: "d.P.R. 380/2001 (art. 8, l.r. 28/2011)" is art. 8 of the second."""
    if not re.search(r"[\w)\u00bb\u201d\"]\s*[,(]?\s*$", t[max(0, pos - 12):pos]):
        return None
    for w in reversed([m.start() for m in _ACT_WORD.finditer(t, max(0, pos - _LIST_SPAN), pos)]):
        found = act_at(t, w, tags, ctx, ci)
        if not found or found[2] > pos:
            continue
        title = _ACT_TITLE.match(t, found[2], pos)
        end = title.end() if title else found[2]
        join = first and (title or "(" in t[end:pos]) and _COMMA or _JOIN
        joined = join.match(t, end, pos)
        between = t[joined.end() if joined else end:pos]
        if not between or not first and _ARTICLE.match(between) and not _OTHER_ITEM.search(between) \
                and qualifiers_end(between) == len(between):
            return found[0], found[1], w, found[2]
        return None
    return None


_LIST_SEP = re.compile(r"\s*(?P<comma>,)?\s*(?P<and>(?:ed?|nonch[e\u00e9]['\u2019]?)\s+)?")
_TRAILING = re.compile(r"[\s,]*(?:\b(?:ed?|nonch[e\u00e9]['\u2019]?))?\s*$", re.I)
_WHOLE_LIST = 1500  # a list of the laws that finance a chapter of a regional budget is this long


def list_items(t: str, at: int, tags: list, ctx: Ctx, ci: int) -> list:
    """The items of the list that the article at at is in, articles and acts, with what joins each to the one before it:
    [(article?, a comma, "e")]. Articles in a row are one item."""
    out, end, held = [], None, False
    lo, hi = max(0, at - _WHOLE_LIST), at + _WHOLE_LIST
    for w, article in sorted([(m.start(), True) for m in _ARTICLE.finditer(t, lo, hi)] + [(m.start(), False) for m in _ACT_WORD.finditer(t, lo, hi)]):
        if end is not None and w < end:
            continue
        found = None
        if article:
            q = w + qualifiers_end(t[w:w + 240])
            for s in _SHORT_NAME.finditer(t, w, q):
                if (said := act_at(t, s.start(), [], ctx, ci)) and said[1][0] == "text":
                    q = s.start()
                    break
            stop = w + len(_TRAILING.sub("", t[w:q]))
            found = act_at(t, q, tags, ctx, ci)
        else:
            said = act_at(t, w, tags, ctx, ci)
            if not said:
                continue
            stop = said[2]
        joined = _LIST_SEP.fullmatch(t, end, w) if end is not None else None
        if joined is None:
            if held:
                break
            out = []
        if not (article and out and out[-1][0]):
            out.append((article, bool(joined and joined["comma"]), bool(joined and joined["and"])))
        held, end = held or w <= at < stop, stop
        if found:
            joined = _LIST_SEP.match(t, stop, q)
            out.append((False, bool(joined["comma"]), bool(joined["and"])))
            end = found[2]
        if not out[-1][0] and (title := _ACT_TITLE.match(t, end)) and not _ARTICLE.search(title[0]):
            end = title.end()
    return out if held else []


def list_order(t: str, at: int, tags: list, ctx: Ctx, ci: int):
    """What comes first in each item of the list that the article at at is in: "act", as in "L. 241/1990, art. 5, L. 689/1981, art. 6",
    or "article", as in "art. 5, L. 241/1990, art. 6, L. 689/1981". A list can cite an act whole. When it begins with an act and ends with
    one, "e" and the commas say how its items are divided; None where they do not."""
    items = list_items(t, at, tags, ctx, ci)
    if not items or items[0][0]:
        return "article"
    if items[-1][0]:
        return "act"
    said = {"article" if article else "act" for k, (article, _, joined) in enumerate(items) if k and joined and article != items[k - 1][0]}
    if not said:
        commas = [{comma for k, (article, comma, _) in enumerate(items) if k and article == which and items[k - 1][0] != which} for which in (True, False)]
        said = {("act" if commas == [{False}, {True}] else "article" if commas == [{True}, {False}] else None)}
    return said.pop() if len(said) == 1 else None


def beside(t: str, m, tags: list, ctx: Ctx, ci: int, after: tuple) -> tuple:
    """The act of the citation m, where no "della" says it: the one right before it, or the one right after. after: what
    target_after found. (key, how, gap, where the words that name the act stand)."""
    key, how, gap, act = after
    chain = how[0] == "chain"  # "art. 5, e l. 689/1981": the act is another item
    if act and (_OF.match(t, act[0]) or not gap.rstrip().endswith(",")) or not act and not chain and how != ("bare", ""):
        return after
    before = act_before(t, m.start(), tags, ctx, ci, first=bool(act) or chain)
    order = list_order(t, m.start(), tags, ctx, ci) if before and (act or chain) else "act"
    if before is None or order == "article":
        return after
    if order is None:
        return UNRES, ("beside", ""), gap, None
    return before[0], before[1], gap, before[2:]


def comma_of(gap: str):
    """The comma a citation names in its qualifiers, up to the next article ("articolo 4, commi 1
    e 2, e dall'articolo 29, comma 3": comma 1 of art. 4)."""
    gap = commilist.without_next(commilist.digits(gap))
    m = _COMMI_TXT.search(gap)
    if m and (not _COMMA_TXT.search(gap) or m.start() < _COMMA_TXT.search(gap).start()):
        return parse_comma(*m.groups())
    m = _COMMA_TXT.search(gap)
    if m:
        return parse_comma(*m.groups())
    c = cite._comma(gap or "")
    return (c, 1) if c and c > 0 else None


def comma_end(gap: str, comma):
    """The last comma of the range the comma of a citation begins: (5, 1) in "commi da 1 a 5" and "dal primo al
    quinto comma"; None where it begins none (#36)."""
    for r in cite._RANGE_RE.finditer(gap):
        if comma and (re.search(r"\bcomm[ai]\s+$", gap[:r.start()], re.I) or re.search(r"\bcomma\b", r.group(0), re.I)
                      or re.match(r"\s*comm[ai]\b", gap[r.end():], re.I)):
            low, high = (_said_comma(r.group(x)) for x in ("low", "high"))
            return high if low == comma else None
    return None


def commi_of(gap: str, before: bool = False) -> dict:
    """The comma the qualifiers name, where they name a range of commi its last one, and where they name a list ("commi 1, 4 e 5") the
    others. before: the words stand before the article."""
    comma = comma_of(gap)
    end = comma_end(gap, comma)
    if end:
        return {"comma": comma, "comma_to": end}
    commi = commilist.listed(gap if before else commilist.without_next(gap), before)
    told = comma in commi or commi and (before or comma is None and gap != commilist.digits(gap))  # cite does not read "I e II comma"
    return {"comma": commi[0], "others": commi[1:]} if told else {"comma": comma}


def each_comma(refs: list) -> list:
    """The references with one more for every other comma that the words name of an article."""
    out = []
    for r in refs:
        others = r.pop("others", ())
        out += [r] + [{**r, "comma": comma, "also": True} for comma in others]
    return out


def _said_comma(words: str):
    """(number, rank) of "3", "3-bis", "3°" or "terzo"."""
    m = re.fullmatch(r"(\d+)(?:\s*[°ºª]|" + _COMMA_LATIN + ")", words.strip(), re.I)
    if m:
        return parse_comma(*m.groups())
    return (cite.ORD.get(words.lower()) or -1, 1)


def more_articles(t: str, m, gap: str, bare: bool, last) -> list:
    """The articles a list goes on with after the commi of one: "artt. 29, secondo e terzo comma, e 30", "articoli
    22, commi 3 e 4, e 22-bis, comma 1, della legge" (#27). [(designation, start, end)] in gap, as
    cite._more_articles reads them: a number after a closed group of qualifiers that goes up from the article
    before (last). After "articolo" with one article the first of them must have a comma of its own ("articolo
    310, comma 1, 310-bis, comma 1"): in "articolo 1, comma 1, 2 e 3" the numbers are as often commi. Where the
    qualifiers stop at running words and no act follows (bare), a lone number before them is not taken ("comma 2,
    e 25 per cento"), unless the words say "articoli" and one article was read so far: the list they announce
    must go on."""
    said = cite._less_conj(gap)
    if not cite._gap_ok(said):
        return []
    many = cite.says_articles(m)
    one = not m.group("from") and len(cite._ONE.findall(m.group("list"))) == 1
    running = bare and len(gap) < len(cite._window(t, m.end()))
    return cite._more_articles(said, cut=running and not (many and one), prev=last, one=one and not many,
                               ranged=bool(m.group("from")), many=many and one)


# what may stand between the act a list hangs on and the colon: its title and the acts that amended it
# ("della legge 10 dicembre 1993, n. 515 (Disciplina ...), come da ultimo modificata dalla presente legge:")
_BRACKET = r"\((?:[^()]|\([^()]*\))*\)"
_AMENDS = r"(?:modific(?:he|azion[ei])|integrazion[ei]|aggiunte|variazioni)"
_LATER_ACTS = rf",?\s*(?:e\s+)?(?:successiv[ei]\s+{_AMENDS}(?:(?:\s*,\s*|\s+ed?\s+)(?:successiv[ei]\s+)?{_AMENDS})*|ss?\.\s?mm?\.\s?(?:e\s+)?ii?\.?)"
# what amended an act: the words of the names of acts, articles and dates, and no others, so that the tail does not run into the clause that
# follows ("convertito nella legge ..., e' dovuta ...:"). "e del decreto ..." names another act, not one that amends.
_HISTORY = (r",?\s*(?:e\s+)?(?:come\s+)?(?:da\s+ultimo\s+|successivamente\s+)?(?:modificat|integrat|sostituit|attuat|convertit)[oaie]\b"
            rf"(?:{_BRACKET}|(?!e\s+(?:del|dei|degli))(?:da(?:l|gli|i|ll[aeo])?|con(?:\s+(?:il|la|i|le))?|nella|in|ed|come|da\s+ultimo|successivamente|poi|modificazioni|modifiche|"
            r"modificat[oaie]|integrat[oaie]|sostituit[oaie]|attuat[oaie]|convertit[oaie]|del|dell[aeo]|dei|degli|presente|"
            r"legg[ei]|decret[oi]|legislativ[oi]|regi[oa]?|presidente|repubblica|giunta|regional[ei]|provincial[ei]|costituzional[ei]|articol[oi]|artt?|comm[ai]|"
            rf"letter[ae]|lett|nn|numer[oi]|lgs|{_MONTHS}|{'|'.join(LATIN)}|[a-z])\b|d[ae]ll['\u2019]|\d+(?!\d)[°º]?|[^\S\n]|[,./'\u2019)-])*"
            r"(?:(?:e['\u2019]|è)\s+(?:cos[iì]['\u2019]?\s+modificat[oa]|modificat[oa]\s+come\s+segue))?")
_ACT_TAIL = re.compile(rf"\s*(?:{_BRACKET}|\"[^\"\n]*\"|[\u201c\u00ab][^\u201d\u00bb\n]*[\u201d\u00bb])?(?:{_LATER_ACTS})?(?:{_HISTORY})?(?:{_LATER_ACTS})?\s*", re.I)


def list_act(t: str, colon: int, tags: list, ctx: Ctx, ci: int):
    """The act a list hangs on, named before its colon: not one its title or its amendments name."""
    for wm in _WORDSTART.finditer(t, max(0, colon - 480), colon):
        found = act_at(t, wm.start(), tags, ctx, ci)
        if found and (found[2] >= colon - 2 or _ACT_TAIL.fullmatch(t, found[2], colon)):
            return found[0], ("lead-in", found[1])
    return None


def lead_in(t: str, pos: int, tags: list, ctx: Ctx, ci: int):
    """"le seguenti disposizioni del decreto ...:\\na) articolo 104;": the act named before the colon."""
    line = t.rfind("\n", 0, pos) + 1
    if not cite._ITEM_HEAD.fullmatch(t, line, pos):
        return None
    first = None  # the list's first item, "a)"
    for fm in re.finditer(r"(?:^|\n)[ \t]*a\)\s", t[:pos]):
        first = fm.start()
    if first is None:
        return None
    colon = t.rfind(":", 0, first + 1)
    if colon < 0 or t[colon + 1:first + 1].strip():
        return None
    return list_act(t, colon, tags, ctx, ci)


def extract(ctx: Ctx, ci: int, t: str, tags: list) -> list:
    """References in one comma's text: dicts with target key, desig, comma, how, span, and where the words that name the act
    of an article stand (act)."""
    out = []
    used_tags, whole = set(), named_twice(t, whole_links(t, tags))
    for m in cite._CITE.finditer(t):
        if m.group("from"):
            items = [(d, m.start("from"), m.end("from")) for d in cite.range_articles(m.group("lo"), m.group("hi"))]
        else:
            items = []
            for n in cite._ONE.finditer(m.group("list")):
                try:
                    d = parse_desig(n.group(0))
                except ValueError:
                    continue
                s0 = m.start("list") + n.start()
                items.append((tuple(d), s0, s0 + len(n.group(0))))
        if not items:
            continue
        key, how, gap, act = beside(t, m, tags, ctx, ci, target_after(t, m.end(), tags, ctx, ci))
        more = more_articles(t, m, gap, how[0] == "bare", items[-1][0])
        if not more and len(items) == 1 and cite.says_articles(m) and not m.group("from"):
            more = commilist.articles_after(gap, items[0][0])
        if how[0] == "tag":
            used_tags.add(how[1])
        elif act and key not in (SELF, UNRES, OUTSIDE):  # the words name the act: a link to it on them, in every piece and
            for pieces, s, e, h in whole:                # copy of it, is this article's and not a second reference (#15)
                if s < act[1] and act[0] < e and href_act(h)[0] == key:
                    used_tags.update(pieces)
            if how[0] == "tag+text":
                how = ("tag+text", how[2])
        if key == SELF and how[0] == "bare":
            if cite._ANAPHORA.search(t, max(0, m.start() - 20), m.start()) or _ANAPHORA_NEAR.search(t, max(0, m.start() - 50), m.start()):
                key, how = UNRES, ("anaphora-before", "")
            elif _ANNEX_BEFORE.search(t, max(0, m.start() - 40), m.start()):
                key, how = UNRES, ("annex", "")  # "Tariffa, articolo 21": an article of an annex
            elif ctx.treaty and not own_has(ctx, items[0][0]):
                key, how = UNRES, ("treaty", "")  # a ratification law: bare numbers are the treaty's
            elif cite._ACT_BEFORE.search(t, max(0, m.start() - 140), m.start()):
                key, how = UNRES, ("act-before", "")
            else:
                li = lead_in(t, m.start(), tags, ctx, ci)
                if li:
                    key, how = li
        joined = len(how) == 3 and how[0] == "chain" and not any(a <= m.start() < b for a, b in ctx.quoted.get(ci, ()))
        # "in deroga al comma 10 del medesimo articolo 66, all'articolo 2199 del codice": the one before was named already
        joined = joined and not _POINTED.search(t, max(0, m.start() - 20), m.start())
        if joined and all(of_the_last(ctx, d, how[2], same_words(t, m.start(), gap)) for d, _, _ in items) and not more:
            key, how = how[2], ("text", "joined")
        told = commilist.told_before(t, m.start()) if len(items) == 1 else ""
        said = gap[:more[0][1]] if more else commilist.without_count(t, m.end(), gap)
        commi = {"comma": None} if len(items) > 1 else commi_of(told, True) if told else commi_of(said)
        for d, s0, e0 in items:
            out.append({"key": key, "d": d, **commi,
                        "how": how, "span": (m.start(), m.end()), "item": (s0, e0), "act": act})
        # the articles the list goes on with, each with the comma of its own qualifiers
        for (d, s0, e0), nxt in zip(more, [x[1] for x in more[1:]] + [len(gap)]):
            out.append({"key": key, "d": tuple(d), **({"comma": None} if cite._is_range(gap, s0) else commi_of(gap[e0:nxt])),
                        "how": how, "span": (m.start(), m.end()), "item": (m.end() + s0, m.end() + e0), "act": act})
    # Normattiva's links: confirm, contradict or add
    for ti, (s, e, h) in enumerate(tags):
        key, frag, info = href_act(h)
        ft = frag_target(frag) if frag else None
        if ft is None:
            continue
        d, comma = ft
        if comma and TAG_COMMA_HOOK is not None:
            comma = TAG_COMMA_HOOK(t, s, e, comma)
        hit = [c for c in out if c["item"][0] < e and s < c["item"][1] and c["d"] == d]
        if not cite._tag_names(t[s:e], d):
            continue  # Normattiva tagged the wrong words
        if hit:
            for c in hit:
                c.setdefault("links", set()).add(info.split("#")[0] if key == OUTSIDE else key)
                if h.startswith("=") and c["key"] == key:
                    if key != UNRES:  # the link said another act: it confirms nothing, and its comma holds if its words say it
                        if c["how"][0] != "tag+text":
                            c["how"] = ("words>tag", f"{c['how'][0]} vs {info}")
                        c["comma"] = c["comma"] or (comma_of(t[s:e]) if comma else None)
                elif c["key"] == key:
                    c["how"] = c["how"] if c["how"][0] == "tag+text" else ("tag+text", c["how"][0])
                    c["comma"] = c["comma"] or comma
                elif c["how"][0] in ("bare",) and c["key"] == SELF:
                    if key != ctx.key:
                        # a bare number the link gives to another act: the link stands only if the
                        # act itself lacks the article
                        if own_has(ctx, d):
                            c["key"], c["how"] = UNRES, ("tag-conflict", info)
                        else:
                            c["key"], c["how"] = key, ("tag", info)
                            c["comma"] = c["comma"] or comma
                elif c["key"] == UNRES and c["how"][0] in ("chain", "actish", "long"):
                    c["key"], c["how"] = key, ("tag", info)
                    c["comma"] = c["comma"] or comma
                elif c["key"] == UNRES:
                    pass  # an annex, a treaty, a vague act: the link does not decide
                elif c["key"] == SELF and key == ctx.key:
                    c["how"] = ("tag+text", c["how"][0])
                elif c["how"][0] in ("text", "tag", "tag+text", "named", "name"):
                    # the words name the act right after the number; a link that runs over
                    # other words ("legge ..., n. 77, all'articolo 78") does not override them
                    c["how"] = ("words>tag", f"{c['how'][0]} vs {info}")
                else:
                    c["how"] = ("tag-conflict", f"{c['key']} vs {info}")
                    c["key"] = UNRES
            continue
        if ti in used_tags or not tag_has(t[s:e], d) or not _TAG_START.match(t, s):
            continue  # a link on words without the number ("d)", "e)") follows its neighbour, right or wrong
        # the link's own comma is trusted only if its words say it
        out.append({"key": key, "d": d, "comma": comma_of(t[s:e]) if comma else None, "how": ("tag", info),
                    "span": (s, e), "item": (s, e)})
    link_ranges(out)
    # whole-act references (no article): links and named acts not used above. Where an article took its act from a link
    # alone, whose words do not name it, a piece left over or a second copy of the link still names the act
    for pieces, s, e, h in whole:
        if used_tags.issuperset(pieces):
            continue
        key, frag, info = href_act(h)
        if frag:
            continue
        if any(c["item"][0] < e and s < c["item"][1] for c in out):
            continue
        if _CONVERTED_BY.search(t, max(0, s - 60), s):
            continue  # "decreto-legge n. 9, convertito, con modificazioni, dalla legge n. 119": the decree is meant
        out.append({"key": key, "d": None, "comma": None, "how": ("tag-act", info), "span": (s, e), "item": (s, e)})
    return each_comma(out)


def link_ranges(refs: list) -> None:
    """A range is of one act. Normattiva links its ends alone ("gli articoli da [87] a [97]"). Each end stands as its link
    says. The articles between them, and an end without a link, are read as the linked ends where these say the same, and
    are in doubt where they do not: the links give two acts, or the law itself has the article of one end (#36)."""
    ranges = {}
    for r in refs:
        ranges.setdefault(r["item"], []).append(r)  # the articles of a range stand on the same words
    for group in ranges.values():
        said = {(r["key"], *sorted(r["links"])): r["how"] for r in group if "links" in r}
        if not said:
            continue
        ((key, *acts), how), *others = said.items()
        if others or len(acts) > 1:
            key, how = UNRES, ("tag-conflict", "the links of the two ends")
        elif how[0] not in ("bare", "tag-conflict"):
            how = ("tag", how[1])  # an end linked twice is "tag+text": the words confirm neither it nor the others
        for r in group:
            if "links" not in r and (r["how"][0] == "bare" or r["key"] == UNRES and r["how"][0] in ("chain", "actish", "long")):
                r["key"], r["how"] = key, how


def whole_links(t: str, tags: list) -> list:
    """The links of a comma: [(the indexes of its pieces in tags, start, end, address)], in the order of tags.

    A source may cut one link in pieces that carry the same address ("della" and "l.r. 79/1989", the
    name of an act and the full stop after it, a name broken where a line ends), and may give a piece
    twice. Pieces with the same address that overlap, touch or have only blank space between them are
    one link, which runs from the first piece that holds a word to the last that does. Anything else
    between them keeps them apart: "legge n. 5; legge n. 5" and "decreto n. 82 (codice
    dell'amministrazione digitale)" are two links to one act. Only what stands between the pieces is
    looked at, not what they hold, so two links to one act with blank space alone between them are
    read as one: a short name next to the full one ("[legge fallimentare] [regio decreto n. 267]"),
    two links on two lines, two links that hold their own semicolon or bracket ("[legge n. 5;] [legge n. 5]")."""
    links, last = [], {}  # last: the link each address is building, [its pieces, where it ends so far]
    for ti in sorted(range(len(tags)), key=lambda i: (tags[i][0], tags[i][1])):  # a source may give them out of order
        s, e, h = tags[ti]
        link = last.get(h)
        if link is not None and not t[link[1]:s].strip():
            link[0].append(ti)
            link[1] = max(link[1], e)
        else:
            last[h] = link = [[ti], e]
            links.append(link)
    out = []
    for pieces, _ in sorted(links, key=lambda link: min(link[0])):
        worded = [ti for ti in pieces if re.search(r"\w", t[tags[ti][0]:tags[ti][1]])] or pieces
        out.append((pieces, min(tags[ti][0] for ti in worded), max(tags[ti][1] for ti in worded), tags[pieces[0]][2]))
    return out


# between the two names of an act; a link on "codice dei contratti pubblici" leaves out the rest of the 2006 code's name
_FULL_NAME = re.compile(r"(?:\s+relativi\s+a\s+lavori,\s+servizi\s+e\s+forniture)?" + _LINK.pattern, re.I)


_SAME_ITEM = re.compile(r"[^;.\d\n]{0,80}")  # what may stand between the name of a code and the act that says which one it is


def named_twice(t: str, links: list) -> list:
    """The links of whole_links, where a short name and the full one after it are one link: "[Codice dei contratti
    pubblici], di cui al [decreto legislativo 12 aprile 2006, n. 163]" names the act once (#10). The short name is
    a link with no number in its words; only "di cui al", "approvato con" and the like stand between the two, and
    both give the same act. Where they give two acts, both links stay. A link that coded_links sent to the act the words
    name is one with the link on that act, before or after it in the same item: "[Codice dei contratti pubblici]: indica
    il [decreto legislativo 18 aprile 2016, n. 50], recante il [codice dei contratti pubblici]" (#42)."""
    out = list(links)
    for link in [x for x in links if x[3].startswith("=")]:
        pieces, s, e, h = link
        full = next((x for x in out if not x[3].startswith("=") and href_act(x[3])[:2] == href_act(h)[:2]
                     and _SAME_ITEM.fullmatch(t, min(e, x[2]), max(s, x[1]))), None)
        if full:  # it stands where the act is named: what the words before the code's name say may be of another act
            out[out.index(full)] = (pieces + full[0], *full[1:])
            out.remove(link)
    for link in list(out):
        pieces, s, e, h = link
        name = not re.search(r"\d", t[s:e])
        full = next((x for x in out if name and _FULL_NAME.fullmatch(t, e, max(e, x[1]))), None)
        if full and href_act(h)[:2] == href_act(full[3])[:2] != (OUTSIDE, ""):
            out[out.index(full)] = (pieces + full[0], s, full[2], full[3])
            out.remove(link)
    return out


# A link Normattiva put on "articolo 3 della legge ..." starts with the article; one that starts
# with an act's name and runs over "e dagli articoli 85, ... 89" is cut wrong.
_TAG_START = re.compile(r"\W*(?:(?:dell|all|dall|nell)['\u2019]\s*)?(?:art|comm|\d)", re.I)


def tag_has(text: str, d) -> bool:
    for n in cite._ONE.finditer(text):
        try:
            if tuple(parse_desig(n.group(0))) == tuple(d):
                return True
        except ValueError:
            pass
    return False


_LED_BY = r"(?:\b(?P<{0}>dall|dell|all|nell|sull|l)\s*['\u2019]\s*|\b(?P<{0}s>dagli|degli|agli|negli|sugli|gli)\s+)"
_LED = re.compile(_LED_BY.format("one") + r"$", re.I)
_LED_NEXT = re.compile(rf"(?:{_LED_BY.format('one')})?\b(?:articol[oi]|artt?\b)", re.I)
_POINTS = re.compile(r"\b(?:precedent|present|successiv|medesim|stess|predett|suddett|citat|sopra)", re.I)
_POINTED = re.compile(r"\b(?:precedent|present|successiv|medesim|stess|predett|suddett|citat|richiamat)[oaie]\s+\Z", re.I)


def same_words(t: str, pos: int, gap: str) -> bool:
    """Whether the article at pos and those of the gap between it and the act are told with the same preposition, "all'articolo 1, comma 4, ed
    all'articolo 5 della legge ...", and no word that points to another place ("dal precedente articolo 3")."""
    kind = lambda m: m and re.sub(r"(?:ll|gli)$", "", (m["one"] or m["ones"] or "-").lower())  # noqa: E731
    first = kind(_LED.search(t, max(0, pos - 8), pos))
    return first is not None and not _POINTS.search(gap) and all(kind(m) == first for m in _LED_NEXT.finditer(gap))


def of_the_last(ctx: Ctx, d, key: str, alike: bool = False) -> bool:
    """Whether article d, which stands before another one that an act is named after ("dall'articolo 532, comma 3, e dall'articolo 536 del
    regolamento"), is of that act too. It is where it can be of no other: the citing act is known to have no such article, and the act named has it, or its
    articles are not known. And where the two are told alike (same_words), and the act named has it."""
    own = [tuple(a["d"]) for p in ctx.act.get("parts") or () for a in p["articles"] if a.get("d")]
    a = IX["acts"].get(key)
    if not a or key == ctx.key:
        return False
    known, held = any(p[2] for p in a.parts), any(tuple(d) in p[1] for p in a.parts)
    return alike and held or (held or not known) and bool(own) and tuple(d) not in own and not own_has(ctx, d)


def own_has(ctx: Ctx, d) -> bool:
    a = IX["acts"].get(ctx.key)
    if not a:
        return False
    part = a.parts[ctx.part] if ctx.part < len(a.parts) else None
    return bool(part and d in part[1])


# "4) NUMERO ABROGATO DALLA L. COSTITUZIONALE 26 GENNAIO 2026, N. 1": what Normattiva prints for words that are gone
_STUB = re.compile(r"\b(?:COMMA|COMMI|NUMERO|LETTERA|PERIODO|ALINEA|CAPOVERSO|PUNTO|ARTICOLO)\s+(?:\S+\s+)?(?:ABROGAT|SOPPRESS)[OAIE]\b[^a-z]*")


def short_names(act: dict) -> shortnames.Names:
    """The short names that the act gives to others ("di seguito denominata legge"), and where."""
    names = shortnames.Names(act["key"])
    title = act.get("title") or ""
    if act["parts"]:
        ctx = Ctx(act, 0, {"c": []}, set())
        ctx.texts = [title]
        names.title(title, act["key"].split(":")[0], lambda t, w: act_at(t, w, [], ctx, 0),
                    lambda key: IX["acts"][key].title if key in IX["acts"] else "")
    for pi, part in enumerate(act["parts"]):
        for ai, art in enumerate(part["articles"]):
            commi = [c for c in art["c"] if not c.get("note") and not c.get("x")]
            if not any(shortnames.TRIGGER.search(c["t"]) for c in commi):
                continue
            ctx = Ctx(act, pi, art, set())
            texts = ctx.clean([c["t"] for c in commi])
            quoted, carried = quotations(texts, [c.get("n") for c in commi])
            for ci, c in enumerate(commi):
                tags = coded_links(texts[ci], c["r"], ctx)
                names.read((pi, ai, ci), texts[ci], lambda t, w: act_at(t, w, [x for x in tags if x[1] <= len(t)], ctx, ci), quoted[ci] + carried[ci])
    return names


_NAMES_ACT = re.compile(r"(?<![\w'\u2019])(?:legg[ei]|decret[oi]|regi[oa]?|testo\s+unico|[ldrt]\.\s?(?:[a-z]{1,4}\.?)?|[ldr][a-z]{1,4}\.?)(?![a-z])", re.I)


_NO_YEAR = r"(?!\s*(?:\d|/|,?\s*del(?:l['\u2019])?\s*(?:anno\s+)?\d))"
_BY_NUMBER = re.compile(rf"(?<!\w)(?P<noun>legge(?:\s+(?:regionale|provinciale))?|{_DECREE}|regio\s+decreto|d\.\s?lgs\.?|d\.\s?l\.|d\.\s?p\.\s?r\.?|r\.\s?d\.|"
                        rf"l\.\s?[rp]\.)\s*(?:n\.|n\u00b0|numero)\s*(?P<n>\d+)\b{_NO_YEAR}", re.I)


def _named_with_number(t: str, w: int, ctx: Ctx, ci: int):
    """The act that the words at t[w] name with its day or year and its number: (key, "legge:1990-08-07;241", end) or None."""
    if ACT_HOOK is not None:
        r = ACT_HOOK(t, w, ctx, ci)
        if r is not None and r[1][0] == "text":
            return r[0], r[1][1], r[2]
    m = _ACT.match(t, w)
    if m:
        aid = _from_match(m)
        return resolve_key(aid.kind, aid.date, aid.year, aid.number) or OUTSIDE, aid.key, m.end()
    r = spellings.act_at(t, w, int((ctx.act.get("date") or ctx.key.split(":")[1])[:4]), IX, resolve_key)
    return r and (r[0] or OUTSIDE, r[1], r[2])


def record_mentions(ctx: Ctx, ci: int, t: str, tags: list) -> None:
    stubs = [m.span() for m in _STUB.finditer(t)]  # the act that repealed a number of the comma is not one the comma cites
    for s, e, h in tags:
        if any(a <= s and e <= b for a, b in stubs):
            continue
        key, frag, info = href_act(h)
        # a code's name does not say "regio decreto": the 1930 code is named by its number or not at all. A name left
        # unresolved keeps the kind of its link, and "medesimo decreto legislativo" after it stays unresolved
        kind = info if key == UNRES or not h.startswith("=") else "" if key == OLD_CPP else key
        ctx.mentions.append((ci, s, key, kind.split(":")[0] if ":" in kind else ""))
        ctx.said[ci, s] = e, (info if ";" in info else key).split(";")[-1]
    read = 0
    for m in _NAMES_ACT.finditer(t):
        if m.start() < read:
            continue
        said = _named_with_number(t, m.start(), ctx, ci)
        if said is None and ctx.names and not re.match(rf"\S+\s+{_BACK}\b", t[m.start():], re.I) and not any(a <= m.start() < b for a, b in ctx.quoted.get(ci, ())):
            name = ctx.names.at((*ctx.place, ci), t, m.start())  # "la legge", where the act calls one so
            said = name and (name[0], name[0], name[2])
        if said is None or any(a <= m.start() and said[2] <= b for a, b in stubs):
            continue
        key, name, read = said
        ctx.mentions.append((ci, m.start(), key, name.split(":")[0]))
        ctx.said[ci, m.start()] = read, name.split(";")[-1]
    ctx.mentions.sort(key=lambda x: (x[0], x[1]))
    for m in _BY_NUMBER.finditer(t):  # "della citata legge n. 132": the act of that number, named there again
        key = anaphora(ctx, ci, m.start(), m["noun"], m["n"])
        if key != UNRES:
            ctx.mentions.append((ci, m.start(), key, kind_of_noun(m["noun"])[0] if key == OUTSIDE else key.split(":")[0]))
            ctx.said[ci, m.start()] = m.end(), m["n"]
    ctx.mentions.sort(key=lambda x: (x[0], x[1]))


# --- checking --------------------------------------------------------------------------------

_CONVERTED_BY = re.compile(r"\bconvertit[oai],?\s*(?:con\s+modificazioni,?\s*|senza\s+modificazioni,?\s*)?"
                           r"(?:dalla|nella|con\s+la|in|dalle|nelle)\s*$", re.I)
_CONV = re.compile(r"^\s*Conversione\s+in\s+legge,?\s+(?:con\s+modificazioni,?\s+)?del\s+", re.I)


def converted(a):
    """The decree-law a conversion law converted, from its title."""
    m = _CONV.match(a.title or "")
    if not m:
        return None
    x = _ACT.match(a.title, m.end() - 4)
    if not x:
        return None
    aid = _from_match(x)
    k = resolve_key(aid.kind, aid.date, aid.year, aid.number)
    return k if k in IX["acts"] else None


def choose_part(a, d, self_part):
    """Which part of act a holds designation d: (index, how) or (None, why)."""
    parts = a.parts
    if self_part is not None:
        if d in parts[self_part][1]:
            return self_part, "self"
        if self_part > 0:
            sib = [i for i in range(1, len(parts)) if i != self_part and d in parts[i][1]]
            if len(sib) == 1:
                return sib[0], "self"  # one annex split in two parts by the source
        return None, ("unknown" if parts[self_part][3] or d in a.loose else "missing")
    body = parts[0][1] if parts else {}
    others = [i for i in range(1, len(parts)) if d in parts[i][1]]
    if d in body:
        if (others or d in a.annexed) and parts[0][2] <= 3:
            return None, "ambiguous"
        return 0, "body"
    if len(others) == 1:
        return others[0], "attachment"
    if others:
        return None, "ambiguous"
    if d in a.annexed:
        return None, "annexed"  # the original text of a repealed act has it in an annex
    if d in a.loose or any(p[3] for p in parts):
        return None, "unknown"  # an annex we could not split, or an article whose number we could not read
    if all(p[2] == 0 for p in parts[1:]) and parts[0][2] <= 3 and body and d[0] > max(x[0] for x in body):
        return None, "unknown"  # "approvato con decreto ... n. 1032": the text it approves is an annex we lack
    return None, "missing"


# "articolo 7, comma 6, del testo unico delle disposizioni ...", "articolo 2 del codice civile": from the article to the name of the text
_OF_THE_TEXT = re.compile(rf"(?:(?!\bde(?:l|llo|lla|i|gli|lle)\b|\bdell['\u2019])[^.;:]|(?<=\bart)\.|(?<=\blett)\.){{0,90}}?\bde(?:l|llo|ll['\u2019])\s*(?:{_BACK}\s+)?"
                          r"(?:testo\s+unico|t\.\s?u\.|codice|ordinamento)(?!\w)", re.I)


def named_annex(ref: dict, a):
    """The annex that the words of a reference call "testo unico", "codice" or "ordinamento": the longest text of the act, where it has the
    article and more of them than the decree that approves it. None where the words name the decree, or the act has no such text."""
    if len(a.parts) < 2 or not _OF_THE_TEXT.match(ref.get("_t") or "", ref["span"][1]):
        return None
    i = max(range(1, len(a.parts)), key=lambda i: a.parts[i][2])
    return i if a.parts[i][2] > max(9, a.parts[0][2]) and ref["d"] in a.parts[i][1] else None


GONE = ("lapsed", "repealed", "repeal-listed")  # the statuses at which check() stops: the act is not in force


_AS_FOLLOWS = re.compile(r"\b(?:testo\s+seguente|seguente\s+testo)\b", re.I)
_PRINTED = re.compile(r"^[ \t(]*art(?:icolo)?[ \t]*\.?[ \t]*(\d+)", re.I | re.M)


def prints(key: str, d) -> bool:
    """The act prints a text of its own inside one of its articles, and the article d is one of that text: "Sono convertiti
    in legge colle modificazioni risultanti dal testo seguente:", and the 43 articles of l. 1766/1927 follow. An article up
    to the last heading is of the text, with a heading of its own or not: the source leaves out the one of article 35."""
    rec = act_record(key)
    text = "\n".join(t for _, _, t in rec["texts"]) if rec else ""
    m = _AS_FOLLOWS.search(text)
    return bool(m) and d[0] <= max(map(int, _PRINTED.findall(text, m.end())), default=0)


def in_decree(key: str, ref: dict):
    """The decree-law that the conversion law key converted, where it has the article a reference names and the law does
    not: "articolo 7 della legge 19 giugno 1940, n. 762", a law of one article. Not where the decree is gone and the law,
    in force, prints the article itself: the law says it, whatever became of the decree (#56). Nor where the law is
    repealed and the decree is only listed as repealed: the repeal of the law is the surer of the two."""
    a = IX["acts"][key]
    dl = converted(a)
    if not dl or not ref["d"] or choose_part(IX["acts"][dl], ref["d"], None)[0] is None:
        return None
    gone = IX["acts"][dl].status
    if a.status in GONE:
        return dl if gone in GONE and (gone != "repeal-listed" or a.status == gone) else None
    return None if gone in GONE and prints(key, ref["d"]) else dl


def place(ref: dict, a) -> None:
    """Record in which text of act a the article a reference names stands, where check() stops at the status of
    the act (repealed, lapsed, listed as repealed) and does not judge the article: the row names the article all
    the same, and art. 5 of a repealed decree and art. 5 of the regulation annexed to it are two provisions (#14).
    Where the article is placed in no text, "unplaced" records why (#30): choose_part's "ambiguous" (more than one
    text of the act has it), "annexed" (a text annexed to the original of the act has it, which the index does not
    hold as a part), "unknown" (it may be one of a text the tools could not read or the source does not serve) or
    "missing" (no text of the act has it), or "no articles" where the tools read no article of the act. A rule that
    later leaves the reference unresolved does not take the text away: it is counted with the other times the comma
    names that article of that text."""
    if ref["d"] is not None:
        pi, why = choose_part(a, ref["d"], None) if a.parts else (None, "no articles")
        ref.update({"unplaced": why} if pi is None else {"part": pi})


def gone_note(ref: dict, a) -> str:
    """What the source says of the repeal of an act that is gone, for the article a reference names. An act may be
    emptied by several repeals, one article at a time: the note of the cited article is the one that says when it
    went (#54). The act's own note, which is the one of its first article, where place() found no text of the
    article or its note names no act; and where it says that the whole act was repealed, by an older act than the one the
    article's note names: d.P.R. 554/1999 repealed r.d. 422/1923, and d.P.R. 327/2001 its article 32 again."""
    own = a.parts[ref["part"]][1][ref["d"]][2] if a.status == "repealed" and ref.get("part") is not None else ""
    since, before = repealing_act(own)[1], repealing_act(a.note)[1]
    if since and before and before < since and a.note.lstrip("( ").startswith("PROVVEDIMENTO"):
        return a.note
    return own if since or NAMES_ACT_HOOK is not None and NAMES_ACT_HOOK(own) else a.note


_TREATY_ACT = re.compile(r"\s*(?:Ratifica|Adesione|Esecuzione|Approvazione\s+(?:ed\s+esecuzione\s+)?(?:del(?:l['\u2019])?|della|degli|dei|delle)\s*"
                         r"(?:accord[oi]|convenzion[ei]|trattat[oi]|protocoll[oi]|scamb[io]))"
                         # texts whose articles are another text's: collective agreements made binding (law
                         # 741/1959), statutes, deeds of incorporation, the Universal Postal Union's acts
                         r"|.*(?:trattamento\s+economico\s+e\s+normativo|statut[oi]|atto\s+costitutivo|atti\s+costitutivi|Unione\s+postale)", re.I)
_SANCTIONS = re.compile(r".*\b(?:regolament[oi]|direttiv[ae])\s*\(?(?:CE|CEE|UE)\)?", re.I)


def _WRONG_KIND(ctx: Ctx, how: str) -> bool:
    kind = ctx.act.get("kind") or ""
    title = ctx.act.get("title") or ""
    if re.search(r"testo\s+unico|t\.\s?u\.", how, re.I) and not re.search(r"testo\s+unico|testi\s+unici", title, re.I):
        return True  # "presente testo unico" in a law that amends one
    if re.search(r"\bcodice\b", how, re.I) and not re.search(r"\bcodic[ei]\b", title, re.I):
        return True
    if re.search(r"\blegge\b", how, re.I) and kind.startswith("decreto"):
        return True
    return bool(re.search(r"\bdecreto\b", how, re.I) and not re.search(r"regolamento|legge", how, re.I)
                and kind.startswith("legge"))


def judge_ranges(refs: list, t: str) -> None:
    """"articoli da 3 a 20": while one article of the range is in force the citation holds, though others are gone."""
    ranges = {}
    for r in refs:
        if cite._is_range(t, r["item"][0]):
            ranges.setdefault((r["item"], r.get("target")), []).append(r)
    for group in ranges.values():
        if not all(g["_res"] in FAULTS for g in group) or range_holds(group):
            for g in group:
                if g["_res"] in FAULTS:
                    g["_res"], g["_detail"] = "ok-range", "within a range"


def range_holds(refs: list) -> bool:
    """Whether an article that a range spans and its words do not name is in force: 9-bis in "articoli da 8 a 10". The
    refs are the articles it names, all of them faults."""
    if any(r["_res"] not in ("article-repealed", "article-missing") for r in refs):
        return False  # the act is gone, or lapsed, and its articles with it
    low, high = min(r["d"] for r in refs), max(r["d"] for r in refs)
    pi = next((r["part"] for r in refs if r.get("part") is not None), 0)
    return any(low < d < high and not x[0] for d, x in IX["acts"][refs[0]["target"]].parts[pi][1].items())


def check(ref: dict, ctx: Ctx) -> tuple:
    """(result, detail): ok, or a fault category, or why it was not checked."""
    key = ref["key"]
    if key in (UNRES, OUTSIDE, None):
        return ("unresolved" if key == UNRES else "outside"), ""
    self_part = None
    if key == SELF:
        key = ctx.key
        self_part = ctx.part
        how = ref["how"][1] if ref["how"][0] == "named" else ""
        if how and re.search(r"legge|decreto|d\.\s?lgs|d\.\s?l\.|d\.\s?p\.\s?r", how, re.I):
            # "presente decreto" from an attachment: the decree's own articles, unless the attachment
            # is the text the decree approves (a testo unico) and only it has the number
            a0 = IX["acts"].get(key)
            if a0 and a0.parts and (ref["d"] is None or ref["d"] in a0.parts[0][1] or ref["d"] not in a0.parts[self_part][1]):
                self_part = 0
        if how and _WRONG_KIND(ctx, how):
            return "unresolved", "quoted text"  # "presente legge" in a decree: words of the law it amends
    ref["target"] = key
    a = IX["acts"].get(key)
    if a is None:
        return "outside", ""
    if key != ctx.key and a.status in GONE:
        place(ref, a)
        dl = in_decree(key, ref) if ref.get("unplaced") in ("missing", "unknown") else None
        if dl:
            del ref["unplaced"]
            ref["target"], ref["via"], a = dl, key, IX["acts"][dl]  # law and decree are gone, and the article was the decree's (#56)
            place(ref, a)
        return "act-" + a.status, gone_note(ref, a)
    d = ref["d"]
    if d is None:
        return "ok-act", ""
    if key in statutes.IN_ANNEX and ref["how"][:2] == ("named", "Statuto"):
        self_part = len(a.parts) - 1  # not article 1 of the decree that approves it
    if not a.parts:
        return "unknown", "no articles"
    pi, why = choose_part(a, d, named_annex(ref, a) if self_part is None else self_part)
    if pi is None and key != ctx.key:
        dl = converted(a) if why == "missing" else in_decree(key, ref) if why == "unknown" else None
        if dl:
            # "articolo 3 della legge 15 luglio 1994, n. 444": the article of the decree-law it converted
            ref["target"], ref["via"] = dl, key
            key, a = dl, IX["acts"][dl]
            if a.status in GONE:
                place(ref, a)
                return "act-" + a.status, gone_note(ref, a)
            pi, why = choose_part(a, d, None)
    if pi is None:
        if why == "ambiguous":
            return "unresolved", "part"
        if why == "unknown":
            return "unknown", "annex or unreadable article"
        if ref["how"][0] == "bare" and elliptical(ctx, d):
            return "unresolved", "elliptical"
        if ref["how"][0] == "bare" and d[2] and not any(x[2] for p in a.parts for x in p[1]):
            return "unresolved", "treaty numbering"  # "articolo 11.3)": a convention's paragraph
        if ref["how"][0] in ("bare", "named") and _INLINE_ART.search(ref.get("_t") or ""):
            return "unresolved", "quoted text"  # the comma carries another text's articles ("Art. 5-ter. - 1. ...")
        if re.search(r"capoverso\s*(?:\S+\s*)?$", (ref.get("_t") or "")[max(0, ref["item"][0] - 40):ref["item"][0]], re.I):
            return "unresolved", "quoted text"
        if ref["how"][0] == "tag":
            return "unresolved", "link only"
        if key == ctx.key and _TREATY_ACT.match(ctx.act.get("title") or ""):
            return "unresolved", "treaty text"  # a ratification act: the numbers are the treaty's
        if ref["how"][0] == "bare" and _SANCTIONS.match(ctx.act.get("title") or ""):
            return "unresolved", "elliptical"  # a decree that implements an EU act may cite its articles bare  # Normattiva's link alone, the words not read: links run over neighbours
        if ref["how"][0] == "bare" and other_act_before(ctx, ref):
            return "unresolved", "elliptical"  # "il regolamento (CEE) n. 2568/91, che, all'articolo 7-bis, prevede"
        if ref["how"][0] in ("bare", "named") and key == ctx.key:
            nums = [x[0] for x in a.parts[pi_self(ctx, a)][1]] if a.parts else []
            if nums and d[0] > max(nums) + 3:
                # another act is meant, or the words of the act this one amends ("articolo 56 della
                # presente legge" in the text a law inserts into another)
                return "unresolved", "beyond the last article"
        why = missing_veto(ref, ctx, key, d)
        if why:
            return "unresolved", why
        ref["unplaced"] = "missing"
        return "article-missing", ""
    ref["part"] = pi
    rep, commi, note, cnotes = a.parts[pi][1][d]
    if rep:
        if ref["how"][0] == "bare" and other_act_before(ctx, ref):
            return "unresolved", "elliptical"  # "art. 9 delle norme approvate con regio decreto-legge ..."
        if ref["how"][0] == "bare":
            why = bare_elsewhere(ref.get("_t") or "", ref["span"][0], ref["span"][1], d)
            if why:
                return "unresolved", why  # "art. 63 del R. decreto 8 maggio 1924, numero 843": that decree's
        return "article-repealed", cnotes.get(ref.get("comma"), note)  # its commi may have ended by several acts
    c, to = ref.get("comma"), ref.get("comma_to")
    if to and any(c <= x <= to and not gone for x, gone in commi.items()) and commi.get(c, True):
        return "ok-range", "within a range"  # "commi da 1 a 5": the first is gone, and some of the others hold
    if c and commi:
        if c not in commi:
            dl = converted(a) if key != ctx.key and not ref.get("via") else None
            if dl and IX["acts"].get(dl) and IX["acts"][dl].status == "live":
                # "articolo 1, comma 7, della legge n. 236 del 1993": the decree-law it converted
                ref["target"], ref["via"] = dl, key
                del ref["part"]  # the text the article has in the law is not the one it has in the decree
                there = {**ref, "key": dl}
                found = check(there, ctx)
                ref.update({k: there[k] for k in ("part", "unplaced") if k in there})
                return found
            if ref["how"][0] == "bare" and other_act_before(ctx, ref):
                return "unresolved", "elliptical"  # "articolo 6, comma 8-bis dell'allegato I.7"
            if trusted(commi):
                if not gapless(commi):
                    return "unresolved", "comma numbering gap"  # a comma lost in the source may be the one cited
                if ref["how"][0] == "bare":
                    why = bare_elsewhere(ref.get("_t") or "", ref["span"][0], ref["span"][1], d)
                    if why:
                        return "unresolved", why  # "articolo 48, comma 2, del primo quadriennio normativo"
                return "comma-missing", ""
            return "ok", ""
        if commi[c]:
            if not trusted(commi):
                return "ok", ""  # two live commi with one number: which one is cited is not known
            if ref["how"][0] == "bare" and other_act_before(ctx, ref):
                return "unresolved", "elliptical"
            if ref["how"][0] == "bare" and bare_elsewhere(ref.get("_t") or "", ref["span"][0], ref["span"][1], d):
                return "unresolved", "another text"
            return "comma-repealed", cnotes.get(c, "")
    return "ok", ""


# A missing article is the weakest kind of finding: the number may belong to another text the
# words do not name. These are left unresolved (each was seen in a read sample).
#
# One number or qualifier of a list, with what parts it from the one before. A number takes the word after it ("12 bis",
# "1 comma") unless that word begins what comes next ("3 e 4", "88 comma 3", "5 del decreto").
# A comma takes the word after a dash: "comma 12 - Gestione delle dighe" is a line of a table, with the comma's title.
_LAT = r"(?:" + "|".join(sorted(LATIN, key=len, reverse=True)) + r")\b"
_DEL = r"(?:della|dello|delle|degli|dei|del|dell['\u2019])"
_ORDS = r"(?:primo|secondo|terzo|quarto|quinto|ultimo)\s+comma"
_NEXT = rf"comm[ai]\s+(?!{_DEL}\b)\w|letter[ae]\s+\w+\)|(?:n\.\s*|numer[oi]\s+)\d|{_ORDS}"
_LISTED = (rf"[\s,;]*(?:(?:e|ed)\s*)?(?:\d+(?:[\s\-]*(?!(?:e|ed|{_DEL})\b|{_NEXT})[a-z]+)?\b\)?|"
           rf"comm[ai]\s+[\w\-]+(?:[\s\-]*{_LAT}|\s+-\s+(?!{_DEL}\b)[a-z]+)?\)?|letter[ae]\s+\w+\)")
_LISTED_PERIOD = re.compile(_LISTED + ")", re.I)
_LISTED_GEN = re.compile(_LISTED + rf"|(?:n\.\s*|numer[oi]\s+)\d+(?:[\s\-]*{_LAT})?\)?|{_ORDS})", re.I)
_GEN_AFTER = re.compile(rf"[\s,;]*{_DEL}(?:\s+|(?<=['\u2019]))(\w+)", re.I)
_OWN = re.compile(r"present|stess|medesim|suddett|predett|citat|richiamat|art|comm|lett|par|capo|titolo|sezion|allegat|tabell", re.I)
_HEADING = re.compile(r"\.?\s+(?:\(|[A-Z][a-z'\u2019])")  # "Art. 2 Il dott. ing. ...": a heading the source left in a comma
_NEW_ART = re.compile(r"\b(?:il|i|del|dei)\s+seguent[ei]\s*:?\s*[\"«\u201c]?\s*$", re.I)  # "e' introdotto il seguente art. 12-bis"
_SHOWN = re.compile(r"[\s,]*(?:e['\u2019]|è|sono|risulta|recita)\s+(?:il|i|come)\s+segu", re.I)  # "Il testo dell'art. 72 e' il seguente"
_AMENDED = re.compile(r"\s*,?\s*(?:come|cos[iì]['\u2019]?)\s+(?:modificat|sostituit|introdott|inserit|aggiunt|integrat)", re.I)
_INTRODUCED = re.compile(r"[^.;:]{0,90}?,\s*(?:come\s+)?(?:introdott|inserit|aggiunt)[oaie]\s+(?:da|dal|dalla|dall['\u2019]|dai|dagli|con)\b", re.I)
_SAME_ART = re.compile(r"\b(?:stess|medesim|predett|citat|suddett|richiamat)[oi]\s*$", re.I)  # "dello stesso articolo 15"


_PERIOD_AFTER = re.compile(r"[\s,;]*(?:(?:del|dello)\s+)?"
                           r"(?:primo|secondo|terzo|quarto|precedente)\s+(?:quadriennio|biennio|triennio)\b", re.I)


_AND_END = re.compile(r"[\s,;]*\b(?:e|ed|o|nonch[eé]['\u2019]?)\s*$", re.I)  # "comma 6 e dell'ammontare": of something else


def after_list(t: str, e: int, listed, after):
    """after, matched in t where the numbers and the qualifiers that follow e end, or None. They are read one by one
    and never again another way: as one pattern, each article of "articoli 83, comma 6; 88, comma 3; ..." doubled
    the time. They end too where the list of the citation itself does ("8, primo comma, 10, primo e secondo comma,
    11 e 12 del R. decreto"), if no other "articolo" comes before (#27)."""
    window = cite._window(t, e)
    gap = _AND_END.sub("", window[:qualifiers_end(window)])
    ends = [e] if re.search(r"\bart", gap, re.I) else [e, e + len(gap)]
    i = e
    while m := listed.match(t, i):
        i = m.end()
        ends.append(i)
    return next((g for i in sorted(set(ends), reverse=True) if (g := after.match(t, i))), None)


def bare_elsewhere(t: str, s0: int, e0: int, d) -> str:
    """Why a bare number is another text's: "art. 49 delle vigenti istruzioni", "articoli 9; 11;
    16, del decreto", or "all'articolo 2, comma 22, della legge ..., a norma dell'articolo 2,
    comma 12" (the same article of the act just named)."""
    g = after_list(t, e0, _LISTED_GEN, _GEN_AFTER)
    if g and not _OWN.match(g.group(1)):
        return "another text"
    if after_list(t, e0, _LISTED_PERIOD, _PERIOD_AFTER):
        return "another text"  # "articolo 6, comma 3, secondo quadriennio normativo": the earlier contract
    sent = max(t.rfind(".", 0, s0), t.rfind(";", 0, s0), t.rfind("\n", 0, s0)) + 1
    for m in re.finditer(rf"\bart(?:icol[oi]|t?\.)\s*{d[0]}\b", t[sent:s0], re.I):
        g = after_list(t, sent + m.end(), _LISTED_GEN, _GEN_AFTER)
        if g and not _OWN.match(g.group(1)):
            return "elliptical"
    return ""


def missing_veto(ref: dict, ctx: Ctx, key: str, d) -> str:
    """Why an article-missing reference is not reported, or ""."""
    t = ref.get("_t") or ""
    s0, e0 = ref["span"]
    hk, hv = ref["how"][0], str(ref["how"][1])
    if hk == "lead-in":
        return "lead-in list"  # "a) l'articolo 19, come modificato dall'articolo 1": the amended act's articles
    if hk == "anaphora" and " n. " not in hv:
        return "anaphora"  # "della citata legge di contabilita'": the nearest law is not always the one meant
    if hk in ("words>tag", "tag-conflict"):
        return "words and link disagree"
    if d[3] or re.match(r"\s*/\s*\d", t[e0:e0 + 4]):
        return "garbled number"  # "articolo 4428/11/031"
    if d[2] and any(x[:2] == d[:2] and not x[2] for _, arts, *_ in IX["acts"][key].parts for x in arts):
        return "point of the article"  # "art. 7.2 del decreto ... n. 236", whose article 7 has points 7.1 and 7.2
    if _SAME_ART.search(t, max(0, s0 - 20), s0):
        return "same article"
    if _NEW_ART.search(t, max(0, s0 - 40), s0) or _SHOWN.match(t, e0):
        return "quoted text"
    if _INTRODUCED.match(t, e0):
        # "all'articolo 146-bis del codice della navigazione, introdotto dall'articolo 21 della presente
        # legge": an article another provision adds, which the consolidated text may not show yet
        return "inserted by an amendment"
    if hk == "bare":
        why = bare_elsewhere(t, s0, e0, d)
        if why:
            return why
        if t[s0:s0 + 3] in ("Art", "ART") and (s0 == 0 or t[max(0, s0 - 2):s0].strip() in ("", ".", ":", ";")) and _HEADING.match(t, e0):
            return "heading"
        if _AMENDED.match(t, e0):
            return "amended act"  # "l'articolo 30, come sostituito dall'articolo 1"
    if mentioned_elsewhere(key, d, ctx, ref):
        # the cited act's own text names this article: an article it inserts into (or reads in)
        # another act ("articolo 3-bis del decreto-legge n. 351": the 3-bis it added to law 285/1977)
        return "named in the cited act"
    if not closed(key):
        return "text may be incomplete"  # no closing formula: the source may lack articles
    return ""


_TEXTS = {}


def act_record(key: str):
    """The parsed act (the record tools/state/parse.py wrote), read again from its window; cached."""
    if key in _TEXTS:
        return _TEXTS[key]
    win = IX.get("src", {}).get(key)
    out = None
    if win:
        needles = ('"key":"%s"' % key, '"key": "%s"' % key)
        with gzip.open(os.path.join(MODEL, "V", win + ".jsonl.gz"), "rt", encoding="utf-8") as f:
            for line in f:
                if needles[0] in line or needles[1] in line:
                    a = json.loads(line)
                    if a.get("key") == key:
                        out = {"file": a.get("file"), "win": win,
                               "texts": [(art.get("e"), c.get("e"), c.get("t") or "")
                                         for p in a["parts"] for art in p["articles"] for c in art["c"]]}
                        break
    _TEXTS[key] = out
    return out


def desig_rx(d) -> re.Pattern:
    lat = {v: k for k, v in LATIN.items()}.get(d[1]) if d[1] else None
    alts = "|".join(sorted(LATIN, key=len, reverse=True))
    if lat:
        return re.compile(rf"(?<![\w/]){d[0]}(?:[\s\-]*|\s*/\s*){lat}\b", re.I)  # "3-bis", "3 bis", "3/bis"
    return re.compile(rf"\bart(?:icol[oi]|t?\.)\s*{d[0]}\b(?![\s\-]*(?:{alts})\b)(?!\s*/)", re.I)


def mentioned_elsewhere(key: str, d, ctx: Ctx, ref: dict) -> bool:
    rec = act_record(key)
    if not rec:
        return False
    rx = desig_rx(d)
    here = (ctx.art.get("e"), ref.get("_ce")) if key == ctx.key else None
    return any(rx.search(t) for ae, ce, t in rec["texts"] if (ae, ce) != here)


_CLOSING = re.compile(r"<(?:\w+:)?conclusions\b|munit[oa]\s+del\s+sigillo|\bDato\s+a\s+\w+", re.I)


def closed(key: str) -> bool:
    """The act's source ends with its closing formula ("munito del sigillo dello Stato", "Dato a
    Roma"): what comes before it is the whole text."""
    rec = act_record(key)
    if not rec or not rec.get("file"):
        return True  # nothing to judge by
    if "closed" not in rec:
        import zipfile
        raw = os.path.join(ROOT, "data", "raw", "state", "V", rec["win"] + ".zip")
        try:
            with zipfile.ZipFile(raw) as z:
                x = z.read(rec["file"]).decode("utf-8", "replace")
            rec["closed"] = bool(_CLOSING.search(x))
        except (OSError, KeyError, zipfile.BadZipFile):
            rec["closed"] = True
    return rec["closed"]


def gapless(commi) -> bool:
    """The article's commi are numbered 1, 2, ... n with no number skipped, and each
    number's bis, ter, ... follow one another: nothing can have been lost between
    them. Normattiva keeps a repealed comma as a stub, so a gap is a comma missing
    from the source (or from our reading of it), not one the law removed. The commi
    01, 02, ... an amendment put before one of these, (0, 1), (0, 2), ..., are not
    part of that count, but each has its place: 01 comes first, 02 after 01 or before
    comma 2. A 02 with neither may be how the source prints comma 2 ("1.", "02.")."""
    if any(not n and m != 1 and (m, 1) not in commi and (0, m - 1) not in commi for n, m in commi):
        return False
    nums = sorted({k[0] for k in commi if k[0]})
    if nums != list(range(1, len(nums) + 1)):
        return False
    for n in nums:
        ranks = sorted({k[1] for k in commi if k[0] == n})
        if ranks != list(range(1, len(ranks) + 1)):
            return False
    return True


FAULTS = {"act-lapsed", "act-repealed", "article-missing", "article-repealed", "comma-missing", "comma-repealed"}
PROBABLE = {"act-repeal-listed"}  # reported apart: the evidence is weaker


_MONTH_COMMA = re.compile(r"\b(gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|"
                          r"dicembre),\s*(\d{4})\b", re.I)


def note_text(note: str) -> str:
    """A stub note with its typing slips undone: "DAL D.LGS. 12 MAGGIO, 1995, N. 199"."""
    return _MONTH_COMMA.sub(r"\1 \2", note or "")


_BY = re.compile(r"\b(?:DAL|DALLA|DALL['\u2019]|DAGLI|DALLO|DA\s+L(?=\s))\s*", re.I)  # "ABROGATO DA L D.L. 25 GIUGNO 2008, N. 112"
_MONTH_NO = {m: i + 1 for i, m in enumerate(
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}
_DATE_N = re.compile(r"(\d{1,2})[°º]?\s+(%s)\s+(\d{4})\s*,?\s*n\.\s*(\d+)" % "|".join(_MONTH_NO), re.I)
_CONFIRMED = re.compile(r"\bHA\s+(?:(?:NUOVAMENTE\s+)?(?:RI)?CO[NM]FER[NM]ATO|RIPROPOSTO)\s+(?:L['\u2019]\s*ABROGAZIONE|LA\s+SOPPRESSIONE)", re.I)
# the repealing act is the subject: "LA L. 26 FEBBRAIO 1982, N. 58 HA DISPOSTO (...) CHE IL PRESENTE ARTICOLO E' ..."
_ORDERED = re.compile(r"^\W*(?:(?:IL|LA)\s+)?(?:D\.|L\.|R\.|REGIO\s|DECRETO|LEGGE).*\bHA\s+(?:DISPOSTO|SOSTITUITO)\b", re.I | re.S)
_PUBLISHED = re.compile(r"\bPUBBLICAT[OA]\s+IN\s+ALLEGATO\s+AL(?:LA|L['\u2019])?\s+", re.I)


def _act_at(note: str, start: int, dated=True) -> tuple:
    """(key or None, date or None) of the act a stub note names just after start; dated: by its date and number too,
    where its kind is not read ("DAL D. M. 30 APRILE 1999, N. 224", "DAL DECRETO 21 DICEMBRE 2010, N. 258")."""
    a = _ACT.search(note, start)
    if a and a.start() - start < 40:
        aid = _from_match(a)
        k = resolve_key(aid.kind, aid.date, aid.year, aid.number)
        if k or aid.date:
            return k, IX["acts"][k].date if k else aid.date
    dn = _DATE_N.search(note, start) if dated else None
    if not dn or dn.start() - start > 40:
        return None, None
    date = "%s-%02d-%02d" % (dn.group(3), _MONTH_NO[dn.group(2).lower()], int(dn.group(1)))
    ks = IX["by_dn"].get((date, dn.group(4)), [])
    return (ks[0] if len(ks) == 1 else None), date


def repealing_act(note: str) -> tuple:
    """(key or None, date or None, confirmed) for the act a stub note names: "ARTICOLO ABROGATO DAL
    D.LGS. 31 LUGLIO 2020, N. 101", or "IL D.LGS. 24 MARZO 2025, N. 33 HA CONFERMATO L'ABROGAZIONE"
    (confirmed: the repeal itself may be older)."""
    note = note_text(note)
    confirmed = bool(_CONFIRMED.search(note))
    if confirmed or _ORDERED.match(note):
        return (*_act_at(note, 0), confirmed)
    m = _BY.search(note)
    return (*(_act_at(note, m.end()) if m else _act_at(note, 0, dated=False)), False)  # "ARTICOLO ABROGATO D.LGS. 5 AGOSTO ..."


def repealed_by(note: str) -> set:
    """The acts whose own text did what a stub note says: the repealing act, and the act it is an annex of
    ("IL REGIO D.L. 20 GENNAIO 1944, N. 26, PUBBLICATO IN ALLEGATO AL D.LGS. LUOGOTENENZIALE 5 OTTOBRE 1944, N. 252")."""
    m = _PUBLISHED.search(note)
    return {repealing_act(note)[0], _act_at(note, m.end())[0] if m else None} - {None}


def veto(ref: dict, t: str, res: str, detail: str) -> tuple:
    """Faults whose reading is not safe, whatever the category."""
    if ref["how"][0] == "tag":
        return "unresolved", "link only"  # Normattiva's link alone, the words not read: links run over neighbours
    if re.search(r"capoverso\s*(?:\S+\s*)?$", t[max(0, ref["item"][0] - 40):ref["item"][0]], re.I):
        return "unresolved", "quoted text"  # "articolo 6, capoverso articolo 13, comma 10": the text another article inserts
    return res, detail


def acts_named(ctx: Ctx, ref: dict) -> set:
    """The other acts that the article names up to the comma of a reference. One named only further on is not what a bare number means:
    "di cui agli articoli 2 e 3", and four commi later "della legge regionale 24 febbraio 2006, n. 1"."""
    return {k for (ci, _, k, _) in ctx.mentions if k not in (OUTSIDE, UNRES, None) and ci <= ref.get("ci", ci)} - {ctx.key}


def other_has(ctx: Ctx, ref: dict) -> bool:
    """A bare number whose article (and comma) is live in an act the same article names: the
    words may mean that act ("all'articolo 17-bis, comma 2, ovvero ... della legge n. 241")."""
    d, c = ref["d"], ref.get("comma")
    if d is None:
        return False
    for k in acts_named(ctx, ref):
        a = IX["acts"].get(k)
        if not a or a.status != "live":
            continue
        for p in a.parts:
            hit = p[1].get(d)
            if hit and not hit[0] and (c is None or c in hit[1] and not hit[1][c]):  # live article and comma
                return True
    return False


def pi_self(ctx: Ctx, a) -> int:
    return ctx.part if ctx.part < len(a.parts) else 0


_FOREIGN = re.compile(r"\b(?:regolament[oi]|direttiv[ae]|convenzion[ei]|trattat[oi]|accord[oi]|protocoll[oi]|"
                      r"decision[ei]|raccomandazion[ei]|statut[oi]|contratt[oi]|disciplinare|capitolat[oi]|CCNL|C\.C\.N\.L|"
                      r"atto\s+costitutivo|bando|bandi|biennio\s+economico|quadriennio\s+normativo)\b(?!\s+(?:di\s+cui\s+al\s+)?present)", re.I)


_INLINE_ART = re.compile(r"(?:^|[\s\"«\u201c])Art(?:icolo)?\.?\s+\d+(?:[\s\-]*[a-z]+)?\.?\s+[-\u2013]\s+(?:\(|\d|[A-Z])"
                         r"|(?:^|\s)(?-i:ART\.)\s+\d+(?:-[a-z]+)?\s+[A-Z][a-z]"
                         r"|(?:^|[\s\"«\u201c])Art\.\s+\d+(?:-[a-z]+)?\.\s+1\.\s+[A-Z]"
                         r"|(?:^|[.;:]\s+|\n\s*)Art\.\s+\d+(?:-[a-z]+)?\.\s+[A-Z]")


_ACT_LATER = re.compile(r"\b(?:d|a|da|ne)(?:el|ella|ello|ei|egli|elle|ell['\u2019]|l|lla|llo|i|gli|lle|ll['\u2019])\s*[\"«\u201c]?\s*"
                        r"(?:(?:vigente|citat[oa]|predett[oa]|medesim[oa]|richiamat[oa]|allegat[oa]|annesso|annessa)\s+)?"
                        r"(?:" + _FOREIGN.pattern + r"|regolamentazion[ei]|allegat[oi]\b|codice\b|testo\s+unico|t\.\s?u\.|legge\b|decreto\b|d\.\s?lgs|d\.\s?l\.|"
                        r"d\.\s?p\.\s?r|r\.\s?d\.|disposizioni\s+(?:di\s+attuazione|di\s+coordinamento|transitorie)|norme\s+(?:approvate|emanate)\s+con)"
                        r"(?!\s+(?:di\s+cui\s+al\s+)?present)", re.I)


_ABBR_ACT = re.compile(r"[\s.,]*(?:L|D\.?\s?L|D\.?\s?P\.?\s?R|R\.?\s?D|D\.?\s?Lgs|D\.?\s?M|R\.?\s?D\.?\s?L)\.?\s*n\.\s*\d+\s*/\s*\d{2,4}")


_BESIDE = re.compile(r"\b(?:(precedent[ei])|seguent[ei]|successiv[oaie])\s+$", re.I)
_SOLE = re.compile(r"\s*art(?:icolo|\.)\s+unico", re.I)


def said_own(ctx: Ctx, ref: dict) -> bool:
    """"ai precedenti articoli 1 e 2", "dal successivo art. 14": the articles are those of the act that speaks, whatever
    other act the comma names. Not where the article stands on the other side of the one that speaks ("nel precedente
    articolo 3", in article 1), and not in a sole article, which has no other beside it: "la tassa fissata nel precedente
    articolo 3", in the articolo unico of r.d. 1222/1884, is article 3 of the regulation the decree changes."""
    if _SOLE.match(ctx.art.get("n") or ""):
        return False
    m, here = _BESIDE.search(ref.get("_t") or "", 0, ref["span"][0]), tuple(ctx.art.get("d") or ())
    return bool(m) and (not here or not ref["d"] or ref["d"] == here or bool(m.group(1)) == (ref["d"] < here))


def other_act_before(ctx: Ctx, ref: dict) -> bool:
    """Another act is named in the same comma before a bare number: the number may be its own."""
    ci, at = ref.get("ci"), ref["item"][0]
    if ci is None:
        return False
    if said_own(ctx, ref):
        return False
    t = ref.get("_t") or ""
    end = ref["span"][1]
    if _ABBR_ACT.match(t, end):
        return True  # a testo unico's source line: "Art. 10. L. n. 619/1952 e art. 4, L. n. 126/1967."
    stop = re.search(r"[;:]|\.\s+[A-Z]|\n\s*[a-z0-9]{1,2}\)", t[end:])
    hi = end + (stop.start() if stop else len(t) - end)  # the rest of the sentence or list item
    if any(c == ci and (pos < at or end <= pos < hi) and k != ctx.key for (c, pos, k, _) in ctx.mentions):
        return True
    if _FOREIGN.search(t, 0, at):
        return True
    lo = max((m.end() for m in re.finditer(r"[;:]|\.\s+[A-Z]", t[:at])), default=0)
    if re.search(r"\bcodice\s+di\s+commercio\b", t[lo:at], re.I):
        return True  # the code of 1882, which has no registry entry: "prescrizioni del Codice di commercio, ... dagli articoli 146"
    if re.search(r"\b(?:legge|decreto|d\.\s?m\.|regolamento|circolare)\b[^;:]{0,40}?\d{1,2}[°º]?\s+(?:gennaio|febbraio|marzo|aprile|"
                 r"maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)\s+\d{4}", t[lo:at], re.I):
        return True  # "del decreto ministeriale 21 marzo 1973 ..., ed in particolare gli articoli 6 e 7"
    return bool(_ACT_LATER.search(t, end, hi))


def elliptical(ctx: Ctx, d) -> bool:
    """A bare number the act lacks, which an act named in the article or in the title has:
    "Ai sensi dell'articolo 180, comma 1" in a regulation issued under a code."""
    keys = {k for (_, _, k, _) in ctx.mentions if k not in (OUTSIDE, UNRES, None)}
    for m in _ACT.finditer(ctx.act.get("title") or ""):
        aid = _from_match(m)
        k = resolve_key(aid.kind, aid.date, aid.year, aid.number)
        if k:
            keys.add(k)
    for k in keys - {ctx.key}:
        a = IX["acts"].get(k)
        if a and any(d in p[1] for p in a.parts):
            return True
    return False


_NOVELLA2 = re.compile(
    r"\b(?:sono|e['\u2019]|è)\s+(?:rispettivamente\s+)?(?:sostituit|inserit|aggiunt|soppress|modificat|istituit)[aeio]\s+(?:il|la|i|le|gli)\s+seguent[ei]\b"
    r"|\b(?:sono|e['\u2019]|è)\s+(?:rispettivamente\s+)?(?:sostituit|inserit|aggiunt|soppress|modificat|rinumerat)[aeio]\b"
    r"|\b(?:le\s+parole|la\s+parola|le\s+espressioni|il\s+periodo|i\s+periodi)\s*:?\s*[«\"\u201c].{0,400}?[»\"\u201d]\s*(?:sono|e['\u2019]|è)\s+"
    r"(?:sostituit|soppress)|\bdopo\s+(?:il|la|l['\u2019])\s*(?:comma|articolo|lettera|periodo|parola|numero)\b.{0,80}?\b(?:e['\u2019]|è|sono)\s+(?:inserit|aggiunt)"
    # "Al regolamento ... n. 443, sono apportate le modifiche di cui agli articoli seguenti"
    r"|\bsono\s+apportat[ei]\s+le\s+(?:modific(?:he|azioni)|integrazioni)\s+(?:ed?\s+(?:le\s+)?integrazioni\s+)?(?:correttive\s+)?"
    r"(?:di\s+[cq]ui|indicate|previste)\b",
    re.I | re.S)


_RECITAL = re.compile(r"[ \t]*(?:[-\u2013\u2022][ \t]*)?(?:Vist[oaie]|Vedut[oaie]|Considerat[oaie]|Sentit[oaie]|Udit[oaie]|Ritenut[oaie]|Acquisit[oaie]|"
                      r"Preso\s+atto|Su(?:lla)?\s+proposta|Rilevat[oaie]|Atteso|Tenuto\s+conto)\b")
_DATE_OF = re.compile(r"(?:entrata\s+in\s+vigore|pubblicazione(?:\s+nella\s+Gazzetta\s+Ufficiale)?|emanazione|adozione)"
                      r"\s+(?:del(?:la|lo|l['\u2019])?|dei|degli)\s*$", re.I)


# A testo unico prints the source of each provision on a line of its own, under the rubric or as a note at the foot of the
# article: "Art. 14, L. n. 619/1952", "(2) Idem, c. 3°", "Art. 20, c. 2, D.L. n. 19/84, conv. con mod. L.n. 80/1984; Norma di
# coordinamento 1. Le regioni ...". The line ends where other words begin. The older ones give the date in full: "Articoli 47
# e 49 R. decreto 25 giugno 1926, n. 1149; art. 12 R. decreto 28 giugno 1933, n. 704." Such a line is one only when it is a
# source from end to end, and is neither one row of a list nor the rest of a sentence.
_TESTO_UNICO = re.compile(r"\s*(?:approvazione\s+del\s+|(?:(?:col|con\s+il)\s+quale|che)\s+(?:(?:e['\u2019]|\u00e8|viene)\s+)?approva(?:to)?\s+"
                          r"(?:e\s+contiene\s+)?(?:il\s+|l['\u2019]\s*annesso\s+))?testo\s+unico\b", re.I)
_SOURCE_HEAD = re.compile(r"^[ \t]*\(?(?:\(?\d+\)[ \t]*)?(?=Artt?\.|Articol[oi]\b|Idem\b|L\.\s?n|D\.\s?[LP]|R\.\s?D)", re.M | re.I)
_SOURCE_WORD = re.compile(
    r"(?:(?:artt?|articol[oi]|idem|comm[ai]|c|cc|co|cpv|lett|letter[ae]|nn?|numero|u|ult|ultimo|unico|penultimo|alinea|tab|tabell[ae]|all|allegato"
    r"|l|d|p|r|s|lgs|lgt|leg|vo|cps|dl|dlgs|dpr|legge|decreto|legislativo|t|conv|convertit[oa]|conversione|con|modif|modific|mod|modificazioni|modificat[oa]"
    r"|sostituit[oa]|ratificat[oa]|come|che|risulta|modifica|sostituisce|e|ed|di|in|da|dal|dalla|dell|della|dello|del|dall|nell|norm[ae]\s+di\s+coordinamento|ord|sent|cost"
    r"|bis|ter|quater|quinquies|sexies|septies|octies|novies|decies|undecies|duodecies|terdecies|quaterdecies|mexies|quarter"  # the last two are misprints
    rf"|{_MONTHS}|[a-z])\b|\d+[°ºªo]?|[\s.,;:()°ºª'\u2019/*\-\u2013])", re.I)
_SOURCE_LINE = re.compile(r"^[ \t]*\(?(?=Artt?\.|Articol[oi]\b|Idem\b|L\.|Legge\b|D\.|Decreto\b|R\.|Regio\b)[^\n]*", re.M | re.I)
_SOURCE_LINE_WORD = re.compile(
    _SOURCE_WORD.pattern + r"|(?:luogoten(?:en)?ziale|capo\s+provvisorio\s+dello\s+stato|ministeriale|regio|reale|nella|convertilo|testo\s+unico|libro|titolo|capo|parte|disposizioni\s+preliminari|sub"
    r"|norme\s+approvate|codice\s+(?:della\s+navigazione|di\s+commercio|civile)|presidente\s+della\s+repubblica"
    r"|(?:prim|second|terz|quart|quint|sest|settim|ottav|non|decim|(?:terz|pen)?ultim)[oaie]|due|tre|quattro|cinque|meno|line[ae]|capovers[oi]|i{1,3}|iv|vi{0,3})\b"
    r"|\[\d+\]|\(\.\.\.\)", re.I)
_RUBRIC_AFTER = re.compile(r"\.\s*(\()[^()]*$")  # "Art. 5 R. decreto 18 aprile 1915, n. 572. (Notifica al delegato)."
_SOURCE_DATE = re.compile(rf"\d[°ºª]?\s+(?:{_MONTHS}),?\s+\d{{4}}\b", re.I)
_GOES_ON = re.compile(r"(?:[;:,'\u2019]|\b(?:d[aei]|(?:d[ae]|ne|a|su)(?:l|llo|lla|i|gli|lle)|con|col|a|e|ed|o|in|per|artt?\.?|n\.))\s*$", re.I)
_SOURCE_GLOSS = re.compile(r"^[ \t]*\(\*+\)[ \t]*Il\s+riferimento\s+al\b[^\n]*\briguarda\b[^\n]*", re.M)


def source_lines(t: str) -> list:
    """The lines of a testo unico that give the source of its provisions, and those that say what such a line means."""
    out, end = [m.span() for m in _SOURCE_GLOSS.finditer(t)], 0
    for m in _SOURCE_HEAD.finditer(t):
        if m.start() < end:
            continue
        end = m.end()
        while w := _SOURCE_WORD.match(t, end):
            end = w.end()
        if re.search(r"\d\s*/\s*\d\d", t[m.start():end]):
            out.append((m.start(), end))
    for m in _SOURCE_LINE.finditer(t):
        end = m.start()
        while end < m.end() and (w := _SOURCE_LINE_WORD.match(t, end, m.end())):
            end = w.end()
        rubric = _RUBRIC_AFTER.search(t, m.start(), end)
        if end < m.end() and not rubric or _GOES_ON.search(t, max(0, m.start() - 40), m.start()):
            continue  # other words in the line, or a line that carries on the one before it
        if re.search(r"[;:,]\s*$", t[m.start():end]) and t[:m.start()].strip():
            continue  # one row of a list
        end = rubric.start(1) if rubric else end
        if _SOURCE_DATE.search(t, m.start(), end) or not t[:m.start()].strip() and re.search(r"\btesto\s+unico\b", t[m.start():end], re.I):
            out.append((m.start(), end))
    return out


def historical(ref: dict, t: str, spans: dict, ctx: Ctx):
    at = ref["item"][0]
    if "repealing comma" not in spans:
        # one comma at a time: a formula anywhere in it makes the whole comma amending or repealing
        spans.update({"repealing comma": [(0, len(t))] if repeals(t) else [],
                      "redirect clause": cite.redirect_spans(t),
                      "amending comma": [(0, len(t))] if cite._NOVELLA.search(t) or _NOVELLA2.search(t) else [],
                      "quoted text": spans.pop("quoted text", []),
                      "source note": [(a, b) for a, b in cite.note_spans(t)
                                      if cite._NOTE_HEAD.match(t, t.index("(", a) + 1)]
                                     + (source_lines(t) if _TESTO_UNICO.match(ctx.act.get("title") or "") else [])})
    why = next((w for w, sp in spans.items() if any(a <= at < b for a, b in sp)), None)
    if why:
        return why
    if ref.get("target") in ctx.mod_dests:
        return "amending article"
    if ref.get("_res") in ("act-repealed", "article-repealed", "comma-repealed", "act-lapsed") and ctx.key in repealed_by(ref.get("_detail") or ""):
        return "the act that repealed it"  # transitional rules of the repealing act name what it repealed
    s0 = min(at, ref["span"][0])
    if _AMENDER.search(t, max(0, s0 - 50), s0) or _AMENDER_LIST.search(t, max(0, s0 - 800), s0):
        return "amending article"  # "aggiunto dall'articolo 1 del decreto-legge n. 312": who amended, not a rule
    if cite._in_note(t, at):
        return "source note"  # "(... decreto legislativo 26 maggio 2000, n. 187, articoli 7, ... e 9, comma 6)"
    if _RECITAL.match(t, max(t.rfind("\n", 0, at), t.rfind(";", 0, at)) + 1):
        return "recital"  # "Visto il decreto ... n. 1153": the legal basis when the act was made
    colon = t.rfind(":", 0, at)
    if _SAVING.search(t, sentence_start(t, at), at) or (colon >= 0 and _SAVING.search(t, sentence_start(t, colon), colon)):
        # "Restano validi gli atti e i provvedimenti adottati ... sulla base del decreto-legge n. 3": the
        # clause that saves what a lapsed or repealed decree did (Cost. art. 77) names it on purpose; so
        # does each item of "... sulla base delle seguenti disposizioni di decreti-legge non convertiti: a) ..."
        return "saving clause"
    st = sentence_start(t, at)
    end = re.compile(r"[.;]\s+(?=[A-Z])|\n").search(t, ref["span"][1])
    if (_SAVED_SUBJECT.search(t, st, at) and _SAVING.search(t, ref["span"][1], end.start() if end else len(t))
            or _EFFECTS_SAVED_AFTER.match(t, ref["span"][1])):
        # "... dal decreto-legge n. 540, i cui effetti sono stati fatti salvi dalla legge n. 650"
        # "Gli atti e i provvedimenti adottati in applicazione del decreto-legge n. 902 restano validi"
        return "saving clause"
    if ref["d"] is None and _DATE_OF.search(t, max(0, at - 80), at):
        return "date of the act"  # "entro trenta giorni dalla data di entrata in vigore del decreto-legge n. 52": a fixed day
    lo = max(0, ref["span"][0] - 60)
    clause_end = cite._CLAUSE_END.search(t, ref["span"][1])
    hi = min(len(t), (clause_end.start() if clause_end else len(t)), ref["span"][1] + 160)
    if _CONTEXT_HIST.search(t, lo, hi):
        return "said to be repealed or old"
    return None


def around(ref: dict, t: str, res: str, hist, spans: dict, ctx: Ctx) -> str:
    """What the words around a judged reference are, "" for those of an ordinary rule. Before what historical() says come
    the words of another text the comma quotes, and, for a bare number read as the act's own: the heading of the article
    ("Art. 8. Decorsi sei mesi ..."), and another act named beside it, whose number it may be."""
    if not ref.get("target") or res == "unresolved":
        return ""
    if res == "unknown":
        hist = historical(ref, t, spans, ctx)
    at = ref["item"][0]
    if any(a <= at < b for w in ("quoted text (continued)", "quoted text") for a, b in spans.get(w, ())):
        return "quoted text"
    if ref["target"] == ctx.key and ref["how"][0] == "bare":
        if (ref["d"] and tuple(ref["d"]) == tuple(ctx.art.get("d") or ()) and not ref.get("comma")
                and re.fullmatch(r"\W*", t[:ref["span"][0]])):
            return "heading"
        if other_act_before(ctx, ref):
            return "other act named"
    return hist or ""


def clean(t: str) -> str:
    """The text with Normattiva's amendment brackets blanked and "4-sexies;4-septies" read as a
    list; same length, so tag offsets still hold."""
    t = t.replace("((", "  ").replace("))", "  ")
    t = re.sub(r";(?=\d)", ",", t)
    t = re.sub(r"(?<=\W)([a-z]{1,2}|\d{1,2}) \)", r"\1) ", t)  # "lettere da a ) a d)"
    t = re.sub(r"(\d(?:-[a-z]+)?)\.(\s+(?:del|dell['\u2019]|della|dei|degli|delle)\b)", r"\1 \2", t)  # "29-bis. dell'allegato"
    # "comma 3\u00adbis": a hidden hyphen (#27); "114–terdecies", "6 – ter": a dash
    t = re.sub(rf"(?<=\d)(\s?)[\u00ad\u2013\u2014](?=\s?(?:{cite.LATIN_RE})\b)", r"\1-", t)
    t = re.sub(r"(\d)- (bis|ter|quater|quinquies|sexies|septies|octies|novies|decies)\b", r"\1-\2 ", t)  # "15- bis"
    t = re.sub(r"(\d+-(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|decies)) (\d)(?=\s*[,;)]|\s+e\b)", r"\1.\2", t)
    # "lett.\n\na) della legge": a letter cited inline, put on a line of its own by the layout
    t = re.sub(r"(\b(?:lett|lettera|lettere|numero|numeri|n|nn|punto|punti)\.?)(\s*\n\s*)(?=(?:[a-z]{1,2}|\d{1,2})\))",
               lambda m: m.group(1) + " " * len(m.group(2)), t, flags=re.I)
    # "h)\n\n\narticolo 23;": a list item's letter on a line of its own
    return re.sub(r"((?:^|\n)[ \t]*(?:[a-z]{1,2}|\d{1,2})\))([ \t]*\n\s*)",
                  lambda m: m.group(1) + " " * len(m.group(2)), t)


_MARK = re.compile("[\"\u201c\u201d\u00ab\u00bb]")
_DITTO = re.compile(r"\"\s*[\d\".-]")  # "1) Esercito n. 21.000 2) Marina \" 3.000"
_HEAD = "(" + COMMA_NUM + ")" + _COMMA_LATIN
_OWN_HEAD = re.compile(r"\W*" + _HEAD)
# where a comma starts in a quoted text: "\"1. I materiali", "\"ART. 14. - 1. E' denominato", "\"ART. 35. (Controversie ...). 1. In tutte"
_QUOTED_HEAD = re.compile(r"(?:[\n\"\u201c\u00ab(]|[-\u2013]\s|\)[\s.\u2013-]*)\s*" + _HEAD + r"\s*\.(?=\s|[A-Z(])")
_ART_ALONE = re.compile(r".\s*Art(?:icolo|\.)\s*", re.I)


def opens(t: str, m, inside: bool) -> bool:
    """The mark m opens a quotation. Its place tells, and not its kind: a space before it and a word after it (some sources
    open with \u201d or close with \u201c). With a word on both sides, or on neither, \u201c and \u00ab open and \u201d and \u00bb
    close. A straight mark there opens after a colon ("e' cosi' sostituito: \" 14. Gli enti locali"), closes the quotation it is
    inside of ("\" Contributi in capitale ... della legge n. 183 \" L. 650.000.000") and, outside one, opens if the next mark can
    close it and it is no ditto mark."""
    i = m.start()
    before, after = t[max(0, i - 1):i], t[i + 1:i + 2]
    left = not before or before.isspace() or before in "([:\"\u201c\u00ab" or before in "'\u2019" and after.isalnum()
    right = not after or after.isspace() or after in ".,;:)"
    if left != right:
        return left
    if m[0] != '"':
        return m[0] in "\u201c\u00ab"
    if t[max(0, i - 40):i].rstrip().endswith(":"):
        return True
    if inside or _DITTO.match(t, i):
        return False
    following = _MARK.search(t, i + 1)
    return bool(following) and not opens(t, following, True)


def close_at(t: str, start: int, depth: int, nested: bool = True) -> tuple:
    """Where the outermost of the quotations open at start, depth of them, closes: (the end of its closing mark, 0), or (None,
    how many are open where t ends). Not nested, the first mark that can close one does."""
    for m in _MARK.finditer(t, start):
        if opens(t, m, True):
            depth += nested
        elif depth > 1:
            depth -= 1
        else:
            return m.end(), 0
    return None, depth


def last_head(t: str, last):
    """The number of the last comma that starts in t, a quoted text where last is the comma before."""
    for m in _QUOTED_HEAD.finditer(t):
        n = comma_place(m[1], comma_rank(m[2]))
        if last is None or next_comma(last, n):
            last = n
    return last


def quotations(texts: list, numbers: list) -> tuple:
    """The quoted words of an article, from the texts of its commi and their numbers ("1.", "2-bis.", ""): for each comma the
    spans of the quotations that open in it, and the one at its start that goes on from an earlier comma ("Gli articoli da 1 a 8
    ... sono sostituiti dai seguenti: \"Art. 1 ... 1. La Scuola ...").

    A quotation goes on to the mark that closes it, past those inside it, through the commi that can be in the quoted text. A
    comma cannot if its number does not follow the last one in the quotation or, when none is in it, if it is the next of the
    act's own. When no mark closes it before that comma, one was lost: the first that can close it in its own comma does, and
    when there is none the quotation ends where that comma starts."""
    quoted, carried = [[] for _ in texts], [[] for _ in texts]
    own = [m and comma_place(m[1], comma_rank(m[2])) for m in (_OWN_HEAD.match(n or "") for n in numbers)]
    i = pos = 0
    while i < len(texts):
        t = texts[i]
        start = next((m.start() for m in _MARK.finditer(t, pos) if opens(t, m, False)), None)
        if start is None:
            i, pos = i + 1, 0
            continue
        if _ART_ALONE.fullmatch(t, start) and i + 1 < len(texts):
            own[i + 1] = None  # "\"Art." ends the comma, and the number of the next is that of the quoted article
        end, depth = close_at(t, start + 1, 1)
        j, last = i, last_head(t[start:], None)
        while end is None and j + 1 < len(texts):
            n = own[j + 1]
            if n and (not next_comma(last, n) if last else own[i] and next_comma(own[i], n)):
                break
            j += 1
            end, depth = close_at(texts[j], 0, depth)
            last = last_head(texts[j], n or last)
        if end is None:
            end = close_at(t, start + 1, 1, nested=False)[0]
            j = i if end else j
        quoted[i].append((start, end if end and j == i else len(t)))
        for k in range(i + 1, j + 1):
            carried[k] = [(0, end if end and k == j else len(texts[k]))]
        i, pos = (j, end) if end else (j + 1, 0)
    return quoted, carried


_ART_BEFORE = re.compile(r"\bart(?:icol[oi]|t?\.)|\bcomm[ai]\b|\blett(?:era|ere|\.)", re.I)


def redirected_acts(t: str, tags: list) -> list:
    """Acts a redirect clause names as a whole: [(key, start, end)]."""
    if not cite._REDIRECT.search(t):
        return []
    out = []
    for a, b in cite.redirect_spans(t):
        found = [(m.start(), m.end(), _from_match(m)) for m in _ACT.finditer(t, a, b)]
        found = [(s, e, resolve_key(x.kind, x.date, x.year, x.number)) for s, e, x in found]
        found += [(s, e, href_act(h)[0]) for s, e, h in tags if a <= s < b and not href_act(h)[1]]
        for s, e, k in found:
            if k in (None, OUTSIDE, UNRES, SELF) or _ART_BEFORE.search(t, max(a, s - 60), s):
                continue  # "l'articolo 5 della legge n. 29": only that article is redirected
            out.append((k, s, e))
    return out


_STUB_TEXT = re.compile(r"\W*(?:Art(?:icolo)?\.?\s*\d+[\w\-]*\.?\s*)?(?:\(\(\s*)?(?:DECRETO\s+DECADUTO|DECRETO-LEGGE\s+"
                        r"(?:DECADUTO|NON\s+CONVERTITO)|(?:ARTICOLO|COMMA|CAPO|TITOLO|ALLEGATO|PARTE)\s+(?:ABROGAT|SOPPRESS)|"
                        r"ABROGAT[OA]\b)")


def inserted(raw: str, pos: int) -> bool:
    """The words at pos sit inside Normattiva's amendment brackets "((...))": a later act put them
    there, so the citing act's date is not the date of the words."""
    before = raw[:pos]
    return before.count("((") > before.count("))")


_LIST_ITEM = re.compile(r"\s*(?:[a-z]{1,2}|\d{1,2})\)\s")


def list_leads(commi: list, texts: list) -> list:
    """For each comma, the lead-in it is an item of, or None: "Sono abrogati:" or "sono apportate
    le seguenti modificazioni:" in one paragraph, then "a) il comma 6 dell'articolo 55 della legge
    n. 342;" in the next. The items name what the lead-in repeals or amends, not rules."""
    out, lead = [], None
    for c, t in zip(commi, texts):
        item = not (c.get("n") or "").strip() or _LIST_ITEM.match(t)
        if not item:
            lead = None
        out.append(lead if item else None)
        tail = t.rstrip()[-300:]
        if tail.endswith(":"):
            if repeals(tail):
                lead = "list under a repealing lead-in"
            elif _SAVING.search(tail):
                lead = "list under a saving clause"
            elif cite._NOVELLA.search(tail) or _NOVELLA2.search(tail):
                lead = "list under an amending lead-in"
            elif not item:
                lead = None
    return out


def parsed(line: str) -> dict:
    """The act of a line of the model, with what other sources say of it (the regional tools put their own in its place)."""
    return putoff.marked(json.loads(line))


def process(job) -> tuple:
    path, out = job
    win = os.path.basename(path)[:-len(".jsonl.gz")]
    stats = {}
    n_refs = 0
    named, found = [], []  # every provision the window names, as a key without its place, and the findings
    with gzip.open(path, "rt", encoding="utf-8") as f, \
            gzip.open(out + ".tmp", "wt", encoding="utf-8", compresslevel=5) as o_all, \
            gzip.open(out.replace(".jsonl.gz", ".findings.jsonl.gz") + ".tmp", "wt", encoding="utf-8") as o_f, \
            gzip.open(out.replace(".jsonl.gz", ".redirects.jsonl.gz") + ".tmp", "wt", encoding="utf-8") as o_r:
        for line in f:
            act = parsed(line)
            key = act.get("key")
            if not key:
                continue
            a = IX["acts"].get(key)
            if a is None or a.status not in CITING or IX.get("src", {}).get(key, win) != win:
                continue  # gone, or read from another window (a collection repeats acts of the yearly exports)
            conversion = re.match(r"\s*Conversione\s+in\s+legge", act.get("title") or "", re.I)
            mods = {}
            for src, dst in act.get("mods", []):
                ms = re.search(r"#(\d+[a-z]*)", src)
                md = re.match(r"urn:nir:[^:]+:([^:]+):(\d{4}-\d{2}-\d{2});(\d+)", dst)
                if ms and md:
                    dk = resolve_key(md.group(1), md.group(2), None, md.group(3))
                    if dk:
                        mods.setdefault(ms.group(1), set()).add(dk)
            given = short_names(act)
            for pi, part in enumerate(act["parts"]):
                if pi > 0 and conversion:
                    continue  # the annex of a conversion law lists amendments to the decree
                ipart = pi
                if pi > 0:
                    # the text's own place, as two texts of an act may have one name (#24); by the name where the index
                    # holds the texts in other places
                    names = [p[0] for p in a.parts]
                    if part["name"] not in names[pi:pi + 1]:
                        ipart = names.index(part["name"]) if part["name"] in names else None
                for ai, art in enumerate(part["articles"]):
                    if art.get("x") or art.get("noart") or ipart is None:
                        continue
                    anum = re.sub(r"^art_", "", art.get("e") or "").split("__")[0].replace("-", "")
                    ctx = Ctx(act, ipart, art, mods.get(anum, set()))
                    commi = [c for c in art["c"] if not c.get("note") and not c.get("x")]
                    texts = ctx.clean([c["t"] for c in commi])
                    quoted, carried = quotations(texts, [c.get("n") for c in commi])
                    ctx.texts, ctx.names, ctx.place = texts, given, (pi, ai)
                    ctx.quoted = {ci: quoted[ci] + carried[ci] for ci in range(len(texts))}
                    links = [coded_links(texts[ci], c["r"], ctx) for ci, c in enumerate(commi)]
                    for ci, c in enumerate(commi):
                        record_mentions(ctx, ci, texts[ci], links[ci])
                    leads = list_leads(commi, texts)
                    for ci, c in enumerate(commi):
                        t = texts[ci]
                        if not t or not re.search(r"\d", t) or _STUB_TEXT.match(t):
                            continue  # a stub ("Art. 3. DECRETO DECADUTO; ...") cites nothing
                        refs = extract(ctx, ci, t, links[ci])
                        spans = {"quoted text (continued)": carried[ci], "quoted text": quoted[ci]}
                        if leads[ci]:
                            spans[leads[ci]] = [(0, len(t))]
                        for r in refs:
                            r["ci"], r["_t"], r["_ce"] = ci, t, c.get("e")
                            if not r.get("also") and r["how"][0] not in ("bare", "tag", "tag-act", "text-act") and r["key"] not in (SELF, UNRES, OUTSIDE, None):
                                ctx.mentions.append((ci, r["span"][0], r["key"], ""))  # "del codice penale"
                        ctx.mentions.sort(key=lambda x: (x[0], x[1]))
                        for k, s0, s1 in redirected_acts(t, links[ci]):
                            # "fanno riferimento a norme del d.lgs n. 29 del 1993 ... il riferimento si
                            # intende effettuato alle corrispondenti disposizioni del presente decreto"
                            o_r.write(json.dumps([key, art.get("e"), c.get("e"), k, None, None,
                                                  t[max(0, s0 - 200):s1 + 300]], ensure_ascii=False) + "\n")
                        for r in refs:
                            res, detail = check(r, ctx)
                            if res in FAULTS and r["how"][0] == "bare" and not said_own(ctx, r) and other_has(ctx, r):
                                res, detail = "unresolved", "elliptical"
                            if res in FAULTS | PROBABLE:
                                res, detail = veto(r, t, res, detail)
                            r["_res"], r["_detail"] = res, detail
                        # the other commi of a list, where the article holds: of one that is gone, or not judged, the first says it
                        refs = [r for r in refs if not r.get("also") or r["_res"] in ("ok", "comma-repealed", "comma-missing")]
                        judge_ranges(refs, t)
                        for r in sorted(refs, key=lambda r: r["item"][0]):  # as the words stand: a tag is read after them
                            if r.get("target"):
                                r["_at"] = len(named)
                                named.append(refkey.reference_key({
                                    "citing": key, "part": pi, "article": art.get("n"), "comma": c.get("n"),
                                    "target": r["target"], "target_part": r.get("part"), "d": r["d"],
                                    "target_comma": r.get("comma")}))
                        for r in refs:
                            res, detail = r["_res"], r["_detail"]
                            hist = historical(r, t, spans, ctx) if res in FAULTS | PROBABLE or res.startswith("ok") else None
                            if hist == "redirect clause":
                                o_r.write(json.dumps([key, art.get("e"), c.get("e"), r.get("target"),
                                                      r["d"], r.get("comma"), t[max(0, r["span"][0] - 200):r["span"][1] + 300]],
                                                     ensure_ascii=False) + "\n")
                            status = ("historical:" + res) if hist and res in FAULTS | PROBABLE else res
                            stats[status] = stats.get(status, 0) + 1
                            n_refs += 1
                            row = [key, pi, art.get("e"), c.get("e"), r.get("target") or r["key"], r.get("part"),
                                   r["d"], r.get("comma"), r["how"][0], status,
                                   art.get("n"), c.get("n"), around(r, t, res, hist, spans, ctx)]
                            o_all.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
                            if res in FAULTS | PROBABLE:
                                trans = bool(_TRANSITIONAL.search(t))
                                found.append((r["_at"], {
                                    "citing": key, "title": act.get("title", "")[:160], "part": pi, "article": art.get("n"),
                                    "art_e": art.get("e"), "comma": c.get("n"), "comma_e": c.get("e"),
                                    "target": r.get("target"), "target_part": r.get("part"),
                                    "unplaced": r.get("unplaced"), "d": r["d"],
                                    "target_comma": r.get("comma"), "result": res, "detail": detail,
                                    "historical": hist, "transitional": trans, "how": list(r["how"]),
                                    "inserted": inserted(c["t"], r["span"][0]),
                                    "context": t[max(0, r["span"][0] - 160):r["span"][1] + 200]}))
        # the place of a reference among the times its comma names the provision is known once all are read
        keys = refkey.number_keys(named)
        for at, finding in found:
            o_f.write(json.dumps(dict(finding, key=keys[at]), ensure_ascii=False) + "\n")
    for suffix in ("", ".findings", ".redirects"):
        p = out.replace(".jsonl.gz", suffix + ".jsonl.gz")
        os.replace(p + ".tmp", p)
    return win, n_refs, stats


def main() -> None:
    global IX
    p = argparse.ArgumentParser()
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--only", default="")
    a = p.parse_args()
    IX = ixm.load()
    src = sorted(glob.glob(os.path.join(MODEL, "V", "*.jsonl.gz")))
    if a.only:
        src = [s for s in src if a.only in os.path.basename(s)]
    os.makedirs(OUT, exist_ok=True)
    jobs = [(s, os.path.join(OUT, os.path.basename(s))) for s in src]
    total, agg = 0, {}
    ctx = mp.get_context("fork")
    with ctx.Pool(a.jobs) as pool:
        for win, n, stats in pool.imap_unordered(process, jobs):
            total += n
            for k, v in stats.items():
                agg[k] = agg.get(k, 0) + v
            print(win, n, "refs", flush=True)
    print("refs", total)
    for k, v in sorted(agg.items(), key=lambda x: -x[1]):
        print(f"  {k:32} {v}")


if __name__ == "__main__":
    main()
