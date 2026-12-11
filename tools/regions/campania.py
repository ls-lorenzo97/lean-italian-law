"""Campania: the Giunta regionale's banca dati "Normativa Regione Campania".

  python3 -I tools/regions/campania.py fetch      # every list page, then every law and regulation
  python3 -I tools/regions/campania.py convert    # -> data/model/regions/campania.jsonl.gz

Source: https://www.regione.campania.it/normativa/
  leggi:       items.php?n_pagina=<n>&pgCode=G19I231&id_doc_type=1&refresh=on   (6 a page)
  regolamenti: items.php?n_pagina=<n>&pgCode=G19I238&id_doc_type=3&refresh=on
  one act:     item.php?pgCode=G19I231R<id>&id_doc_type=1&id_tema=<t>
Each act page gives the text the site keeps up to date, the "Avvertenze" (repeal notes) and a link
to the PDF of the text as published in the BURC. The list marks acts repealed in full with
"(Abrogata)"/"(Abrogato)". The site states no licence for the texts.

The Consiglio regionale's own banca dati (www.consiglio.regione.campania.it) closes the connection
from here; its new portal (www.cr.campania.it) lists the laws since 2000 as passed (PDF), and is
read only to cross-check the numbering.
"""
import argparse
import glob
import html as htmlmod
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cs_common as C  # noqa: E402

REGION = "campania"
BASE = "https://www.regione.campania.it/normativa/"
LISTS = {"legge": ("G19I231", 1), "regolamento": ("G19I238", 3)}
LIST = BASE + "items.php?n_pagina={n}&pgCode={pg}&id_doc_type={dt}&refresh=on"
CRC_LIST = "https://www.cr.campania.it/leggi-progetti/leggi-regolamenti?page={n}"


def decode(b: bytes) -> str:
    return b.decode("utf-8", errors="replace")


def parse_list(s: str) -> list:
    out = []
    for m in re.finditer(r'<h3><a href="([^"]*item\.php\?pgCode=(G19I\d+)R(\d+)[^"]*)"[^>]*>(.*?)</a></h3>\s*'
                         r'(?:<blockquote>(.*?)</blockquote>)?', s, re.S):
        label = " ".join(htmlmod.unescape(re.sub(r"<[^>]+>", " ", m.group(4))).split())
        summary = " ".join(htmlmod.unescape(re.sub(r"<[^>]+>", " ", m.group(5) or "")).split())
        out.append({"url": htmlmod.unescape(m.group(1)), "id": int(m.group(3)), "label": label,
                    "summary": summary})
    return out


def last_page(s: str) -> int:
    pages = [int(x) for x in re.findall(r"n_pagina=(\d+)", s)]
    return max(pages) if pages else 1


def fetch(args):
    http = C.Http(REGION)
    index = {}
    for kind, (pg, dt) in LISTS.items():
        first = http.cached(f"list/{kind}/{1:04d}.html", LIST.format(n=1, pg=pg, dt=dt))
        last = last_page(decode(first))
        for n in range(1, last + 1):
            b = http.cached(f"list/{kind}/{n:04d}.html", LIST.format(n=n, pg=pg, dt=dt))
            for it in parse_list(decode(b)):
                it["kind"] = kind
                index[str(it["id"])] = it
            if n % 50 == 0:
                print(f"{kind} list {n}/{last}", flush=True)
        print(f"{kind}: {sum(1 for v in index.values() if v['kind'] == kind)} acts", flush=True)
    with open(os.path.join(http.dir, "index.json"), "w") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    ids = sorted(index, key=int)
    for k, i in enumerate(ids):
        http.cached(f"acts/{i}.html", index[i]["url"])
        if k % 100 == 0:
            print(f"acts {k}/{len(ids)}", flush=True)
    # the Consiglio's list (laws since 2000), for the numbering cross-check
    first = http.cached("crc/0000.html", CRC_LIST.format(n=0))
    pages = [int(x) for x in re.findall(r"leggi-regolamenti\?page=(\d+)", decode(first))]
    for n in range(1, (max(pages) if pages else 0) + 1):
        http.cached(f"crc/{n:04d}.html", CRC_LIST.format(n=n))
    print("done", flush=True)


# ---------------------------------------------------------------------------------------------
# convert

_LABEL = re.compile(r"^(Legg[ei]|Regolament[oi])(?:\s+Regi?onal[ei])?(?:\s*-\s*D\.\s*P\.\s*G\.\s*R\.?)?\s+(?:del\s+)?(\d{1,2})\s*[°º]?\s+(\w+)\s+(\d{4}),?\s*n\s*\.?\s*(\d+)", re.I)
# "Avvertenze: la presente legge, pubblicata nel bollettino ufficiale n. 57 del 6 agosto 1981, è stata abrogata ..."
_SAYS_REPEALED = re.compile(r"\b(?:(?:del)?la\s+presente\s+legge|(?:del)?l?\s*presente\s+regolamento)\b(?:[^.]|\.(?=\s*\d))"
                            r"{0,200}?\b(?:è|e')\s+(?:stat[oa]\s+)?(?:integralmente\s+|interamente\s+)?abrogat", re.I)
# "... è stata dichiarata incostituzionale con sentenza ...": the law stays "live" (it is not repealed);
# the words are in status_note and the law is flagged
_SAYS_UNCONST = re.compile(r"\b(?:la\s+presente\s+legge|il\s+presente\s+regolamento)\b(?:[^.]|\.(?=\s*\d))"
                           r"{0,200}?\bdichiarat[ao]\s+(?:costituzionalmente\s+illegittim|incostituzional|illegittim)", re.I)
