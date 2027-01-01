"""Regione Calabria: every regional law, coordinated text, with status.

Source: Consiglio regionale della Calabria, Open Data (catalogue
https://www.consiglioregionale.calabria.it/OpenData/catalogo-opendata-consrc-integrato-VF_CMC_AFA.rdf).
One XML list per legislature (I-XIII, 1970-today, licence CC BY 4.0) gives for
each law its number, date, title, publication date and TESTO = "vigente" or
"abrogato"; each law's text is a PDF of the coordinated text (testo coordinato,
with the amending history in footnotes), at /bdf/api/BDF?numero=N&anno=Y.

  python3 -I tools/regions/calabria.py fetch     # 13 lists + one PDF per law
  python3 -I tools/regions/calabria.py parse     # -> $REGIONI_OUT/model/calabria.jsonl.gz
  python3 -I tools/regions/calabria.py sources   # -> $REGIONI_OUT/sources/calabria.json

The PDF body is set in 10 pt, footnotes in 8 pt and footnote marks in 5-6.5 pt:
the text of the commi is the body only, the footnotes (amendment notes) are kept
apart and attached to the article where their mark appears.
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import southcommon as sc  # noqa: E402
from regions.region_keys import right_key  # noqa: E402

REGION = "calabria"
SITE = "https://www.consiglioregionale.calabria.it"
CATALOG = SITE + "/OpenData/catalogo-opendata-consrc-integrato-VF_CMC_AFA.rdf"
LEGISLATURES = range(1, 14)
LICENSE = "CC BY 4.0 (catalogo open data DCAT-AP_IT del Consiglio regionale della Calabria)"


def raw(*p):
    return os.path.join(sc.RAW, REGION, *p)


def list_url(leg):
    return f"{SITE}/bdf/api/CTG?Legislatura={leg}"


def pdf_url(num, year):
    return f"{SITE}/bdf/api/BDF?numero={num}&anno={year}"


def read_lists():
    laws = []
    for leg in LEGISLATURES:
        p = raw("lists", f"leg{leg:02d}.xml")
        if not os.path.exists(p):
            continue
        root = ET.parse(p).getroot()
        for el in root.findall("LEGGE"):
            d = {c.tag: (c.text or "").strip() for c in el}
            d["legislatura"] = leg
            laws.append(d)
    return laws


def year_of(law):
    """The year in the PDF address: the one the list gives in URNPAGINA."""
    m = re.search(r"anno=(\d{4})", law.get("URNPAGINA", ""))
    return m.group(1) if m else law["DATA"][:4]


def fetch(args):
    f = sc.Fetcher(REGION)
    f.get_file(CATALOG, "catalog.rdf")
    for leg in LEGISLATURES:
        p = raw("lists", f"leg{leg:02d}.xml")
        if args.refresh_list and os.path.exists(p):
            os.remove(p)
        f.get_file(list_url(leg), f"lists/leg{leg:02d}.xml")
    laws = read_lists()
    print(f"{len(laws)} laws in the lists", flush=True)
    for i, law in enumerate(sorted(laws, key=lambda x: (year_of(x), int(x["NUMERO"])))):
        y, n = year_of(law), law["NUMERO"]
        try:
            f.get_file(pdf_url(n, y), f"pdf/{y}/{int(n):03d}.pdf", ok404=True)
        except sc.Blocked as e:
            print("BLOCKED", e, flush=True)
            return 1
        if (i + 1) % 100 == 0:
            print(f"{i + 1}/{len(laws)}", flush=True)
    print("laws complete", flush=True)
    try:
        probe_gaps(f, laws)
    except sc.Blocked as e:
        print("BLOCKED", e, flush=True)
        return 1
    try:
        fetch_regolamenti(f)
        fetch_burc(f)
    except sc.Blocked as e:
        print("BLOCKED", e, flush=True)
        return 1
    print("fetch complete", flush=True)
    return 0


def list_gaps(laws):
    """(year, number) missing between 1 and the highest number of each year in the lists."""
    by_year = {}
    for law in laws:
        if law["NUMERO"].isdigit():
            by_year.setdefault(year_of(law), set()).add(int(law["NUMERO"]))
    return [(y, n) for y, ns in sorted(by_year.items()) for n in range(1, max(ns) + 1) if n not in ns]


def probe_gaps(f, laws):
    """The PDF service answers for some laws the open-data lists leave out (13/2001, 11/2005 ...):
    ask it for every number missing from a year's sequence; a 404 is remembered."""
    found = []
    for y, n in list_gaps(laws):
        if f.get_file(pdf_url(n, y), f"pdf/{y}/{n:03d}.pdf", ok404=True):
            found.append({"anno": y, "numero": str(n)})
    with open(raw("gaps.json"), "w", encoding="utf-8") as fh:
        json.dump({"probed": len(list_gaps(laws)), "found": found}, fh, indent=1)
    print(f"gaps: {len(found)} laws found outside the lists", flush=True)


