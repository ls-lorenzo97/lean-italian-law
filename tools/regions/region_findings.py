"""Gather the findings of the regional laws into one list and classify each one.

  python3 -I tools/regions/region_findings.py

The classification of tools/state/findings.py (tiers fault, cured, probable, lapsed, unconfirmed;
timing born broken, broken later, unknown), with what the regional sources add:

  tier      also "own repeal": the citing law itself repealed the act or article it names
            (a law that replaces another and keeps it alive for a while: "fino all'entrata in
            vigore del regolamento ... continua ad applicarsi la l.r. 52/2012"); the reference is
            deliberate, so it is reported apart, not as a fault; also "status not given": a
            fault in a law whose source does not say whether it is still in force (a bulletin's
            original text: Veneto, Abruzzo, Molise), and "original text": a fault in a law in force
            that the source gives only in its original text (Basilicata's "Testo = Originale",
            which includes laws amended since), both reported apart; also "repeal in doubt":
            the source's own note, or the act that repeals, makes the repeal of the law named partial
            ("ad esclusione degli articoli 33, 34, 35 e 36") or dependent on an event it does not date
            ("con effetto dalla conclusione della procedura di liquidazione"), or keeps the law for
            the references of the citing one, and the reference may still stand
            (data/region-repeal-reviews.json); and "spent": a fault in an annual budget law of a
            year gone by, or in a comma that authorises spending for years gone by
            (tools/regions/spent.py), reported apart since the rule itself has run its course; and
            "expired": a fault in a sentence that has run its course, such as a term gone by, a law
            about one case or a rule for a time that is over, where the rules of
            tools/regions/expired.py find the sentence and a reading of it says so
            (data/region-expired-reviews.json); and "named on
            purpose": a fault in a sentence that names an old law knowingly, for what was done under it,
            because it is gone, to keep it in force or to say how it is to be read, where the day of the
            repeal or the words propose the sentence (tools/regions/purpose.py) and a reading of it says so
            (data/region-purpose-reviews.json)
  repealer  read from the source's note: "[Abrogata con l.r. 2 aprile 2002, n. 11, art. 1]",
            "Articolo ... ed ora abrogato con l.r. 6 dicembre 2017, n. 68, art. 12.", "(Legge
            abrogata da art. 24 L.R. 12 maggio 1994 n. 19)"; a state repealer as the state notes
            name it; where no note tells it, from a reading of the act that repeals
            (repealing_acts.py, data/region-repealing-acts.json), which goes before the note
  timing    "broken later" only if the repeal is later than every act that wrote the citing
            words: the citing law, and each act a note on the comma or its article names
            ("Comma sostituito con l.r. 1 dicembre 1998, n. 88"); "born broken" if the citing law
            itself is later than the repeal

Needs data/model/regions/refs/*.findings.jsonl.gz (tools/regions/region_refs.py). Reads
data/region-reviews.json: a missing article or comma is a fault only once a reading confirmed
it (tier "unconfirmed" until then), since a regional source may drop a repealed provision
instead of keeping a stub. Reads
data/region-cures.json beside data/state-cures.json: the regional saving clauses read one by one
("Tutti i richiami alle leggi e alle norme regionali abrogate ai sensi del comma 1 si intendono
riferiti al presente Testo unico" names no law, so only a reading can attach it to the laws that
Testo unico repealed). Writes
data/model/regions/findings.jsonl.gz (ids R000001, ...) and findings-summary.json.
"""
import glob
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "state"))
import common  # noqa: E402
import in_force  # noqa: E402
import region_index  # noqa: E402
import region_refs  # noqa: E402
import repealing_acts  # noqa: E402
import repeals_to_read  # noqa: E402
import apart  # noqa: E402  (tools/state/apart.py)
import expired  # noqa: E402
import findings as F  # noqa: E402  (tools/state/findings.py)
import purpose  # noqa: E402
import spent  # noqa: E402
from actref import _ACT, _from_match  # noqa: E402
from desig import parse_comma  # noqa: E402

REVIEWS = os.path.join(common.ROOT, "data", "region-reviews.json")
CURES = os.path.join(common.ROOT, "data", "region-cures.json")
REPEAL_REVIEWS = os.path.join(common.ROOT, "data", "region-repeal-reviews.json")
# A missing article or comma counts as a fault only once read and confirmed: a regional source may
# drop a repealed provision instead of keeping a stub, and the reading tells the two apart.
GATED = ("article-missing", "comma-missing")
_MONTHS = "|".join(common.MONTHS) + r"|[./-]\s*\d{1,2}\s*[./-]"  # "L.R. n. 16 del 7-09-1992", "L.R. 30.7.1996, n. 34" (Basilicata)
# a source may leave out the blank beside the month: "l.r. 11gennaio 1994, n. 3" (Puglia), "l.r. 3 maggio2018, n. 2" (Trentino-Alto Adige)
_DATE = re.compile(rf"(\d{{1,2}})[°º]?\s*({_MONTHS})\s*(\d{{4}})", re.I)
# slips: "l.r.. 2 agosto 2010, n. 9", "L.R: 20 agosto 2012, n. 24" (Puglia), "legge regionale, 11 ottobre 1985, n. 23" (Sardegna); "legge regionale
# del 4 dicembre 1997, n. 44" (Lazio); "LR 25 luglio 2025, n. 9" (Emilia-Romagna)
_REG_LAW = re.compile(rf"(?:(?:l\.\s?)?r\.|\bl(?:\.\s?)?r\b|\breg\.|legge\s+regionale|legge\s+(?:della\s+)?regione\s+[^\d,;]{{2,30}}?|l\.\s?p\b|legge\s+provinciale)"
                      rf"(?:\s?[.,:])?(?:\s*del(?:l['’]|\s))?\s*(\d{{1,2}})[°º^]?\s*({_MONTHS})\s*(\d{{4}})\s*,?\s*n\s?[.,]?\s*(\d+)", re.I)
# "l.r. n. 16 del 17 settembre 2020" (Calabria)
_REG_NUM_DATE = re.compile(rf"(?:l\.\s?r\.|legge\s+regionale)\s*n\.\s*(\d+)\s+del(?:l['’])?\s*(\d{{1,2}})[°º]?\s*({_MONTHS})\s*(\d{{4}})", re.I)
_REG_SHORT = re.compile(r"\b(?:l\.\s?[rp]\.?|legge\s+(?:regional|provincial)e)\s*(?:n\.\s*)?(\d+)\s*/\s*(\d{4}|\d{2})\b", re.I)
# "abrogata dal comma 1 dell'articolo 2 della legge regionale 13 del 2005" (Piemonte), "del regolamento
# regionale 2 del 2001", "con l.r. n. 41 del 1994" (Toscana)
_REG_NUM_DEL = re.compile(r"\b(legge\s+regionale|l\.\s?r\.|regolamento\s+regionale)\s*(?:n\.\s*)?(\d+)\s+del\s+(\d{4})\b", re.I)
# a regulation: "del regolamento regionale 27 luglio 2020, n. 9" (Campania), "regolamento Regione Umbria 31 marzo 2021, n. 3", "r.r.
# 28 febbraio 2005, n. 1" (Marche), "Reg. reg. 12 dicembre 2011, n. 26", "Reg. 18 dicembre 2007, n. 28", "RR 5/2025", "regolamento
# regionale n. 19 del 13 ottobre 2017" (Puglia)
_RR = r"(?:\br\.\s?r\b\.?|\brr\b|\breg\.(?:\s?reg\.)?|\bregolamento\s+(?:regionale|(?:della\s+)?regione\s+[^\d,;]{2,30}?))\s*"
_RR_DATE = re.compile(rf"{_RR}(?:del(?:l['’]|\s)\s*)?(?P<d>\d{{1,2}})[°º^]?\s*(?P<m>{_MONTHS})\s*(?P<y>\d{{4}})\s*,?\s*n[.,]?\s*(?P<n>\d+)"
                      rf"|{_RR}n\.\s*(?P<n2>\d+)\s+del(?:l['’])?\s*(?P<d2>\d{{1,2}})[°º]?\s*(?P<m2>{_MONTHS})\s*(?P<y2>\d{{4}})", re.I)
_RR_SHORT = re.compile(rf"{_RR}(?:n\.\s*)?(\d+)\s*/\s*(\d{{4}}|\d{{2}})\b", re.I)
# "abrogata dapprima dall'art. 6 ..., poi dall'art. 23", "abrogata dalle seguenti LL.RR.: art. 2, L.R. 26 febbraio 1996, n. 11; art.2, ..." (Basilicata)
_REPEAL = re.compile(r"abroga[tz]\w*\s*(?:,\s*|\.\s*(?=(?-i:d)))?(?:(?:l['’]\s*)?(?:intero\s+)?articolo\s+|(?:il\s+)?comma\s+)?(?:sia\s+|(?:dap)?prima\s+)?"
                     r"(?:(?:dal{2,3}|ai\s+sensi\s+dell|per\s+effetto\s+d[ae]ll)['’](?!\s*abrogazione)|(?:con|da|dal|dalla|dallo|dai|dagli|dalle\s+seguenti|ai\s+sensi\s+d\w*)(?=\W|l\.)"
                     # "Articolo abrogato per effetto della lettera d) del comma 1 dell'art. 40, L.R. 8 agosto 2006, n. 13" (Sardegna)
                     r"|per\s+effetto\s+del(?:la\s+lettera|\s+comma)\b)"
                     # Trento's slip: "Articolo abrogato dell'art. 119 e allegato A, lettera j) della l.p. 7 agosto 2006, n. 5"
                     r"|\babrogat[oaie]\s+dell['’]\s*art"
                     # Puglia's: "Articolo abrogato l.r. 13 agosto 1998, n. 28, allegato C, n. 15)"
                     r"|(?<!\bha\s)(?<!\bhanno\s)\babrogat[oaie]\s+(?=l\.\s?r\.\s*\d)"
                     r"|\babrogat[oaie]\s*:\s*(?=art\.)"  # Emilia-Romagna's: "Legge abrogata: art. 2 L.R. 20 dicembre 2013, n. 27"
                     r"|\babrogat[oaie]\s+per\s+il\s+combinato\s+disposto\s+d", re.I)  # "degli artt. 35 e 36, l.r. 30 novembre 2023, n. 19"
