"""Toscana: every regional law from the Raccolta Normativa of the Regional Council.

  python3 -I tools/regions/toscana.py fetch
  python3 -I tools/regions/toscana.py parse

fetch takes the Council's open data ("Scarica i dati", CC BY 3.0): one zip of Akoma Ntoso
files per legislature, I to X (1970-2020), with the text of every law, a law repealed in full
keeping only its heading and the note "[Abrogata con ...]". The zips were last rebuilt at the
end of 2021 (their newest note is dated 2021-12-28; the act pages carry notes to 2026), and they
stop at the X legislature. So fetch then asks the act page
("articolo?urndoc=urn:nir:regione.toscana:legge:2021-01-12;3", which needs the exact date) of
every law the zips hold in force, and of every law from 2021 on that a text links to
("/it/legge/regione.toscana/2023-03-16/12/main"), and downloads the Akoma Ntoso file the page
links: the text as the Council keeps it today. Last, each number from 2020 on still unknown is
searched one day at a time between the laws before and after it. One request at a time, with a
pause; it resumes where it stopped. Files go under data/raw/regions/toscana/ (not committed).

parse writes the common regional format (docs/regions.md) to
data/model/regions/toscana.jsonl.gz.
"""
import argparse
import datetime as dt
import glob
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

REGION = "toscana"
SLUG = "toscana"
SITE = "https://raccoltanormativa.consiglio.regione.toscana.it/"
ZIP = SITE + "class/download.php?type=zip&formato=akm&tipo=legge&metaleg={leg}"
PAGE = SITE + "articolo?urndoc=urn:nir:regione.toscana:legge:{date};{n}"
DOC = SITE + "class/download_doc.php?id={id}&ext=akm"
RAW = os.path.join(common.RAW, SLUG)
LEGISLATURES = range(1, 11)
PAUSE = 1.0
NOT_FOUND = "caricamento del documento fallito"
# A file in the zips that is not a law: the Council has no page for it, and its text has gaps
# ("Sostituzione dell' (Iniziative ...)"), so it is a draft. Left out, and counted in the report.
NOT_LAWS = {(2019, 300): "in the X legislature zip only; no page on the site; text with gaps (a draft)"}


def _get(url: str) -> bytes:
    for i in range(4):
        try:
            req = common.urllib.request.Request(url, headers={"User-Agent": common.UA})
            with common.urllib.request.urlopen(req, timeout=120) as f:
                data = f.read()
            time.sleep(PAUSE)
            return data
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            common.log("retry", url, repr(e)[:120])
            time.sleep(15 * (i + 1))
    raise RuntimeError(f"cannot fetch {url}")


def zips() -> list:
    return sorted(glob.glob(os.path.join(RAW, "zip", "legge_leg*_akm.zip")))


def fetch_zips(sources: list) -> None:
    os.makedirs(os.path.join(RAW, "zip"), exist_ok=True)
    for leg in LEGISLATURES:
        p = os.path.join(RAW, "zip", f"legge_leg{leg}_akm.zip")
        if not os.path.exists(p):
            data = _get(ZIP.format(leg=leg))
            with open(p + ".tmp", "wb") as f:
                f.write(data)
            os.replace(p + ".tmp", p)
        sources.append({"url": ZIP.format(leg=leg), "file": os.path.relpath(p, common.ROOT),
                        "bytes": os.path.getsize(p), "sha256": common.sha256(p)})


def known() -> dict:
    """(year, number) -> date of every law in the zips and in the act files fetched."""
    out = {}
    for z in zips():
        with zipfile.ZipFile(z) as zf:
            for name in zf.namelist():
                m = re.search(r'<docDate date="(\d{4}-\d\d-\d\d)"', zf.read(name).decode("utf-8", "replace"))
                k = re.match(r"legge_(\d+)_(\d+)_", name)
                if m and k:
                    out[(int(k.group(1)), int(k.group(2)))] = m.group(1)
    for p in glob.glob(os.path.join(RAW, "acts", "*.json")):
        j = json.load(open(p))
        if j.get("date"):
            out[(j["year"], j["number"])] = j["date"]
    return out


def find_page(n: int, start: dt.date, stop: dt.date):
    """The first day in [start, stop] with a law numbered n, and its page; or (None, None)."""
    d = start
    while d <= stop:
        body = _get(PAGE.format(date=d.isoformat(), n=n)).decode("utf-8", "replace")
        if NOT_FOUND not in body and len(body) > 1000:
            return d, body
        d += dt.timedelta(days=1)
    return None, None


