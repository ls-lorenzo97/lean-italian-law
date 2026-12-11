"""Regione autonoma Trentino-Alto Adige/Südtirol: leggi regionali.

Source: Regione autonoma Trentino-Alto Adige, "Atti normativi"
(https://www.regione.taa.it/Documenti/Atti-normativi). The site is an
OpenContent (eZ Publish) portal with a public open-data API
(/api/opendata/v2/content/search/): every regional law is one "document"
tagged "Legge regionale" (tag 13618), with its metadata in Italian and
German and two PDF files:

  file         the consolidated Italian text ("lr_2018_2_it.pdf", a Word
               export updated after each amendment, footnotes give the
               amending acts)
  attachments  the Bollettino Ufficiale as published ("..._st.pdf")

The text is read from the PDF with pdftotext (poppler).

  python3 -I tools/regions/trentino_alto_adige.py fetch
  python3 -I tools/regions/trentino_alto_adige.py convert
"""
import argparse
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from regions.harvest import Client, log, write_model, provenance  # noqa: E402
from desig import parse_desig, label_of_num  # noqa: E402

REGION = "trentino.alto.adige"
SITE = "https://www.regione.taa.it"
API = SITE + "/api/opendata/v2/content/search/"
TAG = 13618  # "Legge regionale"


def check_json(body: bytes):
    d = json.loads(body)
    if "searchHits" not in d:
        raise ValueError(d.get("error_message", "unexpected answer"))


def check_pdf(body: bytes):
    if not body.startswith(b"%PDF"):
        raise ValueError("not a PDF")


def https(url: str) -> str:
    """The API writes http:// links to its own files; the site serves https."""
    p = urllib.parse.urlsplit(url)
    if p.scheme == "http" and p.hostname in ("www.regione.taa.it", "www.region.tnst.it"):
        return urllib.parse.urlunsplit(("https",) + tuple(p)[1:])
    return url


def fetch(args):
    c = Client(REGION, pause=args.pause)
    recs, offset, step = [], 0, 50
    while True:
        q = (f"classes [document] and raw[ezf_df_tag_ids] in [{TAG}] "
             f"sort [start_time=>asc] limit {step} offset {offset}")
        body = c.get(API + urllib.parse.quote(q), name=f"api/{offset:05d}.json",
                     check=check_json, refresh=args.refresh_lists)
        d = json.loads(body)
        recs += d["searchHits"]
        log("api", offset, len(d["searchHits"]), "of", d["totalCount"])
        offset += step
        if offset >= d["totalCount"] or not d["searchHits"]:
            break
    with open(c.path("records.json"), "w", encoding="utf-8") as f:
        json.dump(recs, f, ensure_ascii=False)
    for i, r in enumerate(recs):
        it = r["data"].get("ita-IT") or {}
        files = []
        if it.get("file"):
            files.append(("it", it["file"]["url"]))
        if args.with_bur or not it.get("file"):  # the Bollettino copy only when asked or when it is all there is
            for a in it.get("attachments") or []:
                files.append(("st", a["url"]))
        for tag, url in files:
            name = f"pdf/{r['metadata']['id']}-{tag}-{os.path.basename(urllib.parse.urlsplit(url).path)}"
            try:
                c.get(https(url), name=name, check=check_pdf)
            except Exception as e:
                log("fail", url, e)
        if i % 50 == 0:
            log(f"{i}/{len(recs)}")
    log("records", len(recs))


# ---------------------------------------------------------------- convert
#
# The PDFs are Word exports. `pdftohtml -xml` gives every run of text with
# its position and font size, which is what separates the four things on a
# page: the running head (the law's name, top of the page), the text, the
# footnote marks (small raised digits) and the footnotes (below a rule, in a
# smaller font). The footnotes carry the history: "In B.U. ...", "Articolo
# abrogato dall'art. ...", "Comma così sostituito dall'art. ...".

import subprocess
import xml.etree.ElementTree as ET

MONTHS = "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre"
# the month as a word: some headings misspell it ("24 SETTEMRE 1951", "29 APRLE 1972", "LEGGGE")
TITLE = re.compile(r"^LEG+E\s+REGIONALE\s+(\d{1,2})[°º]?\s+([A-Za-zÀ-ÿ]+)\s+(\d{4}),?\s*N\.?\s*(\d+)", re.I)

