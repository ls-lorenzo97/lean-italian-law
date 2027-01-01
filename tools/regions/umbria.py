"""Umbria: leggi e regolamenti regionali, NIR 2.2 multivigente.

Source: Assemblea legislativa dell'Umbria, "Banca dati delle leggi regionali"
(https://leggi.alumbria.it). Every act is kept as one NIR 2.2 XML file in
"multivigente" form: each piece of text carries iniziovigore/finevigore
references to the act's event list, so the text in force today, the status
of every article and comma, and the words of the repeal notes can all be read
from the one file.

  python3 -I tools/regions/umbria.py fetch      # lists + one XML per act
  python3 -I tools/regions/umbria.py convert    # -> umbria.jsonl.gz

Lists: POST leggi_02.php anno=Y (laws), reg_02.php anno=Y (regulations).
Acts:  GET xml/<file>.xml (the file the list links to; for recent acts the
list links atto.php?id=..., and the XML is lr<year>-<nn>.xml).
"""
import argparse
import datetime as dt
import html
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from regions.harvest import Client, log, write_model, provenance  # noqa: E402
from desig import parse_desig, label_of_num  # noqa: E402

REGION = "umbria"
BASE = "https://leggi.alumbria.it/"
YEARS = range(1970, dt.date.today().year + 1)

ROW = re.compile(r"<tr>\s*<td>\s*(\d+)\s*</td>\s*<td>\s*(\d\d)/(\d\d)/(\d{4})\s*</td>\s*<td>(.*?)</td>\s*</tr>", re.S)
HREF = re.compile(r"<a href=['\"]?([^'\" >]+)")


REG = re.compile(r"href=['\"]?mostra_atto_stampabile\.php\?file=([^'\" >&]+)['\"]?[^>]*>\s*Regolamento\s+(\d+)/(\d{4})")


def parse_list(page: str, kind: str):
    out = []
    if kind == "regolamento.regionale":  # "Regolamento 1/2005", the date is in the file
        for m in REG.finditer(page):
            out.append({"kind": kind, "number": m.group(2), "date": m.group(3) + "-??-??",
                        "title": "", "href": "mostra_atto_stampabile.php?file=" + m.group(1),
                        "file": m.group(1)})
        return out
    for m in ROW.finditer(page):
        num, d, mo, y, cell = m.groups()
        title = html.unescape(re.sub(r"<[^>]+>", "", cell.split("<a ")[0])).strip()
        h = HREF.search(cell)
        href = html.unescape(h.group(1)) if h else None
        f = None
        if href and "file=" in href:
            f = re.search(r"file=([^&]+)", href).group(1)
        out.append({"kind": kind, "number": num, "date": f"{y}-{mo}-{d}",
                    "title": title, "href": href, "file": f})
    return out


def check_list(body: bytes):
    s = body.decode("utf-8", "replace")
    if "<table" not in s and "Trovat" not in s and "Nessun" not in s:
        raise ValueError("not a result list")


def check_xml(body: bytes):
    if not body.lstrip().startswith(b"<?xml") or b"<NIR" not in body[:2000]:
        raise ValueError("not a NIR file")


def fetch(args):
    c = Client(REGION, pause=args.pause)
    acts = []
    for kind, script, prefix in (("legge.regionale", "leggi_02.php", "lr"),
                                 ("regolamento.regionale", "reg_02.php", "rr")):
        for y in YEARS:
            data = {"anno": str(y)}
            if kind == "legge.regionale":
                data.update({"nLegge": "", "materia": "0"})
            body = c.get(BASE + script, data=data, name=f"list/{prefix}{y}.html",
                         check=check_list, refresh=args.refresh_lists)
            rows = parse_list(body.decode("utf-8", "replace"), kind)
            log(kind, y, len(rows))
            acts += rows
    import json
    with open(c.path("acts.json"), "w", encoding="utf-8") as f:
        json.dump(acts, f, ensure_ascii=False, indent=0)
    missing = []
    for i, a in enumerate(acts):
        y = a["date"][:4]
        prefix = "lr" if a["kind"] == "legge.regionale" else "rr"
        names = [a["file"]] if a["file"] else [f"{prefix}{y}-{int(a['number']):02d}.xml"]
        if not a["file"] and int(a["number"]) >= 100:
            names.append(f"{prefix}{y}-{int(a['number']):03d}.xml")
        got = False
        for n in names:
            try:
                c.get(BASE + "xml/" + n, name="xml/" + n, check=check_xml)
                a["file"] = n
                got = True
                break
            except Exception as e:  # 404 or not NIR
                log("miss", n, e)
        if not got:
            missing.append(a)
        if i % 100 == 0:
            log(f"{i}/{len(acts)}")
    with open(c.path("acts.json"), "w", encoding="utf-8") as f:
        json.dump(acts, f, ensure_ascii=False, indent=0)
    log("acts", len(acts), "missing", len(missing))
    for a in missing:
        log("  missing", a["kind"], a["date"], a["number"], a["href"])


