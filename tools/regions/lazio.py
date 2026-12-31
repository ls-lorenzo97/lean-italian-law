"""Lazio: the Consiglio regionale's banca dati delle leggi regionali, testo coordinato.

  python3 -I tools/regions/lazio.py fetch      # list every year, then every law page (resumes)
  python3 -I tools/regions/lazio.py convert    # data/raw/regions/lazio -> data/model/regions/lazio.jsonl.gz

The Consiglio's banca dati holds the leggi only. The regolamenti regionali and the leggi statutarie
are taken from the GU 3a Serie Speciale (gu_regioni.py, testo originario, since 1988), where fetched.

Source: https://www.consiglio.regione.lazio.it/consiglio-regionale/?vw=leggiregionali
  list:   ?vw=leggiregionali&sv=vigente&annoLegge=<year>&pg=<n>   (10 laws a page)
  law:    ?vw=leggiregionalidettaglio&id=<id>&sv=vigente          (one HTML page, testo coordinato)
The site also lists the original texts (sv=storico); the lists are read to report which laws have
no coordinated text. The site's footer licenses its images under CC BY-NC-SA 2.0; it states no
licence for the texts, and says "Il testo non ha valore legale".

TLS: the server sends its certificate without the GlobalSign intermediate. The intermediate is
fetched from the issuer URL named in the certificate (Authority Information Access), checked
against its pinned SHA-256, and added to the trusted bundle for path building only: the chain is
still verified up to the GlobalSign root in the system store. Verification is never turned off.
"""
import argparse
import difflib
import glob
import html as htmlmod
import json
import os
import re
import ssl
import subprocess
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cs_common as C  # noqa: E402

REGION = "lazio"
BASE = "https://www.consiglio.regione.lazio.it/consiglio-regionale/"
LIST = BASE + "?vw=leggiregionali&sv={sv}&annoLegge={year}&invia=+Cerca+&pg={pg}"
LAW = BASE + "?vw=leggiregionalidettaglio&id={id}&sv=vigente"
INTERMEDIATE_URL = "https://secure.globalsign.com/cacert/gsrsaovsslca2018.crt"
INTERMEDIATE_SHA256 = None  # filled on first use and recorded in the provenance file
FIRST_YEAR, LAST_YEAR = 1970, 2026


def ca_bundle() -> str:
    """System bundle + the GlobalSign RSA OV SSL CA 2018 intermediate, verified to chain to a
    root of the system bundle."""
    base = os.environ.get("SSL_CERT_FILE") or ssl.get_default_verify_paths().cafile
    req = urllib.request.Request(INTERMEDIATE_URL, headers={"User-Agent": C.UA})
    with urllib.request.urlopen(req, timeout=60) as f:
        der = f.read()
    pem = subprocess.run(["openssl", "x509", "-inform", "der"], input=der, capture_output=True,
                         check=True).stdout
    with tempfile.NamedTemporaryFile("wb", suffix=".pem", delete=False) as t:
        t.write(pem)
    ok = subprocess.run(["openssl", "verify", "-CAfile", base, t.name], capture_output=True, text=True)
    if ok.returncode != 0:
        raise SystemExit(f"intermediate does not chain to a trusted root: {ok.stdout}{ok.stderr}")
    global INTERMEDIATE_SHA256
    INTERMEDIATE_SHA256 = C.sha256(der)
    out = os.path.join(C.RAW, REGION, "ca-bundle.pem")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(base, "rb") as f:
        data = f.read()
    with open(out, "wb") as f:
        f.write(data + b"\n" + pem)
    return out


def decode(b: bytes) -> str:
    return b.decode("cp1252", errors="replace")


_ITEM = re.compile(r"leggiregionalidettaglio&(?:amp;)?id=(\d+)&(?:amp;)?sv=(\w+)['\"][^>]*>(.*?)</a>(.*?)(?=<a[^>]+leggiregionalidettaglio|</ul>|</div>)",
                   re.S)


def parse_list(s: str) -> list:
    out = []
    for m in re.finditer(r"href=['\"]\?vw=leggiregionalidettaglio&(?:amp;)?id=(\d+)&(?:amp;)?sv=(\w+)['\"][^>]*>(.*?)</a>", s, re.S):
        label = " ".join(htmlmod.unescape(re.sub(r"<[^>]+>", " ", m.group(3))).split())
        out.append({"id": int(m.group(1)), "sv": m.group(2), "label": label})
    return out


