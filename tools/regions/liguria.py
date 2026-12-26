"""Liguria: fetch every regional law and regulation and convert it.

  python3 -I tools/regions/liguria.py fetch      # resumable, about 2 requests per act
  python3 -I tools/regions/liguria.py convert    # -> data/model/regions/liguria.jsonl.gz

Source: Raccolta Normativa della Regione Liguria, curated by the Assemblea
Legislativa (https://lrv.regione.liguria.it/liguriass_prod/). The site's
copyright page: "I documenti ... sono liberamente utilizzabili a condizione
che ne sia citata la fonte."

The site offers zip files per legislature ("Scarica i dati"), but they stop
at the X legislature and their files date from November 2017, so they are
not the text in force today. The fetcher therefore reads, for every act:

  1. the navigation tree (ajaxtree/ajaxtree.php), which lists every act by
     type and year with its URN;
  2. the act's page (articolo?urndoc=URN), which says whether the text is in
     force ("Documento vigente: Testo Coordinato") or repealed ("Testo
     abrogato") and links the Akoma Ntoso file of the current text;
  3. that Akoma Ntoso 2.0 file (class/download_doc.php?id=...&ext=akm).

Raw files go to data/raw/regions/liguria/ (tree/, pages/, akn/) with a log
of every request (URL, time, bytes, SHA-256) in requests.jsonl.
"""
import argparse
import html
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nordovest import (Blocked, Client, act_key, clean, desig_of, gone_runs, is_stub,  # noqa: E402
                       norm, now, read_log, safe_name, unique_article_ids, unique_ids, write_json, write_model, MODEL)
from gu_catalog import merge_missing  # noqa: E402

REGION = "liguria"
BASE = "https://lrv.regione.liguria.it/liguriass_prod/"
TREE = BASE + "ajaxtree/ajaxtree.php"
LICENSE = ("Raccolta Normativa della Regione Liguria, Assemblea Legislativa della Liguria "
           "(https://lrv.regione.liguria.it/liguriass_prod/). Copyright: \"I documenti, invece, "
           "sono liberamente utilizzabili a condizione che ne sia citata la fonte.\" "
           "La pubblicazione dei testi non ha carattere di ufficialita': i testi con valore "
           "legale sono pubblicati nel Bollettino Ufficiale della Regione Liguria.")
# the tree's top nodes we keep, by their href
TOP = {"leggi": "legge", "regolamenticonsiglio": "regolamento",
       "regolamenti-consiglio-regionale": "regolamento.consiglio", "statuto": "statuto"}


# ---------------------------------------------------------------- fetch

TREE_ERRORS = []

def _items(xml: bytes):
    # A fresh session sometimes answers with the root block before the
    # requested one ("<block>..</block><block>..</block>"): keep the last.
    # When the node has nothing to list, only the root block comes back.
    blocks = ET.fromstring(b"<r>" + xml + b"</r>").findall("block")
    if not blocks:
        return
    last = blocks[-1]
    if len(blocks) > 1 and all(b.findall("item") and
                               [i.get("id") for i in b.findall("item")] ==
                               [i.get("id") for i in blocks[0].findall("item")] for b in blocks):
        return
    for it in last.findall("item"):
        a = it.find("a")
        yield {"id": it.get("id"), "type": it.get("type"),
               "text": (a.text or "").strip() if a is not None else "",
               "href": a.get("href") if a is not None else None,
               "title": a.get("title") if a is not None else None}


def walk_tree(c: Client) -> list:
    """Every leaf of the navigation tree: [{"top", "path", "urn", "title", "label"}]."""
    c.fetch(BASE)  # session cookie; the tree answers 500 without it
    leaves = []

    def node(nid, rel):
        url = TREE + (f"?id={nid}" if nid else "")
        return list(_items(c.fetch(url, rel=rel)))

    for top in node(None, "tree/root.xml"):
        if top["href"] not in TOP:
            continue
        stack = [(top, [top["text"]])]
        seen = set()
        while stack:
            it, path = stack.pop()
            if it["id"] in seen:
                continue
            seen.add(it["id"])
            if it["type"] == "leaf":
                m = re.search(r"urndoc=([^&]+)", it["href"] or "")
                if m:
                    leaves.append({"top": TOP[top["href"]], "path": path,
                                   "urn": html.unescape(m.group(1)), "title": it["title"],
                                   "label": it["text"]})
                continue
            try:
                kids = node(it["id"], f"tree/{safe_name(it['id'])}.xml")
            except Blocked:
                raise
            except Exception as e:  # noqa: BLE001 - a node the server cannot list
                TREE_ERRORS.append({"node": it["id"], "path": path, "error": repr(e)[:200], "at": now()})
                print("TREE ERROR", path, repr(e)[:120], file=sys.stderr)
                continue
            for k in reversed(kids):
                stack.append((k, path + [k["text"]]))
    return leaves


