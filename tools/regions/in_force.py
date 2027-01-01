"""The day on which a regional act came into force.

An act repeals nothing before it is in force itself, which is some days after its date: "La presente legge entra in vigore il giorno successivo a quello
della sua pubblicazione nel Bollettino Ufficiale". A repeal counts from that day, or from a later one that a reading or the note gives
(region_findings.repealer; docs/regions.md).

  day(act)        the day. act: its record in the model
                    a day of the calendar, or so many days after the publication, as the act says of itself; one that waits for the publication of
                    something else ("dopo la pubblicazione dell'esito positivo dell'esame di compatibilità") counts from its own, since it cannot be earlier
                    the fifteenth day after the publication, where its text says nothing (art. 10 of the preliminary provisions of the Civil Code)
                    the publication, where its words are not held or give no day: it cannot be in force before
                    an act whose publication is not known counts as published on its date, since it was not published before
  unread(act)     what the act says of its day that no rule reads and nobody has read, or None: for a reading in data/region-in-force.json
  to_read(rows, index)  those of them from which published findings count (index: region_index.load())
  published(act)  the day of its publication, from the source's field, a note or the name of a file, or None
  READ            act -> its reading in data/region-in-force.json: a day that no rule tells, or the publication that the source does not give
"""
import collections
import datetime
import json
import os
import re

import common

DAYS = os.path.join(common.ROOT, "data", "region-in-force.json")
with open(DAYS, encoding="utf-8") as _f:
    READ = {e["act"]: e for e in json.load(_f)["acts"]}

_MONTHS = "|".join(common.MONTHS)
_DATE = rf"(\d{{1,2}}|primo)\s*(?:[°º]|\.?o\b|\.)?\s*(?:\(primo\)\s*)?({_MONTHS})\s+(\d{{4}})"  # "il 1.o gennaio 1964", "il 1. febbraio 2011"
_PUBLISHED = re.compile(r"(?:\bpubblicat\w+\s+(?:nel|sul)\s+(?:supplemento\s+al\s+)?(?:bollettino|b\.\s?u\.)|\bbollettino\b[^;]{0,40}?\spubblicato\s+il\b)"
                        rf"[^;]{{0,80}}?\b(?:{_DATE}|(\d{{1,2}})[-/.](\d{{1,2}})[-/.](\d{{4}}))", re.I)
_LATEST = 150  # days; a later day of publication is a slip of the source, and so is one before the act
_SOON = 45  # a slip of the year alone, where the day and the month come so soon after the act: 18 October 2024 for l.r. Umbria 13/2023, of 16 October

_ENTERS = re.compile(r"\bentr(?:a|ano|erà|era['’]?|eranno)\s+i[nl]\s*vigore\b", re.I)
_END = re.compile(r"\.\s+(?=(?-i:[A-ZÈ]))|;\s")
_LAW = (r"l[ae]\s+present[ea]\s+legge|(?<!\bd[ai]\s)questa\s+legge|il\s+presente\s+testo\s+unico"
        r"|la\s+legge(?:\s+regionale)?(?=\s+è\s+dichiarata\s+urgente)|la\s+presente(?:\s+regionale)?(?=\s+(?:entra|è\s+dichiarata)\b)")
_OTHER = r"(?:[il]{2}\s+present[ei]|questo)\s+(?:regolamento|decreto|provvedimento|testo\s+unico|statuto)|il\s+regolamento"
_RULES_OF = (r"le\s+(?:disposizioni|norme)\s+(?:di\s+cui\s+al|contenute\s+nel|previste\s+dal|recate\s+dal|del)(?:la\s+presente\s+legge|\s+presente\s+regolamento)(?=\s+entr)"
             r"|ess[ao](?=\s+(?:entr|(?:è|e['’])\s+dichiarat))")
_ITSELF = {True: re.compile(rf"\b(?:{_LAW}|{_RULES_OF})\b", re.I), False: re.compile(rf"\b(?:{_OTHER}|{_RULES_OF})\b", re.I)}
_URGENT = re.compile(r"\s+(?:regionale\s+)?(?:è|e['’]?|viene)\s+dichiarat[ao]\s+urgente\b", re.I)
_QUOTED = re.compile(r"(?:[«“]|:\s*\")\s*(?:Art[^«»“”\"]{0,60})?(?:\d+\.?\s*)?$", re.I)  # «Art. 5 (Entrata in vigore) La presente legge entra ...»

_CALENDAR = re.compile(rf"\W*(?:a\s+(?:decorrere|partire|far\s+data)\s+|con\s+)?(?:il|dal|d?all['’]|l['’]|in\s+data|alla\s+data\s+del)?\s*"
                       rf"(?:giorno\s+)?{_DATE}", re.I)
_NTH = {"quinto": 5, "decimo": 10, "quindicesimo": 15, "ventesimo": 20, "trentesimo": 30, "quarantacinquesimo": 45, "sessantesimo": 60, "novantesimo": 90,
        "centoventesimo": 120, "centottantesimo": 180}