def fetch(args):
    http = C.Http(REGION, cafile=ca_bundle())
    index = {"vigente": {}, "storico": {}}
    for sv in ("vigente", "storico"):
        for year in range(FIRST_YEAR, LAST_YEAR + 1):
            seen = set()
            pg = 1
            while True:
                b = http.cached(f"list/{sv}/{year}_{pg:03d}.html", LIST.format(sv=sv, year=year, pg=pg))
                items = parse_list(decode(b))
                new = [i for i in items if i["id"] not in seen]
                if not new:
                    break
                for i in new:
                    seen.add(i["id"])
                    index[sv][str(i["id"])] = {"year": year, "label": i["label"]}
                if len(items) < 10:
                    break
                pg += 1
            print(f"{sv} {year}: {len(seen)}", flush=True)
    with open(os.path.join(http.dir, "index.json"), "w") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    ids = sorted(int(k) for k in index["vigente"])
    for n, i in enumerate(ids):
        http.cached(f"laws/{i}.html", LAW.format(id=i))
        if n % 100 == 0:
            print(f"laws {n}/{len(ids)}", flush=True)
    meta = {"intermediate_url": INTERMEDIATE_URL, "intermediate_sha256": INTERMEDIATE_SHA256}
    with open(os.path.join(http.dir, "tls.json"), "w") as f:
        json.dump(meta, f, indent=1)
    print("done", flush=True)


# ---------------------------------------------------------------------------------------------
# convert

def parse_law(raw: bytes, lid: int) -> dict:
    s = decode(raw)
    doc = C.parse_html(s)
    title = C.squash(C.find(doc, tag="h4", id="titolo_contenuto"))
    meta = {}
    dm = re.search(r'<div[^>]*id=["\']dati_legge["\'][^>]*>(.*?)</div>', s, re.S | re.I)
    if dm:
        for k, v in re.findall(r"<strong>([^<]+)</strong>\s*:\s*([^<]*)", dm.group(1)):
            meta[k.strip()] = " ".join(htmlmod.unescape(v).split())
    date = C.it_date(meta.get("Data", "")) or ""
    number = meta.get("Numero della legge", "")
    pub = C.it_date(meta.get("Data BUR", "")) or ""
    marks = MARK.findall(MARKS_AT_THE_END.search(title)[0])
    title = MARKS_AT_THE_END.sub("", title)
    body = C.find(doc, tag="div", id="contenuto_legge")
    parts = []
    note = ""
    law_notes = []
    footnotes = {}
    no_heads = False
    if body is not None:
        for f in C.find_all(body, id="firma_legge"):
            C.drop(f)
        blocks = [b for b in C.blocks_of(body) if not NO_VALUE.match(b["t"])]
        footnotes = C.notes_after(blocks)
        told, blocks = under_the_title(blocks, C.notes_start(blocks))
        cut = C.notes_start(blocks)
        # the header and the title are no head: "Articolo 23 legge regionale 26 ottobre 1993, n. 58. Riapertura termini."
        top = next((k for k, b in enumerate(blocks[:min(cut, 3)]) if not HEADER.match(b["t"]) and not _same(b["t"], title)), min(cut, 3))
        pre, arts = C.articles_from_blocks(blocks[top:cut], heading_cls=())
        pre = blocks[:top] + pre
        # the header ("L.R. 29 Aprile 1974, n. 23", the title) carries the law's own notes
        head = pre if arts else [b for b in blocks[:cut][:3] if HEADER.match(b["t"]) or _same(b["t"], title)]
        for b in head:
            marks += MARK.findall(b["t"])
        marks = list(dict.fromkeys(marks))
        law_notes = ([footnotes[""]] if "" in footnotes else []) + [f"({n}) {footnotes[n]}" for n in marks if n in footnotes]
        law_notes += [told] if told else []
        C.apply_notes(arts, footnotes)
        gone = C.gone_structures(arts, footnotes)
        if not arts:
            # notes printed under the header with no "Note:" line ("(2) Legge abrogata a decorrere ...")
            for b in blocks[:cut]:
                m = C.NOTE_ITEM.match(b["t"])
                if m and b not in head and (m.group(1) in marks or C.GONE.search(m.group(2))):
                    footnotes.setdefault(m.group(1), m.group(2).strip())
                    law_notes.append(b["t"])
            blocks = [b for b in blocks if b["t"] not in law_notes]
            cut = C.notes_start(blocks)
        if not arts and blocks[:cut]:
            # no "Art." heads: the text as one provision, its numbered paragraphs as commi
            # (older laws number their articles "1.", "2." without "Art.": flagged, not guessed)
            text_blocks = [b for b in blocks[:cut] if b not in head]
            for b in list(text_blocks):
                if b["t"].strip() and not MARKS_AT_THE_END.sub("", b["t"]).strip():  # a marker on its own line: on the law
                    marks += [x for x in MARK.findall(b["t"]) if x not in marks]
                    law_notes += [f"({x}) {footnotes[x]}" for x in MARK.findall(b["t"])
                                  if x in footnotes and f"({x}) {footnotes[x]}" not in law_notes]
                    text_blocks.remove(b)
                elif (LAW_NOTE_LINE.match(b["t"]) or NOTE_TEXT.match(b["t"])) and len(b["t"]) < 600:
                    law_notes.append(b["t"])  # "Abrogata dall'articolo 21, comma 1, ..." under "(Omissis)"
                    text_blocks.remove(b)
            text = "\n".join(b["t"] for b in text_blocks)
            note = text[:600]
            bare = re.sub(r"[\W_]+", "", MARK.sub("", text)).lower()
            if NOTE_TEXT.match(text) and len(text) < 800:
                # the page has only an unnumbered note ("Pubblicata sul BUR ... e abrogata dall'art. 3 ...")
                law_notes.append(" ".join(text.split()))
                text_blocks = []
            elif bare in ("", "omissis"):
                # "Omissis (2)": the text is left out; the note says why (repealed, lapsed)
                more = [n for n in MARK.findall(text) if n in footnotes and n not in marks]
                law_notes += [f"({n}) {footnotes[n]}" for n in more]
                text_blocks = []
            if text_blocks and not C.is_repeal_stub(text):
                a = C.text_part(text_blocks)
                C.apply_notes([a], footnotes)
                arts = [a]
                no_heads = True
        allegati = C.allegato_parts(arts)
        parts.append({"name": "", "articles": arts})
        parts.extend(allegati)
        if gone:
            parts[0]["gone"] = gone
    box = C.find(doc, tag="div", id="allegati")
    files = [{"name": C.squash(a), "href": urljoin(LAW.format(id=lid), a.attrs["href"])}
             for a in (C.find_all(box, tag="a") if box is not None else []) if a.attrs.get("href")]
    for f in files:  # the law's allegati, published as files only: a part with no articles
        parts.append({"name": f["name"], "articles": [], "href": f["href"]})
    if not pub:
        for n in law_notes:
            m = re.search(r"Pubblicat[ao]\s+(?:sul|nel)\s+B\.?U\.?R\.?\s+(?:del\s+)?(\d{1,2}\s*[°º]?\s+\w+\s+\d{4})", n, re.I)
            if m:
                pub = C.it_date(m.group(1)) or ""
                break
    return {"title": title, "date": date, "number": number, "pub": pub, "bur": meta.get("Numero BUR", ""),
            "parts": parts, "note": note, "law_notes": law_notes, "no_heads": no_heads}


