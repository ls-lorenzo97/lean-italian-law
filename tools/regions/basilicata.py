"""Regione Basilicata: every regional law, updated and coordinated text, with status.

Source: Consiglio regionale della Basilicata, "Leggi Regionali"
(https://atticonsiglio.consiglio.basilicata.it/AD_Elenco_Leggi): "leggi regionali
aggiornate e coordinate", publication without official value. The site is an
ASP.NET form:

  - the list for one year (search by "Anno", then the pager) gives for
    each law its number, date, title and "Testo": Vigente (coordinated text in
    force), Originale (never amended) or Abrogato;
  - every law has a direct address AD_Elenco_Leggi?Codice=<n> whose page holds
    the text as Word HTML (footnotes as Word footnotes).

  python3 -I tools/regions/basilicata.py fetch     # 56 year lists + one page per Codice
  python3 -I tools/regions/basilicata.py parse     # -> $REGIONI_OUT/model/basilicata.jsonl.gz
  python3 -I tools/regions/basilicata.py sources   # -> $REGIONI_OUT/sources/basilicata.json

Only the law panel of each page is kept (data/raw/regions/basilicata/codice/).
"""
import argparse
import html
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import southcommon as sc  # noqa: E402

REGION = "basilicata"
SITE = "https://atticonsiglio.consiglio.basilicata.it"
LIST = SITE + "/AD_Elenco_Leggi"
YEARS = range(1971, 2027)
LICENSE = ("Nessuna licenza dichiarata; pubblicazione del Consiglio regionale della Basilicata "
           "\"non riveste carattere di ufficialità\".")


def raw(*p):
    return os.path.join(sc.RAW, REGION, *p)


