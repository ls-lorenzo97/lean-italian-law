"""Regione autonoma della Sardegna: every regional law, current text, with status.

Source: Banca dati leggi regionali Sardegna (https://leggiregionali.regione.sardegna.it),
Regione autonoma della Sardegna. Its JSON front-office API lists every law
(1948-today) with its id, number, date, type of text and an "abrogated" flag;
each law has a current version rendered as Akoma Ntoso 3.0 (LEOS), and the
laws not yet converted ("XML", "SGML") only as a PDF.

  python3 -I tools/regions/sardegna.py fetch      # list + one rendering (or PDF) + vigenze per law
  python3 -I tools/regions/sardegna.py parse      # -> $REGIONI_OUT/model/sardegna.jsonl.gz
  python3 -I tools/regions/sardegna.py sources    # -> $REGIONI_OUT/sources/sardegna.json

Raw files go to data/raw/regions/sardegna/ (not committed); fetch resumes
where it stopped. One request at a time, at least one second apart.
"""
import argparse
import html
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import southcommon as sc  # noqa: E402

REGION = "sardegna"
SITE = "https://leggiregionali.regione.sardegna.it"
API = SITE + "/regional-laws/front-office"
LICENSE = ("Nessuna licenza dichiarata dalla banca dati; dati pubblici della Regione autonoma "
           "della Sardegna (art. 52 d.lgs. 82/2005: dati pubblicati senza licenza sono open data).")


def raw(*p):
    return os.path.join(sc.RAW, REGION, *p)


def load_list():
    with open(raw("list.json"), encoding="utf-8") as f:
        return json.load(f)["content"]


def fetch(args):
    f = sc.Fetcher(REGION)
    if not os.path.exists(raw("list.json")) or args.refresh_list:
        if os.path.exists(raw("list.json")):
            os.remove(raw("list.json"))
        f.get_file(f"{API}/search?page=0&size=5000", "list.json")
    laws = load_list()
    print(f"{len(laws)} laws in the list", flush=True)
    done = 0
    for law in sorted(laws, key=lambda x: (x["date"], int(re.sub(r"\D", "", x["number"]) or 0))):
        y = law["date"][0]
        base = f"{y}/{law['number']}_{law['id']}"
        try:
            f.get_file(f"{API}/{law['id']}/vigenze", base + ".vigenze.json")
            got = None
            if law["fileType"] == "AKN":
                got = f.get_file(f"{API}/{law['id']}/rendering", base + ".html", ok404=True)
            if not got:
                f.get_file(f"{API}/{law['id']}/files/pdf", base + ".pdf", ok404=True)
        except sc.Blocked as e:
            print("BLOCKED", e, flush=True)
            return 1
        done += 1
        if done % 100 == 0:
            print(f"{done}/{len(laws)}", flush=True)
    print("fetch complete", flush=True)
    return 0


# ---------------------------------------------------------------------------
# parse

A = ""  # the rendering is HTML-wrapped AKN without a namespace prefix on elements


