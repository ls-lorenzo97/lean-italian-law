"""Provincia autonoma di Trento: leggi provinciali (e decreti del Presidente).

Source: Consiglio della Provincia autonoma di Trento, "Codice provinciale"
(https://www.consiglio.provincia.tn.it/leggi-e-archivi/codice-provinciale/).
The site's own search back end answers in JSON; every act has two views that
the site loads the same way:

  info         state ("Stato corrente: vigente / abrogato"), BUR publication,
               date of the latest consolidated text
  ultimotesto  the consolidated text ("Testo aggiornato al ..."), a Word
               export with one CSS class per element (Intestarticolo, Comma,
               NoteArtStandard, ...); repeal notes stand under each article

  python3 -I tools/regions/trento.py fetch [--types LPR,DPP,DGP]
  python3 -I tools/regions/trento.py convert
"""
import argparse
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from regions.harvest import Client, log, write_model, provenance  # noqa: E402
from desig import parse_desig, label_of_num, show  # noqa: E402

REGION = "provincia.trento"
SITE = "https://www.consiglio.provincia.tn.it"
SEARCH = SITE + "/_layouts/15/SearchControl/CodiceProvinciale_response.aspx"
DETAIL = SITE + "/_layouts/15/DetailControl/CodiceProvinciale_response.aspx"
PAGE = SITE + "/leggi-e-archivi/codice-provinciale/Pages/legge.aspx?uid="
TYPES = {"LPR": "legge.provinciale",
         "DPP": "decreto.presidente.provincia",
         "DGP": "decreto.presidente.giunta.provinciale"}
ITEM = re.compile(r'at_id=(\d+)".*?<div class=.h3.>(.*?)</div>(?:<p class=.testo-item.>(.*?)</p>)?', re.S)


def check_json(body: bytes):
    d = json.loads(body)
    if "contenuto" not in d:
        raise ValueError("unexpected answer")


def check_detail(body: bytes):
    if len(body) < 50:
        raise ValueError("empty detail")


def fetch(args):
    c = Client(REGION, pause=args.pause)
    acts = []
    for code in args.types.split(","):
        filt = {"filtri": {f"F_tipo_atto_{code}": {"valore": "1"}, "FB_tipo_atto": {"valore": "1"}},
                "ordine": "ord2", "tipo": "AVANZATA"}
        tot = json.loads(c.get(SEARCH, data={"oFiltroSelected": json.dumps(filt), "oSchemaMarker": "",
                                             "offset": "10", "startRow": "0", "tipo": "totali",
                                             "tipoMarker": ""}, check=check_json))["totali"]
        start, step = 0, 100
        while start < tot:
            body = c.get(SEARCH, data={"oFiltroSelected": json.dumps(filt), "oSchemaMarker": "",
                                       "offset": str(step), "startRow": str(start), "tipo": "dati",
                                       "tipoMarker": ""},
                         name=f"list/{code}-{start:05d}.json", check=check_json,
                         refresh=args.refresh_lists)
            d = json.loads(body)
            for m in ITEM.finditer(d["contenuto"]):
                acts.append({"code": code, "kind": TYPES[code], "uid": m.group(1),
                             "label": html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip(),
                             "title": html.unescape(re.sub(r"<[^>]+>", "", m.group(3) or "")).strip()})
            got = int(d["restituiti"])
            log(code, start, got, "of", tot)
            if got == 0:
                break
            start += got
    seen, uniq = set(), []
    for a in acts:
        if a["uid"] not in seen:
            seen.add(a["uid"])
            uniq.append(a)
    with open(c.path("acts.json"), "w", encoding="utf-8") as f:
        json.dump(uniq, f, ensure_ascii=False, indent=0)
    for i, a in enumerate(uniq):
        for view in ("info", "ultimotesto"):
            c.get(DETAIL, data={"id": a["uid"], "tipoContenuto": view},
                  name=f"{view}/{a['uid']}.html", check=check_detail)
        if i % 100 == 0:
            log(f"{i}/{len(uniq)}")
    log("acts", len(uniq))


# ---------------------------------------------------------------- convert

