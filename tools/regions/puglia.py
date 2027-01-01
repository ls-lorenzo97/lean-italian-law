"""Puglia: "Bussola Normativa", the Consiglio regionale's banca dati of leggi and regolamenti.

  python3 -I tools/regions/puglia.py fetch      # search every year, then every act's latest text
  python3 -I tools/regions/puglia.py burp       # the day of each act and of the issue that prints it, from the BURP
  python3 -I tools/regions/puglia.py convert    # -> data/model/regions/puglia.jsonl.gz

Source: https://bussolanormativa.consiglio.puglia.it/public/Leges/
  search: RicercaSemplice.aspx (ASP.NET form: Leggi + Regolamenti, one year), then the result
          pages by postback (20 acts a page)
  act:    LeggeNavscroll.aspx?id=<id>   the version the search links to (the latest); the page
          gives year, number, date, "Abrogato" Sì/No, the list of versions ("Vigenze"), the BURP
          link and the text, with one anchor per article (<a class="articolo" name="art1">).
The site says "La presente Banca Dati non riveste carattere di ufficialità" and states no licence.

The record's "Data" is often not the day of the act: it is that of the bulletin, or of the entry
into force (L.R. 38/2016 is of 12 December, Data says the 14th), and a few times it is not even in
the record's "Anno" (L.R. 2020 n. 35 has Data 01/01/2021). The step "burp" reads the head of each
act in the official Bollettino (the PDF the record links to, through the poppler tool pdftotext)
and keeps in puglia_burp_dates.json the acts for which it gives another day, and in
puglia_burp_issues.json the day of the issue, which is that of the act's publication. Both files are
in the repository, so that "convert" needs nothing but the standard library.
"""
import argparse
import datetime
import html as htmlmod
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cs_common as C  # noqa: E402
from regions.region_keys import with_key  # noqa: E402

REGION = "puglia"
BASE = "https://bussolanormativa.consiglio.puglia.it/public/Leges/"
ACT = BASE + "LeggeNavscroll.aspx?id={id}"
FIRST_YEAR, LAST_YEAR = 1972, 2026
P = "ctl00$ContentPlaceHolder1$"
BURP_DATES = os.path.join(HERE, "puglia_burp_dates.json")
BURP_ISSUES = os.path.join(HERE, "puglia_burp_issues.json")
BURP_SITE = "burp.regione.puglia.it"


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


_SIGN = re.compile(r"\(\s*(\w+|•+)\s*\)")  # the mark of a note: "(3)"; "(•)" is another note's in each article
_DOTS = re.compile(r"\(\s*(•+)\s*\)")
_DOTS_AT_THE_END = re.compile(rf"(?:\s*{_DOTS.pattern})+\s*$")


def _notes_and_marks(frag, place: int = 0) -> tuple:
    """Take the note boxes out of a fragment and turn the markers into _PMARK: the notes ({"3": text}), and those whose mark stands
    nowhere in it. Notes with the same mark of dots follow the order of the marks where they are as many; a single one is every such
    mark's. place: the number of the fragment, for the names of these notes in the act."""
    notes, dots = {}, {}
    for box in C.find_all(frag, cls="contenitorenote"):
        for n in C.find_all(box, cls="nota") or [box]:
            t = C.squash(n)
            m = _SIGN.match(t)
            text = t[m.end():].strip() if m else t
            if m and "•" in m[1]:
                dots.setdefault(m[1], []).append(text)
            elif text:
                notes[m[1] if m else ""] = text
        C.drop(box)

    def signs(k) -> list:  # the marks in a text; in a <sup> also "11" and "••)", without parentheses, where the article has the note
        if isinstance(k, str):
            return _DOTS.findall(k)
        t = C.text_content(k)
        alone = re.sub(r"[^\w•]", "", t)
        return _SIGN.findall(t) or [alone] * (alone in notes or alone in dots)

    spots = []

    def look(node):
        for i, k in enumerate(node.kids):
            if isinstance(k, str) or k.tag == "sup":
                spots.append((node, i, signs(k)))
            else:
                look(k)

    look(frag)
    every = [x for _, _, found in spots for x in found]
    told = {x: 0 for x, texts in dots.items() if every.count(x) and len(texts) in (1, every.count(x))}

    def put(x) -> str:
        if "•" in x:
            if x not in told:
                return ""
            name = f"{place}x{len(x)}x{told[x]}"
            notes[name] = dots[x][told[x] % len(dots[x])]
            told[x] += 1
            x = name
        return f" \ue000{x}\ue001 "

    for node, i, found in spots:
        k = node.kids[i]
        if isinstance(k, str):
            node.kids[i] = _DOTS.sub(lambda m: put(m[1]) if m[1] in dots else m[0], k)
        elif found or k.has("note"):
            node.kids[i] = "".join(map(put, found))
    return notes, [n for x, texts in dots.items() if x not in told for n in texts]