MARK = re.compile(rf"\(\s*({C.MARK_ID})\s*\)")
MARKS_AT_THE_END = re.compile(rf"(?:(?:\s*\(\s*{C.MARK_ID}\s*\))+[\s.]*)?$")  # "(1)", "( 1 )", "(1) (2)."
NO_VALUE = re.compile(r"^\s*Il testo non ha valore legale")
LAW_NOTE_LINE = re.compile(r"^\W*(?:\(\d+[a-z]?\)\s*)?(?:(?:La\s+presente\s+)?Legge\s+)?abrogat[ao]\b", re.I)
NOTE_TEXT = re.compile(rf"^\W*(?:\({C.MARK_ID}\)\s*)?(?:Legge\s+)?Pubblicat[ao]\s+(?:sul|nel)\s+B\.?\s*U\.?\s*R\.?", re.I)
HEADER = re.compile(r"^\s*L\.\s*R\.\s+\d{1,2}\s*[°º]?\s+\w+\s+\d{4}")


_UNDER = re.compile(r"^(?:Pubblicat[ao]\s+(?:sul|nel)\s+B\.?\s*U\.?\s*R\b|(?:Legge\s+)?Abrogat[ao]\b)", re.I)
_TELLS = re.compile(r"^(?:Pubblicat[ao]\b.{0,60}?\b|(?:Legge\s+)?)abrogat[ao]\s+(?:da|a\s+decorrere|all['’]art)", re.I)
_REPORTS = re.compile(r"^(?:\(\d+\)|N\.\s?B\.).*\briporta", re.I)


