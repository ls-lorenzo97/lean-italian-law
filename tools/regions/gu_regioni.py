"""Gazzetta Ufficiale, 3a Serie Speciale "Regioni": the text of regional acts as first published.

  python3 -I tools/regions/gu_regioni.py index                   # every issue since 1988 -> index.json
  python3 -I tools/regions/gu_regioni.py acts abruzzo molise     # the full text of those regions' acts
  python3 -I tools/regions/gu_regioni.py acts valle.d.aosta --kinds legge.regionale   # only some kinds
  python3 -I tools/regions/gu_regioni.py acts lombardia veneto --lacking  # only the acts that their models have without text
  python3 -I tools/regions/gu_regioni.py texts lombardia veneto  # their texts, into the models that have none

Used for the regions whose own banca dati cannot be reached from here (Abruzzo: the Consiglio's
servers close the connection; Molise: the Consiglio's firewall answers "Web Page Blocked"; Valle
d'Aosta and Friuli Venezia Giulia: their servers close the connection), for the Lazio regolamenti,
which the Lazio Consiglio's banca dati does not hold, for the laws of Lombardia, whose own site refuses
automated requests (its catalogue gives their status: lombardia.py), for those of Veneto before October
2004, when its bulletin on line starts (veneto.py), and for the acts of the Provincia di Bolzano that its
own database lacks or only sums up (bolzano.py). The
GU republishes regional laws and regulations "a scopo informativo"; the text is the original
one (testo originario), not the coordinated one, so the status of each act (in force or repealed)
is not known from this source.

Source: https://www.gazzettaufficiale.it (Istituto Poligrafico e Zecca dello Stato)
  year:  /ricercaArchivioCompleto/regioni/<year>?anno=<year>    issues of the year (from 1988)
  issue: /gazzetta/regioni/caricaDettaglio?dataPubblicazioneGazzetta=<d>&numeroGazzetta=<n>
  act:   POST /atto/stampa/regioni/originario  (dataPubblicazioneGazzetta, codiceRedazionale,
         creaHTML; with no article selected the whole act comes back, one <PRE> per article)
"""
import argparse
import datetime as dt
import gzip
import hashlib
import html as htmlmod
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cs_common as C  # noqa: E402
from gu_catalog import MISFILED  # noqa: E402

G = "https://www.gazzettaufficiale.it"
YEAR = G + "/ricercaArchivioCompleto/regioni/{y}?anno={y}"
ISSUE = G + "/gazzetta/regioni/caricaDettaglio?dataPubblicazioneGazzetta={d}&numeroGazzetta={n}"
STAMPA = G + "/atto/stampa/regioni/originario"
FIRST_YEAR, LAST_YEAR = 1988, 2026
NAME = "gu-regioni"
TEXT = "originale (Gazzetta Ufficiale, 3a Serie Speciale)"

# the emettitore as the GU prints it -> the region names of the common format
EMETTITORE = {"abruzzo": ["REGIONE ABRUZZO"], "molise": ["REGIONE MOLISE"],
              # Lazio: only what the Consiglio's banca dati lacks (regolamenti, leggi statutarie)
              "lazio": ["REGIONE LAZIO"],
              "lombardia": ["REGIONE LOMBARDIA"],
              "veneto": ["REGIONE VENETO"],
              "valle.d.aosta": ["REGIONE VALLE D'AOSTA"],
              "friuli.venezia.giulia": ["REGIONE FRIULI-VENEZIA GIULIA", "REGIONE AUTONOMA FRIULI-VENEZIA GIULIA"],
              # the GU has named the Province six ways; the Region's own acts filed under these names
              # (LEGGE REGIONALE, DECRETO DEL PRESIDENTE DELLA GIUNTA REGIONALE) are Trentino-Alto Adige's
              "provincia.bolzano": ["PROVINCIA DI BOLZANO", "PROVINCIA AUTONOMA DI BOLZANO",
                                    "PROVINCIA AUTONOMA DI BOLZANO ALTO ADIGE",
                                    "REGIONE AUTONOMA TRENTINO-ALTO ADIGE - PROVINCIA AUTONOMA DI BOLZANO",
                                    "REGIONE TRENTINO-ALTO ADIGE (PROVINCIA AUTONOMA DI BOLZANO)",
                                    "REGIONE TRENTINO-ALTO ADIGE (PROVINCIA DI BOLZANO)"]}