def fetch_act(y: int, n: int, start: dt.date, stop: dt.date, sources: list) -> str | None:
    meta = os.path.join(RAW, "acts", f"{y}_{n}.json")
    searched = []
    if os.path.exists(meta):
        old = json.load(open(meta))
        searched = old["searched"] if old["searched"] and isinstance(old["searched"][0], list) else [old["searched"]]
        if old.get("date") or any(a <= start.isoformat() and stop.isoformat() <= b for a, b in searched):
            return old.get("date")  # found, or this window searched already
    os.makedirs(os.path.dirname(meta), exist_ok=True)
    d, body = find_page(n, start, stop)
    rec = {"year": y, "number": n, "date": d.isoformat() if d else None,
           "searched": searched + [[start.isoformat(), stop.isoformat()]]}
    if d:
        rec["page"] = PAGE.format(date=d.isoformat(), n=n)
        m = re.search(r'download_doc\.php\?id=([0-9a-f-]+)&(?:amp;)?ext=akm', body)
        rec["status_page"] = (re.search(r'id="NIR_tes_tipo" class="([^"]+)"', body) or [None, None])[1]
        if m:
            rec["akn"] = DOC.format(id=m.group(1))
            data = _get(rec["akn"])
            p = os.path.join(RAW, "acts", f"{y}_{n}.xml.gz")
            with gzip.open(p, "wb") as f:
                f.write(data)
            rec["bytes"], rec["sha256"] = len(data), common.hashlib.sha256(data).hexdigest()
        with gzip.open(os.path.join(RAW, "acts", f"{y}_{n}.html.gz"), "wt", encoding="utf-8") as f:
            f.write(body)
    json.dump(rec, open(meta + ".tmp", "w"))
    os.replace(meta + ".tmp", meta)
    common.log(y, n, rec["date"])
    return rec["date"]


LINK = re.compile(r"/it/legge/regione\.toscana/(\d{4}-\d\d-\d\d)/(\d+)\b")
FROZEN = 2021  # the year the zips were last rebuilt


def zip_live() -> dict:
    """(year, number) -> date of every law the zips hold in force (a body not "removed")."""
    out = {}
    for z in zips():
        with zipfile.ZipFile(z) as zf:
            for name in zf.namelist():
                k = re.match(r"legge_(\d+)_(\d+)_", name)
                if not k or (int(k.group(1)), int(k.group(2))) in NOT_LAWS:
                    continue
                x = zf.read(name).decode("utf-8", "replace")
                m = re.search(r'<docDate date="(\d{4}-\d\d-\d\d)"', x)
                if m and not re.search(r'<body[^>]*status="removed"', x):
                    out[(int(k.group(1)), int(k.group(2)))] = m.group(1)
    return out


def links(data: str) -> dict:
    """(year, number) -> date of every regional law a Toscana text links to, from FROZEN on."""
    out = {}
    for m in LINK.finditer(data):
        try:
            dt.date.fromisoformat(m.group(1))
        except ValueError:
            continue  # "2021-16-04": a slip in the link
        if int(m.group(1)[:4]) >= FROZEN:
            out[(int(m.group(1)[:4]), int(m.group(2)))] = m.group(1)
    return out


def fetched(y: int, n: int) -> bool:
    meta = os.path.join(RAW, "acts", f"{y}_{n}.json")
    return os.path.exists(meta) and bool(json.load(open(meta)).get("date"))


def refresh() -> None:
    """Each law the zips hold in force, newest first, then each law from FROZEN on that a text links
    to: its page and its Akoma Ntoso file as the Council keeps them today."""
    todo = dict(zip_live())
    for z in zips():
        with zipfile.ZipFile(z) as zf:
            for name in zf.namelist():
                todo.update({k: v for k, v in links(zf.read(name).decode("utf-8", "replace")).items() if k not in todo})
    for p in glob.glob(os.path.join(RAW, "acts", "*.xml.gz")):
        with gzip.open(p) as f:
            todo.update({k: v for k, v in links(f.read().decode("utf-8", "replace")).items() if k not in todo})
    import heapq
    heap = [(-int(d.replace("-", "")), k, d) for k, d in todo.items() if not fetched(*k) and not _tried(k, d)]
    heapq.heapify(heap)
    done = 0
    while heap:
        _, (y, n), d = heapq.heappop(heap)
        day = dt.date.fromisoformat(d)
        fetch_act(y, n, day, day, [])
        done += 1
        p = os.path.join(RAW, "acts", f"{y}_{n}.xml.gz")
        if os.path.exists(p):
            with gzip.open(p) as f:
                for k, v in links(f.read().decode("utf-8", "replace")).items():
                    if k not in todo:
                        todo[k] = v
                        if not fetched(*k) and not _tried(k, v):
                            heapq.heappush(heap, (-int(v.replace("-", "")), k, v))
    common.log("refresh", done, "pages")


