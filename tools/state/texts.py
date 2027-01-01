"""Text checks on every live state act: impossible dates, deadlines already
passed when the act was published, repeated words and repeated groups of words.

  python3 -I tools/state/texts.py [--jobs 4] [--only 1993]

The finders are those of the codes (tools/textchecks.py), so the Lean
definitions in ItLaw/Checks/Text.lean decide the same way. Read: the commi in
force of every live act (not Normattiva's editorial notes, not repeal stubs,
not the preamble) and the article headings. In a comma that rewrites another
text (tools/commi.py amends_other_text) a deadline is read only in the new
words (textchecks.blank_old_words), and always against the date of the act
that contains the comma: the date the words were published. Tables, budget
schedules and lists, which Normattiva gives as plain lines, are left out
(tabular, listed): their repeated column headings and split cells are layout.

Writes data/model/state/texts/<window>.jsonl.gz: one candidate per line,
{"kind": "date"|"deadline"|"repeat"|"repeat-group", "fault": bool, ...}. Only the faults are written; the
counts say how many candidates there were.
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
import index as ixm  # noqa: E402
import putoff  # noqa: E402
from refs import _TREATY_ACT  # noqa: E402
from commi import amends_other_text  # noqa: E402
from textchecks import (_SMALL, _TABLE, REDUPLICATIONS, blank_old_words, date_valid, find_dates, find_deadlines, find_groups,  # noqa: E402
                        find_repeats, group_is_fault, growing_list, repeat_is_fault)

ROOT = os.path.dirname(os.path.dirname(HERE))
MODEL = os.path.join(ROOT, "data", "model", "state")
OUT = os.path.join(MODEL, "texts")
IX = None


def strip_brackets(t: str) -> str:
    """Normattiva's amendment brackets "((" "))" out, same length: a place in the result is the same
    place in the text, and the layout is judged on the text (tabular), where the blanks left by the
    brackets, or by the old words of an amendment, are no column gap."""
    return t.replace("((", "  ").replace("))", "  ")


# a note on a later change that Normattiva prints after a rule of dashes inside a table or an annex,
# where parse.py keeps the text in one piece: its words are the editor's and not the law's
_UPDATE_NOTE = re.compile(r"(?<!-)-{4,}\s*AGGIORNAMENTO\s*\(\d+")


def own_words(t: str) -> str:
    """The text up to Normattiva's update notes."""
    m = _UPDATE_NOTE.search(t)
    return t if m is None else t[:m.start()]


# a table flattened into text: column gaps, dot leaders, rules, bars
_COLUMNS = re.compile(r"\|[^|\n]*\||[ \t\xa0]{3,}|\.{4,}|(?:\.\s){3,}|[_=|]{3,}|-{3,}")


def tabular(t: str, start: int, end: int) -> bool:
    """A candidate read off a table or a list rather than a sentence: a date or a
    word pair across a line break, a line with column gaps or leaders, or a short
    line among several (one cell per line). Normattiva gives tables, budget
    schedules and lists of names as plain lines; a repeated column heading
    ("Conto Conto Conto") or a day in one cell and a month in the next is the
    layout, not the drafter."""
    if "\n" in t[start:end]:
        return True
    a = t.rfind("\n", 0, start) + 1
    b = t.find("\n", end)
    b = len(t) if b < 0 else b
    line = t[a:b]
    if _COLUMNS.search(line):
        return True
    return len(line.strip()) < 60 and t.count("\n") >= 2


_WORDS = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]+")


# a capital word and the same word in lower case at the head of a line: a species name in a list
# ("Anguilla anguilla", "Rupicapra rupicapra"); a word of the language there is a slip ("Della della")
_FUNCTION_WORDS = {"alla", "alle", "agli", "allo", "dalla", "dalle", "dagli", "dallo", "della", "delle", "degli",
                   "dello", "nella", "nelle", "negli", "nello", "sulla", "sulle", "sugli", "sullo", "sono", "come",
                   "ogni", "anche", "questo", "questa", "questi", "queste", "quale", "quali", "dopo", "entro", "fino",
                   "tutti", "tutte", "essere", "stato", "stata", "presso", "verso", "senza", "ovvero", "oppure",
                   "nonche", "inoltre", "qualora", "quando", "mentre", "prima", "sempre", "ciascun", "ciascuna"}