def _marks_alone(blocks: list) -> int:
    """How many blocks, from the first, hold nothing but marks of notes: these are the article's, whose heading they follow."""
    return next((i for i, b in enumerate(blocks) if _PMARK.sub("", b["t"]).strip()), len(blocks))


_NO_ART = re.compile(r"(\d+)?\s*(bis|ter|quarter|quorter|quater|quinquies|quinques|sexies|septies|octies|novies|nonies|decies)(?:\s+1)?", re.I)
_MISSPELT = {"quarter": "quater", "quorter": "quater", "quinques": "quinquies"}


def _head(desc: str, articles: list):
    """(label, rest, what is printed) when a division is an article: "Art. 7 bis (Oggetto)"; some have no "Art.": "7 bis", or "bis 1",
    whose number is that of the article before it."""
    if h := C.art_head(desc):
        return *h, desc
    m = _NO_ART.fullmatch(desc)
    number = m and (m[1] or articles and articles[-1]["d"][0])
    if number:
        label = f"{number} {_MISSPELT.get(m[2].lower(), m[2].lower())}"
        return label, "", "Art. " + label


_PREAMBLE = re.compile(r"\W*(?:(?:il\s+)?presidente|vist[aeio])\b", re.I)
_ENACTS = re.compile(r"\bemana\b|^\W*(?:il\s+)?(?:seguente\s+)?regolamento\W*$", re.I)


def _own_text(blocks: list) -> list:
    """The blocks of a division with no article, without the preamble that may open it ("Visto l'art. 121 ... EMANA il seguente Regolamento:")."""
    if not blocks or not _PREAMBLE.match(blocks[0]["t"]):
        return blocks
    return blocks[max((i + 1 for i, b in enumerate(blocks[:15]) if _ENACTS.search(b["t"])), default=len(blocks)):]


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


# a note, on whatever article it stands, that says that the act itself was repealed
_ACT_GONE = re.compile(r"\W*(?:(?:il|la)\s+presente\s+)?(?:legge|regolamento)\s+(?:è\s+)?(?:stat[oa]\s+|da\s+considerarsi\s+)?(?:implicitamente\s+)?abrogat", re.I)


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
    m = re.search(r'<span id="ContentPlaceHolder1_lblTesto">(.*)</span>\s*</div>\s*</td>', s, re.S)  # to the last: a table in the text can end a cell so
    text_html = m.group(1) if m else ""
    pieces = _ANCHOR.split(text_html)
    # pieces: [before, desc1, name1, seg1, desc2, name2, seg2, ...]
    head = C.tree(pieces[0])
    notes, law_notes = _notes_and_marks(head)
    segs = []
    for k in range(1, len(pieces), 3):
        frag = C.tree(pieces[k + 2])
        more, loose = _notes_and_marks(frag, k)
        notes.update(more)  # numbered through the act: a note follows its article
        segs.append((" ".join(htmlmod.unescape(pieces[k]).split()), loose, frag))
    act_gone = any(_ACT_GONE.match(n) for n in (*notes.values(), *(n for _, loose, _ in segs for n in loose)))
    parts = [{"name": "", "articles": []}]
    skipped, other = [], []
    for desc, loose, frag in segs:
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
        h = _head(desc, parts[-1]["articles"])
        if h:
            label, rest, printed = h
            blocks = C.with_points(C.cut_structure(blocks)[0])  # the heading of the next title stands under the article before it
            for lines in (_marks_alone, lambda rest: C.heading_lines(_PMARK.sub("", heading).strip(), rest), _marks_alone):
                more = lines(blocks)
                heading = " ".join([heading, *(b["t"].strip() for b in blocks[:more])]).strip()
                blocks = blocks[more:]
            hm = _PMARK.findall(heading)
            heading = _PMARK.sub("", heading).strip()
            if re.match(r"^\(.*\)\.?$", heading) and heading.count("(") == 1:
                heading = heading.strip(".")[1:-1].strip()
            a = C.article(label, printed + "".join(f" \ue000{x}\ue001" for x in hm), heading or rest, blocks)
            a.update({"notes": loose} if loose else {})
            C.apply_notes([a], notes, mark=_PMARK)
            C.bracketed(a, a.get("notes", []) + [n for c in a["c"] for n in c.get("notes", [])], act_gone=act_gone)
            parts[-1]["articles"].append(a)
        elif re.match(r"^(allegat|tabell|prospett|annesso)", desc, re.I):
            parts.append({"name": desc, "articles": []})
            if blocks:
                a = C.text_part(blocks, heading=_PMARK.sub("", heading).strip())
                a.update({"notes": loose} if loose else {})
                C.apply_notes([a], notes, mark=_PMARK)
                parts[-1]["articles"].append(a)
        else:
            skipped.append(desc)
            other.append((blocks, loose))
    closing = [t for desc, (blocks, _) in zip(skipped, other) if desc.lower() == "disposizioni finali"
               for t in (_PMARK.sub("", b["t"]).strip() for b in blocks) if "vigore" in t or "urgente" in t]
    no_heads = False
    if not parts[0]["articles"]:  # an act with no article: its text stands in the other divisions
        for desc, (blocks, loose) in zip(skipped, other):
            if not re.match(r"\W*(?:indice|sommario|disposizioni finali)\b", desc, re.I) and (blocks := _own_text(blocks)):
                a = C.text_part(blocks, eid="text" + (f"_{len(parts[0]['articles']) + 1}" if parts[0]["articles"] else ""))
                a.update({"notes": loose} if loose else {})
                C.apply_notes([a], notes, mark=_PMARK)
                C.bracketed(a, a.get("notes", []) + [n for c in a["c"] for n in c.get("notes", [])], act_gone=act_gone)
                parts[0]["articles"].append(a)
                no_heads = True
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
    law_notes = [notes[x] for x in dict.fromkeys(law_marks) if x in notes] + law_notes
    return {"meta": meta, "burp": burp, "vigenze": vig, "parts": parts,
            "closing": closing, "skipped": skipped, "title_text": title, "law_notes": law_notes, "no_heads": no_heads}