# "abrogata parzialmente dall'art. 1 ... della L.R. 17 marzo 2000, n. 17 e integralmente dall'art. 2 della L.R. 14 maggio 2013";
# "Abrogata implicitamente dall'art. 8, l.r. 24 ottobre 1978, n. 19, che ha abrogato la l.r. 11/1975 ed esplicitamente dall'art. 1, l.r. ..."
_WHOLLY = re.compile(r"\bed?\s+(?:in\s+seguito\s+)?(?:integral|total|intera|esplicita)mente\s+da(?:ll['’]|l\s+|lla\s+)", re.I)
_DAY = re.compile(rf"\b(\d{{1,2}})[°º]?\s*({_MONTHS})\s*(\d{{4}})", re.I)
_ITS_NUMBER, _NUMBER_OF = re.compile(r",?\s*n\.?\s*(\d+)"), re.compile(r"\bn\.?\s*(\d+)\s+del\s+$")  # "del 23 aprile 2008, n. 6", "n. 1 del 04 gennaio 2021"
# The day from which the repeal holds, where the note gives it after the act: "n. 31, a decorrere dal 2 dicembre 1998" (Sardegna), "n. 19, dall'1
# gennaio 2024" (Marche). It may be the day of what the repeal waits for: "a decorrere dalla data di entrata in vigore del regolamento ... n. 1 del 04
# gennaio 2021" (Calabria)
_FROM = re.compile(rf"\b(?:a\s+(?:decorrere|partire|far\s+(?:data|tempo))|con\s+(?:effetto|decorrenza)|a\s+seguito|dall(?:a\s+data|['’]\s*approvazione))\b|\bdal(?:l['’]\s*|\s+)(?=\d{{1,2}}[°º]?\s*(?:{_MONTHS}))", re.I)
# ... or in a statement of its own: "L'abrogazione decorre dal 1° gennaio 1980" (Sardegna); "L'entrata in vigore dell'articolo 63 è stata differita ... e
# infine stabilita all'1/1/2012" (Piemonte); "Ciò si è verificato con l'emanazione del regolamento 24 ottobre 2008" (Lazio); "la presente legge è
# abrogata a decorrere dal 1° gennaio 2013" (Marche); "Tale data è stata fissata al 31 dicembre 2006" (Liguria)
_STATED = re.compile(r"\b(?:l['’]\s*|tale\s+)abrogazione\b(?!\s+dell\s?['’]\s*art)(?:[^.;]|\.(?!\s+(?-i:[A-ZÈ]))){0,60}?\b(?:decorre(?:re)?|entra\s+in\s+vigore|differita)\b"
                     r"|\bl['’]\s*(?P<at>entrata\s+in\s+vigore)\b|\bci(?:ò|o['’])\s+si\s+(?:è|e['’])\s+verificato\b|\bpresente\s+legge\s+(?:è|e['’])\s+abrogata\s+a\s+decorrere\b"
                     r"|\bdata\b[^.;]{0,60}?\bfissata\b|\bposticipat[oa]\b|\bapprovato\s+con\s+delibera\b|\blegislatura\s+ha\s+avuto\s+inizio\b|\(vedi\s+regolamento\s+del\b", re.I)
# where the words on the day end: with the sentence, and at words on another act ("e dall'art. 1, l.r. 12 maggio 2003, n. 7") or on a term
_ENDS = (r"[.;]\s+(?=(?-i:[A-ZÈ]))|;|\bnon\s+oltre\b"
         r"|\bed?\s+dal(?:l['’]\s*|l[ao]\s+|\s+)(?=art|comm|letter|numer|allegat|l\.|legge)")
_TOGETHER = re.compile(r"\babrogat[aoie]\s+dal\s+combinato\s+disposto\b", re.I)
_CLAUSE_END, _REPEAL_END = re.compile(_ENDS, re.I), re.compile(_ENDS + r"|\babrog", re.I)
_YEAR = re.compile(r"\b(?:19|20)\d\d\b|/\d\d\b")  # an act named has one
# a later act that put the repeal into the one the note names: "n. 15, come inserito dall'articolo 17, comma 84 della legge regionale 14 agosto 2017, n. 9" (Lazio),
# "lett. ì bis, aggiunta dalla l.r. 23/2018", "lett. ì undecies, aggiunta ..." (Puglia)
_PUT_IN = re.compile(r"(?:(?<=\d)|(?<=\bbis)|(?<=\bter)|(?<=\bquater)|(?<=ies)),?\s+(?:come\s+)?(?:aggiunt|inserit|introdott)[oaie]\s+(?=da)", re.I)
# Trento's decrees of the President: "abrogati dall'art. 39 del d.p.p. 1 ottobre 2008, n. 42-149/Leg",
# "dal d.p.g.p. 26 gennaio 1987, n. 1-41/Legisl."; since 2026 "dall'art. 23 del d.p.p. 30 novembre 2026, n. 66"
_TN_DECREE = re.compile(rf"\bd\.\s?p\.\s?(?:g\.\s?)?p\.\s*(\d{{1,2}})[°º]?\s+({"|".join(common.MONTHS)})\s+(\d{{4}})\s*,?\s*n\.\s*(\d+)(?:\s*-\s*(\d+))?", re.I)
# and its laws by their names: "dall'art. 36 della legge provinciale sull'energia", "dall'art. 124 della legge
# provinciale per il governo del territorio 2015"
_TN_NAMED = re.compile(r"\blegge\s+provinciale\s+(?=[a-z'’])", re.I)
# "dall'art. 103, comma 1, lettera e), del contratto collettivo 12 febbraio 2008": what ended many rules on Bolzano's staff
_CONTRACT = re.compile(rf"\bcontratto\s+(?:collettivo(?:\s+intercompartimentale)?|di\s+comparto)\s+(?:per\s+il\s+personale\s+provinciale\s+)?(\d{{1,2}})[°º]?\s+({"|".join(common.MONTHS)})\s+(\d{{4}})\b", re.I)
_TN_DECREES = {}
_TN_TITLES = []


def trento_decree(x) -> str:
    if not _TN_DECREES:
        for k in region_refs.REG["acts"]:
            m = re.match(r"decreto\.presidente\.(?:giunta\.provinciale|provincia)\.provincia\.trento:([\d-]+);(\d+)(?:-(\d+)/.*)?$", k)
            if m:
                _TN_DECREES.setdefault(m.groups(), []).append(k)
    ks = _TN_DECREES.get((common.date_it(x.group(1), x.group(2), x.group(3)), x.group(4), x.group(5)), [])
    return ks[0] if len(ks) == 1 else None


def trento_named(note: str, at: int):
    if not _TN_TITLES:
        for k in region_refs.REG["acts"]:
            a = F.refs.IX["acts"].get(k)
            if a is not None and k.startswith("legge.provinciale.provincia.trento:"):
                t = re.sub(r"\s+", " ", a.title or "").strip().lower().replace("’", "'")
                if t.startswith("legge provinciale ") and not re.match(r"legge provinciale \d", t):
                    _TN_TITLES.append((t, k))
        _TN_TITLES.sort(key=lambda x: -len(x[0]))
    rest = re.sub(r"\s+", " ", note[at:at + 200]).lower().replace("’", "'")
    name = re.split(r"\s*[;,.:()]|\s+(?:ai\s+sensi|come|nonch[eé]|secondo|per\s+una|a\s+decorrere)\b", rest)[0].strip()
    name = re.sub(r"\s+(?:19|20)\d\d$", "", name)  # "... per il governo del territorio 2015": the title has no year
    if len(name) < len("legge provinciale ") + 5:
        return None
    hits = [k for t, k in _TN_TITLES if t.startswith(name) and not re.match(r"[\w']", t[len(name):len(name) + 1])]
    return hits[0] if len(hits) == 1 else None


def on_the_act(words: str) -> str:
    """The words after "abrogata da" as far as they are on the first act. Two articles of one act are one repeal: "dall'art. 28, secondo comma e
    dall'art. 35, primo comma, legge regionale 1° giugno 1979, n. 47 a decorrere dal 1° gennaio 1980" (Sardegna)."""
    ends = (m.start() for m in _REPEAL_END.finditer(words) if m[0][0] not in "eE" or _YEAR.search(words[:m.start()]))
    return words[:next(ends, None)]


