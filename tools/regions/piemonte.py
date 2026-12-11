"""Piemonte: fetch every regional law and regulation and convert it.

  python3 -I tools/regions/piemonte.py fetch      # resumable, one request per act
  python3 -I tools/regions/piemonte.py convert    # -> data/model/regions/piemonte.jsonl.gz

Source: Arianna, banca dati normativa del Consiglio regionale del Piemonte
(https://arianna.cr.piemonte.it/). The site: "Tranne per i materiali
specificamente ed espressamente indicati come diversamente tutelati, i
contenuti del sito sono soggetti alla licenza Creative Commons Attribuzione -
Non commerciale - Condividi allo stesso modo 3.0 Italia"; "I file forniti in
formato open sono dati grezzi di leggi regionali disponibili per il riutilizzo".

The open-data file listed on dati.gov.it (api.smartdatanet.it, "Arianna -
Leggi regionali storiche e vigenti") closes the connection from here, so the
fetcher reads the site itself:

  1. the chronological index, one page per year and 50 acts per page
     (iterlegfo/elencoLeggi.do?annoLegge=Y&pagina=N, and
      regolafo/elencoRegolamenti.do?anno=Y for the regulations);
  2. each act's page at today's date (iterlegcoordweb/dettaglioLegge.do?
     urnLegge=URN@date), which carries the coordinated text ("Versione
     vigente") or says "Abrogata", with the articles and commi in NIR markup.

Raw files go to data/raw/regions/piemonte/ (index/, acts/) with a log of
every request in requests.jsonl.
"""
import argparse
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nordovest import (Blocked, Client, Node, act_key, clean, desig_of, gone_runs,  # noqa: E402
                       is_stub, norm, now, parse_html, read_log, safe_name, unique_article_ids, unique_ids,
                       write_json, write_model, MODEL)
from gu_catalog import merge_missing  # noqa: E402

REGION = "piemonte"
HOST = "https://arianna.cr.piemonte.it"
LAW_INDEX = HOST + "/iterlegfo/elencoLeggi.do?annoLegge={y}"
REG_INDEX = HOST + "/regolafo/elencoRegolamenti.do?anno={y}"
LICENSE = ("Arianna, banca dati normativa del Consiglio regionale del Piemonte "
           "(https://arianna.cr.piemonte.it/). Licenza dichiarata dal sito: Creative Commons "
           "Attribuzione - Non commerciale - Condividi allo stesso modo 3.0 Italia "
           "(CC BY-NC-SA 3.0 IT), salvo materiali indicati come diversamente tutelati. "
           "I testi ufficiali delle leggi sono reperibili sul BUR.")
FIRST, LAST = 1970, 2026

_LAW_LINK = re.compile(r'href="(https://arianna\.cr\.piemonte\.it/iterlegcoordweb/dettaglioLegge\.do\?urnLegge=([^"&]+?)(?:&amp;|&)tornaIndietro=true)"')
_REG_LINK = re.compile(r'href="(dettaglioRegolamento\.do\?urnRegolamento=([^"&]+?)(?:&amp;|&)tornaIndietro=true)"')
_PAGE = re.compile(r'href="((?:elencoLeggi|elencoRegolamenti)\.do\?[^"]*pagina=(\d+))"')


def index_year(c: Client, kind: str, y: int) -> list:
    """[(urn as linked, detail url)] for one year, every page."""
    if kind == "legge":
        first, link, base = LAW_INDEX.format(y=y), _LAW_LINK, HOST + "/iterlegfo/"
    else:
        first, link, base = REG_INDEX.format(y=y), _REG_LINK, HOST + "/regolafo/"
    seen_pages, todo, acts = set(), [(first, 1)], {}
    while todo:
        url, n = todo.pop(0)
        if n in seen_pages:
            continue
        seen_pages.add(n)
        page = c.fetch(url, rel=f"index/{kind}_{y}_{n}.html").decode("utf-8", "replace")
        new = 0
        for m in link.finditer(page):
            href = html.unescape(m.group(1))
            if not href.startswith("http"):
                href = base + href
            urn = html.unescape(m.group(2))
            if urn not in acts:
                acts[urn] = href
                new += 1
        if not new:  # the "next" arrow links one page past the last
            continue
        for m in _PAGE.finditer(page):
            k = int(m.group(2))
            if k >= 1 and k not in seen_pages:
                todo.append((base + html.unescape(m.group(1)), k))
    return sorted(acts.items())


