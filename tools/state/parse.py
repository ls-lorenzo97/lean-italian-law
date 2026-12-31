"""Parse every downloaded state act into a compact article model.

  python3 -I tools/state/parse.py [--jobs 4] [--only 1993]

Reads the yearly ZIPs written by tools/fetch_state.py (data/raw/state/V/ and,
for the original text of acts repealed in full, data/raw/state/O3/) and
writes one gzipped JSON-lines file per ZIP to data/model/state/<mode>/.
Each line is one act:

  key      "kind:yyyy-mm-dd;number", the URN of the act without the issuer
           ("decreto.legislativo:2006-04-03;152")
  urn      the full urn:nir alias Normattiva gives
  akn      the AKN work URI ("/akn/it/act/decretoLegislativo/stato/...")
  issuer   "stato", "ministero.grazia.e.giustizia", ... (from the URN)
  kind, date, number
  codred   the Gazzetta Ufficiale "codice redazionale"
  title, pub (publication date), version (date of the consolidated text)
  file     ZIP member the act came from
  parts    the body and every attachment, each with its articles:
           {"name": "", "articles": [...]} for the body,
           {"name": "Allegato A", ...} for attachments
  mods     the provisions this act amends (activeModifications):
           [[source article eId, destination href], ...]
  events   lifecycle dates

and each article:

  e        AKN eId ("art_16-bis"), n: its number as printed ("Art. 16-bis."; "Art. 1" too
           where the source serves the article apart and prints "ART. 1" or "Articolo primo"),
  d        designation [num, latin rank, dot, slash] or null ("Articolo unico")
  h        heading
  c        commi: [{"n": "2-bis.", "e": eId, "t": text,
                    "r": [[start, end, href], ...],   tagged references
                    "x": true if the comma is a repeal stub}]
  x        true if the whole article is a repeal stub
  c[].note true for Normattiva's editorial notes after the text ("AGGIORNAMENTO (3) ...")
  note     the stub's words when x ("ARTICOLO ABROGATO DAL D.LGS. ...")
  ins      true if some of its text was inserted by a later act ("((...))")
  noart    true for a text without articles, kept whole as one entry. Where the source serves the
           articles of an annex one by one, the words before an article ("Riforma delle tasse...",
           the preamble of an agreement) are such an entry of the annex, before the article

Text keeps the amendment markers "((" and "))" so later steps can tell
inserted text apart; authorial notes are dropped. Nothing is guessed: an
article whose number cannot be read keeps d = null.
"""
import argparse
import base64
import binascii
import glob
import gzip
import json
import multiprocessing as mp
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from copies import commi_once  # noqa: E402
from desig import COMMA_NUM, comma_place, label_of_num, next_comma, parse_desig  # noqa: E402
from signs import put_right  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
RAW = os.path.join(ROOT, "data", "raw", "state")
MODEL = os.path.join(ROOT, "data", "model", "state")
A = "{http://docs.oasis-open.org/legaldocml/ns/akn/3.0}"
NA = "{http://normattiva.it/akn/vocabulary}"

# The line Normattiva writes in place of what is repealed. The noun is misspelt now and then (ARTCOLO, ARICOLO,
# COMMMA, PROVVIDEMENTO, PROVVEIMENTO, DECREDO), and so is the verb (ABROGRATO, HA CONFERNATO, HA COMFERMATO).
STUB = re.compile(
    r"^\W*(?:(?:AR\w{2,6}OLO|ART\.|ARTICOLI|COMM+A|COMMI|PERIODO|LETTERA|NUMERO|PARAGRAFO|CAPO|TITOLO)\s+"
    r"(?:UNICO\s+)?(?:DA\s+RITENERSI\s+)?(?:ABROGR?AT|A?SOPPRESS|NON\s+PIU'?\s+PREVIST|SOSTITUIT)"
    r"|(?:P+ROVV\w+TO|D+ECRE[TD]O|LEGGE|ATTO|ORDINANZA|D\.P\.R\.?)\s+"
    r"(?:ABROGR?AT|REVOCAT|ABOLIT|ANNULLAT|DECADUT|NON\s+CONVERTIT|SOPPRESS)"
    r"|DECRETO-LEGGE\s+(?:DECADUTO|NON\s+CONVERTITO)"
    r"|IL\s+PRESENTE\s+(?:ARTICOLO|COMMA)\s+E'\s+SOSTITUITO"
    r"|(?:(?:IL|LA|LE|I)\s+)?(?:D\.|L\.|R\.|REGIO\s|DECRETO|LEGGE).{0,400}?\bHA\s+(?:"
    r"(?:(?:NUOVAMENTE\s+)?(?:RI)?CO[NM]FER[NM]ATO|RIPROPOSTO|DISPOSTO)\s+(?:L'\s?ABROGAZIONE|LA\s+SOPPRESSIONE)"
    r"|DISPOSTO\b.{0,120}?\bCHE\b,?(?:\s+A\s+DECORRERE\s+DAL\s+[^,]{1,30},)?\s+(?:IL\s+PRESENTE\s+(?:ARTICOLO|COMMA)|L'ART\.\s+[\w-]+)"
    r"\s+E'\s+(?:ABROGATO|SOPPRESSO|SOSTITUITO)"
    r"|SOSTITUITO\s+GLI\s+ARTICOLI\s+.{1,30}?\s+CON\s+L'ATTUALE\b))",
    re.I)