# ---------------------------------------------------------------- convert

N = "{http://www.normeinrete.it/nir/2.2/}"
H = "{http://www.w3.org/HTML/1998/html4}"
DSP = "{http://www.normeinrete.it/nir/disposizioni/2.2/}"
ITTIG = "{http://www.ittig.cnr.it/provvedimenti/2.2}"
XHREF = "{http://www.w3.org/1999/xlink}href"
BREAK_BEFORE = {N + "el", N + "en", N + "ep", N + "coda", H + "p", H + "br", H + "tr", H + "li",
                H + "table"}
WS_ = re.compile(r"\s+")
LAYOUT_PUNCT = re.compile(r"\s*\n\s*(?=[,.;:)\]])")
LAYOUT_APOS = re.compile(r"(?<=['’])[ \t\xa0]*\n\s*")


class _WS:
    """Layout whitespace: a run with a line break before punctuation, or after an
    apostrophe ("all' \n <rif>articolo 1</rif>"), is nothing."""
    @staticmethod
    def sub(_, s):
        return WS_.sub(" ", LAYOUT_APOS.sub("", LAYOUT_PUNCT.sub("", s)))


WS = _WS()
SKIP = {N + "ndr", N + "meta"}
DSP_WORD = {"abrogazione": "Abrogazione", "sostituzione": "Sostituzione",
            "integrazione": "Integrazione", "annullamento": "Annullamento",
            "sospensione": "Sospensione", "proroga": "Proroga"}


# a letter in two bytes, as iso-8859-15 shows them
_TWO_BYTES = re.compile("[\u00c2\u00c3][%s]" % re.escape(bytes(range(0x80, 0xc0)).decode("iso-8859-15")))
_TWO_REFERENCES = re.compile(r"&#(19[45]);&#(12[89]|1[3-8]\d|19[01]);")  # "legge 1&#194;&#186; giugno 1977" (l.r. 27/1984)


def decoded(data: bytes) -> str:
    """The text of a file, in the encoding that it declares: iso-8859-15, but windows-1252 in 142 files and UTF-8 in 12.
    34 files that declare iso-8859-15 have some letters in UTF-8 ("piÃ¹ elevata" in l.r. 26/1979, "legge 1Âº luglio 1977" in
    l.r. 24/1978); of "è", written "Ã¨" there, the second sign is not in that encoding and is a question mark ("cioÃ? :", l.r. 9/1978)."""
    declared = re.match(rb"\s*<\?xml[^>]*?\bencoding=[\"']([\w-]+)", data)
    text = data.decode(declared.group(1).decode() if declared else "iso-8859-15")
    text = _TWO_REFERENCES.sub(lambda m: bytes((int(m.group(1)), int(m.group(2)))).decode("utf-8"), text)
    return _TWO_BYTES.sub(lambda m: m.group().encode("iso-8859-15").decode("utf-8"), text.replace("\u00c3?", "\u00e8"))


def parse_bytes(data: bytes):
    """NIR files name HTML entities their DTD defines; ElementTree reads no DTD."""
    try:
        text = decoded(data)
    except (UnicodeDecodeError, LookupError) as e:
        raise ET.ParseError(f"not in the encoding that the file declares: {e}") from e
    text = re.sub(r"<!DOCTYPE[^>]*>", "", text, count=1)
    text = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)(\w+);",
                  lambda m: html.unescape(m.group(0)) if html.unescape(m.group(0)) != m.group(0)
                  else m.group(0), text)
    text = re.sub(r"^<\?xml[^>]*\?>", "", text.lstrip())
    return ET.fromstring(text)


