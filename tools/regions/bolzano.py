"""Provincia autonoma di Bolzano: leggi provinciali e regolamenti, nel testo vigente.

Source: the Province's own database, WeLex (https://welex.provinz.bz.it), which took the
place of LexBrowser. Its pages ask the site for two things, and so does this tool:

  search    the acts of a year, with every version of each (language, day, address) as JSON
  document  one version as Akoma Ntoso XML: the text, and notes that say which act inserted,
            replaced or repealed each article, with a link to the article that did it

  python3 -I tools/regions/bolzano.py fetch     # lists, then the last Italian version of each act
  python3 -I tools/regions/bolzano.py convert   # -> data/model/regions/provincia.bolzano.jsonl.gz

The Italian text is the one read; the German and the Ladin ones are left alone. The database also
holds acts of the Region (Trentino-Alto Adige): they have a source of their own and are skipped.
"""
import argparse
import datetime as dt
import gzip
import json
import os
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from desig import LATIN_RE as LATIN, RANK_NAME  # noqa: E402
from regions import common  # noqa: E402
from regions.harvest import MODEL, RAW, Client, log, provenance, write_model  # noqa: E402

REGION = "provincia.bolzano"
SITE = "https://welex.provinz.bz.it"
API = SITE + "/dbe/core/v2"
KINDS = ("lp", "reg")  # provincial laws and regulations
FIRST_YEAR = 1946


def chosen(listed, today: str) -> list:
    """Of each act of the Province in an answer of `search`, its last Italian version up to `today`."""
    out = []
    for act in json.loads(listed)["value"]:
        said = [v for v in act["info"] if v["expressionFRBRlanguage"] == "ita" and v["expressionFRBRdate"] <= today]
        if said and act["workFRBRuri"].startswith("/akn/it-bz/"):
            last = max(said, key=lambda v: v["expressionFRBRdate"])
            out.append({"work": act["workFRBRuri"], "uri": last["expressionFRBRuri"], "title": last["docTitle"]})
    return out


def check_list(body: bytes) -> None:
    d = json.loads(body)
    if len(d["value"]) != d["count"]:
        raise ValueError(f"{len(d['value'])} of {d['count']} acts")


def check_document(body: bytes) -> None:
    if b"</akomaNtoso>" not in body[-200:]:
        raise ValueError("not a whole document")


def number_of(work: str) -> str:
    """"31_2.0" -> "31/2.0", the number of the decree and the code of the office that wrote it."""
    return re.sub(r"_dpgp$", "", work.split("/")[7]).rstrip(".").replace("_", "/")


# acts that the site holds a second time under a wrong day: the other acts of the Province or the Gazzetta Ufficiale cite the other one
WRONG_DAY = frozenset(f"/akn/it-bz/act/{w}" for w in (
    "lp/pab/1973-09-27/57", "lp/pab/1990-07-08/15", "lp/pab/1999-05-05/2", "lp/pab/2007-10-27/7", "reg/pab/1979-01-12/3", "reg/pab/1996-12-03/47"))


def once(listed: list) -> list:
    """The list without the second copies: the site holds some acts without a number ("nn") or under a wrong day, and some decrees with
    the code of the office after the number ("31_2.0") and without it ("31")."""
    held = {a["work"] for a in listed}
    return [a for a in listed if a["work"].split("/")[7] != "nn" and a["work"] not in WRONG_DAY
            and not ("_" in a["work"] and a["work"].split("_")[0] in held)]


def file_of(work: str) -> str:
    """"/akn/it-bz/act/lp/pab/2010-02-04/3" -> "doc/lp/2010-02-04_3.xml"."""
    kind, _, date, number = work.split("/")[4:8]
    return f"doc/{kind}/{date}_{number}.xml"


