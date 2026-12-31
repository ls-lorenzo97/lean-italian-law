"""Emilia-Romagna: every regional law from Demetra, the Legislative Assembly's database.

  python3 -I tools/regions/emilia_romagna.py fetch [--years 1971-2026]
  python3 -I tools/regions/emilia_romagna.py parse

fetch asks Demetra for each law by year and number ("articolo?urn=er:assemblealegislativa:
legge:1980;1"), one request at a time with a pause, until MISSES numbers in a row are missing,
and keeps each page gzipped under data/raw/regions/emilia-romagna/ (not committed); it resumes
where it stopped. A page holds the text in force (testo coordinato); for a law repealed in full,
only its heading and the source's words "(Legge abrogata da ...)". parse writes the common
regional format (docs/regions.md) to data/model/regions/emilia-romagna.jsonl.gz.

The Assembly also offers zips per legislature ("Scarica i dati"), but they hold 357 laws in
Akoma Ntoso and 118 in PDF out of about 2,800, so the pages are the complete source.

Source: Demetra, Assemblea legislativa della Regione Emilia-Romagna
(https://demetra.regione.emilia-romagna.it/al/). The texts on the site have no legal value;
the official publication is the Bollettino Ufficiale (BURERT).
"""
import argparse
import datetime as dt
import gzip
import json
import os
import re
import sys
import time
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

REGION = "emilia.romagna"
SLUG = "emilia-romagna"
SITE = "https://demetra.regione.emilia-romagna.it/al/"
PAGE = SITE + "articolo?urn=er:assemblealegislativa:legge:{y};{n}"
RAW = os.path.join(common.RAW, SLUG)
MISSES = 8      # numbers in a row not found before a year is done
PAUSE = 1.0     # seconds between requests
NOT_FOUND = "Documento non trovato"


def raw_path(y: int, n: int) -> str:
    return os.path.join(RAW, str(y), f"{n}.html.gz")


def fetch_one(y: int, n: int) -> str:
    """'law', 'missing' or 'error'; keeps the page."""
    p = raw_path(y, n)
    if os.path.exists(p):
        return "missing" if NOT_FOUND in common.read_gz(p) else "law"
    for i in range(4):
        try:
            body = common.get(PAGE.format(y=y, n=n))
            break
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            common.log("retry", y, n, repr(e)[:120])
            time.sleep(15 * (i + 1))
    else:
        return "error"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        f.write(body)
    os.replace(tmp, p)
    time.sleep(PAUSE)
    return "missing" if NOT_FOUND in body else "law"


def fetch(years) -> None:
    for y in years:
        n, miss, found = 0, 0, 0
        while miss < MISSES:
            n += 1
            r = fetch_one(y, n)
            if r == "law":
                miss, found = 0, found + 1
            else:
                miss += 1
                if r == "error":
                    common.log("gave up on", y, n)
        common.log(y, found, "laws")


# --- parse ---------------------------------------------------------------------------------------

_HEAD = re.compile(r"(\d{1,2})[°º]?\s+([a-zA-Z]+)\s+(\d{4})\s*,?\s*n\.?\s*(\d+)")
_ART_ANCHOR = re.compile(r"^art[^-]*$")
_COMMA_ANCHOR = re.compile(r"^art[^-]*-com[^-]*$")
_STUB = re.compile(r"^\(?\s*(?:comma\s+|articolo\s+)?abrogat[oa]\b[\s.;)]*$", re.I)
_LAW_GONE = re.compile(r"\(?\s*Legge\b.*\b(?i:abrogat)")
_REPEAL = re.compile(r"^\(?\s*(?:Legge|Articolo|articolo|Comma|comma)?\s*abrogat[oa]\b", re.I)
STRUCTURE = {"titolo", "titolo_rubrica", "capo", "capo_rubrica", "sezione", "sezione_rubrica", "parte",
             "parte_rubrica", "libro", "libro_rubrica"}