REG_PAGE = SITE + "/portale/BancheDati/Regolamenti/Regionali"
REG_ITEM = re.compile(r'<a href="([^"]+\.pdf)"[^>]*><strong>\s*(Regolamento regionale[^<]*)</strong></a>\s*</span>'
                      r'\s*<br\s*/?>\s*<span class="grigio">(.*?)</span>', re.S | re.I)


def fetch_regolamenti(f):
    """Regional regulations: one list per year (form POST anno=YYYY), one PDF each.
    The database says it is updated to BURC n. 24 of 11/2/2019."""
    import html as H
    import urllib.parse
    p = f.get_file(REG_PAGE, "regolamenti/index.html")
    page = open(p, encoding="utf-8", errors="replace").read()
    years = re.findall(r'<option value="(\d{4})"', page[page.find('name="anno"'):])
    items = []
    for y in years:
        yp = f.get_file(REG_PAGE, f"regolamenti/{y}.html", data=urllib.parse.urlencode({"anno": y}).encode(),
                        headers={"Content-Type": "application/x-www-form-urlencoded"})
        for href, name, title in REG_ITEM.findall(open(yp, encoding="utf-8", errors="replace").read()):
            url = urllib.parse.quote(H.unescape(href.strip()).replace("http://", "https://", 1), safe=":/?&=%#~")
            items.append({"year": y, "url": url, "name": sc.clean_space(name),
                          "title": sc.clean_space(H.unescape(re.sub(r"<[^>]+>", "", title)))})
    with open(raw("regolamenti", "items.json"), "w", encoding="utf-8") as fh:
        json.dump(items, fh, ensure_ascii=False, indent=0)
    for it in items:
        name = re.sub(r"[^\w.-]+", "_", it["url"].rsplit("/", 1)[-1])
        f.get_file(it["url"], f"regolamenti/pdf/{it['year']}/{name}", ok404=True)
    print(f"regolamenti: {len(items)}", flush=True)


# The Consiglio's database of regulations stops at BURC n. 24 of 11/2/2019. The BURC portal
# (Bollettino Ufficiale della Regione Calabria) has a search by year of publication and by
# section: Parte Prima, "REGOLAMENTI" gives each regulation (and the coordinated texts it
# republishes) with its PDF.
BURC = "https://burc.regione.calabria.it"
BURC_YEARS = range(2009, 2027)


def burc_query(year, sezione):
    import base64
    q = (f"anno={year}###numero=###dataBURCAl=###dataBURCDal=###dataAtto=###numeroAtto=###oggetto=###"
         f"idSezione={sezione}")
    import urllib.parse
    return f"{BURC}/ricerca.jsp?q=" + urllib.parse.quote(base64.b64encode(q.encode()).decode())


def burc_entries(page, year):
    """The regulations in one BURC search page: [{atto, date, text, attachments}]."""
    import html as H
    out = []
    for li in re.findall(r"<li>(.*?)</li>", page, re.S):
        links = re.findall(r"download\?attachedID=(\d+)&(?:amp;)?documentiID=(\d+)", li)
        if not links or 'title="REGOLAMENTI"' not in li:
            continue
        atto = re.search(r"Atto\s+n\.\s*(\d+)\s+del\s+(\d{2})/(\d{2})/(\d{4})", li)
        text = " ".join(" ".join(H.unescape(re.sub(r"<[^>]+>", " ", p_)).split())
                        for p_ in re.findall(r'<p class="risultato-ricerca-text-burc">(.*?)</p>', li, re.S))
        out.append({"burc_year": year, "atto": atto.group(1) if atto else "",
                    "date": f"{atto.group(4)}-{atto.group(3)}-{atto.group(2)}" if atto else "",
                    "text": text, "attachments": [{"attached": a, "doc": d} for a, d in links]})
    return out


def fetch_burc(f):
    p = f.get_file(f"{BURC}/ricerca.jsp", "burc/ricerca.html")
    page = open(p, encoding="utf-8", errors="replace").read()
    m = re.search(r'<option value="(\[[\d, ]+\])">\s*REGOLAMENTI', page)
    if not m:
        print("BURC: no REGOLAMENTI section in the search form", flush=True)
        return
    entries = []
    for y in BURC_YEARS:
        yp = f.get_file(burc_query(y, m.group(1)), f"burc/search_{y}.html")
        entries += burc_entries(open(yp, encoding="utf-8", errors="replace").read(), y)
    with open(raw("burc", "entries.json"), "w", encoding="utf-8") as fh:
        json.dump(entries, fh, ensure_ascii=False, indent=0)
    for e in entries:  # the first attachment is the text of the act; the others are its annexes
        a = e["attachments"][0]
        f.get_file(f"{BURC}/visualizzatore-ws/download?attachedID={a['attached']}&documentiID={a['doc']}",
                   f"burc/pdf/{a['doc']}_{a['attached']}.pdf", ok404=True)
    print(f"BURC regolamenti: {len(entries)} entries", flush=True)


# ---------------------------------------------------------------------------
# parse

MARK = ""  # put before each footnote-mark digit in the body text