# what the line may write in small letters: the month of a date, "n.", and the "bis" of "4-bis"
_SMALL = re.compile(r"\b(?:gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre|n)\b|(?<=\d-)[a-z]+")
_URN = re.compile(r"^urn:nir:([^:]+):([^:]+):(\d{4}-\d{2}-\d{2})(?:;(.+))?$")


def _in_capitals(line: str) -> bool:
    letters = [c for c in _SMALL.sub("", line) if c.isalpha()]
    return sum(c.isupper() for c in letters) >= 0.8 * len(letters)


def is_stub(text: str) -> bool:
    """The whole text says the provision was repealed, replaced or lapsed: every line of it is in capitals, for a line
    in small letters after a repealed comma is law."""
    t = text.replace("((", " ").replace("))", " ").strip(" .;\n\t")
    return bool(STUB.match(" ".join(t.split()))) and all(_in_capitals(ln) for ln in t.split("\n"))


def flatten(el, out: list, refs: list) -> None:
    """Append el's text to out (a list of strings), recording tagged refs."""
    tag = el.tag
    if tag == A + "authorialNote":
        if el.tail:
            out.append(el.tail)
        return
    if tag == A + "ref":
        start = sum(len(s) for s in out)
        inner = []
        flatten_children(el, inner, [])
        s = "".join(inner)
        out.append(s)
        refs.append([start, start + len(s), el.get("href") or ""])
    else:
        if tag in (A + "p", A + "point", A + "list", A + "intro", A + "num") and out and not out[-1].endswith("\n"):
            out.append("\n")
        flatten_children(el, out, refs)
    if el.tail:
        out.append(el.tail)


def flatten_children(el, out: list, refs: list) -> None:
    if el.text:
        out.append(el.text)
    for c in el:
        flatten(c, out, refs)


def norm(text: str, refs: list):
    """Collapse runs of spaces (keeping line breaks) and shift ref spans."""
    out = []
    mapping = [0] * (len(text) + 1)
    prev_space = False
    for i, ch in enumerate(text):
        mapping[i] = len(out)
        if ch in " \t\r\xa0":
            if prev_space:
                continue
            out.append(" ")
            prev_space = True
        elif ch == "\n":
            if out and out[-1] == " ":
                out.pop()
                mapping[i] = len(out)
            out.append("\n")
            prev_space = True
        else:
            out.append(ch)
            prev_space = False
    mapping[len(text)] = len(out)
    s = "".join(out)
    s2 = s.strip()
    lead = len(s) - len(s.lstrip())
    rs = [[max(0, mapping[a] - lead), max(0, mapping[b] - lead), h] for a, b, h in refs]
    return s2, rs


def text_of(el):
    out, refs = [], []
    flatten_children(el, out, refs)
    return norm("".join(out), refs)


def parse_article(art) -> dict:
    num_el = art.find(A + "num")
    num = " ".join((num_el.text or "").split()) if num_el is not None else ""
    head_el = art.find(A + "heading")
    heading = " ".join("".join(head_el.itertext()).split()) if head_el is not None else ""
    label = label_of_num(num) if num else None
    d = None
    if label:
        try:
            d = list(parse_desig(label))
        except ValueError:
            d = None
    commi = []
    paras = [c for c in art if c.tag in (A + "paragraph", A + "list", A + "content", A + "intro")]
    if not paras:  # some old acts put text straight under the article
        t, r = text_of(art)
        commi.append({"n": "", "e": "", "t": t, "r": r})
    for p in paras:
        pn = p.find(A + "num")
        cn = " ".join((pn.text or "").split()) if pn is not None else ""
        if pn is not None:
            p = _without(p, pn)
        t, r = text_of(p)
        if not t and not cn:
            continue
        commi.append({"n": cn, "e": p.get("eId") or "", "t": t, "r": r})
    commi = commi_once(split_merged(split_notes(commi)))
    a = {"e": art.get("eId") or "", "n": num, "d": d, "h": heading, "c": commi}
    mark_repealed(a)
    return a