def days_after(words: str, region) -> list:
    """The days that the words after "abrogata da" give for the repeal: _FROM in the sentence that names the act, _STATED in what follows."""
    clause = on_the_act(words)
    m = _FROM.search(clause)
    found = [m and _DAY.search(clause, m.end())]
    for m in _STATED.finditer(words):
        clause = _CLAUSE_END.split(words[m.end():], maxsplit=1)[0]
        found.append(next((d for d in _DAY.finditer(clause) if not m["at"] or re.search(r"\bd?al(?:l['’]\s*|\s+)$", clause[:d.start()], re.I)), None))
    return [day for day in (day_of(d, region) for d in found if d) if day]


def day_of(d, region):
    """A day that a note gives: of the calendar, or the one on which the act came into force that the note names by it ("dalla data di entrata in vigore
    del regolamento regionale del 23 aprile 2008, n. 6")."""
    day = common.date_it(*d.groups())
    if not day:
        return None
    decree = region == "provincia.trento" and next((x for x in _TN_DECREE.finditer(d.string) if x.start(1) == d.start(1)), None)
    n = _ITS_NUMBER.match(d.string, d.end()) or _NUMBER_OF.search(d.string[max(0, d.start() - 20):d.start()])
    act = trento_decree(decree) if decree else n and (regulation_key(region, day, n[1]) or region_refs.REG["dn"].get((region, day, n[1])))
    return came(act, day)


def came(act, day):
    """The day, or the one on which the act came into force where that is later: it repeals nothing before, whatever a note or a reading gives."""
    return max(day, region_refs.REG["in_force"].get(act, day)) if act and day else day


def together(note: str) -> set:
    """The acts that repealed a law by parts, where the note names them all: "abrogata dal combinato disposto dell'art. 62 della l.p. 28 marzo 2003, n. 4 e
    dell'art. 84 e allegato A, n. 23 della l.p. 27 dicembre 2010, n. 27" (Trento). An act that is not held is given by its day."""
    m = _TOGETHER.search(note or "")
    end = m and m.end() + len(_CLAUSE_END.split(note[m.end():], maxsplit=1)[0])
    acts = [named_after(note, x.start(), 90) for x in re.finditer(r"\bdell['\u2019]\s*art", note[:end]) if x.start() > m.end()] if m else []
    return {act[0] or act[1] for act in acts if act}


def law_note(key: str) -> str:
    """The note on the repeal of a whole law."""
    return F.refs.IX["acts"][key].note


def repealer(note: str, f=None):
    """The act that repealed, and the day from which the repeal counts: the one that the source or a reading gives, but not before the act came into
    force, which is the day where they give none. None to let the state reading try."""
    act = repealed_by(note, f)
    return act and (act[0], came(*act[:2]), act[2])


def repealed_by(note: str, f=None):
    """The act that repealed, from a regional note, or from a reading of the repealing act, and the day. It is the date of the act where they give none."""
    read = f and repealing_acts.told(f, law_note)
    if read:
        return (*read, False)
    if len(together(note)) > 1:  # which of them repealed this text the note does not say
        return None, None, False
    either = note.split(region_index.OR) if note else []
    if len(either) > 1:  # what two acts repealed at one place (region_index.left_out)
        acts = {repealed_by(x) or (None, None, False) for x in either}
        return acts.pop() if len(acts) == 1 else (None, None, False)
    words = region_index.on_the_repeal(note or "")
    said = region_index.REPEALED_THIS.search(words)
    if said:  # "L'art. 13, della l.r. 26/2000, ha abrogato la presente legge": the act its sentence names before the words
        start = max((m.end() for m in re.finditer(r"[.;]\s+(?=[A-Z])", words[:said.start()])), default=0)
        return named_after(note, start, said.start() - start)
    # "prima inserito con ...; ed ora abrogato con ...": the last repeal, and the words after it that lead to the act; of two ways
    # from one repeal the one that gets there first ("dalla data di entrata in vigore del regolamento di cui all'articolo 7 ...")
    leads = sorted((m for p in (*region_index.AFTER_WORDS, _REPEAL, _WHOLLY) for m in p.finditer(words)), key=lambda m: (-m.start(), m.re is _REPEAL, m.end()))
    acts = [(named_after(note, m.end(), 60), m) for m in leads]
    # a repeal that leads nowhere leaves the one before it: "Abrogata dall'art. 28, l.r. 2 aprile 2012, n. 5. ... la presente legge è
    # abrogata a decorrere dal 1° gennaio 2013"
    act, m = next((x for x in acts if x[0] and x[0][0]), None) or next((x for x in acts if x[0]), (None, None))
    if act and act[1]:
        # the day the repeal took effect, where the words between give one: "abrogata dalla data di entrata in vigore del d.p.g.r.
        # 24 dicembre 2010, n. 61/R, in base alle disposizioni dell'art. 52 della l.r. 5 agosto 2009, n. 51"; or those after the act. A
        # repeal that reaches back ("che ha fatto retroagire l'abrogazione alla data del 1° gennaio 2024") found the text in force until its act came
        after = words[m.end():]
        # "successivamente è nuovamente abrogato dalla l.r. 4/2013, ... lett. ì nonies, aggiunta dalla l.r. 23/2018" (Puglia): it was gone before
        put_in = not re.search(r"\bnuovamente\s+$", words[:m.start()], re.I) and _PUT_IN.search(on_the_act(after))
        later = put_in and named_after(note, m.end() + put_in.end(), 60)
        by, day = later[:2] if later and (later[1] or "") > act[1] else act[:2]
        region = NOTE_REGION.get(note)
        days = [*(day_of(d, region) for d in _DAY.finditer(m.group(0))), *days_after(after, region)]
        days = [d for d in days if d and day <= d and int(d[:4]) <= int(day[:4]) + 10]  # "7 aprile 1966, n. 2, a decorrere dall'8 aprile 1996"
        act = (act[0], max([day if by == act[0] else came(by, day), *days]), act[2])
    if note in NOTE_REGION and not (act and act[0]):
        # the state reading takes any act that a note names: "Articolo così sostituito dall'art. 6 della l.r. 31 marzo 1971, n. 6" tells of no repeal
        said = [m.end() for m in _SAID.finditer(words) if not re.search(r"\bha(?:nno)?\s+(?:in\s+pari\s+tempo\s+)?$", words[:m.start()], re.I)]
        after = words[said[-1]:] if said else ""
        k = by_its_clause(after, NOTE_REGION[note], f["target"], None if f["result"] == "act-repealed" else f["d"][0]) if f else None
        day = F.refs.IX["acts"][k].date if k else None
        if day and act and act[1] and act[1] != day and day in {common.date_it(*d) for d in _DAY.findall(after)}:
            k = None  # of several repeals the first counts, and its act is not held: "dapprima dall'art. 19, L.R. 27 aprile 1985, n. 21; ... ed infine dall'art. 12, L.R. 25 gennaio 1993, n. 5"
        days = ([day] if k else []) + days_after(after, NOTE_REGION[note])
        act = act if act and not k else (k, max(days, default=None), False)
    return (act[0], repealing_acts.of_the_law(f, *act[:2]), act[2]) if f and act and act[0] else act


_BY_REGION = {}
_SAID = re.compile(r"\babroa?gat|\babrogazione\s+da\b", re.I)  # "Legge abroagata dall'articolo 29 ..." (l.r. Lazio 17/1990), "Abrogazione da: Articolo 50 ..."


def by_its_clause(words: str, region: str, target: str, article):
    """The act that repeals a law, or this article of it, in its own text, for a note with a slip in its day or its number ("l.r. 25 maggio 2008, n. 7",
    and the law of Puglia is of the 21st): of the Region's acts of a day, or of a number and a year, that stand after "abrogato", the only one that
    names the law in a comma that repeals."""
    if not _BY_REGION:
        for k in region_refs.REG["acts"]:
            m = re.search(r":([\d-]+);(.+)$", k)
            if m:  # the statute of Liguria has no number
                _BY_REGION.setdefault(_of(region_index.region_of(k)), []).append((*m.groups(), k))
    days = {day for day in (common.date_it(*d) for d in _DAY.findall(words)) if day}
    numbers = {day[:4] for day in days} | set(re.findall(r"\d+", words))
    acts = [k for day, n, k in _BY_REGION.get(_of(region), ()) if day in days or {day[:4], n} <= numbers]
    acts = [k for k in acts if any(_ABROG.search(t) and repeals_to_read.names(t, target) and (article is None or repeals_to_read.reaches(t, target, article))
                                   for _, _, t in (F.refs.act_record(k) or {"texts": ()})["texts"])]
    return acts[0] if len(acts) == 1 else None


def _of(region: str) -> str:
    """Who may repeal whose laws: the Region Trentino-Alto Adige and its Provinces count as one."""
    return "trentino.alto.adige" if "provincia" in region or region == "trentino.alto.adige" else region