def form_fields(page):
    f = {m.group(1): html.unescape(m.group(2)) for m in
         re.finditer(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', page)}
    for m in re.finditer(r'<select name="([^"]+)"[^>]*>(.*?)</select>', page, re.S):
        sel = re.search(r'<option selected="selected" value="([^"]*)"', m.group(2))
        f[m.group(1)] = html.unescape(sel.group(1)) if sel else ""
    for m in re.finditer(r'<input name="([^"]+)" type="text"[^>]*?(?:value="([^"]*)")?[^>]*>', page):
        f[m.group(1)] = html.unescape(m.group(2) or "")
    return f


ROW = re.compile(r"Select\$(\d+)&#39;\);return false;\" /></td><td align=\"center\">([^<]*)</td>"
                 r"<td align=\"center\">([^<]*)</td><td align=\"center\">([^<]*)</td>"
                 r"<td align=\"center\">([^<]*)</td><td align=\"center\">(.*?)</td>", re.S)


def list_rows(page):
    return [{"row": int(r[0]), "number": r[1].strip(), "date": r[2].strip(), "type": r[3].strip(),
             "testo": r[4].strip(), "title": sc.clean_space(html.unescape(re.sub(r"<[^>]+>", "", r[5])))}
            for r in ROW.findall(page)]


def post(f, fields):
    body = urllib.parse.urlencode(fields).encode()
    _, _, b = f.request(LIST, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    return b.decode("utf-8", errors="replace")


def fetch_year(f, year):
    """All laws of one year: search by Anno, then walk the pager (30 rows a page).
    ("Tutti" re-renders the grid with empty cells past row 30, so it is not used.)"""
    path = raw("years", f"{year}.json")
    if os.path.exists(path):
        return
    f.cookies.clear()
    _, _, b = f.request(LIST)
    p = b.decode("utf-8", errors="replace")
    fields = form_fields(p)
    fields.update({"ctl00$MainContent$DDLAnno": str(year),
                   "ctl00$MainContent$BtnEseguiRicercaLeggi": "Esegui ricerca leggi »"})
    p = post(f, fields)
    rows, page = list_rows(p), 1
    while f"Page${page + 1}" in p:
        page += 1
        fields = form_fields(p)
        fields.update({"__EVENTTARGET": "ctl00$MainContent$GVElenco", "__EVENTARGUMENT": f"Page${page}"})
        p = post(f, fields)
        got = list_rows(p)
        if not got:
            raise RuntimeError(f"{year}: page {page} is empty")
        rows += got
    if any(not r["number"] for r in rows):
        raise RuntimeError(f"{year}: rows with empty cells")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"year": year, "pages": page, "rows": rows}, fh, ensure_ascii=False, indent=0)
    print(year, len(rows), flush=True)


def panel(page):
    """The law panel of a Codice page, or None when the Codice holds no law."""
    i = page.find('id="MainContent_PnlDettaglio"')
    if i < 0 or 'id="MainContent_LblLegge"' not in page:
        return None
    j = page.find('id="MainContent_PnlInterventi"', i)
    return page[i:j if j > 0 else len(page)]


def fetch(args):
    f = sc.Fetcher(REGION)
    try:
        for y in YEARS:
            fetch_year(f, y)
    except sc.Blocked as e:
        print("BLOCKED", e, flush=True)
        return 1
    total = sum(len(json.load(open(raw("years", f"{y}.json")))["rows"]) for y in YEARS)
    print(f"{total} laws in the year lists", flush=True)
    os.makedirs(raw("codice"), exist_ok=True)
    found = len([n for n in os.listdir(raw("codice")) if n.endswith(".html")])
    misses, code = 0, 0
    while True:
        code += 1
        path, miss = raw("codice", f"{code:05d}.html"), raw("codice", f"{code:05d}.none")
        if os.path.exists(path):
            misses = 0
            continue
        if os.path.exists(miss):
            misses += 1
        else:
            f.cookies.clear()
            try:
                _, _, b = f.request(f"{LIST}?Codice={code}")
            except sc.Blocked as e:
                print("BLOCKED", e, flush=True)
                return 1
            pn = panel(b.decode("utf-8", errors="replace"))
            if pn is None:
                open(miss, "w").close()
                misses += 1
            else:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(pn)
                found += 1
                misses = 0
        if code % 100 == 0:
            print(f"codice {code}: {found} laws", flush=True)
        if misses >= args.stop_after and found >= total:
            break
        if misses >= args.stop_after * 4:
            break
    print(f"fetch complete: {found} law pages, last codice tried {code}", flush=True)
    return 0


# ---------------------------------------------------------------------------
# parse

def word_paragraphs(fragment):
    """Paragraph texts of a Word-HTML fragment; footnote refs become [^n] marks."""
    s = re.sub(r"<!--.*?-->", "", fragment, flags=re.S)
    s = re.sub(r"<!\[(?:if[^\]]*|endif)\]>", "", s)  # keep the list numbers Word hides in these
    s = re.sub(r"<(style|script|xml)\b.*?</\1>", "", s, flags=re.S | re.I)
    # footnote references: <a href="#_ftn3" ...>[3]</a> or with <sup>
    s = re.sub(r'<a [^>]*href="#_ftn(\d+)"[^>]*>.*?</a>', lambda m: f"{m.group(1)}", s, flags=re.S)
    s = re.sub(r'<a [^>]*href="#_edn(\d+)"[^>]*>.*?</a>', lambda m: f"e{m.group(1)}", s, flags=re.S)
    s = re.sub(r"\s+", " ", s)  # line breaks in the HTML source are spaces
    s = re.sub(r"<br[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"</(p|div|h\d|li|tr)>", "\n\n", s, flags=re.I)
    s = re.sub(r"</t[dh]>", " \t ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    paras = [sc.clean_space(p) for p in re.split(r"\n\s*\n", s)]
    return [p for p in paras if p]


def split_notes(fragment):
    """(body fragment, {n: note text}) — Word footnotes live in <div id=ftnN>."""
    notes = {}
    m = re.search(r'<div[^>]*style=[\'"]?mso-element:footnote-list', fragment)
    body = fragment
    if m:
        body, foot = fragment[:m.start()], fragment[m.start():]
        for fm in re.finditer(r'<div[^>]*id=["\']?ftn(\d+)["\']?[^>]*>(.*?)(?=<div[^>]*id=["\']?ftn\d+|$)', foot, re.S):
            t = re.sub(r'<a [^>]*href="#_ftnref\d+"[^>]*>.*?</a>', "", fm.group(2), flags=re.S)
            t = " ".join(word_paragraphs(t))
            t = re.sub("\\d+", "", t).strip()
            notes[fm.group(1)] = sc.clean_space(t)
    return body, notes


NOTE_HEAD = re.compile(r"^(?:NOTE|Note)\s*:?\s*(?=\(\d+\)|$)")
NOTE_N = re.compile(r"^\s*\((\d+)\)\s*")


def plain_notes(paras):
    """Most pages keep their notes at the end, after a heading "NOTE" (or a rule
    "_____"), as "(1) text"; the marks are "(1)" in the text. Returns (paragraphs
    with marks as \\ue000N\\ue001 and without the notes, {N: note})."""
    k = next((i for i in range(len(paras) - 1, -1, -1) if NOTE_HEAD.match(paras[i])), None)
    if k is None:
        k = next((i for i in range(len(paras) - 2, -1, -1)
                  if re.fullmatch(r"_{5,}", paras[i]) and NOTE_N.match(paras[i + 1])), None)
    if k is None:
        return paras, {}
    notes, cur = {}, None
    for p in [NOTE_HEAD.sub("", paras[k])] + paras[k + 1:]:
        for piece in p.split("\n"):
            m = NOTE_N.match(piece)
            if m:
                cur = m.group(1)
                notes[cur] = piece[m.end():]
            elif cur is not None and piece.strip():
                notes[cur] += " " + piece.strip()
    notes = {n: sc.clean_space(t) for n, t in notes.items() if t.strip()}
    body = paras[:k]
    while body and re.fullmatch(r"_{5,}", body[-1]):
        body.pop()
    # the marks: "(1)", "(2)" ... in order through the text
    joined, pos = "\x03".join(body), 0
    for n in sorted(notes, key=int):
        m = re.compile(r"\(\s*%s\s*\)" % n).search(joined, pos)
        if m is None:
            continue
        joined = joined[:m.start()] + f"\ue000{n}\ue001" + joined[m.end():]
        pos = m.start() + len(n) + 2
    return [p for p in joined.split("\x03")], notes


ART = re.compile(r"^(?:Art(?:icolo|\.)\s*(\d+)(?:\s*[-\s]?\s*(%s))?|Articolo\s+unico)\s*\.?\s*(?:[-–—]\s*)?(.*)$"
                 % sc.LATIN, re.I)
# "Legge Regionale 2 marzo 1994, n. 12", also as typed on some pages: "Legge Regionlae",
# "Legge Regionale, 24 dicembre 1994", "n, 45", "2018, 29"; and "Legge Statutaria Regionale"
HEADER = re.compile(r"Legge\s+(Statutaria\s+)?Reg\w{0,8}\s*,?\s+(\d{1,2}\s*[°º]?\s+\w+\s+\d{4})\s*,?\s*"
                    r"(?:n\s*[.,°]?\s*)?(\d+)", re.I)
MARK = re.compile("(e?\\d+)")


def parse_page(path):
    with open(path, encoding="utf-8") as f:
        fr = f.read()
    i = fr.find('id="MainContent_LblLegge"')
    fr = fr[i:]
    k = fr.find("Elenco Allegati")  # the table of attached PDFs after the text
    if k >= 0:
        fr = fr[:k]
    fr = re.sub(r"<[^>]*$", "", fr)  # a tag cut at the end of the panel
    body, notes = split_notes(fr)
    paras = word_paragraphs(body)
    if not notes:
        paras, notes = plain_notes(paras)
    lay = sc.Layout()
    for p in paras:
        plain = MARK.sub("", p).strip()
        m = ART.match(plain)
        if m and len(m.group(3) or "") < 250 and not re.match(r"^\d", (m.group(3) or "")):
            label = plain[:m.start(3)].strip(" .-–—") if m.group(3) else plain.strip(" .")
            lay.article({"n": label, "h": (m.group(3) or "").strip(" .()"), "p": [], "marks": MARK.findall(p), "line": p})
            continue
        lay.line(p, plain)
    lay.own(plain=lambda p: MARK.sub("", p).strip())
    head, arts, out = lay.head, lay.arts, []
    for a in arts:
        # a heading on its own line right after the article number
        if not a["h"] and a["p"] and not sc.COMMA_HEAD.match(MARK.sub("", a["p"][0])) \
                and len(a["p"][0]) < 200 and len(a["p"]) > 1:
            a["marks"] += MARK.findall(a["p"][0])
            a["h"] = MARK.sub("", a["p"].pop(0)).strip(" .()")
        label = sc.label_of_num(a["n"]) or "unico"
        eid = "art_" + re.sub(r"\W+", "-", label).strip("-")
        commi = sc.notes_from_marks(sc.split_commi(a["p"], eid), notes)
        x = (not commi and sc.is_repeal_text(a["h"])) or (bool(commi) and all(c.get("x") for c in commi))
        art_notes = [notes[m] for m in a["marks"] if m in notes]
        if x and not any(sc.REPEALED.search(t) for t in art_notes):
            art_notes += [t for c in commi for t in c.get("notes", []) if sc.REPEALED.search(t)][:1]
            if not art_notes and not commi and a["h"]:
                art_notes.append(a["h"])
        out.append(sc.article(eid, a["n"], a["h"], commi, x=x, notes=art_notes))
    gone = sc.gone_entries(lay.blocks, out, notes)
    headtxt = "\n".join(MARK.sub("", p) for p in head)
    law_notes = [notes[m] for p in head for m in MARK.findall(p) if m in notes]
    return headtxt, out, notes, gone, law_notes


MONTH = r"(?:gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)"
DATE_WORDS = re.compile(r"(\d{1,2})\s*[°º]?\s*(%s)\s*(\d{4})" % MONTH, re.I)
DATE_NUM = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
NUMBER = re.compile(r"\bn\s*[.,°]*\s*,?\s*(\d+)", re.I)


def header(headtxt):
    """(date, number, kind) from the heading of a page: "Legge Regionale 2 marzo 1994, n. 12",
    and as typed on some pages: "L.R. 30 dicembre 2002, n. 40", "Legge regionale del 27 novembre
    2003, n. 32", "Legge Regionale - 16/04/1974, n. 2", "gennaio1986", "Legge Regionale n. 20 del
    16 luglio 2023", "n., 21"; None when the heading has no date and number."""
    m = HEADER.search(headtxt)
    if m:
        return sc.it_date(m.group(2)), m.group(3), "legge.statutaria" if m.group(1) else "legge.regionale"
    for line in headtxt.split("\n")[:6]:
        if not re.search(r"\b(?:Legge|L\.\s*R\.)", line, re.I):
            continue
        d = DATE_WORDS.search(line)
        if d:
            date = sc.it_date(f"{d.group(1)} {d.group(2)} {d.group(3)}")
        else:
            d = DATE_NUM.search(line)
            date = f"{int(d.group(3)):04d}-{int(d.group(2)):02d}-{int(d.group(1)):02d}" if d else None
        n = NUMBER.search(line[d.end():] if d else line) or NUMBER.search(line)
        if date and n:
            return date, n.group(1), "legge.statutaria" if re.search(r"statutaria", line, re.I) else "legge.regionale"
    return None


_BULLETIN = re.compile(r"\bBol\w*t+ino\b|\bB\s?\.?\s?UR?\b", re.I)  # "B. U. Regione Basilicata", "BUR", "Bolettino"


def bulletin_day(lines):
    """The day of the bulletin that printed the act, from the line of the heading that names it; "" without one."""
    for line in lines:
        d = (DATE_WORDS.search(line) or DATE_NUM.search(line)) if _BULLETIN.search(line) else None
        if d:
            return sc.it_date(" ".join(d.groups())) if d.re is DATE_WORDS else "-".join(x.zfill(2) for x in reversed(d.groups()))
    return ""


def parse(args):
    rows = {}
    for y in YEARS:
        p = raw("years", f"{y}.json")
        if os.path.exists(p):
            for r in json.load(open(p, encoding="utf-8"))["rows"]:
                if r["date"].count("/") != 2:
                    continue  # an empty row (the old "Tutti" listing): the paged lists have none
                d, m_, yy = r["date"].split("/")
                rows[(f"{yy}-{m_}-{d}", r["number"])] = r
    recs, problems, matched = [], [], set()
    files = sorted(n for n in os.listdir(raw("codice")) if n.endswith(".html"))
    for name in files:
        code = int(name[:5])
        try:
            headtxt, arts, notes, gone, law_notes = parse_page(raw("codice", name))
        except Exception as e:
            problems.append({"codice": code, "problem": f"{type(e).__name__}: {e}"})
            continue
        got = header(headtxt)
        if not got:
            problems.append({"codice": code, "problem": "no 'Legge Regionale <data>, n. <n>' header",
                             "head": headtxt[:200]})
            continue
        date, number, kind = got
        row = rows.get((date, number))
        if row is None:
            want = "Legges" if kind == "legge.statutaria" else "Legger"
            same = [k for k in rows if k[1] == number and k[0][:4] == date[:4] and rows[k].get("type") == want]
            if len(same) == 1:
                ld = same[0][0]
                ld_iso = "-".join(reversed(ld.split("/"))) if "/" in ld else ld
                pick, why = sc.pick_date(REGION, number, ld_iso, date)
                problems.append({"codice": code, "law": number, "problem": why})
                row = rows[same[0]]
                date = pick
        if row is None:
            problems.append({"codice": code, "problem": f"law {number} of {date} not in the year lists"})
        else:
            matched.add((row["date"], row["number"]))
        testo = (row or {}).get("testo", "")
        status = {"Abrogato": "repealed", "Vigente": "live", "Originale": "live"}.get(testo, "")
        lines = [ln.strip() for ln in headtxt.split("\n") if ln.strip()]
        note = ""
        if status == "repealed":
            note = next((ln for ln in lines if re.search(r"abrogat", ln, re.I)), "") or \
                next((v for v in notes.values() if re.search(r"abrogat", v, re.I)), "") or "Abrogato (elenco del Consiglio)"
        coordinated = bool(re.search(r"testo\s+(aggiornato|coordinato)", headtxt, re.I)) or testo == "Vigente"
        # "TESTO AGGIORNATO E COORDINATO CON: L.R. 13 gennaio 1993, n. 1; ... L.R. 21 dicembre 2012, n. 35."
        cm = re.search(r"testo\s+aggiornato\s+e\s+coordinato\s+con\b(.*)", headtxt, re.I | re.S)
        amend = [d for d in (sc.it_date(x) for x in re.findall(r"\d{1,2}\s*[°º]?\s+[a-zà-ù]+\s+\d{4}",
                                                                  cm.group(1)[:3000] if cm else "", re.I)) if d]
        title = (row or {}).get("title") or ""
        title = re.sub(r"^Legge\s+Regionale\s+\d{1,2}\s*[°º]?\s+\w+\s+\d{4}\s*,?\s*n\.\s*\d+\s*[-–—]?\s*", "", title, flags=re.I)
        title = re.sub(r"\s*\(\d{1,3}\)?\s*$", "", title)  # a note mark copied from the page: "... ENTI LOCALI (4"
        recs.append(sc.law_record(
            REGION, date=date, number=number, title=title, source=f"{LIST}?Codice={code}", kind=kind,
            parts=[dict({"name": "", "articles": arts}, **({"gone": gone} if gone else {}))], status=status,
            status_note=note or ("" if status else "stato non indicato: legge assente dagli elenchi per anno"),
            pub=bulletin_day(lines), version=max(amend) if amend else "",
            extra={"text": {"Vigente": "vigente (coordinato)", "Originale": "originale (elenco: Testo = Originale)",
                            "Abrogato": "abrogato"}.get(testo, "coordinato" if coordinated else ""),
                   "codice": code, "notes": law_notes}))
        if not arts and status != "repealed":
            problems.append({"codice": code, "problem": "no articles found"})
    # a law may sit on more than one page (an older and a newer coordinated text):
    # keep the page with the latest text (version date, then the higher code), name the others
    by_key = {}
    for r in recs:
        by_key.setdefault(r["key"], []).append(r)
    recs = []
    for key, rs in by_key.items():
        rs.sort(key=lambda r: (r["version"] or "", r["codice"]))
        keep = rs[-1]
        if len(rs) > 1:
            keep["other_pages"] = [f"{LIST}?Codice={r['codice']}" for r in rs[:-1]]
            problems.append({"law": key, "problem": f"on {len(rs)} pages: kept Codice={keep['codice']}",
                             "others": [r["codice"] for r in rs[:-1]]})
        recs.append(keep)
    missing = [r for k, r in rows.items() if (r["date"], r["number"]) not in matched]
    for r in missing:
        problems.append({"law": f"{r['number']} del {r['date']}", "problem": "in the year list, no text page found",
                         "testo": r["testo"]})
        d, m_, yy = r["date"].split("/")
        status = {"Abrogato": "repealed", "Vigente": "live", "Originale": "live"}.get(r["testo"], "")
        title = re.sub(r"^Legge\s+Regionale\s+\d{1,2}\s*[°º]?\s+\w+\s+\d{4}\s*,?\s*n\.\s*\d+\s*[-–—]?\s*", "",
                       r["title"], flags=re.I)
        recs.append(sc.law_record(
            REGION, date=f"{yy}-{m_}-{d}", number=r["number"], title=title, source=f"{LIST} (elenco {yy})",
            kind="legge.statutaria" if r.get("type") == "Legges" else "legge.regionale",
            parts=[{"name": "", "articles": []}], status=status,
            status_note="testo non trovato nella banca dati: solo nell'elenco per anno (Testo = " + r["testo"] + ")",
            extra={"text": "", "codice": None, "notes": []}))
    # regulations the region's own banca dati lacks: those the Gazzetta Ufficiale republished
    import gu_regolamenti
    recs += gu_regolamenti.records(REGION, problems, have={r["key"] for r in recs})
    out = sc.write_model(REGION, recs)
    s = sc.summary(recs)
    s["in_year_lists"] = len(rows)
    s["problems"] = problems
    with open(raw("parse-report.json"), "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)
    print(out, json.dumps({k: v for k, v in s.items() if k != "problems"}), len(problems), "problems")


def sources(args):
    years = {}
    for y in YEARS:
        p = raw("years", f"{y}.json")
        if os.path.exists(p):
            years[str(y)] = {"laws": len(json.load(open(p))["rows"]), **sc.file_digest(p)}
    info = {
        "region": REGION, "issuer": sc.ISSUER[REGION], "site": LIST, "license": LICENSE,
        "attribution": "Fonte: Consiglio regionale della Basilicata, banca dati Leggi Regionali",
        "bulk": None,
        "year_lists": {"how": "POST search by Anno, then the pager (Page$2, Page$3, ...)", "years": years},
        "per_law": {"page": f"{LIST}?Codice=<n> (only the law panel is kept)"},
        "text": "testo vigente coordinato (Testo = Vigente), originale (Originale) o abrogato; "
                "'version' is the date of the last law named in \"TESTO AGGIORNATO E COORDINATO CON: ...\"",
    }
    print(sc.write_sources(REGION, info))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fetch")
    p.add_argument("--stop-after", type=int, default=50, help="consecutive empty Codici before stopping")
    sub.add_parser("parse")
    sub.add_parser("sources")
    args = ap.parse_args()
    return {"fetch": fetch, "parse": parse, "sources": sources}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