MONTHS = "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre"
ESTREMI = re.compile(r"^(.*?)\s+(\d{1,2})[°º]?\s+(" + MONTHS + r")\s+(\d{4}),\s*n\.\s*(\S+)", re.I)
KIND_OF = {"LEGGE PROVINCIALE": "legge.provinciale",
           "DECRETO DEL PRESIDENTE DELLA PROVINCIA": "decreto.presidente.provincia",
           "DECRETO DEL PRESIDENTE DELLA GIUNTA PROVINCIALE": "decreto.presidente.giunta.provinciale"}
BLOCK = re.compile(r"(<table\b.*?</table>)|<p\b([^>]*)>(.*?)</p>", re.S | re.I)
CLASS = re.compile(r"class=\"?([\w-]+)")
COMMA_NUM = re.compile(r"^\s*(\d+(?:\s*[a-z]+)?\s*\.)(?:\s|\xa0)+")
OMISSIS = re.compile(r"^\(?\s*omissis\s*\)?\.?$", re.I)
STRUCT = re.compile(r"^(Intest|Rubrica)(capo|titolo|sezione|parte|libro|paragrafo)", re.I)
DIVISION = re.compile(r"(?:Capo|Titolo|Sezione)\s+[IVXL]+\b")  # a chapter whose heading has the class of an article's
RANKS = ("parte", "libro", "titolo", "capo", "sezione", "paragrafo")
NOTE_CLS = re.compile(r"^NoteArt", re.I)


def plain(fragment: str):
    """HTML -> (text, refs). Line breaks in the Word export are layout."""
    out, refs, pos = [], [], 0
    for m in re.finditer(r"<a\s[^>]*href=\"([^\"]*)\"[^>]*>|</a>|<br\b[^>]*>|</tr>|</t[dh]>|<[^>]+>",
                         fragment, re.S | re.I):
        out.append(re.sub(r"\s+", " ", html.unescape(fragment[pos:m.start()])))
        tag = m.group(0).lower()
        if m.group(1) is not None:
            refs.append([sum(len(s) for s in out), None, html.unescape(m.group(1))])
        elif tag == "</a>":
            for r in reversed(refs):
                if r[1] is None:
                    r[1] = sum(len(s) for s in out)
                    break
        elif tag.startswith("<br") or tag == "</tr>":
            out.append("\n")
        elif tag in ("</td>", "</th>"):
            out.append(" ")
        pos = m.end()
    out.append(re.sub(r"\s+", " ", html.unescape(fragment[pos:])))
    end = sum(len(s) for s in out)
    refs = [[a, b if b is not None else end, h] for a, b, h in refs]
    # nested <a><a>...</a></a> in the export: keep the inner span once
    uniq = []
    for r in refs:
        if r[0] < r[1] and r not in uniq:
            uniq.append(r)
    from regions.umbria import norm
    return norm("".join(out), uniq)


def info_of(raw: str) -> dict:
    t = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split())
    out = {}
    m = re.search(r"Stato corrente\s+(.+?)\s+(?:Pubblicazione|Materia|Atti correlati|$)", t)
    out["stato"] = m.group(1).strip() if m else None
    m = re.search(r"Ultimo testo aggiornato al\s+(\d{1,2})\s+(" + MONTHS + r")\s+(\d{4})", t, re.I)
    from regions.harvest import it_date
    out["version"] = it_date(*m.groups()) if m else None
    m = re.search(r"Pubblicazione sul BUR n\.\s*o?\s*(\S+(?: \w+)?) del (\d\d)-(\d\d)-(\d{4})", t)  # "n.o 14 bis del 30-03-2009"
    out["pub"] = f"{m.group(4)}-{m.group(3)}-{m.group(2)}" if m else None
    m = re.search(r"Oggetto\s+(.+?)\s+Testi\b", t)
    out["oggetto"] = m.group(1) if m else None
    return out


ART_ONLY = re.compile(r"^Art\.\s*\d+(?:\s*(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|decies)\b)?"
                      r"(?:\.\d+)?(?:\s*[-\u2013]\s*(?:Art\.\s*)?\d+)?$")
PUB_ONLY = re.compile(r"^\(b\.\s*u\..*\)$", re.I)
RUB_NUM = re.compile(r"^(\d+)\.\s+(\S.*)$")


