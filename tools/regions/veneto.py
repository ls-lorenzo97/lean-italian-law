"""Veneto: fetch the regional laws and regulations published in the BUR and convert them.

  python3 -I tools/regions/veneto.py fetch
  python3 -I tools/regions/veneto.py convert   # -> data/model/regions/veneto.jsonl.gz

The coordinated texts are on the Consiglio regionale's site
(www.consiglioveneto.it), whose edge network answers every request from here
with "403 Access Denied": a block, so the fetcher records it and does not
retry. What is reachable is the Bollettino Ufficiale della Regione del Veneto
(https://bur.regione.veneto.it/), which carries the text of each law and
regulation AS PUBLISHED, from 2000 on:

  1. the search results, one year and one act type at a time, 20 per page
     (Pubblica/SommarioRicerca.aspx?index=N&tipo=11|14|16&daData=..&aData=..);
  2. each act's page (Pubblica/DettaglioLegge.aspx?id=.. or
     DettaglioRegolamento.aspx?id=..).

So these texts are the ORIGINAL texts, not the text in force: status and
version stay empty (the BUR does not say whether an act is still in force),
and laws before 2000 are missing.
"""
import argparse
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from desig import comma_place, next_comma  # noqa: E402
from nordovest import (Blocked, Client, Node, act_key, clean, desig_of,  # noqa: E402
                       norm, now, parse_html, read_log, unique_ids, write_json, write_model, MODEL)
from gu_catalog import merge_missing  # noqa: E402

REGION = "veneto"
BUR = "https://bur.regione.veneto.it/BurvServices/Pubblica/"
SEARCH = (BUR + "SommarioRicerca.aspx?index={i}&storico=false&tipo={t}&oggetto=&testo=&ente="
          "&materia=&struttura=&numAtto=&daData=01/01/{y}&aData=31/12/{y}&scaduti=False")
COUNCIL = "https://www.consiglioveneto.it/leggi-regionali"
TYPES = {"11": "legge", "16": "legge.statutaria", "14": "regolamento"}
FIRST, LAST = 1999, 2026
LICENSE = ("Bollettino Ufficiale della Regione del Veneto (https://bur.regione.veneto.it/), "
           "testi come pubblicati nel BUR. Condizioni d'uso: vedi "
           "https://bur.regione.veneto.it/BurvServices/Pubblica/copyright.aspx")
_LINK = re.compile(r'href="(Dettaglio(?:Legge|Regolamento)\.aspx\?id=(\d+))"')


def fetch(args):
    c = Client(REGION)
    probe = {"url": COUNCIL, "at": now()}
    try:
        c.fetch(COUNCIL, attempts=1)
        probe["answer"] = "ok"
    except Blocked as e:
        probe["answer"] = f"blocked: {e}"
    except Exception as e:  # noqa: BLE001
        probe["answer"] = f"error: {e!r}"[:300]
    write_json(c.path("probe.json"), probe)
    print("council probe:", probe["answer"], file=sys.stderr)
    c.fetch(BUR + "copyright.aspx", rel="copyright.html")
    index_path = c.path("index.json")
    if os.path.exists(index_path) and not args.refresh_index:
        with open(index_path, encoding="utf-8") as f:
            acts = json.load(f)
    else:
        acts, seen = [], set()
        for t, kind in TYPES.items():
            for y in range(FIRST, LAST + 1):
                i = 1
                while True:
                    page = c.fetch(SEARCH.format(i=i, t=t, y=y), rel=f"index/{t}_{y}_{i}.html").decode("utf-8", "replace")
                    new = 0
                    for m in _LINK.finditer(page):
                        if m.group(2) in seen:
                            continue
                        seen.add(m.group(2))
                        acts.append({"kind": kind, "year": y, "id": m.group(2), "url": BUR + m.group(1)})
                        new += 1
                    if not new or i > 60:
                        break
                    i += 1
            print(f"{kind}: {sum(a['kind'] == kind for a in acts)}", file=sys.stderr, flush=True)
        write_json(index_path, acts)
    print(f"{len(acts)} acts in the index", file=sys.stderr)
    errors = []
    for k, a in enumerate(acts):
        try:
            c.fetch(a["url"], rel=f"acts/{a['id']}.html")
        except Blocked as e:
            errors.append({"id": a["id"], "error": str(e), "at": now()})
            if len(errors) > 5:
                break
        except Exception as e:  # noqa: BLE001
            errors.append({"id": a["id"], "error": repr(e)[:200], "at": now()})
        if k % 100 == 0:
            print(f"{k}/{len(acts)} requests={c.requests}", file=sys.stderr, flush=True)
    write_json(c.path("errors.json"), errors)
    print(f"done: {len(acts)} acts, {c.requests} requests, {len(errors)} errors", file=sys.stderr)