def desig_of(num: str):
    """"Art. 4 (2)" (a note mark), "ARTICOLO 17/bis", "Art. 20/ bis." -> [n, rank, 0, 0]."""
    s = re.sub(r"\(\s*\d+\s*\)\s*$", "", num).strip()
    s = re.sub(r"(\d)\s*/\s*(?=[A-Za-z])", r"\1 ", s)
    label = label_of_num(s) if s else None
    if not label:
        return None
    try:
        return list(parse_desig(label))
    except ValueError:
        return None


def number_of(el) -> str:
    """The heading of an article ("ARTICOLO 12"), or the number of a comma ("1.")."""
    num = el.find(N + "num")
    return " ".join("".join(num.itertext()).split()) if num is not None else ""


_VERSION = re.compile(r"-t\d+$")  # "art12-t3", "art12-t4" and "art12-t10" are three versions of art. 12, "art31-com1-t2" an old one of a comma


class Act:
    def __init__(self, root, today: str):
        self.root = root
        self.doc = root[0]
        self.today = today
        meta = self.doc.find(N + "meta")
        self.events = {}
        for ev in meta.iter(N + "evento"):
            self.events[ev.get("id")] = (ev.get("data") or "", ev.get("tipo") or "")
        # notes per element id, in the words the site prints ("Abrogazione da: ...")
        self.notes = {}
        disp = meta.find(N + "disposizioni")
        if disp is not None:
            for mod in disp.iter():
                if not mod.tag.startswith(DSP) or mod.tag[len(DSP):] not in DSP_WORD:
                    continue
                word = DSP_WORD[mod.tag[len(DSP):]]
                auto = [x.get("auto") for x in mod.iter(ITTIG + "notavigenza") if x.get("auto")]
                targets = set()
                for where in ("novellando", "novella"):
                    for w in mod.findall(DSP + where):
                        for p in w.iter(DSP + "pos"):
                            targets.add(p.get(XHREF))
                p0 = mod.find(DSP + "pos")
                if p0 is not None:
                    targets.add(p0.get(XHREF))
                for t in targets:
                    if t:
                        self.notes.setdefault(t, []).append(
                            f"{word} da: {'; '.join(auto)}" if auto else word)
        self.unknown_events = 0
        self.future = 0

    def date_of(self, ref):
        ev = self.events.get(ref)
        if ev is None:
            self.unknown_events += 1
            return None
        return ev[0]

    def state(self, el) -> str:
        """"in" (in force today), "out" (no longer), "future" (not yet)."""
        ini, fin = el.get("iniziovigore"), el.get("finevigore")
        if fin:
            d = self.date_of(fin)
            if d and d <= self.today:
                return "out"
        if ini:
            d = self.date_of(ini)
            if d and d > self.today:
                return "future"
        return "in"

    def followed(self, el, siblings) -> bool:
        """Whether another version of the same text came into force when this one ended, or later. The files mark every version that
        is no longer in force "abrogato": this one was replaced, or repealed and then brought back (l.r. 19/1997, art. 1). Where the
        heading of the other article is not read ("[Art. 22 (3)", l.r. 14/2018) this one stays, or the act would have no such article.
        The number of a comma ("2.", "1 bis.") is no such heading, and its id alone tells."""
        text, end = _VERSION.sub("", el.get("id") or ""), self.events.get(el.get("finevigore"), ("", ""))[0]
        return bool(text and end) and any(
            end <= self.events.get(o.get("iniziovigore"), ("", ""))[0] <= self.today and desig_of(number_of(o)) == desig_of(number_of(el))
            for o in siblings if o is not el and _VERSION.sub("", o.get("id") or "") == text)

    def flatten(self, el, out, refs):
        # the files are pretty-printed: a line break in a text node is layout,
        # only the structure (list items, paragraphs, rows) breaks lines
        if el.tag in SKIP:
            if el.tail:
                out.append(WS.sub(" ", el.tail))
            return
        st = self.state(el)
        if st != "in":
            if st == "future":
                self.future += 1
            if el.tail:
                out.append(WS.sub(" ", el.tail))
            return
        if el.tag in BREAK_BEFORE and out and not out[-1].endswith("\n"):
            out.append("\n")
        if el.tag == H + "td" and out and not out[-1].endswith(("\n", " ")):
            out.append(" ")
        if el.tag == N + "rif":
            start = sum(len(s) for s in out)
            inner = []
            self.children(el, inner, [])
            s = "".join(inner)
            out.append(s)
            refs.append([start, start + len(s), el.get(XHREF) or ""])
        else:
            self.children(el, out, refs)
        if el.tag in (H + "tr", H + "table") and out and not out[-1].endswith("\n"):
            out.append("\n")
        if el.tail:
            out.append(WS.sub(" ", el.tail))

    def children(self, el, out, refs):
        if el.text:
            out.append(WS.sub(" ", el.text))
        for c in el:
            self.flatten(c, out, refs)

    def text(self, el, skip=()):
        out, refs = [], []
        if el.text:
            out.append(WS.sub(" ", el.text))
        for c in el:
            if c.tag in skip:
                if c.tail:
                    out.append(WS.sub(" ", c.tail))
                continue
            self.flatten(c, out, refs)
        return norm("".join(out), refs)

    def note(self, el) -> str:
        return "; ".join(self.notes.get(el.get("id"), []))

    def article(self, art) -> dict | None:
        st = self.state(art)
        num = number_of(art)
        rub = art.find(N + "rubrica")
        head = " ".join("".join(rub.itertext()).split()) if rub is not None else ""
        if head.startswith("(") and head.endswith(")") and head.count("(") == 1:
            head = head[1:-1].strip()
        a = {"e": art.get("id") or "", "n": num, "d": desig_of(num), "h": head, "c": []}
        if st == "future":
            self.future += 1
            return None
        if st == "out":
            if (art.get("status") or "") != "abrogato" and not self.note(art).startswith("Abrog"):
                return None  # an older version of an article that was replaced
            a["x"] = True
            a["note"] = self.note(art)
            return a
        commi = [c for c in art if c.tag == N + "comma"]
        if not commi:
            t, r = self.text(art, skip={N + "num", N + "rubrica"})
            a["c"].append({"n": "", "e": "", "t": t, "r": r})
        for c in commi:
            if self.followed(c, commi):
                continue
            cst = self.state(c)
            cn = number_of(c)
            if cst == "future":
                self.future += 1
                continue
            if cst == "out":
                if (c.get("status") or "") != "abrogato" and not self.note(c).startswith("Abrog"):
                    continue
                a["c"].append({"n": cn, "e": c.get("id") or "", "t": "", "r": [], "x": True,
                               "note": self.note(c)})
                continue
            t, r = self.text(c, skip={N + "num"})
            a["c"].append({"n": cn, "e": c.get("id") or "", "t": t, "r": r})
        if a["c"] and all(c.get("x") for c in a["c"]):
            a["x"] = True
            a["note"] = "; ".join(dict.fromkeys(c["note"] for c in a["c"] if c.get("note")))
        return a

    def articles(self, container) -> list:
        out = []
        found = list(container.iter(N + "articolo"))
        for el in found:
            a = None if self.followed(el, found) else self.article(el)
            if a is not None:
                out.append(a)
        return out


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
            while out and out[-1] == " ":
                out.pop()
            mapping[i] = len(out)
            if out and out[-1] == "\n":
                prev_space = True
                continue
            out.append("\n")
            prev_space = True
        else:
            out.append(ch)
            prev_space = False
    mapping[len(text)] = len(out)
    s = "".join(out)
    s2 = s.strip()
    lead = len(s) - len(s.lstrip())
    n = len(s2)
    rs = [[min(n, max(0, mapping[a] - lead)), min(n, max(0, mapping[b] - lead)), h] for a, b, h in refs]
    return s2, rs