def _skip(n) -> bool:
    """Notes of the editor and pictures are not text of the law."""
    return (n.tag in ("img", "script", "style") or n.has("ndr") or n.has("ndr_nota")
            or (n.tag == "span" and n.has("Comma")))


def _link(n):
    return n.attrs.get("href") or None


def _notes(node) -> list:
    return [common.plain(p) for p in node.walk() if p.tag == "p" and p.has("ndr_mod")]


def _law_note(lines: list) -> tuple[str, range]:
    """The note on the repeal of the whole law, and the lines it takes. The page breaks one note over several lines: "(Legge già
    modificata da L.R. 30 gennaio 1995 n. 6," and "infine abrogata da art. 52 L.R. 24 marzo 2000 n. 20)"."""
    found, i = ("", range(0)), 0
    while i < len(lines):
        j = i + 1
        if re.search(r"\babrogat", lines[i], re.I) and not re.search(r"\bn\.\s*\d", lines[i]):
            j = min(j + 1, len(lines))  # "Legge abrogata da:", with the repealer below: "art. 79 L.R. 21 dicembre 2017, n. 24"
        for k in range(i + 1, len(lines) + 1):  # up to the end of its bracket, which holds no text of the law
            if sum(t.count("(") - t.count(")") for t in lines[i:k]) <= 0:
                j = max(j, k)
                break
            if k < len(lines) and lines[k].startswith('"'):
                break
        note = " ".join(t for t in lines[i:j] if t)
        if _LAW_GONE.match(note):
            return note, range(i, j)
        if re.search(r"\babrog(?:at|a\b)", note, re.I) and not found[0]:
            found = note, range(i, j)
        i = j
    return found


def _content_kids(doc):
    """The flat run of anchors and blocks of div#doc_tes_contenuto (wrappers without class opened)."""
    for k in doc.kids:
        if not isinstance(k, str) and k.tag == "div" and not k.cls() and not k.attrs.get("id"):
            yield from _content_kids(k)
        else:
            yield k