def _tried(k: tuple, d: str) -> bool:
    meta = os.path.join(RAW, "acts", f"{k[0]}_{k[1]}.json")
    if not os.path.exists(meta):
        return False
    s = json.load(open(meta))["searched"]
    s = s if s and isinstance(s[0], list) else [s]
    return any(a <= d <= b for a, b in s)


def fetch_gaps(first_year: int, last_year: int) -> None:
    """Each number from first_year on that is still unknown, searched one day at a time between
    the laws before and after it; past the last number known in a year, until one is not found by
    the end of the year (laws are numbered in order of date)."""
    k = known()
    today = dt.date.today()
    # Before the last year of the zips, a number they lack is not on the site either (2001: 12
    # numbers searched day by day between their neighbours, none found): those years are not searched.
    for y in range(first_year, last_year + 1):
        nums = sorted(n for (yy, n) in k if yy == y and (yy, n) not in NOT_LAWS)
        top = max(nums) if nums else 0
        n = 0
        while True:
            n += 1
            if (y, n) in k or (y, n) in NOT_LAWS:
                continue
            prev = max((k[(y, m)] for m in range(1, n) if (y, m) in k), default=f"{y}-01-01")
            nxt = min((k[(y, m)] for m in range(n + 1, top + 1) if (y, m) in k), default=f"{y}-12-31")
            start = dt.date.fromisoformat(prev)
            stop = min(dt.date.fromisoformat(nxt), today)
            if start > stop:
                break
            d = fetch_act(y, n, start, stop, [])
            if d:
                k[(y, n)] = d
            elif n > top:
                break


# --- parse ---------------------------------------------------------------------------------------

def _strip(el) -> None:
    for e in el.iter():
        if isinstance(e.tag, str) and "}" in e.tag:
            e.tag = e.tag.split("}", 1)[1]


_QUOTE_MARK = re.compile(r"[\u201c\u201d\u00ab\u00bb\"]")


def _stripped(p) -> bool:
    """<p><ref>comma 1 dell'articolo 5 della l.r. 60/1999</ref><quotedText>all'</quotedText><ref><quotedText>
    articolo 3 bis del decreto legislativo n. 165 del 1999</quotedText></ref>...</p>: an amendment whose
    words ("le parole ... sono sostituite dalle seguenti") the file leaves out, and the quotation marks
    with them. Its quoted pieces get their marks back, so that tools/state/refs.py reads them as quoted."""
    if not any(q.tag == "quotedText" for q in p.iter()):
        return False
    if ((p.text or "") + "".join(k.tail or "" for k in p)).strip():
        return False
    return not _QUOTE_MARK.search("".join(p.itertext()))


def _flat(el, out: "common.Text", skip=("noteRef", "authorialNote"), quote=False, inside=False) -> None:
    """quote: wrap each quotedText in quotation marks (a paragraph _stripped of its words); inside: in
    a quotedStructure or quotedText, whose paragraphs are the quoted text itself."""
    if el.tag in skip:
        if el.tail:
            out.add(el.tail)
        return
    block = el.tag in ("p", "content", "list", "alinea", "item", "point", "blockList", "intro", "wrap",
                       "heading", "num", "tr", "td", "th", "table", "quotedStructure")
    if block:
        out.gap()
    if el.tag == "ref" and out.parts and re.match(r"\w", out.parts[-1][-1:]):
        out.add(" ")  # "alla<ref>legge regionale ...</ref>sono": the files leave out the spaces around a link
    if el.tag == "p" and not inside and _stripped(el):
        quote = True
    wrap = quote and el.tag == "quotedText"
    if wrap:
        if out.parts and not out.parts[-1].endswith((" ", "\n")):
            out.add(" ")
        out.add("\u201c")
    start = out.n
    if el.text:
        out.add(el.text)
    for c in el:
        _flat(c, out, skip, quote and not wrap, inside or el.tag in ("quotedStructure", "quotedText"))
    if el.tag == "ref" and el.get("href"):
        out.refs.append([start, out.n, el.get("href")])
    if wrap:
        out.add("\u201d")
    if block:
        out.gap()
    if (el.tag == "ref" or wrap) and el.tail and re.match(r"[\w(]", el.tail) and out.parts and re.match(r"[\w)\u201d]", out.parts[-1][-1:]):
        out.add(" ")
    if el.tail:
        out.add(el.tail)


