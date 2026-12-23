"""Regional regulations of Sicilia, Sardegna, Basilicata and Calabria from the Gazzetta Ufficiale,
3a Serie Speciale "Regioni" (from 1988), for the regions whose own banca dati has none.

  python3 -I tools/regions/gu_regolamenti.py fetch     # every regulation the GU index lists
  python3 -I tools/regions/gu_regolamenti.py check     # count what each region gets

The GU republishes regional acts "a scopo informativo", in their original text. It carries
only the regulations a region sent to it (the Sicilian "decreti presidenziali" that issue a
regolamento, the Sardinian "decreti del Presidente della Giunta"), so the set is not complete,
and the status of each act (in force, amended, repealed) is not known from this source:
status "" and version = the act's date (the text as first published), as
tools/regions/gu_regioni.py does for Abruzzo and Molise.

Source: https://www.gazzettaufficiale.it (Istituto Poligrafico e Zecca dello Stato)
  index: sources/gu-regioni-index.json (tools/regions/gu_regioni.py index: every issue since 1988)
  act:   POST /atto/stampa/regioni/originario (dataPubblicazioneGazzetta, codiceRedazionale,
         creaHTML; the whole act, title in the first <PRE>, text in the others)

Each act: a decree (often an "Articolo unico" that approves the regulation "nel testo allegato")
and, after "ALLEGATO", the regulation itself: the decree's articles are the first part, the
annex a part named as the source names it.
"""
import argparse
import html as H
import json
import os
import re
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402
import southcommon as sc  # noqa: E402

G = "https://www.gazzettaufficiale.it"
STAMPA = G + "/atto/stampa/regioni/originario"
SOURCE = G + "/atto/regioni/caricaDettaglioAtto/originario?atto.dataPubblicazioneGazzetta={d}&atto.codiceRedazionale={c}"
NOTE = ("testo originario (Gazzetta Ufficiale, 3a Serie Speciale); stato di vigenza non noto da questa fonte; "
        "la GU riporta solo i regolamenti che la Regione le ha trasmesso")


