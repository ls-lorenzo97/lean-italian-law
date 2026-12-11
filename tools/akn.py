"""Turn Normattiva sources into the neutral article model.

  python3 -I tools/akn.py            writes data/model/{cost,preleggi,cc,cp}.json

Old codes come as Akoma Ntoso XML, one <doc> per article; the Constitution
comes as the API's article HTML. Update notes ("AGGIORNAMENTO") are editorial
and dropped; amendment markers "((...))" are removed; tagged <ref> elements are
kept with their character span in the article text.
"""
import base64
import glob
import html
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from codes import REGISTRY  # noqa: E402
from desig import LATIN_RE, label_of_num, numbering_faults, parse_desig  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
MODEL = os.path.join(ROOT, "data", "model")
AKN = "{http://docs.oasis-open.org/legaldocml/ns/akn/3.0}"

ACTS = {
    "cost": {"title": "Costituzione della Repubblica italiana",
             "urn": "urn:nir:stato:costituzione:1947-12-27", "date": "1947-12-27"},
    "preleggi": {"title": "Disposizioni sulla legge in generale (preleggi)",
                 "urn": "urn:nir:stato:regio.decreto:1942-03-16;262",
                 "folder": "REGIO DECRETO_19420316_262",
                 "prefix": "Disposizioni sulla legge in generale"},
    "cc": {"title": "Codice civile",
           "urn": "urn:nir:stato:regio.decreto:1942-03-16;262",
           "folder": "REGIO DECRETO_19420316_262", "prefix": "CODICE CIVILE"},
    "cp": {"title": "Codice penale",
           "urn": "urn:nir:stato:regio.decreto:1930-10-19;1398",
           "folder": "REGIO DECRETO_19301019_1398", "prefix": "Codice Penale"},
}

for _c in REGISTRY:
    ACTS[_c.key] = {"title": _c.title, "urn": f"urn:nir:stato:{_c.kind}:{_c.date};{_c.number}",
                    "folder": _c.folder, "layout": _c.layout, "prefix_rx": _c.prefix or None,
                    "date": _c.date, "rubric_line": _c.rubric_line}
for _k, _d in (("cost", "1947-12-27"), ("preleggi", "1942-03-16"), ("cc", "1942-03-16"), ("cp", "1930-10-19")):
    ACTS[_k]["date"] = _d

_NOTE_MARK = re.compile(r"\(\(\s*\d+[a-z]?\s*\)\)|(?<=\n)[ \t]*\(\d+[a-z]?\)[ \t]*(?=\n|$)")
_LABEL = re.compile(
    rf"(?:^|\n)[ \t]*(?:Art(?:icolo\b|\.|\b)|[^\n]{{0,60}}-art\.)\s*"
    rf"(\d+(?:[\s\-]*(?:{LATIN_RE})\b)?(?:\.\d+)?(?:/\d+)?)\s*\.?", re.I)
# a few articles start with the bare designation: "149-bis. \n(Notificazione ...)"
_BARE_LABEL = re.compile(
    rf"^\s*(\d+(?:[\s\-]*(?:{LATIN_RE})\b)?(?:\.\d+)?(?:/\d+)?)\s*\.[ \t]*\n", re.I)


def clean_chunk(s: str) -> str:
    """Drop note markers and amendment brackets from one text chunk."""
    s = _NOTE_MARK.sub("", s)
    return s.replace("((", "").replace("))", "")


def drop_notes(s: str) -> str:
    """Drop note markers ("((12))") but keep the amendment brackets."""
    return _NOTE_MARK.sub("", s)


_INS_NOTE = re.compile(r"\(\((\d+[a-z]?)\)\)")


def _last_char(out: list) -> str:
    j = len(out) - 1
    while j >= 0 and out[j].isspace():
        j -= 1
    return out[j] if j >= 0 else ""