PROVINCES = ("provincia.bolzano",)


def issuer(region: str) -> str:
    return region if region in PROVINCES else "regione." + region


def filed(acts: list, region: str) -> list:
    """The entries of the index under the names of a region, and those of its acts that the index files under another."""
    return [a for a in acts if a["emettitore"] in EMETTITORE[region] or MISFILED.get(a["code"]) == region]


def _belongs(region: str, kname: str) -> bool:
    """A provincial head under a Province's name, a regional head under a Region's: the GU index
    also files Trentino-Alto Adige acts under Bolzano, and a few provincial heads under Friuli."""
    return ("PROVINC" in kname) == (region in PROVINCES)


def decree_kind(region: str, kname: str, title: str) -> str:
    """A decree of the President is a regolamento when its title says so; Abruzzo issues its
    regolamenti as such decrees ("n. 3/Reg."), whatever the title."""
    prov = "PROVINC" in kname
    if region == "abruzzo" or re.search(r"regolament", title, re.I):
        return "regolamento.provinciale" if prov else "regolamento.regionale"
    return "decreto.presidente.provincia" if prov else "decreto.presidente.regione"


def parse_issue(s: str, date: str, num: str) -> list:
    out = []
    emett = ""
    for m in re.finditer(r'<span class="emettitore">(.*?)</span>|<span class="risultato">(.*?)</span>\s*(?=<span class="(?:emettitore|risultato)">|</div>|<!--)', s, re.S):
        if m.group(1) is not None:
            emett = " ".join(htmlmod.unescape(m.group(1)).split())
            continue
        blk = m.group(2)
        code = re.search(r"codiceRedazionale=([0-9A-Z]+)", blk)
        dat = re.search(r'<span class="data">(.*?)</span>', blk, re.S)
        links = re.findall(r"<a [^>]*>(.*?)</a>", blk, re.S)
        if not code or not dat:
            continue
        head = " ".join(htmlmod.unescape(re.sub(r"<[^>]+>", " ", dat.group(1))).split())
        title = ""
        if len(links) > 1:
            t = re.sub(r"<!--.*?-->|<span class=\"(?:riferimento|pagina)\">.*?</span>", " ", links[1], flags=re.S)
            title = " ".join(htmlmod.unescape(re.sub(r"<[^>]+>", " ", t)).split())
            title = re.sub(r"\s*\(\d\dR\d+\)\s*$", "", title)
        out.append({"gu_date": date, "gu_num": num, "code": code.group(1), "emettitore": emett,
                    "head": head, "title": title})
    return out


def index(args):
    http = C.Http(NAME)
    issues = []
    for y in range(FIRST_YEAR, LAST_YEAR + 1):
        b = http.cached(f"years/{y}.html", YEAR.format(y=y))
        for d, n in re.findall(r"caricaDettaglio\?dataPubblicazioneGazzetta=(\d{4}-\d\d-\d\d)&(?:amp;)?numeroGazzetta=(\d+)",
                               b.decode("utf-8", "replace")):
            if (d, n) not in issues:
                issues.append((d, n))
    print(f"{len(issues)} issues", flush=True)
    acts = []
    for k, (d, n) in enumerate(issues):
        b = http.cached(f"issues/{d}_{n}.html", ISSUE.format(d=d, n=n))
        acts.extend(parse_issue(b.decode("utf-8", "replace"), d, n))
        if k % 100 == 0:
            print(f"issues {k}/{len(issues)}: {len(acts)} acts", flush=True)
    with open(os.path.join(http.dir, "index.json"), "w") as f:
        json.dump({"issues": issues, "acts": acts}, f, ensure_ascii=False, indent=0)
    print(f"done: {len(acts)} acts", flush=True)


def _wanted(head: str, kinds, region: str = "") -> bool:
    """Whether an index entry is of one of the kinds asked for (KINDS values, "decreto" for the
    decrees; all when kinds is empty) and of this region's level (regional or provincial)."""
    m = _HEAD.match(head)
    kname = " ".join(m.group(1).upper().split()) if m else ""
    if region and m and not _belongs(region, kname):
        return False
    if not kinds:
        return True
    return bool(m) and KINDS.get(kname) in kinds