_MARK = re.compile(r"\(\(\d+[a-z]?\)\)")  # "((3))", "((110a))": the number of a note, not text
# what may stand before the line: the article's own number ("Art. 11 bis.\n\n((ARTICOLO ABROGATO", "Art. art. 1 ((", or
# "Art" alone), or the comma's ("4. COMMA ABROGATO")
_OWN_NUMBER = re.compile(r"^\W*(?:Art(?:icolo)?\b[^\n]{0,30}?(?=\n|\(\()|(?:\d+|l)(?:[ \-]?[a-z]+)?[ .)]*(?=\(\(|[A-Z]{4}))")
# what may follow it, in the last article: the formula of promulgation, the date and the signatures, or the words an
# annex ends with ("Visto, d'ordine di Sua Maesta' il Re: ...", "Il Presidente del Consiglio dei Ministri\nANDREOTTI")
_CLOSING = re.compile(r"(?:\n|\)\))\W*(?:Ordiniamo\b|(?:La|Il)\s+presente\s+(?:legge|[Dd]ecreto)\s*,?\s+munit[ao]\b|Dat[ao]\s+a\b|Visto\b"
                      r"|Il\s+Presidente\s+del\s+Consiglio(?:\s+dei\s+Ministri)?[ \t]*(?:\n|$))")


def repeal_line(text: str) -> str:
    """The line that says the provision is repealed, where the text holds nothing else but the provision's own number
    before it and the closing words of the act after it; otherwise "". Before any other text the line is not enough:
    it may speak of one comma."""
    t = _OWN_NUMBER.sub("", _MARK.sub(" ", text), count=1)
    end = _CLOSING.search(t)
    t = t[:end.start()] if end else t
    return t if is_stub(t) else ""


def mark_repealed(a: dict) -> None:
    """Mark the article a (a["x"], with the line in a["note"]) or the commi of it (c["x"]) that are repealed, and the
    article whose text has words inserted later (a["ins"])."""
    law = [c for c in a["c"] if not c.get("note")]
    full = "\n\n".join(_MARK.sub(" ", c["t"]) for c in law)
    line = repeal_line(full)
    if line:
        a["x"] = True
        a["note"] = " ".join(line.replace("((", "").replace("))", "").split())[:300]
    else:
        for c in law:
            if repeal_line(c["t"]):
                c["x"] = True
    if "((" in full:
        a["ins"] = True


# Normattiva's editorial notes follow the text of an article after a rule of dashes:
# "-------------\n\nAGGIORNAMENTO (3)\n\nLa L. ... ha disposto ...". They are not law.
_RULE = re.compile(r"(?:^|\n)[ \t]*-{5,}[ \t]*(?:\n|$)")
# a rule of dashes starts a note only when a note head follows it; otherwise it is a table's rule
# ("-----|----", "Totale Entrate L. ...") and the text goes on
_NOTE_HEAD = r"(?:AGGIORN|AGGIORAM|Nota\b|Note\b|NOTE\b|\(\d+\)|\d+\)\s)"
_NOTE_START = re.compile(r"^\W*(?:AGGIORN|AGGIORAM|-{5,}[ \t]*\n\s*" + _NOTE_HEAD + ")")
_NOTE_AFTER = re.compile(r"\s*" + _NOTE_HEAD)


# the notes the Gazzetta Ufficiale prints after an act (DPR 1092/1985, art. 10): "AVVERTENZA:\nIl testo
# delle note qui pubblicato e' stato redatto ...", then the texts of the acts cited, with their own
# numbered commi. Everything after it in the article is notes.
_GU_NOTES = re.compile(r"(?:^|\n)[ \t]*AVVERTENZA[ \t]*:?[ \t]*(?:\n\s*)?Il\s+testo\s+delle\s+note\b", re.I)