def ymd(s: str | None) -> str | None:
    if s and re.fullmatch(r"\d{8}", s):
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"
    return None


def intest_date(doc):
    """The date as printed in the heading ("8 Marzo 1972")."""
    from regions.harvest import it_date
    el = doc.find(f"{N}intestazione/{N}dataDoc")
    if el is None:
        return None
    m = re.search(r"(\d{1,2})[°º]?\s+([A-Za-z]+)\s+(\d{4})", "".join(el.itertext()))
    return it_date(*m.groups()) if m else None


URN = re.compile(r"urn:nir:regione\.umbria:(legge|regolamento)[^:]*:(\d{4}-\d\d-\d\d);(\d+)")


def convert_file(path: str, today: str, listed: dict | None = None) -> dict:
    with open(path, "rb") as f:
        root = parse_bytes(f.read())
    act = Act(root, today)
    doc = act.doc
    meta = doc.find(N + "meta")
    urns = [u.get("valore") or "" for u in meta.iter(N + "urn")]
    m = next((URN.match(u) for u in urns if URN.match(u)), None)
    kind = None
    date = number = None
    if m:
        kind = {"legge": "legge.regionale", "regolamento": "regolamento.regionale"}[m.group(1)]
        date, number = m.group(2), m.group(3)
    if not date and intest_date(doc):
        date = intest_date(doc)
    mismatch = {}
    if listed:
        kind = kind or listed["kind"]
        ld = listed["date"] if "?" not in listed["date"] else None
        if ld and date and ld != date:
            mismatch["list_date"] = ld  # the site's list and the file disagree
        if number and listed["number"] and str(int(listed["number"])) != number:
            mismatch["list_number"] = listed["number"]
        date = date or ld
        number = number or listed["number"]
    # the URN can be wrong where the heading and the list agree (lr1973-38.xml: URN n. 39, heading n. 38)
    el = doc.find(f"{N}intestazione/{N}numDoc")
    hn = re.sub(r"\D", "", "".join(el.itertext())) if el is not None else ""
    if hn and number and hn != number and listed and listed["number"] and str(int(listed["number"])) == hn:
        mismatch.pop("list_number", None)
        mismatch["urn_number"] = number
        number = hn
    pub = meta.find(f"{N}descrittori/{N}pubblicazione")
    force = meta.find(f"{N}descrittori/{N}entratainvigore")
    closing = [t for t in (act.text(el)[0] for el in doc.iter(N + "formulafinale")) if "vigore" in t or "urgente" in t]
    intest = doc.find(N + "intestazione")
    title = ""
    if intest is not None and intest.find(N + "titoloDoc") is not None:
        t, _ = act.text(intest.find(N + "titoloDoc"))
        title = t
    st = act.state(doc)
    status, note = "live", ""
    if st == "out":
        status = "repealed"
        note = act.note(doc) or "; ".join(act.notes.get(doc.get("id") or "", []))
    past = sorted(d for d, _ in act.events.values() if d and d <= today)
    version = ymd(past[-1]) if past else None
    body = doc.find(N + "articolato")
    parts = []
    if body is not None:
        if status == "repealed":
            arts = []
            found = list(body.iter(N + "articolo"))
            for el in found:
                if act.followed(el, found):
                    continue
                num = number_of(el)
                rub = el.find(N + "rubrica")
                head = " ".join("".join(rub.itertext()).split()) if rub is not None else ""
                if head.startswith("(") and head.endswith(")") and head.count("(") == 1:
                    head = head[1:-1].strip()
                arts.append({"e": el.get("id") or "", "n": num, "d": desig_of(num), "h": head, "c": [],
                             "x": True, "note": note})
            parts.append({"name": "", "articles": arts})
        else:
            parts.append({"name": "", "articles": act.articles(body)})
    ann = doc.find(N + "annessi")
    if ann is not None:
        for a in ann.findall(N + "annesso"):
            den = a.find(f"{N}testata/{N}denAnnesso")
            tit = a.find(f"{N}testata/{N}titAnnesso")
            name = " ".join("".join(den.itertext()).split()) if den is not None else ""
            head = " ".join("".join(tit.itertext()).split()) if tit is not None else ""
            inner = a.find(f".//{N}articolato")
            if inner is not None:
                parts.append({"name": name, "articles": act.articles(inner)})
                continue
            cont = [c for c in a.iter() if c.tag in (N + "contenitore", N + "corpo")]
            if not cont or act.state(a) != "in" or status == "repealed":
                parts.append({"name": name, "articles": []})
                continue
            t, r = act.text(cont[0])
            parts.append({"name": name, "articles": [
                {"e": a.get("id") or "", "n": "", "d": None, "h": head, "doc": True,
                 "c": [{"n": "", "e": "", "t": t, "r": r}]}]})
    if status == "repealed":  # a law repealed in full: its annexes go with it
        for p in parts:
            for a in p["articles"]:
                if not a.get("x"):
                    a.update({"c": [], "x": True, "note": note})
    notes = []
    red = meta.find(N + "redazionale")
    if red is not None:
        for nt in red.findall(N + "nota"):
            t, _ = act.text(nt)
            if t:
                notes.append(t)
    issuer = "regione.umbria"
    key = f"{kind}.umbria:{date};{number}"
    out = {"key": key, "issuer": issuer, "kind": kind, "date": date, "number": number,
           "title": title, "pub": ymd(pub.get("norm")) if pub is not None else None,
           "in_force": ymd(force.get("norm")) if force is not None else None,
           "version": version, "status": status, "status_note": note,
           "source": BASE + "xml/" + os.path.basename(path), "parts": parts}
    if closing:
        out["closing"] = closing
    if notes:
        out["notes"] = notes
    if mismatch:
        out["mismatch"] = mismatch
    if act.future:
        out["future"] = act.future  # pieces of text not yet in force, left out
    return out