def _local(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def flatten(el, out, refs, notes):
    """Text of el into out; <a href> become refs; authorialNote go to notes."""
    tag = _local(el.tag)
    cls = el.get("class") or ""
    if tag == "authorialNote":
        notes.append(_plain(el))
        if el.tail:
            out.append(el.tail)
        return
    if "leos-authnote-table" in cls:  # the endnote block repeated after the article
        if el.tail:
            out.append(el.tail)
        return
    if tag == "a" and "lr-notelink" in cls:  # the link around a note mark
        _children(el, [], [], notes)
        if el.tail:
            out.append(el.tail)
        return
    if tag in ("a", "ref") and el.get("href"):
        start = sum(len(s) for s in out)
        inner = []
        _children(el, inner, [], notes)
        s = "".join(inner)
        out.append(s)
        refs.append([start, start + len(s), el.get("href")])
    else:
        if tag in ("aknP", "p", "point", "list", "intro", "num", "subparagraph", "alinea", "content", "br") \
                and out and not out[-1].endswith(("\n", "\x01")):
            out.append("\n")
        _children(el, out, refs, notes)
        if tag == "num":  # "a)" stays on the line of its text
            out.append(" \x01")
    if el.tail:
        out.append(el.tail)


def _children(el, out, refs, notes):
    if el.text:
        out.append(el.text)
    for c in el:
        flatten(c, out, refs, notes)


def _plain(el):
    out = []
    _children(el, out, [], [])
    return sc.clean_space("".join(out))


def text_with_refs(el):
    out, refs, notes = [], [], []
    _children(el, out, refs, notes)
    raw_text = "".join(out)
    return _norm(raw_text, refs), notes


def _norm(text, refs):
    """Collapse spaces, keep line breaks, shift the ref spans."""
    out, mapping, prev_space = [], [0] * (len(text) + 1), True
    for i, ch in enumerate(text):
        mapping[i] = len(out)
        if ch == "\x01":
            continue
        if ch in " \t\r\xa0\u200b":
            if prev_space:
                continue
            out.append(" ")
            prev_space = True
        elif ch == "\n":
            while out and out[-1] == " ":
                out.pop()
            mapping[i] = len(out)
            if out and out[-1] != "\n":
                out.append("\n")
            prev_space = True
        else:
            out.append(ch)
            prev_space = False
    mapping[len(text)] = len(out)
    s = "".join(out)
    lead = len(s) - len(s.lstrip())
    s2 = s.strip()
    rs = [[max(0, mapping[a] - lead), min(len(s2), max(0, mapping[b] - lead)), h] for a, b, h in refs]
    return s2, [r for r in rs if r[1] > r[0]]


def parse_rendering(path):
    """Return (meta, parts) from one rendering (HTML wrapper around AKN)."""
    with open(path, encoding="utf-8") as f:
        s = f.read()
    i, j = s.find("<akomaNtoso"), s.rfind("</akomaNtoso>")
    if i < 0 or j < 0:
        raise ValueError("no akomaNtoso element")
    x = s[i:j + len("</akomaNtoso>")]
    # HTML entities that XML does not know
    x = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)(\w+);",
               lambda m: html.unescape(m.group(0)), x)
    x = re.sub(r"<(br|hr|img)([^>]*?)(?<!/)>", r"<\1\2/>", x)
    x = re.sub(r"\s(leos|xml|aria|data|role)(:[\w-]+)?=", lambda m: " " + m.group(0).strip().replace(":", "_"), x)
    root = ET.fromstring(x)
    meta = {}
    for el in root.iter():
        t = _local(el.tag)
        if t == "docDate" and "date" not in meta:
            meta["date"] = el.get("date")
        elif t == "docNumber" and "number" not in meta:
            meta["number"] = _plain(el)
        elif t == "docPurpose" and "title" not in meta:
            meta["title"] = _plain(el)
        elif t == "citation" and "pub" not in meta:
            p = _plain(el)
            if re.search(r"Bollettino|BURAS", p, re.I):
                meta["pub_text"] = p
                d = sc.it_date(p)
                if d:
                    meta["pub"] = d
    body = next((el for el in root.iter() if _local(el.tag) in ("aknBody", "body")), None)
    inside = set(id(e) for e in body.iter()) if body is not None else set()
    # notes on the whole law (preface, preamble): kept on the law
    meta["notes"] = [_plain(el) for el in root.iter()
                     if _local(el.tag) == "authorialNote" and id(el) not in inside]
    parts = [{"name": "", "articles": []}]
    if body is None:
        return meta, parts
    arts, gone, waiting = parts[0]["articles"], [], []

    def walk(el):
        for c in el:
            t = _local(c.tag)
            if t == "article":
                a = build_article(c, len(arts) + 1)
                for g in waiting:
                    g[1] = a["n"]
                waiting.clear()
                arts.append(a)
            elif t in STRUCT and not any(_local(d.tag) == "article" for d in c.iter()):
                (txt, _), notes = text_with_refs(c)
                rep = [n for n in notes if REPEALED.search(n)]
                if "lr-abrogato" in (c.get("class") or "") or rep or sc.is_repeal_text(txt):
                    g = [arts[-1]["n"] if arts else "", "", (rep or notes or [txt])[0]]
                    gone.append(g)
                    waiting.append(g)
            else:
                walk(c)

    walk(body)
    if gone:
        parts[0]["gone"] = gone
    # annexes and tables come as articles without a number: each is a part of its own
    for a in [a for a in arts if a["d"] is None]:
        arts.remove(a)
        first = a["c"][0]["t"].split("\n")[0].strip("[] ") if a["c"] else ""
        parts.append({"name": a["n"] or first[:120] or "Allegato", "articles": [a]})
    return meta, parts


STRUCT = {"book", "part", "title", "chapter", "section", "subsection"}
REPEALED = re.compile(r"abrogat|soppress", re.I)