def split_notes(commi: list) -> list:
    """Mark the editorial notes at the end of an article (c["note"] = True)."""
    out, notes, gu = [], False, False
    for c in commi:
        if gu:
            out.append({**c, "note": True})
            continue
        g = _GU_NOTES.search(c["t"])
        if g:
            head = c["t"][:g.start()].rstrip()
            tail = c["t"][g.start():].lstrip("\n")
            if head:
                out.append({**c, "t": head, "r": [r for r in c["r"] if r[1] <= len(head)]})
            out.append({"n": "" if head else c.get("n", ""), "e": "" if head else c.get("e", ""), "t": tail,
                        "r": [[a - (len(c["t"]) - len(tail)), b - (len(c["t"]) - len(tail)), h]
                              for a, b, h in c["r"] if a >= len(c["t"]) - len(tail)],
                        "note": True})
            gu = True
            continue
        if notes and (c.get("n") or "__para" in (c.get("e") or "")) and not _NOTE_START.match(c["t"]):
            notes = False  # a note may sit in the middle of an article: the next comma ends it
        if notes or _NOTE_START.match(c["t"]):
            notes = True
            out.append({**c, "note": True})
            continue
        m = next((r for r in _RULE.finditer(c["t"]) if _NOTE_AFTER.match(c["t"], r.end())), None)
        if m:
            head = c["t"][:m.start()].rstrip()
            out.append({**c, "t": head, "r": [r for r in c["r"] if r[1] <= len(head)]})
            tail = c["t"][m.start():].lstrip("\n")
            out.append({"n": "", "e": "", "t": tail,
                        "r": [[a - (len(c["t"]) - len(tail)), b - (len(c["t"]) - len(tail)), h]
                              for a, b, h in c["r"] if a >= len(c["t"]) - len(tail)],
                        "note": True})
            notes = True
            continue
        out.append(c)
    return out


# "\n17. ", "\n((3-bis. ", "\n((6)). ", "\n((6.Il bilancio" and "\n2 Le parti" (no dot: only the next number, then a capital)
_NUMHEAD = re.compile(r"\n[ \t]*(?:\(\([ \t]*)?(\d+)(?:[ \t\-]*([a-z]+))?(?:\)\))?(?:\.[ \t]+(?=\S)|\.(?=[A-Z][a-z']|\(\()|(?P<nodot>[ \t]+(?=[A-Z])))")
_CNUM = re.compile(rf"^\(*\s*({COMMA_NUM})")
_AFTER_MARKER = re.compile(r"(?:(?<=[.;] \(\d\))|(?<=[.;] \(\d\d\))|(?<=[.;] \(\d\d\d\))) (?=\d+\.[ \t]+[A-Z])")


def _rank(lat: str):
    """1 for a plain number, 2 for bis, ...; None for a word that is not a Latin ordinal."""
    if not lat:
        return 1
    from desig import LATIN
    return LATIN.get(lat.lower())


def inside_quote(t: str, start: int, pos: int) -> bool:
    """A quotation opened since start is still open at pos and closes later: the
    number heads a comma of the quoted text. A quotation that never closes (a
    closing mark lost in the source) does not hide the commi that follow."""
    before, rest = t[start:pos], t[pos:]
    for o, c in (("\u201c", "\u201d"), ("\u00ab", "\u00bb")):
        bal = before.count(o) - before.count(c)
        if bal > 0 and rest.count(c) - rest.count(o) >= bal:
            return True
    return False


# 'L'articolo 4 della legge n. 898 e' sostituito dal seguente: "Art. 4. - 1. La domanda ...' : the
# numbers that follow are the replacement article's commi until a closing mark ends a sentence
_REPLACEMENT_OPEN = re.compile(r"seguent[ei]\s*:\s*\"\s*(?:\(?\s*Art(?:icolo|\.)\s*\d|(\d+)\.\s)")
_REPLACEMENT_CLOSE = re.compile(r"\"\s*\)*\s*[.;]")


def inside_replacement(before: str, n: int) -> bool:
    """A straight-quoted replacement opened in before is still open at its end, and n could be one
    of its own commi. A replacement article's commi start at 1; a replacement comma's at its own
    number. Normattiva sometimes drops the closing quote, so a number far past the replacement's own
    ("90." after '"5. ...') is the next comma of the amending act."""
    last = None
    for last in _REPLACEMENT_OPEN.finditer(before):
        pass
    if last is None or _REPLACEMENT_CLOSE.search(before, last.end()):
        return False
    return n <= int(last.group(1) or 1) + 12