def named_after(note: str, start: int, near: int):
    """The act a regional note names nearest after a place, within so many characters."""
    m = _REG_LAW.search(note, start)
    y = _REG_SHORT.search(note, start)
    z = _REG_NUM_DEL.search(note, start)
    a = _ACT.search(note, start)
    # the act named nearest after the repeal ("abrogate dalla medesima l.r. 19/2023. Ai sensi del
    # comma 3 dell'art. 1, l.r. 23 novembre 2011, n. 22, ...": l.r. 19/2023)
    tn = _TN_DECREE.search(note, start)
    ts = region_refs.short_title().search(note, start)
    tl = _TN_NAMED.search(note, start)
    nd = _REG_NUM_DATE.search(note, start)
    rd = _RR_DATE.search(note, start)
    rs = _RR_SHORT.search(note, start)
    co = _CONTRACT.search(note, start)
    found = sorted((x.start(), i, x) for i, x, room in ((-1, rd, near), (0, m, near), (0, nd, near), (1, y, near), (1, rs, near), (2, z, near + 50),
                                                        (3, a, near), (4, tn, near), (5, ts, near), (6, tl, near), (7, co, near)) if x and x.start() - start < room)
    for _, i, x in found:
        if i == -1:  # a regulation, before "reg." or the second "r." of its words is taken for a law's
            date = common.date_it(x["d"] or x["d2"], x["m"] or x["m2"], x["y"] or x["y2"])
            return regulation_key(NOTE_REGION.get(note), date, x["n"] or x["n2"]), date, False
        if i == 0:
            day, month, year, number = x.groups() if x.re is _REG_LAW else (*x.groups()[1:], x.group(1))
            date = common.date_it(day, month, year)
            ks = [k for (r, d, n), k in region_refs.REG["dn"].items() if d == date and n == number]
            if note in NOTE_REGION:  # another Region's law of that day and number repeals nothing here (#66)
                own = NOTE_REGION[note]
                ks = [k for k in ks if region_index.region_of(k) == own] or [k for k in ks if _of(region_index.region_of(k)) == _of(own)]
            return (ks[0] if len(ks) == 1 else None), date, False
        if i == 1 and note in NOTE_REGION:
            # "Legge abrogata dalla l.r. 28/98, allegato B" (Puglia): the year and number, in the note's own Region
            year = x.group(2) if len(x.group(2)) == 4 else ("19" if int(x.group(2)) > 30 else "20") + x.group(2)
            k = regulation_key(NOTE_REGION[note], year, x.group(1)) if x.re is _RR_SHORT else region_refs.regional_key(NOTE_REGION[note], None, year, x.group(1))
            if k:
                return k, F.refs.IX["acts"][k].date, False
        if i == 2 and note in NOTE_REGION:
            region = NOTE_REGION[note]
            if x.group(1).lower().startswith("regolamento"):
                k = regulation_key(region, x.group(3), x.group(2))
            else:
                k = region_refs.regional_key(region, None, x.group(3), x.group(2))
            if k:
                return k, F.refs.IX["acts"][k].date, False
        if i == 4:
            date = common.date_it(x.group(1), x.group(2), x.group(3))
            k = region_refs.REG["rdn"].get(("provincia.bolzano", date, x.group(4))) if NOTE_REGION.get(note) == "provincia.bolzano" else trento_decree(x)
            if k:
                return k, F.refs.IX["acts"][k].date, False
            return None, date, False
        if i == 7:
            return None, common.date_it(*x.groups()), False
        if i in (5, 6):
            k = region_refs.short_key(x) if i == 5 else trento_named(note, x.start())
            if k:
                return k, F.refs.IX["acts"][k].date, False
            continue
        if i == 3:
            aid = _from_match(x)
            k = F.refs.resolve_key(aid.kind, aid.date, aid.year, aid.number)
            if not k and aid.kind == "legge" and aid.date and note in NOTE_REGION:  # "legge 8 agosto 2006, n. 13", the Region's (l.r. Sardegna 8/1953)
                k = region_refs.REG["dn"].get((NOTE_REGION[note], aid.date, str(aid.number)))
            if k:
                return k, F.refs.IX["acts"][k].date, False
            return None, aid.date, False
    return None


NOTE_REGION = {}  # a note -> the Region of the acts that carry it, when only one Region's do
_REGULATIONS = {}


def regulation_key(region: str, when: str, number: str):
    """A regional regulation by its number and its year, or its whole date, when one has them."""
    if not _REGULATIONS:
        for k in region_refs.REG["acts"]:
            m = re.match(r"regolamento\.regionale\.([^:]+):(\d{4})[^;]*;(\d+)$", k)
            if m:
                _REGULATIONS.setdefault(m.groups(), []).append(k)
    ks = [k for k in _REGULATIONS.get((region, when[:4], str(number)), []) if f":{when}" in k]
    return ks[0] if len(ks) == 1 else None


def note_regions() -> dict:
    seen = {}
    for key, a in region_refs.REG["acts"].items():
        r = region_index.region_of(key)
        notes = [a.note, *(n for _, _, n in a.gone)] + [n for p in a.parts for v in p[1].values() for n in [v[2], *v[3].values()]]
        for note in notes:
            for one in {note, region_index.on_one_article(note)[1], *(note or "").split(region_index.OR)}:
                if one:
                    seen.setdefault(one, set()).add(r)
    return {note: rs.pop() for note, rs in seen.items() if len(rs) == 1}


def note_dates() -> dict:
    """(citing, article eId, comma eId) -> the latest date that the notes on the comma and its article name, and the latest day on which an act named there
    came into force: from then on words stand that a later act may have written."""
    out = {}
    for path in common.models():
        for line in gzip.open(path, "rt", encoding="utf-8"):
            a = json.loads(line)
            if str(a.get("text") or "").startswith(("original", "originale")):
                ORIGINAL.add(a["key"])
            region = region_index.region_of(a["key"])
            for p in a["parts"]:
                for art in p["articles"]:
                    an = " ".join(art.get("notes") or [])
                    for c in art["c"]:
                        ds = [(common.date_it(*m.groups()), day_of(m, region)) for m in _DATE.finditer(an + " " + " ".join(c.get("notes") or []))]
                        ds = [d for d in ds if d[0]]
                        if ds:
                            out[(a["key"], art.get("e"), c.get("e"))] = tuple(map(max, zip(*ds)))
    return out


def written(f: dict, dates: dict) -> str:
    """The day from which the citing words stand: the citing act came into force on it, or a later act that may have written them (note_dates). Where they
    cite a state act it is the date of that act, as the repeal of a state act counts from a date too."""
    citing = f["citing"]
    date, day = dates.get((citing, f.get("art_e"), f.get("comma_e")), ("", ""))
    made = F.refs.IX["acts"][citing].date
    return max(came(citing, made), day) if f["target"] in region_refs.REG["acts"] else max(made, date)


ORIGINAL = set()  # the laws the source gives in their original text only (filled by note_dates)
OWN_CLAUSES = set()  # (citing, target, d, art_e, comma_e): a reference inside a repealing comma of the citing law
_ABROG = re.compile(r"\babrogat", re.I)


def own_clauses() -> set:
    """The references that sit in a comma of the citing law that repeals ("Sono abrogati: ... e) il
    comma 4 dell'articolo 1 della legge regionale n. 20 del 2013"), from the references file."""
    out = set()
    texts = {}
    for path in sorted(glob.glob(os.path.join(region_refs.OUT, "*.jsonl.gz"))):
        if path.endswith((".findings.jsonl.gz", ".redirects.jsonl.gz")):
            continue
        for line in gzip.open(path, "rt", encoding="utf-8"):
            if not line.strip():
                continue
            r = json.loads(line)
            citing, art_e, comma_e, target, d = r[0], r[2], r[3], r[4], r[6]
            if not target or target.startswith("@") or target == citing:
                # a law does not repeal its own articles: a reference to itself in its repealing comma is
                # a misreading ("sono abrogati gli art. 3, 5 ... contenuti negli art. 1, 4, 7 ... della L.R. 15/1984")
                continue
            if citing not in texts:
                rec = F.refs.act_record(citing)
                texts = {citing: {(a, c): t for a, c, t in (rec or {}).get("texts", [])}}
            if _ABROG.search(texts[citing].get((art_e, comma_e), "")):
                out.add((citing, target, tuple(d) if d else None, art_e, comma_e))
    return out


# "abrogata sia dall'art. 18, l.r. 11 febbraio 1988, n. 6 ... che dal primo comma dell'art. 8, l.r. 22 agosto 1989, n. 12": the row names the
# first, and the citing law may be the second (l.r. Puglia 12/1989, art. 9, on l.r. 39/1979)
_BY_TWO = re.compile(r"abrogat\w+\s+sia\s+da", re.I)
# "Abrogata dalla legge regionale 4 settembre 1997, n. 36 ... e successivamente abrogata, salvo norma transitoria, dalla legge regionale 2 aprile
# 2015, n. 11" (l.r. Liguria 29/1985): the first act is the one the row names, and the second may be the citing law
_AGAIN = re.compile(r"\be,?\s+successivamente,?\s+(?:abrogat\w+|(?=da))", re.I)


# "(per una disposizione transitoria connessa a quest'ultima abrogazione vedi l'art. 56, comma 3 sexies della legge provinciale sulla tutela della
# salute)", "dall'art. 71, comma 2 della l.p. 30 luglio 2010, n. 17 (per una disposizione transitoria connessa vedi lo stesso art. 71, comma 3)"
_NUMBER = rf"\d+(?:\s+(?:{region_refs._LAT}))?"
_ITS_RULE = re.compile(rf"\btransitoria\s+connessa\b[^.;]{{0,40}}?\bvedi\s+(?:l['\u2019]|(?P<same>lo\s+stesso\s+))(?P<art>art\.\s*{_NUMBER}),\s*comma\s+(?P<comma>{_NUMBER})", re.I)