def acts(args):
    http = C.Http(NAME)
    with open(os.path.join(http.dir, "index.json")) as f:
        idx = json.load(f)
    for region in args.regions:
        mine = [a for a in filed(idx["acts"], region) if _wanted(a["head"], args.kinds, region)]
        if args.lacking:
            mine = lacking(mine, _read(_model(region)))
        print(f"{region}: {len(mine)} acts", flush=True)
        for k, a in enumerate(mine):
            y, m, d = a["gu_date"].split("-")
            form = {"annoVigenza": y, "meseVigenza": str(int(m)), "giornoVigenza": str(int(d)),
                    "dataPubblicazioneGazzetta": a["gu_date"], "codiceRedazionale": a["code"],
                    "creaHTML": "Visualizza"}
            http.cached(f"acts/{a['gu_date']}_{a['code']}.html", STAMPA, method="POST", data=form)
            if k % 100 == 0:
                print(f"{region} {k}/{len(mine)}", flush=True)
    print("done", flush=True)


# ---------------------------------------------------------------------------------------------
# convert

_HEAD = re.compile(r"^(.*?)\s+(\d{1,2})\s*[°º]?\s+([a-z]+)\s+(\d{4})\s*,?\s*n\.\s*(\S+)", re.I)
KINDS = {"LEGGE REGIONALE": "legge.regionale", "LEGGE": "legge.regionale",
         "REGOLAMENTO REGIONALE": "regolamento.regionale", "REGOLAMENTO": "regolamento.regionale",
         "LEGGE STATUTARIA": "legge.statutaria.regionale",
         "LEGGE STATUTARIA REGIONALE": "legge.statutaria.regionale",
         # Abruzzo issues its regolamenti as decrees of the President ("n. 3/Reg."); the GU prints
         # them under these heads. The head is kept in law["form"].
         # "decreto": resolved by decree_kind
         "DECRETO DEL PRESIDENTE DELLA GIUNTA REGIONALE": "decreto",
         "DECRETO DEL PRESIDENTE DELLA REGIONE": "decreto",
         "DECRETO DEL PRESIDENTE DEL CONSIGLIO REGIONALE": "decreto",
         "DECRETO": "decreto",
         "LEGGE PROVINCIALE": "legge.provinciale",
         "DECRETO DEL PRESIDENTE DELLA PROVINCIA": "decreto",
         "DECRETO DEL PRESIDENTE DELLA GIUNTA PROVINCIALE": "decreto"}
_GU_CODE = re.compile(r"\s*\((?:\d{3}[A-Z][A-Z0-9]{4,5}|\d{2,4}R\d{3,4}[A-Z]?)\)\s*$")  # the GU's codice redazionale after the title
_ERRATA = re.compile(r"^(AVVISO DI RETTIFICA|ERRATA-CORRIGE|COMUNICATO)", re.I)
_BUR = re.compile(r"\(Pubblicat[ao]\s+nel\s+(?:Bollettino|B\.U\.R).*?(?:n\.\s*(\S+))?.*?del\s+(\d{1,2}\s*[°º]?\s+[a-z]+\s+\d{4})", re.I | re.S)


# the note that closes a law of Lombardia; after it comes the new text of the articles that the law amends (l.r. 33/1985, art. 2, third comma)
_APPROVED = re.compile(r"(?:[A-Z]\w+\s+)?\(?\s*Approvat[oa]\s+(?:dal\s+(?i:consiglio\s+regionale)\s+nella\s+seduta\s+del|"
                       r"con\s+deliberazione\s+del(?:la)?\s+(?i:consiglio|giunta)\s+(?i:regionale)\s+n\.)")
_NEW_TEXT = re.compile(r"(?:Si\s+riporta\s+(?:l'intera\s+norma|il\s+testo\s+risultante)|Nuovo\s+testo\s+de(?:gli|ll')\s*art)", re.I)
_ART = re.compile(r"Art(?:\.|icolo)\s", re.I)


def _unspace(s: str) -> str:
    """A letterspaced heading ("F i n a l i t a'", words apart by two spaces) -> "Finalita'"."""
    words = re.split(r"\s{2,}", s)
    toks = s.split()
    if len(toks) >= 4 and sum(len(t.rstrip("'")) == 1 for t in toks) >= 0.8 * len(toks):
        return " ".join(w.replace(" ", "") for w in words)
    return s