def fetch(args):
    c = Client(REGION)
    index_path = c.path("index.json")
    if os.path.exists(index_path) and not args.refresh_index:
        with open(index_path, encoding="utf-8") as f:
            acts = json.load(f)
    else:
        acts = []
        for kind in ("legge", "regolamento"):
            for y in range(FIRST, LAST + 1):
                try:
                    for urn, url in index_year(c, kind, y):
                        acts.append({"kind": kind, "year": y, "urn": urn, "url": url})
                except Exception as e:  # noqa: BLE001
                    print("INDEX ERROR", kind, y, repr(e)[:200], file=sys.stderr)
                    raise
            print(f"{kind}: {sum(a['kind'] == kind for a in acts)} acts", file=sys.stderr, flush=True)
        write_json(index_path, acts)
    print(f"{len(acts)} acts in the index", file=sys.stderr)
    errors = []
    for i, a in enumerate(acts):
        try:
            c.fetch(a["url"], rel=f"acts/{safe_name(a['urn'].split('@')[0])}.html")
        except Blocked as e:
            errors.append({"urn": a["urn"], "error": str(e), "at": now()})
            print("BLOCKED", e, file=sys.stderr)
            if len(errors) > 5:
                break
        except Exception as e:  # noqa: BLE001
            errors.append({"urn": a["urn"], "error": repr(e)[:200], "at": now()})
            print("ERROR", a["urn"], repr(e)[:200], file=sys.stderr)
        if i % 100 == 0:
            print(f"{i}/{len(acts)} requests={c.requests}", file=sys.stderr, flush=True)
    write_json(c.path("errors.json"), errors)
    print(f"done: {len(acts)} acts, {c.requests} requests, {len(errors)} errors", file=sys.stderr)


# -------------------------------------------------------------- convert