def its_rule(f: dict) -> bool:
    """The note on the repeal names the citing comma as the transitional rule that goes with it. The index may cut the note before the law."""
    note = f["detail"]
    m = _ITS_RULE.search(note)
    if not m or common.desig(f.get("article") or "") != common.desig(m["art"].capitalize()) or re.sub(r"\W", "", f.get("comma") or "") != re.sub(r"\W", "", m["comma"]):
        return False
    if re.fullmatch(r"\s*(?:della?\s*)?", note[m.end():]):
        return True
    return (named_after(note, note.index(m["art"]) + len(m["art"]) if m["same"] else m.end(), 60) or (None,))[0] == f["citing"]


def own_clause(f: dict) -> bool:
    """A repeal whose note names no act, while another comma of the citing law repeals the same
    provision: the citing law did the repealing (E-R 2016/15, art. 14, and its transitional art. 13).
    So it did where the note tells of a second repeal, by the citing law, or of two acts of which the citing one
    may have repealed the provision (d.p.p. Trento 42-149/Leg of 2008, art. 37, on l.p. 29/1990), or of several that
    repealed the law by parts, the citing one among them (l.p. Trento 15/2007, art. 28, on l.p. 12/1987). A transitional
    rule that the note names is the repeal's own too, in the law that repealed or where that law put it."""
    if its_rule(f):
        return True
    either = f["detail"].split(region_index.OR)
    if len(either) > 1 and any((repealer(x) or (None,))[0] == f["citing"] for x in either):
        return True
    if not f["d"] and f["citing"] in together(f["detail"]):
        return True
    again = _AGAIN.search(f["detail"])
    if again and (named_after(f["detail"], again.end(), 120) or (None,))[0] == f["citing"]:
        return True
    if F.repealer(f["detail"], f)[0] is not None and not _BY_TWO.search(f["detail"]):
        return False
    d = tuple(f["d"]) if f["d"] else None
    return any(c == f["citing"] and t == f["target"] and dd == d and (a, cm) != (f.get("art_e"), f.get("comma_e"))
               for c, t, dd, a, cm in OWN_BY_CITING.get(f["citing"], ()))


OWN_BY_CITING = {}
# A regional redirect clause covers the references that stand where it says: after the word that agrees with them ("I riferimenti
# ... contenuti nelle disposizioni della l.r. 6/1999 ... si intendono fatti ...", "Il rinvio disposto dai commi 1 e 3 dell'articolo 53
# della legge regionale n. 31 del 1998 ..."), not after one that agrees with what they name ("i richiami alle disposizioni contenute
# nella legge ..."); right after them ("I rinvii interni del decreto ...", "Il rinvio dell'articolo 1, comma 5, della legge regionale 27
# febbraio 2007, n. 4 alle norme ..."); or ahead of them ("Nella legge regionale n. 14 del 1999, tutti i riferimenti alla legge regionale
# n. 41 del 1997 ...", "Al comma 3 dell'art. 70 della legge regionale 11 settembre 1991, n. 48, il riferimento all'art. 50 ...")
_NEL = r"(?:(?:in|nel|nello|nella|nei|negli|nelle)\s+|nell['\u2019\u00b4]\s*)"
_DAL = r"(?:(?:da|dal|dallo|dalla|dai|dagli|dalle)\s+|dall['\u2019\u00b4]\s*)"
_DEL = r"(?:(?:del|dello|della|dei|degli|delle)\s+|dell['\u2019\u00b4]\s*)"
_AL = r"(?:(?:al|allo|alla|ai|agli|alle)\s+|all['\u2019\u00b4]\s*)"
_OLD = re.compile(r"\b(?:riferiment|rinvi|richiam)([oi])\b(\s+(?:e|ed|o)\s+(?:riferiment|rinvi|richiam)[oi]\b)?", re.I)
_STAND = {n: re.compile(rf"\b(?:(?:contenut|operat|effettuat|dispost|fatt){n}|{verb})\s+(?={_NEL}|{_DAL})", re.I)
          for n, verb in (("o", r"presente|si\s+contiene"), ("i", r"presenti|si\s+contengono"),
                          ("[oi]", r"present[ei]|si\s+conten\w+|(?:citat|richiamat)[oi]"))}
_RIGHT_AFTER = re.compile(rf",?\s+(?:interni\s+)?(?={_DEL}|{_NEL})", re.I)
_PART = r"(?:articol[oi]|artt?\.|comm[ai]|letter[ae]|allegat[oi]|tabell[ae]|titol[oi]|cap[oi]|part[ei])"
_WHOLE = r"(?:tutt[oa]\s+(?:il|la)|inter[oa])\s+"
_AHEAD = re.compile(rf"(?:^\W*(?:\w{{1,2}}\W+)?|,\s+)((?:{_NEL}(?:{_WHOLE}|ambito\s+{_DEL}|\w+\s+)?(?:legg[ei]\b|[dlr]\.|decreto\b|regolamento\b|testo\b|disposizioni\b|{_PART})"
                    rf"|{_AL}(?:\w+\s+)?{_PART}).*?),?\s+(?:i|il|gli|ogni|tutti\s+i|qualsiasi|qualunque)\s+$", re.I)
_MEANT = re.compile(r"\bintend(?:e|ono|ersi)\b|\b(?:ritener|considerar)si\b", re.I)
_TO = re.compile(rf"\s(?:a\s|{_AL})|,?\s+(?:(?:si|deve|devono|debbono|va|vanno|\u00e8|sono|da|[es]['\u2019])\s*){{1,4}}$", re.I)  # "... n. 26 alle norme di cui": what they name
_JOIN = r"(?:\s*,\s*(?:(?:ed?|o|nonch[e\u00e9])\s+)?|\s+(?:ed?|o|nonch[e\u00e9])\s+)"
_PLACES = [(re.compile(p, re.I), re.compile(rf"{_JOIN}(?={p})", re.I)) for p in (_NEL, _DAL, _DEL, _AL)]
_NEXT = re.compile(r"(?:,?\s+(?:come\s+)?(?:modificat|integrat|sostituit|convertit|abrogat|recepit)[aoie]\b[^,;]*|\s+e\s+successive\s+modific\w+(?:\s+ed?\s+integrazioni)?)?"
                   rf"{_JOIN}(?:{_DEL})?", re.I)  # "nella l.r. 2/2010, come modificata dalla l.r. 30/1998, e l.r. 12/2010"
_LAWS = re.compile(r"(?:(?:altr|vigent|predett|suddett|citat)[ei]\s+)?(?:(?P<acts>atti|provvedimenti)|(?P<rules>norme|disposizioni)|leggi|normativ[ae]|ordinamento|regolamenti)\b", re.I)
_RULES = re.compile(r"\b(?:leggi|regolamenti)\b|\b(?:legislativ|regolamentar|normativ)[ei]\b", re.I)
_OF_REGION = re.compile(r"\b(?:regional|provincial)[ei]\b|\bdella\s+(?:Regione|Provincia)\b", re.I)


# A state redirect clause covers a regional law's references when its words cover the laws in
# general ("Ogni richiamo in disposizioni legislative, regolamentari o amministrative vigenti al
# decreto legislativo 18 aprile 2016, n. 50 ... si intende riferito alle corrispondenti disposizioni
# del codice", d.lgs. 36/2023, art. 226; "Quando leggi, regolamenti, decreti ... fanno riferimento a
# norme del d.lgs n.29 del 1993"), or name no place at all ("i riferimenti alla legge 18 maggio 1989,
# n. 183, devono intendersi riferiti ..."); not when they name the act whose references they redirect
# ("Il rinvio operato dal primo comma ... dell'articolo 9 della legge 2 aprile 1968, n. 475, alle
# modalita' di gestione di cui alla legge 8 giugno 1990, n. 142, e' da intendersi riferito ...",
# d.lgs. 201/2022, art. 34) or one Province ("nell'ambito della provincia autonoma di Bolzano")
_STATE_GENERAL = re.compile(r"\b(?:disposizioni|norme|atti)\s+(?:legislative|regolamentari|normative|di\s+legge|aventi\s+forza\s+di\s+legge|vigenti)\b"
                            r"|\b(?:norme|disposizioni)\s+di\s+legge\b|\bnorme\s+vigenti\b|\bovunque\b|\bin\s+ogni\s+(?:altr[oa]\s+)?(?:atto|disposizione|norma)\b"
                            r"|\btutt[ie]\s+(?:le\s+)?(?:disposizioni|norme|leggi)\b"
                            r"|\bin\s+altr[ei]\s+(?:disposizioni|norme|leggi)\b|\baltri\s+testi\s+normativi\b|\batti\s+normativi\b"
                            r"|\bleggi\s*(?:,|e|o)\s*(?:i\s+)?regolamenti\b", re.I)