_AKM = re.compile(r'href="class/download_doc\.php\?id=([0-9a-f-]+)&amp;ext=akm"')
_TIPO = re.compile(r'id="NIR_tes_tipo" class="([^"]+)"><div class="NIR_Tipodocumento">(.*?)</div>', re.S)


def page_info(page: str) -> dict:
    m = _TIPO.search(page)
    a = _AKM.search(page)
    return {"class": m.group(1) if m else None,
            "tipo": clean(re.sub(r"<[^>]+>", " ", m.group(2))) if m else None,
            "akm": a.group(1) if a else None}


def fetch(args):
    c = Client(REGION)
    index_path = c.path("index.json")
    if os.path.exists(index_path) and not args.refresh_index:
        with open(index_path, encoding="utf-8") as f:
            leaves = json.load(f)
    else:
        leaves = walk_tree(c)
        write_json(index_path, leaves)
        write_json(c.path("tree_errors.json"), TREE_ERRORS)
    print(f"{len(leaves)} acts in the tree", file=sys.stderr)
    blocked = []
    for i, lf in enumerate(leaves):
        urn = lf["urn"]
        name = safe_name(urn)
        try:
            page = c.fetch(BASE + "articolo?urndoc=" + urn, rel=f"pages/{name}.html").decode("utf-8", "replace")
            info = page_info(page)
            if info["akm"]:
                c.fetch(BASE + f"class/download_doc.php?id={info['akm']}&ext=akm", rel=f"akn/{name}.xml")
        except Blocked as e:
            blocked.append({"urn": urn, "error": str(e), "at": now()})
            print("BLOCKED", e, file=sys.stderr)
            if len(blocked) > 5:
                break
        except Exception as e:  # noqa: BLE001 - log and go on
            blocked.append({"urn": urn, "error": repr(e)[:200], "at": now()})
            print("ERROR", urn, repr(e)[:200], file=sys.stderr)
        if i % 100 == 0:
            print(f"{i}/{len(leaves)} requests={c.requests}", file=sys.stderr, flush=True)
    write_json(c.path("errors.json"), blocked)
    print(f"done: {len(leaves)} acts, {c.requests} requests, {len(blocked)} errors", file=sys.stderr)


# -------------------------------------------------------------- convert

N2 = "{http://www.akomantoso.org/2.0}"
KIND = {"legge": "legge.regionale", "regolamento": "regolamento.regionale",
        "regolamento.consiglio": "regolamento.consiglio.regionale", "statuto": "statuto.regionale"}