def split_merged(commi: list) -> list:
    """"16. COMMA ABROGATO DALLA L. ...\n17. con decreto ...": Normattiva sometimes puts the next
    comma in the same paragraph. Split at a line that starts with the next numbers, outside quotes."""
    out = []
    for c in commi:
        m0 = _CNUM.match(c.get("n") or "")
        if not c.get("n") and not c.get("note"):
            # older acts: every comma in one paragraph, "1. ...\n2. ...": number from the text
            m1 = re.match(r"\(*\s*(\d+)(?:[ \t\-]*([a-z]+))?\.(?:[ \t]+(?=\S)|(?=[A-Z][a-z'\u2019]|\(\())", c["t"])  # "1.Il fondo"
            if m1:
                n0 = m1.group(1) + ("-" + m1.group(2) if m1.group(2) else "") + "."
                c = {**c, "n": n0, "t": c["t"][m1.end():],
                     "r": [[p - m1.end(), q - m1.end(), h] for p, q, h in c["r"] if p >= m1.end()]}
                m0 = _CNUM.match(n0)
        if c.get("note") or not m0:
            out.append(c)
            continue
        lat0 = re.match(rf"\(*\s*{COMMA_NUM}[ \t\-]*([a-z]+)", c.get("n") or "")
        # "... del codice penale. (77) 2. I dirigenti ...": the next comma after an update marker,
        # on the same line; a newline in place of the space keeps every offset
        t = _AFTER_MARKER.sub("\n", c["t"])
        cur, start = comma_place(m0.group(1), _rank(lat0.group(1) if lat0 else "")), 0
        pieces = []
        for m in _NUMHEAD.finditer(t):
            n = comma_place(m.group(1), _rank(m.group(2) or ""))
            if n[1] is None:
                continue
            before = t[start:m.start()]
            curly = inside_quote(t, start, m.start()) or inside_replacement(before, n[0])
            nxt = next_comma(cur, n)
            if m.group("nodot") is not None and not nxt:
                continue
            capital = re.match(r"[ \t]*(?:\(\()?[A-Z]", t[m.end():m.end() + 4])
            near = n[0] <= cur[0] + 3 or capital and n[0] <= cur[0] + 12  # commi gone without a stub
            later = nxt if cur[2] or n[2] else cur < n and near  # 1 is after 01, and 02 before 2 is after 1
            if not later or curly or (before.count('"') % 2 and not nxt):
                continue
            pieces.append((start, m.start(), None))
            start = m.start() + 1
            cur = n
        if not pieces:
            out.append(c)
            continue
        pieces.append((start, len(t), None))
        for i, (a, b, _) in enumerate(pieces):
            seg = t[a:b]
            if i == 0:
                n = c["n"]
                body = seg.rstrip()
            else:
                hm = re.match(r"[ \t]*(?:\(\([ \t]*)?(\d+(?:[ \t\-]*[a-z]+)?)(?:\)\))?(?:\.[ \t]+|\.(?=[A-Z]|\(\()|[ \t]+(?=[A-Z]))", seg)
                n = hm.group(1).replace(" ", "") + "."
                body = seg[hm.end():].rstrip()
                a += hm.end()
            out.append({"n": n, "e": c["e"] if i == 0 else (c.get("e") or "") + "~" + n.rstrip("."), "t": body,
                        "r": [[p - a, q - a, h] for p, q, h in c["r"] if a <= p < a + len(body)]})
    return out


def _without(el, child):
    """A shallow copy of el without one child (the comma number)."""
    cp = ET.Element(el.tag, el.attrib)
    cp.text = el.text
    for c in el:
        if c is not child:
            cp.append(c)
    return cp


def articles_in(container) -> list:
    """Articles in document order, at any depth (chapters, sections, ...)."""
    out = []
    stack = [iter(container)]
    while stack:
        try:
            el = next(stack[-1])
        except StopIteration:
            stack.pop()
            continue
        if el.tag == A + "article":
            out.append(parse_article(el))
        elif el.tag in (A + "attachments", A + "attachment", A + "meta", A + "authorialNote"):
            continue
        else:
            stack.append(iter(el))
    return out


def parse_meta(act) -> dict:
    meta = act.find(A + "meta")
    m = {}
    if meta is None:
        return m
    ident = meta.find(A + "identification")
    work = ident.find(A + "FRBRWork") if ident is not None else None
    if work is not None:
        for al in work.findall(A + "FRBRalias"):
            if al.get("name") == "urn:nir":
                m["urn"] = al.get("value")
            elif al.get("name") == "eli":
                m["eli"] = al.get("value")
        u = work.find(A + "FRBRuri")
        if u is not None:
            m["akn"] = u.get("value")
    expr = ident.find(A + "FRBRExpression") if ident is not None else None
    if expr is not None:
        dt_ = expr.find(A + "FRBRdate")
        if dt_ is not None:
            m["version"] = dt_.get("date")
    pub = meta.find(A + "publication")
    if pub is not None:
        m["pub"] = pub.get("date")
        m["gu"] = pub.get("number") or pub.get("name") or ""
    life = meta.find(A + "lifecycle")
    if life is not None:
        m["events"] = [e.get("date") for e in life.findall(A + "eventRef")]
    mods = []
    an = meta.find(A + "analysis")
    if an is not None:
        am = an.find(A + "activeModifications")
        if am is not None:
            for tm in am:
                s = tm.find(A + "source")
                d = tm.find(A + "destination")
                if s is not None and d is not None:
                    mods.append([s.get("href") or "", d.get("href") or ""])
    m["mods"] = mods
    for el in meta.iter():
        if el.tag.endswith("}title") and "eli" in el.tag and (el.text or "").strip():
            m["title"] = " ".join(el.text.split())
            break
        if el.tag.endswith("}id_local") and el.text:
            m["codred"] = el.text.strip()
    if "codred" not in m:
        for el in meta.iter():
            if el.tag.endswith("}id_local") and el.text:
                m["codred"] = el.text.strip()
                break
    return m