_STATE_LOCAL = re.compile(r"\b(?:contenut|presenti|operat|effettuat|citat|richiamat|fatt|disposti)[oaie]?\s+"
                          r"(?:da|dal|dalla|dall['\u2019]|dai|dagli|nel|nella|nello|nell['\u2019]|nei|negli)\b[^;:]{0,90}?"
                          r"\b(?:presente\s+(?:decreto|legge|codice|testo|regolamento)|medesim|stess|decreto|legge|codice|regolamento|"
                          r"testo\s+unico|articol|d\.\s?lgs|d\.\s?l\.|d\.\s?p\.\s?r|r\.\s?d\.)"
                          # "le disposizioni del citato decreto ... che fanno riferimento", "i riferimenti che lo stesso articolo 17
                          # fa", "i cui rinvii", "in esso contenuti", "il rinvio al citato articolo 13"
                          r"|\bdisposizioni\s+del(?:la|lo)?\s+(?:citat[oa]\s+)?(?:decreto|legge|codice|regolamento|d\.)[^;:]{0,120}?\bche\s+fanno\s+riferimento"
                          r"|\b(?:riferimenti|rinvii|richiami)\s+che\s+(?:l[oa]\s+)?(?:stess[oa]\s+|medesim[oa]\s+|citat[oa]\s+)?(?:articolo|decreto|legge|codice)"
                          r"|\bi\s+cui\s+(?:rinvii|riferimenti|richiami)\b|\bin\s+ess[oa]\s+contenut|\bcontenut[oaie]\s+nelle\s+disposizioni\s+di\s+cui"
                          r"|\b(?:il|tale|detto)\s+(?:rinvio|riferimento|richiamo)\s+(?:al|alla|all['\u2019]|ai|agli)\s+citat"
                          r"|\b(?:ogni|qualsiasi|i|gli|il)\s+(?:riferiment|rinvi|richiam)[oi]\s+(?:nel|nella|nello|nell['\u2019]|nei|negli)\s"
                          # "All'articolo 5 del decreto ..., i richiami agli articoli 9 e 10 del decreto legislativo ..."
                          r"|(?:^|[.;:]\s+)(?:All['\u2019]\s*articolo|Al\s+comma|Nell['\u2019]\s*articolo|Nel(?:la)?\s+(?:decreto|codice|testo|legge))\b"
                          r"[^;:]{0,200}?,?\s*(?:i|gli|il|ogni|qualsiasi)\s+(?:rinvi|richiam|riferiment)"
                          # "continuano ad applicarsi il regio decreto ... n. 511 ..., e i rinvii al codice di procedura penale ..."
                          r"|\bcontinuano\s+ad\s+applicarsi\b[^;]{0,250}?\be\s+i\s+(?:rinvii|riferimenti|richiami)\b", re.I)
_STATE_PLACE = re.compile(r"nell['\u2019]\s*ambito\s+della\s+provincia\s+autonoma\s+di\s+(trento|bolzano)", re.I)
_REFERENCES = re.compile(r"\b(?:riferiment|rinvi|richiam)[oi]\b|\bfa(?:nno)?\s+riferimento\b|\brinvian[oa]\b", re.I)
_CLAUSES = re.compile(r";\s+|\.\s+(?=[A-Z\u00ab\u201c\"(])|\n\s*(?:[a-z]{1,2}|\d{1,2})\)\s+")


def clause_of(t: str, target: str, said=None) -> str:
    """The clause of a redirect record's window that names the target (its number and year), the
    one nearest the reference (200 characters in): the window runs into the clauses around it.
    With said, a pattern, one that says it when any does."""
    m = re.match(r"[^:]+:(\d{4})[^;]*;([\w-]+)", target or "")
    if not m:
        return t
    year, num = m.groups()
    cuts = [0] + [x.end() for x in _CLAUSES.finditer(t)] + [len(t) + 1]
    found = [(a, b) for a, b in zip(cuts, cuts[1:])
             if re.search(r"(?<![\w.])" + re.escape(num) + r"(?!\w)", t[a:b]) and year in t[a:b]]
    if said:
        found = [(a, b) for a, b in found if said.search(t, a, b)] or found
    if not found:
        return t
    # the window starts 200 characters before the reference, or at the comma's start when the
    # reference is nearer: the clause across 200, else the last one before it, else the first after
    at = [ab for ab in found if ab[0] <= 200 < ab[1]] or [ab for ab in found if ab[1] <= 200][-1:] or found[:1]
    a, b = at[0]
    return t[a:b]


def state_scope(t: str):
    """The citing acts a state redirect clause covers, from its words: None for every act."""
    m = _STATE_PLACE.search(t)
    if m:
        return InRegion("provincia." + m.group(1).lower())
    if not _REFERENCES.search(t):
        return {"@not a redirect of references"}  # "L'articolo 4 del decreto-legge ... si intende riferito anche ai beni ..."
    if _STATE_GENERAL.search(t):
        return None
    if _STATE_LOCAL.search(t):
        return {"@a state act's references"}
    return None


# A state clause covers less than its whole act when its words say so: references to one body or
# thing that the act set up ("I riferimenti contenuti in atti normativi ed amministrativi alla
# Commissione Centrale per le Cooperative ..., di cui al decreto legislativo del Capo provvisorio
# dello Stato ... n. 1577", d.P.R. 78/2007, art. 4), to the provisions an amendment replaced ("le
# disposizioni normative che rinviano o comunque fanno riferimento a norme modificate o sostituite
# del Titolo III ...", d.lgs. 182/2021, art. 3: a repealed provision was not replaced), to the
# articles it lists ("i richiami agli articoli ((...)) 4 e 5-bis del decreto legislativo 8 agosto
# 1994, n. 490", d.lgs. 159/2011, art. 116) or to one comma ("Le leggi, i regolamenti ... che fanno
# riferimento al comma 7 dell'articolo 113 del decreto legislativo 18 agosto 2000, n. 267", d.P.R.
# 168/2010, art. 12)
_LAT = "|".join(sorted(F.refs.LATIN, key=len, reverse=True))
_REF_TAIL = re.compile(r"(?:\s+(?:contenut|operat|effettuat|fatt|presenti)\w*\s+(?:in|nel\w*|negli|nei|dal\w*|dagli|dai|da)\b[^,;]{0,80}?)?"
                       r"\s+(?:(?:alla|alle|allo|agli|ai|al|a)\b\s*|all['’]\s*)([^\W\d_]+)(\s+(?:[IVX]+|\d+)\b)?", re.I)
_PROVISION_WORD = re.compile(r"(?:legg[ei]|l|decret[oi]|d|r|dpr|dlgs|articol[oi]|art|artt|comm[ai]|disposizion[ei]|norm[ae]|normativa|"
                             r"test[oi]|codic[ei]|regolament[oi]|present[ei]|medesim[oaie]|stess[oaie]|citat[oaie]|predett[oaie]|"
                             r"suddett[oaie]|allegat[oi]|capo|titolo|sezione|parte|libro|tabell[ae]|provvediment[oi]|att[oi]|"
                             r"ordinamento|disciplina|regio|n|numer[oi]|letter[ae]|paragraf[oi]|punt[oi]|previgente|corrispondent[ei]|"
                             r"abrogat[oaie]|ex|quell[oaie]|cui|predett[oaie]|richiamat[oaie]|precedent[ei]|vigent[ei])", re.I)
_REPLACED_ONLY = re.compile(r"\b(?:norme|disposizioni|articoli)\b[^;]{0,120}?\b(?:modificat|sostituit)[eio]\b"
                            r"(?:\s+(?:o|e|ovvero)\s+(?:modificat|sostituit|integrat)[eio])?\s+(?:da|dal|dalla|dall['’]|dagli|dai|del|dei|delle)\b", re.I)
_ART_NUM = r"\d+(?:\s*[-‐]?\s*(?:" + _LAT + r")\b)?"
_ART_LIST = re.compile(r"\barticoli\s+((?:\(\(\.\.\.\)\)|\.\.\.|" + _ART_NUM + r")(?:\s*(?:,|\be\b|\.\.\.|\(\(\.\.\.\)\))?\s*(?:" + _ART_NUM
                       + r"|\.\.\.|\(\(\.\.\.\)\)))*)\s*,?\s+del(?:la|lo|l['’])?\s", re.I)
_ONE_COMMA = re.compile(r"\bcomma\s+(\d+)(?:\s*[-‐]?\s*(" + _LAT + r")\b)?\s*,?\s*(?:lettera\s+\w+\)\s*,?\s*)?(?:dell['’]\s*|del\s+)articolo\s+(\d+)"
                        r"|\barticolo\s+(\d+)(?:\s*[-‐]?\s*(?:" + _LAT + r")\b)?\s*,?\s*comma\s+(\d+)(?:\s*[-‐]?\s*(" + _LAT + r")\b)?", re.I)
_CITES = {}


def _num_at(t: str, target: str):
    """Where the clause names the target's number (beside its year), or None."""
    m = re.match(r"[^:]+:(\d{4})[^;]*;([\w-]+)", target or "")
    if not m:
        return None
    for x in re.finditer(r"(?<![\w.])" + re.escape(m.group(2)) + r"(?!\w)", t):
        if m.group(1) in t[max(0, x.start() - 60):x.end() + 60]:
            return x.start()
    return None


def state_narrow(t: str, target: str, d, comma):
    """What part of the target a state clause covers, when its words cover less than all of it:
    "@..." for nothing a repeal finding names, or a test of a finding's (d, target comma)."""
    at = _num_at(t, target)
    refs = [m for m in _REFERENCES.finditer(t) if at is None or m.start() < at]
    if not refs:
        return None
    tail = _REF_TAIL.match(t, refs[-1].end())
    if d is None and tail and not _PROVISION_WORD.fullmatch(tail.group(1)) and not (
            tail.group(2) and re.fullmatch(r"sezion[ei]", tail.group(1), re.I)):
        return "@a redirect of references to one body or thing"
    if _REPLACED_ONLY.search(t) and not re.search(r"\babrogat", t, re.I):
        return "@a redirect of replaced provisions only"
    if d is None and at is not None:
        lists = [m for m in _ART_LIST.finditer(t) if 0 <= at - m.end() <= 80]
        if lists:
            arts = {(int(n), F.refs.latin_rank(s)) for n, s in
                    re.findall(r"(\d+)(?:\s*[-‐]?\s*(" + _LAT + r")\b)?", lists[-1].group(1), re.I)}
            return lambda fd, fc: bool(fd) and (fd[0], fd[1]) in arts
    if d is not None:
        if comma:
            one = (comma[0], comma[1])
        else:
            one = None
            for m in _ONE_COMMA.finditer(t):
                if m.group(1) and int(m.group(3)) == d[0]:
                    one = parse_comma(m.group(1), m.group(2))
                elif m.group(4) and int(m.group(4)) == d[0]:
                    one = parse_comma(m.group(5), m.group(6))
                if one:
                    break
        if one:
            return lambda fd, fc: bool(fc) and (fc[0], fc[1]) == one
    return None