def pdf_text_cached(path):
    """pdf_text, kept next to the PDF (.text.json) so that parsing again is quick."""
    cache = path + ".text.json"
    st = os.stat(path)
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            c = json.load(f)
        if c.get("size") == st.st_size and (c.get("version") == TEXT_VERSION or (
                False and not c.get("why") and law_pages(path)[0] == law_pages(path)[1]
                and sum(ch.isalpha() for ch in c["text"]) >= 0.3 * len(re.sub(r"\s", "", c["text"])))):
            return c["text"], c["notes"], c["why"]  # (version 1 read every page: the same when none is cut)
    text, notes, why = pdf_text(path)
    with open(cache + ".part", "w", encoding="utf-8") as f:
        json.dump({"size": st.st_size, "version": TEXT_VERSION, "text": text, "notes": notes, "why": why}, f,
                  ensure_ascii=False)
    os.replace(cache + ".part", cache)
    return text, notes, why


TEXT_VERSION = 6


LAW_END = re.compile(r"fatto\s+obbligo\s+a\s+chiunque", re.I)


def law_pages(path):
    """(pages holding the law's own text, pages in the file). Budget laws carry
    thousands of pages of tables after their articles: the text ends on the page with
    the promulgation formula ("E' fatto obbligo a chiunque spetti ..."), or else after
    the last article heading that is followed by GAP pages with none (the annexes)."""
    import pypdfium2 as pdfium
    d = pdfium.PdfDocument(path)
    try:
        n = len(d)
        if n <= 40:
            return n, n
        last_art = 0
        for i in range(n):
            pg = d[i]
            tp = pg.get_textpage()
            t = tp.get_text_range()
            tp.close()
            pg.close()
            if LAW_END.search(t):
                return min(n, i + 2), n  # the formula may run onto the next page
            if PAGE_ART.search(t):
                last_art = i
            elif i - last_art > GAP:
                return min(n, last_art + 2), n
        return n, n
    finally:
        d.close()


PAGE_ART = re.compile(r"(?m)^\s*\[?\s*(?:Art(?:icolo|\.)\s*\d+(?:\s*[-\s]?\s*(?:%s))?|Art(?:icolo|\.)\s*unico)\s*\.?"
                      r"\s*(?:$|[-–—(])" % sc.LATIN, re.I)
GAP = 6


def stream_text(path):
    """The text of a PDF in the order of its content stream (pdfium), no notes apart."""
    import pypdfium2 as pdfium
    d = pdfium.PdfDocument(path)
    try:
        out = []
        for i in range(len(d)):
            pg = d[i]
            tp = pg.get_textpage()
            out.append(tp.get_text_range())
            tp.close()
            pg.close()
        return "\n".join(out).replace("\r\n", "\n").replace("\r", "\n")
    finally:
        d.close()


def pdf_text(path):
    """(body text with footnote marks, {mark: note text}, problem) of one PDF."""
    import pdfplumber
    body_pages, notes = [], {}
    upto, total = law_pages(path)
    why = f"pagine {upto + 1}-{total} (allegati, tabelle) non convertite" if upto < total else ""
    with pdfplumber.open(path, pages=list(range(1, upto + 1))) as pdf:
        sizes = {}
        for pg in pdf.pages[:40]:
            for ch in pg.chars:
                k = round(ch["size"])
                sizes[k] = sizes.get(k, 0) + 1
            pg.close()
        if not sizes:
            return "", {}, "no text layer"
        main = max(sizes, key=sizes.get)  # body size (10 or 12)
        for pg in pdf.pages:
            chars = pg.chars
            if not any(c["size"] >= main - 1.2 for c in chars):
                pg.close()
                continue
            note_top, footer = note_zone(chars, main)
            small = [c for c in chars if c["size"] < main - 1.2]
            for c in small:
                if c["top"] < note_top - 1 and c["text"].isdigit():
                    c["text"] = MARK + c["text"]  # a mark inside the body
            # above the notes: the text, small letters too (small capitals: "ART. 1 – OGGETTO");
            # the page footer ("fonte: http://burc...", page numbers) is left out
            body_page = pg.filter(lambda o: o.get("object_type") != "char" or (
                o["top"] < note_top - 1 and round(o["top"]) not in footer
                and (o["size"] >= main - 1.2 or o["text"].startswith(MARK) or not o["text"].isdigit())))
            body_pages.append(body_page.extract_text(x_tolerance=1.5) or "")
            foot = [c for c in small if c["top"] >= note_top - 1]
            notes.update(footnotes(foot))
            pg.close()
    text = "\n".join(body_pages)
    letters = sum(ch.isalpha() for ch in text)
    if text and letters < 0.3 * len(text.replace(" ", "").replace("\n", "")):
        return "", {}, "testo del PDF non leggibile (caratteri senza codifica: solo cifre estratte)"
    return text, notes, why


FOOTER = re.compile(r"^\s*(?:\d{1,4}|fonte:.*|.*burc\.regione\.calabria\.it.*)\s*$", re.I)