def build_article(art, i):
    num = next((c for c in art if _local(c.tag) == "num"), None)
    head = next((c for c in art if _local(c.tag) == "heading"), None)
    n = _plain(num) if num is not None else ""
    h = _plain(head) if head is not None else ""
    eid = art.get("eId") or art.get("id") or f"art_{i}"
    art_notes = []
    for el in (num, head):
        if el is not None:
            art_notes += text_with_refs(el)[1]
    paras = []
    for c in art:
        if _local(c.tag) in ("num", "heading") or "leos-authnote-table" in (c.get("class") or ""):
            continue
        (t, refs), notes = text_with_refs(c)
        paras.append((t, refs, c.get("eId") or c.get("id"), "lr-abrogato" in (c.get("class") or ""), notes))
    commi = mark_bracketed(group_commi(paras, eid))
    x = "lr-abrogato" in (art.get("class") or "") or (bool(commi) and all(c.get("x") for c in commi)) \
        or (not commi and sc.is_repeal_text(h))
    if x and not any(REPEALED.search(t) for t in art_notes):
        # the repeal of the whole article is noted on its text: the article gets it too
        art_notes += [t for c in commi for t in c.get("notes", []) if REPEALED.search(t)][:1]
        if not art_notes and not commi and h:
            art_notes.append(h)
    h = re.sub(r"^\((.*)\)$", r"\1", h.strip()).strip()
    return sc.article(eid, n, h, commi, x=x, notes=art_notes)


def group_commi(paras, art_id):
    """Like southcommon.split_commi but keeps the refs and notes of each paragraph."""
    out = []
    # older laws do not number their commi: then each <paragraph> is one, except
    # points ("a)", dashes) and text inside an open quotation
    numbered = any(sc.COMMA_HEAD.match(p[0]) for p in paras if p[0])
    for t, refs, pid, gone, notes in paras:
        if t and out and not numbered and not sc.POINT.match(t) and not sc.quote_open(out[-1]["t"]):
            out.append({"n": "", "e": pid or "", "t": t, "r": refs, "_gone": [gone], "notes": list(notes)})
            continue
        if not t:
            if notes and out:
                out[-1]["notes"] += notes
            continue
        m = sc.COMMA_HEAD.match(t)
        if m and t[m.end(1):m.end()].strip().startswith(")") and out and not out[-1]["n"].endswith(")"):
            m = None
        if m and out and sc.quote_open(out[-1]["t"]):
            m = None  # a comma quoted inside an amending provision
        if m:
            cut = m.end()
            num = re.sub(r"\s+", " ", m.group(1)).strip()
            sep = t[m.end(1):m.end()].strip()
            br = "[" if t.lstrip().startswith("[") else ""
            lead = len(t[cut:]) - len(t[cut:].lstrip()) - len(br)
            out.append({"n": f"{num}{sep}", "e": pid or "",
                        "t": br + t[cut:].strip(), "r": [[a - cut - lead, b - cut - lead, h] for a, b, h in refs if a >= cut],
                        "_gone": [gone], "notes": list(notes)})
        elif out:
            off = len(out[-1]["t"]) + 1
            out[-1]["t"] += "\n" + t
            out[-1]["r"] += [[a + off, b + off, h] for a, b, h in refs]
            out[-1]["_gone"].append(gone)
            out[-1]["notes"] += notes
        else:
            out.append({"n": "", "e": pid or "", "t": t, "r": refs, "_gone": [gone], "notes": list(notes)})
    for c in out:
        gone = c.pop("_gone")
        if all(gone) or sc.is_repeal_text(c["t"]) or bracketed(c["t"]):
            c["x"] = True
        c["notes"] = list(dict.fromkeys(c["notes"]))
        if not c["notes"]:
            del c["notes"]
    return out


bracketed = sc.bracketed


def mark_bracketed(commi):
    """Brackets may open in the first comma and close in the last: then all are repealed."""
    if commi and bracketed("\n".join(c["t"] for c in commi)):
        for c in commi:
            c["x"] = True
    return commi


def parse_pdf(path):
    """Laws kept only as a PDF (fileType XML/SGML): the old printed collection.
    Notes are set in the same type as the text, right after the block they annotate:
    a note opens with "(N) text" and runs until a paragraph gap; a line holding only
    "(N)", a little above the next line, is the raised mark of that line.
    Returns (law notes, parts)."""
    import pdfplumber
    items, notes = [], {}
    with pdfplumber.open(path) as pdf:
        for pg in pdf.pages:
            note, prev = None, None
            for ln in pg.extract_text_lines(x_tolerance=1.5):
                t = ln["text"].strip()
                if not t:
                    continue
                size = (ln["bottom"] - ln["top"]) or 10
                gap = ln["top"] - prev["top"] if prev else 0
                para = prev is not None and gap > 1.6 * size and not MARK_ONLY.match(prev["text"].strip())
                prev = ln
                if MARK_ONLY.match(t):
                    note = None
                    items.append(("mark", re.findall(r"\d+", t)))
                    continue
                m = NOTE_START.match(t)
                if m and m.group(1) not in notes:
                    note = m.group(1)
                    notes[note] = t[m.end():]
                    continue
                if note is not None and not para and not ART_HEAD.match(t):
                    notes[note] += " " + t
                    continue
                note = None
                if para:
                    items.append(("break", None))
                items.append(("text", t))
    notes = {k: sc.clean_space(v) for k, v in notes.items()}
    return split_plain_articles(items, notes)