def strip_amendments(raw: str):
    """Remove the "((" ... "))" brackets Normattiva puts around amended text.

    Returns (text, offset map raw->text, spans of amended text in text).
    A "))" with nothing open is dropped too, as clean_chunk always did."""
    out: list = []
    mp = [0] * (len(raw) + 1)
    spans: list = []
    depth, start, i = 0, 0, 0
    while i < len(raw):
        mp[i] = len(out)
        note = _INS_NOTE.match(raw, i)
        if note and depth == 0 and _last_char(out) in (".", ")", ";"):
            # "568)).((113a))": an inserted note marker after the sentence, not text
            for k in range(i, note.end()):
                mp[k] = len(out)
            out.extend(" (" + note.group(1) + ")")
            i = note.end()
            continue
        if raw.startswith("((", i):
            if out and out[-1] == " " and raw[i + 2:i + 3] in (",", ";", ".", ":"):
                out.pop()  # "articolo 5 ((, comma 2" reads "articolo 5, comma 2"
                mp[i] = len(out)
            if depth == 0:
                start = len(out)
            depth += 1
            mp[i + 1] = len(out)
            i += 2
            continue
        if raw.startswith("))", i):
            if depth > 0:
                depth -= 1
                if depth == 0:
                    spans.append((start, len(out)))
            mp[i + 1] = len(out)
            i += 2
            continue
        out.append(raw[i])
        i += 1
    mp[len(raw)] = len(out)
    if depth > 0:
        spans.append((start, len(out)))
    return "".join(out), mp, spans


def _clean_text(raw: str):
    """Strip amendment brackets, then collapse whitespace. Returns the text, the
    offset map raw->text and the amended spans in text coordinates."""
    t1, m1, spans = strip_amendments(raw)
    text, m2 = squeeze(t1)
    mp = [m2[m] for m in m1]
    out = []
    for a, b in spans:
        a, b = m2[a], m2[b]
        while a < b and text[a] in " \n":
            a += 1
        while b > a and text[b - 1] in " \n":
            b -= 1
        if b > a:
            out.append((a, b))
    return text, mp, out


def squeeze(text: str):
    """Collapse whitespace; return (new_text, offset map old->new)."""
    out: list = []
    mp = [0] * (len(text) + 1)
    for i, c in enumerate(text):
        mp[i] = len(out)
        if c in " \t\r\xa0":
            if out and out[-1] not in " \n":
                out.append(" ")
        elif c == "\n":
            while out and out[-1] == " ":
                out.pop()
            if out and not (len(out) >= 2 and out[-1] == "\n" and out[-2] == "\n"):
                out.append("\n")
        else:
            out.append(c)
    mp[len(text)] = len(out)
    s = "".join(out)
    end = len(s.rstrip())
    return s[:end], [min(m, end) for m in mp]


def split_article(text: str, rubric_line: bool = True):
    """(label, heading, body) of an article text that starts with 'Art. N.'.
    rubric_line=False: the act has no unbracketed rubrics (disp. att. c.c.), so
    a first line is the first comma."""
    t = text.replace("((", "").replace("))", "")
    m = _LABEL.search(t, 0, 300) or _BARE_LABEL.match(t)
    if not m or t[:m.start()].count("\n\n") > 1:
        return None, None, t.strip()
    label = re.sub(r"\s+", " ", m.group(1))
    rest = t[m.end():].lstrip()
    heading = None
    if rest.startswith("("):
        depth = 0
        for i, c in enumerate(rest):
            depth += {"(": 1, ")": -1}.get(c, 0)
            if depth == 0:
                heading = rest[1:i].strip().rstrip(".").strip()
                rest = rest[i + 1:].lstrip(" .\n")
                break
    else:
        # an unbracketed rubric is the first line; the first comma follows it
        first, nl, more = rest.partition("\n")
        first = first.strip()
        if rubric_line and first and nl and more.strip() and len(first) < 300 and not _stub_like(first):
            heading = first.rstrip(" .")
            rest = more
    if heading is not None:
        heading = re.sub(r"\s+", " ", heading)  # a rubric can wrap across lines
    return label, heading, rest.strip()


_REPEAL = re.compile(
    r"^(?:(?:ARTICOLO|ARITCOLO|ART\.)\s+(?:DA RITENERSI\s+)?(?:ABROGAT|A?SOPPRESS|NON\s+PIU'?\s+PREVIST|SOSTITUIT)"
    r"|PROVVEDIMENTO\s+ABROGATO\b"  # the whole act was repealed (codici dei contratti 2006 and 2016)
    r"|(?:IL|LA|LE|I)\s+(?:D\.|L\.|R\.|DECRETO|LEGGE)[^\n]{0,400}?\bHA\s+(?:CONFERMATO\s+L'ABROGAZIONE"
    r"|DISPOSTO\b[^\n]{0,80}?\bCHE\s+IL\s+PRESENTE\s+ARTICOLO\s+E'\s+(?:ABROGATO|SOPPRESSO|SOSTITUITO)"
    # c.p.p. 560-567: "LA L. ... HA DISPOSTO LA SOSTITUZIONE DEL LIBRO VIII COMPRENDENTE GLI ARTICOLI DA 549 A 559"
    r"|DISPOSTO\s+LA\s+SOSTITUZIONE\s+DEL(?:LA|L')?\s*(?:LIBRO|TITOLO|CAPO|SEZIONE)\b))",
    re.I)