_MANY = {"cinque": 5, "dieci": 10, "quindici": 15, "venti": 20, "trenta": 30, "quarantacinque": 45, "sessanta": 60, "novanta": 90, "centoventi": 120,
         "centottanta": 180}
_COUNTED = re.compile(rf"\b(?:({'|'.join(_NTH)}|\d+)[°º]?\s+giorno|({'|'.join(_MANY)}|\d+)\s+giorni)\b", re.I)
_DAY_AFTER = re.compile(r"\W*(?:a\s+(?:decorrere|partire)\s+)?(?:(?:il|nel|dal|in)\s+)?(?:primo\s+)?giorno\s+(?:immediatamente\s+)?"
                        r"(?:\w*c+es\w*|seguente|dopo)\b(?!.*\b(?:mese|anno)\b)|\W*dopo\s+la\b", re.I | re.S)  # "succesivo", "uccessivo"
_THAT_DAY = re.compile(r"(?:\W|(?:a|decorrere|partire|far|data|con|decorrenza|contestualmente|il|lo|in|nel|nello|dal|dalla|dallo|al|alla|all|atto|giorno|momento"
                       r"|stesso|stessa|medesimo|medesima|quello|di|del|della|dell|cui|è|avviene|sua|la|presente|legge|regolamento)\b)*", re.I)  # "il giorno della sua"
_LEFT_OUT = re.compile(r"\W*(?:omissis\b.*)?", re.I | re.S)  # "(Omissis). Allegato A. (Omissis)."
_ON_IT = re.compile(r"\bdichiarazion\w+\s+(?:d['’]\s*|di\s+)urgenza\b|^\W*(?:urgenza|entrata\s+in\s+vigore)\W*$", re.I)

# "questa legge si applica dal 1° gennaio 2016": it is in force before, and repeals nothing until then
_AS_A_WHOLE = (r"(?:le\s+(?:disposizioni|norme)|gli\s+effetti|l['’]\s*efficacia(?:\s+delle\s+disposizioni)?)\s+"
               r"(?:di\s+cui\s+al|contenute\s+(?:nel|in)|previste\s+dal|del|di)"
               r"(?:la\s+presente\s+legge|\s+questa\s+legge|\s+(?:presente|questo)\s+(?:regolamento|decreto))")
_APPLY = (r"(?:si\s+applic(?:a|ano|herà|heranno)|trov(?:a|ano|erà|eranno)\s+applicazione|(?:ha|hanno|avrà|avranno)\s+(?:effetto|efficacia)"
          r"|decorr(?:e|ono|erà|eranno)|acquist(?:a|ano|erà|eranno)\s+efficacia)")
_FROM = r"(?:a|con)\s+(?:decorrere|partire|far\s+(?:data|tempo)|decorrenza|effetto)\s+"
_WHEN = r"((?:dal|dopo|decors|al\s+momento|con\s+l)[^.;]*)"
# the day stands after the verb, or after what the law applies to: "si applica a tutte le opere pubbliche ..., a decorrere dalla data di"
_APPLIES = {law: re.compile(rf"\b(?:{itself}|{_AS_A_WHOLE})\s+{_APPLY}\s+(?:(?:{_FROM})?|[^.;]{{1,400}}?\b{_FROM}){_WHEN}", re.I)
            for law, itself in ((True, _LAW), (False, _OTHER))}
# "entrerà in vigore il giorno successivo a quello della sua pubblicazione, avendo effetto dal 15 giugno 2018"
_AND_APPLIES = re.compile(rf"\b(?:sue\s+(?:disposizioni|norme)\s+{_APPLY}|(?:avendo|con|ha|avrà)\s+(?:effetto|efficacia))\s+(?:{_FROM})?{_WHEN}"
                          r"|\bsua\s+(?:applicazione|efficacia)\b[^.;]{0,160}?\b(?:differit|rinviat|sospes|subordinat|condizionat)\w+([^.;]*)", re.I)
_SINCE_IN_FORCE = re.compile(r"dalla\s+(?:sua\s+)?data\s+(?:di|della\s+sua)\s+entrata\s+in\s+vigore"
                             r"(?:\s+(?:dell[ao]\s+(?:stess|medesim)\w+|(?:della\s+presente|di\s+questa)\s+legge|(?:del\s+presente|di\s+questo)\s+(?:regolamento|decreto)))?"
                             r"\s*(?:,|$)", re.I)


def _days(day: str, n: int) -> str:
    return (datetime.date.fromisoformat(day) + datetime.timedelta(days=n)).isoformat()


def _date(day: str, month: str, year: str):
    return common.date_it("1" if day.lower() == "primo" else day, month, year)


