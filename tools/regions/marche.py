"""Marche: leggi e regolamenti regionali, testo vigente.

Source: Consiglio regionale delle Marche, "Banca dati delle leggi e dei
regolamenti regionali" (https://www.consiglio.marche.it/banche_dati_e_documentazione/leggi/).
The "testi vigenti" archive (arc=vig) gives every law and regulation from
1971 in its consolidated text, with "Stato: Vigente/Abrogata" and notes under
each article naming the acts that amended or repealed it.

The server leaves the intermediate certificate out of its TLS chain. The
missing intermediate ("Sectigo Public Server Authentication CA DV R36",
SHA-256 8C54C334...22E0, from Mozilla's CCADB list of disclosed intermediates)
is added to the trust store for this site only, and the chain is still
verified up to the Sectigo root in the system store: verification is never
turned off.

  python3 -I tools/regions/marche.py fetch
  python3 -I tools/regions/marche.py convert
"""
import argparse
import datetime as dt
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from regions.harvest import Client, log, write_model, provenance, ROOT  # noqa: E402
from desig import parse_desig, label_of_num  # noqa: E402

REGION = "marche"
BASE = "https://www.consiglio.marche.it/banche_dati_e_documentazione/leggi/"
YEARS = range(1970, dt.date.today().year + 1)
CAFILE = os.path.join(ROOT, "tools", "regions", "certs", "marche-bundle.pem")
LINK = re.compile(r'href="dettaglio\.php\?arc=vig&idl=(\d+)"[^>]*>([^<]+)</a>')


def check_page(body: bytes):
    s = body.decode("latin-1")
    if "</html>" not in s[-3000:].lower():
        raise ValueError("truncated page")


def cafile() -> str:
    """The trust store plus the intermediate the server leaves out."""
    os.makedirs(os.path.dirname(CAFILE), exist_ok=True)
    inter = os.path.join(os.path.dirname(CAFILE), "sectigo-dv-r36.pem")
    base = os.environ.get("SSL_CERT_FILE") or os.path.expanduser("~/.ccr/ca-bundle.crt")
    if not os.path.exists(base):
        base = "/etc/ssl/certs/ca-certificates.crt"
    with open(CAFILE, "w") as f:
        f.write(open(base).read())
        f.write("\n" + open(inter).read())
    return CAFILE


def fetch(args):
    c = Client(REGION, pause=args.pause, cafile=cafile())
    acts = {}
    for y in YEARS:
        body = c.get(BASE + f"cronologico.php?arc=vig&anno={y}", name=f"list/vig{y}.html",
                     check=check_page, refresh=args.refresh_lists)
        n = 0
        for m in LINK.finditer(body.decode("latin-1")):
            acts[int(m.group(1))] = html.unescape(m.group(2)).strip()
            n += 1
        log("year", y, n)
    with open(c.path("acts.json"), "w", encoding="utf-8") as f:
        json.dump(acts, f, ensure_ascii=False, indent=0)
    for i, idl in enumerate(sorted(acts)):
        c.get(BASE + f"dettaglio.php?arc=vig&idl={idl}", name=f"vig/{idl}.html", check=check_page)
        if i % 100 == 0:
            log(f"{i}/{len(acts)}")
    log("acts", len(acts))


# ---------------------------------------------------------------- convert
#
# A page body (div#atto) is: a table of particulars (Atto, Titolo,
# Pubblicazione, Stato, ..., Note), a "Sommario", then the text. Every
# article opens with an anchor <a name="art7"><strong>Art. 7</strong>
# <br>(heading)</a>; each comma is a <span style="text:align-center">;
# numbered commi start with <strong>1.</strong>, older laws have none. The
# notes follow the article: <strong>Nota relativa all'articolo 7</strong>
# <hr><i>Così modificato dall'art. 40, l.r. ...</i>. A repealed comma reads
# "(Abrogato)"; an article whose text went into the act it amends (a
# "novella") or that was repealed is a line of dots, with a note saying which.

KINDS = {"LEGGE REGIONALE": "legge.regionale", "REGOLAMENTO REGIONALE": "regolamento.regionale",
         "LEGGE STATUTARIA": "legge.statutaria",
         "DELIBERAZIONE LEGISLATIVA STATUTARIA": "deliberazione.legislativa.statutaria"}