def convert_text(raw: str):
    """The consolidated text -> (head, parts, law_notes, preamble).

    The Word export marks each block with a class, but not always the right one: an
    article heading can come as Rubricaarticolo, Intestcapo, Comma or Intestallegato,
    and some acts have no article headings at all (only Rubricaarticolo "1. ..."
    paragraphs, or plain commi). Text before the first article is the preamble,
    unless the act has no articles: then it is the act's one unnumbered article.
    The chapters of the body are in parts[0]["divisions"], each with how many articles stand before it."""
    head = {"estremi": "", "title": "", "pub": ""}
    parts = [{"name": "", "articles": []}]
    art = None
    comma = None
    division = None  # the chapter whose heading, rubric and notes are being read
    divisions = []
    law_notes = []
    pre = []  # (class, text, refs) before the first article
    part = parts[0]
    last = ""  # what the previous block was: "art", "struct" or ""

    def new_art(n, h, e="", d=None, **kw):
        nonlocal art, comma, division
        art = {"e": e, "n": n, "d": d, "h": h, "c": [], "notes": [], **kw}
        part["articles"].append(art)
        comma = division = None

    def body(lc, t, r):
        nonlocal comma
        if lc == "comma":
            n = ""
            nm = COMMA_NUM.match(t)
            if nm:
                n = " ".join(nm.group(1).split())
                cut = nm.end()
                t = t[cut:]
                r = [[a - cut, b - cut, h] for a, b, h in r if a >= cut]
            comma = {"n": n, "e": "", "t": t, "r": r}
            art["c"].append(comma)
            return
        if comma is None:  # lists (elenco), lettere, tables: running text of the current comma
            comma = {"n": "", "e": "", "t": "", "r": []}
            art["c"].append(comma)
        base = len(comma["t"]) + (1 if comma["t"] else 0)
        comma["t"] = (comma["t"] + "\n" + t) if comma["t"] else t
        comma["r"] += [[a + base, b + base, h] for a, b, h in r]

    for m in BLOCK.finditer(raw):
        if m.group(1):  # a table: rows of text inside the current comma
            t, r = plain(m.group(1))
            if not t:
                continue
            if art is None:
                pre.append(("table", t, r))
            else:
                body("table", t, r)
            last, division = "", None
            continue
        cm = CLASS.search(m.group(2) or "")
        cls = cm.group(1) if cm else ""
        t, r = plain(m.group(3))
        if not t:
            continue
        lc = cls.lower()
        if lc == "estremiatto":
            head["estremi"] = t
        elif lc == "titoloatto":
            head["title"] = t
        elif lc == "datipubblicazione" or (art is None and PUB_ONLY.match(t)):
            head["pub"] = head["pub"] or t
        elif lc in ("stcentrato",):
            continue
        elif lc.startswith("intest") and (STRUCT.match(cls) and not ART_ONLY.match(t) or DIVISION.match(t)):
            rank = next((i for i, name in enumerate(RANKS) if t.lower().startswith(name)), None)
            if part is parts[0] and rank is not None:
                division = {"rank": rank, "h": "", "notes": [], "after": len(part["articles"])}
                divisions.append(division)
            last = "struct"
            continue
        elif lc.startswith("intestarticolo") or (
                ART_ONLY.match(t) and lc != "intestpernovella" and not lc.startswith(("stgiustificato", "noteart"))):
            idm = re.search(r"<a id=\"([^\"]+)\"", m.group(3))
            d = None
            lab = label_of_num(t)
            if lab:
                try:
                    d = list(parse_desig(lab))
                except ValueError:
                    pass
            if part is not parts[0] and not lc.startswith("intestarticolo"):
                part = parts[0]  # a mislabelled heading ("Intestallegato": "Art. 84") is not an annex
            new_art(t, "", idm.group(1) if idm else "", d)
            last = "art"
            continue
        elif lc.startswith(("intestallegato", "intesttabella", "intestannesso")):
            part = {"name": t, "articles": []}
            parts.append(part)
            new_art("", "", doc=True)
        elif lc.startswith(("rubricaallegato", "rubricatabella", "rubricaannesso")):
            if art is not None:
                art["h"] = t
        elif lc.startswith("rubrica") and last == "art":
            art["h"] = t  # the rubric of a heading, whatever its class
        elif lc.startswith("rubrica") and last == "struct" and division and not division["h"] and not RUB_NUM.match(t):
            division["h"] = t
        elif lc == "rubricaarticolo":
            if art is not None and not art["c"] and not art["h"]:
                art["h"] = t
            elif art is None and OMISSIS.match(t):
                pass  # what a repeal left out before the first article: the note under it is on the act
            elif art is None or art.get("by_rubric"):
                # no article headings: "1. Composizione del comitato" paragraphs, or a lost "Art. 1"
                rm = RUB_NUM.match(t)
                if rm:
                    new_art(rm.group(1), rm.group(2), d=[int(rm.group(1)), 0, 0, 0], by_rubric=True)
                else:
                    new_art("", t, by_rubric=True)
            elif last == "struct":
                pass  # the rubric of a chapter
            else:
                body("rubrica", t, r)  # e.g. the rubric of an article quoted by an amendment
        elif STRUCT.match(cls):
            last = "struct"
            continue
        elif NOTE_CLS.match(cls):
            if lc == "noteartintestazione":
                continue
            (division["notes"] if division else art["notes"] if art is not None else law_notes).append(re.sub(r"^-\s*", "", t))
        else:
            division = None
            if art is None:
                pre.append((lc, t, r))
            else:
                body(lc, t, r)
        last = ""
    preamble = ""
    if pre:
        if any(p["articles"] for p in parts):
            preamble = "\n".join(t for _, t, _ in pre)
        else:  # an act without articles: its text is one unnumbered article
            part = parts[0]
            new_art("", "")
            for lc, t, r in pre:
                body(lc, t, r)
    for p in parts:
        for a in p["articles"]:
            a.pop("by_rubric", None)
    if divisions:
        parts[0]["divisions"] = divisions
    return head, parts, law_notes, preamble