def fetch(args) -> None:
    c = Client(REGION, pause=args.pause, timeout=25)  # a request in fifty gets no answer at all, and one a second later does
    today = args.today or dt.date.today().isoformat()
    acts = []
    for kind in KINDS:
        for year in range(FIRST_YEAR, int(today[:4]) + 1):
            q = urllib.parse.urlencode({"documentSubtype": kind, "workDate": f"{year}-01-01,{year}-12-31", "limit": 1000, "offset": 0}, safe=",")
            acts += chosen(c.get(f"{API}/search?{q}", name=f"list/{kind}-{year}.json", check=check_list, refresh=args.refresh_lists), today)
        log(kind, len(acts), "acts")
    with open(c.path("acts.json"), "w", encoding="utf-8") as f:
        json.dump(acts, f, ensure_ascii=False, indent=0)
    for i, a in enumerate(acts):
        q = urllib.parse.urlencode({"uri": a["uri"]}, safe="/@")
        c.get(f"{API}/document?{q}", name=file_of(a["work"]), check=check_document)
        if i % 100 == 0:
            log(i, "of", len(acts))


NS = "{http://docs.oasis-open.org/legaldocml/ns/akn/3.0}"
_BLOCKS = ("p", "point", "tr", "eol")
# the file puts each element on a line of its own, and what was one in the page that it was made of: "l'\n  <ref>art. 11</ref>\n  ." is
# "l'art. 11.", "articolo 15\n -bis\n , comma 1" is "articolo 15-bis, comma 1"
_GLUED = re.compile(r"\s*\n\s*(?=[,.;:)\]\u00bb\u201d]|-(?:" + LATIN + r")\b)|(?<=['\u2019(\[\u00ab\u201c])\s*\n\s*", re.I)


def name_of(n) -> str:
    return n.tag.replace(NS, "") if isinstance(n.tag, str) else ""


def words(nodes) -> tuple:
    """(text, links) of some elements: a line for each paragraph, each item of a list and each row of a table."""
    out = common.Text()
    item = []  # the number of an item waits for its words: "a) words"

    def go(n):
        tag = name_of(n)
        if tag == "noteRef":
            return
        if tag in _BLOCKS and not (tag == "p" and item and item.pop()):
            out.gap()
        start = out.n
        out.add(_GLUED.sub("", n.text or ""))
        for c in n:
            go(c)
            if tag == "point" and name_of(c) == "num":
                out.add(" ")
                item[:] = [True]
            elif tag == "tr":
                out.add(" ")
            out.add(_GLUED.sub("", c.tail or ""))
        if tag == "ref" and n.get("href"):
            out.refs.append([start, out.n, n.get("href")])
        if tag in _BLOCKS:
            out.gap()

    for n in nodes:
        go(n)
        item.clear()
        out.gap()
    return out.done()


def notes_in(nodes, said: dict) -> list:
    """The notes of consolidation that some elements point at, each once."""
    ids = [x.get("href", "")[1:] for n in nodes for x in n.iter(NS + "noteRef")]
    return list(dict.fromkeys(said[i] for i in ids if said.get(i)))


_COMMA = re.compile(r"\(\s*(\d+)\s*(?:[-/]\s*(" + LATIN + r"))?\s*(?:\)|$)", re.I)
_LOOSE = re.compile(r"(\d+)\.\s+(?=\S)")
_CUT = re.compile(r"\)\s*")  # "(1-ter" and then ") Nella formazione"
_REPEALED = re.compile(r"\b(?:a\s?brogat|sop?press)[oaie]\b", re.I)


def settle(x: dict, empty: bool, notes: list) -> dict:
    """An article or a comma with the notes on it: where it has no words, they say whether it was repealed, or only amended
    another act and is summed up in the note ("Modifica l'art. 6 della L.P. 3 gennaio 1986, n. 1")."""
    if notes:
        x["notes"] = notes
    if empty:
        x["x" if any(_REPEALED.search(t) for t in notes) else "omissis"] = True
    return x


_IN_PART = re.compile(r"illegittimit\u00e0\s+costituzionale\s+dell['\u2019]\s*art[^;]*?,\s+nella\s+parte\s+in\s+cui\b", re.I)


def in_part(notes: list) -> bool:
    """Whether the Constitutional Court annulled only a part, and nothing else ended the text: the rest stands, though the file has it in brackets."""
    told = [t for t in notes if re.search(r"illegittim", t, re.I)]
    return bool(told) and all(_IN_PART.search(t) for t in told) and not any(_REPEALED.search(t) for t in notes)