def species(t: str, r: dict) -> bool:
    """... or the pair alone in brackets after a common name: "starna (perdix perdix)"."""
    w1, w2 = r["w1"], r["w2"]
    s, e = r["span"]
    if (len(w1) >= 4 and t[max(0, s - 1):s] == "(" and t[e:e + 1] == ")" and w1.lower() == w2
            and w1.lower() not in _FUNCTION_WORDS):
        return True
    return (len(w1) >= 4 and w1[:1].isupper() and w1[1:] == w1[1:].lower() and w2 == w1.lower()
            and not r["sep"].strip() and w1.lower() not in _FUNCTION_WORDS)


# a form with blanks: "Il/la sottoscritto/a nato/a il a cittadino/a residente in in possesso": the
# blank between the two words is left out of the text
_GENDER_SLASH = re.compile(r"\w/(?:a|e|i|la|le)\b")


# old reduplications the codes do not use: "visita tratto tratto i poderi" (from time to time)
_OLD_REDUPLICATIONS = {"tratto"}


def blank_form(t: str, r: dict) -> bool:
    s = r["span"][0]
    return len(_GENDER_SLASH.findall(t, max(0, s - 200), s)) >= 2


def listed(t: str, r: dict) -> bool:
    """A repeated word that is a list, a heading or a table read row by row: both
    words capitalised ("Conto Conto", "Primula Primula", "VI VI"), an acronym and
    the word ("la SE se"), the same word a third time ("Lagopus lagopus lagopus"),
    or a pair next to another pair ("invertebrati invertebrati acquatici acquatici":
    two columns with the same headings)."""
    w1, w2 = r["w1"], r["w2"]
    if w1[:1].isupper() and w2[:1].isupper():
        return True
    if len(w1) >= 2 and w1.isupper() and not w2.isupper():
        return True
    s, e = r["span"]
    before = _WORDS.findall(t[max(0, s - 60):s])[-2:]
    after = _WORDS.findall(t[e:e + 60])[:2]
    low = w1.lower()
    if (before and before[-1].lower() == low) or (after and after[0].lower() == low):
        return True
    return ((len(after) == 2 and after[0].lower() == after[1].lower())
            or (len(before) == 2 and before[0].lower() == before[1].lower()))


# a cell that opens with a capital after a word that carries meaning: "grezze Ceneri", "tecnico Vice dirigente"
_NEW_CELL = re.compile(r"(?<![\w'’])([^\W\d_][\w'’]*)[ \t\xa0]+[A-ZÀ-Ý]")
# ... but not "del presente Protocollo", "la citata Convenzione"
_BEFORE_A_NAME = re.compile(r"(?:(?:present|citat|dett|stess|predett|suddett|medesim|competent|relativ|rispettiv)[oaie]|"
                            r"fu|d['’]un[ao]?)$", re.I)
# a table that numbers its columns, run into one line: "(colonna 1) (colonna 2)"
_COLUMN_NUMBER = re.compile(r"\(colonna\s+\d", re.I)
_CAPITAL_END = re.compile(r"(?:^|\s|['’])[A-ZÀ-Ý][^\W\d_]+$")
_TWICE = re.compile(r"\b([^\W\d_]{2,})[ \t\xa0]+\1\b", re.I)


def group_layout(t: str, r: dict) -> bool:
    """A group of words written twice by the layout and not by the drafter: names in capitals one after
    the other ("Ministero dell'industria Ministero dell'industria"), the head of a line below the first
    (two columns read across: "per il Governo della per il Governo della"), a group that runs over two cells
    ("Sostanze grasse grezze Ceneri grezze Ceneri insolubili"), a name and a longer one that starts with it
    ("Marina di Massa di Massa Carrara"), or a pair next to another word or group written twice ("dalla
    notifica dalla notifica della direttiva della direttiva")."""
    if r["w1"][:1].isupper() and r["w2"][:1].isupper():
        return True
    if any(m.group(1)[:1].islower() and m.group(1).lower() not in _SMALL and not _BEFORE_A_NAME.match(m.group(1))
           for m in _NEW_CELL.finditer(r["w1"])):
        return True
    s, e = r["span"]
    if "\n" in t[:s] and not t[t.rfind("\n", 0, s) + 1:s].strip():
        return True
    if _CAPITAL_END.search(r["w2"]) and re.match(r"[ \t\xa0]+[A-ZÀ-Ý][^\W\d_]", t[e:e + 6]):
        return True
    a, b = max(0, s - 100), min(len(t), e + 100)
    if _TABLE.search(t, max(0, s - 80), min(len(t), e + 80)) or _COLUMN_NUMBER.search(t, a, b):
        return True
    for near in (t[a:s], t[e:b]):
        if find_groups(near) or any(m.group(1).lower() not in REDUPLICATIONS for m in _TWICE.finditer(near)):
            return True
    # the group once more on either side: a third column
    w = r["w1"].lower()
    return t[a:s].rstrip().lower().endswith(w) or t[e:b].lstrip().lower().startswith(w)