def text(el) -> tuple:
    out = common.Text()
    if el is not None:
        if el.text:
            out.add(el.text)
        for c in el:
            _flat(c, out)
    return out.done()


CONTAINERS = {"title", "chapter", "section", "part", "book", "subsection", "subtitle", "subchapter"}
# "Abrogato.", "Comma abrogato.", "Soppresso.", "Articoli abrogati.", "Abrogato.(1)" with the mark of a note, "2) Abrogato." in a list
_ABROGATO = re.compile(r"\W*(?:\d+\W+)?(?:(?:comma|articol[oi])\s+)?(?:abrogat|soppress)[oaie]\b[\s.;)]*(?:\(\d+\))?[\s.;)]*", re.I)
# one heading for several articles: "Artt. 05 - 12", "Art. 1 – Art. 6", "Artt. da 15 a 34 :"
_SEVERAL = re.compile(r"^\W*artt?\.\s*(?:da\s+)?(\d+)\s*(?:[-–]|a\b)\s*(?:art\.\s*)?(\d+)\W*$", re.I)


_GONE = re.compile(r"^\W*(?:(?:articol[oi]|capo|titolo|sezione)\b.*)?\babrogat", re.I | re.S)
_ACT_DATE = re.compile(r"(\d{1,2})[°º]?\s+([a-z]+)\s+(\d{4})", re.I)


def says_repealed(t: str) -> bool:
    """Whether the text says only that it is repealed, on each of its lines."""
    return bool(t) and all(_ABROGATO.fullmatch(line) for line in t.split("\n"))


def several_repealed(art: dict) -> list:
    """The entry of "gone" for an article that stands for several repealed ones: the numbers before and after them, the note."""
    m = _SEVERAL.match(art["n"] or art["h"])
    return [[int(m.group(1)) - 1, int(m.group(2)) + 1, art.get("note") or ""]] if m and art.get("x") else []


def mark_repealed(art: dict) -> None:
    """Mark the article art (art["x"], with the note that names the repealing law in art["note"]) when each of its commi
    says "Abrogato.", wherever the note stands, and whether there is one or not; an article without any text, only when its
    note says that it, or its chapter, is repealed."""
    if not all(c.get("x") for c in art["c"]) or not art["c"] and not any(_GONE.match(t) for t in art.get("notes", [])):
        return
    art["x"] = True
    says = [t for x in (art, *art["c"]) for t in x.get("notes", []) if re.search(r"\babrogat", t, re.I)]
    if says:  # repealed comma by comma, it is gone with the last
        art["note"] = max(says, key=lambda t: max((common.date_it(*m) or "" for m in _ACT_DATE.findall(t)), default=""))