def run_of_commi(num: str, text: str) -> list:
    """The commi that one number stands for, where they have no words: "(3)(4)" names each, "(1) - (7)" and "(1) (6)" before a dash go
    from one to the other."""
    named = [(f"{m[1]}-{m[2].lower()}." if m[2] else f"{m[1]}.", common.desig(f"{m[1]}-{m[2]}" if m[2] else m[1])) for m in _COMMA.finditer(num)]
    if len(named) != 2 or not (text or re.search(r"\)\s*[-\u2013]\s*\(", num)):
        return [n for n, _ in named]
    (_, (first, a, *_)), (_, (last, b, *_)) = named
    return [f"{first}-{RANK_NAME[k]}." for k in range(a, b + 1)] if a and first == last else [f"{k}." for k in range(first, last + 1)]


def commi_of(article, said: dict) -> list:
    """The commi of an article. What stands outside the numbered ones goes with the comma before it ("1. ..." in quotation marks,
    a list), but for the next comma with its number in the text ("4. Nei casi ...") and for a first one with no number."""
    groups = []  # [number, its elements, characters of the number in the text]
    for n in article:
        tag = name_of(n)
        if tag == "paragraph":
            num = n.find(NS + "num")
            m = _COMMA.search(words([num])[0]) if num is not None else None
            groups.append([f"{m[1]}{'-' + m[2].lower() if m[2] else ''}." if m else "", [n], 0])
        elif tag not in ("num", "heading", "title", "chapter", "section", "article") and words([n])[0]:
            m = _LOOSE.match(words([n])[0])
            if groups and not (m and re.fullmatch(r"\d+\.", groups[-1][0]) and int(m[1]) == int(groups[-1][0][:-1]) + 1):
                groups[-1][1].append(n)
            else:
                groups.append([f"{m[1]}." if m else "", [n], m.end() if m else 0])
    if len(groups) > 1 and not groups[0][0] and groups[1][0] == "2.":
        groups[0][0] = "1."
    out, opened = [], None
    for number, nodes, cut in groups:
        text, links = words([c for n in nodes for c in (n if name_of(n) == "paragraph" else [n]) if name_of(c) != "num"])
        cut = cut or (m.end() if (m := _CUT.match(text)) else 0)
        num = nodes[0].find(NS + "num")
        run = run_of_commi(words([num])[0], text) if num is not None and text in ("", "-") else []
        if len(run) > 1:
            out += [settle({"n": k, "t": "", "r": []}, True, notes_in(nodes, said)) for k in run]
            continue
        out.append(settle({"n": number, "t": text[cut:], "r": [[s - cut, e - cut, h] for s, e, h in links]}, not text, notes_in(nodes, said)))
        if num is not None and words([num])[0].startswith("["):
            opened = len(out) - 1
        if opened is not None and text.endswith("]"):
            for c in out[opened:]:  # "[(2) ... Bolzano.]", annulled by the Constitutional Court (l.p. 12/2011, art. 10)
                if not in_part(c.get("notes", [])):
                    c["x"] = True
            opened = None
    return out


_NUMBER = r"\d+(?:\s*[-/]\s*(?:" + LATIN + r")\b)?(?:\.\d+\b)?"
_ARTICLE = re.compile(rf"\[?(?:A\s?rt(?:icolo\b|\s?\.)?)?\s*(?P<run>{_NUMBER}(?:\s*(?:[-\u2013/,]|e)\s*(?:Art\.?\s*)?{_NUMBER})*)\s*[.)]?\s*(?=\(|$|(?<=\s)(?-i:[A-Z\u00c8]))", re.I)


def run_of(words: str) -> list:
    """The articles a heading stands for: "7-10" goes from one to the other, "20 e 21", "40/41" and "25-26-27-28" name each."""
    named = [re.sub(r"\s*[-/]\s*", "-", n) for n in re.findall(_NUMBER, words, re.I)]  # "35/septies"
    if len(named) != 2 or not re.match(rf"{_NUMBER}\s*[-\u2013]\s*(?:Art\.?\s*)?{_NUMBER}$", words, re.I):
        return named
    first, last = (int(n.split("-")[0]) for n in named)
    return [named[0]] + [str(n) for n in range(first + 1, last + 1)] + [named[1]] * ("-" in named[1])


# "La presente legge sara' pubblicata nel Bollettino Ufficiale ...": printed after the last article, whether or not that one still holds
_CLOSING = re.compile(r"(?:la\s+presente\s+legge|il\s+presente\s+(?:decreto|regolamento))\s+(?:e['\u2019]|\u00e8|sar(?:a['\u2019]|\u00e0),?)\s+(?:dichiarat[ao]\s+urgente|pubblicat[ao])\b|\u00e8\s+fatto\s+obbligo\s+a\s+chiunque\b", re.I)