def parse_page(body: str, y: int, n: int) -> dict | None:
    if NOT_FOUND in body:
        return None
    root = common.tree(body)
    h4 = root.find(lambda x: x.tag == "h4" and x.has("intestazione"))
    if h4 is None:
        return None
    head = common.plain(h4)
    m = _HEAD.search(head)
    date = common.date_it(m.group(1), m.group(2), m.group(3)) if m else None
    num = m.group(4) if m else str(n)
    tdoc = root.find(lambda x: x.tag == "div" and x.has("titoloDoc"))
    title = common.text_of(tdoc.kids, skip=_skip)[0] if tdoc else ""
    head_notes = _notes(tdoc) if tdoc else []
    whole = root.find(lambda x: x.attrs.get("id") == "NIR_tes_tipo")
    repealed = any(_LAW_GONE.match(t) for t in head_notes) or bool(whole is not None and whole.has("NIR_Abrogato"))
    rep, used = _law_note(head_notes) if repealed else ("", range(0))
    act = {"key": f"legge.regionale.{REGION}:{date};{num}" if date else None,
           "issuer": f"regione.{REGION}", "kind": "legge.regionale", "date": date, "number": num,
           "title": title, "heading": head, "pub": None, "version": None,
           "status": "repealed" if repealed else "live", "status_note": rep,
           "amended_by": [t for i, t in enumerate(head_notes) if i not in used],
           "source": PAGE.format(y=y, n=n), "parts": [{"name": "", "articles": []}]}
    doc = root.find(lambda x: x.attrs.get("id") == "doc_tes_contenuto")
    if doc is None:
        return act
    arts = act["parts"][0]["articles"]
    art, comma = None, None

    def close():
        nonlocal comma
        if comma is not None:
            t, r = common.text_of(comma.pop("_nodes"), skip=_skip, link=_link)
            comma["t"], comma["r"] = t, r
            if _STUB.match(t) or (not t and any(_REPEAL.match(x) for x in comma.get("notes", []))):
                comma["x"] = True  # Demetra keeps a repealed comma as the word "abrogato."
            if t or comma["n"] or comma.get("notes"):
                art["c"].append(comma)
            comma = None

    for k in _content_kids(doc):
        if isinstance(k, str):
            if comma is not None:
                comma["_nodes"].append(k)
            continue
        name = k.attrs.get("name", "") if k.tag == "a" else ""
        if name and _ART_ANCHOR.match(name) and k.has("scroll_position"):
            close()
            art = {"e": name, "n": "", "d": None, "h": "", "c": []}
            arts.append(art)
        elif name and _COMMA_ANCHOR.match(name) and art is not None:
            close()
            comma = {"n": "", "e": name, "_nodes": []}
        elif k.tag == "div" and k.has("articolo") and art is not None:
            n = common.text_of([k], skip=_skip)[0]
            if art["n"] and n != art["n"]:
                # "Art. 10 ter" after article 10, without an anchor of its own (an article a later law inserted)
                close()
                art = {"e": "art" + re.sub(r"[^0-9a-z]", "", re.sub(r"^\s*art(?:icolo)?\.?", "", n.lower())),
                       "n": "", "d": None, "h": "", "c": []}
                arts.append(art)
            art["n"] = n
            art["d"] = common.desig(art["n"])
            notes = _notes(k)
            if notes:
                art["notes"] = notes
        elif k.tag == "div" and k.has("articolo_rubrica") and art is not None:
            art["h"] = common.text_of([k], skip=_skip)[0]
        elif k.tag == "div" and STRUCTURE & set(k.cls().split()):
            close()
        elif art is not None:
            sp = k.find(lambda x: x.tag == "span" and x.has("Comma")) if k.tag == "div" else None
            if sp is not None and comma is not None and comma["n"] and common.plain(sp) != comma["n"]:
                # "1 bis." after comma 1, without an anchor of its own (a comma a later law inserted)
                close()
                comma = {"n": "", "e": art["e"] + "-com" + re.sub(r"[\s.]", "", common.plain(sp)), "_nodes": []}
            if comma is None:  # text of an article without numbered commi
                comma = {"n": "", "e": art["e"] + "-com" + re.sub(r"[\s.]", "", common.plain(sp)) if sp is not None else "",
                         "_nodes": []}
            comma["_nodes"].append(k)
            if k.tag == "div" and not comma["n"]:
                sp = k.find(lambda x: x.tag == "span" and x.has("Comma"))
                if sp is not None:
                    comma["n"] = common.plain(sp)
            for p in k.walk():
                if p.tag == "p" and p.has("ndr_mod"):
                    comma.setdefault("notes", []).append(common.plain(p))
    close()
    for a in arts:
        if (a["c"] and all(c.get("x") for c in a["c"])) or (
                not any(c["t"] for c in a["c"]) and any(_REPEAL.match(x) for x in a.get("notes", []))):
            a["x"] = True  # every comma "abrogato.", under the note "(abrogato da art. 21 L.R. ...)"
            a["note"] = " ".join(a.get("notes", []))
    return act


def parse() -> None:
    out, years = [], sorted((d for d in os.listdir(RAW) if d.isdigit()), key=int)
    for y in years:
        files = sorted((f for f in os.listdir(os.path.join(RAW, y)) if f.endswith(".html.gz")),
                       key=lambda s: int(s.split(".")[0]))
        for f in files:
            a = parse_page(common.read_gz(os.path.join(RAW, y, f)), int(y), int(f.split(".")[0]))
            if a:
                out.append(a)
    common.write_model(SLUG, out)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["fetch", "parse"])
    p.add_argument("--years", default=f"1971-{dt.date.today().year}")
    a = p.parse_args()
    if a.step == "fetch":
        y0, y1 = map(int, a.years.split("-"))
        fetch(range(y0, y1 + 1))
    else:
        parse()


if __name__ == "__main__":
    main()