_ALONE = re.compile(r"Art(?:\.|icolo)\s*\d+(?:[ -]?(?:bis|ter|quater|quinquies))?\s*\.?$")


def reflow(pre: str) -> list:
    """GU <PRE> text (fixed width, wrapped at 69 columns) -> blocks. A paragraph starts on an
    indented line and goes on over the lines at column 0; an article head is a centred
    "Art. N"; its heading is the centred lines after it, or the lines up to comma 1."""
    lines = pre.split("\n")
    blocks, cur = [], []

    def flush(cls=""):
        nonlocal cur
        if cur:
            t = " ".join(" ".join(cur).split())
            if t:
                blocks.append({"t": t, "r": [], "cls": cls})
        cur = []

    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        s = line.strip()
        ind = len(line) - len(line.lstrip(" "))
        if not s:
            flush()
            i += 1
            continue
        alone = _ALONE.match(s) and (not cur or cur[-1].rstrip().endswith((".", ":")))  # at the margin, and not the end of a citation
        if (ind >= 8 or alone) and C.ART_HEAD.match(s) and len(s) < 40 and C.art_head(s) and len(C.art_head(s)[1]) <= 2:
            flush()
            blocks.append({"t": s, "r": [], "cls": "art"})
            i += 1
            # heading: centred lines, or wrapped lines up to comma 1
            head = []
            while i < len(lines) and not lines[i].strip():
                i += 1
            if i < len(lines):
                nxt = lines[i]
                nind = len(nxt) - len(nxt.lstrip(" "))
                if C.COMMA_HEAD.match(nxt.strip()) or C.ART_HEAD.match(nxt.strip()):
                    pass
                elif nind >= 4:
                    # centred lines; the first comma ("    1. ...") or a paragraph (indent under 8) ends it
                    while i < len(lines) and lines[i].strip() and len(lines[i]) - len(lines[i].lstrip(" ")) >= 4:
                        ln = lines[i].strip()
                        if head and (C.COMMA_HEAD.match(ln) or len(lines[i]) - len(lines[i].lstrip(" ")) < 8):
                            break
                        head.append(_unspace(ln))
                        i += 1
                elif nind == 0:
                    j, seen = i, 0
                    while j < len(lines) and seen < 8 and not re.match(r"^\s+1\.\s", lines[j]):
                        seen += bool(lines[j].strip())
                        j += 1
                    if j < len(lines) and re.match(r"^\s+1\.\s", lines[j]):
                        head = [x.strip() for x in lines[i:j] if x.strip()]
                        i = j
            if head:
                blocks.append({"t": " ".join(" ".join(head).split()), "r": [], "cls": "heading"})
            continue
        if ind >= 8 and re.match(r"^(?:Allegat|ALLEGAT|Tabella|TABELLA|Annesso|ANNESSO)\w*\b", s) and len(s) < 60:
            flush()
            blocks.append({"t": s, "r": [], "cls": "allegato"})
            i += 1
            continue
        if ind >= 1:
            flush()
        cur.append(s)
        i += 1
    flush()
    return blocks