def articles_of(n, said: dict) -> list:
    """An article; or several, where one heading stands for a run of them that was repealed ("Art. 7-10.")."""
    kids = {name_of(c): c for c in n if name_of(c) in ("num", "heading")}
    head = " ".join(t for t in (words([kids[k]])[0] for k in ("num", "heading") if k in kids) if t)
    m = _ARTICLE.match(head)
    run = run_of(m["run"]) if m else []
    sole = None if m else re.match(r"(Articolo\s+unico)\b[\s.]*(.*)$", head, re.I | re.S)
    name, heading = (f"Art. {run[0]}", head[m.end():]) if m else (sole[1], sole[2]) if sole else (head, "")
    a = {"n": name, "d": common.desig(run[0] if m else name), "h": re.sub(r"^\(\s*(.*?)\s*\)$", r"\1", heading)}
    commi, notes = commi_of(n, said), notes_in(kids.values(), said)
    if notes and all(not c["n"] and _CLOSING.match(c["t"]) for c in commi):
        commi = []
    settle(a, not commi, notes)
    if m and m[0].startswith("[") and commi and commi[-1]["t"].endswith("]"):
        a.update(x=True, notes=notes or [t for c in commi for t in c.get("notes", ())])  # annulled by the Constitutional Court (l.p. 2/1959)
    if len(run) > 1:
        return [{**a, "n": f"Art. {k}", "d": common.desig(k), "c": []} for k in run]
    return [{**a, "c": commi}]


# "L'art. 43, comma 3, e' stato abrogato dall'art. 9 ...": the place a note is of, and not "L'art. 2, comma 19, della L.P. ... ha sostituito"
_PLACE = re.compile(rf"L['\u2019]\s*art(?:\.|icolo)\s*({_NUMBER})\s*(?:,?\s*comma\s+({_NUMBER}))?\s*,?\s+(?:e['\u2019]|\u00e8)\s+stat[oa]\b", re.I)


# the whole article, and nothing after the law that ended it: not "limitatamente alle parti riguardanti ..." or "e successivamente riformulato"
_ENDED = re.compile(rf"(?!.*\b(?:limitata|successiva|riformula))L['\u2019]\s*art(?:\.|icolo)\s*({_NUMBER})\s+(?:e['\u2019]|\u00e8)\s+stato\s+abrogato\s+(?:dal|ai\s+sensi)[^;:]*?\bn\.\s*\d+\s*\.?$", re.I)


def placed(articles: list) -> list:
    """The articles with each note at the place it names, as the signs of l.p. 58/1988 point some notes too far on. A note on a
    repeal goes only where there are no words."""
    places = {(a["n"].removeprefix("Art. "), ""): a for a in articles if a["d"]}
    places.update({(a["n"].removeprefix("Art. "), c["n"].rstrip(".")): c for a in articles if a["d"] for c in a["c"] if c["n"]})
    bare = {id(x) for (_, comma), x in places.items() if not (x["t"] if comma else x["c"])}
    moved = []
    for x in list(places.values()):
        for note in x.get("notes", ()):
            m = _PLACE.match(note)
            to = places.get(tuple(re.sub(r"\s*[-/]\s*", "-", n or "") for n in m.groups())) if m else None
            if to is not None and to is not x and (not _REPEALED.search(note) or id(to) in bare):
                moved.append((x, to, note))
    for x, to, note in moved:
        x["notes"] = [n for n in x["notes"] if n != note]
    for x, to, note in moved:
        to["notes"] = list(dict.fromkeys([*to.get("notes", ()), note]))
    for x in {id(x): x for pair in moved for x in pair[:2]}.values():
        notes, annulled = x.pop("notes"), x.pop("x", False) and id(x) not in bare
        x.pop("omissis", None)
        settle(x, id(x) in bare, notes)
        if annulled:
            x["x"] = True
    for a in articles:
        if any((m := _ENDED.match(note)) and re.sub(r"\s*[-/]\s*", "-", m[1]) == a["n"].removeprefix("Art. ") for note in a.get("notes", ())):
            a["x"] = True  # some are printed all the same (l.p. 6/1992, art. 5)
        elif a["c"] and all(c.get("x") for c in a["c"]):
            a["x"] = True
    return articles