_LAW_GONE = re.compile(r"^\W*(?:La\s+)?(?:presente\s+)?(?:Legge|Regolamento|L\.\s*R\.)\b[^.]{0,40}?\babrogat", re.I)


def law_gone(notes: list, number: str, date: str) -> list:
    """The notes on the title that say the act is repealed. One that names the act it speaks of names this one: under r.r.
    3/2011 "La legge 11/2003 è stata abrogata dalla l.r. 24/2015" tells of another."""
    out = []
    for note in notes:
        m = _LAW_GONE.match(note)
        named = m and re.search(r"\b(\d+)/(\d{2,4})\b", m.group())
        if m and (not named or named[1] == str(number) and date[:4].endswith(named[2])):
            out.append(note)
    return out


_BURP_HEAD = re.compile(r"(LEGGE(?=\s+REGIONALE)|REGOLAMENTO)(?:\s+REGIONALE)?,?\s+(\d{1,2})\s*[°º]?\s*([a-zA-Z]+)\s+(\d{4})\s*,?\s*n\.\s*(\d+)", re.I)


def burp_day(text: str, kind: str, number: str, year: str):
    """(day, heading) of the act as the BURP prints it at its head, or None if these pages do not have it."""
    for m in _BURP_HEAD.finditer(text):
        day = C.it_date(" ".join(m.group(2, 3, 4)))
        if day and m.group(5) == str(number) and m.group(4) == str(year) and kind.startswith(m.group(1).lower()):
            return day, " ".join(m.group(0).split())
    return None


_BURP_PAGE = re.compile(r"Bollet\w{1,3}no\s+Uf\w{1,3}ciale\s+della\s+Regione\s+Puglia\b[^\n]{0,60}?\bdel\s+(\d{1,2}[-/]\d{1,2}[-/]\d{4})", re.I)


def issue_day(text: str, date: str) -> str:
    """The day of the BURP's issue, as its pages have it at their head, or "" where they do not or the link leads to
    another issue than the act's: one from before the act, or from more than 45 days after it (l.r. 36/2014, of 1
    August, came out on the 8th, and the link leads to the issue of 18 September that prints it again)."""
    m = _BURP_PAGE.search(text)
    day = C.it_date(m.group(1)) if m else None
    return day if day and 0 <= (datetime.date.fromisoformat(day) - datetime.date.fromisoformat(date)).days <= 45 else ""