# "Articolo abrogativo dell'art. 52 della l.p. 28 marzo 2009, n. 2": what the article did, not what became of it
# What a note says was repealed: the article, or what stands in its place ("Allegato abrogato dall'art. 28 ..."), and not the act
# it amended ("Articolo modificativo dell'art. 4 della l.r. ... n. 19, abrogata ora dall'art. 27 ...") nor one of its commi
_CLAUSE = re.compile(r"\.(?=\s+[A-Z]|\s*$)|;")  # the dots of "dall'art. 39 della l.p. 9 dicembre 2015, n. 18" end nothing
# The participle agrees with what was repealed: "Articolo sostituito dall'art. 2 della l.p. ..., abrogata dall'art. 9 ..." is on the law
_WHOLE = re.compile(r"\W*(?:(?:articol|cap|titol|allegat)[oi]\b(?!\s+\w+iv[oi]\b).*?{0}[oi]|(?:legg[ei]|sezion[ei]|tabell[ae])\b(?!\s+\w+iv[ae]\b).*?{0}[ae])\b"
                    .format(r"(?<!\bha\s)(?<!\bhanno\s)(?<!\baveva\s)(?<!\bavevano\s)\babrogat"), re.I | re.S)
_IS_REPEALED = re.compile(r"\b(?:articol[oi]|legge|cap[oi]|titol[oi]|sezion[ei])\b[^;]*?\b(?:è|sono)\s+stat[oaie][\s,]+(?:\w+[\s,]+)?abrogat[oaie]\b", re.I)
_PART = re.compile(r"\W*(?:(?:il|i|la|le|gli|un|una|ll?)\W+)?(?:\w+\s+)?(?:comm[ai]|letter[ae]|numer[oi]|period[oi]|disposizion[ei])\b", re.I)


def says_repealed(note: str) -> bool:
    """The note says that the article itself is repealed, on its own or with its whole act."""
    text = re.sub(r"\([^()]*\)", "", note)
    return any(_WHOLE.match(c) or _IS_REPEALED.search(c) and not _PART.match(c) for c in _CLAUSE.split(text))


def comma_repealed(n: str, note: str) -> list:
    """The sentences of the notes that say comma n is repealed."""
    num = re.escape(n) + r"\b(?!\s+(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|decies)\b)"
    said = re.compile(r"\bcomm[ai]\b[^.]*\b" + re.escape(n) + r"\b[^.]*\babrogat(?!iv)"
                      r"|\babrogat[oaie]\s+(?:il|i)\s+comm[ai]\s+(?:\d+(?:\s+[a-z]+)?(?:,\s+ed?|,|\s+ed?)\s+)*" + num, re.I)
    # "Il comma 7 bis è stato aggiunto dall'art. 47 della l.p. ... e abrogato dall'art. 13 ...": the dots end nothing
    added = re.compile(r"\W*(?:il|i)\s+comm[ai]\s+(?:[\w\s,]*?\b)?" + num + r"[\w\s,]*?\baggiunt[oi]\b.*?\be\s+(?:\w+\s+)?abrogat[oi]\b", re.I | re.S)
    rep = [s for s in re.split(r"(?<=\.)\s+", note) if said.search(s)]
    return rep or [s.strip() for s in re.split(r"(?<=\.)\s+(?=[A-Z])", note) if any(added.match(c) for c in _CLAUSE.split(s))]