# the pair ends its line and the text goes on: a row of a table. The break Normattiva puts before an
# amended passage ("\n((") is no row
_ROW_END = re.compile(r"[ \t\xa0]*\n(?!\s*\(\()\s*\S")
_RELATIVE = re.compile(r"\b(?:che|chi)\s+$", re.I)
# the sentence, or its part, ends with the second copy: the item of a list did not grow
_STOPS = re.compile(r"\s*(?:[,;:.)\"»]|$)")
# "Ragioneria generale dello Stato dello stato di previsione": an office of the State, then the budget estimates
_ESTIMATES = re.compile(r"\s+di\s+previsione\b", re.I)


def repeated_groups(t: str, raw: str) -> tuple:
    """The groups of words written twice in a comma (t, cleaned; raw, the same places as the source gives
    them): the slips, and those left out of the count because the words can be right: the item of a list
    and the start of the next, longer one (textchecks.growing_list), or a relative clause and the verb after it ("ogni
    Stato che diviene parte del Protocollo diviene parte del Protocollo come modificato")."""
    slips, lists = [], []
    for r in find_groups(t):
        s, e = r["span"]
        if any(x == " " and not (y.isspace() or y in "()") for x, y in zip(t[s:e], raw[s:e])):
            continue  # 'dopo le parole "..." le parole "..."': the old words between the two are blanked
        if (not group_is_fault(r["w1"], r["sep"], r["w2"]) or tabular(raw, s, e) or group_layout(t, r)
                or r["w1"].lower().split() == ["dello", "stato"] and _ESTIMATES.match(t, e)
                or _ROW_END.match(raw, e) or _QUOTED_ERROR.search(t, max(0, s - 80), s) or _OLD_END.match(t, e)):
            continue
        grows = growing_list(r["w1"]) and not _STOPS.match(t, e)
        (lists if grows or _RELATIVE.search(t, max(0, s - 8), s) else slips).append(r)
    return slips, lists


# the text quotes a mistake it corrects ("errata indicazione del termine del 31
# novembre", "dove e' scritto: ... leggasi")
_QUOTED_ERROR = re.compile(r"errat[aoie]\b|(?:dove|ove)\s+(?:e'|è)\s+scritto|leggasi|si\s+legga", re.I)
# a date ending the words an amendment replaces: '... entro il 31 dicembre 2007." sono soppresse'
_OLD_END = re.compile(r"[^\"“”«»]{0,300}?[\"”»]\s*,?\s*(?:ovunque\s+ricorr\w+\s*,)?\s*(?:sono|è|e'|vengono|viene)\s+"
                      r"(?:sostituit|soppress|abrogat)", re.I)
# a participle right before "entro": the date says when something was done, not by when it must be
# ("richieste presentate entro il", "mutui concessi entro il", "rendiconto chiuso entro il")
_DONE_BY = re.compile(r"(\S+)\s+(?:gia['’]\s+)?((?:[a-zà-ù]{2,}(?:at|ut|it|ss|ns|us|ot)|chius|pres|mess|post|assunt|prodott)[oaie])\s+$",
                      re.I)
# the same with the doer between: "istanze ... - approvate dal comitato ex articolo 23 della legge
# 17 febbraio 1982, n. 41 entro il 31 dicembre 1999 -"
_DONE_BY_AGENT = re.compile(r"(\S+)\s+(?:gia['’]\s+)?((?:[a-zà-ù]{2,}(?:at|ut|it|ss|ns|us|ot)|chius|pres|mess|post|assunt|prodott)[oaie])"
                            r"\s+(?:da|dal|dalla|dallo|dai|dagli|dalle|dall['’])\s*[^;:()\"“”«»]{1,120}?\s+$", re.I)
_AUX = re.compile(r"(?:e'|è|sono|sia|siano|viene|vengono|venga|vengano|essere|stat[oaie]|sar[aà]|saranno|deve|devono|"
                  r"dovr[aà]|dovranno|debbono)$", re.I)
# a text made elsewhere and annexed: a treaty, an agreement, a collective contract
_FOREIGN_PART = re.compile(r"\b(?:accord[oi]|convenzion[ei]|trattat[oi]|protocoll[oi]|intesa|atti\s+finali|"
                           r"scambio\s+di\s+note|statuto|contratto)\b", re.I)