MONTHS = "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre"
# "REGOLAMENTO REGIONALE 18 aprile 2019 , n. 2", "REGOLAMENTO REGIONALE, 19 marzo 2020, n. 2",
# "LEGGE REGIONALE 28 luglio 2022, n 18"
ATTO = re.compile(r"^([A-Z ]+?)\s*,?\s+(\d{1,2})[°º]?\s+(" + MONTHS + r")\s+(\d{4})\s*,\s*n\.?\s*(\d+)", re.I)
ROWS = re.compile(r"<tr><td[^>]*>([^<:]+):</td>\s*<td>(.*?)</td></tr>", re.S)
ANCHOR = re.compile(r"<a name=\"([^\"]*)\">(.*?)</a>", re.S)
SPAN = re.compile(r"<span style=\"text:align-center\">(.*?)</span>", re.S)
NOTE = re.compile(r"<strong>\s*Nota relativa[^<]*</strong>\s*<hr>\s*<i>(.*?)</i>", re.S)
NUM = re.compile(r"^\s*<strong>\s*(\d+(?:\s*[a-z]+)?\s*\.)\s*</strong>\s*", re.I)
ART = re.compile(r"^Art(?:icolo|\.)?\s*(.+?)\s*$", re.I)
DOTS = re.compile(r"^[\s.…]*$")


def plain(fragment: str):
    """HTML fragment -> (text, refs): <br> breaks lines, <a href> is a reference."""
    out, refs = [], []
    pos = 0
    for m in re.finditer(r"<a\s[^>]*href=\"([^\"]*)\"[^>]*>(.*?)</a>|<br\s*/?>|</?p\b[^>]*>|<[^>]+>",
                         fragment, re.S | re.I):
        out.append(html.unescape(fragment[pos:m.start()]))
        tag = m.group(0).lower()
        if m.group(1) is not None:
            start = sum(len(s) for s in out)
            inner = html.unescape(re.sub(r"<[^>]+>", "", m.group(2)))
            inner = re.sub(r"\s+", " ", inner)
            out.append(inner)
            refs.append([start, start + len(inner), html.unescape(m.group(1))])
        elif tag.startswith("<br") or tag.startswith("<p") or tag.startswith("</p"):
            out.append("\n")
        pos = m.end()
    out.append(html.unescape(fragment[pos:]))
    from regions.umbria import norm
    return norm("".join(out), refs)