_ANNEX = re.compile(r"\W*(?:allegat|tabell|anness)", re.I)


def annex_name(n) -> str:
    """The name of an annex tagged as an article: its heading ("ALLEGATO B"), or the words before the number of the article it
    belongs to ("Tabella/Tabelle A (Art. 1)", l.p. 10/2021); empty for any other element."""
    if name_of(n) != "article":
        return ""
    for name in (n.text or "", words([c for c in n if name_of(c) in ("num", "heading")])[0]):
        if _ANNEX.match(name):
            return name.strip().rstrip(" (")
    return ""


def is_article(n) -> bool:
    """An article, or a division of the file that has an article's number for its heading (l.p. 10/1991, art. 29); not a table, and
    not a box that holds an attached file only (l.p. 18/2016)."""
    if name_of(n) not in ("title", "chapter", "section"):
        return name_of(n) == "article" and not annex_name(n) and bool(words([n])[0])
    head = words([c for c in n if name_of(c) in ("num", "heading")])[0]
    return bool(re.match(r"Art\.", head) and _ARTICLE.match(head)) and any(name_of(c) == "paragraph" for c in n)


def outside(n):
    """The nodes below, and not those inside an article: what a law writes into another is among the words of its comma (l.p. 1/2011,
    art. 4: the new art. 8 of l.p. 5/2001)."""
    for c in n:
        yield c
        if name_of(c) != "article":
            yield from outside(c)


def agreements_of(body) -> list:
    """The parts of the file that count their articles from 1 again after those of the law: the agreement it approves (l.p. 11/2001)."""
    out, before = [], False
    for n in outside(body):
        first = next((a for a in outside(n) if is_article(a)), None) if name_of(n) == "part" else None
        if first is not None and before and re.match(r"Art\.\s*1\b(?!\s*[-/.]\s*\w)", words([c for c in first if name_of(c) == "num"])[0]):
            out.append(n)
        before = before or is_article(n)
    return out


def counted(nodes, said: dict) -> list:
    """[name, articles] for each count of articles from 1 on: the act, and then the statute or the technical rules that it approves, where
    the file puts them in the same row (d.P.P. 4/2017, 26/2008), named as the heading they stand under."""
    out, heading = [["", []]], ""
    for n in nodes:
        if is_article(n):
            found = articles_of(n, said)
            if found[0]["d"] == [1, 0, 0, 0] and any(a["d"] == [1, 0, 0, 0] for a in out[-1][1]):
                out.append([heading or "Allegato", []])
            out[-1][1].extend(found)
            heading = ""
        elif name_of(n) in ("title", "chapter"):
            heading = heading or words([c for c in n if name_of(c) in ("num", "heading")])[0].replace("\n", " ")
    return out


def left_out(body, said: dict, articles: list) -> list:
    """The articles, with those of a chapter that stands empty because it was repealed: a note says so ("Il capo I e' stato abrogato
    dall'art. 22 ...", l.p. 34/1987), and their numbers are those missing between the article before the chapter and the one after."""
    order = [n for n in outside(body) if name_of(n) in ("chapter", "title") or is_article(n)]
    for i, n in enumerate(order):
        kids = [c for c in n if name_of(c) in ("num", "heading")]
        number = re.match(r"(capo|titolo|sezione)\s+([IVXLC]+)\b", words(kids)[0], re.I)
        if is_article(n) or not number or any(name_of(c) == "article" for c in n.iter()):
            continue
        ended = re.compile(rf"(?:Capo\s+[IVXLC]+\s*,\s*)?(?:(?:Il|La)\s+)?{number[1]}\s+{number[2]}(?:\s+del\s+(?:capo|titolo)\s+[IVXLC]+)?\s*,?\s+\S+\s+stat[oa]\s+abrogat", re.I)
        note = next((t for t in [*notes_in(kids, said), *said.values()] if ended.match(t)), None)
        after = next((a for m in order[i:] if is_article(m) for a in articles_of(m, said) if a["d"]), None)
        at = next((k for k, a in enumerate(articles) if after and a["d"] == after["d"]), None)
        if note and at is not None:
            last = max([a["d"][0] for a in articles[:at] if a["d"]], default=0)
            articles = articles[:at] + [{"n": f"Art. {k}", "d": [k, 0, 0, 0], "h": "", "notes": [note], "x": True, "c": []}
                                        for k in range(last + 1, after["d"][0])] + articles[at:]
    return articles