NOTE_START = re.compile(r"^\((\d+)\)\s+")
MARK_ONLY = re.compile(r"^(?:\(\d+\)\s*)+$")
ART_HEAD = re.compile(r"^\s*(Art(?:icolo|\.)\s*(\d+[\s\-]*(?:%s)?|unico)\b\.?)\s*(.*)$" % sc.LATIN, re.I)
LAW_REPEAL = re.compile(r"(?:presente\s+(?:legge|provvedimento)|^legge)\b[^.]{0,40}?\b(?:è\s+stat[oa]\s+)?abrogat", re.I)


def split_plain_articles(items, notes):
    """(law notes, parts) from the lines of a PDF. A mark belongs to the line after it;
    a "break" is a paragraph gap."""
    lay, head_marks, pending = sc.Layout(), [], []
    for kind, ln in items:
        if kind == "mark":
            pending += ln
            continue
        if kind == "break":
            if lay.arts and lay.block is None:
                lay.arts[-1]["p"].append(BREAK)
            continue
        m = ART_HEAD.match(ln)
        if m and (not m.group(3) or len(m.group(3)) < 200):
            lay.article({"n": m.group(1).strip(" ."), "h": m.group(3).strip(" -–.()"), "p": [], "marks": pending})
        elif not lay.arts:
            head_marks += pending
            lay.line(ln, ln)
        else:
            lay.line(ln + "".join(f"\ue000{k}\ue001" for k in pending), ln)
        pending = []
    out = []
    for a in lay.arts:
        eid = "art_" + (re.sub(r"\W+", "-", sc.label_of_num(a["n"]) or "unico").strip("-"))
        commi = sc.notes_from_marks(sc.split_commi(_rejoin(a["p"]), eid), notes)
        for c in commi:
            if bracketed(c["t"]):
                c["x"] = True
        mark_bracketed(commi)
        art_notes = [notes[k] for k in a["marks"] if k in notes]
        x = bool(commi) and all(c.get("x") for c in commi)
        if x and not any(REPEALED.search(t) for t in art_notes):
            art_notes += [t for c in commi for t in c.get("notes", []) if REPEALED.search(t)][:1]
        out.append(sc.article(eid, a["n"], a["h"], commi, x=x, notes=art_notes))
    law_notes = [notes[k] for k in head_marks if k in notes]
    part = {"name": "", "articles": out}
    gone = sc.gone_entries([{"after": b["after"], "lines": b["lines"]} for b in lay.blocks], out, notes)
    if gone:
        part["gone"] = gone
    return law_notes, [part]


BREAK = "\x02"  # a paragraph gap in a PDF


def _rejoin(lines):
    """PDF lines back into paragraphs: a new paragraph starts after a gap, at a comma
    head or at a point; a hyphen at the end of a line is kept."""
    paras, new = [], True
    for ln in lines:
        if ln == BREAK:
            new = True
            continue
        if new or not paras or sc.COMMA_HEAD.match(ln) or re.match(r"^[a-z]{1,2}\)\s", ln):
            paras.append(ln)
        else:
            joiner = "" if paras[-1].endswith("-") and not paras[-1].endswith(" -") else " "
            paras[-1] = paras[-1] + joiner + ln
        new = False
    return paras


