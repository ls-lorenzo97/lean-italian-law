"""Puglia: "Bussola Normativa", the Consiglio regionale's banca dati of leggi and regolamenti.

  python3 -I tools/regions/puglia.py fetch      # search every year, then every act's latest text
  python3 -I tools/regions/puglia.py burp       # BURP dates where the record's Anno and Data disagree
  python3 -I tools/regions/puglia.py convert    # -> data/model/regions/puglia.jsonl.gz

Source: https://bussolanormativa.consiglio.puglia.it/public/Leges/
  search: RicercaSemplice.aspx (ASP.NET form: Leggi + Regolamenti, one year), then the result
          pages by postback (20 acts a page)
  act:    LeggeNavscroll.aspx?id=<id>   the version the search links to (the latest); the page
          gives year, number, date, "Abrogato" Sì/No, the list of versions ("Vigenze"), the BURP
          link and the text, with one anchor per article (<a class="articolo" name="art1">).
The site says "La presente Banca Dati non riveste carattere di ufficialità" and states no licence.

A few records give a "Data" whose year is not the record's "Anno" (L.R. 2020 n. 35 has Data
01/01/2021, and its page heading reads "1 gennaio 2020"). For those only, the step "burp" reads
the head of the act in the official Bollettino (the PDF the record links to, through the
poppler tool pdftotext) and keeps it in puglia_burp_dates.json, which is in the repository so
that "convert" needs nothing but the standard library.
"""
import argparse
import html as htmlmod
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cs_common as C  # noqa: E402

REGION = "puglia"
BASE = "https://bussolanormativa.consiglio.puglia.it/public/Leges/"
ACT = BASE + "LeggeNavscroll.aspx?id={id}"
FIRST_YEAR, LAST_YEAR = 1972, 2026
P = "ctl00$ContentPlaceHolder1$"
BURP_DATES = os.path.join(HERE, "puglia_burp_dates.json")