def articles_of(text: str, law_note: str):
    """Split the text after the Sommario into articles (and the annex part)."""
    anchors = [m for m in ANCHOR.finditer(text)]
    arts, annex = [], None
    if not anchors:  # a text without articles (r.r. 2/2025): one unnumbered article, a comma per block
        commi = []
        for sp in SPAN.finditer(NOTE.sub("", text)):
            for frag in re.split(r"<br\s*/?>", re.sub(r"<[A-Za-z/]*$", "", sp.group(1))):
                if not re.sub(r"<[^>]*>|&nbsp;|\s", "", frag):
                    continue
                n = ""
                nm = NUM.match(frag.strip())
                if nm:
                    n = " ".join(nm.group(1).split())
                    frag = frag.strip()[nm.end():]
                t, r = plain(frag)
                pm = re.match(r"^(\d+\.)\s+", t)
                if not n and pm:  # "1. Nel Registro ...": the number in the text
                    n, cut = pm.group(1), pm.end()
                    t, r = t[cut:], [[s0 - cut, e0 - cut, h] for s0, e0, h in r if s0 >= cut]
                commi.append({"n": n, "e": "", "t": t, "r": r})
        if commi:
            arts.append({"e": "", "n": "", "d": None, "h": "", "c": commi})
        return arts, annex
    for i, m in enumerate(anchors):
        name = m.group(1)
        end = anchors[i + 1].start() if i + 1 < len(anchors) else len(text)
        seg = text[m.end():end]
        label_html = m.group(2)
        label = html.unescape(re.sub(r"<[^>]+>", " ", label_html.split("<br")[0]))
        label = " ".join(label.split())
        if not name.lower().startswith("art"):
            continue  # titolo, capo, sezione
        if not ART.match(label):
            if "allegat" in label.lower():
                annex = (label, seg)
            continue
        head = ""
        if "<br" in label_html:
            head = html.unescape(re.sub(r"<[^>]+>", " ", label_html.split("<br", 1)[1].split(">", 1)[1]))
            head = " ".join(head.split())
            if head.startswith("(") and head.endswith(")"):
                head = head[1:-1].strip()
        notes = [plain(n.group(1))[0] for n in NOTE.finditer(seg)]
        body = NOTE.sub("", seg)
        commi = []
        for sp in SPAN.finditer(body):
            frag = re.sub(r"<[A-Za-z/]*$", "", sp.group(1))  # a broken tag at the end ("...concessione.<b</span>")
            if not re.sub(r"<[^>]*>|&nbsp;|\s", "", frag):
                continue  # an empty paragraph
            n = ""
            nm = NUM.match(frag)
            if nm:
                n = " ".join(nm.group(1).split())
                frag = frag[nm.end():]
            t, r = plain(frag)
            commi.append({"n": n, "e": "", "t": t, "r": r})
        # "Art. 6 - 7": two articles printed under one heading (repealed together)
        rng = re.match(r"^Art\.?\s*(\d+)\s*-\s*(\d+)$", label)
        labels = [f"Art. {k}" for k in range(int(rng.group(1)), int(rng.group(2)) + 1)] \
            if rng and 0 < int(rng.group(2)) - int(rng.group(1)) < 300 else [label]
        for lab in labels:
            num = ART.match(lab).group(1)
            try:
                d = list(parse_desig(num))
            except ValueError:
                d = None
            a = {"e": name, "n": lab, "d": d, "h": head, "c": [dict(c) for c in commi]}
            if notes:
                a["notes"] = notes
            texts = [c["t"] for c in a["c"]]
            allnote = " ".join(notes)
            if all(DOTS.match(t) for t in texts):
                if re.search(r"\babrogat", allnote, re.I) and not re.search(r"\bmodific|\bsostitu", allnote, re.I):
                    a["x"] = True
                    a["note"] = allnote
                elif law_note and not notes:
                    a["x"] = True
                    a["note"] = law_note
                else:
                    a["omissis"] = True  # the text was written into the act it amends
                a["c"] = []
            else:
                for c in a["c"]:
                    if re.fullmatch(r"\(?\s*abrogat[oaie]\s*\)?\.?", c["t"], re.I) or DOTS.match(c["t"]):
                        c["x"] = True
            arts.append(a)
    return arts, annex


def decode(b: bytes) -> str:
    """The pages declare ISO-8859-1 but are Windows-1252 (0x92 is the apostrophe ’)."""
    return b.decode("cp1252", errors="replace")