def parse_xml(data: bytes, source: str) -> dict | None:
    root = ET.fromstring(data)
    _strip(root)
    pre = root.find(".//preface")
    date = root.find(".//docDate")
    num = root.find(".//docNumber")
    if date is None or num is None:
        return None
    notes = {n.get("id"): text(n)[0] for n in root.iter("note")}
    title_el = root.find(".//docTitle")
    title = text(title_el)[0]

    def note_texts(el):
        return [notes[r.get("href")] for r in (el.iter("noteRef") if el is not None else []) if r.get("href") in notes]

    body = root.find("body")
    repealed = body is not None and body.get("status") == "removed"
    tnotes = note_texts(title_el)
    whole = next((t for t in tnotes if re.search(r"\babrogat", t, re.I) and not re.search(r"parzialmente", t, re.I)), "")
    rep = whole if repealed else ""
    pub = root.find(".//publication")
    concl = root.find("conclusions")
    act = {"key": f"legge.regionale.{REGION}:{date.get('date')};{num.text.strip()}", "issuer": f"regione.{REGION}",
           "kind": "legge.regionale", "date": date.get("date"), "number": num.text.strip(), "title": title,
           "pub": pub.get("date") if pub is not None else None,
           "version": concl.get("period") if concl is not None else None,
           "status": "repealed" if repealed else "live", "status_note": rep,
           "source": source, "parts": [{"name": "", "articles": []}]}
    if whole and not repealed:
        act["_whole"] = whole  # the title's note says repealed, the body is still there: parse() asks the page
    if body is None:
        return act
    arts = act["parts"][0]["articles"]
    # A title, chapter or section repealed in full is kept as a heading with the note
    # "Titolo abrogato con ...", its articles left out: the numbers between the article before it
    # and the article after it were in it (tools/regions/region_index.py marks them repealed).
    seq = []
    for el in body.iter():
        if el.tag == "article":
            seq.append(("art", common.desig(text(el.find("num"))[0])))
        elif el.tag in CONTAINERS and el.find(".//article") is None:
            hn = note_texts(el.find("heading")) + note_texts(el.find("num"))
            rep = [t for t in hn if re.search(r"\babrogat", t, re.I)]
            if rep:
                seq.append(("gone", rep[0]))
    gone = act["parts"][0]["gone"] = []
    for i, (kind, v) in enumerate(seq):
        if kind != "gone":
            continue
        before = next((d for k, d in reversed(seq[:i]) if k == "art" and d), None)
        after = next((d for k, d in seq[i + 1:] if k == "art" and d), None)
        gone.append([before[0] if before else 0, after[0] if after else None, v])
    for a in body.iter("article"):
        n_el, h_el = a.find("num"), a.find("heading")
        label = text(n_el)[0]
        art = {"e": a.get("id") or "", "n": label, "d": common.desig(label), "h": text(h_el)[0], "c": []}
        anotes = note_texts(n_el) + note_texts(h_el)
        if anotes:
            art["notes"] = anotes
        for cl in a:
            if cl.tag in ("num", "heading"):
                continue
            cn = cl.find("num") if cl.tag == "clause" else None
            t, r = text(cl.find("content") if cl.tag == "clause" and cl.find("content") is not None else cl)
            if cl.tag == "clause" and cn is not None and text(cn)[0]:
                t = t  # the number is kept apart
                art["c"].append({"n": text(cn)[0], "e": cl.get("id") or "", "t": t, "r": r, "notes": note_texts(cl)})
            elif art["c"]:  # a clause without number continues the comma before it (lists, tables)
                c = art["c"][-1]
                base = len(c["t"]) + (1 if c["t"] else 0)
                c["t"] = (c["t"] + "\n" + t).strip() if t else c["t"]
                c["r"] += [[s + base, e + base, h] for s, e, h in r]
                c["notes"] += note_texts(cl)
            else:
                art["c"].append({"n": "", "e": cl.get("id") or "", "t": t, "r": r, "notes": note_texts(cl)})
        seen = set()
        for i, c in enumerate(art["c"]):
            if not c["e"] or c["e"] == "cla" or c["e"] in seen:
                c["e"] = f"{art['e'] or 'art'}-c{i + 1}"  # the files repeat id="cla": each comma gets its own
            seen.add(c["e"])
            if says_repealed(c["t"]):
                c["x"] = True
            if not c["notes"]:
                del c["notes"]
        mark_repealed(art)
        arts.append(art)
        gone += several_repealed(art)
    if not gone:
        del act["parts"][0]["gone"]
    return act


def parse() -> None:
    acts = {}
    for z in zips():
        leg = re.search(r"leg(\d+)_", os.path.basename(z)).group(1)
        with zipfile.ZipFile(z) as zf:
            for name in sorted(zf.namelist()):
                k = re.match(r"legge_(\d+)_(\d+)_", name)
                if k and (int(k.group(1)), int(k.group(2))) in NOT_LAWS:
                    continue
                a = parse_xml(zf.read(name), f"{ZIP.format(leg=leg)}#{name}")
                if a:
                    a.pop("_whole", None)
                    acts[a["key"]] = a
    for p in sorted(glob.glob(os.path.join(RAW, "acts", "*.xml.gz"))):
        rec = json.load(open(p[:-len(".xml.gz")] + ".json"))
        with gzip.open(p) as f:
            a = parse_xml(f.read(), rec["page"])
        if a:
            if rec.get("status_page") == "NIR_Abrogato":
                a["status"] = "repealed"
                a["status_note"] = a["status_note"] or a.get("_whole", "")
            elif rec.get("status_page") == "NIR_Storico":
                # the page gives the original text only ("Testo Originale"), not the text in force:
                # a target, not read as a citing law
                a["status"], a["status_note"], a["text"] = "", "Testo Originale (NIR_Storico)", "original"
            a.pop("_whole", None)
            acts[a["key"]] = a
    common.write_model(SLUG, sorted(acts.values(), key=lambda a: (a["date"], int(re.sub(r"\D", "", a["number"]) or 0))))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["fetch", "parse"])
    a = p.parse_args()
    if a.step == "fetch":
        sources = []
        fetch_zips(sources)
        json.dump(sources, open(os.path.join(RAW, "zips.json"), "w"), indent=1)
        refresh()
        fetch_gaps(2020, dt.date.today().year)
    else:
        parse()


if __name__ == "__main__":
    main()