# Codes enacted as an annex (c.c., c.p., codice del turismo, ...): Normattiva gives each
# article its own <doc>, named "CODICE CIVILE-art. 1" or just "Allegato 1 ...", whose
# text starts with "ART. 1" (after the annex's own heading, for the first one).
_DOC_NAME = re.compile(r"^(.*?)\s*-\s*art\.\s*(.*)$", re.I)
_DOC_LABEL = re.compile(r"^[ \t(]*(?:ART(?:ICOLO)?|Art(?:icolo)?)\.?[ \t]*(\d+(?:[ \t\-]*[A-Za-z]+)?(?:\.\d+)?)[ \t]*[.)]*[ \t]*$", re.M)
# agreements put it in words ("Article premier") and number the others: read only where the doc is named after art. 1.
# "Articolo I" is not taken: the articles after it are II, III, ... and are not read
_FIRST_LABEL = re.compile(r"^[ \t(]*(?:ART(?:ICOLO)?|Art(?:icolo)?)\.?[ \t]*([Pp]rimo|PRIMO)[ \t]*[.)]*[ \t]*$", re.M)
_ROMAN_LABEL = re.compile(r"^[ \t(]*(?:ART(?:ICOLO)?|Art(?:icolo)?)\.?[ \t]*[IVXLC]+[ \t]*[.)]*[ \t]*$", re.M)
_HEAD = re.compile(r"^[ \t]*(\(\(?)?[ \t]*(\d+(?:[ \t\-]*[a-z]+)?)\.(?=\s)", re.M)


class _NameLine:
    """A match-like label whose number the doc's name gives."""
    def __init__(self, label, start, end):
        self._label, self._start, self._end = label, start, end

    def group(self, i):
        return self._label

    def start(self):
        return self._start

    def end(self):
        return self._end


def _no_article(t: str, r: list) -> dict:
    """A text without articles, kept whole."""
    return {"e": "", "n": "", "d": None, "h": "", "c": [{"n": "", "e": "", "t": t, "r": r}], "noart": True}


def _only_heading(before: str) -> bool:
    """Nothing but an annex's heading: "Allegato 1", a line in brackets, lines in capitals."""
    for ln in before.split("\n"):
        ln = ln.strip()
        letters = [ch for ch in ln if ch.isalpha()]
        if ln and not (re.match(r"^\(*\s*allegat", ln, re.I) or ln.startswith("(")
                       or letters and sum(ch.isupper() for ch in letters) >= 0.8 * len(letters)):
            return False
    return True


def _named_label(t: str, number: str):
    """The line that starts the article a <doc> is named after, or None. A text that goes on with the next
    article holds more than one, and is not the article of its name."""
    labels = []
    for m in _DOC_LABEL.finditer(t):
        try:
            labels.append((tuple(parse_desig(m.group(1))), m))
        except ValueError:
            pass
    try:
        want = tuple(parse_desig(number))
    except ValueError:
        return None
    if want == (1, 0, 0, 0):
        labels += [(want, _NameLine("1", m.start(), m.end())) for m in _FIRST_LABEL.finditer(t)]
        labels.sort(key=lambda x: x[1].start())
    at = next((i for i, (d, _) in enumerate(labels) if d == want), None)
    if at is None or at + 1 < len(labels) and labels[at + 1][0] == (want[0] + 1, 0, 0, 0):
        return None
    if _ROMAN_LABEL.search(t, 0, labels[at][1].start()):
        return None  # "ART. I" is the article, and the label found is of an article it quotes
    return labels[at][1]