def _stub_like(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    return bool(_REPEAL.match(line)) or (len(letters) > 10 and sum(c.isupper() for c in letters) > 0.8 * len(letters))


def is_repealed(text: str) -> bool:
    """True for a stub: the article's whole text says it was repealed or replaced."""
    _, _, body = split_article(clean_chunk("\n" + text))
    body = body.strip(" .\n")
    return bool(_REPEAL.match(body)) and "\n\n" not in body and len(body) < 500


def is_repealed_body(body: str) -> bool:
    """True for a stub article of the body layout ("ARTICOLO ABROGATO DAL ...")."""
    body = body.strip(" .\n")
    body = re.sub(r"^Art(?:icolo|\.)?\s*\d+[^\n]{0,30}\n", "", body).strip()  # a repeated label line
    body = re.sub(r"^\d+\.\s*", "", body)
    return bool(_REPEAL.match(body)) and "\n\n" not in body and len(body) < 500


def commi_of(body: str) -> list:
    return [b.strip() for b in re.split(r"\n\s*\n", body) if b.strip()]


def _flatten(el, parts: list, refs: list) -> None:
    """Append cleaned text of el (children included, tail excluded)."""
    if el.tag == AKN + "authorialNote":
        return  # editorial notes quoting other acts are not the article's text
    if el.tag == AKN + "ref":
        start = sum(len(p) for p in parts)
        inner: list = []
        _flatten_kids(el, inner, [])
        txt = "".join(inner)
        parts.append(txt)
        refs.append({"href": el.get("href", ""), "start": start,
                     "end": start + len(txt)})
        return
    _flatten_kids(el, parts, refs)


def _flatten_kids(el, parts: list, refs: list) -> None:
    """Text of el's children with the amendment brackets kept (for _finish)."""
    if el.text:
        parts.append(drop_notes(el.text))
    for ch in el:
        _flatten(ch, parts, refs)
        if ch.tail:
            parts.append(drop_notes(ch.tail))


def _flatten_children(el, parts: list, refs: list) -> None:
    """Text of el's children with the amendment brackets dropped (tools/akn_cited.py)."""
    tmp: list = []
    _flatten_kids(el, tmp, refs)
    parts.append(clean_chunk("".join(tmp)))


def parse_akn_docs(xml_bytes: bytes) -> list:
    root = ET.fromstring(xml_bytes)
    docs = []
    for doc in root.iter(AKN + "doc"):
        body = doc.find(AKN + "mainBody")
        if body is None:
            continue
        this = doc.find(f"{AKN}meta/{AKN}identification/{AKN}FRBRWork/{AKN}FRBRthis")
        parts: list = []
        refs: list = []
        for para in body.findall(AKN + "paragraph"):
            ps = para.findall(f"{AKN}content/{AKN}p")
            if ps and "".join(ps[0].itertext()).strip().startswith("---"):
                break  # update notes follow
            for p in ps:
                if parts:
                    parts.append("\n\n")
                _flatten_kids(p, parts, refs)
        text, tagged, amended = _finish(parts, refs)
        docs.append({"name": doc.get("name", ""), "text": text, "tagged_refs": tagged,
                     "amended": amended, "akn": this.get("value") if this is not None else None})
    return docs


def _finish(parts: list, refs: list):
    """Text, tagged refs and amended spans of one flattened article."""
    text, mp, amended = _clean_text("".join(parts))
    cut = re.search(r"(?:^|\n)-{5,}", text)
    if cut:  # update notes inside the article's own paragraph
        text = text[:cut.start()].rstrip()
        mp = [min(m, len(text)) for m in mp]
        amended = [(a, min(b, len(text))) for a, b in amended if a < len(text)]
    tagged = []
    for r in refs:
        s, e = mp[r["start"]], mp[r["end"]]
        while s < e and text[s] in " \n":
            s += 1
        while e > s and text[e - 1] in " \n":
            e -= 1
        if e > s:
            tagged.append({"href": r["href"], "text": text[s:e], "start": s, "end": e})
    return text, tagged, amended


def _local(el) -> str:
    return el.tag.rsplit("}", 1)[-1]


_BLOCKS = {"paragraph", "subparagraph", "list", "point", "intro", "wrapUp", "content",
           "alinea", "indent", "blockList", "item", "listIntroduction", "listWrapUp"}


def _emit_block(el, parts: list, refs: list, state: dict) -> None:
    """Append the text of a block element: one line per <p>, the comma or
    point number before its text."""
    tag = _local(el)
    if tag == "num":
        n = " ".join("".join(el.itertext()).split())
        if n:
            if parts and not parts[-1].endswith("\n"):
                parts.append("\n")
            parts.append(drop_notes(n) + " ")
            state["after_num"] = True
        return
    if tag in ("heading", "authorialNote"):
        return
    if tag in _BLOCKS:
        if el.text and el.text.strip():
            parts.append(drop_notes(el.text))
        for ch in el:
            _emit_block(ch, parts, refs, state)
            if ch.tail and ch.tail.strip():
                parts.append(drop_notes(ch.tail))
        return
    # a <p> or inline content
    if parts and not parts[-1].endswith("\n") and not state.get("after_num"):
        parts.append("\n")
    state["after_num"] = False
    if tag == "p":
        _flatten_kids(el, parts, refs)
    else:
        _flatten(el, parts, refs)


def _is_update_note(par) -> bool:
    ps = par.findall(f".//{AKN}p")
    return bool(ps) and "".join(ps[0].itertext()).strip().startswith("---")


_RUBRIC_AND_TEXT = re.compile(r"\(((?:[^()]|\([^()]*\))+)\)\s*\.?\s*(\d.{3,})$", re.S)


def parse_akn_body(xml_bytes: bytes) -> list:
    """Articles of an act whose code is its own body (c.p.p., codice della
    strada, ...). Enacting articles numbered 01, 02, ... and unnumbered ones
    are left out."""
    root = ET.fromstring(xml_bytes)
    body = root.find(f"{AKN}act/{AKN}body")
    arts = []
    if body is None:
        return arts
    for art in body.iter(AKN + "article"):
        num = art.find(AKN + "num")
        num_text = " ".join("".join(num.itertext()).split()) if num is not None else ""
        label = label_of_num(clean_chunk(num_text))
        eid = art.get("eId", "")
        eid_label = eid[4:] if eid.startswith("art_") else None
        if label is None:
            label = eid_label if eid_label and eid_label[:1].isdigit() else None
        if label is None or label.startswith("0"):
            continue
        h = art.find(AKN + "heading")
        heading, extra = None, None
        if h is not None:
            heading = " ".join(clean_chunk("".join(h.itertext())).split()).strip()
            m = _RUBRIC_AND_TEXT.match(heading)
            if m:
                # "(Rubrica) 1. Il difensore ...": Normattiva put the whole
                # inserted article in its heading
                heading, extra = m.group(1).strip(), m.group(2).strip()
            elif heading.startswith("(") and heading.endswith(")"):
                heading = heading[1:-1].strip()
            heading = heading.rstrip(" .") or None
        parts: list = []
        refs: list = []
        commi, nums = [], []
        if extra:
            inserted = h.find(f".//{AKN}ins") is not None
            parts.append("((" + extra + "))" if inserted else extra)
            m = re.match(rf"(\d+(?:[\s\-]*(?:{LATIN_RE}))?\.)\s*(.*)$", extra, re.I | re.S)
            nums.append(m.group(1) if m else "")
            commi.append((m.group(2) if m else extra).strip())
        for par in art:
            if _local(par) in ("num", "heading"):
                continue
            if _is_update_note(par):
                break
            if parts:
                parts.append("\n\n")
            _emit_block(par, parts, refs, {})
            # the same paragraph again, without its own number, as one comma
            pn = par.find(AKN + "num")
            cparts: list = []
            for ch in par:
                if ch is not pn:
                    _emit_block(ch, cparts, [], {})
            ctext = _clean_text("".join(cparts))[0].strip()
            n = " ".join("".join(pn.itertext()).split()) if pn is not None else ""
            if ctext or n:
                commi.append(ctext)
                nums.append(n)
        text, tagged, amended = _finish(parts, refs)
        reliable = bool(nums) and all(re.fullmatch(rf"\d+(?:[\s\-]*(?:{LATIN_RE}))?\.?", x, re.I) for x in nums)
        arts.append({"label": label, "eId": eid, "eid_label": eid_label, "heading": heading,
                     "text": text, "tagged_refs": tagged, "amended": amended,
                     "commi": commi, "commi_nums": nums, "commi_reliable": reliable})
    return arts


def load_xml(path: str) -> bytes:
    """Some files of the collection come base64-encoded."""
    b = open(path, "rb").read()
    if not b.lstrip().startswith(b"<"):
        b = base64.b64decode(b)
    return b


def source_file(folder: str) -> str:
    """The newest consolidated text in a folder (fetch may leave older ones)."""
    files = glob.glob(os.path.join(folder, "*.xml"))
    if not files:
        raise FileNotFoundError(folder)
    return max(files, key=lambda f: (re.findall(r"VIGENZA_(\d{4}-\d\d-\d\d)", f) or [""])[0] + f)


class _CostHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list = []
        self.num = ""
        self.in_num = False
        self.skip = 0  # depth inside an update-notes div
        self.depth = 0
        self.repealed = False

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class") or ""
        if tag == "br":
            self.out.append("\n")
            return
        if tag == "div":
            self.depth += 1
            if self.skip or "art_aggiornamento" in cls:
                self.skip += 1
            if "art_abrogato" in cls:
                self.repealed = True
        if tag == "h2" and "article-num-akn" in cls:
            self.in_num = True

    def handle_endtag(self, tag):
        if tag == "div":
            self.depth -= 1
            if self.skip:
                self.skip -= 1
        if tag == "h2":
            self.in_num = False

    def handle_data(self, data):
        if self.in_num:
            self.num += data
        elif not self.skip:
            self.out.append(data)


def parse_cost_html(page: str, kind: str) -> dict:
    p = _CostHTML()
    p.feed(page)
    text, _ = squeeze(clean_chunk("".join(p.out)))
    text = text.strip()
    if kind == "art":
        label = p.num.replace("Art.", "").strip()
    else:
        lines = [x.strip() for x in text.split("\n")]
        lines = [x for x in lines if x and x != "DISPOSIZIONI TRANSITORIE E FINALI"]
        label = lines[0]
        text = text[text.index(label, text.find(label)) + len(label):].strip()
        if text.startswith(label):
            text = text[len(label):].strip()
    repealed = p.repealed or bool(_REPEAL.match(text))
    return {"label": label, "text": text, "repealed": repealed}


def _article(label: str, context: str, heading, body: str, repealed: bool,
             tagged: list, act_urn: str, akn=None) -> dict:
    d = parse_desig(label)
    return {"label": label, "desig": list(d), "context": context,
            "heading": heading, "text": body, "commi": commi_of(body),
            "repealed": repealed, "tagged_refs": tagged,
            # commi split on blank lines (doc-per-article layout), not AKN <paragraph> elements
            "commi_reliable": False,
            "urn": f"{act_urn}~art{label.replace(' ', '').replace('-', '')}",
            "akn": akn}


def _shift(spans: list, off: int) -> list:
    return [[a - off, b - off] for a, b in spans if a >= off]


def fix_misnamed(arts: list) -> None:
    """A document whose name repeats another article's number, while its own
    heading gives a number no article has, is that heading's article: the
    name is a Normattiva metadata slip (c.p.m.g. "art. 33" holding art. 22)."""
    from collections import Counter
    count = Counter(tuple(a["desig"]) for a in arts)
    for a in arts:
        tl = a.get("label_in_text")
        if not tl or count[tuple(a["desig"])] < 2:
            continue
        d = parse_desig(tl)
        if count[d]:
            continue
        count[tuple(a["desig"])] -= 1
        count[d] += 1
        a["label_in_name"] = a["label"]
        del a["label_in_text"]
        a["label"], a["desig"] = tl, list(d)
        a["urn"] = a["urn"].rsplit("~art", 1)[0] + "~art" + tl.replace(" ", "").replace("-", "")


def _act_meta(xml_bytes: bytes) -> dict:
    """URN and date the act's own AKN metadata gives."""
    root = ET.fromstring(xml_bytes)
    work = root.find(f"{AKN}act/{AKN}meta/{AKN}identification/{AKN}FRBRWork")
    out = {}
    if work is not None:
        for al in work.findall(AKN + "FRBRalias"):
            if al.get("name") == "urn:nir":
                out["urn"] = al.get("value")
        dt = work.find(AKN + "FRBRdate")
        if dt is not None:
            out["date"] = dt.get("date")
    return out


def _cut_front(a: dict, cut: int) -> None:
    """Drop the first cut characters of a body article's text, keeping offsets right."""
    if cut <= 0:
        return
    removed = a["text"][:cut]
    a["text"] = a["text"][cut:]
    a["tagged_refs"] = [dict(r, start=r["start"] - cut, end=r["end"] - cut) for r in a["tagged_refs"] if r["start"] >= cut]
    a["amended"] = [(max(x - cut, 0), y - cut) for x, y in a["amended"] if y > cut]
    if a.get("commi"):
        head = " ".join(removed.split())
        first = " ".join(a["commi"][0].split())
        if head and first.startswith(head):
            rest = a["commi"][0]
            # drop the same words from the first comma
            words = len(head.split())
            parts = re.split(r"(\s+)", rest.strip())
            kept = "".join(parts[2 * words:]).strip()
            if kept:
                a["commi"][0] = kept
            else:
                a["commi"].pop(0)
                a["commi_nums"].pop(0)


def _lift_label_and_rubric(a: dict) -> None:
    """Body articles whose text repeats "Art. N" on its first line, or carries its
    rubric "(...)" there instead of in <heading>: move them out of the text."""
    t = a["text"]
    m = re.match(r"[ \t]*Art(?:icolo|\.)?[ \t]*([^\n]{1,40}?)[ \t.]*\n", t)
    if m:
        own, lab = _desig_or_none(m.group(1)), _desig_or_none(a["label"])
        if own is not None and lab is not None and own[0] == lab[0]:
            _cut_front(a, m.end() + len(t[m.end():]) - len(t[m.end():].lstrip()))
            t = a["text"]
    if a["heading"] is None and t.startswith("("):
        depth = 0
        for i, ch in enumerate(t[:400]):
            depth += {"(": 1, ")": -1}.get(ch, 0)
            if depth == 0:
                after = t[i + 1:]
                tail = re.match(r"[ \t.]*(?:\n|$)", after)
                inner = " ".join(t[1:i].split())
                if tail and inner and not re.match(r"(?:ex\s+)?art", inner, re.I):
                    a["heading"] = inner.rstrip(" .")
                    rest = after[tail.end():]
                    _cut_front(a, len(t) - len(rest.lstrip()))
                break


def _desig_or_none(label):
    try:
        return parse_desig(label)
    except ValueError:
        return None


def _own_label_line(text: str, label: str):
    """A line "Art. <label>" after other text: what precedes it is not the article."""
    lm = re.search(rf"(?m)^[ \t]*Art(?:icolo|\.)?[ \t]*{re.escape(label)}[ \t]*\.?[ \t]*$", text)
    return lm if lm and text[:lm.start()].strip() else None


def parse_act(key: str) -> dict:
    info = ACTS[key]
    arts = []
    meta = {}
    if key == "cost":
        for kind, ctx in (("art", "cost"), ("disp", "cost-disp")):
            files = glob.glob(os.path.join(RAW, "cost", f"{kind}_*.json"))
            for f in sorted(files, key=lambda x: int(re.findall(r"\d+", os.path.basename(x))[0])):
                atto = json.load(open(f))["data"]["atto"]
                a = parse_cost_html(atto["articoloHtml"], kind)
                art = _article(a["label"], ctx, None, a["text"], a["repealed"], [], info["urn"])
                if kind == "disp":
                    art["urn"] = f"{info['urn']}~disp{a['label']}"
                arts.append(art)
    else:
        f = source_file(os.path.join(RAW, "codici", info["folder"]))
        xml = load_xml(f)
        meta = _act_meta(xml)
        meta["consolidated"] = (re.findall(r"VIGENZA_(\d{4}-\d\d-\d\d)", f) or [None])[0]
        if info.get("layout", "docs") == "docs":
            prefix = info.get("prefix_rx") or re.escape(info["prefix"])
            for d in parse_akn_docs(xml):
                m = re.match(r"^(.*?)\s*-\s*art\.\s*(.*)$", d["name"])
                if not m or not re.fullmatch(prefix, m.group(1).strip()):
                    continue
                text, lead = d["text"], 0
                label = m.group(2).strip()
                text_label, heading, body = split_article(text, info.get("rubric_line", True))
                if text_label is None or _desig_or_none(text_label) != _desig_or_none(label):
                    # the act's index sits before "Art. 1" in the same document
                    lm = _own_label_line(text, label)
                    if lm:
                        lead = lm.start()
                        text_label, heading, body = split_article(text[lead:], info.get("rubric_line", True))
                off = text.find(body, lead) if body else 0
                tagged = [dict(r, start=r["start"] - off, end=r["end"] - off)
                          for r in d["tagged_refs"] if off >= 0 and r["start"] >= off]
                art = _article(label, key, heading, body, is_repealed(text[lead:]),
                               tagged, info["urn"], d["akn"])
                if lead:
                    art["text_before_label"] = lead  # characters of index left out, reported
                art["amended"] = _shift(d.get("amended", []), off) if off >= 0 else []
                art["commi_reliable"] = False  # commi are the blank-line split
                if text_label is None or parse_desig(text_label) != parse_desig(label):
                    art["label_in_text"] = text_label  # source anomaly, reported
                arts.append(art)
            fix_misnamed(arts)
        else:
            for a in parse_akn_body(xml):
                _lift_label_and_rubric(a)
                lm = _own_label_line(a["text"], a["label"])
                if lm:
                    # "Art. 1" of the regolamento appalti holds the act's index, then "Art. 1" again
                    cut = lm.end() + (len(a["text"]) - lm.end() - len(a["text"][lm.end():].lstrip()))
                    a["text"] = a["text"][cut:]
                    a["tagged_refs"] = [dict(r, start=r["start"] - cut, end=r["end"] - cut)
                                        for r in a["tagged_refs"] if r["start"] >= cut]
                    a["amended"] = [(max(x - cut, 0), y - cut) for x, y in a["amended"] if y > cut]
                    a["commi"], a["commi_nums"], a["commi_reliable"] = [a["text"]], [""], False
                art = _article(a["label"], key, a["heading"], a["text"], is_repealed_body(a["text"]),
                               a["tagged_refs"], info["urn"], a["eId"])
                if lm:
                    art["text_before_label"] = cut
                art["amended"] = [list(x) for x in a["amended"]]
                # one comma per AKN <paragraph>; reliable only when every one is numbered
                art["commi"], art["commi_nums"] = a["commi"], a["commi_nums"]
                art["commi_reliable"] = a["commi_reliable"]
                el = a["eid_label"]
                try:
                    same = el is None or parse_desig(el.replace("_", " ")) == parse_desig(a["label"])
                except ValueError:
                    same = False
                if not same:
                    art["label_in_id"] = el  # Normattiva's id disagrees with the article's own number
                arts.append(art)
    return {"key": key, "urn": meta.get("urn") or info["urn"], "title": info["title"],
            "date": info.get("date") or meta.get("date") or act_date(key), "akn_date": meta.get("date"),
            "consolidated": meta.get("consolidated"), "articles": arts}


def act_date(key: str):
    """The act's own date (AKN FRBRWork/FRBRdate of the act), YYYY-MM-DD."""
    info = ACTS[key]
    if "date" in info:
        return info["date"]
    return _act_meta(load_xml(source_file(os.path.join(RAW, "codici", info["folder"])))).get("date")


def main(argv: list) -> None:
    os.makedirs(MODEL, exist_ok=True)
    for key in argv or list(ACTS):
        act = parse_act(key)
        with open(os.path.join(MODEL, f"{key}.json"), "w") as f:
            json.dump(act, f, ensure_ascii=False, indent=0)
        arts = act["articles"]
        nf = numbering_faults(arts)
        for a in arts:
            if "label_in_text" in a:
                print(f"  {key}: article {a['label']!r} is headed {a['label_in_text']!r} in the text")
            if "label_in_name" in a:
                print(f"  {key}: article {a['label']!r} is named {a['label_in_name']!r} by Normattiva")
            if "label_in_id" in a:
                print(f"  {key}: article {a['label']!r} has the id {a['label_in_id']!r}")
        print(f"{key}: {len(arts)} articles, {sum(a['repealed'] for a in arts)} repealed, "
              f"{sum(len(a['tagged_refs']) for a in arts)} tagged refs, {len(nf)} numbering faults")


if __name__ == "__main__":
    main(sys.argv[1:])