CONTAINERS = {"title", "chapter", "section", "part", "book", "subsection", "subtitle", "subchapter"}
_URN = re.compile(r"^urn:nir:regione\.liguria:([^:]+):(\d{4}-\d{2}-\d{2});(.*)$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_STATUTARIA_N = re.compile(r"^\W*legge\s+statutaria\s+\d{1,2}\s+\w+\s+\d{4},?\s+n\.\s*(\d+)", re.I)
_REPEAL_NOTE = re.compile(r"\b(?:abrogat|soppress)", re.I)
_WHOLE_REPEAL = re.compile(r"^\W*(?:(?:la\s+)?(?:legge|regolamento|statuto)\s+(?:regionale\s+)?(?:è\s+(?:stat[oa]\s+)?)?)?abrogat", re.I)
_ART_REPEAL = re.compile(r"^\W*articol[oi]\b[^.]{0,40}?\b(?:abrogat|soppress)", re.I)


def _local(tag) -> str:
    return tag.split("}")[-1] if isinstance(tag, str) else ""


_WS = re.compile(r"[\r\n\t]+")


def _flat(el, out: list, refs: list, notes: list, st: dict) -> None:
    tag = _local(el.tag)
    if tag == "noteRef":
        notes.append(el.get("href") or "")
    elif tag == "ref":
        start = sum(len(x) for x in out)
        inner = []
        _flat_children(el, inner, [], notes, {"after_num": False})
        t = "".join(inner)
        out.append(t)
        if t.strip():
            st["after_num"] = False
        refs.append([start, start + len(t), el.get("href") or ""])
    else:
        if (tag in ("p", "list", "tr", "item", "point") and out and not out[-1].endswith("\n")
                and not st["after_num"]):
            out.append("\n")
        if tag == "td" and out and not out[-1].endswith(("\n", "\t")):
            out.append("\t")
        _flat_children(el, out, refs, notes, st)
        if tag == "num":
            if out and not out[-1].endswith((" ", "\n")):
                out.append(" ")
            st["after_num"] = True
    _text(el.tail, out, st)


def _text(s, out, st):
    if s:
        out.append(_WS.sub(" ", s))  # line breaks in the XML source are only spacing
        if s.strip():
            st["after_num"] = False


def _flat_children(el, out, refs, notes, st):
    _text(el.text, out, st)
    before = None  # the table right before c, as its words
    for c in el:
        words = " ".join("".join(c.itertext()).split()) if _local(c.tag) == "table" else ""
        if words and words == before:  # the file prints the table twice in a row (l.r. 14/2003, art. 4)
            _text(c.tail, out, st)
        else:
            _flat(c, out, refs, notes, st)
        before = words if not (c.tail or "").strip() else None


def text_of(el, skip=("num",)):
    """Text of el's children except the ones named in skip, with refs and noteRefs."""
    out, refs, notes = [], [], []
    st = {"after_num": False}
    _text(el.text, out, st)
    for c in el:
        if _local(c.tag) in skip:
            _text(c.tail, out, st)
            continue
        _flat(c, out, refs, notes, st)
    t, r = norm("".join(out), refs)
    return t, r, notes


def _num(el) -> str:
    n = el.find(N2 + "num")
    return clean("".join(n.itertext())) if n is not None else ""


def parse_article(art, notes: dict) -> dict:
    num = _num(art)
    nn = art.find(N2 + "num")
    _, _, num_notes = text_of(nn, skip=()) if nn is not None else ("", [], [])
    h = art.find(N2 + "heading")
    heading, _, hnotes = text_of(h, skip=()) if h is not None else ("", [], [])
    commi = []
    for cl in art:
        tag = _local(cl.tag)
        if tag in ("num", "heading"):
            continue
        t, r, cn = text_of(cl)
        n = _num(cl) if tag == "clause" else ""
        cnotes = [notes[k] for k in cn if k in notes]
        if tag == "clause" and not n and commi and t:
            # an unnumbered clause continues the comma before it (letters,
            # quoted replacements)
            prev = commi[-1]
            off = len(prev["t"]) + 1
            prev["t"] += "\n" + t
            prev["r"] += [[a + off, b + off, hh] for a, b, hh in r]
            prev["notes"] += cnotes
            continue
        if not t and not n:
            continue
        commi.append({"n": n, "e": cl.get("id") or "", "t": t, "r": r, "notes": cnotes})
    a = {"e": art.get("id") or "", "n": num, "d": desig_of(num), "h": heading, "c": commi}
    unique_ids(a)
    anotes = [notes[k] for k in num_notes + hnotes if k in notes]
    art_gone = any(_ART_REPEAL.search(w) for w in anotes)
    for c in commi:
        # "(Omissis)" stands for repealed words only when a note says so
        if is_stub(c["t"]) and (not re.search(r"omissis", c["t"], re.I) or art_gone
                                or any(_REPEAL_NOTE.search(w) for w in c["notes"])):
            c["x"] = True
        if not c["notes"]:
            del c["notes"]
    if anotes:
        a["notes"] = anotes
    if commi and all(c.get("x") for c in commi):
        a["x"] = True
        a["note"] = next((w for w in anotes if _REPEAL_NOTE.search(w)),
                         next((w for c in commi for w in c.get("notes", []) if _REPEAL_NOTE.search(w)), ""))
    return a


def parse_akn(xml: bytes) -> dict:
    root = ET.fromstring(xml)
    meta = root.find(N2 + "meta")
    notes = {}
    for nt in root.iter(N2 + "note"):
        t, _, _ = text_of(nt, skip=())
        notes[nt.get("id")] = t
    pub = meta.find(N2 + "publication") if meta is not None else None
    dates = [e.get("date") for e in root.iter(N2 + "eventRef") if _DATE.match(e.get("date") or "")]
    title_el = root.find(f"{N2}preface/{N2}block/{N2}docTitle")
    title, _, tnotes = text_of(title_el, skip=()) if title_el is not None else ("", [], [])
    body = root.find(N2 + "body")
    arts, seq = [], []
    for el in (body.iter() if body is not None else []):
        tag = _local(el.tag)
        if tag == "article":
            a = parse_article(el, notes)
            arts.append(a)
            seq.append(("art", a["d"]))
        elif tag in CONTAINERS and el.find(".//" + N2 + "article") is None:
            # a title or chapter repealed in full: only its heading and note are left
            hn = []
            for sub in (el.find(N2 + "num"), el.find(N2 + "heading")):
                if sub is not None:
                    hn += [notes.get(k, "") for k in text_of(sub, skip=())[2]]
            rep = [w for w in hn if _REPEAL_NOTE.search(w)]
            if rep:
                seq.append(("gone", rep[0]))
    annexes = [d.get("showAs") or "" for d in root.iter(N2 + "documentRef")]
    return {"pub": pub.get("date") if pub is not None and _DATE.match(pub.get("date") or "") else None,
            "version": max(dates) if dates else None,
            "title": title, "title_notes": [notes.get(k, "") for k in tnotes],
            "removed": body is None or body.get("status") == "removed",
            "articles": arts, "gone": gone_runs(seq), "annexes": annexes,
            "all_notes": [t for t in notes.values() if t]}


def convert_one(leaf: dict, page: str | None, xml: bytes | None) -> dict:
    m = _URN.match(leaf["urn"])
    if not m:
        raise ValueError(f"unexpected URN {leaf['urn']!r}")
    _, date, number = m.groups()
    kind = KIND[leaf["top"]]
    info = page_info(page) if page else {"class": None, "tipo": None, "akm": None}
    d = parse_akn(xml) if xml else None
    if leaf["top"] == "statuto" and date >= "2005":
        # the "Statuto" branch holds the 2005 statutory law and the laws amending it:
        # leggi statutarie, numbered in their titles ("Legge Statutaria 3 maggio 2005, n. 1")
        kind = "legge.statutaria.regionale"
        if not number:
            tm = _STATUTARIA_N.search((d and d["title"]) or leaf.get("title") or "")
            number = tm.group(1) if tm else number
    status = {"NIR_Vigente": "live", "NIR_Abrogato": "repealed"}.get(info["class"], "")  # "" = unknown ("Documento storico")
    note = info["tipo"] or ""
    if d and status == "repealed":
        rn = next((t for t in d["title_notes"] if _REPEAL_NOTE.search(t)), "")
        note = rn or note
    whole = None
    if d and status == "live" and not d["articles"]:
        # a law repealed in full is often still served as "Documento vigente"
        # with an empty body and the editor's note "Abrogata dall'art. ..."
        whole = next((t for t in d["title_notes"] + d["all_notes"] if _WHOLE_REPEAL.match(t)), None)
        if whole:
            status, note = "repealed", whole
    parts = []
    if d and not d["removed"]:
        parts.append({"name": "", "articles": d["articles"]})
        if d["gone"]:
            parts[0]["gone"] = d["gone"]
    for name in (d["annexes"] if d else []):
        parts.append({"name": name, "articles": [], "absent": "allegato pubblicato solo in PDF"})
    a = {
        "key": act_key(kind, REGION, date, number) if number else f"{kind}.{REGION}:{date}",
        "issuer": f"regione.{REGION}",
        "kind": kind, "date": date, "number": number,
        "title": (d["title"] if d and d["title"] else clean(leaf.get("title") or "")),
        "pub": d["pub"] if d else None,
        "version": d["version"] if d and status == "live" else None,
        "status": status, "status_note": note,
        "source": BASE + "articolo?urndoc=" + leaf["urn"],
        "parts": parts,
    }
    if d and d["title_notes"]:
        a["notes"] = [t for t in d["title_notes"] if t]
    unique_article_ids(a["parts"])
    if whole and whole not in a.get("notes", []):
        a.setdefault("notes", []).append(whole)
    if not xml:
        a["text_missing"] = "no Akoma Ntoso file on the act's page" if page else "page not downloaded"
    return a


def convert(args):
    c = Client(REGION)
    with open(c.path("index.json"), encoding="utf-8") as f:
        leaves = json.load(f)
    acts, missing = [], 0
    for lf in leaves:
        name = safe_name(lf["urn"])
        page = xml = None
        pp, xp = c.path(f"pages/{name}.html"), c.path(f"akn/{name}.xml")
        if os.path.exists(pp):
            with open(pp, encoding="utf-8", errors="replace") as f:
                page = f.read()
        if os.path.exists(xp):
            with open(xp, "rb") as f:
                xml = f.read()
        if xml is None:
            missing += 1
        acts.append(convert_one(lf, page, xml))
    acts, gu_added, gu_prov = merge_missing(acts, REGION)
    out = write_model(REGION, acts, args.out)
    log = read_log(REGION)
    files = []
    for lf in leaves:
        name = safe_name(lf["urn"])
        for rel in (f"pages/{name}.html", f"akn/{name}.xml"):
            e = log.get(rel)
            if e:
                files.append({k: e[k] for k in ("url", "at", "bytes", "sha256", "file") if k in e})
    sources = {"region": REGION, "license": LICENSE, "base": BASE,
               "gu_catalogue": {"added": gu_added, "index": gu_prov,
                                "rule": "acts of the GU 3a Serie Speciale with no act of the same kind, year and number here; catalogue only"},
               "method": "navigation tree + act page + per-act Akoma Ntoso 2.0 (page by page, 1 request/s)",
               "acts": len(acts), "without_text": missing, "converted": now(), "files": files}
    write_json(os.path.join(args.sources, f"{REGION}.json"), sources)
    print(f"wrote {out}: {len(acts)} acts, {missing} without text", file=sys.stderr)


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