def doc_article(name: str, t: str, r: list):
    """(part name, article) for a <doc> that holds one article, or None.

    Before "ART. 1" may stand the annex's heading in capitals, which is left out. Where the doc is named after
    the article ("Allegato B-art. 1") any words may: the first article of an annex carries its title in small
    letters ("Riforma delle tasse sulla cicoria e sul glucosio."), or the preamble of the decree or agreement the
    annex is, and another article the heading of the section it opens. They are the article's "_opening", a text
    without articles."""
    nm = _DOC_NAME.match(name)
    m = _DOC_LABEL.search(t, 0, 1500)
    lead_ws = len(t) - len(t.lstrip())
    first = t[lead_ws:].split("\n", 1)[0]
    if nm and re.sub(r"[\s.]", "", first).lower() == re.sub(r"[\s.]", "", name).lower():
        # "Testo unico-art. 2" on the first line: the doc's own name is the article's label
        m = _NameLine(nm.group(2).strip().rstrip("."), lead_ws, lead_ws + len(first))
    if nm and not m:
        # "CODICE DI PROCEDURA CIVILE-art. 149 bis" whose text starts "149-bis.": the number alone
        fm = re.match(r"[ \t(]*(\d+(?:[ \t\-]*[A-Za-z]+)?)[ \t]*[.)]*[ \t]*$", first)
        try:
            if fm and tuple(parse_desig(fm.group(1))) == tuple(parse_desig(nm.group(2).strip())):
                m = _NameLine(fm.group(1), lead_ws, lead_ws + len(first))
        except ValueError:
            pass
    opening = None
    if not m or not _only_heading(t[:m.start()]):
        m = _named_label(t, nm.group(2).strip()) if nm else None
        if not m:
            return None
        opening = t[:m.start()].rstrip()
    label = m.group(1)
    try:
        d = list(parse_desig(label))
    except ValueError:
        return None
    if nm:
        try:
            if tuple(parse_desig(nm.group(2).strip())) != tuple(d):
                return None
        except ValueError:
            return None
    prefix = (nm.group(1).strip() if nm else name.strip())
    body_start = m.end()
    rest = t[body_start:]
    lead = len(rest) - len(rest.lstrip())
    body_start += lead
    head = ""
    hm = re.match(r"\(\(\s*(\([^\n]*\))\.?\s*\)\)[ \t]*\n|(\([^\n]{2,300}\))\.?[ \t]*\n", t[body_start:])
    if hm and not is_stub(hm.group()):  # "((ARTICOLO ABROGATO DAL ...))" is the text, not a heading
        head = (hm.group(1) or hm.group(2) or "").strip("() ")
        nxt = t[body_start + hm.end():]
        body_start += hm.end() + (len(nxt) - len(nxt.lstrip()))
    body = t[body_start:]
    rs = [[a - body_start, b - body_start, h] for a, b, h in r if a >= body_start]
    heads = [x for x in _HEAD.finditer(body)]
    commi = []
    if heads and heads[0].start() < 5:
        bounds = [x.start() for x in heads] + [len(body)]
        for x, (a, b) in zip(heads, zip(bounds, bounds[1:])):
            seg = body[a:b]
            st = len(seg) - len(seg.lstrip())
            seg = seg.strip()
            commi.append({"n": x.group(2).replace(" ", "") + ".", "e": "", "t": seg,
                          "r": [[p - a - st, q - a - st, h] for p, q, h in rs if a <= p < b]})
    else:
        commi.append({"n": "", "e": "", "t": body.strip(), "r": [[p - (len(body) - len(body.lstrip())), q - (len(body) - len(body.lstrip())), h] for p, q, h in rs]})
    commi = split_notes(commi)
    art = {"e": "", "n": "Art. " + label, "d": d, "h": head, "c": commi, "doc": True, "_raw": (t, r), "_named": bool(nm)}
    mark_repealed(art)
    if opening:
        art["_opening"] = _no_article(opening, [[a, min(b, len(opening)), h] for a, b, h in r if a < len(opening)])
    return prefix, art


def add_doc(parts: list, doc_parts: dict, prefix: str, art: dict) -> bool:
    """Put the article of a one-article <doc> in the part of its annex, after the ones already there.

    An article with an opening, where the part holds one of its number or a later one, begins a second text of the
    same name (two agreements, each "Accordo"). Where the part holds that article alone, the second text has a part
    of its own, and the articles to come go there. Elsewhere False, and nothing is put: the articles to come,
    of either text, go on being put in the first part."""
    opening = art.pop("_opening", None)
    at, d = doc_parts.get(prefix), tuple(art["d"])
    there = [tuple(x["d"]) for x in parts[at]["articles"] if x.get("d")] if at is not None else []
    if opening and there == [d]:
        at = None
    elif opening and any(x >= d for x in there):
        return False
    if at is None:
        at = doc_parts[prefix] = len(parts)
        parts.append({"name": prefix, "articles": [], "docs": True})
    parts[at]["articles"].extend([opening, art] if opening else [art])
    return True