def parse_stampa(raw: bytes) -> dict:
    doc = C.parse_html(raw)
    pres = [C.text_content(p) for p in C.find_all(doc, tag="pre")]
    title = pres[0].strip() if pres else ""
    texts = pres[1:]
    blocks = []
    for t in texts:
        blocks.extend(reflow(t))
    pub, bur = "", ""
    m = _BUR.search(" ".join(b["t"] for b in blocks[:3]))
    if m:
        pub = C.it_date(m.group(2)) or ""
        bur = m.group(1) or ""
    first = next((k for k, b in enumerate(blocks) if _ART.match(b["t"])), len(blocks))
    end = next((k for k in range(first, len(blocks)) if _NEW_TEXT.match(blocks[k]["t"])), len(blocks))
    blocks = blocks[:end - (end < len(blocks) and blocks[end - 1]["cls"] == "allegato")]
    cut = [k for k, b in enumerate(blocks) if b["cls"] == "allegato"]
    body = blocks[:cut[0]] if cut else blocks
    body = body[:next((k for k in range(first, len(body)) if _APPROVED.match(body[k]["t"])), len(body))]
    pre, arts = C.articles_from_blocks(body, heading_cls=("heading",))
    omitted, no_heads = "", False
    if not arts and cut and re.search(r"\bpromulg|\bE\s?m\s?a\s?n\s?a\b", " ".join(b["t"] for b in body), re.I):
        # since 2019 the Abruzzo acts are printed as the "Atto di promulgazione" with the law
        # itself as its "Allegato": that Allegato is the text
        end = cut[1] if len(cut) > 1 else len(blocks)
        pre2, arts2 = C.articles_from_blocks(blocks[cut[0] + 1:end], heading_cls=("heading",))
        if arts2:
            pre, arts, cut = pre2, arts2, cut[1:]
    if not arts:
        if "NON PRESENTE IN B.D." in " ".join(texts):
            omitted = "provvedimento non presente nella banca dati della GU"
        elif "Parte di provvedimento in formato grafico" in " ".join(texts):
            omitted = "testo solo in immagine nella GU"
        elif any(re.search(r"(?:^|\))\W*omissis\W*$", b["t"], re.I) for b in body):
            omitted = "testo omesso nella GU (Omissis)"
        elif sum(len(b["t"]) for b in body if not _BUR.search(b["t"])) > 200:
            arts, no_heads = [C.text_part(body)], True  # text without "Art." heads: one pseudo-article
    parts = [{"name": "", "articles": arts}]
    for n, k in enumerate(cut):
        end = cut[n + 1] if n + 1 < len(cut) else len(blocks)
        seg = blocks[k + 1:end]
        _, aa = C.articles_from_blocks(seg, heading_cls=("heading",), cut_formula=False)
        if not aa and seg:
            aa = [C.text_part(seg)]
        parts.append({"name": blocks[k]["t"], "articles": aa})
    return {"title": " ".join(title.split()), "pub": pub, "bur": bur, "articles": arts, "parts": parts,
            "pre": pre, "nblocks": len(blocks), "omitted": omitted, "no_heads": no_heads}


_APPROVES = re.compile(r"(approvat|emanat)\w*\s.{0,80}regolament|regolament.{0,200}(testo\s+)?allegat", re.I | re.S)


def _decree_text(law: dict) -> None:
    """A decree of the President that issues a regolamento: the GU prints the decree ("E'
    approvato il regolamento ... nel testo allegato") and then, as its Allegato, the regolamento.
    The regolamento becomes the text (part ""), the decree a part "Decreto di emanazione". When
    the GU prints the decree alone, the regolamento's text is missing and is marked so."""
    parts = law["parts"]
    main = parts[0]["articles"]
    words = " ".join(c["t"] for a in main for c in a["c"])
    numbered = lambda arts: any(a["d"] is not None for a in arts)  # noqa: E731
    if len(parts) > 1 and numbered(parts[1]["articles"]) and (
            not numbered(main) or (len(main) <= 2 and _APPROVES.search(words))):
        law["parts"] = ([{"name": "", "articles": parts[1]["articles"]}]
                        + ([{"name": "Decreto di emanazione", "articles": main}] if main else []) + parts[2:])
    elif (law["kind"].startswith("regolamento") and not numbered(main) and len(parts) == 1
          and re.search(r"testo\s+allegato|allegato\s+al\s+presente", words, re.I) and not law.get("text_missing")):
        law["text_missing"] = "la GU riporta solo il decreto di emanazione; il testo del regolamento allegato manca"
        law["status_note"] += "; " + law["text_missing"]