def convert(args):
    import json
    c_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                         "data", "raw", "regions", REGION)
    with open(os.path.join(c_dir, "acts.json"), encoding="utf-8") as f:
        acts = json.load(f)
    today = args.today or dt.date.today().strftime("%Y%m%d")
    laws, problems = [], []
    for a in acts:
        if not a.get("file"):
            problems.append({"act": a, "problem": "no XML file"})
            continue
        p = os.path.join(c_dir, "xml", a["file"])
        if not os.path.exists(p):
            problems.append({"act": a, "problem": "not downloaded"})
            continue
        try:
            law = convert_file(p, today, a)
        except ET.ParseError as e:
            problems.append({"act": a, "problem": f"XML error: {e}"})
            continue
        if not law["title"] and a.get("title"):
            law["title"] = a["title"]
        mm = law.get("mismatch") or {}
        if "list_number" in mm and "list_date" in mm:
            # the file holds another act (lr2001-18.xml is law 28/2001): its text is not 18/2001's
            problems.append({"act": a, "problem": f"the file holds another act: {law['key']}"})
            continue
        laws.append(law)
    seen = {}
    for law in laws:
        seen.setdefault(law["key"], []).append(law["source"])
    dups = {k: v for k, v in seen.items() if len(v) > 1}
    out = write_model(REGION, laws)
    n_live = sum(1 for x in laws if x["status"] == "live")
    by_kind = {}
    for x in laws:
        by_kind[x["kind"]] = by_kind.get(x["kind"], 0) + 1
    years = sorted(x["date"][:4] for x in laws if x["date"])
    info = {"region": REGION, "site": BASE,
            "licence": "Nessuna licenza dichiarata sul sito (banca dati pubblica dell'Assemblea legislativa)",
            "format": "NIR 2.2 multivigente, un file XML per atto",
            "acts": len(laws), "live": n_live, "by_kind": by_kind,
            "period": [years[0], years[-1]] if years else None, "as_of": ymd(today),
            "problems": problems, "duplicate_keys": dups}
    provenance(REGION, info)
    log("wrote", out, len(laws), "acts,", n_live, "live,", len(problems), "problems,", len(dups), "dup keys")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "convert"])
    ap.add_argument("--pause", type=float, default=1.0)
    ap.add_argument("--refresh-lists", action="store_true")
    ap.add_argument("--today", help="YYYYMMDD: read the text in force on this day")
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a)
    else:
        convert(a)