def settle(art: dict):
    """Mark repealed and omitted articles and commi from the article's notes."""
    notes = art.get("notes") or []
    allnote = " ".join(notes)
    if OMISSIS.match(art.get("h") or "") and not any(c["t"] and not OMISSIS.match(c["t"]) for c in art["c"]):
        rep = [n for n in notes if says_repealed(n)]
        if rep:
            art["x"] = True
            art["note"] = " ".join(rep)
        else:
            art["omissis"] = True  # the text went into the act it amends
        art["h"] = ""
        art["c"] = []
        return
    for c in art["c"]:
        gone = GONE.match(c["t"])
        if gone:  # "omissis (abrogato)", "omissis (commi abrogati)", "omissis (incostituzionale)"
            c["t"] = ""
            c["x"] = True
            c.setdefault("notes", []).append(gone.group(1))
            continue
        if OMISSIS.match(c["t"]):
            n = c["n"].rstrip(".").strip()
            rep = comma_repealed(n, allnote) if n else []
            c["t"] = ""
            if rep:
                c["x"] = True
                c["note"] = " ".join(rep)
            else:
                c["omissis"] = True
    if art["c"] and all(c.get("x") for c in art["c"]):
        art["x"] = True
        art["note"] = "; ".join(dict.fromkeys(c.get("note") or "; ".join(c.get("notes", [])) for c in art["c"]))
    elif not any(c["t"] for c in art["c"]):
        # no text and no "omissis" heading: the words live elsewhere (e.g. a statute replaced by deliberation)
        rep = [n for n in notes if says_repealed(n)]
        if rep:
            art["x"] = True
            art["note"] = " ".join(rep)
        elif all(c.get("omissis") or c.get("x") for c in art["c"]):
            art["omissis"] = True


GONE = re.compile(r"^\(?\s*omissis\s*\)?\s*\(\s*(abrogat[oaie]|commi abrogati|incostituzionale)\s*\)\.?$", re.I)
# "Art. 3 - Art. 5", and the slips of the export: "Art. 1 - art. 7", "Art. 1 - Art. Art. 22", "Art. 71 - Art- 72"
_NEXT = re.compile(r"\s*[-\u2013]\s*(?:Art(?:icolo|[.-])\s*)*", re.I)


def run(a: tuple, b: tuple) -> list:
    """The numbers after article a up to article b: 28 to 35 and 35 bis for 27 and 35 bis; [] where b does not come after a."""
    if b[0] > a[0]:
        return [(n, 0, 0, 0) for n in range(a[0] + 1, b[0] + 1)] + (run((b[0], 0, 0, 0), b) if any(b[1:]) else [])
    i = next((i for i in (1, 2, 3) if a[i] != b[i]), 0)
    first = max(a[i] + 1, 2 if i == 1 else 1)  # the first Latin word is "bis"
    return [(*a[:i], k) + (0,) * (3 - i) for k in range(first, b[i] + 1)] if i and b[0] == a[0] and not any(b[i + 1:]) else []


def several(head: str) -> list:
    """The numbers of the articles printed under one heading, [] for the heading of one article."""
    try:
        ends = [parse_desig(x) for x in _NEXT.split(label_of_num(head) or "")]
    except ValueError:
        return []  # "Art. 12-bis"
    runs = [run(a, b) for a, b in zip(ends, ends[1:])]
    return [ends[0], *(d for r in runs for d in r)] if runs and all(runs) and ends[-1][0] - ends[0][0] < 300 else []


def _held(a: dict) -> list:
    """The numbers of the articles under a heading, whose text is left out where they are several."""
    return (several(a.get("n") or "") if not a["c"] else []) or ([a["d"]] if a.get("d") else [])