# -------------------------------------------------------------- convert

MONTHS = {m: i + 1 for i, m in enumerate(
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}
_DATE_IT = re.compile(r"(\d{1,2})[°º]?\s+(" + "|".join(MONTHS) + r")\s+(\d{4})", re.I)
_HEAD = re.compile(r"^(LEGGE REGIONALE STATUTARIA|LEGGE STATUTARIA|LEGGE REGIONALE|REGOLAMENTO REGIONALE)\s+n\.\s*(\S+)\s+del\s+(.+)$", re.I)
_ART = re.compile(r"^\s*Art(?:icolo|\.)\s*(\d+(?:[\s\-]*(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|nonies|decies|undecies|duodecies)\b)?(?!\d)|unico\b)\.?", re.I)
_CONTAINER = re.compile(r"^\s*(?i:titolo|capo|sezione|parte|libro)\s+(?:[IVXLCD]+|\d+)(?:[\s\-]*(?i:bis|ter|quater|quinquies|sexies))?\b")
_COMMA = re.compile(r"^\s*(\d+)(?:[\s\-]*(bis|ter|quater|quinquies|sexies|septies|octies|novies|decies))?\s*\.\s")


def it_date(s: str):
    m = _DATE_IT.search(s or "")
    if not m:
        return None
    return f"{int(m.group(3)):04d}-{MONTHS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"


def _text(nodes):
    """(text, refs): <br> and paragraphs break lines, source line breaks are spaces."""
    out, refs = [], []

    def go(n):
        if isinstance(n, str):
            out.append(re.sub(r"[\r\n\t]+", " ", n))
            return
        if n.tag in ("script", "style"):
            return
        if n.tag == "br":
            out.append("\n")
            return
        if n.tag in ("p", "div", "li", "tr") and out and not out[-1].endswith("\n"):
            out.append("\n")
        if n.tag == "td" and out and not out[-1].endswith(("\n", "\t")):
            out.append("\t")
        start = sum(len(x) for x in out)
        for c in n.children:
            go(c)
        if n.tag == "a" and n.attrs.get("href"):
            refs.append([start, sum(len(x) for x in out), n.attrs["href"]])

    for n in nodes:
        go(n)
    return norm("".join(out), refs)


_CENTER = re.compile(r"text-align\s*:\s*center", re.I)
_BOLD = re.compile(r"font-weight\s*:\s*(bold|[6-9]00)", re.I)
_OPEN_Q = ('"', "\u201c", "\u00ab", "\u201e")
_CLOSE_Q = re.compile(r'["\u201d\u00bb]\s*[)\].;,:]*\s*$')
_ANNEX = re.compile(r"^\s*(?:ALLEGAT[OI]\b|Allegat[oi]\s+(?:[A-Z0-9]{1,3}\b|n\.|alla\b|al\b))")
BLOCKS = {"p", "div", "li", "tr", "ol", "ul", "table", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"}


def _label(k: int, kind: str) -> str:
    if kind in ("a", "A"):
        s = ""
        while k > 0:
            k, r = divmod(k - 1, 26)
            s = chr(ord(kind) + r) + s
        return s + ") "
    if kind in ("i", "I"):
        vals = [(10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]
        s = ""
        for v, r in vals:
            while k >= v:
                s, k = s + r, k - v
        return (s if kind == "i" else s.upper()) + ") "
    return f"{k}. "


def _lines(body: Node) -> list:
    """The body as display lines, each {"t", "r", "center", "bold"}.

    The BUR has three layouts: plain text with source line breaks (2004-05),
    numbered lists for the commi (2006-..), and one paragraph per comma (later).
    Line breaks come from <br>, block elements and, only for text sitting
    directly in the body (the oldest layout), source newlines. List items get
    the number the browser would show ("1. ", "a) ")."""
    lines, buf, refs, meta = [], [], [], {}
    pending = [""]  # a list item's number, put before its first text

    def flush():
        nonlocal buf, refs, meta
        t, r = norm("".join(buf), refs)
        if t:
            lines.append({"t": t, "r": r, "center": meta.get("center", False), "bold": meta.get("bold", False)})
        buf, refs, meta = [], [], {}

    def put(text, ctx):
        if text.strip():
            if not meta:
                meta.update(center=ctx["center"], bold=ctx["bold"])
            if pending[0]:
                buf.append(pending[0])
                pending[0] = ""
        buf.append(text)

    def go(n, ctx):
        if isinstance(n, str):
            if ctx["direct"]:
                for i, part in enumerate(re.split(r"\r\n|\r|\n", n)):
                    if i:
                        flush()
                    put(part.replace("\t", " "), ctx)
            else:
                put(re.sub(r"[\r\n\t]+", " ", n), ctx)
            return
        if n.tag in ("script", "style"):
            return
        if n.tag == "br":
            flush()
            return
        style = n.attrs.get("style") or ""
        c = dict(ctx)
        if n is not body:
            c["direct"] = False
        if (n.attrs.get("align") or "").lower() == "center" or _CENTER.search(style):
            c["center"] = True
        elif (n.attrs.get("align") or "").lower() in ("left", "justify") or re.search(r"text-align\s*:\s*(left|justify)", style):
            c["center"] = False
        if n.tag in ("strong", "b") or _BOLD.search(style):
            c["bold"] = True
        if n.tag in BLOCKS and n is not body:
            flush()
        if n.tag in ("ol", "ul"):
            kind = "" if n.tag == "ul" else (n.attrs.get("type") or "1")
            try:
                k = int(n.attrs.get("start") or 1)
            except ValueError:
                k = 1
            for ch in n.children:
                if isinstance(ch, Node) and ch.tag == "li":
                    try:
                        k = int(ch.attrs.get("value") or k)
                    except ValueError:
                        pass
                    flush()
                    pending[0] = _label(k, kind) if kind else ""
                    for x in ch.children:
                        go(x, c)
                    pending[0] = ""
                    flush()
                    k += 1
                elif isinstance(ch, Node):
                    go(ch, c)
            return
        start = sum(len(x) for x in buf)
        for ch in n.children:
            go(ch, c)
        if n.tag == "a" and n.attrs.get("href"):
            refs.append([start, sum(len(x) for x in buf), n.attrs["href"]])
        if n.tag in BLOCKS and n is not body:
            flush()

    go(body, {"direct": True, "center": False, "bold": False})
    flush()
    return lines


_SUFFIX = r"(?:[\s\-]*(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|nonies|decies|undecies|duodecies))?"
_ART_LINE = re.compile(r"^Art(?:icolo|\.)\s*(?:\d+" + _SUFFIX + r"|unico)\s*(?:$|[.\-\u2013\u2014(]\s*\S.*$|[.\-\u2013\u2014]$)", re.I)
_CONTAINER_LINE = re.compile(r"^(TITOLO|CAPO|SEZIONE|PARTE|LIBRO)\s+[IVXLCD\d]+" + _SUFFIX + r"\b")


_ORD = ["", "bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "novies", "decies"]


def _cnum(n: str):
    """(number, 0 or the place of its bis, ter, ..., whether a zero is before the number: "01.")"""
    m = re.match(r"\s*(\d+)[\s\-]*([a-z]*)", n or "", re.I)
    if not m:
        return None
    suf = m.group(2).lower()
    return comma_place(m.group(1), _ORD.index(suf) if suf in _ORD else (0 if suf == "nonies" else 9))


def _next(prev, cur) -> bool:
    """Is comma/article number cur a plausible successor of prev?"""
    if prev is None:
        return cur is not None and cur[0] <= 1
    if cur is not None and prev[2] != cur[2]:
        return next_comma((prev[0], prev[1] + 1, prev[2]), (cur[0], cur[1] + 1, cur[2]))
    return cur is not None and (cur[0] == prev[0] + 1 and cur[1] == 0 or cur[0] == prev[0] and cur[1] > prev[1])


_GLUED = re.compile(r"[^\W\d_](Art\.\s*\d+(?:\s*(?:bis|ter|quater|quinquies))?)\s*$")


def _articles(lines: list):
    """Articles, and annexes printed after them, from the display lines.

    An article heading is a centered or bold line starting "Art. N" / "Articolo N",
    or any line made only of such a heading (and its rubrica after a dash).
    Amending provisions quote whole articles and commi, without markup: a line
    that opens a quotation starts quoted text, and a comma number that goes
    back (or repeats) inside an article starts a quoted sequence; quoted text
    stays in the current comma. An "INDICE" line ends the articles; an
    "ALLEGATO" heading after them starts an annex."""
    arts, annexes, art, comma, quoted, head = [], [], None, None, False, None
    annex, nested, in_index = None, None, False
    last_art, depth, straight, prev_closed = None, 0, False, False

    def is_heading(ln):
        t = ln["t"]
        if t.startswith(_OPEN_Q):
            # a stray quotation mark before the first heading ("“Art. 1 (*)")
            if arts or not (ln["center"] or ln["bold"]) or not _ART.match(t[1:]):
                return None
            t = t[1:]
        am = _ART.match(t)
        if not am:
            return None
        rest = t[am.end():].lstrip()
        if rest and (rest[0] in ",;:" or rest[0].islower()):
            return None  # "Articolo 49, comma 2, legge regionale ...": a citation, not a heading
        styled = ln["center"] or ln["bold"]
        if not (styled or _ART_LINE.match(t)):
            return None
        if quoted or nested is not None:
            # a heading inside quoted text: only one that continues the
            # numbering of this law's articles closes the quotation
            return am if _next(last_art, _cnum(t[t.lower().find("art"):].split(None, 1)[-1])) else None
        return am

    split = []
    for ln in lines:
        # a heading glued to the one before it ("CAPO II...di aspirante guidaArt. 3")
        m = _GLUED.search(ln["t"]) if (ln["center"] or ln["bold"]) else None
        if m and m.start(1) > 0:
            k = m.start(1)
            split.append({**ln, "t": ln["t"][:k].rstrip(), "r": [x for x in ln["r"] if x[1] <= k]})
            split.append({**ln, "t": ln["t"][k:], "r": [[a - k, b - k, h] for a, b, h in ln["r"] if a >= k]})
        else:
            split.append(ln)
    lines = split

    for i, ln in enumerate(lines):
        t, r = ln["t"], ln["r"]
        if annex is not None:
            o = len(annex["t"]) + 1 if annex["t"] else 0
            annex["t"] = (annex["t"] + "\n" + t) if annex["t"] else t
            annex["r"] += [[a + o, b + o, h] for a, b, h in r]
            continue
        if in_index:
            if _ANNEX.match(t):
                annex = {"name": t, "articles": [], "t": "", "r": []}
                annexes.append(annex)
            continue
        if not quoted and arts and t.strip(" :").upper() == "INDICE":
            in_index = True
            continue
        am = is_heading(ln)
        if am:
            if t.startswith(_OPEN_Q):
                t = t[1:]
            num, h = t[:am.end()].strip(), t[am.end():].strip(" .-\u2013\u2014")
            art = {"e": "", "n": num, "d": desig_of(num), "h": h, "c": []}
            arts.append(art)
            last_art = (art["d"][0], art["d"][1], False) if art["d"] else last_art
            comma, quoted, nested, depth, straight = None, False, None, 0, False
            # the rubrica may follow on its own line(s): centered ones, or plain
            # ones when a numbered comma comes right after them
            head = art
            if not h and not (ln["center"] or ln["bold"]):
                k = i + 1
                while k < len(lines) and k <= i + 2 and not _COMMA.match(lines[k]["t"]) and not is_heading(lines[k]):
                    k += 1
                head = {"plain": k - i - 1, "art": art} if (k < len(lines) and k > i + 1 and _COMMA.match(lines[k]["t"])) else None
            continue
        if not quoted and nested is None and ((ln["center"] and _CONTAINER.match(t)) or (_CONTAINER_LINE.match(t) and len(t) < 300)):
            art, comma, head = None, None, "container"
            continue
        if ln["center"] and _ANNEX.match(t) and not quoted and arts and head is None:
            annex = {"name": t, "articles": [], "t": "", "r": []}
            annexes.append(annex)
            art, comma, head = None, None, None
            continue
        if isinstance(head, dict) and "plain" in head:
            if head["plain"] > 0 and not _COMMA.match(t):
                a_ = head["art"]
                a_["h"] = (a_["h"] + " " + t).strip()
                head["plain"] -= 1
                continue
            head = None
        if head is not None and (ln["center"] or ln["bold"]) and not _COMMA.match(t):
            if head == "container":
                continue
            head["h"] = (head["h"] + " " + t).strip() if head["h"] else t
            continue
        if head == "container" and art is None:
            continue
        head = None
        if art is None:
            continue
        cm = None if quoted else _COMMA.match(t)
        if cm:
            cur = _cnum(t[:cm.end()])
            numbered = [c for c in art["c"] if c["n"]]
            outer = _cnum(numbered[-1]["n"]) if numbered else None
            if nested is not None:
                if prev_closed and _next(outer, cur):
                    nested = None  # the quotation just closed: back to the law's own commi
                elif _next(nested, cur) or not _next(outer, cur):
                    nested, cm = cur, None
                else:
                    nested = None
            elif (outer is not None and cur is not None and cur <= outer and not _next(outer, cur)
                  and comma is not None):
                nested, cm = cur, None
        if cm:
            n = t[:cm.end()].strip()
            off = cm.end()
            comma = {"n": n, "e": "", "t": t[off:].strip(), "r": [[a - off, b - off, h] for a, b, h in r if a >= off]}
            art["c"].append(comma)
        elif comma is not None:
            o = len(comma["t"]) + 1
            comma["t"] += "\n" + t
            comma["r"] += [[a + o, b + o, h] for a, b, h in r]
        else:
            comma = {"n": "", "e": "", "t": t, "r": r}
            art["c"].append(comma)
        # quotation state: typographic quotes are counted (“ ” « »), straight
        # ones (") open at the start of a line or after ":" and close at a line end
        opens, closes = t.count("\u201c") + t.count("\u00ab"), t.count("\u201d") + t.count("\u00bb")
        if depth > 0:
            depth = max(0, depth + opens - closes)
        elif straight:
            straight = not _CLOSE_Q.search(t)
        elif opens > closes:
            depth = opens - closes
        elif t.startswith('"') or re.search(r'[:,]\s*"[^"]*$', t):
            straight = not _CLOSE_Q.search(t)
        quoted = depth > 0 or straight
        prev_closed = bool(_CLOSE_Q.search(t))
    return arts, annexes


def _index_annexes(lines: list):
    """Annex text printed inside the index block, after an "ALLEGATO" line."""
    out, annex = [], None
    for ln in lines:
        t, r = ln["t"], ln["r"]
        if annex is None:
            if _ANNEX.match(t):
                annex = {"name": t, "articles": [], "t": "", "r": []}
                out.append(annex)
            continue
        o = len(annex["t"]) + 1 if annex["t"] else 0
        annex["t"] = (annex["t"] + "\n" + t) if annex["t"] else t
        annex["r"] += [[a + o, b + o, h] for a, b, h in r]
    return out


def parse_page(page: str) -> dict:
    root = parse_html(page)
    h2 = root.find(lambda n: n.has("cust-dettaglio-tipo-atto"))  # <h2> for laws, <p> for regulations
    head = clean(h2.text()) if h2 is not None else ""
    m = _HEAD.match(head)
    t3 = root.find(lambda n: n.has("cust-dettaglio-titolo-atto"))
    title = clean(t3.text()) if t3 is not None else ""
    bur = next((clean(n.text()) for n in root.iter() if n.tag == "h3" and clean(n.text()).lower().startswith("bur n")), "")
    notes = [ _text([n])[0] for n in root.iter() if n.tag == "p" and n.has("cust-dettaglio-ndr")]
    annexes = [clean(n.text()) for n in root.iter() if n.tag == "a" and n.has("acrobatfile")
               and (n.attrs.get("href") or "").startswith("Download.aspx")]
    body = root.find(lambda n: n.tag == "p" and n.has("cust-dettaglio-articoli"))
    arts, texts = _articles(_lines(body)) if body is not None else ([], [])
    idx = root.find(lambda n: n.tag == "p" and n.has("cust-dettaglio-indice"))
    if idx is not None and not texts:
        texts = _index_annexes(_lines(idx))
    for i, a in enumerate(arts):
        a["e"] = f"art{i + 1}"
        unique_ids(a)
    return {"head": head, "kind_words": m.group(1) if m else None, "number": m.group(2) if m else None,
            "date": it_date(m.group(3)) if m else None, "title": title, "bur": bur,
            "pub": it_date(bur), "notes": [n for n in notes if n], "articles": arts, "annexes": annexes,
            "annex_texts": texts}


def convert_one(a: dict, page: str | None) -> dict:
    d = parse_page(page) if page else None
    kind = {"legge": "legge.regionale", "legge.statutaria": "legge.statutaria.regionale",
            "regolamento": "regolamento.regionale"}[a["kind"]]
    date = d["date"] if d else None
    number = d["number"] if d else None
    parts = []
    if d:
        parts.append({"name": "", "articles": d["articles"]})
        for t in d["annex_texts"]:
            parts.append(t)
        for name in d["annexes"]:
            if re.match(r"dati[\s_]*informativi", name, re.I):
                d["notes"].append(f"Dati informativi pubblicati solo in PDF ({name})")
                continue
            parts.append({"name": name, "articles": [], "absent": "allegato pubblicato solo in PDF"})
    out = {
        "key": act_key(kind, REGION, date, number) if date and number else None,
        "issuer": f"regione.{REGION}", "kind": kind, "date": date, "number": number,
        "title": d["title"] if d else "", "pub": d["pub"] if d else None,
        "version": None, "status": "",
        "status_note": "testo originale pubblicato nel BUR; la fonte non dice se l'atto è in vigore",
        "text": "original",
        "source": a["url"], "parts": parts,
    }
    if d and d["notes"]:
        out["notes"] = d["notes"]
    if d and d["bur"]:
        out["bur"] = d["bur"]
    if not page:
        out["text_missing"] = "page not downloaded"
    return out


def convert(args):
    c = Client(REGION)
    with open(c.path("index.json"), encoding="utf-8") as f:
        acts = json.load(f)
    out, missing = [], 0
    for a in acts:
        p = c.path(f"acts/{a['id']}.html")
        page = None
        if os.path.exists(p):
            with open(p, encoding="utf-8", errors="replace") as f:
                page = f.read()
        else:
            missing += 1
        out.append(convert_one(a, page))
    out = [a for a in out if a["key"]] + [a for a in out if not a["key"]]
    keyed, gu_added, gu_prov = merge_missing([a for a in out if a["key"]], REGION)
    path = write_model(REGION, keyed, args.out)
    log = read_log(REGION)
    with open(c.path("probe.json"), encoding="utf-8") as f:
        probe = json.load(f)
    files = [{k: e[k] for k in ("url", "at", "bytes", "sha256", "file") if k in e}
             for rel, e in sorted(log.items()) if rel.startswith(("acts/", "index/"))]
    sources = {"region": REGION, "license": LICENSE, "base": BUR,
               "gu_catalogue": {"added": gu_added, "index": gu_prov,
                                "rule": "acts of the GU 3a Serie Speciale with no act of the same kind, year and number here (laws before October 2004); catalogue only"},
               "method": "BUR search by year and type + act page (page by page, 1 request/s); original texts",
               "council": probe, "acts": len(out), "without_key": sum(1 for a in out if not a["key"]),
               "without_text": missing, "converted": now(), "files": files}
    write_json(os.path.join(args.sources, f"{REGION}.json"), sources)
    print(f"wrote {path}: {len(out)} acts, {missing} not downloaded", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--refresh-index", action="store_true")
    cv = sub.add_parser("convert")
    cv.add_argument("--out", default=MODEL)
    cv.add_argument("--sources", default=os.path.join(MODEL, "sources"))
    args = ap.parse_args()
    if args.cmd == "fetch":
        fetch(args)
    else:
        convert(args)


if __name__ == "__main__":
    main()