def _read(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _write(path: str, data: dict):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def burp(args):
    """The day of each act as the BURP prints it at the head of the act, and that of the issue. puglia_burp_dates.json
    keeps the records that the first does not agree with, and those whose Data is not in their Anno."""
    import hashlib
    import shutil
    import subprocess
    if not shutil.which("pdftotext"):
        sys.exit("pdftotext (poppler) is needed for this step only; puglia_burp_dates.json is in the repository")
    raw = os.path.join(C.RAW, REGION)
    with open(os.path.join(raw, "index.json")) as f:
        index = json.load(f)
    http = C.Http(REGION)
    out, issues = {}, {}
    for aid in sorted(index, key=int):
        path = os.path.join(raw, "acts", f"{aid}.html")
        if not os.path.exists(path):
            continue
        with open(path, "rb") as f:
            p = parse_act(f.read())
        number, anno = p["meta"]["Numero"] or index[aid]["number"], p["meta"]["Anno"].strip()
        data = C.it_date(p["meta"]["Data"]) or ""
        conflict = bool(anno and data and not data.startswith(anno))
        entry = {"anno": p["meta"]["Anno"], "data": p["meta"]["Data"], "number": number, "burp": p["burp"]}
        if BURP_SITE not in p["burp"]:  # the site has no link, or one to the scanned issues of the seventies
            if conflict:
                out[aid] = {**entry, "date": "", "problem": "no BURP link"}
            continue
        pdf = http.cached(f"burp/{aid}.pdf", p["burp"])
        text = subprocess.run(["pdftotext", "-l", "4", "-layout", os.path.join(raw, "burp", f"{aid}.pdf"), "-"],
                              capture_output=True, text=True, check=True).stdout
        kind = "regolamento.regionale" if index[aid]["kind"].lower().startswith("regol") else "legge.regionale"
        day, head = burp_day(text, kind, number, anno or data[:4]) or ("", "")
        issue = issue_day(text, day or data) if day or data else ""
        issues.update({aid: issue} if issue else {})
        if conflict or (day and day != data):
            out[aid] = {**entry, "date": day, "head": head, "sha256": hashlib.sha256(pdf).hexdigest()}
            if not day:
                out[aid]["problem"] = "no act head with this number in the first pages of the BURP"
            print(aid, head or out[aid].get("problem"))
    _write(BURP_DATES, out)
    _write(BURP_ISSUES, issues)


def under_burp_day(law: dict, entry: dict) -> dict:
    """The act under the day that the BURP prints, if the record gives another."""
    if not entry.get("date") or str(entry.get("number")) != str(law["number"]) or entry["date"] == law["date"]:
        return law
    key = law["key"].replace(f":{law['date']};", f":{entry['date']};", 1)
    return {**with_key(law, key), "date_source": "BURP: " + entry["head"]}


def convert(args):
    raw = os.path.join(C.RAW, REGION)
    with open(os.path.join(raw, "index.json")) as f:
        index = json.load(f)
    laws, problems = [], []
    burp_dates, issues = _read(BURP_DATES), _read(BURP_ISSUES)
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
        said_gone = law_gone(p["law_notes"], number, date)
        if status == "live" and (all_gone or said_gone):
            # the field says "No" but the source's own notes repeal the law, or every article
            status = "repealed"
        own = next((v for v in p["vigenze"] if v["id"] == int(aid)), None)
        laws.append({
            "key": C.law_key(kind, REGION, date, number), "issuer": "regione." + REGION, "kind": kind,
            "date": date, "number": number, "title": _DOTS_AT_THE_END.sub("", row["title"]),
            "pub": issues.get(aid, ""),
            "version": C.it_date(own["date"]) if own and C.it_date(own["date"]) else C.it_date(row["version"]) or "",
            "status": status, "status_field": p["meta"]["Abrogato"],
            "status_note": " ".join(x for x in [p["meta"]["Note"]] + p["law_notes"] if x)
                           + ((" [Abrogato: " + p["meta"]["Abrogato"] + " nella scheda; "
                               + ("nota sul titolo: " + said_gone[0] if said_gone else
                                  "tutti gli articoli abrogati nelle note: " + (arts[0].get("note") or "")) + "]")
                              if (all_gone or said_gone) and ab == "no" else ""),
            "source": ACT.format(id=aid), "parts": p["parts"],
            "versions": [{"label": v["label"], "date": C.it_date(v["date"]) or v["date"], "id": v["id"]} for v in p["vigenze"]],
            "burp": p["burp"], **({"closing": p["closing"]} if p["closing"] else {}), **({"no_article_heads": True} if p["no_heads"] else {})})
        if p["meta"]["Anno"].strip() and not date.startswith(p["meta"]["Anno"].strip()):
            # the record's year and date disagree (Anno 2020, Data 01/01/2021): the date is the
            # one the BURP prints at the head of the act; without it the record's Data stays
            laws[-1]["date_conflict"] = f"Anno {p['meta']['Anno']}, Data {p['meta']['Data']}"
            fixed = burp_dates.get(aid, {})
            problems.append({"id": aid, "problem": "date_conflict: " + laws[-1]["date_conflict"] + (
                f"; date from the BURP, {fixed['head']}" if fixed.get("date") else "; kept as given")})
        # elsewhere too the record often has the day of the bulletin, or a later one (l.r. 38/2016 is of 12
        # December, the record says the 14th): the day is the one that the BURP prints at the head of the act
        laws[-1] = under_burp_day(laws[-1], burp_dates.get(aid, {}))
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