def index():
    p = os.path.join(sc.SHARED, "sources", "gu-regioni-index.json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def regulations(idx, region=None):
    """The GU entries of a regulation: an act whose head is not a law and whose title names a
    regolamento ("DECRETO PRESIDENZIALE 26 marzo 1991, n. 37" - "Regolamento di esecuzione ...")."""
    out = []
    for a in idx["acts"]:
        regs = [r for r, names in sc.GU_NAMES.items() if a["emettitore"] in names]
        if not regs or (region and regs[0] != region):
            continue
        m = sc.GU_HEAD.match(a["head"])
        if not m or " ".join(m.group(1).upper().split()) in sc.GU_LAW:
            continue
        if not re.search(r"regolament", a["title"], re.I) and not re.match(r"REGOLAMENTO", a["head"], re.I):
            continue
        if not re.match(r"DECRETO|REGOLAMENTO", a["head"], re.I):
            continue  # a deliberation of the Council approving its own rules: not a numbered regolamento regionale
        out.append(dict(a, region=regs[0], kind_head=" ".join(m.group(1).split()),
                        date=sc.it_date(f"{m.group(2)} {m.group(3)} {m.group(4)}"), number=m.group(5).rstrip(".,;")))
    return out


def rel(a):
    return f"acts/{a['gu_date']}_{a['code']}.html"


def fetch(args):
    f = sc.Fetcher("gu")
    acts = regulations(index())
    print(f"{len(acts)} regulations in the GU index", flush=True)
    for k, a in enumerate(acts):
        y, m, d = a["gu_date"].split("-")
        form = {"annoVigenza": y, "meseVigenza": str(int(m)), "giornoVigenza": str(int(d)),
                "dataPubblicazioneGazzetta": a["gu_date"], "codiceRedazionale": a["code"], "creaHTML": "Visualizza"}
        try:
            f.get_file(STAMPA, rel(a), data=urllib.parse.urlencode(form).encode(),
                       headers={"Content-Type": "application/x-www-form-urlencoded"})
        except sc.Blocked as e:
            print("BLOCKED", e, flush=True)
            return 1
        if (k + 1) % 25 == 0:
            print(f"{k + 1}/{len(acts)}", flush=True)
    print("fetch complete", flush=True)
    return 0


# ---------------------------------------------------------------------------------------------

ART = re.compile(r"^(?:Art(?:icolo|\.)\s*(\d+)(?:\s*[-\s]?\s*(?:%s))?|Art(?:icolo|\.)\s*unico)\s*\.?\s*$" % sc.LATIN, re.I)
ANNEX = re.compile(r"^(?:ALLEGATO|Allegato|ANNESSO|Annesso|TABELLA|Tabella)\b.{0,40}$")
ENACT = re.compile(r"^(?:Decreta|Emana|Promulga|Adotta)\s*:?\s*$|il\s+seguente\s+regolamento\s*:?\s*$", re.I)
SIGNED = re.compile(r"^(?:Palermo|Cagliari|Potenza|Catanzaro|Roma),\s*(?:addì\s*|li\s*)?\d{1,2}\b", re.I)
PUB = re.compile(r"\(\s*Pubblicat[oa]\s+nel(?:la)?\s+(?:Gazzetta|Bollettino|B\.U\.).*?del\s+(\d{1,2}\s*[°º]?\s+[a-z]+\s+\d{4})", re.I | re.S)


def lines_of(pre):
    """GU <PRE> (fixed width, wrapped at about 69 columns) -> [(text, centred)]: a paragraph
    starts on an indented line and goes on over the lines at column 0; a line indented by 8 or
    more on its own (an article head, a Capo, a signature) is centred."""
    out = []
    cur = None
    for raw in pre.split("\n"):
        line = raw.rstrip()
        s = line.strip()
        ind = len(line) - len(line.lstrip(" "))
        if not s:
            cur = None
            continue
        if ind >= 8:
            out.append([s, True])
            cur = None
        elif ind >= 1 or cur is None:
            out.append([s, False])
            cur = out[-1]
        else:
            cur[0] = (cur[0][:-1] + s) if cur[0].endswith("-") and re.match(r"[a-zà-ù]", s) else cur[0] + " " + s
    return [(" ".join(t.split()), c) for t, c in out]


def article_heads(items) -> set:
    """The paragraphs that are only "Art. N." (centred, or at column 0 in some acts) and not of a
    quoted text: in an open quotation, or at column 0 after a line that ends with a colon."""
    numbers = []
    for i, (t, centred) in enumerate(items):
        after_colon = any(numbers) and not centred and items[i - 1][0].endswith(":")
        d = ART.match(t) and not after_colon and (sc.desig_of(t) or (1, 0))
        numbers.append((d[0], d[1]) if d else None)
    start = next((i for i, n in enumerate(numbers) if n), 0)
    own = common.own_numbers(numbers[start:], [t for t, _ in items[start:]], sc.marks_open, starts=common.QUOTED_HEAD)
    return {start + i for i in own}


def articles(items, eid_prefix=""):
    """[(text, centred)] -> (head lines, articles, gone)."""
    lay = sc.Layout()
    want_heading = False
    heads = article_heads(items)
    for i, (t, centred) in enumerate(items):
        if i in heads:
            lay.article({"n": t.rstrip(" ."), "h": "", "p": []})
            want_heading = True
            continue
        a = lay.arts[-1] if lay.arts else None
        if a is not None and want_heading and centred and not sc.struct_head(t) and not a["p"]:
            a["h"] = (a["h"] + " " + t).strip()
            continue
        want_heading = False
        lay.line(t, t)
    out = []
    for a in lay.arts:
        label = sc.label_of_num(a["n"]) or "unico"
        eid = eid_prefix + "art_" + re.sub(r"\W+", "-", label).strip("-")
        # the place, date and signatures after the last article are not text of the act
        ps = a["p"]
        k = next((i for i, p in enumerate(ps) if SIGNED.match(p)), None)
        if k is not None:
            del ps[k:]
        commi = sc.split_commi(ps, eid)
        for c in commi:  # the original text: "omissis" is a part left out of the publication, not a repeal
            c.pop("x", None)
        out.append(sc.article(eid, a["n"], a["h"].strip("() "), commi))
    return lay.head, out, sc.gone_entries(lay.blocks, out)


def parse_act(raw: bytes):
    s = raw.decode("utf-8", "replace")
    pres = [H.unescape(re.sub(r"<[^>]+>", "", p)) for p in re.findall(r"<pre[^>]*>(.*?)</pre>", s, re.S | re.I)]
    if not pres:
        return None
    title = " ".join(pres[0].split())
    items = [x for p in pres[1:] for x in lines_of(p)]
    pub = ""
    m = PUB.search(" ".join(t for t, _ in items[:4]))
    if m:
        pub = sc.it_date(m.group(1)) or ""
    # annexes: a centred "ALLEGATO" (or the like) starts a new part
    cuts = [i for i, (t, c) in enumerate(items) if c and ANNEX.match(t)]
    segs = [(None, items[:cuts[0]] if cuts else items)]
    for j, i in enumerate(cuts):
        end = cuts[j + 1] if j + 1 < len(cuts) else len(items)
        segs.append((items[i][0], items[i + 1:end]))
    parts = []
    for name, seg in segs:
        if name is None:
            # the decree: what comes before "Decreta:" is its preamble
            k = next((i for i, (t, _) in enumerate(seg) if ENACT.search(t)), None)
            body = seg[k + 1:] if k is not None else seg
            _, arts, gone = articles(body)
            parts.append(dict({"name": "", "articles": arts}, **({"gone": gone} if gone else {})))
            continue
        head, arts, gone = articles(seg, eid_prefix=re.sub(r"\W+", "-", name.lower()).strip("-") + "__")
        part = {"name": name, "articles": arts}
        if gone:
            part["gone"] = gone
        if not arts and head:  # an annex in one block (a table, a form): one article with no number
            commi = sc.split_commi([t for t in head if t], "allegato")
            part["articles"] = [sc.article(re.sub(r"\W+", "-", name.lower()).strip("-") + "__art", "", "", commi)]
        parts.append(part)
    return {"title": title, "pub": pub, "parts": parts}


def records(region, problems=None, have=()):
    """Model records of a region's regulations from the cached GU acts (none without the index).
    have: keys already in the region's own model, left out."""
    problems = [] if problems is None else problems
    p = os.path.join(sc.SHARED, "sources", "gu-regioni-index.json")
    if not os.path.exists(p):
        return []
    raw_dir = os.path.join(sc.RAW, "gu")
    out = {}
    for a in regulations(index(), region):
        path = os.path.join(raw_dir, rel(a))
        if not os.path.exists(path):
            problems.append({"gu": a["code"], "problem": "GU act not downloaded", "head": a["head"]})
            continue
        act = parse_act(open(path, "rb").read())
        if act is None:
            problems.append({"gu": a["code"], "problem": "no text in the GU page", "head": a["head"]})
            continue
        if not any(pt["articles"] for pt in act["parts"]):
            problems.append({"gu": a["code"], "problem": "no articles found", "head": a["head"]})
        title = re.sub(r"\s*\(\d{3}R\d+\)\s*$", "", a["title"]) or act["title"]
        rec = sc.law_record(
            region, date=a["date"], number=a["number"], title=title,
            source=SOURCE.format(d=a["gu_date"], c=a["code"]), parts=act["parts"], status="",
            status_note=NOTE, pub=act["pub"], version=a["date"], kind="regolamento.regionale",
            extra={"text": "originale (Gazzetta Ufficiale, 3a Serie Speciale)", "act": a["kind_head"],
                   "gu": {"date": a["gu_date"], "num": a["gu_num"], "code": a["code"]}})
        if rec["key"] in have:
            continue
        if rec["key"] in out:  # published twice (an errata, a reprint): keep the first
            out[rec["key"]].setdefault("gu_also", []).append(rec["gu"])
            continue
        out[rec["key"]] = rec
    return list(out.values())


def check(args):
    for region in sc.GU_NAMES:
        probs = []
        recs = records(region, probs)
        arts = sum(len(p["articles"]) for r in recs for p in r["parts"])
        print(region, len(recs), "regulations,", arts, "articles,", len(probs), "problems", probs[:3])


def sources(args):
    acts = regulations(index())
    info = {
        "site": G, "publisher": "Istituto Poligrafico e Zecca dello Stato",
        "what": "Gazzetta Ufficiale, 3a Serie Speciale (Regioni), dal 1988: testo originario dei regolamenti "
                "regionali ripubblicati, per Sicilia, Sardegna e Calabria (assenti o incompleti nelle banche dati regionali)",
        "index": {"file": "sources/gu-regioni-index.json", "by": "tools/regions/gu_regioni.py index"},
        "act": {"url": STAMPA, "how": "POST dataPubblicazioneGazzetta, codiceRedazionale, creaHTML=Visualizza"},
        "regulations": {r: sum(1 for a in acts if a["region"] == r) for r in sc.GU_NAMES},
        "status": "non noto (testo originario); version = data dell'atto",
    }
    print(sc.write_sources("gu", info, name="gu-regolamenti-sud"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch")
    sub.add_parser("check")
    sub.add_parser("sources")
    args = ap.parse_args()
    return {"fetch": fetch, "check": check, "sources": sources}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