MONTHS = {m: i + 1 for i, m in enumerate(
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}
_DATE_IT = re.compile(r"(\d{1,2})[°º]?\s+(" + "|".join(MONTHS) + r")\s+(\d{4})", re.I)
_LEAD = re.compile(r"^(Legge regionale|Regolamento regionale|Legge statutaria regionale|Legge regionale statutaria)"
                   r"[^n]*n\.\s*([0-9A-Za-z/.\- ]+?)\s+del\s+(.+?)\s*\(\s*(.*?)\s*\)\s*$", re.I)
_SELECTED = re.compile(r'"nota":"([^"]*)",\s*"urn":"[^"]*",\s*"color":"[^"]*",\s*"selezionato":"true"')
_REPEAL = re.compile(r"\babrogat|\bsoppress", re.I)
_STUB = re.compile(r"^\(\s*\.\.\.\s*\)$|^\(\s*…\s*\)$")
_ART_REPEAL = re.compile(r"^\W*(?:l'|l’)?articol[oi]\b[^.]{0,60}?\b(?:abrogat|soppress)", re.I)


def it_date(s: str):
    m = _DATE_IT.search(s or "")
    if not m:
        return None
    return f"{int(m.group(3)):04d}-{MONTHS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"


_WS = re.compile(r"[\r\n\t]+")


def _flat(n, out, refs, notes):
    if isinstance(n, str):
        out.append(_WS.sub(" ", n))  # source line breaks are only spacing; <br> and blocks break lines
        return
    if n.tag in ("script", "style"):
        return
    if n.tag == "sup":  # note markers: [3]
        for a in n.iter():
            if a.tag == "a" and a.has("rifnota"):
                notes.append((a.attrs.get("href") or "").lstrip("#"))
        return
    if n.tag == "br":
        out.append("\n")
        return
    if n.tag == "a" and n.attrs.get("href") and not n.has("rifnota"):
        start = sum(len(x) for x in out)
        inner = []
        for c in n.children:
            _flat(c, inner, [], notes)
        t = "".join(inner)
        out.append(t)
        refs.append([start, start + len(t), n.attrs["href"]])
        return
    block = n.tag in ("p", "div", "tr", "li", "table") and not n.has("corpo")
    if block and n.tag != "div" or n.has("el") or n.has("mod") or n.has("comma"):
        if out and not out[-1].endswith("\n"):
            out.append("\n")
    if n.tag == "td" and out and not out[-1].endswith(("\n", "\t")):
        out.append("\t")
    for c in n.children:
        _flat(c, out, refs, notes)
    if n.has("num") and out and not out[-1].endswith((" ", "\n")):
        out.append(" ")


def text_refs(nodes):
    out, refs, notes = [], [], []
    for n in nodes:
        _flat(n, out, refs, notes)
    t, r = norm("".join(out), refs)
    return t, r, notes


def _child(n: Node, c: str):
    return next((x for x in n.elems() if x.has(c)), None)


def _anchor_before(n: Node) -> str:
    """The id of the <a id=...> that the site puts just before each block."""
    sib = n.parent.children if n.parent else []
    i = sib.index(n)
    for x in reversed(sib[:i]):
        if isinstance(x, str):
            if x.strip():
                break
            continue
        if x.tag == "a" and x.attrs.get("id"):
            return x.attrs["id"]
        break
    return ""


def parse_comma(cm: Node, notes: dict, art_gone: bool) -> dict:
    num = _child(cm, "num")
    n_txt = clean(num.text()) if num is not None else ""
    body = [x for x in cm.children if not (isinstance(x, Node) and x is num)]
    t, r, nn = text_refs(body)
    c = {"n": n_txt, "e": _anchor_before(cm), "t": t, "r": r}
    words = [notes[k] for k in nn if k in notes]
    if words:
        c["notes"] = words
    # "(...)" marks words taken out; it is a repeal only when a note says so
    if (_STUB.match(t) and (art_gone or any(_REPEAL.search(w) for w in words))) or (
            not _STUB.match(t) and is_stub(t)):
        c["x"] = True
    return c


def parse_article(art: Node, notes: dict) -> dict:
    num = _child(art, "num")
    num_t, _, nnotes = text_refs([num]) if num is not None else ("", [], [])
    rub = _child(art, "rubrica")
    h, _, hnotes = text_refs([rub]) if rub is not None else ("", [], [])
    anotes = [notes[k] for k in nnotes + hnotes if k in notes]
    art_gone = any(_ART_REPEAL.search(w) for w in anotes)
    commi = [parse_comma(cm, notes, art_gone) for cm in art.elems() if cm.has("comma")]
    if not commi:
        rest = [x for x in art.children if not (isinstance(x, Node) and (x is num or x is rub))]
        t, r, _ = text_refs(rest)
        if t:
            commi.append({"n": "", "e": "", "t": t, "r": r})
    a = {"e": _anchor_before(art), "n": num_t, "d": desig_of(num_t), "h": h, "c": commi}
    unique_ids(a)
    if anotes:
        a["notes"] = anotes
    gone = next((w for w in anotes if _REPEAL.search(w)), "")
    if (not commi and _STUB.match(h or "(...)") and gone) or (commi and all(c.get("x") for c in commi)):
        a["x"] = True
        a["note"] = gone or next((w for c in commi for w in c.get("notes", []) if _REPEAL.search(w)), "")
    return a


CONTAINERS = ("titolo", "capo", "sezione", "parte", "libro")


def _blocks(root: Node):
    """The divs of the text in order, without going into an article (parsed on its own) or
    into quoted text ("virgolette": the articles an amending law writes into another law)."""
    stack = [root]
    while stack:
        n = stack.pop()
        if n is not root and n.tag == "div":
            yield n
            if n.has("articolo") or n.has("virgolette"):
                continue
        stack.extend(reversed(n.elems()))


def parse_body(root: Node, notes: dict):
    """Articles in document order and the titles or chapters repealed in full (part["gone"])."""
    arts, seq = [], []
    for n in _blocks(root):
        if n.has("articolo"):
            a = parse_article(n, notes)
            arts.append(a)
            seq.append(("art", a["d"]))
        elif any(n.has(k) for k in CONTAINERS) and n.find(lambda x: x.tag == "div" and x.has("articolo")) is None:
            hn = []
            for k in ("num", "rubrica"):
                el = _child(n, k)
                if el is not None:
                    hn += text_refs([el])[2]
            rep = [notes[k] for k in hn if k in notes and _REPEAL.search(notes[k])]
            if rep:
                seq.append(("gone", rep[0]))
    return arts, gone_runs(seq)


def parse_page(page: str) -> dict:
    root = parse_html(page)
    lead_el = root.find(lambda n: n.tag == "h5" and n.attrs.get("id") == "titoloDoc")
    lead = clean(lead_el.text()) if lead_el is not None else ""
    m = _LEAD.match(lead)
    tit = root.find(lambda n: n.attrs.get("id") == "titoloAtto")
    title, title_notes, bur = "", [], None
    if tit is not None:
        bur_el = _child(tit, "bur")
        bur = clean(bur_el.text()) if bur_el is not None else None
        title, _, tn = text_refs([x for x in tit.children if not (isinstance(x, Node) and x is bur_el)])
        title_notes = tn
    notes = {}
    for sp in root.iter():
        if sp.tag == "span" and (sp.attrs.get("id") or "").startswith("ndr"):
            notes[sp.attrs["id"]] = text_refs([sp])[0]
    arts, gone = [], []
    art_root = root.find(lambda n: n.attrs.get("id") == "articolato")
    if art_root is not None:
        arts, gone = parse_body(art_root, notes)
    annexes = []
    ann_root = root.find(lambda n: n.tag == "div" and n.has("annessi"))
    if ann_root is not None:
        for an in ann_root.elems():
            if not an.has("annesso"):
                continue
            num = _child(an, "num")
            name = clean(num.text()) if num is not None else ""
            inner, igone = parse_body(an, notes)
            part = {"name": name, "e": _anchor_before(an), "articles": inner}
            if igone:
                part["gone"] = igone
            if not inner:
                t, r, _ = text_refs([x for x in an.children if not (isinstance(x, Node) and x is num)])
                part["t"], part["r"] = t, r
            annexes.append(part)
    sel = _SELECTED.findall(page)
    version = None
    if sel:
        dm = re.search(r"dal (\d{2})/(\d{2})/(\d{4})", sel[-1])
        if dm:
            version = f"{dm.group(3)}-{dm.group(2)}-{dm.group(1)}"
    return {"lead": lead, "kind_words": m.group(1) if m else None, "number": clean(m.group(2)) if m else None,
            "date": it_date(m.group(3)) if m else None, "state": m.group(4) if m else None,
            "title": title, "title_notes": [notes.get(k, "") for k in title_notes],
            "bur": bur, "pub": it_date(bur or ""), "version": version,
            "articles": arts, "gone": gone, "annexes": annexes}


_URN = re.compile(r"^urn:nir:regione\.piemonte:([a-z.]+):(\d{4})(?:-(\d{2})-(\d{2}))?;([^@]+)(?:@.*)?$")


_INDEX_ROW = re.compile(r'urn(?:Legge|Regolamento)=(urn:nir:[^@"&]+)[^>]*>.*?</td>\s*<td>(.*?)</td>', re.S)


def index_titles(c: Client) -> dict:
    """Titles from the yearly lists: the act page of a repealed law shows "(...)"
    in place of its title, the list still has it."""
    out = {}
    d = c.path("index")
    for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        with open(os.path.join(d, fn), encoding="utf-8", errors="replace") as f:
            page = f.read()
        for m in _INDEX_ROW.finditer(page):
            t = clean(html.unescape(re.sub(r"<[^>]+>", " ", m.group(2))))
            if t:
                out.setdefault(m.group(1), t)
    return out


def _unquote(t: str) -> str:
    """The source prints many titles inside quotation marks: "Indennità dei consiglieri.".
    Only a lone outer pair is taken off; titles that quote other titles stay as printed."""
    t = t or ""
    m = re.match(r'^\s*["\u201c]([^"\u201c\u201d]*)["\u201d]\s*\.?\s*$', t)
    return m.group(1).strip() if m else t


_WHOLE_REPEAL = re.compile(r"^\W*(?:(?:questo|questa|il|la)\s+)?(?:legge|regolamento)\b[^.]{0,40}?\b(?:è|e')\s+stat[oa]\s+abrogat", re.I)


def convert_one(act: dict, page: str | None, index_title: str = "") -> dict:
    m = _URN.match(act["urn"])
    if not m:
        raise ValueError(f"unexpected URN {act['urn']!r}")
    kind = {"legge": "legge.regionale", "regolamento": "regolamento.regionale"}[m.group(1)]
    number = m.group(5)
    d = parse_page(page) if page else None
    date = (d and d["date"]) or (f"{m.group(2)}-{m.group(3)}-{m.group(4)}" if m.group(3) else None)
    state = (d or {}).get("state") or ""
    status = "repealed" if re.match(r"abrogat", state, re.I) else ("live" if re.match(r"(?:versione\s+)?vigente", state, re.I) else None)
    note = state
    if d and status == "live" and not d["articles"]:
        # repealed in full but still labelled "Vigente", with an empty body and a
        # note such as "Questo regolamento è stato abrogato dalla lettera l) ..."
        whole = next((t for t in d["title_notes"] if _WHOLE_REPEAL.match(t or "")), None)
        if whole:
            status = "repealed"
    if d and status == "repealed":
        note = "; ".join(t for t in d["title_notes"] if t) or state
    parts = []
    if d and (d["articles"] or status != "repealed"):
        parts.append({"name": "", "articles": d["articles"]})
        if d["gone"]:
            parts[0]["gone"] = d["gone"]
    for an in (d["annexes"] if d else []):
        parts.append(an)
    a = {
        "key": act_key(kind, REGION, date, number),
        "issuer": f"regione.{REGION}",
        "kind": kind, "date": date, "number": number,
        "title": _unquote((d["title"] if d and d["title"] not in ("", "(...)") else "") or index_title),
        "pub": d["pub"] if d else None,
        "version": d["version"] if d and status == "live" else None,
        "status": status, "status_note": note,
        "source": act["url"].replace("&tornaIndietro=true", ""),
        "parts": parts,
    }
    unique_article_ids(a["parts"])
    if d and d["title"] in ("", "(...)") and index_title:
        a["title_from"] = "elenco annuale (la pagina dell'atto riporta \"(...)\")"
    if d and status == "repealed" and d["version"]:
        a["repealed_from"] = d["version"]
    if d and d["bur"]:
        a["bur"] = d["bur"]
    if d and any(d["title_notes"]):
        a["notes"] = [t for t in d["title_notes"] if t]
    if not page:
        a["text_missing"] = "page not downloaded"
    return a


def convert(args):
    c = Client(REGION)
    with open(c.path("index.json"), encoding="utf-8") as f:
        acts = json.load(f)
    out_acts, missing = [], 0
    titles = index_titles(c)
    for act in acts:
        p = c.path(f"acts/{safe_name(act['urn'].split('@')[0])}.html")
        page = None
        if os.path.exists(p):
            with open(p, encoding="utf-8", errors="replace") as f:
                page = f.read()
        else:
            missing += 1
        out_acts.append(convert_one(act, page, titles.get(act["urn"].split("@")[0], "")))
    out_acts, gu_added, gu_prov = merge_missing(out_acts, REGION)
    out = write_model(REGION, out_acts, args.out)
    log = read_log(REGION)
    files = [{k: e[k] for k in ("url", "at", "bytes", "sha256", "file") if k in e}
             for rel, e in sorted(log.items()) if rel.startswith(("acts/", "index/"))]
    sources = {"region": REGION, "license": LICENSE, "base": HOST,
               "gu_catalogue": {"added": gu_added, "index": gu_prov,
                                "rule": "acts of the GU 3a Serie Speciale with no act of the same kind, year and number here; catalogue only"},
               "method": "chronological index + act page at today's date (page by page, 1 request/s)",
               "open_data_attempt": {"url": "https://api.smartdatanet.it/api/Arianna_17116/download/17116/all",
                                     "listed_on": "https://www.dati.gov.it/ (arianna-leggi-regionali-storiche-e-vigenti-regolamenti-regionali)",
                                     "answer": "connection reset during the TLS handshake"},
               "acts": len(out_acts), "without_text": missing, "converted": now(), "files": files}
    write_json(os.path.join(args.sources, f"{REGION}.json"), sources)
    print(f"wrote {out}: {len(out_acts)} acts, {missing} not downloaded", file=sys.stderr)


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