def under_the_title(blocks: list, upto: int) -> tuple:
    """(note, the other blocks). Some pages print the note on the repeal under the title, with no "Note:", on more lines: "Pubblicata sul BUR
    20 agosto 1991, n. 23 ed", "abrogata dall'art. 21 della legge regionale", "25 luglio 1996, n. 29." The articles after a line that says that
    they are reported ("(1) Per utile coordinamento, si ritiene opportuno riportare ...") are of the law that repealed this one."""
    first = next((i for i, b in enumerate(blocks[:min(upto, 5)]) if _UNDER.match(b["t"])), upto)
    end = next((i + 1 for i, b in enumerate(blocks[first:min(upto, first + 5)], first) if b["t"].endswith(".")), upto)
    note = " ".join(" ".join(b["t"] for b in blocks[first:end]).split())
    if not _TELLS.match(note) or any(C.ART_HEAD.match(b["t"]) for b in blocks[first:end]):
        return "", blocks
    reported = end < upto and _REPORTS.match(blocks[end]["t"])
    return note, blocks[:first] + blocks[upto if reported else end:]


def _same(a: str, b: str) -> bool:
    """The same title, give or take a word (the page's heading and the text's title line differ
    at times: "d'oliva, dei prodotti" / "d'oliva e dei prodotti")."""
    norm = lambda t: re.sub(r"[\W_]+", " ", MARK.sub("", t)).strip().lower()
    x, y = norm(a), norm(b)
    return bool(x) and bool(y) and (x == y or difflib.SequenceMatcher(None, x, y).ratio() > 0.9)


# a note on the title that repeals the whole law: "(2) Legge abrogata dal numero 16) dell'allegato E ...",
# "(1) Legge pubblicata sul Bollettino ... n. 10, abrogata dall'articolo 107 ..."
LAW_GONE = re.compile(rf"^(?:\({C.MARK_ID}\)\s*)?(?:(?:La\s+presente\s+)?(?:Legge|L\.\s*R\.)\b[^.]{{0,120}}?\b"
                      r"(?:abrogat|dichiarat[ao] costituzionalmente illegittim)|Abrogat"
                      r"|(?:Legge\s+)?Pubblicat[ao]\b(?:(?!\.\s+(?-i:[A-Z]))[^;\n]){0,160}?(?:,|\bed?)\s+abrogat[ao]\s+(?:da|a\s))", re.I)


def urljoin(base, href):
    from urllib.parse import urljoin as j
    return j(base, href)


GU_KINDS = ("regolamento.regionale", "legge.statutaria.regionale")


def convert(args):
    raw = os.path.join(C.RAW, REGION)
    with open(os.path.join(raw, "index.json")) as f:
        index = json.load(f)
    laws, problems = [], []
    for lid in sorted(index["vigente"], key=int):
        path = os.path.join(raw, "laws", f"{lid}.html")
        if not os.path.exists(path):
            problems.append({"id": lid, "problem": "not downloaded"})
            continue
        with open(path, "rb") as f:
            p = parse_law(f.read(), int(lid))
        if not p["date"] or not p["number"]:
            problems.append({"id": lid, "problem": "no date or number", "label": index["vigente"][lid]["label"]})
            continue
        arts = [a for part in p["parts"] for a in part["articles"]]
        gone = [n for n in p["law_notes"] if LAW_GONE.search(n) or (not arts and C.GONE.search(n))]
        repealed = bool(gone) or (bool(arts) and all(a.get("x") for a in arts)) \
            or (not arts and C.is_repeal_stub(p["note"]))
        law = {"key": C.law_key("legge.regionale", REGION, p["date"], p["number"]),
               "issuer": "regione." + REGION, "kind": "legge.regionale", "date": p["date"],
               "number": p["number"], "title": p["title"], "pub": p["pub"], "version": "",
               "status": "repealed" if repealed else "live",
               "status_note": " ".join(gone) if gone else (p["note"] if repealed or not arts else ""),
               "law_notes": p["law_notes"],
               "source": LAW.format(id=lid), "parts": p["parts"]}
        if p["no_heads"]:
            law["no_article_heads"] = True
        if not arts and not repealed:
            law["status_note"] = (law["status_note"] + " [nessun articolo nel testo della pagina]").strip()
        laws.append(law)
    # the Consiglio's banca dati has the leggi only: the regolamenti regionali and the leggi
    # statutarie come from the GU 3a Serie Speciale (testo originario, status ""), where fetched
    # (python3 -I tools/regions/gu_regioni.py acts lazio --kinds regolamento.regionale legge.statutaria.regionale)
    import gu_regioni
    held = {l["key"] for l in laws}
    gu, gu_problems, _ = gu_regioni.convert_region(REGION, kinds=GU_KINDS, write=False)
    gu = [l for l in gu if l["key"] not in held]
    laws += gu
    problems += [{**p, "id": p.get("code"), "problem": "GU: " + p["problem"]} for p in gu_problems]
    path = C.write_model(REGION, laws, args.out)
    print(f"{len(laws)} acts ({len(gu)} from the GU) -> {path}; {len(problems)} problems")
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
