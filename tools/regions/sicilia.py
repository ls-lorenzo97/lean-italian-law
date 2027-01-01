"""Regione Siciliana: every regional law, in its original text ("testo storico").

Source: Assemblea Regionale Siciliana. The ARS law database
(https://dati.ars.sicilia.it/home/cerca/201.jsp, "Leggi Regionali (testo storico)")
links each law to its whole text at https://w3.ars.sicilia.it/lex/L_<yyyy>_<nnn>.htm,
the text as enacted and published in the GURS. The coordinated text for the
public is the Region's "Banca Dati Giuridica Siciliana" on pti.regione.sicilia.it,
which closed the connection from here (TLS reset) on 10/12/2026, as did
gurs.regione.sicilia.it; the ARS coordinated text is for ARS users only.

So: text = original, status = unknown (left empty, said in the report),
version = the law's date.

  python3 -I tools/regions/sicilia.py fetch     # L_<yyyy>_<nnn>.htm, year by year
  python3 -I tools/regions/sicilia.py parse     # -> $REGIONI_OUT/model/sicilia.jsonl.gz
  python3 -I tools/regions/sicilia.py sources   # -> $REGIONI_OUT/sources/sicilia.json

There is no index of the files (the folder listing is forbidden), so each year
is read from n. 1 upwards until 6 numbers in a row are missing.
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

REGION = "sicilia"
SITE = "https://w3.ars.sicilia.it/lex"
DB = "https://dati.ars.sicilia.it/home/cerca/201.jsp"
YEARS = range(1947, 2027)
LICENSE = "Nessuna licenza dichiarata dal sito dell'Assemblea Regionale Siciliana."


def raw(*p):
    return os.path.join(sc.RAW, REGION, *p)


def url(y, n):
    return f"{SITE}/L_{y}_{n:03d}.htm"


def fetch(args):
    f = sc.Fetcher(REGION)
    years = YEARS if not args.years else range(int(args.years.split("-")[0]), int(args.years.split("-")[-1]) + 1)
    for y in years:
        n, misses, found = 0, 0, 0
        while misses < args.stop_after:
            n += 1
            try:
                p = f.get_file(url(y, n), f"{y}/L_{y}_{n:03d}.htm", ok404=True)
            except sc.Blocked as e:
                print("BLOCKED", e, flush=True)
                return 1
            if p is None:
                misses += 1
            else:
                misses, found = 0, found + 1
        print(y, found, flush=True)
    print("fetch complete", flush=True)
    return 0


# ---------------------------------------------------------------------------
# completion: the lex folder lacks some laws, and a run of 6 missing numbers ends a year
# too early (2012: n. 43-51 come after 34-39, which do not exist). The Gazzetta Ufficiale
# (3a Serie Speciale, from 1988) tells how far each year goes; the ARS law database
# (icaro, one document per article) has some laws the folder lacks (2011: n. 1-3).

DB = "https://dati.ars.sicilia.it/icaro"


def have_numbers(y):
    d = raw(str(y))
    if not os.path.isdir(d):
        return set()
    return {int(n.split("_")[2][:3]) for n in os.listdir(d) if re.fullmatch(r"L_\d{4}_\d{3}\.htm", n)}


def db_law(f, y, n):
    """The law y/n from the ARS database: [{"html": doc page}] per article, [] when the database
    has no such law. A new session for each query (the database keeps the query in it)."""
    q = f"({y}.LEGANN E ({n}).LEGNUM)"
    f.cookies.clear()
    f.request(f"{DB}/default.jsp?icaDB=201&icaQuery={urllib.parse.quote_plus(q)}")
    _, _, b = f.request(f"{DB}/shortList.jsp?_=1")
    pages = [b.decode("utf-8", "replace")]
    for pg in sorted({int(x) for x in re.findall(r"setPage\((\d+)\)", pages[0])} - {1}):
        _, _, b = f.request(f"{DB}/shortList.jsp?setPage={pg}&_=1")
        pages.append(b.decode("utf-8", "replace"))
    ids = []
    for pg in pages:
        for k in re.findall(r"showDoc\((\d+)\)", pg):
            if int(k) not in ids:
                ids.append(int(k))
    docs = []
    for k in ids:
        _, _, b = f.request(f"{DB}/doc201-1.jsp?icaQueryId=1&icaDocId={k}&_=1")
        docs.append({"id": k, "html": b.decode("utf-8", "replace")})
    return docs


def complete(args):
    f = sc.Fetcher(REGION)
    gu = {}
    for (yy, nn) in sc.gu_law_dates(REGION):
        if nn.isdigit():
            gu.setdefault(int(yy), set()).add(int(nn))
    # 1. the lex folder, up to the highest number the GU knows for the year (and 6 misses beyond)
    for y in YEARS:
        top = max(have_numbers(y) | gu.get(y, set()) | {0})
        n, misses = 0, 0
        while n < top or misses < args.stop_after:
            n += 1
            try:
                p = f.get_file(url(y, n), f"{y}/L_{y}_{n:03d}.htm", ok404=True)
            except sc.Blocked as e:
                print("BLOCKED", e, flush=True)
                return 1
            misses = 0 if p else misses + 1
        print(y, "lex", len(have_numbers(y)), flush=True)
    # 2. the database, for every number the folder lacks up to the highest known
    for y in YEARS:
        have = have_numbers(y)
        top = max(have | gu.get(y, set()) | {0})
        for n in range(1, top + 1):
            if n in have:
                continue
            path = raw(str(y), f"DB_{y}_{n:03d}.json")
            if os.path.exists(path):
                continue
            try:
                docs = db_law(f, y, n)
            except sc.Blocked as e:
                print("BLOCKED", e, flush=True)
                return 1
            with open(path + ".part", "w", encoding="utf-8") as fh:
                json.dump({"year": y, "number": n, "docs": docs}, fh, ensure_ascii=False)
            os.replace(path + ".part", path)
            print(y, n, "db", len(docs), flush=True)
    # 3. the database, for the files of the folder with no article in them ("ARTICOLO *")
    for y in YEARS:
        for n in sorted(have_numbers(y)):
            path = raw(str(y), f"DB_{y}_{n:03d}.json")
            if os.path.exists(path) or parse_file(raw(str(y), f"L_{y}_{n:03d}.htm"))[1]:
                continue
            docs = db_law(f, y, n)
            with open(path + ".part", "w", encoding="utf-8") as fh:
                json.dump({"year": y, "number": n, "docs": docs}, fh, ensure_ascii=False)
            os.replace(path + ".part", path)
            print(y, n, "db (empty file)", len(docs), flush=True)
    print("complete", flush=True)
    return 0


# ---------------------------------------------------------------------------
# parse

ART = re.compile(r"^(?:Testo\s*:\s*)?(?:ART(?:ICOLO|\.)\s*(\d+)(?:\s*[-\s]?\s*(%s))?|ARTICOLO\s+UNICO)\b\.?\s*(.*)$" % sc.LATIN, re.I)
HEAD = re.compile(r"Legge\s+Regionale\s+n\.\s*(\d+)\s+del\s+(\d{1,2})\s+(\d{1,2})\s+(\d{4})", re.I)
GURS = re.compile(r"Gazzetta\s+Ufficiale\s+(?:della\s+)?Regione\s+Siciliana\s+(\d{1,2})\s+(\d{1,2})\s+(\d{4})\s+n\.\s*(\d+)", re.I)


def paragraphs(path):
    with open(path, "rb") as f:
        b = f.read()
    s = b.decode("cp1252", errors="replace")
    s = re.sub(r"<(script|style)\b.*?</\1>", "", s, flags=re.S | re.I)
    # the ARS files write quotation marks as bare "<< ... >>" (and "< 10" as text): not tags
    s = s.replace("<<", "«")
    s = re.sub(r"(?<=[\s.,;:'’)\]»a-zà-ù0-9])>>", "»", s)
    s = re.sub(r"<(?=[\s\d=])", "&lt;", s)
    s = re.sub(r"</center>(?=(?:\s|&nbsp;|</?(?:b|i|u|font)\b[^>]*>)*Art(?:icolo|\.)\s*\d)", "</p><p>", s)  # the article after a centred title
    ps = re.findall(r"<p\b[^>]*>(.*?)</p>", s, flags=re.S | re.I)
    if not ps:
        ps = re.split(r"<br[^>]*>", s, flags=re.I)
    out = []
    for p in ps:
        p = re.sub(r"<br[^>]*>", "\n", p, flags=re.I)
        t = sc.clean_space(html.unescape(re.sub(r"<[^>]+>", "", p)))
        out.append(t)
    return out


SIGNED = re.compile(r"^(?:Palermo|Messina|Catania)\s*,?\s+(?:l[iì]\s+)?\d{1,2}\s*[°º]?\s+\w+\s+\d{4}")


NOTES = re.compile(r"\bN\s+o\s+t\s+e\b")
# the page's mark on what the State challenged, not text of the law: "Articolo oggetto di impugnativa al comma 2 v. paragrafo Note"
CHALLENGED = re.compile(r"^\s*(?:Legge|Articol[oi]|Comm[ai])\s+oggetto\s+di\s+impugnativa\b.{0,120}?\bpar(?:agrafo|\.)\s*Note\b\.?\s*", re.I | re.S)
# "'2. La Regione", "'Art. 7 bis": a quotation between single marks, and where it closes: "emanato.'.". After a letter the mark may be
# an accent, "la priorita'.", unless the letter is a consonant or the page writes the accents as letters
OPENS = re.compile(r"\s*['‘]\s*(?=\d+\s*[.)]|art(?:icolo|\.)\s*\d)", re.I)
CLOSES = re.compile(r"(?<=[.;:)»\db-df-hj-np-tv-z])\s*['’](?=[\s.;,]*$)", re.I)
CLOSES_ACCENTED = re.compile(r"(?<=\S)\s*['’](?=[\s.;,]*$)")
INNER_OPEN, INNER_CLOSE = re.compile(r"(?:^|(?<=[\s(:]))['‘](?=[\w(])"), re.compile(r"(?<=\S)['’](?=[\s.;,:)]|$)")


def double_marks(paras: list) -> list:
    """The paragraphs with « and » for the single marks around the commi and the articles that a comma writes into another law:
    a single mark is an apostrophe too, and the commi between them would be taken for those of the article."""
    accented = sum(len(re.findall("[àèéìòù]", p)) - len(re.findall(r"(?:ta|ra|che|gia|piu|puo|cosi|\be)'(?!\w)", p)) for p in paras) > 0
    closes = CLOSES_ACCENTED if accented else CLOSES

    def opening(k):
        return OPENS.match(out[k]) if k and next((p for p in reversed(out[:k]) if p), "").endswith(":") else None

    def ends(j, start):  # the last mark closes the quotation, not words between marks in its last line
        t = out[j][start:]
        return closes.search(out[j], start) and (not accented or len(INNER_CLOSE.findall(t)) > len(INNER_OPEN.findall(t)))

    out, k, own = list(paras), 0, law_articles(paras)
    while k < len(out):
        opens, end = opening(k), None
        for j in range(k, min(k + 80, len(out))) if opens else ():
            if j > k and (j in own or opening(j)):  # the page never closes this one
                break
            if ends(j, opens.end() if j == k else 0):
                end = j
                break
        if end is not None:
            out[k] = "«" + out[k][opens.end():]
            out[end] = closes.sub("»", out[end])
            k = end
        k += 1
    return out


# the number of an article at the end of the title above it, or of the article before it: "degli enti regionali Art. 1."
TITLED = re.compile(r"(.*[\w).])\s+(Art\.\s*\d+(?:\s+[a-z]+)?\.)", re.S)


def untitled(paras: list) -> list:
    """The paragraphs with the number of an article on a line of its own where the page has it at the end of the line above it."""
    out, title = [], False
    for p in paras:
        title = bool(sc.STRUCT_HEAD.match(p)) or title and not ART.match(p)
        m = TITLED.fullmatch(p)
        m = m if m and (title or m[1].endswith(".")) else None
        out += [m[1], m[2]] if m else [p]
        title = title and not m
    return out


def law_articles(paras: list) -> set:
    """The paragraphs that open the articles of the law: the longest run of numbers that grow, and best when each comes right after
    the one before. The rest are articles that the law writes into another one, or those of a note."""
    heads = [(i, sc.desig_of(p[:m.start(3)] if m.group(3) else p)) for i, p in enumerate(paras) if (m := ART.match(p))]
    heads = [(i, n) for i, n in heads if n]
    best = []  # of each head: (length of the run that ends there, the head before it)
    for j, (_, n) in enumerate(heads):
        before = [(best[k][0] + (2 if sc.follows(heads[k][1], n) else 1), -k) for k in range(max(0, j - 200), j) if heads[k][1] < n]
        length, k = max(before, default=(1, None))
        best.append((length, None if k is None else -k))
    out, j = set(), max(range(len(best)), key=lambda j: (best[j][0], -j), default=None)
    while j is not None:
        out.add(heads[j][0])
        j = best[j][1]
    return out


def parse_file(path):
    ps = untitled(double_marks([CHALLENGED.sub("", p) for p in paragraphs(path)]))
    lay, noted, own = sc.Layout(), None, law_articles(ps)
    for i, p in enumerate(ps):
        if not p:
            continue
        m = ART.match(p)
        # "N o t e": the text of a provision that the State challenged, and that the law was published without, up to the next article
        if noted is not None:
            number = sc.desig_of(p) if m and not m.group(3) else None  # an article with its number alone, where the page has them in another order
            if i not in own and (not number or number in noted):
                if sc.struct_head(p):
                    lay.line(p, p)
                continue
            noted = None
        note = NOTES.search(p)
        if note and lay.arts:
            noted, p, m = [sc.desig_of(a["n"]) for a in lay.arts], p[:note.start()].strip(), None
            if not p:
                continue
        if m and len(m.group(3) or "") < 300 and not re.match(r"^\d", m.group(3) or ""):
            label = p[:m.start(3)].strip(" .-–") if m.group(3) else p.strip(" .")
            label = re.sub(r"^Testo\s*:\s*", "", label, flags=re.I)
            lay.article({"n": label, "h": (m.group(3) or "").strip(" .-–()"), "p": [], "line": p})
            continue
        lay.line(p, p)
    join_pieces(lay)
    lay.own()
    if lay.arts:  # the place, date and signatures after the last article are not law text
        ps_last = lay.arts[-1]["p"]
        k = next((i for i, p in enumerate(ps_last) if SIGNED.match(p)), None)
        if k is not None:
            del ps_last[k:]
    out = []
    for a in lay.arts:
        label = sc.label_of_num(a["n"]) or "unico"
        eid = "art_" + re.sub(r"\W+", "-", label).strip("-")
        commi = sc.split_commi(rejoin(a["p"]), eid)
        for c in commi:  # the original text: "OMISSIS" is a part left out of the publication, not a repeal
            c.pop("x", None)
        out.append(sc.article(eid, a["n"], a["h"], commi))
    return lay.head, out, sc.gone_entries(lay.blocks, out)


PIECE = re.compile(r"^SUBARTICOLO\s+\d+\b\s*(.*)$", re.I)
PIECE_LABEL = re.compile(r"^(?:ATTO ALLEGATO\s+)?SUBARTICOLO\s+\d+$", re.I)  # the file's, not the law's
# a line that goes on from the one before it: "missioni » L. 400.000", "L. 300.000", "66.000.000"
GOES_ON = re.compile(r"(?![a-z]{1,2}\)\s|n\.\s*\d)[a-zà-ù»>]|L\.\s*\d|\d{1,3}(?:\.\d{3})+\b")


def _w(t: str) -> str:
    return " " + " ".join(re.findall(r"\w+", t.lower())) + " "


def join_pieces(lay) -> None:
    """The files cut a long article in pieces ("ARTICOLO 53 SUBARTICOLO 1", "ARTICOLO 53 SUBARTICOLO 2"), and
    each piece prints again the opening and the closing words of the article (l.r. 13/1986, artt. 53
    and 56). Some files hold the whole article too, before its pieces. The pieces go into the
    article, each passage once: a provision is not read again in every piece."""
    arts, place, last = [], [], {}
    for a in lay.arts:
        label, m = _w(a["n"]), PIECE.match(a["h"])
        if not m:
            last[label] = (a, _add_missing)
            arts.append(a)
        else:
            a["h"], a["p"] = "", [m.group(1)] * bool(m.group(1)) + a["p"]
            if label in last:
                art, add = last[label]
                add(art, a["p"])
            else:
                last[label] = (a, _add_piece)
                arts.append(a)
        place.append(len(arts) - 1)
    for b in lay.blocks:
        if b["after"] >= 0:
            b["after"] = place[b["after"]]
    lay.arts[:] = arts


def _add_piece(art: dict, piece: list) -> None:
    """Puts a piece into the pieces before it, without its opening (the paragraphs that art holds in
    the same order) and its closing (the last paragraphs of art). What is between them is new, also
    where a line of it stands elsewhere in art: a list can give the same sum to two items."""
    have, words = [_w(p) for p in art["p"]], [_w(p) for p in piece]
    start, pos = 0, 0
    for i, w in enumerate(words):
        if w == " omissis ":
            continue
        if w not in (have[pos:pos + 1] if GOES_ON.match(piece[i]) else have[pos:]):
            break
        start, pos = i + 1, have.index(w, pos) + 1
    while start < len(words) and words[start] == " omissis ":
        start += 1
    if start == len(words):
        return
    if start and GOES_ON.match(piece[start]) and not piece[start - 1].endswith(("OMISSIS", ":")) \
            and pos < len(have) and GOES_ON.match(art["p"][pos]):
        start -= 1  # two items begin with the same line, and go on differently
    end, size = len(piece), 0
    for i in range(start, len(piece)):
        for k in range(size + 1, len(piece) - i + 1):
            if words[i:i + k] == have[-k:] and not GOES_ON.match(piece[i]):
                end, size = i, k
    cut = len(have) - size
    art["p"][cut:] = piece[start:end] + art["p"][cut:] + piece[end + size:]


def _add_missing(art: dict, piece: list) -> None:
    """Adds to the whole article what only a piece has: its paragraphs from the first to the last with
    words that the article lacks. "OMISSIS" stands for words left out, so each side of it is looked up."""
    text = _w(" ".join(art["p"]))

    def lacks(p):
        return [s.strip() for s in re.split(r"\bOMISSIS\b", p) if _w(s).strip() and _w(s) not in text]

    piece = [p for p in piece if not PIECE_LABEL.match(p)]
    new = [i for i, p in enumerate(piece) if lacks(p)]
    if new:
        art["p"] += [" OMISSIS ".join(lacks(p)) or p for p in piece[new[0]:new[-1] + 1]]


def rejoin(paras):
    """The ARS files break some commi over several <p> (old typewritten layout):
    a paragraph that does not open a comma, a point or a list continues the last."""
    out = []
    for p in paras:
        if not out or sc.COMMA_HEAD.match(p) or re.match(r"^([a-z]{1,2}|\d{1,2})\)\s", p) \
                or re.match(r"^[-–•]\s", p) or out[-1].rstrip().endswith((".", ":", ";")):
            out.append(p)
        else:
            out[-1] = out[-1].rstrip() + " " + p
    return out


def db_article(page):
    """One article document of the ARS database -> (label, heading, paragraphs, meta)."""
    def block(name):
        m = re.search(r"<h3>\s*%s\s*</h3>.*?<div class=\"testo_gestionale[^\"]*\">(.*?)</div>" % name, page, re.S | re.I)
        return sc.clean_space(html.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))) if m else ""
    meta = {"title": block("Titolo")}
    m = re.search(r"Legge\s+Regionale\s+n\.\s*(\d+)\s+del\s+(\d{1,2})\s+(\d{1,2})\s+(\d{4})", page, re.I)
    if m:
        meta["number"] = m.group(1)
        meta["date"] = f"{int(m.group(4)):04d}-{int(m.group(3)):02d}-{int(m.group(2)):02d}"
    g = re.search(r"G\.U\.R\.S\..*?N\.\s*<a[^>]*href=\"([^\"]+)\"[^>]*>\s*(\d+)\s*</a>\s*del\s*<a[^>]*>\s*(\d{1,2})\.(\d{1,2})\.(\d{4})", page, re.S)
    if g:
        meta["pub"] = f"{g.group(5)}-{int(g.group(4)):02d}-{int(g.group(3)):02d}"
        meta["gurs"] = g.group(1)
    # the text of the article; a document may first give its division ("Suddivisione interna: Capo I")
    pres = [html.unescape(re.sub(r"<[^>]+>", "", x.replace("<<", "«").replace(">>", "»")))
            for x in re.findall(r"<pre[^>]*>(.*?)</pre>", page, re.S | re.I)]
    pres = [x for x in pres if x.strip() and ART.match(x.strip().split("\n")[0].strip())]
    if not pres:
        return None, "", [], meta
    text = pres[0]
    lines = [ln.rstrip() for ln in text.split("\n") if ln.strip()]
    if not lines:
        return None, "", [], meta
    base = min(len(ln) - len(ln.lstrip(" ")) for ln in lines)
    am = ART.match(lines[0].strip())
    if not am:
        return None, "", [], meta
    label = lines[0].strip()[:am.start(3)].strip(" .-") if am.group(3) else lines[0].strip()
    label = re.sub(r"\s+", " ", label)
    head, paras, i = [am.group(3)] if am.group(3) else [], [], 1
    while i < len(lines) and len(lines[i]) - len(lines[i].lstrip(" ")) <= base:
        head.append(lines[i].strip())
        i += 1
    for ln in lines[i:]:
        s_ = ln.strip()
        if len(ln) - len(ln.lstrip(" ")) > base or not paras:
            paras.append(s_)
        elif paras[-1].endswith("-") and re.match(r"[a-zà-ù]", s_):
            paras[-1] = paras[-1][:-1] + s_
        else:
            paras[-1] += " " + s_
    return label, " ".join(" ".join(head).split()).strip(" .-–()"), [sc.clean_space(p_) for p_ in paras], meta


def parse_db(path):
    """A law the lex folder lacks, from its article documents in the ARS database."""
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    arts, meta = [], {}
    for doc in d["docs"]:
        label, h, paras, m = db_article(doc["html"])
        for k, v in m.items():
            meta.setdefault(k, v)
        if label is None:
            continue
        lab = sc.label_of_num(label) or "unico"
        eid = "art_" + re.sub(r"\W+", "-", lab).strip("-")
        commi = sc.split_commi(rejoin(paras), eid)
        for c in commi:
            c.pop("x", None)
        arts.append(sc.article(eid, label, h, commi))
    if arts:  # the signatures after the last article
        last = arts[-1]["c"]
        k = next((i for i, c in enumerate(last) if SIGNED.match(c["t"])), None)
        if k is not None:
            del last[k:]
    return d, meta, arts


def parse(args):
    recs, problems = [], []
    for y in YEARS:
        d = raw(str(y))
        if not os.path.isdir(d):
            continue
        for name in sorted(n for n in os.listdir(d) if n.endswith(".htm")):
            n = int(name.split("_")[2][:3])
            try:
                head, arts, gone = parse_file(os.path.join(d, name))
            except Exception as e:
                problems.append({"law": f"{n}/{y}", "problem": f"{type(e).__name__}: {e}"})
                continue
            headtxt = "\n".join(head)
            m = HEAD.search(headtxt)
            if m:
                date = f"{int(m.group(4)):04d}-{int(m.group(3)):02d}-{int(m.group(2)):02d}"
                if int(m.group(1)) != n or int(m.group(4)) != y:
                    problems.append({"law": f"{n}/{y}", "problem": f"header says n. {m.group(1)} of {m.group(4)}"})
            else:
                date = sc.it_date(headtxt) or ""
                problems.append({"law": f"{n}/{y}", "problem": "no 'Legge Regionale n. N del dd mm yyyy' header",
                                 "head": headtxt[:200]})
                if not date or not date.startswith(str(y)):
                    date = f"{y}-00-00"
            g = GURS.search(headtxt)
            pub = f"{int(g.group(3)):04d}-{int(g.group(2)):02d}-{int(g.group(1)):02d}" if g else ""
            title = ""
            lines = [ln for ln in head if ln and not re.fullmatch(r"[-°\s]+", ln)]
            for i, ln in enumerate(lines):
                if HEAD.search(ln):
                    rest = [x for x in lines[i + 1:] if not GURS.search(x) and not re.match(r"^\(.*Legislatura\)$", x)]
                    if rest:
                        title = rest[0]
                    break
            recs.append(sc.law_record(
                REGION, date=date, number=str(n), title=title, source=url(y, n),
                parts=[dict({"name": "", "articles": arts}, **({"gone": gone} if gone else {}))], status="",
                status_note="stato non indicato dalla fonte (testo storico ARS)", pub=pub, version=date,
                extra={"text": "originale"}))
            if not arts:
                problems.append({"law": f"{n}/{y}", "problem": "no articles found"})
        for name in sorted(n for n in os.listdir(d) if re.fullmatch(r"DB_\d{4}_\d{3}\.json", n)):
            dd, meta, arts = parse_db(os.path.join(d, name))
            if not dd["docs"]:
                continue  # neither in the lex folder nor in the database: see the report (numbering gaps)
            n = dd["number"]
            lex = next((r for r in recs if r["number"] == str(n) and r["date"][:4] == str(y)
                        and r["kind"] == "legge.regionale"), None)
            if lex is not None:  # the folder's file has no article in it: the database's text replaces it
                if not arts or any(p_["articles"] for p_ in lex["parts"]):
                    continue
                recs.remove(lex)
                problems[:] = [p_ for p_ in problems if not (p_.get("law") == f"{n}/{y}"
                                                             and p_["problem"] == "no articles found")]
            date = meta.get("date") or ""
            if meta.get("number") and int(meta["number"]) != n:
                problems.append({"law": f"{n}/{y}", "problem": f"database says n. {meta['number']}"})
            problems.append({"law": f"{n}/{y}", "problem": "not in the lex folder: text from the ARS database, article by article"})
            recs.append(sc.law_record(
                REGION, date=date or f"{y}-00-00", number=str(n), title=meta.get("title", ""),
                source=f"{DB}/default.jsp?icaDB=201&icaQuery=" + urllib.parse.quote_plus(f"({y}.LEGANN E ({n}).LEGNUM)"),
                parts=[{"name": "", "articles": arts}], status="",
                status_note="stato non indicato dalla fonte (testo storico ARS)", pub=meta.get("pub", ""),
                version=date, extra={"text": "originale", "gurs": meta.get("gurs", "")}))
            if not arts:
                problems.append({"law": f"{n}/{y}", "problem": "no articles found"})
    # regulations the region's own banca dati lacks: those the Gazzetta Ufficiale republished
    import gu_regolamenti
    recs += gu_regolamenti.records(REGION, problems, have={r["key"] for r in recs})
    out = sc.write_model(REGION, recs)
    s = sc.summary(recs)
    s["problems"] = problems
    with open(raw("parse-report.json"), "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)
    print(out, json.dumps({k: v for k, v in s.items() if k != "problems"}), len(problems), "problems")


def sources(args):
    years = {}
    for y in YEARS:
        d = raw(str(y))
        if os.path.isdir(d):
            years[str(y)] = len([n for n in os.listdir(d) if n.endswith(".htm")])
    info = {
        "gazzetta_ufficiale": "regolamenti che la banca dati regionale non ha, ripresi dalla Gazzetta Ufficiale "
                              "3a Serie Speciale (testo originario): sources/gu-regolamenti-sud.json",
        "region": REGION, "issuer": sc.ISSUER[REGION], "site": SITE, "database": DB, "license": LICENSE,
        "attribution": "Fonte: Assemblea Regionale Siciliana, Leggi Regionali (testo storico)",
        "bulk": None,
        "per_law": {"html": f"{SITE}/L_<yyyy>_<nnn>.htm"},
        "laws_per_year": years,
        "text": "testo storico (originale, come pubblicato in GURS); nessuno stato di vigenza",
        "not_reachable": {
            "https://pti.regione.sicilia.it (Banca Dati Giuridica Siciliana, testo coordinato)": "connection reset (TLS)",
            "https://www.gurs.regione.sicilia.it": "connection reset (TLS)",
            "http:// (plain HTTP)": "the sandbox proxy only allows HTTPS",
        },
    }
    print(sc.write_sources(REGION, info))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fetch")
    p.add_argument("--years", default="")
    p.add_argument("--stop-after", type=int, default=6)
    p = sub.add_parser("complete")
    p.add_argument("--stop-after", type=int, default=6)
    sub.add_parser("parse")
    sub.add_parser("sources")
    args = ap.parse_args()
    return {"fetch": fetch, "complete": complete, "parse": parse, "sources": sources}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