def note_zone(chars, main):
    """(top of the footnotes, tops of the footer lines) on one page. The notes are the
    run of small-type lines at the bottom of the page, above the footer (a page number,
    "fonte: http://burc.regione.calabria.it") which is set in body type."""
    lines = []
    for c in sorted(chars, key=lambda c: c["top"]):
        if lines and c["top"] - lines[-1][0] <= 2:
            lines[-1][1].append(c)
        else:
            lines.append([c["top"], [c]])
    footer, note_top = set(), float("inf")
    for top, cs in reversed(lines):
        cs = [c for c in cs if c["text"].strip()]
        if not cs:
            continue  # a line of blanks
        text = "".join(c["text"] for c in sorted(cs, key=lambda c: c["x0"]))
        big = sum(1 for c in cs if c["size"] >= main - 1.2)
        if FOOTER.match(text) and (big * 2 >= len(cs) or not note_top < float("inf")):
            if note_top == float("inf"):
                footer.update(round(c["top"]) for c in cs)
                continue
        if big * 2 >= len(cs):
            break
        note_top = top
    return note_top, footer


def footnotes(chars):
    """Group footnote chars into notes: a note starts at a run of mark-size digits."""
    if not chars:
        return {}
    lines = {}
    for c in sorted(chars, key=lambda c: (round(c["top"]), c["x0"])):
        lines.setdefault(round(c["top"] / 2), []).append(c)
    out, cur = {}, None
    text_size = max((c["size"] for c in chars), default=8)
    for _, cs in sorted(lines.items()):
        cs.sort(key=lambda c: c["x0"])
        i = 0
        while i < len(cs):
            c = cs[i]
            if c["text"].isdigit() and c["size"] < text_size - 1:
                j = i
                while j < len(cs) and cs[j]["text"].isdigit() and cs[j]["size"] < text_size - 1:
                    j += 1
                cur = "".join(x["text"] for x in cs[i:j])
                out[cur] = ""
                i = j
                continue
            if cur is not None:
                prev = cs[i - 1] if i else None
                gap = c["x0"] - prev["x1"] if prev is not None else 0
                if i == 0 and out[cur]:
                    out[cur] += " "
                elif prev is not None and gap > c["size"] * 0.2 and not out[cur].endswith(" "):
                    out[cur] += " "
                out[cur] += c["text"]
            i += 1
    return {k: sc.clean_space(v) for k, v in out.items()}


HEADER = re.compile(r"Legge\s+regionale\s+(\d{1,2}\s*[°º]?\s+\w+\s+\d{4})\s*,\s*n\.\s*(\d+)", re.I)
# "[Art. 12": a repealed article is printed whole between square brackets
# "Art. 3", "Articolo 3 bis", "[Art. 12" (repealed, in brackets), "Art. 1 – Oggetto", "Art. 1 (Oggetto)"
ART = re.compile(r"^(\[?)\s*(Art(?:icolo|\.)\s*(\d+)(?:\s*[-\s]?\s*(%s))?|Art(?:icolo|\.)\s*unico)\s*\.?"
                 r"(?:\s*[-–—]\s*(?P<h1>\S.*?)|\s*\((?P<h2>[^()]+)\))?\s*$" % sc.LATIN, re.I)
MARKS = re.compile(MARK + r"(\d)")


def marks_out(s):
    """Remove footnote marks, return (clean text, [note numbers])."""
    nums = []

    def rep(m):
        nums.append(m.group(0).replace(MARK, ""))
        return ""
    t = re.sub(f"(?:{MARK}\\d)+", rep, s)
    return t, nums


# "(Legge abrogata dall'art. 83, comma 1, lettera a), l.r. 24 maggio 2023, n. 22)": to the bracket at the end of a line, or to the full stop of a
# note that no bracket closes
_REPEALED = re.compile(r"\(\s*Legge\s+abrogata.*?(?:\)\.?|(?<=\d)\.)\s*(?:\n|$)", re.I | re.S)


def repeal_note(head: str) -> str:
    """The note on the repeal of the law, from the lines that stand before its articles; "" for none. A note in small type has only digits that look
    like footnote marks: they are its own (l.r. 17/1990, 33/2004)."""
    for text in (marks_out(head)[0], head.replace(MARK, "")):
        m = _REPEALED.search(sc.clean_space(text))
        if m and re.search(r"\d", m[0]):
            return re.sub(r"\)\.?$", "", m[0].strip()).strip("( ")
    return ""


def generic_marks(s):
    """"\ue0001\ue0002" (a mark on each digit) -> "\ue00012\ue001" (southcommon.pull_marks)."""
    return re.sub(f"((?:{MARK}\\d)+)", lambda m: "\ue000" + m.group(0).replace(MARK, "") + "\ue001", s)


# regulations also write "Articolo 1. Oggetto" (heading after a full stop)
ART_DOTTED = re.compile(r"^(\[?)\s*(Art(?:icolo|\.)\s*(\d+)(?:\s*[-\s]?\s*(%s))?)\s*\.\s+"
                        r"(?P<h1>[A-ZÀ-Ù][^.]{0,120}?)\s*\.?\s*$" % sc.LATIN)