ART_UNICO = re.compile(r"^Articolo\s+unico\b\.?\s*(.*)$", re.I)
INDEX_LINE = re.compile(r"^Articolo\s+\d")
STRUCT = re.compile(r"^(CAPO|TITOLO|SEZIONE|PARTE|LIBRO)\s+[IVXLC\d]+\b", re.I)
LAT = (r"(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|nonies|decies|undecies|duodecies|terdecies|"
       r"quaterdecies|quinquiesdecies|sexiesdecies|septiesdecies)")
COMMA_NUM = re.compile(r"^(?:(\d+(?:\s*[-–]?\s*" + LAT + r")?\s*\.)|(\(\d+(?:\s*[-–]?\s*" + LAT + r")?\)))\s+")
ART_HEAD = re.compile(r"^Art\.\s*(\d+(?:\.\d+)*(?:\s*[-–/]?\s*" + LAT + r")?)\s*\.?\s*(.*)$")
# "ALLEGATI", "Allegato A)", "Allegato D – Tabella 1", "Allegato L/1"
ANNEX_HEAD = re.compile(r"^ALLEGAT[OI]\b(?:\s+[A-Z0-9]{1,3}(?:/\d+)?\)?(?:\s*[–-]\s*Tabella\s+\d+)?)?\s*:?$", re.I)
ITEM = re.compile(r"^(?:[a-z]{1,2}(?:\s*[-–]?\s*(?:bis|ter|quater))?\)|\d+\)|[-–•]\s)")
MARK = re.compile(r"\x02(\d+)\x03")
OMISSIS = re.compile(r"\(?\s*omissis\s*\)?", re.I)


def pdf_runs(path: str):
    """Pages of (height, runs); a run is (top, left, width, height, size, text)."""
    xml = subprocess.run(["pdftohtml", "-xml", "-i", "-stdout", "-q", path],
                         capture_output=True, check=True).stdout
    xml = re.sub(rb"<!DOCTYPE[^>]*>", b"", xml)
    root = ET.fromstring(xml)
    sizes = {}
    pages = []
    for page in root.iter("page"):
        for fs in page.iter("fontspec"):
            sizes[fs.get("id")] = float(fs.get("size"))
        runs = []
        for t in page.iter("text"):
            txt = "".join(t.itertext())
            runs.append((int(t.get("top")), int(t.get("left")), int(t.get("width")),
                         int(t.get("height")), sizes.get(t.get("font"), 0.0), txt))
        pages.append((int(page.get("height")), runs))
    return pages


def body_size(pages) -> float:
    """The size of the text: that of the law's title and article headings when
    there are any (long footnotes can outweigh the text), else the commonest."""
    heads, count = {}, {}
    for _, runs in pages:
        for r in runs:
            t = r[5].strip()
            if t:
                count[r[4]] = count.get(r[4], 0) + len(t)
                if re.match(r"^(Art\.\s*\d|LEGGE\s+REGIONALE\s+\d|Articolo\s+unico)", t):
                    heads[r[4]] = heads.get(r[4], 0) + 1
    pick = heads or count
    return max(pick, key=pick.get) if pick else 0.0