# "gia' concessa dalla regione, entro il", "iniziative gia' assunte entro il", "imprese che si sono
# costituite entro il": something already done by that date
_ALREADY = re.compile(r"(?:\bgia['’]\s+(?:stat[oaie]\s+)?|\bsi\s+(?:sono|e'|è)\s+)[a-zà-ù]+[oaie]\b[^;:]{0,80}$", re.I)


# the date, then a verb in a past or perfect mood: "entro il 5 agosto 1926 siansi iscritti"
_PAST_AFTER = re.compile(r"\d{1,2}[°º]?\s+[a-z]+\s+\d{4}(?:-[IVX]+)?\s*,?\s+(?:si\s+|vi\s+)?(?:(?:siansi|abbiano|abbia|fossero|fosse|"
                         r"avessero|avesse|erano|era|avevano|aveva|furono|fu|hanno|ha)\s+(?:stat[oaie]\s+)?|(?:siano|sia)\s+stat[oaie]\s+)"
                         r"[a-zà-ù]{2,}(?:at|ut|it|tt|ss|ns|us|ot|st)[oaie]\b", re.I)


# "personale assunto ed immesso, in applicazione del medesimo articolo 12, nei ruoli speciali ad
# esaurimento entro il": the people who had been given a post by that date
_STAFF_BY = re.compile(r"\bpersonale\s+(?:gia['’]\s+)?(?:(?:assunto|immesso|inquadrato|nominato|trasferito)(?:\s+ed?\s+)?)+"
                       r"[^;:]{1,160}$", re.I)


def done_by(t: str, start: int) -> bool:
    """The date says when something was done, not by when it must be."""
    e = t.rfind("entro", max(0, start - 40), start)
    if e < 0:
        e = t.rfind("oltre", max(0, start - 40), start)
    if e < 0:
        return False
    if _ALREADY.search(t, max(0, e - 120), e) or _STAFF_BY.search(t, max(0, e - 240), e):
        return True
    if _PAST_AFTER.match(t, start):
        return True  # "purche' entro il 5 agosto 1926 siansi iscritti": a condition on what was done
    m = _DONE_BY.search(t, max(0, e - 80), e) or _DONE_BY_AGENT.search(t, max(0, e - 160), e)
    return bool(m) and not _AUX.match(m.group(1)) and not m.group(2).lower().startswith("interess")


def foreign(act: dict, pi: int) -> bool:
    """An annex whose text another body made, at its own date: a treaty a law
    ratifies, an agreement or contract a decree makes binding. Its deadlines run
    from that text's date, not from the act's."""
    if pi == 0:
        return False
    return bool(_TREATY_ACT.match(act.get("title") or "") or _FOREIGN_PART.search(act["parts"][pi].get("name") or ""))


# ... and the four tax texts of 2024-2025 whose title does not say so
_COMPILED = re.compile(r"\btesto\s+unico\s+(?:(?:delle|dei|degli)\s+(?:leggi|disposizioni|norme)|delle\s+sanzioni\s+tributarie|"
                       r"dei\s+tributi\s+erariali|della\s+giustizia\s+tributaria|in\s+materia\s+di\s+versamenti)\b", re.I)


def compiled(act: dict) -> bool:
    """A testo unico that gathers the laws in force: it restates their deadlines as they were
    ("devono presentare, entro il 31 ottobre 1947, la relativa dichiarazione" in a 1950 text)."""
    return bool(_COMPILED.search(act.get("title") or ""))


def commi_read(art: dict) -> list:
    """The commi of an article that are in force, with their words."""
    return [(c, c.get("t") or "") for c in art.get("c", []) if not c.get("note") and not c.get("x")]


def parsed(line: str) -> dict:
    """The act of a line of the model, with what other sources say of it (the regional tools put their own in its place)."""
    return putoff.marked(json.loads(line))