def parse(args):
    laws = load_list()
    recs, problems = [], []
    for law in laws:
        y, m, d = law["date"]
        date = f"{y:04d}-{m:02d}-{d:02d}"
        base = raw(str(y), f"{law['number']}_{law['id']}")
        vig = None
        if os.path.exists(base + ".vigenze.json"):
            with open(base + ".vigenze.json", encoding="utf-8") as f:
                vig = json.load(f)
        version = ""
        cur = [v for v in (vig or []) if any(r.get("current") for r in v.get("revisions", []))]
        if cur and not cur[0].get("validityApproximated") and cur[0].get("validFrom"):
            version = _local_date(cur[0]["validFrom"])
        meta, parts, src = {}, [{"name": "", "articles": []}], f"{SITE}/legge/{law['number']}/{y}"
        try:
            if os.path.exists(base + ".html"):
                meta, parts = parse_rendering(base + ".html")
            elif os.path.exists(base + ".pdf"):
                meta["notes"], parts = parse_pdf(base + ".pdf")
            else:
                problems.append({"law": f"{law['number']}/{y}", "problem": "no text downloaded"})
        except Exception as e:  # keep going, say which law failed
            problems.append({"law": f"{law['number']}/{y}", "problem": f"{type(e).__name__}: {e}"})
        if law["actType"] != "LEGGE_REGIONALE":
            # the Statute (l. cost. 26 febbraio 1948, n. 3) and two constitutional laws
            # amending it: State law, already in Normattiva
            problems.append({"law": f"{law['number']}/{y}", "problem": f"actType {law['actType']}: "
                             "legge costituzionale dello Stato, lasciata fuori dal modello regionale"})
            continue
        kind = "legge.regionale"
        status, note = law_status(law, meta.get("notes", []), parts)
        rec = sc.law_record(
            REGION, date=date, number=law["number"], title=law["title"] or meta.get("title", ""),
            source=src, parts=parts, status=status, status_note=note, pub=meta.get("pub", ""),
            version=version, kind=kind,
            extra={"text": "rendering" if os.path.exists(base + ".html") else "pdf",
                   "file_type": law["fileType"], "id": law["id"], "notes": meta.get("notes", [])})
        recs.append(rec)
    # regulations the region's own banca dati lacks: those the Gazzetta Ufficiale republished
    import gu_regolamenti
    recs += gu_regolamenti.records(REGION, problems, have={r["key"] for r in recs})
    out = sc.write_model(REGION, recs)
    s = sc.summary(recs)
    s["problems"] = problems
    with open(raw("parse-report.json"), "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)
    print(out, json.dumps({k: v for k, v in s.items() if k != "problems"}), len(problems), "problems")


def law_status(law, law_notes, parts):
    """repealed when the database says so, or when the source notes say the whole law
    was repealed (on the law, or on every article: "Legge abrogata dall'art. ...")."""
    arts = [a for p in parts for a in p["articles"]]
    said = next((t for t in law_notes if LAW_REPEAL.search(t)), "")
    if not said and arts and all(a.get("x") for a in arts):
        said = next((t for a in arts for t in a.get("notes", []) + [t for c in a["c"] for t in c.get("notes", [])]
                     if LAW_REPEAL.search(t)), "")
    if law.get("abrogated"):
        return "repealed", said or "abrogata (banca dati: abrogated=true)"
    if said:
        return "repealed", said
    # the database says inForce with validityApproximated for nearly every law, so "live"
    # only means that neither the database nor the notes say the law was repealed
    return "live", LIVE_NOTE


LIVE_NOTE = ("non risulta abrogata: la banca dati non la segna come abrogata e le note non lo dicono; "
             "la vigenza della banca dati è approssimata (validityApproximated)")


def _local_date(iso):
    """'1989-12-21T23:00:00Z' is midnight in Rome: the date is the day after in UTC terms."""
    import datetime as dt
    t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    t = t.astimezone(dt.timezone(dt.timedelta(hours=1)))
    return t.date().isoformat()


def sources(args):
    laws = load_list()
    info = {
        "gazzetta_ufficiale": "regolamenti che la banca dati regionale non ha, ripresi dalla Gazzetta Ufficiale "
                              "3a Serie Speciale (testo originario): sources/gu-regolamenti-sud.json",
        "region": REGION,
        "issuer": sc.ISSUER[REGION],
        "site": SITE,
        "license": LICENSE,
        "attribution": "Fonte: Banca dati leggi regionali Sardegna, Regione autonoma della Sardegna",
        "bulk": {"url": f"{API}/search?page=0&size=5000", **sc.file_digest(raw("list.json")),
                 "laws": len(laws)},
        "per_law": {"rendering": f"{API}/<id>/rendering (Akoma Ntoso 3.0, LEOS)",
                    "pdf": f"{API}/<id>/files/pdf (laws with fileType XML or SGML)",
                    "vigenze": f"{API}/<id>/vigenze"},
        "text": "testo vigente (versione corrente della banca dati)",
    }
    print(sc.write_sources(REGION, info))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fetch")
    p.add_argument("--refresh-list", action="store_true")
    sub.add_parser("parse")
    sub.add_parser("sources")
    args = ap.parse_args()
    return {"fetch": fetch, "parse": parse, "sources": sources}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