def lines_of(runs, body: float):
    """Group runs into lines; a small raised number becomes a mark \\x02N\\x03."""
    sup = [r for r in runs if r[5].strip().isdigit() and r[4] <= 0.72 * body]
    rest = sorted((r for r in runs if r not in sup), key=lambda r: (r[0], r[1]))
    lines = []
    for r in rest:
        for ln in lines:
            if abs(ln["top"] - r[0]) <= max(3, 0.3 * r[3]):
                ln["runs"].append(r)
                break
        else:
            lines.append({"top": r[0], "runs": [r]})
    for s in sup:  # attach marks to the line they sit on (raised: top a little above)
        best = None
        for ln in lines:
            d = s[0] - ln["top"]
            if -4 <= d <= 12 and (best is None or abs(d) < abs(s[0] - best["top"])):
                best = ln
        if best is None:
            lines.append({"top": s[0], "runs": [], "marks": [s]})
        else:
            best.setdefault("marks", []).append(s)
    out = []
    for ln in sorted(lines, key=lambda x: x["top"]):
        items = sorted([(r[1], r[2], r[5], r[4], False) for r in ln["runs"]] +
                       [(m[1], m[2], m[5], m[4], True) for m in ln.get("marks", [])])
        txt, right, sizes = "", None, []
        left, gap = None, False
        for lft, w, t, sz, is_mark in items:
            if is_mark:
                txt += f"\x02{t.strip()}\x03"
                right = lft + w
                continue
            if not t.strip():  # a space set as a run of its own
                right = lft + w if right is None else max(right, lft + w)
                gap = txt != ""
                continue
            if left is None:
                left = lft + (len(t) - len(t.lstrip())) * 4
            if (gap or (right is not None and lft - right > 3)) and txt and not txt.endswith(" ") \
                    and not t.startswith(" "):
                txt += " "
            gap = False
            txt += t
            right = lft + w
            sizes.append((len(t.strip()), sz))
        size = max(sizes)[1] if sizes else 0.0
        wide_blank = any(not r[5].strip() and r[2] >= 150 for r in ln["runs"])
        out.append({"top": ln["top"], "left": left if left is not None else 0,
                    "text": re.sub(r"[ \t\xa0]+", " ", txt).strip(), "size": size, "rule": wide_blank})
    return out


HEAD_ZONE = 100  # the running head sits at top 54-78 on every page, the text starts at 119 or below


def read_pdf(path: str):
    """-> (text lines, {note number: note}, body size).

    Footnotes are below a blank rule, or (older files) just in a smaller font
    starting with their number; a long note runs on over the next pages, at
    their top, in the same smaller font."""
    pages = pdf_runs(path)
    body = body_size(pages)
    text, notes, cur, carry = [], {}, None, False
    for pno, (height, runs) in enumerate(pages):
        lines = []
        for ln in lines_of(runs, body):
            if ln["top"] < HEAD_ZONE and not ln["rule"]:
                continue  # running head
            if re.fullmatch(r"\d{1,5}", ln["text"]) and ln["top"] > 0.85 * height:
                continue  # page number of the printed collection
            lines.append(ln)
        mode, ruled = ("notes" if carry else "text"), False
        for ln in lines:
            t = ln["text"]
            small = bool(ln["size"]) and ln["size"] < 0.9 * body
            if ln["rule"] and not t:
                mode, ruled = "notes", True
                continue
            if not t:
                continue
            if mode == "text" and small and (t.startswith("\x02") or (carry and not text_on_page(text, pno))):
                mode = "notes"
            elif mode == "notes" and not small and not ruled and not t.startswith("\x02"):
                mode = "text"  # the note carried over from the last page has ended
            if mode == "text":
                ln["page"] = pno
                text.append(ln)
                continue
            m = re.match(r"^\x02(\d+)\x03\s*(.*)$", t)
            if not m:  # a note number printed in the note font: only the next one
                m = re.match(r"^(\d+)\s+(\S.*)$", t)
                if m and int(m.group(1)) != (cur or 0) + 1:
                    m = None
            if m and (cur is None or int(m.group(1)) > cur):
                cur = int(m.group(1))
                notes[cur] = m.group(2).strip()
            elif re.fullmatch(r"\x02(\d+)\x03", t):
                cur = int(re.sub(r"\D", "", t))
                notes.setdefault(cur, "")
            elif cur is not None:
                if t.startswith(("-", "–", "•")):
                    notes[cur] = (notes[cur] + "\n" + t).strip()
                elif re.search(r"\w-$", notes[cur]) and t[:1].islower():
                    notes[cur] = notes[cur][:-1] + t  # "è stata a-" / "brogata"
                else:
                    notes[cur] = (notes[cur] + " " + t).strip()
        carry = mode == "notes" and bool(lines) and bool(lines[-1]["size"] and lines[-1]["size"] < 0.9 * body)
    for k in notes:
        notes[k] = MARK.sub("", notes[k]).strip()
    return text, notes, body


def text_on_page(text, pno) -> bool:
    return bool(text) and text[-1].get("page") == pno


def join(lines) -> str:
    out = ""
    for t in lines:
        if out.endswith("-") and not out.endswith(" -") and t[:1].isalpha():
            out += t
        elif out:
            out += " " + t
        else:
            out = t
    return out