def cites(target: str) -> list:
    """The regional references to one target: [(citing act, d, target comma)]."""
    if not _CITES:
        _CITES[None] = []
        for p in sorted(glob.glob(os.path.join(region_refs.OUT, "*.findings.jsonl.gz"))):
            for line in gzip.open(p, "rt", encoding="utf-8"):
                f = json.loads(line)
                _CITES.setdefault(f["target"], []).append((f["citing"], f.get("d"), f.get("target_comma")))
    return _CITES.get(target, [])


def state_cure_scope(rec: list):
    """The citing acts a state redirect clause covers: its place and its words (state_scope), then
    the part of the act it names (state_narrow): the regional acts that cite that part. An act that
    cites the part and also another part of the same article is cured for both (the scope is a set
    of acts)."""
    target, d, comma, t = rec[3], rec[4], rec[5], rec[6] or ""
    cl = clause_of(t, target)
    s = state_scope(cl)
    if isinstance(s, set):
        return s
    narrow = state_narrow(cl, target, d, comma)
    if narrow is None:
        return s
    if isinstance(narrow, str):
        return {narrow}
    acts = {c for c, fd, fc in cites(target) if narrow(fd, fc) and (s is None or c in s)}
    return acts or {"@no regional reference to the part it names"}


def state_redirects(out_dir: str) -> int:
    """The state redirect clauses (tools/state/refs.py), put beside the regional ones as one file,
    so that a regional reference is cured by a state clause whose words cover it."""
    n = 0
    path = os.path.join(out_dir, "state.redirects.jsonl.gz")
    with gzip.open(path + ".tmp", "wt", encoding="utf-8") as o:
        for p in sorted(glob.glob(os.path.join(F.REFS, "*.redirects.jsonl.gz"))):
            for line in gzip.open(p, "rt", encoding="utf-8"):
                if line.strip():
                    o.write(line if line.endswith("\n") else line + "\n")
                    n += 1
    os.replace(path + ".tmp", path)
    return n


class InRegion:
    """The acts of one Region: a regional redirect clause covers its own Region's laws only."""

    def __init__(self, region: str):
        self.region = region

    def __contains__(self, key) -> bool:
        return region_of_key(key) == self.region

    def __eq__(self, other) -> bool:
        return isinstance(other, InRegion) and other.region == self.region


def region_of_key(key: str):
    m = (re.match(r"[a-z.]*?\.regionale\.([^:]+):", key or "") or re.match(r"legge\.statutaria\.([^:]+):", key or "")
         or re.search(r"\.(provincia\.[a-z]+):", key or "") or re.match(r"[a-z.]*?\.regione\.([^:]+):", key or ""))
    return m.group(1) if m else None


def cure_scope(rec: list):
    """The acts whose references a redirect clause covers. A state clause: state_cure_scope. A regional one: those of the acts it
    names as the place of the old references, or of its own Region's laws when it speaks of the laws or names no place; none of
    them ("@...") when the act redirected is the place itself ("ogni riferimento al catasto delle cave contenuto nella l.r.
    71/1997": the redirect is of something else than an act), only the repealer, or no reference is redirected."""
    key, target, t = rec[0], rec[3], rec[6] or ""
    region = region_of_key(key)
    if region is None:
        return state_cure_scope(rec)  # a state clause (state_redirects)
    if repealer_named(t, target, region):
        return {"@the repealer, not the act redirected"}
    clause = " ".join(clause_of(t, target, _MEANT).split())
    place = place_of(clause)
    if place is None:
        article = re.match(r"\W*(?:l['\u2019\u00b4]\s*|gli\s+)articol", clause, re.I) and not _OLD.search(clause)
        return {"@not a redirect of references"} if article else InRegion(region)  # "L'articolo 8, comma 47, ... deve intendersi riferito al progetto"
    again = next(join for first, join in _PLACES if first.match(place))  # "nella l.r. 6/1999 e nel r.r. 4/1998", with one preposition
    held = [_held_in(words, target, region) for words in again.split(place)]
    own = {"@no act redirected"} if target == key else {key}
    for i in reversed(range(len(held))):  # "nella tabella H e nell'art. 50 della legge regionale 1 luglio 1981, n. 34": parts of one act
        if held[i] == PART:
            held[i] = held[i + 1] if held[i + 1:] and isinstance(held[i + 1], set) else own
    if any("@no act redirected" in h for h in held if isinstance(h, set)):
        return {"@no act redirected"}
    return InRegion(region) if InRegion(region) in held else set().union(*held)


def place_of(clause: str):
    """The words of a regional clause that say where the old references stand, or None."""
    old = _OLD.search(clause)
    start = old.end() if old else 0  # a window may begin after "I riferimenti"
    end = _MEANT.search(clause, start)
    words = re.sub(r"\([^()]*\)", " ", clause[start:end.start() if end else len(clause)])
    stand = _STAND["[oi]" if not old or old.group(2) else old.group(1).lower()].search(words) or old and _RIGHT_AFTER.match(words)
    if stand:
        return _TO.split(words[stand.end():])[0]
    ahead = old and _AHEAD.search(re.sub(r"\([^()]*\)", " ", clause[:old.start()]))
    return ahead.group(1) if ahead else None


PART = "a part of an act that other words name"


def _held_in(words: str, target, region: str):
    """The acts that hold the references, as one place names them ("nella l.r. 6/1999", "nel decreto del Presidente della Regione 31
    gennaio 2012, n. 13"): their keys, "@..." for what is no act of a Region; the acts of the Region ("nelle leggi regionali"); or PART."""
    words = re.sub(rf"^(?:{_NEL}|{_DAL}|{_DEL}|{_AL})(?:{_WHOLE})?(?:(?:disposizioni|norme)\s+(?:{_DEL}|di\s+)(?=presente|quest|medesim|stess|{_PART}))?", "", words, flags=re.I)
    at, named = _acts_named(words, target, region)
    laws = _LAWS.match(words)
    # "nelle leggi regionali", "nelle disposizioni legislative ... di cui alla l.r. 3/2000", and not "nelle disposizioni della l.r. 6/1999"
    if laws and (at is None or words[laws.end():at].strip() and (not laws["rules"] or _RULES.search(words[:at]) or _OF_REGION.search(words[:at]))):
        if re.search(r"\bstatal[ei]\b|\bdello\s+Stato\b", words, re.I) and not _OF_REGION.search(words):
            return {"@a state act's references"}
        if laws["acts"] and re.match(r"\s+amministrativi\b", words[laws.end():], re.I) and not _RULES.search(words):
            return {"@administrative acts"}
        return InRegion(region)
    if named:
        return named
    if re.search(r"\b(?:medesim|stess)[oa]\b", words, re.I):
        return {target}  # "nella parte II del medesimo decreto"
    if re.search(rf"\b(?:presente|quest[oa]|{_PART})(?!\w)", words, re.I):
        return PART
    return {"@unread scope"} if re.match(r"(?:decreto|legge|regolamento|codice|testo\s+unico)\b|[dlr]\.", words, re.I) else InRegion(region)


def _acts_named(words: str, target, region: str) -> tuple:
    """Where a place names its first act, and the acts that it names one after the other ("nella l.r. 2/2010 e l.r. 12/2010", and not
    the last in "nella l.r. 2/2010, come modificata dalla l.r. 30/1998"), as _held_in gives them; (None, None) with no act."""
    patterns = (region_refs._REGUL_ACT, region_refs._REG_ACT, region_refs._PROV_ACT, _TN_NAMED, _ACT)
    m = min((m for m in (p.search(words) for p in patterns) if m), key=lambda m: m.start(), default=None)
    at, named = m and m.start(), set()
    while m:
        named.add(_act_of(m, words, target, region))
        after = _NEXT.match(words, m.end())
        m = after and next((m for m in (p.match(words, after.end()) for p in patterns) if m), None)
    return at, named or None


def _act_of(m, words: str, target, region: str) -> str:
    """The key of the act that a match of one of the patterns of _acts_named names, or "@..."."""
    k = when = number = None
    if m.re is _ACT:
        aid = _from_match(m)
        k, when, number = "@a state act's references", str(aid.year), str(aid.number)
    elif m.re is region_refs._REGUL_ACT:
        k, info = region_refs.regulation(m, region)
        when, number = info.split(":")[1].split(";")
    elif m.re is _TN_NAMED:
        k = trento_named(words, m.start()) if region == "provincia.trento" else None
    else:
        when, number = region_refs.when_number(m)
        k = _named_key(m, region)
    # the act redirected itself: by its key, or by its number and its year where the words give it no key
    same = re.match(r"[^:]+:(\d{4})[^;]*;([\w-]+)", target or "") if when and (k or "@")[0] == "@" else None
    if k and k == target or same and same.groups() == (when[:4], number):
        return "@no act redirected"
    return k or "@unread scope"