# the enacting formula that ends the header of an act
ENACTING = re.compile(r"(?i)(?:il\s+seguente\s+regolamento|la\s+seguente\s+legge)\s*[:.]?\s*$")
# a BURC running header or a signature that closes the act
BURC_LINE = re.compile(r"(?i)supplemento\s+straordinario|B\.\s*U\.\s+della\s+Regione|^\s*Burc\s+n\.|"
                       r"bollettino\s+ufficiale\s+della\s+regione|^\s*\d{1,6}\s*$")
SIGN_OFF = re.compile(r"(?i)^\s*(?:il\s+presente\s+regolamento\s+(?:sar|è)|è\s+fatto\s+obbligo|catanzaro,|"
                      r"data\s+a\s+catanzaro|il\s+presidente\b)")


def one_block(head):
    """An act written in one block, with no "Art. N" headings: the lines after the
    enacting formula ("emana il seguente regolamento:"), up to the signatures.
    Returns those lines, or [] when there is no formula or no text after it."""
    idx = [i for i, ln in enumerate(head) if ENACTING.search(marks_out(ln)[0])]
    if not idx:
        return []
    out = []
    for ln in head[idx[-1] + 1:]:
        plain = marks_out(ln)[0]
        if BURC_LINE.search(plain):
            continue
        if SIGN_OFF.match(plain) or re.match(r"\s*R E G I O N E\b", plain):  # signatures, or the BURC notices after the act
            break
        out.append(ln)
    return out if sum(len(marks_out(x)[0].strip()) for x in out) > 80 else []


def parse_body(text, notes, dotted=False, whole=False):
    # "ARTICOLO" with its number on the line below
    text = re.sub(r"(?m)^(\s*(?:ARTICOLO|Articolo|Art\.))[ \t]*\n[ \t]*(\d{1,3}(?:[ \t]*(?:%s))?)[ \t]*$" % sc.LATIN,
                  r"\1 \2", text)
    lines = [ln.rstrip() for ln in text.split("\n")]
    # drop page numbers (a line with only a number) — marks were flagged apart
    lines = [ln for ln in lines if not re.fullmatch(r"\s*\d{1,3}\s*", ln)]
    lay = sc.Layout()
    for ln in lines:
        clean, ms = marks_out(ln)
        m = ART.match(clean.strip()) or (dotted and ART_DOTTED.match(clean.strip()))
        if m:
            lay.article({"n": m.group(2).strip(), "lines": [], "marks": ms,
                         "h": (m.group("h1") or m.groupdict().get("h2") or "").strip(), "bracket": bool(m.group(1)), "line": ln},
                        key="lines")
            continue
        lay.line(ln, clean.strip(), key="lines")
    lay.own("lines", lambda ln: marks_out(ln)[0].strip())
    head, arts = lay.head, lay.arts
    if not arts and whole:
        # no "Art. N" headings: the text is one pseudo-article with no number (as tools/regions/lazio.py)
        body = one_block(head)
        if body:
            arts = [{"n": "", "lines": body, "marks": [], "h": "", "bracket": False, "block": True}]
    out = []
    for a in arts:
        # a heading in round brackets right after "Art. N"
        ls = a["lines"]
        k = 0
        if ls:
            first, fm = marks_out(ls[0])
            if first.strip().startswith("(") and not a["h"]:
                h = first.strip()
                k = 1
                while not h.rstrip().endswith(")") and k < len(ls) and k < 6:
                    nxt, nm = marks_out(ls[k])
                    h += " " + nxt.strip()
                    fm += nm
                    k += 1
                a["h"] = h.strip()[1:-1].strip() if h.strip().endswith(")") else h.strip()
                a["marks"] += fm
        paras = [sc.clean_space(generic_marks(p)) for p in rejoin(ls[k:])]
        label = sc.label_of_num(a["n"]) or "unico"
        eid = "art" if a.get("block") else "art_" + re.sub(r"\W+", "-", label).strip("-")
        commi = sc.notes_from_marks(sc.split_commi(paras, eid), notes)
        body = "\n".join(c["t"] for c in commi).strip()
        if a["bracket"] and body.rstrip(" .;").endswith("]"):
            for c in commi:
                c["x"] = True
        x = (not commi and sc.is_repeal_text(a["h"])) or (bool(commi) and all(c.get("x") for c in commi)) \
            or sc.is_repeal_text(body)
        art_notes = [notes[m] for m in a["marks"] if m in notes]
        if x and not any(re.search(r"abrogat|soppress", t, re.I) for t in art_notes):
            art_notes += [t for c in commi for t in c.get("notes", []) if re.search(r"abrogat|soppress", t, re.I)][:1]
            if not art_notes and not commi and a["h"]:
                art_notes.append(a["h"])
        art = sc.article(eid, re.sub(r"\s+", " ", a["n"]), a["h"], commi, x=x, notes=art_notes)
        out.append(art)
    gone = sc.gone_entries([{"after": b["after"], "lines": [generic_marks(x) for x in b["lines"]]}
                            for b in lay.blocks], out, notes)
    return head, out, gone