def is_art(tt: str, left: int, margin: int):
    """An article heading starts at the margin; a heading line with nothing else on it
    ("Art. 4", "Art. 4 (Heading)") can also be indented (LR_1951_9_it.pdf)."""
    if ITEM.match(tt) or left > margin + 80:
        return None
    m = ART_HEAD.match(tt) or ART_UNICO.match(tt)
    if m and left > margin + 12:
        rest = m.group(m.lastindex).strip()
        if rest and not rest.startswith(("(", "- ", "– ")) and not re.fullmatch(r"\(?omissis\)?\.?", rest, re.I):
            return None
    return m


def parse_law(text_lines, notes):
    """-> (heading line, title, title marks, preamble, articles)."""
    # the title block: "LEGGE REGIONALE <date>, N. <n>", then the title,
    # which ends with the mark of its first footnote ("In B.U. ...")
    i = 0
    while i < len(text_lines) and not TITLE.match(MARK.sub("", text_lines[i]["text"])):
        i += 1
    if i == len(text_lines):
        return "", "", [], [], []
    head_line = MARK.sub("", text_lines[i]["text"])
    title_marks = [int(x) for x in MARK.findall(text_lines[i]["text"])]
    j = i + 1
    title = []
    while j < len(text_lines):
        t = text_lines[j]["text"]
        tt = MARK.sub("", t)
        if ART_HEAD.match(tt) or ART_UNICO.match(tt) or INDEX_LINE.match(tt) or tt.upper() == "INDICE":
            break
        title.append(t)
        j += 1
        if MARK.search(t):
            break
    title_txt = join(title)
    title_marks += [int(x) for x in MARK.findall(title_txt)]
    rest = text_lines[j:]
    # the left margin: where most continuation lines start (a low percentile,
    # so that laws that are mostly indented lists still find it)
    margin = sorted(ln["left"] for ln in rest)[len(rest) * 15 // 100] if rest else 0
    # odd and even pages can have different margins (212 and 234 in LR_1955_32_it.pdf)
    by_page = {}
    for ln in text_lines:
        by_page.setdefault(ln.get("page"), []).append(ln["left"])
    page_margin = {p: sorted(v)[len(v) * 15 // 100] for p, v in by_page.items() if len(v) >= 6}

    def mg(ln):
        return page_margin.get(ln.get("page"), margin)
    # an index ("INDICE", "Articolo 1  heading") and anything else before "Art. 1"
    k = 0
    while k < len(rest) and not is_art(MARK.sub("", rest[k]["text"]).strip(), rest[k]["left"], mg(rest[k])):
        k += 1
    preamble = [ln["text"] for ln in rest[:k] if not INDEX_LINE.match(ln["text"]) and ln["text"].upper() != "INDICE"]
    unnumbered = {"e": "", "n": "", "d": None, "h": "", "c": [], "_paras": [], "_marks": [], "_head": ""}
    if k == len(rest):  # no "Art.": the whole text is one unnumbered article
        body, preamble, art = rest, [], unnumbered
        arts = [art] if rest else []
    elif any(INDEX_LINE.match(x["text"]) for x in rest[:k]):
        body, art, arts, preamble = rest[k:], None, [], []  # the index, and its headings, are not text
    elif preamble and not re.fullmatch(r"\(.*\)", MARK.sub("", " ".join(preamble)).strip()):
        # text before the first "Art." (e.g. 1951/14: the first article has no heading)
        body, art, arts, preamble = rest, unnumbered, [unnumbered], []
    else:
        body, art, arts = rest[k:], None, []
    para, in_struct = None, False
    annexes = []  # after "ALLEGATI" / "ALLEGATO A": the annexes, a part each
    open_br = [False]

    def flush():
        nonlocal para
        if para is not None and art is not None:
            txt = join(para["lines"])
            inside = para.get("bracket") or open_br[0]
            art["_paras"].append(("\x04" if inside else "") + txt)
            # a bracket can stay open over several paragraphs: "[1. ... :" / "a) ...;" / "b) ...]"
            open_br[0] = inside and not re.search(r"\]\W*$", MARK.sub("", txt))
        para = None

    for ln in body:
        raw = ln["text"]
        tt = MARK.sub("", raw).strip()
        if not tt:
            continue
        if arts and ANNEX_HEAD.match(tt) and (tt.isupper() or len(tt) <= 30):
            flush()
            if not annexes or not re.fullmatch(r"ALLEGATI", annexes[-1]["name"].upper()) or annexes[-1]["lines"]:
                annexes.append({"name": tt.rstrip(":").strip(), "lines": []})
            else:  # "ALLEGATI" then "Allegato A)": the first annex takes the second name
                annexes[-1]["name"] = tt.rstrip(":").strip()
            continue
        if annexes:
            annexes[-1]["lines"].append(raw)
            continue
        # "[Art. 14 (Norma transitoria) ...]", "[19. Il bilancio ...]": text no longer in force,
        # shown in square brackets (its footnote says which act repealed it)
        br = False
        if tt.startswith("[") and len(tt) > 1:
            inner = tt[1:].lstrip()
            if ART_HEAD.match(inner) or COMMA_NUM.match(inner) or ITEM.match(inner) or inner[:1].isupper():
                br, tt = True, inner
                raw = raw.replace("[", "", 1)
        lm = mg(ln)
        m = is_art(tt, ln["left"], lm) if k < len(rest) else None
        if m:
            flush()
            if m.re is ART_HEAD:
                num, rest_txt = "Art. " + m.group(1), m.group(2).strip()
            else:
                num, rest_txt = "Articolo unico", m.group(1).strip()
            art = {"e": "", "n": " ".join(num.split()), "d": None, "h": "", "c": [], "_paras": [],
                   "_marks": [int(x) for x in MARK.findall(raw.split(rest_txt[:8])[0] if rest_txt else raw)],
                   "_head": ""}
            if br:
                art["_bracket"] = True
            open_br[0] = False
            arts.append(art)
            in_struct = False
            dm = re.match(r"^[-–]\s*(.*)$", rest_txt)
            if dm:  # "Art. 6. - (1) È autorizzata ...": the text starts on the heading line
                cut = re.match(r"^\s*Art\.[^-–]*[-–]\s*", raw)
                if cut and raw[cut.end():].strip():
                    para = {"lines": [raw[cut.end():]]}
                continue
            art["_head"] = rest_txt
            if rest_txt:
                art["_marks"] = [int(x) for x in MARK.findall(raw)]
            continue
        if STRUCT.match(tt) and (ln["left"] > lm + 40 or tt.isupper()):
            flush()
            in_struct = True
            continue
        if in_struct and tt.isupper():
            continue
        in_struct = False
        if art is None:
            continue
        # a heading that wraps: "Art. 2 (Funzioni dei" / "comuni)"
        h = art["_head"]
        if h.startswith("(") and (h.count("(") > h.count(")") or not MARK.sub("", h).rstrip().endswith(")")) \
                and not art["_paras"] and para is None and not COMMA_NUM.match(tt):
            art["_head"] += " " + tt
            art["_marks"] += [int(x) for x in MARK.findall(raw)]
            continue
        prev = MARK.sub("", para["lines"][-1]).rstrip() if para else ""
        ended = not prev or prev[-1] in ".;:!?]"
        marked = bool(COMMA_NUM.match(tt) or ITEM.match(tt))
        if ln["left"] <= lm + 8:  # at the lm: a line that goes on, unless a numbered item after a full stop
            starts = marked and ended
        elif ln["left"] <= lm + 30:  # the indent of a new paragraph
            starts = marked or ended or not tt[:1].islower()
        else:  # deeper: a list item, or the hanging part of one (a table row, a continued item)
            starts = marked
        if para is None or starts or br:
            flush()
            para = {"lines": [raw], "bracket": br}
        else:
            para["lines"].append(raw)
    flush()
    return head_line, title_txt, title_marks, preamble, arts, annexes


ABROG_ART = re.compile(r"^\s*(?:Articolo|Art\.)\s+(?:\S+\s+){0,3}?(?:espressamente\s+|implicitamente\s+)?abrogat", re.I)
ABROG_COMMA = re.compile(r"^\s*(?:Comma|Commi|Il comma|Lettera|Numero|Periodo)\b[^.]*?\babrogat", re.I)


def finish_article(a, notes):
    head = a.pop("_head").strip()
    marks = a.pop("_marks")
    om = bool(re.fullmatch(r"\(?\s*omissis\s*\)?\.?", head, re.I))
    if not om and head:
        hm = re.match(r"^\((.*)\)\.?$", head)
        a["h"] = (hm.group(1) if hm else head).strip()
    lab = label_of_num(a["n"].replace("–", "-")) if a["n"] else None
    if lab:
        try:
            a["d"] = list(parse_desig(lab))
        except ValueError:
            a["d"] = None
    commi, cur = [], None
    paras = a.pop("_paras")
    numbered = any(COMMA_NUM.match(MARK.sub("", p)) for p in paras)
    for p in paras:
        br = p.startswith("\x04")
        p = p.lstrip("\x04")
        pm = [int(x) for x in MARK.findall(p)]
        t = MARK.sub("", p).strip()
        nm = COMMA_NUM.match(t)
        if nm:
            num = nm.group(1) or nm.group(2)
            cur = {"n": " ".join(num.replace("–", "-").split()), "e": "", "t": t[nm.end():].strip(),
                   "r": [], "_marks": pm, "_br": br}
            commi.append(cur)
        elif cur is not None and (ITEM.match(t) or numbered) and (not br or cur["_br"]):
            cur["t"] += "\n" + t
            cur["_marks"] += pm
        else:
            cur = {"n": "", "e": "", "t": t, "r": [], "_marks": pm, "_br": br}
            commi.append(cur)
    for c in commi:
        whole = c["t"].startswith("[") and re.search(r"\]\W*$", c["t"])  # "5-ter. [Al fine ... ]."
        if c.pop("_br") or whole:  # bracketed: repealed, kept in the PDF for reference
            c["t"], c["x"] = "", True
    # each footnote goes where its mark is: on the heading (the article's notes) or in a comma
    for c in commi:
        cm = c.pop("_marks")
        cn = [notes[k] for k in dict.fromkeys(cm) if notes.get(k)]
        if cn:
            c["notes"] = cn
        ct = c["t"].strip()
        if OMISSIS.fullmatch(ct) or re.fullmatch(r"[.\s…]+", ct):
            c["t"] = ""
            if any(ABROG_COMMA.search(n) or ABROG_ART.search(n) for n in cn):
                c["x"] = True
            else:
                c["omissis"] = True
    a["c"] = commi
    nts = [notes[k] for k in dict.fromkeys(marks) if notes.get(k)]
    if nts:
        a["notes"] = nts
    if a.pop("_bracket", False):  # the whole article in square brackets
        a["x"], a["c"] = True, []
        if not nts:
            gone = [n for c in commi for n in c.get("notes", []) if re.search(r"abrogat", n, re.I)]
            if gone:
                a["notes"] = list(dict.fromkeys(gone))
        return a
    if not any(c["t"] for c in commi):
        # no text left: "(omissis)" or just the heading; the note on the
        # heading says why ("Articolo abrogato dall'art. ...")
        hn = [notes[k] for k in marks if notes.get(k)]
        if any(ABROG_ART.search(n) for n in hn):
            a["x"] = True
            a["note"] = " ".join(hn)
            a["c"] = []
        elif commi and all(c.get("x") for c in commi):
            a["x"] = True
            a["note"] = "; ".join(dict.fromkeys(n for c in commi for n in c.get("notes", [])))
        elif om or not commi or all(c.get("omissis") for c in commi):
            # "(omissis)": the article only amended another act, whose text now holds its words
            a["omissis"] = True
            a["c"] = []
    return a


def convert_record(rec: dict, pdf: str):
    it = rec["data"].get("ita-IT") or {}
    from regions.harvest import it_date
    text, notes, body = read_pdf(pdf)
    head_line, title_txt, title_marks, preamble, arts, annexes = parse_law(text, notes)
    arts = [finish_article(a, notes) for a in arts]
    annex_parts = []
    for i, ax in enumerate(annexes):
        marks = [int(x) for ln in ax["lines"] for x in MARK.findall(ln)]
        body_txt = "\n".join(MARK.sub("", ln).strip() for ln in ax["lines"]).strip()
        name = re.sub(r"\)$", "", ax["name"]).strip()
        name = re.sub(r"^ALLEGAT([OI])", lambda m: "Allegat" + m.group(1).lower(), name)
        art = {"e": f"all_{i + 1}", "n": "", "d": None, "h": "", "doc": True,
               "c": [{"n": "", "e": "c1", "t": body_txt, "r": []}] if body_txt else []}
        nts = [notes[k] for k in dict.fromkeys(marks) if notes.get(k)]
        if nts:
            art["notes"] = nts
        annex_parts.append({"name": name, "articles": [art] if body_txt else []})
    m = TITLE.match(head_line)
    date = number = None
    if m:
        date = it_date(m.group(1), m.group(2), m.group(3))
        number = m.group(4)
    code = it.get("has_code") or ""
    cm = re.match(r"LR_(\d{4})_(\d+)$", code, re.I)
    # the key comes from the site's metadata (date of signature, number); the PDF's own
    # heading is the fallback, and where they differ that is recorded (LR_1950_11_it.pdf
    # is headed "24 agosto 1953, n. 8" over the text of law 11/1950)
    mismatch = {}
    meta_date = (it.get("data_di_firma") or "")[:10] or None
    meta_num = (it.get("protocollo") or "").strip() or (cm.group(2) if cm else None)
    if meta_date and date and meta_date != date:
        mismatch["pdf_date"] = date
    if meta_num and number and meta_num != number:
        mismatch["pdf_number"] = number
    date, number = meta_date or date, meta_num or number
    tnotes = [notes[k] for k in title_marks if k in notes]
    pub = None
    for n in tnotes:
        pm = re.search(r"B\.\s*U\.\s*(?:n\.\s*\S+\s+del\s+)?(\d{1,2})\s+(" + MONTHS + r")\s+(\d{4})", n, re.I)
        if pm:
            pub = it_date(*pm.groups())
            break
    status, note = "live", ""
    lawrep = [n for n in tnotes if re.search(r"(?:^|[.;]\s+)(?:La presente\s+)?(?:Legge|L\.\s*R\.)\s+(?:è\s+(?:stata\s+)?)?"
                                              r"(?:\w+\s+)?abrogata\b", n, re.I)]
    if lawrep:
        status, note = "repealed", " ".join(lawrep)
    elif text and not arts and any(re.search(r"\babrogat", n, re.I) for n in tnotes):
        # no text left, and the notes on the title say why ("La parte residua è stata abrogata ...")
        status, note = "repealed", " ".join(n for n in tnotes if re.search(r"\babrogat", n, re.I))
    elif arts and all(a.get("x") for a in arts):
        status, note = "repealed", "tutti gli articoli risultano abrogati (note al testo)"
    title = MARK.sub("", title_txt).strip() or (it.get("description") or "").strip()
    file_url = (it.get("file") or {}).get("url") or ""
    law = {"key": f"legge.regionale.{REGION}:{date};{number}", "issuer": f"regione.{REGION}",
           "kind": "legge.regionale", "date": date, "number": number, "title": title, "pub": pub,
           "version": None, "status": status, "status_note": note,
           "source": https(file_url) if file_url else SITE + f"/api/opendata/v2/content/read/{rec['metadata']['id']}",
           "parts": [{"name": "", "articles": arts}] + annex_parts}
    if tnotes:
        law["notes"] = tnotes
    if preamble:  # e.g. "(Estratto)": only part of the law is given
        law["preamble"] = MARK.sub("", "\n".join(preamble)).strip()
    if mismatch:
        law["mismatch"] = mismatch
    if not text:
        law["problem"] = "no text layer in the PDF"
    return law


def catalog_record(rec: dict, why: str) -> dict:
    """A law the site lists but whose Italian coordinated text it does not serve: an entry with
    key, title and dates from the metadata, no text (parts []) and no status, so that
    references to it still find it. "files" lists the scanned Bollettino the site does serve."""
    from regions.harvest import it_date
    it = rec["data"].get("ita-IT") or {}
    code = it.get("has_code") or ""
    cm = re.match(r"LR_(\d{4})_(\d+)$", code, re.I)
    date = (it.get("data_di_firma") or "")[:10] or None
    number = (it.get("protocollo") or "").strip() or (cm.group(2) if cm else None)
    desc = " ".join((it.get("description") or "").split())
    bu = it.get("bu") or ""
    title = re.sub(r"\s*\(\s*B\.\s*U\.[^()]*\)\s*$", "", desc).strip()
    pub = None
    pm = re.search(r"(\d{1,2})\s+(" + MONTHS + r")\s+(\d{4})", bu, re.I)
    if pm:
        pub = it_date(*pm.groups())
    files = [https(a["url"]) for a in (it.get("attachments") or []) if a.get("url")]
    law = {"key": f"legge.regionale.{REGION}:{date};{number}", "issuer": f"regione.{REGION}",
           "kind": "legge.regionale", "date": date, "number": number, "title": title, "pub": pub,
           "version": None, "status": "", "status_note": "testo non disponibile: " + why,
           "source": SITE + f"/api/opendata/v2/content/read/{rec['metadata']['id']}",
           "parts": [], "catalog": True, "text_missing": why}
    if files:
        law["files"] = files
    return law


def convert(args):
    d = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                     "data", "raw", "regions", REGION)
    with open(os.path.join(d, "records.json"), encoding="utf-8") as f:
        recs = json.load(f)
    laws, problems = [], []
    for r in recs:
        rid = r["metadata"]["id"]
        cands = sorted(x for x in os.listdir(os.path.join(d, "pdf")) if x.startswith(f"{rid}-it-"))
        name = r["metadata"]["name"].get("ita-IT") or ""
        if not cands:
            it = r["data"].get("ita-IT") or {}
            why = ("il file del testo coordinato italiano non è un PDF: il sito serve una pagina HTML "
                   "di errore ('la pagina richiesta non è presente sul sito')") if it.get("file") else \
                "nessun testo coordinato italiano: solo la scansione del Bollettino"
            problems.append({"id": rid, "name": name, "title": (it.get("description") or "").strip(),
                             "url": https((it.get("file") or {}).get("url") or "") or None,
                             "problem": why})
            laws.append(catalog_record(r, why))
            continue
        if re.search(r"_st\.pdf$", cands[0], re.I):  # the bilingual Bollettino, not a consolidated text
            it = r["data"].get("ita-IT") or {}
            problems.append({"id": rid, "name": name, "title": (it.get("description") or "").strip(),
                             "url": https((it.get("file") or {}).get("url") or "") or None,
                             "problem": "nessun testo coordinato italiano: solo il Bollettino bilingue"})
            laws.append(catalog_record(r, "nessun testo coordinato italiano: solo il Bollettino bilingue"))
            continue
        try:
            law = convert_record(r, os.path.join(d, "pdf", cands[0]))
        except Exception as e:  # a PDF the tools cannot read
            problems.append({"id": rid, "name": name, "problem": f"{type(e).__name__}: {e}"})
            continue
        if law.get("problem"):
            problems.append({"id": rid, "name": name, "problem": law.pop("problem")})
        laws.append(law)
    seen = {}
    for law in laws:
        seen.setdefault(law["key"], []).append(law["source"])
    dups = {k: v for k, v in seen.items() if len(v) > 1}
    out = write_model(REGION, laws)
    n_live = sum(1 for x in laws if x["status"] == "live")
    n_cat = sum(1 for x in laws if x.get("catalog"))
    years = sorted(x["date"][:4] for x in laws if x["date"])
    info = {"region": REGION, "site": SITE + "/Documenti/Atti-normativi",
            "api": API, "licence": "Nessuna licenza dichiarata per i testi; portale OpenContent con API open data pubblica",
            "format": "PDF (testo coordinato, esportazione Word), metadati dall'API open data",
            "acts": len(laws), "live": n_live, "catalog_only": n_cat,
            "period": [years[0], years[-1]] if years else None,
            "problems": problems, "duplicate_keys": dups}
    provenance(REGION, info)
    log("wrote", out, len(laws), "acts,", n_live, "live,", len(problems), "problems,", len(dups), "dup keys")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "convert"])
    ap.add_argument("--pause", type=float, default=1.0)
    ap.add_argument("--refresh-lists", action="store_true")
    ap.add_argument("--with-bur", action="store_true", help="also download the Bollettino PDFs")
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a)
    else:
        convert(a)  # noqa: F821