def expand(arts: list) -> list:
    """"Art. 3 - Art. 4": articles printed under one heading (repealed or omitted together)
    become one article each, with the same notes."""
    out = []
    for a in arts:
        numbers = _held(a)
        for d in numbers if len(numbers) > 1 else []:
            b = json.loads(json.dumps(a))
            b["n"], b["d"], b["e"] = "Art. " + show(d).replace("-", " "), list(d), f"{a['e']}-{show(d)}"
            out.append(b)
        if len(numbers) < 2:
            out.append(a)
    return out


# "Tranne che per gli articoli 3 e 4 questa legge è stata abrogata dall'art. 29 ...", "Legge abrogata dall'art. 25 ..., fatta eccezione per gli
# articoli 5 e 12.", "L'art. 33 ... ha abrogato questa legge eccettuando dall'abrogazione, però, gli articoli 11 ter ..."
_ACT_REPEALED = re.compile(r"\b(?:legge|regolamento)\s+(?:è\s+stat[oa]\s+)?abrogat[oa]\b|\bha(?:nno)?\s+abrogato\s+quest[ao]\s+(?:legge|regolamento)\b", re.I)
_ALL_BUT = re.compile(r"\btranne\s+che\s+per\b|\beccezione\s+per\b|\beccettua|\besclus[oaie]\s+dall['’]abrogazione\b", re.I)


def _gap(arts: list, at: int) -> tuple:
    """(after, before) for the article numbers that are missing at a place of the page; before is None behind its last article."""
    return (next((n[-1][0] for n in map(_held, reversed(arts[:at])) if n), 0),
            next((n[0][0] + any(n[0][1:]) for n in map(_held, arts[at:]) if n), None))


def left_out(arts: list, divisions: list, law_notes: list) -> list:
    """[after, before, note] for the articles that were repealed and that the page leaves out, by the numbers missing on it.

    The page shows a chapter that was repealed as "Capo III", "omissis", with a note, and no article. Where another chapter with no
    articles stands at the same place and was not repealed, the page does not tell whose the numbers are. Of a law repealed but for some
    articles it shows these, and any other is gone: [0, None, note], and the note once more at the place of a chapter with its own."""
    said = {}
    for at in dict.fromkeys(v["after"] for v in divisions):
        here = [(v["rank"], " ".join(n for n in v["notes"] if says_repealed(n)) if OMISSIS.match(v["h"]) else "") for v in divisions if v["after"] == at]
        notes = [note for (rank, note), following in zip(here, here[1:] + [(0, "")]) if note or rank >= following[0]]  # a title goes on in its chapters
        if all(notes[:-1]):
            said.setdefault(_gap(arts, at), {}).update(dict.fromkeys(filter(None, notes)))
    but = [n for n in law_notes if _ACT_REPEALED.search(n) and _ALL_BUT.search(n) and "condizione" not in n] if any(map(_held, arts)) else []
    gone = [[*gap, note] for gap, notes in sorted(said.items(), key=lambda x: x[0][0]) if gap[1] is None or gap[1] - gap[0] > 1 for note in [*notes, *but[:1]]]
    return gone + [[0, None, note] for note in but[:1]]


def read_text(raw: str):
    """convert_text with the repealed articles marked, those of a repealed chapter that the page leaves out as "gone" (see cs_common)."""
    head, parts, law_notes, preamble = convert_text(raw)
    for p in parts:
        for art in p["articles"]:
            settle(art)
            if not art.get("notes"):
                art.pop("notes", None)
    gone = left_out(parts[0]["articles"], parts[0].pop("divisions", []), law_notes)
    for p in parts:
        p["articles"] = expand(p["articles"])
    if gone:
        parts[0]["gone"] = gone
    return head, parts, law_notes, preamble