def convert_region(region: str, out=None, kinds=None, write=True):
    """Model of one region's acts as published in the GU (testo originario); kinds: only these."""
    raw = os.path.join(C.RAW, NAME)
    with open(os.path.join(raw, "index.json")) as f:
        idx = json.load(f)
    mine = filed(idx["acts"], region)
    laws, problems, seen = {}, [], {}
    for a in mine:
        if MISFILED.get(a["code"], region) != region:
            problems.append({"code": a["code"], "head": a["head"], "problem":
                             f"an act of {MISFILED[a['code']]}, filed under {region}; not taken"})
            continue
        m = _HEAD.match(a["head"])
        path = os.path.join(raw, "acts", f"{a['gu_date']}_{a['code']}.html")
        if not m and os.path.exists(path):
            # the issue's index leaves the date out ("LEGGE REGIONALE , n. 4"): the act's own heading has it
            with open(path, "rb") as f:
                t = parse_stampa(f.read())["title"]
            m2 = _HEAD.match(t)
            # only an act head: "Modifiche alle LL.RR. 22 gennaio 1992, n. 4" is the title, citing another law
            if (m2 and KINDS.get(" ".join(m2.group(1).upper().split()))
                    and m2.group(5).rstrip(".,;") == re.sub(r"^.*n\.\s*", "", a["head"]).strip()):
                m = m2
        if not m:
            problems.append({"code": a["code"], "head": a["head"], "problem":
                             "errata, not an act" if _ERRATA.match(a["head"]) else
                             "no date: neither the GU index nor the act page gives one"
                             if re.match(r"^LEGGE REGIONALE\s*,\s*n\.", a["head"]) else
                             "no number: neither the GU index nor the act page gives one"
                             if re.match(r"^[A-Z' ]+\s\d{1,2}\s+[a-z]+\s+\d{4}\s*$", a["head"]) else
                             "statuto: the GU prints the promulgation only, the text is omitted (Omissis)"
                             if a["head"].upper().startswith("STATUTO") else "head not read"})
            continue
        kname = " ".join(m.group(1).upper().split())
        if not _belongs(region, kname):
            problems.append({"code": a["code"], "head": a["head"], "problem": "other_level: " + (
                "a Trentino-Alto Adige act filed under the Province" if region in PROVINCES
                else "a provincial head filed under the Region") + "; not taken"})
            continue
        seen[kname] = seen.get(kname, 0) + 1
        kind = KINDS.get(kname)
        if kind == "decreto":
            kind = decree_kind(region, kname, a["title"])
        if kinds and kind not in kinds:
            continue
        if not kind:
            problems.append({"code": a["code"], "problem": "kind not mapped", "head": a["head"]})
            continue
        date = C.it_date(f"{m.group(2)} {m.group(3)} {m.group(4)}")
        number = m.group(5).rstrip(".,;")
        if not os.path.exists(path):
            problems.append({"code": a["code"], "problem": "not downloaded", "head": a["head"]})
            continue
        with open(path, "rb") as f:
            p = parse_stampa(f.read())
        key = C.law_key(kind, region, date, number)
        law = {"key": key, "issuer": issuer(region), "kind": kind, "date": date, "number": number,
               "title": _GU_CODE.sub("", a["title"] or p["title"]), "pub": p["pub"], "version": date,
               "status": "", "status_note": "testo originario (GU 3a Serie Speciale); stato di vigenza non noto da questa fonte",
               "source": f"{G}/atto/regioni/caricaDettaglioAtto/originario?atto.dataPubblicazioneGazzetta={a['gu_date']}&atto.codiceRedazionale={a['code']}",
               "gu": {"date": a["gu_date"], "num": a["gu_num"], "code": a["code"]},
               "parts": p["parts"]}
        if kname.startswith("DECRETO"):
            law["form"] = kname.lower()
            _decree_text(law)
        if p["omitted"]:
            law["text_missing"] = p["omitted"]
            law["status_note"] += "; " + p["omitted"]
        if p["no_heads"]:
            law["no_article_heads"] = True
        if key in laws:  # republished (errata, testo coordinato): keep the first, note the second
            laws[key].setdefault("gu_also", []).append(law["gu"])
            continue
        laws[key] = law
    if not write:
        return list(laws.values()), problems, seen
    path = C.write_model(region, list(laws.values()), out)
    print(f"{region}: {len(laws)} acts -> {path}; kinds {seen}; {len(problems)} problems")
    return list(laws.values()), problems, seen


def _has_text(act: dict) -> bool:
    return any(x.get("c") for p in act["parts"] for x in p["articles"])


def lacking(entries: list, model: list) -> list:
    """The entries of the index that are acts which the model of the Region has without text."""
    need = {(a["kind"], a["date"][:4], a["number"]) for a in model if not _has_text(a)}
    return [e for e in entries if (m := _HEAD.match(e["head"]))
            and (KINDS.get(" ".join(m.group(1).upper().split())), m.group(4), m.group(5).rstrip(".,;")) in need]