def annexes_of(body, said: dict) -> list:
    """The parts outside the articles: a division of the file with words of its own, named as its heading, or an annex tagged as
    an article."""
    out = []
    for n in body.iter():
        kids = [c for c in n if name_of(c) in ("num", "heading")]
        if name_of(n) in ("title", "chapter"):
            name = words(kids)[0]
        else:
            name = annex_name(n)
        if _ANNEX.match(name):
            text, links = words([c for c in n if name_of(c) not in ("num", "heading", "title", "chapter", "section", "article")])
            name, _, heading = name.partition("\n")
            if text:
                out.append({"name": name, "articles": [{"n": "", "d": None, "h": heading, "doc": True, "notes": notes_in(kids, said),
                                                        "c": [{"n": "", "t": text, "r": links}]}]})
    return out


# the words of an act with no articles: "(Abrogato dall'art. 2 della ...)", alone or on the line after the title
_LAW_REPEALED = re.compile(r"(?:.*\n\s*(?=\())?\(?\s*(?:legge\s+|decreto\s+)?(abrogat[oa]\b.*?)\s*\)?\s*\.?\s*$", re.I | re.S)
KIND_OF = {"decreto del presidente della provincia": "decreto.presidente.provincia",
           "decreto del presidente della giunta provinciale": "decreto.presidente.giunta.provinciale"}


# what the line on the publication of an old act says after the day: "(pubblicata nel B.U. 31 agosto 1951, n. 28; abrogata dall'art. 42 della ...)"
# on the same line as the title, the gender tells whether the decree is gone ("abrogato") or the law it names ("abrogata")
_DECREE_REPEALED = re.compile(r".*\((abrogato\b.*?)\s*\)\s*$", re.I | re.S)
_OF_THE_ACT = re.compile(r"^\((?:pubblicat|kundgemacht\b)[^;]*;\s*(.*?)\)?\s*$", re.I | re.M)
_ACT_GONE = re.compile(r"(?:(?:implicitamente|tacitamente)\s+)?(?:abroa?gat|revocat)[oa]\b", re.I)
_NO_TEXT = ((re.compile(r"non\s+pi[u\u00f9\u00fa]\s+attuale", re.I), "la fonte segna il testo come non pi\u00f9 attuale e non lo riporta"),
            (re.compile(r"contenuto\s+esclusivamente\s+finanziario", re.I), "la fonte non riporta le leggi di contenuto solo finanziario"))


def act_of(xml, listed: dict) -> dict:
    """One act in the common format (docs/regions.md), from the XML of its last version and its line in the list."""
    root = ET.fromstring(xml)
    code, _, date, _ = listed["work"].split("/")[4:8]
    number = number_of(listed["work"])
    named = words([root.find(f".//{NS}docType")])[0].lower()
    kind = "legge.provinciale" if code == "lp" else KIND_OF[named]
    pub = root.find(f".//{NS}publication")
    said = {n.get("eId"): words([n])[0] for n in root.iter(NS + "note") if "consolidation" in (n.get("refersTo") or "")}
    body = root.find(f".//{NS}body")
    agreements = agreements_of(body)
    apart = {id(n) for part in agreements for n in outside(part)}
    (_, own), *annexed = counted([n for n in outside(body) if id(n) not in apart], said)
    articles = left_out(body, said, placed(own))
    annexed += [(words([c for c in part if name_of(c) in ("num", "heading")])[0].replace("\n", " "),
                 [a for n in outside(part) if is_article(n) for a in articles_of(n, said)]) for part in agreements]
    others = [{"name": name, "articles": placed(found)} for name, found in annexed]
    law = {"key": f"{kind}.{REGION}:{date};{number}", "issuer": REGION, "kind": kind, "date": date, "number": number,
           "title": " ".join(listed["title"].split()), "pub": pub.get("date") if pub is not None else None,
           "version": listed["uri"].rsplit("@", 1)[1], "status": "live", "status_note": "", "source": SITE + "/it/documento" + listed["uri"],
           "parts": [{"name": "", "articles": articles}] + others + annexes_of(body, said) if articles else []}
    whole = "" if articles else words([body])[0]
    gone = _LAW_REPEALED.match(whole) or kind != "legge.provinciale" and _DECREE_REPEALED.match(whole)
    told = (_OF_THE_ACT.search(" ".join((pub.get("showAs") or "").split())) if pub is not None else None) or _OF_THE_ACT.search(whole)
    told = told[1].strip(" .;") if told else ""
    if gone or _ACT_GONE.match(told):
        note = gone[1] if gone else re.sub(r"(?i)^revocat(\w)", r"abrogat\1 (revocat\1)", re.sub("(?i)abroagat", "abrogat", told))
        law.update(status="repealed", status_note=note[:1].upper() + note[1:].rstrip(" .") + ".")
    elif not articles:
        law["text_missing"] = next((why for rx, why in _NO_TEXT if rx.search(told)), "la fonte riporta solo un riassunto dell'atto")
        if told and not re.match(r"abroga\s", told, re.I):
            law.update(status="", status_note=told)
    return law