def parse_xml(data: bytes, member: str) -> dict:
    root = ET.fromstring(data)
    act = root[0]
    m = parse_meta(act)
    urn = m.get("urn") or ""
    um = _URN.match(urn)
    if um:
        issuer, kind, date, number = um.groups()
    else:
        issuer = kind = date = number = None
    body = act.find(A + "body")
    parts = [{"name": "", "articles": articles_in(body) if body is not None else []}]
    doc_parts = {}  # part name -> index, for the one-article <doc>s of a code
    atts = act.find(A + "attachments")
    if atts is not None:
        for i, att in enumerate(atts.findall(A + "attachment")):
            doc = att.find(A + "doc")
            if doc is None:
                continue
            name = doc.get("name") or f"Allegato {i + 1}"
            mb = doc.find(A + "mainBody")
            arts = articles_in(mb) if mb is not None else []
            if not arts and mb is not None:
                t, r = text_of(mb)
                da = doc_article(name, t, r)
                if da is not None and add_doc(parts, doc_parts, *da):
                    continue
                arts = [_no_article(t, r)]
            parts.append({"name": name, "articles": arts})
    # a lone "Art. N" heading in an annex is a section, not a code: a code has many such docs
    for i, p in enumerate(parts):
        if p.get("docs") and len(p["articles"]) < 3 and not any(x.get("_named") for x in p["articles"]):
            parts[i] = {"name": p["name"], "articles": [
                {"e": "", "n": "", "d": None, "h": "", "noart": True,
                 "c": [{"n": "", "e": "", "t": x["_raw"][0], "r": x["_raw"][1]}]} for x in p["articles"]]}
    for p in parts:
        for x in p["articles"]:
            x.pop("_raw", None)
            x.pop("_named", None)
    pre = act.find(A + "preamble")
    preamble = text_of(pre) if pre is not None else ("", [])
    return {
        "key": f"{kind}:{date};{number}" if kind else None,
        "urn": urn, "akn": m.get("akn"), "issuer": issuer, "kind": kind, "date": date,
        "number": number, "codred": m.get("codred"), "title": m.get("title", ""),
        "pub": m.get("pub"), "version": m.get("version"), "eli": m.get("eli"),
        "file": member, "parts": parts, "mods": m.get("mods", []), "events": m.get("events", []),
        "preamble": {"t": preamble[0], "r": preamble[1]},
    }


_BLANK = b"\xef\xbb\xbf \t\r\n"


def xml_bytes(data: bytes) -> bytes:
    """The XML of one member of an export. The ready-made collections pad some files with NUL bytes
    after the root element, and some members (in the collections and in the yearly exports alike) are
    the base64 text of the file instead of the file."""
    data = data.replace(b"\x00", b"")
    if data.lstrip(_BLANK)[:1] not in (b"", b"<"):
        try:
            decoded = base64.b64decode(b"".join(data.split()), validate=True)
        except (binascii.Error, ValueError):
            return data
        if decoded.lstrip(_BLANK)[:1] == b"<":
            return decoded.replace(b"\x00", b"")
    return data


def parse_zip(job) -> tuple:
    path, out = job
    if os.path.exists(out) and os.path.getmtime(out) >= max(os.path.getmtime(path), os.path.getmtime(__file__)):
        return path, -1, 0  # parsed since the archive and this parser last changed
    n = errs = 0
    tmp = out + ".tmp"
    with zipfile.ZipFile(path) as z, gzip.open(tmp, "wt", encoding="utf-8", compresslevel=5) as o:
        for info in z.infolist():
            if info.is_dir() or not info.filename.lower().endswith(".xml"):
                continue
            try:
                act = parse_xml(xml_bytes(z.read(info)), info.filename)
            except ET.ParseError as e:
                act = {"key": None, "file": info.filename, "error": str(e)[:200]}
                errs += 1
            o.write(put_right(json.dumps(act, ensure_ascii=False, separators=(",", ":"))) + "\n")
            n += 1
    os.replace(tmp, out)
    return path, n, errs


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--only", default="")
    p.add_argument("--mode", default="V", choices=["V", "O3"])
    a = p.parse_args()
    src = sorted(glob.glob(os.path.join(RAW, a.mode, "*.zip")))
    if a.only:  # one or more substrings of the window names, comma-separated
        src = [s for s in src if any(o and o in os.path.basename(s) for o in a.only.split(","))]
    os.makedirs(os.path.join(MODEL, a.mode), exist_ok=True)
    jobs = [(s, os.path.join(MODEL, a.mode, os.path.basename(s)[:-4] + ".jsonl.gz")) for s in src]
    total = 0
    with mp.Pool(a.jobs) as pool:
        for path, n, errs in pool.imap_unordered(parse_zip, jobs):
            if n >= 0:
                total += n
                print(os.path.basename(path), n, "acts", errs, "errors", flush=True)
    print("parsed", total, "acts")


if __name__ == "__main__":
    main()