def convert_page(raw: str, idl: int) -> dict:
    i = raw.find('<div id="atto">')
    j = raw.find('<aside id="menu-sezione">')
    body = raw[i:j if j > 0 else len(raw)]
    rows = {k.strip(): v for k, v in ROWS.findall(body.split("</table>", 1)[0] + "</table>")}
    atto = " ".join(html.unescape(re.sub(r"<[^>]+>", "", rows.get("Atto", ""))).split())
    m = ATTO.match(atto)
    kind = date = number = None
    if m:
        kind = KINDS.get(" ".join(m.group(1).upper().split()))
        from regions.harvest import it_date
        date = it_date(m.group(2), m.group(3), m.group(4))
        number = m.group(5)
    title = " ".join(html.unescape(re.sub(r"<[^>]+>", "", rows.get("Titolo", ""))).split())
    pub_s = " ".join(html.unescape(re.sub(r"<[^>]+>", "", rows.get("Pubblicazione", ""))).split())
    pm = re.search(r"(\d{1,2})\s+(" + MONTHS + r")\s+(\d{4})", pub_s, re.I)
    from regions.harvest import it_date
    pub = it_date(pm.group(1), pm.group(2), pm.group(3)) if pm else None
    stato = " ".join(re.sub(r"<[^>]+>", "", rows.get("Stato", "")).split())
    note = plain(rows.get("Note", ""))[0] if rows.get("Note") else ""
    status = {"vigente": "live", "abrogata": "repealed", "abrogato": "repealed"}.get(stato.lower(), stato.lower() or None)
    text = body.split("</table>", 1)[1] if "</table>" in body else ""
    k = text.find("<h2>Sommario</h2>")
    if k >= 0:  # skip the table of contents
        e = text.find("</div>", k)
        text = text[e + 6:]
    arts, annex = articles_of(text, note if status == "repealed" else "")
    parts = [{"name": "", "articles": arts}]
    if annex:
        t, r = plain(annex[1])
        files = [h for a, b, h in r if h.lower().endswith(".pdf")]
        rest = re.sub(r"Scarica allegato in formato pdf", "", t, flags=re.I).strip()
        if files and not rest:  # the annexes are PDF files only
            parts.append({"name": annex[0], "articles": [], "files": files})
        else:
            parts.append({"name": annex[0], "articles": [
                {"e": "", "n": "", "d": None, "h": "", "doc": True, "c": [{"n": "", "e": "", "t": t, "r": r}]}]})
    short = {"legge.regionale": "legge.regionale", "regolamento.regionale": "regolamento.regionale"}.get(kind, kind)
    out = {"key": f"{short}.marche:{date};{number}", "issuer": "regione.marche", "kind": kind,
           "date": date, "number": number, "title": title, "pub": pub, "version": None,
           "status": status, "status_note": note,
           "source": BASE + f"dettaglio.php?arc=vig&idl={idl}", "parts": parts}
    if not arts and status == "repealed":
        out["parts"] = []  # the site prints no text for an act repealed in full
    return out


def convert(args):
    d = os.path.join(ROOT, "data", "raw", "regions", REGION)
    with open(os.path.join(d, "acts.json"), encoding="utf-8") as f:
        acts = json.load(f)
    laws, problems = [], []
    for idl, label in sorted(acts.items(), key=lambda x: int(x[0])):
        p = os.path.join(d, "vig", f"{idl}.html")
        if not os.path.exists(p):
            problems.append({"idl": idl, "label": label, "problem": "not downloaded"})
            continue
        with open(p, "rb") as f:
            raw = decode(f.read())
        law = convert_page(raw, int(idl))
        if not law["kind"] or not law["date"]:
            problems.append({"idl": idl, "label": label, "problem": "particulars not read"})
        if law["status"] not in ("live", "repealed"):
            problems.append({"idl": idl, "label": label, "problem": f"status {law['status']!r}"})
        laws.append(law)
    # the site's "Aggiornato alla" line is the date of the latest act it has worked in
    seen = {}
    for law in laws:
        seen.setdefault(law["key"], []).append(law["source"])
    dups = {k: v for k, v in seen.items() if len(v) > 1}
    out = write_model(REGION, laws)
    n_live = sum(1 for x in laws if x["status"] == "live")
    by_kind = {}
    for x in laws:
        by_kind[x["kind"]] = by_kind.get(x["kind"], 0) + 1
    years = sorted(x["date"][:4] for x in laws if x["date"])
    info = {"region": REGION, "site": BASE,
            "licence": "Nessuna licenza dichiarata sul sito; note legali: "
                       "https://www.consiglio.marche.it/privacy/note_legali.php",
            "format": "HTML, testo vigente (archivio arc=vig), una pagina per atto",
            "tls": "catena incompleta lato server: aggiunto l'intermedio Sectigo Public Server "
                   "Authentication CA DV R36 (SHA-256 8C54C334B66BA4E426772AF4A3F9136C19A1AEC7"
                   "29FDB28C535C07A5A4EF22E0, dalla lista CCADB di Mozilla); verifica completa fino "
                   "alla radice Sectigo R46",
            "acts": len(laws), "live": n_live, "by_kind": by_kind,
            "period": [years[0], years[-1]] if years else None,
            "problems": problems, "duplicate_keys": dups}
    provenance(REGION, info)
    log("wrote", out, len(laws), "acts,", n_live, "live,", len(problems), "problems,", len(dups), "dup keys")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "convert"])
    ap.add_argument("--pause", type=float, default=1.0)
    ap.add_argument("--refresh-lists", action="store_true")
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a)
    else:
        convert(a)  # noqa: F821