_REPEALED = re.compile(r"\((Abrogat[oa])\)", re.I)
_PUB = re.compile(r"Bollettino\s+Ufficiale\s+(?:della\s+)?Regione\s+Campania\s+n\.\s*(\d+)(?:\s+\w+)?\s+del\s+(\d{1,2}\s*[°º]?\s+\w+\s+\d{4})", re.I)


def parse_act(raw: bytes) -> dict:
    doc = C.parse_html(raw)
    main = C.find(doc, id="main-content")
    h2 = C.find(main, tag="h2") if main else None
    label = C.squash(h2)
    body = C.find(doc, id="document")
    blocks = C.blocks_of(body) if body else []
    notes = [b["t"] for b in blocks if re.match(r"^\W*Avvertenz", b["t"], re.I)]
    blocks = [b for b in blocks if not re.match(r"^\W*Avvertenz", b["t"], re.I)]
    footnotes = C.notes_after(blocks)
    pre, arts = C.articles_from_blocks(blocks[:C.notes_start(blocks)])
    C.apply_notes(arts, footnotes)
    gone = C.gone_structures(arts, footnotes)
    allegati = C.allegato_parts(arts)
    pub = ""
    title = ""
    for b in pre[:6]:
        m = _PUB.search(b["t"])
        if m and not pub:
            pub = C.it_date(m.group(2)) or ""
        elif not title and re.match(r'^[«"“].*[»"”]\.?$', b["t"]):
            title = b["t"].strip(".").strip('«»"“” ')
    box = C.find(doc, id="attachments-list")
    pdfs = [{"name": C.squash(a), "href": a.attrs.get("href")}
            for a in (C.find_all(box, tag="a") if box else []) if a.attrs.get("href")]
    return {"label": label, "notes": notes, "pre": pre, "articles": arts, "pub": pub, "title": title,
            "pdfs": pdfs, "nblocks": len(blocks), "gone": gone, "footnotes": footnotes, "allegati": allegati}


_CRC = re.compile(r"(Legge|Regolamento)\s+regionale\s+(\d{1,2})\s*[°º]?\s+(\w+)\s+(\d{4}),?\s*n\.\s*(\d+)", re.I)


def consiglio_list() -> dict:
    """The acts listed by the Consiglio regionale (www.cr.campania.it, since 2000), read from the
    saved pages: {(kind, date, number): title}. For the cross-check in the report."""
    out = {}
    for path in sorted(glob.glob(os.path.join(C.RAW, REGION, "crc", "*.html"))):
        with open(path, "rb") as f:
            doc = C.parse_html(f.read())
        for b in C.blocks_of(doc):
            m = _CRC.match(re.sub(r"^\s*titolo:\s*", "", b["t"]))
            if m:
                kind = "regolamento.regionale" if m.group(1).lower().startswith("regol") else "legge.regionale"
                d = C.it_date(f"{m.group(2)} {m.group(3)} {m.group(4)}")
                if d:
                    out.setdefault((kind, d, m.group(5)), b["t"].strip())
    return out


def convert(args):
    raw = os.path.join(C.RAW, REGION)
    with open(os.path.join(raw, "index.json")) as f:
        index = json.load(f)
    laws, problems = [], []
    for aid, row in sorted(index.items(), key=lambda kv: int(kv[0])):
        path = os.path.join(raw, "acts", f"{aid}.html")
        if not os.path.exists(path):
            problems.append({"id": aid, "problem": "not downloaded"})
            continue
        with open(path, "rb") as f:
            p = parse_act(f.read())
        m = _LABEL.match(p["label"] or row["label"])
        if not m:
            problems.append({"id": aid, "problem": "label not read", "label": p["label"] or row["label"]})
            continue
        date = C.it_date(f"{m.group(2)} {m.group(3)} {m.group(4)}")
        number = m.group(5)
        kind = "regolamento.regionale" if m.group(1).lower().startswith("regol") else "legge.regionale"
        if not date:
            problems.append({"id": aid, "problem": "date not read", "label": p["label"]})
            continue
        repealed = bool(_REPEALED.search(p["label"]) or _REPEALED.search(row["label"])
                        or any(_SAYS_REPEALED.search(n) for n in p["notes"]))
        parts = [{"name": "", "articles": p["articles"]}] + p["allegati"]
        if p["gone"]:
            parts[0]["gone"] = p["gone"]
        law = {"key": C.law_key(kind, REGION, date, number), "issuer": "regione." + REGION, "kind": kind,
               "date": date, "number": number, "title": p["title"] or row.get("summary", "").rstrip(" [...]"),
               "pub": p["pub"], "version": "", "status": "repealed" if repealed else "live",
               "status_note": " ".join(p["notes"]), "source": row["url"], "parts": parts}
        if p["pdfs"]:
            law["files"] = p["pdfs"]
        if not repealed and any(_SAYS_UNCONST.search(n) for n in p["notes"]):
            law["unconstitutional"] = True  # declared unconstitutional as a whole, per the page's Avvertenze  # the PDF attachments of the page (the text as published)
        if not p["articles"]:
            # a law with no text on the page: what the page says instead (a repeal note, the PDF only)
            said = [b["t"] for b in p["pre"] if C.GONE.search(b["t"])]
            said += [f["name"] for f in p["pdfs"] if re.search(r"abrogat|illegittimit|incostituzional", f["name"], re.I)]
            law["status_note"] = " ".join([law["status_note"]] + said).strip()
            if not repealed:
                law["status_note"] = (law["status_note"] + " [nessun articolo nel testo della pagina]").strip()
        laws.append(law)
    path = C.write_model(REGION, laws, args.out)
    print(f"{len(laws)} acts -> {path}; {len(problems)} problems")
    return laws, problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["fetch", "convert"])
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.step == "fetch":
        fetch(args)
    else:
        convert(args)


if __name__ == "__main__":
    main()