def _model(region: str) -> str:
    return os.path.join(C.ROOT, "data", "model", "regions", f"{region}.jsonl.gz")


def with_texts(acts: list, printed: list) -> list:
    """The acts of a Region's model with the text that the Gazzetta printed of those that have none, found by kind, year and number
    (the two print another day for some); then the acts that only the Gazzetta has, whose status nothing tells."""
    of = {}
    for g in printed:
        of.setdefault((g["kind"], g["date"][:4], g["number"]), g)
    out = []
    for a in acts:
        g = of.pop((a["kind"], a["date"][:4], a["number"]), None)
        if g and not _has_text(a):
            a = {**{k: v for k, v in a.items() if k != "text_missing"}, "parts": g["parts"] if g["parts"] and not g.get("text_missing") else [],
                 "gu": g["gu"], **{k: g[k] for k in ("text_missing", "no_article_heads", "gu_also") if k in g}}
            if a["parts"]:
                a["text"] = TEXT
        out.append(a)
    return out + [{**g, "text": TEXT} if g["parts"] and not g.get("text_missing") else g for g in of.values()]


def _read(path: str) -> list:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def tell_sources(region: str, pages: list, acts: int, path: str):
    """Write in data/sources-regions.json what was read from the Gazzetta for a Region that has a source of its own."""
    data = []
    for p in pages:
        with open(p, "rb") as f:
            data.append(f.read())
    when = [dt.datetime.fromtimestamp(os.path.getmtime(p), dt.timezone.utc).isoformat(timespec="seconds") for p in pages]
    with open(path, encoding="utf-8") as f:
        sources = json.load(f)
    sources[region]["gu_texts"] = {
        "site": G, "acts": acts, "rule": "the text that the GU 3a Serie Speciale printed, for the acts that the Region's own source gives with none",
        "pages": {"count": len(pages), "bytes": sum(map(len, data)),
                  "sha256_of_sorted_sha256": hashlib.sha256("\n".join(sorted(hashlib.sha256(d).hexdigest() for d in data)).encode()).hexdigest(),
                  "first": min(when, default=""), "last": max(when, default="")}}
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(sources, ensure_ascii=False, indent=1) + "\n")


def texts(args):
    """Write the models again, each in its order, with the texts of the Gazzetta."""
    for region in args.regions:
        path = _model(region)
        acts = _read(path)
        with tempfile.TemporaryDirectory() as tmp:
            _, problems, _ = convert_region(region, out=tmp)
            out = with_texts(acts, _read(os.path.join(tmp, f"{region}.jsonl.gz")))
        with gzip.open(path + ".part", "wt", encoding="utf-8") as f:
            f.writelines(json.dumps(a, ensure_ascii=False, separators=(",", ":")) + "\n" for a in out)
        os.replace(path + ".part", path)
        for p in problems:
            if not p["problem"].startswith(("errata", "not downloaded")):  # an act that the Region's own source gives with its text need not be there
                print(p)
        read = [os.path.join(C.RAW, NAME, "acts", f"{a['gu']['date']}_{a['gu']['code']}.html") for a in out if "date" in a.get("gu", {})]
        tell_sources(region, [p for p in read if os.path.exists(p)], sum(a.get("text") == TEXT for a in out), os.path.join(C.ROOT, "data", "sources-regions.json"))
        print(f"{region}: {len(acts)} acts, {sum(a.get('text') == TEXT for a in out)} now with the text of the Gazzetta, "
              f"{len(out) - len(acts)} that only the Gazzetta has")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="step", required=True)
    sub.add_parser("index")
    p = sub.add_parser("acts")
    p.add_argument("regions", nargs="+", choices=sorted(EMETTITORE))
    p.add_argument("--kinds", nargs="*", default=[], help="only these model kinds, e.g. regolamento.regionale")
    p.add_argument("--lacking", action="store_true", help="only the acts that the Region's model has without text")
    p = sub.add_parser("texts", help="fill in the acts that a Region's model has without text")
    p.add_argument("regions", nargs="+", choices=["lombardia", "veneto"])
    args = ap.parse_args()
    {"index": index, "acts": acts, "texts": texts}[args.step](args)


if __name__ == "__main__":
    main()