def convert(args):
    d = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                     "data", "raw", "regions", REGION)
    with open(os.path.join(d, "acts.json"), encoding="utf-8") as f:
        acts = json.load(f)
    from regions.harvest import it_date
    laws, problems = [], []
    for a in acts:
        pi, pt = os.path.join(d, "info", a["uid"] + ".html"), os.path.join(d, "ultimotesto", a["uid"] + ".html")
        if not (os.path.exists(pi) and os.path.exists(pt)):
            problems.append({"uid": a["uid"], "label": a["label"], "problem": "not downloaded"})
            continue
        info = info_of(open(pi, encoding="utf-8").read())
        raw_text = open(pt, encoding="utf-8").read()
        head, parts, law_notes, preamble = read_text(raw_text)
        em = ESTREMI.match(a["label"])
        kind, date, number = a["kind"], None, None
        if em:
            date = it_date(em.group(2), em.group(3), em.group(4))
            number = em.group(5)
        stato = (info["stato"] or "").lower()
        # "a termine scaduto": a law whose time ran out, not repealed; it stays "live"
        # (the format has only live/repealed), with the source's words and "expired"
        # "meramente modificativo": an act that only amends others (its words live on in them)
        status = {"vigente": "live", "abrogato": "repealed", "abrogata": "repealed",
                  "a termine scaduto": "live", "meramente modificativo": "live",
                  # declared unconstitutional as a whole: no longer in force, though not repealed
                  "incostituzionale/illegittimo": "repealed"}.get(stato)
        if status is None:
            problems.append({"uid": a["uid"], "label": a["label"], "problem": f"status {stato!r}"})
        # the text page has its own line under "Testo aggiornato al": "legge abrogata", ...
        mk = re.search(r"Testo aggiornato al[^<]*</strong>\s*<br\s*/?>\s*<small>([^<]*)</small>", raw_text)
        marker = " ".join(html.unescape(mk.group(1)).split()) if mk else ""
        conflict = None
        if (status == "live" and re.match(r"(legge|legga|regolamento) abrogat[oa]\b", marker, re.I)
                and not re.search(r"tranne|eccezione", marker, re.I)):
            conflict = f"scheda: {info['stato']}; testo: {marker}"
            status, stato = "repealed", "abrogato"
        note = ""
        if stato.startswith("incostituzionale"):
            note = " ".join(n for n in law_notes if re.search(r"costituzional|illegittim", n, re.I)) or info["stato"]
        elif status == "repealed":
            note = " ".join(n for n in law_notes if re.search(r"abrogat", n, re.I)) or info["stato"]
        elif stato in ("a termine scaduto", "meramente modificativo"):
            note = info["stato"]
        if not date:
            problems.append({"uid": a["uid"], "label": a["label"], "problem": "date not read"})
        title = a["title"] or head["title"] or info.get("oggetto") or ""
        # "18-8/Leg." and "4-55/Leg" are the same form: the key drops the final dot, "number" keeps it
        law = {"key": f"{kind}.{REGION}:{date};{(number or '').rstrip('.') or None}", "issuer": f"regione.{REGION}", "kind": kind,
               "date": date, "number": number, "title": title, "pub": info["pub"],
               "version": info["version"], "status": status, "status_note": note,
               "source": PAGE + a["uid"], "parts": [p for p in parts if p["articles"] or p["name"]]}
        if law_notes:
            law["notes"] = law_notes
        if preamble:
            law["preamble"] = preamble
        if conflict:
            law["status_conflict"] = conflict
        if stato == "a termine scaduto":
            law["expired"] = True
        if stato.startswith("incostituzionale"):
            law["unconstitutional"] = True
        laws.append(law)
    seen = {}
    for law in laws:
        seen.setdefault(law["key"], []).append(law["source"])
    dups = {k: v for k, v in seen.items() if len(v) > 1}
    out = write_model(REGION, laws)
    by = {}
    for x in laws:
        by.setdefault(x["kind"], {}).setdefault(x["status"], 0)
        by[x["kind"]][x["status"]] += 1
    years = sorted(x["date"][:4] for x in laws if x["date"])
    info = {"region": REGION, "site": SITE + "/leggi-e-archivi/codice-provinciale/",
            "licence": "Nessuna licenza dichiarata sul sito (Codice provinciale del Consiglio della "
                       "Provincia autonoma di Trento)",
            "format": "HTML (esportazione Word), testo vigente ('ultimo testo') e scheda ('info') per atto",
            "acts": len(laws), "by_kind_status": by,
            "period": [years[0], years[-1]] if years else None,
            "problems": problems, "duplicate_keys": dups}
    provenance(REGION, info)
    log("wrote", out, len(laws), "acts,", len(problems), "problems,", len(dups), "dup keys")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "convert"])
    ap.add_argument("--pause", type=float, default=1.0)
    ap.add_argument("--types", default="LPR,DPP,DGP")
    ap.add_argument("--refresh-lists", action="store_true")
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a)
    else:
        convert(a)  # noqa: F821