def _named_key(a, region: str):
    """The regional law a region_refs._REG_ACT match names, in the given Region."""
    when, number = region_refs.when_number(a)
    return region_refs.regional_key(region, when if "-" in when else None, when[:4], number)


_REPEALED_BY = re.compile(r"\babrogat[aoie]\s+(?:dall['\u2019]\s*(?:art\.|articolo)\s*\d+\s*(?:,\s*)?(?:della|del)?\s*|dall[ao]\s+|dal\s+|da\s+|con\s+(?:la\s+)?)", re.I)


def repealer_named(t: str, target: str, region) -> bool:
    """The clause names the target only as the repealer of what it redirects: "i riferimenti ... alla
    legge regionale 26 aprile 1990, n. 30, abrogata dalla l.r. 20/2001, contenuti nelle disposizioni della
    l.r. 6/1999 ... si intendono fatti alla struttura ... ai sensi della l.r. 20/2001 suddetta"."""
    if not region:
        return False
    for m in _REPEALED_BY.finditer(t):
        a = region_refs._REG_ACT.match(t, m.end())
        if a and _named_key(a, region) == target:
            return True
    return False


NOW = 0  # the year the corpus was read (set by main): a financial year is over when it is earlier
REPEALS = {"partial": {}, "conditional": {}, "provisions": set(), "kept_for": set()}  # load_repeals(), set by main
_TEXTS = {}


def comma_text(f: dict) -> str:
    """The words of the citing comma. Where a source gives two commi of an article the same id, the
    citing one is the one that holds the words the finding quotes around its reference, looked for
    in the text as the reader cleaned it; where neither or both do, nothing is guessed."""
    if f["citing"] not in _TEXTS:
        rec = F.refs.act_record(f["citing"])
        _TEXTS.clear()  # the findings come one citing act after the other
        texts = _TEXTS.setdefault(f["citing"], {})
        for a, c, t in (rec or {}).get("texts", []):
            if t not in texts.setdefault((a, c), []):
                texts[(a, c)].append(t)
    found = _TEXTS[f["citing"]].get((f.get("art_e"), f.get("comma_e")), [])
    if len(found) > 1:
        quoted = apart._squash(f.get("context"))
        found = [t for t in found if quoted and quoted in apart._squash(F.refs.clean(t))]
    return found[0] if len(found) == 1 else ""


def load_repeals(path: str = REPEAL_REVIEWS) -> dict:
    """The repeals that a reading of the source's note and of the repealing act found partial or conditional, by the law they name;
    the articles that go on applying, or wait for an event; and the laws kept for the references of certain acts, with each act."""
    out = {"partial": {}, "conditional": {}, "provisions": set(), "kept_for": set()}
    if os.path.exists(path):
        doc = json.load(open(path, encoding="utf-8"))
        for kind in ("partial", "conditional"):
            out[kind] = {r["target"]: r for r in doc.get(kind, [])}
        out["provisions"] = {(r["target"], tuple(r["article"])) for r in doc.get("provisions", [])}
        out["kept_for"] = {(r["target"], c) for r in doc.get("kept_for", []) for c in r["citing"]}
    return out


def repeal_in_doubt(f: dict) -> bool:
    """The source marks the law named as repealed, but its own note, or the act that repeals it, says
    that the repeal waits for an event that nothing dates, or leaves part of the law standing: the
    part the reference names (an article the note lists, the law as a whole, or any article when the
    note names a Title and no articles). The same for an article that waits for such an event or goes
    on applying, and for a law that the repealing act keeps for the references of the citing one."""
    if apart.repeal_in_doubt(f):  # a state provision: the reading of Normattiva's notes (data/state-repeal-reviews.json)
        return True
    if f["result"] not in ("act-repealed", "article-repealed", "comma-repealed"):
        return False
    if (f["target"], f["citing"]) in REPEALS.get("kept_for", ()):
        return True
    if f["d"] and (f["target"], tuple(f["d"][:2])) in REPEALS.get("provisions", ()):
        return True
    if f["result"] != "act-repealed":
        return False
    if f["target"] in REPEALS["conditional"]:
        return True
    part = REPEALS["partial"].get(f["target"])
    if part is None:
        return False
    return part.get("kept") is None or not f["d"] or list(f["d"][:2]) in part["kept"]


def status_tier(f: dict, tier: str) -> str:
    """A fault in a law whose source does not say whether it is still in force, or gives only its
    original text (a later law may have changed the citing words): reported apart. A fault whose
    provision the citing law itself repealed in another comma: own repeal. A fault on a law whose
    repeal the source's note or the repealing act makes partial or conditional: repeal in doubt. A
    fault in a budget law or a spending comma of years gone by: spent. A fault in a sentence that was
    read as having run its course: expired. A fault in a sentence that was read as naming the old law
    knowingly: named on purpose. Whether a sentence that sets a time to itself is over is asked last, so
    that one which only keeps an old law in force for a while is named on purpose."""
    if tier != "fault":
        return tier
    if f["result"] in ("act-repealed", "article-repealed", "comma-repealed") and own_clause(f):
        return "own repeal"
    a = F.refs.IX["acts"].get(f["citing"])
    if a is not None and a.status not in ("live", "repeal-listed"):
        return "status not given"
    if f["citing"] in ORIGINAL:
        return "original text"
    if repeal_in_doubt(f):
        return "repeal in doubt"
    if a is None:
        return tier
    text = comma_text(f)
    why = spent.spent(a.title, a.date, text, NOW)
    if why:
        f["spent"] = why
        return "spent"
    why = expired.ended(f, a, text, NOW)
    if why:
        f["expired"] = why
        return "expired"
    why = purpose.named(f, a, text)
    if why:
        f["purpose"] = why
        return "named on purpose"
    why = expired.for_a_time(f, a, text, NOW)
    if why:
        f["expired"] = why
        return "expired"
    return tier


def load_cures(state: str = F.CURES, regional: str = CURES) -> dict:
    """The readings of the redirect clauses: the state ones (data/state-cures.json) with the regional
    ones (data/region-cures.json) beside them, in the shape of tools/state/findings.py load_cures."""
    cures, more = F.load_cures(state), F.load_cures(regional)
    for part in ("clauses", "added", "general"):
        for k, v in more[part].items():
            cures[part][k].extend(x for x in v if x not in cures[part][k])
    cures["rows"].update(more["rows"])
    return cures


def load_reviews() -> dict:
    if not os.path.exists(REVIEWS):
        return {}
    doc = json.load(open(REVIEWS, encoding="utf-8"))
    return {F.review_key(dict(r, result=res)): r["verdict"] for res in GATED for r in doc.get(res, [])}


def main() -> None:
    global NOW
    region_refs.setup()
    F.REPEALER_HOOK = repealer
    NOW = int(max(F.refs.IX["acts"][k].date for k in region_refs.REG["acts"])[:4])
    REPEALS.update(load_repeals())
    apart.REPEALS = apart.load_repeals()
    expired.READ.update(expired.load())
    purpose.READ.update(purpose.load())
    repealing_acts.READ.update(repealing_acts.load())
    broken = repealing_acts.broken(F.refs.act_record)
    if broken:
        print("readings of a repealing act whose words do not stand in its clause, not used:", len(broken), "(data/region-repealing-acts.json)")
        print(*(json.dumps(e, ensure_ascii=False) for e in broken), sep="\n")
    NOTE_REGION.update(note_regions())
    dates = note_dates()
    for c in own_clauses():
        OWN_BY_CITING.setdefault(c[0], []).append(c)
    print(state_redirects(region_refs.OUT), "state redirect clauses read beside the regional ones")

    # the readings of the state redirect clauses (data/state-cures.json) hold for regional references too:
    # a clause read as covering the laws in general covers a regional law's reference, one read as
    # covering some state acts' references does not; a clause nobody read keeps its scope (cure_scope).
    # The regional clauses read one by one (data/region-cures.json) are judged the same way
    rows = F.run(F.refs.IX, region_refs.OUT, common.MODEL, load_reviews(), "R", lambda f: written(f, dates), GATED, "own repeal", status_tier,
                 cure_scope, readings=F.load_vigenza(), cure_readings=load_cures())
    unread = expired.to_read()
    if unread:
        print("sentences that may have run their course and that nobody has read:", len(unread), "(data/region-expired-reviews.json)")
        print(*unread, sep="\n")
    unread = purpose.to_read()
    if unread:
        print("sentences that may name an old law on purpose and that nobody has read:", len(unread), "(data/region-purpose-reviews.json)")
        print(*unread, sep="\n")
    unread = repealing_acts.to_read(rows, law_note)
    if unread:
        print(f"texts whose repealing act no note names and nobody has read: {len(unread)}, in {sum(n for *_, n in unread)} published faults (data/region-repealing-acts.json)")
        print(*(json.dumps(t, ensure_ascii=False) for t in unread), sep="\n")
    unread = in_force.to_read(rows, region_refs.REG)
    if unread:
        print(f"acts whose words on the day from which they count no rule reads, and nobody has read: {len(unread)}, in {sum(n for *_, n in unread)} published faults "
              "(data/region-in-force.json)")
        print(*(json.dumps(t, ensure_ascii=False) for t in unread), sep="\n")


if __name__ == "__main__":
    main()