def rejoin(lines):
    """PDF lines into paragraphs: a comma head, a point ("a)", "1)") or a line after
    one ending a sentence starts a new paragraph."""
    paras = []
    for ln in lines:
        s, _ = marks_out(ln)
        s = s.strip()
        if not s:
            continue
        starts = bool(sc.COMMA_HEAD.match(s) or re.match(r"^[a-z]{1,2}(?:\.\d+)?\)\s", s)
                      or re.match(r"^\d+\)\s", s) or re.match(r"^[-–•]\s", s))
        if not paras or starts:
            paras.append(ln.strip())
        else:
            prev = paras[-1]
            if prev.endswith("-") and not prev.endswith(" -") and re.match(r"[a-zà-ù]", s):
                paras[-1] = prev + ln.strip()  # "storico-\nculturali": the hyphen is the author's
            else:
                paras[-1] = prev + " " + ln.strip()
    return paras


def parse(args):
    laws = read_lists()
    recs, problems = [], []
    seen = {}
    for law in laws:
        y, n = year_of(law), law["NUMERO"]
        path = raw("pdf", y, f"{int(n):03d}.pdf")
        status = "repealed" if law["TESTO"].lower().startswith("abrog") else "live"
        date, title, pub, note = law["DATA"], law["TITOLO"].strip(), law.get("DATAPUB", ""), ""
        parts = [{"name": "", "articles": []}]
        coordinated, amend_dates, law_notes = False, [], []
        if not os.path.exists(path):
            problems.append({"law": f"{n}/{y}", "problem": "no PDF"})
        else:
            try:
                text, notes, why = pdf_text_cached(path)
                if why:
                    problems.append({"law": f"{n}/{y}", "problem": why})
                head, arts, gone = parse_body(text, notes, whole=True)
                if len(arts) == 1 and arts[0]["e"] == "art":
                    problems.append({"law": f"{n}/{y}", "problem":
                                     "no 'Art. N' headings: the text is one article with no number (n empty, d null)"})
                headtxt, head_marks = marks_out("\n".join(head))
                headtxt = sc.clean_space(headtxt)
                law_notes = [notes[k] for k in dict.fromkeys(head_marks) if k in notes]
                # the heading of the law itself, not a law its title names ("Modifica alla legge regionale ...")
                m = next((h for h in HEADER.finditer(headtxt) if h.group(2).lstrip("0") == n.lstrip("0")), None)
                if m:
                    d = sc.it_date(m.group(1))
                    if d and d != date:
                        date, why = sc.pick_date(REGION, n, date, d)
                        problems.append({"law": f"{n}/{y}", "problem": why})
                coordinated = "coordinato" in headtxt.lower()
                cm = re.search(r"testo\s+coordinato[^)]*\)", headtxt, re.I | re.S)
                amend_dates = [d for d in (sc.it_date(x) for x in re.findall(
                    r"\d{1,2}\s*[°º]?\s+[a-z]+\s+\d{4}", cm.group(0) if cm else "", re.I)) if d]
                note = repeal_note("\n".join(head))
                if not note and status == "repealed":
                    note = next((v for v in notes.values() if re.search(r"abrogat", v, re.I)), "abrogata (lista open data: TESTO=abrogato)")
                parts = [{"name": "", "articles": arts}]
                if gone:
                    parts[0]["gone"] = gone
                if not arts and status == "live":
                    problems.append({"law": f"{n}/{y}", "problem": "no articles found"})
            except Exception as e:
                problems.append({"law": f"{n}/{y}", "problem": f"{type(e).__name__}: {e}"})
        key = (date, n)
        if key in seen:
            problems.append({"law": f"{n}/{y}", "problem": "same date and number twice in the lists"})
        seen[key] = True
        recs.append(sc.law_record(
            REGION, date=date, number=n, title=title, source=pdf_url(n, y), parts=parts,
            status=status, status_note=note, pub=pub,
            version=(max(amend_dates) if amend_dates else "") if coordinated else "",
            extra={"text": "coordinato" if coordinated else "come pubblicato (nessuna modifica indicata)",
                   "legislatura": law["legislatura"], "notes": law_notes,
                   **({"no_article_heads": True} if len(arts) == 1 and arts[0]["e"] == "art" else {})}))
    recs += parse_regolamenti(problems)
    # regulations the region's own banca dati lacks: those the Gazzetta Ufficiale republished
    import gu_regolamenti
    recs += gu_regolamenti.records(REGION, problems, have={r["key"] for r in recs})
    out = sc.write_model(REGION, recs)
    s = sc.summary(recs)
    s["problems"] = problems
    with open(raw("parse-report.json"), "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)
    print(out, json.dumps({k: v for k, v in s.items() if k != "problems"}), len(problems), "problems")


def reg_path(it):
    if it.get("path"):
        return it["path"]
    return raw("regolamenti", "pdf", it["year"], re.sub(r"[^\w.-]+", "_", it["url"].rsplit("/", 1)[-1]))


REG_NAME = re.compile(r"(\d{1,2}\s*[°º]?\s+[a-zà-ù]+\s+\d{4})\s*,?\s*n\.?\s*(\d+)|"
                      r"n\.?\s*(\d+)\s+(?:del|dell[’'])\s*(\d{1,2}\s*[°º]?\s+[a-zà-ù]+\s+\d{4}|\d{1,2}/\d{1,2}/\d{4})", re.I)


def burc_items(problems):
    """The BURC search entries as candidates of parse_regolamenti."""
    p = raw("burc", "entries.json")
    if not os.path.exists(p):
        return []
    out = []
    for e in json.load(open(p, encoding="utf-8")):
        text = e["text"]
        if re.search(r"errata\s+corrige|rettifica", text, re.I):
            continue
        a = e["attachments"][0]
        path = raw("burc", "pdf", f"{a['doc']}_{a['attached']}.pdf")
        number, date = e["atto"], e["date"]
        # the act's own name in the text ("Regolamento Regionale del 19 febbraio 2019, n. 3") wins over
        # the date of the entry, which is sometimes the year of the BURC (19/02/2020 for 3/2019)
        for m in REG_NAME.finditer(text):
            n2, d2 = (m.group(2), m.group(1)) if m.group(1) else (m.group(3), m.group(4))
            d2 = sc.it_date(d2) if "/" not in d2 else "-".join(reversed([x.zfill(2) for x in d2.split("/")]))
            if not number:
                number = n2
            if n2 == number and d2:
                if date and d2 != date:
                    problems.append({"regolamento": f"{number}/{d2[:4]}", "problem":
                                     f"BURC entry dated {date}, its text names {d2}: text kept"})
                date = d2
                break
        if not number or not date:
            problems.append({"regolamento": text[:80], "problem": "BURC entry: no date and number"})
            continue
        coord = bool(re.search(r"testo\s+coordinato", text, re.I))
        when = ""
        if coord:
            ds = [sc.it_date(x) for x in re.findall(r"\d{1,2}\s*[°º]?\s+[a-zà-ù]+\s+\d{4}", text, re.I)]
            ds += ["-".join(reversed([x.zfill(2) for x in re.split(r"[./]", x)]))
                   for x in re.findall(r"\b\d{1,2}[./]\d{1,2}[./]\d{4}\b", text)]
            when = max([d for d in ds if d and d != date] or [""])
        title = re.split(r"\s*Testo\s+coordinato", text, flags=re.I)[0]
        title = re.sub(r"^.*?\bn\.?\s*%s\b\s*(?:del\s+[^A-Z“\"]*\d{4})?\s*[-–—]?\s*" % re.escape(number), "", title,
                       count=1, flags=re.S).strip(" -–“”\"")
        url = f"{BURC}/visualizzatore-ws/download?attachedID={a['attached']}&documentiID={a['doc']}"
        out.append({"date": date, "number": number, "coord": coord, "when": when, "url": url, "path": path,
                    "year": str(e["burc_year"]), "name": text[:300], "title": title, "burc": True,
                    "annexes": len(e["attachments"]) - 1})
    return out


def act_of(date, number):
    """(day, number) of the regolamento that an entry of a list names: the lists give some of them two days."""
    if not date:
        return date, number
    date, number = right_key(sc.law_key(REGION, date, number, "regolamento.regionale")).split(":")[1].split(";")
    return date, number


def parse_regolamenti(problems):
    p = raw("regolamenti", "items.json")
    if not os.path.exists(p):
        return []
    cands = {}
    for i, it in enumerate(json.load(open(p, encoding="utf-8"))):
        m = re.search(r"Regolamento\s+regionale\s+(?:del\s+)?(\d{1,2}\s*[°º]?\s+\w+\s+\d{4})\s*,?\s*n\.?\s*(\d+)",
                      it["name"], re.I)
        if not m:
            problems.append({"regolamento": it["name"], "problem": "no date and number in the list entry"})
            continue
        if re.search(r"errata\s+corrige", it["name"], re.I):
            problems.append({"regolamento": it["name"], "problem": "errata corrige: not an act of its own, left out"})
            continue
        key = act_of(sc.it_date(m.group(1)), m.group(2))
        coord = bool(re.search(r"testo\s+coordinato", it["name"], re.I))
        # the latest coordinated text first (date of its BURC in the list entry), the text as published last
        dates = [sc.it_date(d) for d in re.findall(r"\d{1,2}\s+[A-Za-z]+\s+\d{4}", it["name"][m.end():])]
        when = max([d for d in dates if d] or [""])
        cands.setdefault(key, []).append((not coord, when, i, it, coord))
    for i, it in enumerate(burc_items(problems)):
        key = act_of(it["date"], it["number"])
        cands.setdefault(key, []).append((not it["coord"], it["when"], 100000 + i, it, it["coord"]))
    recs = []
    for (date, n), cs in sorted(cands.items()):
        cs.sort(key=lambda c: (c[0], c[1] == "", [-ord(ch) for ch in c[1]], -c[2]))  # coordinated, newest first
        picked = None
        tried = []
        for *_, it, coord in cs:
            path = reg_path(it)
            res = {"it": it, "coord": coord, "arts": [], "gone": [], "why": "", "err": "", "chars": 0}
            if not os.path.exists(path):
                res["err"] = "no PDF"
            else:
                try:
                    text, notes, why = pdf_text_cached(path)
                    res["why"] = why
                    res["chars"] = len(re.sub(r"(?m)^.*(?:Supplemento straordinario|B\.\s*U\.|^Burc n\.).*$", "", text).strip())
                    _, res["arts"], res["gone"] = parse_body(text, notes, dotted=True)
                    if not res["arts"]:  # a page of the BURC set in columns: the order of the text stream reads better
                        _, res["arts"], res["gone"] = parse_body(stream_text(path), {}, dotted=True)
                except Exception as e:
                    res["err"] = f"{type(e).__name__}: {e}"
            tried.append(res)
            if res["arts"]:
                picked = res
                break
        if picked is None:
            for res in tried:  # no candidate with "Art. N" headings: an act in one block
                if res["err"]:
                    continue
                text, notes, _ = pdf_text_cached(reg_path(res["it"]))
                _, res["arts"], res["gone"] = parse_body(text, notes, dotted=True, whole=True)
                if res["arts"]:
                    picked = res
                    problems.append({"regolamento": f"{n}/{date[:4]}", "problem":
                                     "no 'Art. N' headings: the text is one article with no number (n empty, d null)"})
                    break
        if picked is None:
            picked = tried[0]
            if picked["err"]:
                problems.append({"regolamento": f"{n}/{date[:4]}", "problem": picked["err"]})
            elif max(r["chars"] for r in tried) < 1500:
                problems.append({"regolamento": f"{n}/{date[:4]}", "problem":
                                 "no articles found: the PDF pages are scanned images (no text layer, no OCR here)"})
            else:
                problems.append({"regolamento": f"{n}/{date[:4]}", "problem":
                                 "no articles found: a text in one block without 'Art. N' headings, "
                                 "or a BURC issue whose pages beyond the index are scanned images"})
        elif picked["why"]:
            problems.append({"regolamento": f"{n}/{date[:4]}", "problem": picked["why"]})
        it, coord, arts, gone = picked["it"], picked["coord"], picked["arts"], picked["gone"]
        others = [c[3]["url"] for c in cs if c[3] is not it]
        extra = {"text": "testo coordinato" if coord else "come pubblicato", "list_name": it["name"],
                 "from": "BURC (burc.regione.calabria.it)" if it.get("burc") else "banca dati del Consiglio regionale"}
        if others:
            extra["other_sources"] = others
        if len(arts) == 1 and arts[0]["e"] == "art":
            extra["no_article_heads"] = True
        recs.append(sc.law_record(
            REGION, date=date, number=n, title=it["title"], source=it["url"],
            parts=[dict({"name": "", "articles": arts}, **({"gone": gone} if gone else {}))], status="",
            status_note="stato non indicato dalle fonti (banca dati del Consiglio, aggiornata al BURC n. 24 "
                        "dell'11/2/2019, e BURC dal 2014)",
            kind="regolamento.regionale", extra=extra))
    return recs


def sources(args):
    laws = read_lists()
    info = {
        "gazzetta_ufficiale": "regolamenti che la banca dati regionale non ha, ripresi dalla Gazzetta Ufficiale "
                              "3a Serie Speciale (testo originario): sources/gu-regolamenti-sud.json",
        "region": REGION, "issuer": sc.ISSUER[REGION], "site": SITE, "license": LICENSE,
        "attribution": "Fonte: Consiglio regionale della Calabria, Open Data, licenza CC BY 4.0",
        "catalog": {"url": CATALOG, **sc.file_digest(raw("catalog.rdf"))},
        "bulk": {f"leg{leg:02d}": {"url": list_url(leg), **sc.file_digest(raw("lists", f"leg{leg:02d}.xml"))}
                 for leg in LEGISLATURES},
        "laws": len(laws),
        "per_law": {"pdf": f"{SITE}/bdf/api/BDF?numero=<n>&anno=<yyyy>"},
        "regolamenti": {"page": REG_PAGE, "how": "POST anno=<yyyy>, then each PDF",
                        "note": "banca dati aggiornata al BURC n. 24 dell'11/2/2019"},
        "burc": {"site": BURC, "search": BURC + "/ricerca.jsp?q=<base64 di anno=<aaaa>###...###idSezione=<REGOLAMENTI>>",
                 "pdf": BURC + "/visualizzatore-ws/download?attachedID=<a>&documentiID=<d>",
                 "years": f"{BURC_YEARS[0]}-{BURC_YEARS[-1]} (il portale risponde dal 2014)",
                 "use": "regolamenti dopo il febbraio 2019 e testi coordinati più recenti; solo il primo allegato "
                        "(il testo dell'atto), non gli allegati tecnici"},
        "text": "testo coordinato (PDF); 'version' is the date of the last amending law the text names "
                "(\"Testo coordinato con le modifiche ... di cui alle seguenti leggi regionali: ...\"), "
                "empty for a text that names none",
    }
    print(sc.write_sources(REGION, info))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fetch")
    p.add_argument("--refresh-list", action="store_true")
    sub.add_parser("fetch-burc")
    sub.add_parser("parse")
    sub.add_parser("sources")
    args = ap.parse_args()
    return {"fetch": fetch, "fetch-burc": lambda a: fetch_burc(sc.Fetcher(REGION)),
            "parse": parse, "sources": sources}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