def published(act: dict):
    if "pub" in READ.get(act["key"], ()):
        return READ[act["key"]]["pub"]
    found = ["-".join(x.zfill(2) for x in (act.get("pub") or "").split("-"))]  # "1977-04-8" (Toscana)
    notes = [n for n in act.get("notes") or [] if n.startswith("Pubblicat")]  # and not "avviso di rettifica pubblicato nel B.U."
    for words in (act.get("status_note") or "", *notes, *(f["name"] for f in act.get("files") or [] if isinstance(f, dict))):
        m = _PUBLISHED.search(words)
        found.append(m and (_date(*m.groups()[:3]) if m[1] else f"{m[6]}-{m[5].zfill(2)}-{m[4].zfill(2)}"))
    date = datetime.date.fromisoformat(act["date"])
    for year, latest in ((None, _LATEST), (date.year, _SOON), (date.year + 1, _SOON)):
        for day in filter(None, found):
            try:
                out = datetime.date.fromisoformat(f"{year}{day[4:]}" if year else day)
            except ValueError:
                continue
            if 0 <= (out - date).days <= latest:
                return out.isoformat()
    return None


def _own_words(act: dict):
    """What the act says after "entra in vigore" of itself: in its last comma that does, or else in the formula at its end (Puglia closes every law with the
    same one). "" where that comma is left out, or the act is only declared urgent; None where there is none."""
    itself = _ITSELF[act["key"].startswith("legge")]
    for article in [*reversed([a for part in act["parts"] for a in part["articles"]]), {"c": [{"t": t} for t in act.get("closing") or []]}]:
        commi = [c.get("t") or "" for c in article["c"]]
        for text in reversed(commi):
            said = [m for m in itself.finditer(text) if not _QUOTED.search(text[max(0, m.start() - 80):m.start()])]
            for m in said:
                enters = _ENTERS.search(text, m.end(), m.end() + 420)
                if enters and not _END.search(text, m.end(), enters.start()):
                    return _END.split(text[enters.end():enters.end() + 300])[0]
            if any(_URGENT.match(text, m.end()) for m in said):
                return ""
        if _ON_IT.search(article.get("h") or "") and all(_LEFT_OUT.fullmatch(t) for t in commi):
            return ""
    return None


def _by_hand(act: dict):
    """The day of a reading. The words that it rests on must stand in the clause."""
    read = READ.get(act["key"], {})
    if "clause" in read and not any([a.get("e"), c.get("e")] == read["clause"] and read["words"] in " ".join(c["t"].split())
                                    for part in act["parts"] for a in part["articles"] for c in a["c"]):
        raise ValueError(f"{DAYS}: the clause of {act['key']} does not say so")
    return read.get("in_force")


def _after_publication(words: str):
    """How many days after the publication, as the words say; None where they do not tell."""
    before = words[:words.lower().find("pubblicazion")] if "pubblicazion" in words.lower() else ""
    n = _COUNTED.search(before)
    if n:
        said = (n[1] or n[2]).lower()
        return _NTH.get(said) or _MANY.get(said) or int(said)
    return 1 if _DAY_AFTER.match(before) else 0 if before and _THAT_DAY.fullmatch(before) else None


def day(act: dict) -> str:
    read = _by_hand(act)
    if read:
        return read
    out = published(act) or act["date"]
    words = _own_words(act)
    given = act.get("in_force") or ""
    if not words and act["date"] <= given <= _days(act["date"], _LATEST):
        return given
    if words is None:
        return _days(out, 15) if any(a["c"] for p in act["parts"] for a in p["articles"]) else out
    fixed = _CALENDAR.match(words)
    if fixed:
        return max(_date(*fixed.groups()) or "", out)
    return _days(out, _after_publication(words) or 0)


def _waits(act: dict, when: str) -> bool:
    """Whether these words on the day from which an act applies name one that day() does not give. A day before the publication reaches back: nothing waits."""
    fixed = re.search(_DATE, when, re.I)
    return not _SINCE_IN_FORCE.match(when) and (not fixed or (published(act) or act["date"]) <= (_date(*fixed.groups()) or "") != day(act))


def unread(act: dict):
    """What an act says of the day from which it counts that no rule reads and nobody has read: its words on the entry into force, or on a later day from
    which it applies as a whole. None where nothing is left to read."""
    if "in_force" in READ.get(act["key"], ()):
        return None
    words = _own_words(act)
    if words:
        then = _AND_APPLIES.search(words)
        if then and _waits(act, then[1] or then[2]) or not _CALENDAR.match(words) and _after_publication(words) is None:
            return " ".join(words.split())
    for text in (c.get("t") or "" for part in act["parts"] for a in part["articles"] for c in a["c"]):
        m = _APPLIES[act["key"].startswith("legge")].search(text)
        if m and not _QUOTED.search(text[max(0, m.start() - 80):m.start()]) and _waits(act, m[1]):
            return " ".join(m[0].split())
    return None


def to_read(rows, index: dict) -> list:
    """[(act, its words, the number of published findings that count from its day)]"""
    n = collections.Counter(f["repealer"] for f in rows if f["tier"] == "fault" and f["repealer"] in index["unread"]
                            and f["repeal_date"] == index["in_force"].get(f["repealer"]))
    return [(act, index["unread"][act], k) for act, k in sorted(n.items())]