def one_of(law: dict) -> tuple:
    """What two sources share of an act: the laws of a year are in one series of numbers, and so are the decrees."""
    return law["kind"].startswith("legge"), law["date"][:4], str(law["number"])


def with_gazette(laws: list, gazette: list) -> list:
    """The acts of the database, and from the Gazzetta Ufficiale (tools/regions/gu_regioni.py, the text as published) those that it
    lacks and the words of those that it only sums up. The two may give an act another day, and two acts of a year may have one number."""
    held = {}
    for a in laws:
        held.setdefault(one_of(a), []).append(a)
    out = list(laws)
    for g in gazette:
        same = held.get(one_of(g), ())
        a = same[0] if len(same) == 1 else next((a for a in same if a["date"] == g["date"]), None)
        if not same:
            out.append(g)
        elif a and a["status"] != "repealed" and not a["parts"] and any(p["articles"] for p in g["parts"]):
            del a["text_missing"]
            a.update(parts=g["parts"], text="originale (Gazzetta Ufficiale, 3a Serie Speciale)", gu=g["gu"])
    return out


SOURCES = os.path.join(common.ROOT, "data", "sources-regions.json")


def tell_sources(said: dict, path: str = SOURCES) -> None:
    """Write in the list of sources what was read from the database, and keep below it what it said of the Gazzetta Ufficiale."""
    with open(path, encoding="utf-8") as f:
        sources = json.load(f)
    before = sources.get(REGION, {})
    sources[REGION] = {**said, "gu_texts": before.get("gu_texts", before)}
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(sources, ensure_ascii=False, indent=1) + "\n")


GAZETTE = os.path.join(MODEL, "gu", f"{REGION}.jsonl.gz")  # tools/regions/cs_report.py --report gu-nord


def convert(args) -> None:
    folder = os.path.join(RAW, REGION)
    with open(os.path.join(folder, "acts.json"), encoding="utf-8") as f:
        listed = once(json.load(f))
    laws = []
    for a in listed:
        with open(os.path.join(folder, file_of(a["work"])), "rb") as f:
            laws.append(act_of(f.read(), a))
    with gzip.open(GAZETTE, "rt", encoding="utf-8") as f:
        gazette = [json.loads(line) for line in f]
    own, laws = len(laws), with_gazette(laws, gazette)
    out = write_model(REGION, laws)
    told = provenance(REGION, {"region": REGION, "site": SITE, "licence": "consultazione gratuita; nessuna licenza dichiarata",
                               "format": "Akoma Ntoso 3.0 (XML), ultima versione italiana di ogni atto, con le note di consolidamento",
                               "acts": own, "from_the_gazette": len(laws) - own})
    with open(told, encoding="utf-8") as f:
        tell_sources(json.load(f))
    log("wrote", out, own, "acts, and", len(laws) - own, "known only from the Gazzetta Ufficiale")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["fetch", "convert"])
    ap.add_argument("--pause", type=float, default=1.0)
    ap.add_argument("--today", help="read the versions up to this day (YYYY-MM-DD)")
    ap.add_argument("--refresh-lists", action="store_true")
    a = ap.parse_args()
    {"fetch": fetch, "convert": convert}[a.cmd](a)