def process(job) -> tuple:
    path, out = job
    win = os.path.basename(path)[:-len(".jsonl.gz")]
    stats = {}
    with gzip.open(path, "rt", encoding="utf-8") as f, gzip.open(out + ".tmp", "wt", encoding="utf-8") as o:
        for line in f:
            act = parsed(line)
            key = act.get("key")
            a = IX["acts"].get(key) if key else None
            if a is None or a.status not in ("live", "repeal-listed") or IX.get("src", {}).get(key, win) != win:
                continue
            act_date = tuple(int(x) for x in (act.get("date") or "0-0-0").split("-"))
            for pi, part in enumerate(act["parts"]):
                for art in part["articles"]:
                    if art.get("x"):
                        continue
                    texts = [("heading", art.get("h") or "", None)] if art.get("h") else []
                    texts += [("text", words, c) for c, words in commi_read(art)]
                    for where, raw, c in texts:
                        raw = own_words(raw)
                        t = strip_brackets(raw)
                        if len(t) != len(raw):
                            raw = t  # a regional cleaning that takes characters out: its text has no brackets
                        if not re.search(r"\d|[A-Za-z]", t):
                            continue
                        amends = where == "text" and amends_other_text(t)
                        if amends:
                            # only the new text: the words it replaces are the other act's
                            t = blank_old_words(t)
                        base = {"act": key, "part": pi, "article": art.get("n"), "art_e": art.get("e"),
                                "comma": c.get("n") if c else None, "where": where}
                        for d in find_dates(t):
                            s0 = d["span"][0]
                            if (tabular(raw, *d["span"]) or re.search(r"\d\s$|\bn\.\s*$", t[max(0, s0 - 4):s0])
                                    or d["surface"].startswith("00") or _QUOTED_ERROR.search(t, max(0, s0 - 80), s0)
                                    or _OLD_END.match(t, d["span"][1])):
                                # a cell, a number split by a space ("1 0 marzo"), a number ("circolare n. 36
                                # dicembre 2013"), a blank day ("00/01/1953"), a quoted mistake, old words
                                continue
                            ok = date_valid(d["day"], d["month"], d["year"])
                            row = dict(base, kind="date", fault=not ok, day=d["day"], month=d["month"],
                                       month_word=d["month_name_raw"], year=d["year"], surface=d["surface"],
                                       context=t[max(0, d["span"][0] - 120):d["span"][1] + 80])
                            if not ok:
                                o.write(json.dumps(row, ensure_ascii=False) + "\n")
                            stats["date" + (":fault" if not ok else "")] = stats.get("date" + (":fault" if not ok else ""), 0) + 1
                        if where == "text":
                            for d in find_deadlines(t):
                                if (tabular(raw, *d["span"]) or foreign(act, pi) or compiled(act) or _OLD_END.match(t, d["span"][1])
                                        or done_by(t, d["span"][0]) or d["clause"].upper() == d["clause"]):
                                    # ... or a clause all in capitals: an old act's title in a list
                                    continue
                                ok = date_valid(d["day"], d["month"], d["year"])
                                expired = ok and (d["year"], d["month"], d["day"]) < act_date
                                if expired:
                                    o.write(json.dumps(dict(base, kind="deadline", fault=True, day=d["day"], month=d["month"],
                                                            year=d["year"], act_date=list(act_date), surface=d["surface"],
                                                            clause=d["clause"][:600]), ensure_ascii=False) + "\n")
                                k = "deadline" + (":fault" if expired else "")
                                stats[k] = stats.get(k, 0) + 1
                        for r in find_repeats(t):
                            if (tabular(raw, *r["span"]) or listed(t, r) or species(t, r) or blank_form(t, r) or r["w1"].lower() in _OLD_REDUPLICATIONS or _QUOTED_ERROR.search(t, max(0, r["span"][0] - 80), r["span"][0])
                                    or _OLD_END.match(t, r["span"][1])):
                                continue
                            bad = repeat_is_fault(r["w1"], r["sep"], r["w2"])
                            if bad:
                                o.write(json.dumps(dict(base, kind="repeat", fault=True, w1=r["w1"], sep=r["sep"], w2=r["w2"],
                                                        context=r["text"]), ensure_ascii=False) + "\n")
                            k = "repeat" + (":fault" if bad else "")
                            stats[k] = stats.get(k, 0) + 1
                        slips, lists = repeated_groups(t, raw)
                        for r in slips:
                            o.write(json.dumps(dict(base, kind="repeat-group", fault=True, w1=r["w1"], sep=r["sep"], w2=r["w2"],
                                                    context=r["text"]), ensure_ascii=False) + "\n")
                        for k, n in (("repeat-group:fault", len(slips)), ("repeat-group:list", len(lists))):
                            if n:
                                stats[k] = stats.get(k, 0) + n
    os.replace(out + ".tmp", out)
    return win, stats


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
    total = {}
    with mp.get_context("fork").Pool(a.jobs) as pool:
        for win, stats in pool.imap_unordered(process, jobs):
            for k, v in stats.items():
                total[k] = total.get(k, 0) + v
    for k in sorted(total):
        print("  %-16s %8d" % (k, total[k]))


if __name__ == "__main__":
    main()