def hidden(t: str) -> dict:
    return {m.group(1): htmlmod.unescape(m.group(2))
            for m in re.finditer(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', t)}


_ROW = re.compile(r'<th scope="row" class="w-6">(\d+)</th>\s*<td class="w-8">([^<]*)</td>\s*<td[^>]*>([^<]*)</td>\s*'
                  r'<td[^>]*>([^<]*)</td>\s*<td class="w-10">([^<]*)</td>\s*<td[^>]*><a[^>]*href="LeggeNavscroll\.aspx\?id=(\d+)">'
                  r'(.*?)</a>.*?</td>\s*(<td[^>]*>\s*(?:<svg.*?</svg>)?\s*</td>)', re.S)


def parse_results(t: str) -> list:
    out = []
    for m in _ROW.finditer(t):
        out.append({"year": int(m.group(1)), "number": m.group(2).strip(), "date": m.group(3).strip(),
                    "version": m.group(4).strip(), "kind": m.group(5).strip(), "id": int(m.group(6)),
                    "title": " ".join(htmlmod.unescape(re.sub(r"<[^>]+>", " ", m.group(7))).split()),
                    "abrogated_icon": "it-check-circle" in m.group(8)})
    return out


def search_year(http, year: int) -> list:
    """Every act of a year, page by page. Pages are saved to list/<year>_<n>.html."""
    d = os.path.join(http.dir, "list")
    os.makedirs(d, exist_ok=True)
    done = os.path.join(d, f"{year}.json")
    if os.path.exists(done):
        with open(done) as f:
            return json.load(f)
    http.jar.clear()
    r = http.get(BASE + "RicercaSemplice.aspx")
    form = hidden(r.text)
    form.update({P + "Leggi": "L", P + "Regolamenti": "R", P + "txttitolotesto": "", P + "numeroAtto": "",
                 P + "cmbAnno": str(year), P + "deAtto": "", P + "btnInvia": "Avvia la Ricerca"})
    r = http.post(BASE + "RicercaSemplice.aspx", data=form)
    rows, page = [], 1
    while True:
        with open(os.path.join(d, f"{year}_{page:02d}.html"), "w", encoding="utf-8") as f:
            f.write(r.text)
        got = parse_results(r.text)
        rows.extend(got)
        links = set(re.findall(r"__doPostBack\(&#39;ctl00\$ContentPlaceHolder1\$Link(\d+)&#39;", r.text))
        if str(page + 1) not in links or not got:
            break
        form = hidden(r.text)
        form.update({"__EVENTTARGET": f"{P}Link{page + 1}", "__EVENTARGUMENT": ""})
        r = http.post(BASE + "RisultatiRicerca.aspx", data=form)
        page += 1
    with open(done, "w") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    return rows


def fetch(args):
    http = C.Http(REGION)
    index = {}
    for year in range(FIRST_YEAR, LAST_YEAR + 1):
        rows = search_year(http, year)
        for row in rows:
            index[str(row["id"])] = row
        print(f"{year}: {len(rows)} acts", flush=True)
    with open(os.path.join(http.dir, "index.json"), "w") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    ids = sorted(index, key=int)
    for k, i in enumerate(ids):
        http.cached(f"acts/{i}.html", ACT.format(id=i))
        if k % 100 == 0:
            print(f"acts {k}/{len(ids)}", flush=True)
    print("done", flush=True)


# ---------------------------------------------------------------------------------------------
# convert

_ANCHOR = re.compile(r'(?:<center>\s*)?<a href="#" class="articolo" description="([^"]*)" name="([^"]*)"[^>]*>.*?</a>(?:\s*</center>)?',
                     re.I | re.S)


def _span(doc, ident):
    return C.squash(C.find(doc, id="ContentPlaceHolder1_" + ident))


# a note marker, put in the text where the source has <sup class="note">(3)</sup>
_PMARK = re.compile(r"\s?\ue000(\w+)\ue001")


def _unmark(t: str) -> str:
    return re.sub("\ue000(\\w+)\ue001", r"(\1)", t)


def _notes_and_marks(frag) -> dict:
    """Take the note boxes out of a fragment ({"3": text}) and turn the markers into _PMARK."""
    notes = {}
    for box in C.find_all(frag, cls="contenitorenote"):
        for n in C.find_all(box, cls="nota") or [box]:
            t = C.squash(n)
            m = C.NOTE_ITEM.match(t)
            if m:
                notes[m.group(1)] = m.group(2).strip()
            elif t:
                notes.setdefault("", t)
        C.drop(box)
    for sup in C.find_all(frag, tag="sup", cls="note"):
        m = re.search(r"\((\w+)\)", C.text_content(sup))
        i = sup.parent.kids.index(sup)
        sup.parent.kids[i] = f" \ue000{m.group(1)}\ue001 " if m else ""
    return notes


def one_print(parts: list) -> list:
    """Two pages (l.r. 40/2016, l.r. 51/2021) print the law, its annex, then the whole law again in its
    first wording and the annex again. An annex that ends with the law's own run of articles, the
    same numbers with the same headings, ends with that second print: it is left out, and so is
    the annex printed again after it."""
    def run(articles):  # a heading may carry a mark, "(\u2022)"
        return [(a["n"], re.findall(r"\w+", _unmark(a["h"]))) for a in articles]

    def text(part):
        return part["name"], [c["t"] for a in part["articles"] for c in a["c"]]

    law = parts[0]["articles"]
    out, again = [parts[0]], False
    for part in parts[1:]:
        if len(law) > 2 and run(part["articles"][-len(law):]) == run(law):
            part["articles"] = part["articles"][:-len(law)]
            again = True
        if not (again and text(part) in [text(p) for p in out[1:]]):
            out.append(part)
    return out


def parse_act(raw: bytes) -> dict:
    s = raw.decode("utf-8", errors="replace")
    doc = C.parse_html(s)
    meta = {k: _span(doc, "lbl" + k) for k in ("Anno", "Numero", "Data", "Abrogato", "Materia", "Note")}
    burp_a = C.find(doc, tag="a", id="ContentPlaceHolder1_lblBURPLink")
    burp = burp_a.attrs.get("href", "") if burp_a is not None else ""
    vig = []
    table = C.find(doc, tag="table", id="ContentPlaceHolder1_tVigenze")
    for tr in (C.find_all(table, tag="tr") if table is not None else []):
        cells = [C.squash(c) for c in tr.kids if not isinstance(c, str) and c.tag in ("th", "td")]
        a = C.find(tr, tag="a")
        idm = re.search(r"id=(\d+)", a.attrs.get("href", "")) if a is not None else None
        vig.append({"label": cells[0] if cells else "", "date": cells[1] if len(cells) > 1 else "",
                    "id": int(idm.group(1)) if idm else None})
    m = re.search(r'<span id="ContentPlaceHolder1_lblTesto">(.*?)</span>\s*</div>\s*</td>', s, re.S)
    text_html = m.group(1) if m else ""
    pieces = _ANCHOR.split(text_html)
    # pieces: [before, desc1, name1, seg1, desc2, name2, seg2, ...]
    head = C.tree(pieces[0])
    notes = _notes_and_marks(head)
    segs = []
    for k in range(1, len(pieces), 3):
        frag = C.tree(pieces[k + 2])
        notes.update(_notes_and_marks(frag))  # numbered through the act: a note follows its article
        segs.append((" ".join(htmlmod.unescape(pieces[k]).split()), pieces[k + 1], frag))
    parts = [{"name": "", "articles": []}]
    skipped = []
    for desc, name, frag in segs:
        heading = ""
        lead = []
        t = C.find(frag, tag="p", cls="titoloArt")
        if t is not None:
            hb = C.blocks_of(t)
            C.drop(t)
            heading = hb[0]["t"] if hb else ""
            lead = hb[1:]
            # some pages put the article's text inside the heading paragraph:
            # "(Risanamento delle acque)Per la realizzazione ...", "Personale ... profughi.[Il personale ..."
            m = re.match(r"^\s*((?:\ue000\w+\ue001\s*)*\([^()]*(?:\([^()]*\)[^()]*)*\)(?:\s*\ue000\w+\ue001)*)\s*(\S.*)$", heading, re.S)
            if not m:
                m = re.match(r"^(.{3,250}?[.:])\s*(\[.*)$", heading, re.S)
            if m:
                heading = m.group(1)
                lead = [{"t": m.group(2), "r": [], "cls": ""}] + lead
            elif len(heading) > 300:
                lead = [{"t": heading, "r": hb[0]["r"], "cls": ""}] + lead
                heading = ""
        blocks = lead + C.blocks_of(frag)
        h = C.art_head(desc)
        if h:
            label, rest = h
            more = C.heading_lines(heading, blocks)
            heading = " ".join([heading, *(b["t"].strip() for b in blocks[:more])]).strip()
            blocks = blocks[more:]
            hm = _PMARK.findall(heading)
            heading = _PMARK.sub("", heading).strip()
            if re.match(r"^\(.*\)\.?$", heading) and heading.count("(") == 1:
                heading = heading.strip(".")[1:-1].strip()
            a = C.article(label, desc + "".join(f" \ue000{x}\ue001" for x in hm), heading or rest, blocks)
            C.apply_notes([a], notes, mark=_PMARK)
            C.bracketed(a, a.get("notes", []) + [n for c in a["c"] for n in c.get("notes", [])])
            parts[-1]["articles"].append(a)
        elif re.match(r"^(allegat|tabell|prospett|annesso)", desc, re.I):
            parts.append({"name": desc, "articles": []})
            if blocks:
                a = C.text_part(blocks, heading=_PMARK.sub("", heading).strip())
                C.apply_notes([a], notes, mark=_PMARK)
                parts[-1]["articles"].append(a)
        else:
            skipped.append(desc)
    parts = one_print(parts)
    for part in parts:  # markers whose note the page does not have: back to the source's "(N)"
        for a in part["articles"]:
            a["n"], a["h"] = _unmark(a["n"]), _unmark(a["h"])
            if a.get("note"):
                a["note"] = _unmark(a["note"])
            for c in a["c"]:
                c["t"] = _unmark(c["t"])  # same length: the ref spans stay in place
    tb = [b["t"] for b in C.blocks_of(head)]
    law_marks = [x for t in tb for x in _PMARK.findall(t)]
    tb = [_PMARK.sub("", t).strip() for t in tb]
    title = " ".join(tb[1:]) if len(tb) > 1 else " ".join(tb)
    law_notes = [notes[x] for x in dict.fromkeys(law_marks) if x in notes]
    return {"meta": meta, "burp": burp, "vigenze": vig, "parts": parts,
            "skipped": skipped, "title_text": title, "law_notes": law_notes}


_LAW_GONE = re.compile(r"^\W*(?:La\s+)?(?:presente\s+)?(?:Legge|Regolamento|L\.\s*R\.)\b[^.]{0,40}?\babrogat", re.I)


def _conflicts(raw: str, index: dict):
    """(id, parsed act) of the records whose Data is not in their Anno."""
    for aid in sorted(index, key=int):
        path = os.path.join(raw, "acts", f"{aid}.html")
        if not os.path.exists(path):
            continue
        with open(path, "rb") as f:
            p = parse_act(f.read())
        date = C.it_date(p["meta"]["Data"]) or ""
        if p["meta"]["Anno"].strip() and date and not date.startswith(p["meta"]["Anno"].strip()):
            yield aid, p


_BURP_HEAD = re.compile(r"(LEGGE|REGOLAMENTO)\s+REGIONALE\s+(\d{1,2})\s*[°º]?\s+([a-zA-Z]+)\s+(\d{4})\s*,?\s*n\.\s*(\d+)", re.I)


def burp(args):
    """The date of each conflicting record as the BURP prints it at the head of the act."""
    import hashlib
    import shutil
    import subprocess
    if not shutil.which("pdftotext"):
        sys.exit("pdftotext (poppler) is needed for this step only; puglia_burp_dates.json is in the repository")
    raw = os.path.join(C.RAW, REGION)
    with open(os.path.join(raw, "index.json")) as f:
        index = json.load(f)
    http = C.Http(REGION)
    out = {}
    for aid, p in _conflicts(raw, index):
        number = p["meta"]["Numero"] or index[aid]["number"]
        entry = {"anno": p["meta"]["Anno"], "data": p["meta"]["Data"], "number": number, "burp": p["burp"]}
        if not p["burp"]:
            out[aid] = {**entry, "date": "", "problem": "no BURP link"}
            continue
        pdf = http.cached(f"burp/{aid}.pdf", p["burp"])
        path = os.path.join(raw, "burp", f"{aid}.pdf")
        text = subprocess.run(["pdftotext", "-l", "3", path, "-"], capture_output=True, text=True, check=True).stdout
        heads = [m for m in _BURP_HEAD.finditer(text) if m.group(5) == str(number)]
        date = C.it_date(" ".join(heads[0].group(2, 3, 4))) if heads else ""
        out[aid] = {**entry, "date": date or "", "head": " ".join(heads[0].group(0).split()) if heads else "",
                    "sha256": hashlib.sha256(pdf).hexdigest()}
        if not date:
            out[aid]["problem"] = "no act head with this number in the first pages of the BURP"
        print(aid, out[aid].get("head") or out[aid].get("problem"))
    with open(BURP_DATES, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def convert(args):
    raw = os.path.join(C.RAW, REGION)
    with open(os.path.join(raw, "index.json")) as f:
        index = json.load(f)
    laws, problems = [], []
    burp_dates = {}
    if os.path.exists(BURP_DATES):
        with open(BURP_DATES, encoding="utf-8") as f:
            burp_dates = json.load(f)
    for aid, row in sorted(index.items(), key=lambda kv: int(kv[0])):
        path = os.path.join(raw, "acts", f"{aid}.html")
        if not os.path.exists(path):
            problems.append({"id": aid, "problem": "not downloaded"})
            continue
        with open(path, "rb") as f:
            p = parse_act(f.read())
        kind = "regolamento.regionale" if row["kind"].lower().startswith("regol") else "legge.regionale"
        title_m = re.match(r"^(?:Legge|Regolamento)\s+Regionale\s+(\d{1,2}\s*[°º]?\s+\w+\s+\d{4}),?\s*n\.?\s*(\d+)",
                           p["title_text"] or "", re.I)
        date = C.it_date(p["meta"]["Data"]) or C.it_date(row["date"]) or ""
        number = p["meta"]["Numero"] or row["number"]
        if not date or not number:
            problems.append({"id": aid, "problem": "no date or number"})
            continue
        ab = p["meta"]["Abrogato"].strip().lower()
        status = "repealed" if ab in ("si", "sì", "yes") else ("live" if ab == "no" else "")
        arts = [a for part in p["parts"] for a in part["articles"]]
        all_gone = bool(arts) and all(a.get("x") for a in arts)
        law_gone = [n for n in p["law_notes"] if _LAW_GONE.match(n)]
        if status == "live" and (all_gone or law_gone):
            # the field says "No" but the source's own notes repeal the law, or every article
            status = "repealed"
        own = next((v for v in p["vigenze"] if v["id"] == int(aid)), None)
        laws.append({
            "key": C.law_key(kind, REGION, date, number), "issuer": "regione." + REGION, "kind": kind,
            "date": date, "number": number, "title": row["title"], "pub": "",
            "version": C.it_date(own["date"]) if own and C.it_date(own["date"]) else C.it_date(row["version"]) or "",
            "status": status, "status_field": p["meta"]["Abrogato"],
            "status_note": " ".join(x for x in [p["meta"]["Note"]] + p["law_notes"] if x)
                           + ((" [Abrogato: " + p["meta"]["Abrogato"] + " nella scheda; "
                               + ("nota sul titolo: " + law_gone[0] if law_gone else
                                  "tutti gli articoli abrogati nelle note: " + (arts[0].get("note") or "")) + "]")
                              if (all_gone or law_gone) and ab == "no" else ""),
            "source": ACT.format(id=aid), "parts": p["parts"],
            "versions": [{"label": v["label"], "date": C.it_date(v["date"]) or v["date"], "id": v["id"]} for v in p["vigenze"]],
            "burp": p["burp"]})
        if p["meta"]["Anno"].strip() and not date.startswith(p["meta"]["Anno"].strip()):
            # the record's year and date disagree (Anno 2020, Data 01/01/2021): the date is the
            # one the BURP prints at the head of the act; without it the record's Data stays
            law = laws[-1]
            law["date_conflict"] = f"Anno {p['meta']['Anno']}, Data {p['meta']['Data']}"
            fixed = burp_dates.get(aid, {})
            if fixed.get("date") and str(fixed.get("number")) == str(number):
                law["date"], law["date_source"] = fixed["date"], "BURP: " + fixed["head"]
                law["key"] = C.law_key(kind, REGION, law["date"], number)
                problems.append({"id": aid, "problem": f"date_conflict: {law['date_conflict']}; "
                                                       f"date from the BURP, {fixed['head']}"})
            else:
                problems.append({"id": aid, "problem": "date_conflict: " + law["date_conflict"] + "; kept as given"})
        if title_m and C.it_date(title_m.group(1)) and C.it_date(title_m.group(1)) != date:
            laws[-1]["date_in_text"] = C.it_date(title_m.group(1))
    # one law listed twice (two "Vigente" pages): keep the page with text, else the later id
    by_key = {}
    for law in laws:
        by_key.setdefault(law["key"], []).append(law)
    kept = []
    for key, group in by_key.items():
        group.sort(key=lambda l: (bool(any(p["articles"] for p in l["parts"])), int(l["source"].rsplit("=", 1)[1])),
                   reverse=True)
        if len(group) > 1:
            group[0]["also_sources"] = [l["source"] for l in group[1:]]
            problems.append({"id": key, "problem": "listed twice; kept " + group[0]["source"].rsplit("=", 1)[1]})
        kept.append(group[0])
    laws = kept
    path = C.write_model(REGION, laws, args.out)
    print(f"{len(laws)} acts -> {path}; {len(problems)} problems")
    return laws, problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["fetch", "burp", "convert"])
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.step == "fetch":
        fetch(args)
    elif args.step == "burp":
        burp(args)
    else:
        convert(args)


if __name__ == "__main__":
    main()
