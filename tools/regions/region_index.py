"""Index every regional law: its status and the designations of its articles and commi.

  python3 -I tools/regions/region_index.py

Reads data/model/regions/*.jsonl.gz (the converters in tools/regions/) and writes
data/model/regions/index.pkl:

  acts[key]  an Act, as tools/state/index.py builds one: kind "legge.regionale" (or
             "regolamento.regionale"), status "live" or
             "repealed" (the source says the law is repealed in full), parts with the article map
  src[key]   the model file it comes from ("toscana")
  dn[(region, date, number)]   -> key
  yn[(region, year, number)]   -> [key, ...]

The status comes from the source (a law repealed in full: "(Legge abrogata da ...)" on
Demetra, "[Abrogata con ...]" and an empty body in the Tuscan files), not from the articles.
"""
import glob
import gzip
import json
import os
import pickle
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "state"))
import common  # noqa: E402
import index as stix  # noqa: E402  (tools/state/index.py)
import cite  # noqa: E402  (tools/cite.py)

INDEX = os.path.join(common.MODEL, "index.pkl")


def region_of(key: str) -> str:
    """"legge.regionale.emilia.romagna:1994-05-12;19" -> "emilia.romagna" (a regulation,
    "regolamento.regionale.piemonte:...", or "legge.statutaria.regionale.lombardia:...", too)."""
    m = (re.match(r"[a-z.]*?\.regionale\.([^:]+):", key) or re.match(r"legge\.statutaria\.([^:]+):", key)
         or re.search(r"\.(provincia\.[a-z]+):", key)  # "legge.provinciale.provincia.trento:1993-08-12;20"
         or re.match(r"[a-z.]*?\.regione\.([^:]+):", key))  # "decreto.presidente.regione.valle.d.aosta:1992-06-24;647"
    return m.group(1)


def kind_of(key: str) -> str:
    m = re.match(r"(.+)\.provincia\.[a-z]+:", key)
    if m:
        return m.group(1)  # "legge.provinciale", "decreto.presidente.provincia"
    m = re.match(r"(.+\.regione)\.[a-z.]+:", key)
    if m:
        return m.group(1)  # "decreto.presidente.regione"
    if ".regionale." not in key:
        return "legge.statutaria"  # "legge.statutaria.marche:2005-01-08;1"
    return key.split(".regionale.")[0] + ".regionale"


def repeal_part(note: str) -> str:
    """The part of a long note that says who repealed ("Articolo prima sostituito con ..., ed ora
    abrogato con l.r. 6 dicembre 2017, n. 68, art. 12."): the index keeps 160 characters."""
    # the last "abrogato con / da / dall'articolo", not an "abrogate" inside a quoted title ("è stata
    # abrogata dall'articolo 3 della legge regionale 5 dicembre 2005, n. 21 "Riordino normativo ed
    # abrogazione espressa di leggi tacitamente abrogate ...")
    hits = (list(re.finditer(r"abrogat\w*\s*,?\s*(?:(?:l['’]\s*)?articolo\s+|(?:il\s+)?comma\s+)?"
                             r"(?:dall['’]|(?:con|da|dal|dalla|dai|dagli|ai\s+sensi)(?=\W|l\.))", note or "", re.I))
            or list(re.finditer(r"abrogat(?!iv)", note or "", re.I)))  # not "fermi restando gli effetti abrogativi"
    if len(note or "") > 150 and hits:
        return note[max(0, hits[-1].start() - 30):]
    return note


# "Art. 29" alone on a line of a comma, outside quotation marks, for an article the law does not have
# after its last one: the source ran the next article into the comma before it (Lazio, Campania)
_HEADING = re.compile(r"(?:^|\n)\s*(?:Art\.?|ARTICOLO|Articolo)\s*(\d+)\.?\s*(?=\n|$)")


_OMISSIS = re.compile(r"^\s*[(\[]?\s*omissis\s*[)\]]?[\s.]*$", re.I)


def merged_heading(arts: list, nums: set) -> bool:
    top = max(nums) if nums else 0
    for x in arts:
        for c in x["c"]:
            t = c.get("t") or ""
            for m in _HEADING.finditer(t):
                if int(m.group(1)) > top and not any(a <= m.start(1) < b for a, b in cite.quoted_spans(t)):
                    return True
    return False


def act_of(a: dict):
    parts = []
    for p in a["parts"]:
        arts = []
        for x in p["articles"]:
            if x.get("x"):
                x = {**x, "note": repeal_part(x.get("note") or " ".join(x.get("notes") or []))}
            # a repealed comma's note names the act that repealed it ("Abrogato." / "Comma abrogato
            # con l.r. ..."): the index keeps the note, not the stub
            x = {**x, "c": [{**c, "t": repeal_part(" ".join(c["notes"]))} if c.get("x") and c.get("notes") else c
                            for c in x["c"]]}
            if x.get("omissis") or (x["c"] and all(_OMISSIS.match(c.get("t") or "") for c in x["c"])):
                x = {**x, "c": []}  # "(Omissis)": the source leaves the text out, so its commi are not known
            # "5 ter)": a comma number with a bracket for the dot
            x["c"] = [{**c, "n": re.sub(r"\)\s*$", ".", c["n"])} if re.match(r"^\d+(?:\s*[a-z]+)?\s*\)\s*$", c.get("n") or "") else c
                      for c in x["c"]]
            arts.append({**x, "d": common.desig_of(x)})
        am = stix.article_map(arts)
        for lo, hi, note in p.get("gone", []):
            note = repeal_part(note)
            # the articles of a title repealed in full (tools/regions/toscana.py): every plain number
            # between the article before the title and the article after it
            if hi is None:
                continue
            for k in range(lo + 1, hi):
                am.setdefault((k, 0, 0, 0), (True, {}, note[:160], {}))
        bad = sum(1 for x in arts if x.get("d") is None and not re.search(r"\bunic[oa]\b", x.get("n") or "", re.I))
        nums = {d[0] for d in am}
        if nums and not parts and set(range(1, max(nums) + 1)) - nums:
            # plain numbers missing below the last article: the source dropped some articles (Toscana
            # leaves out the chapters a later law repealed, "Legge parzialmente abrogata con ..."), so
            # an article not found may be one of them; refs.choose_part says "unknown", not "missing"
            bad += 1
        if not parts and merged_heading(arts, nums):
            bad += 1  # the source ran the next article into a comma: its articles are not all there
        parts.append((p["name"], am, len(arts), bad))
    if not any(n for _, _, n, _ in parts):
        parts = []  # no article text at the source (an old law kept as a scanned annex): refs.check says "unknown"
    if str(a.get("text") or "").startswith(("original", "originale")) or a["status"] not in ("live", "repealed"):
        # an original text (a bulletin's; Basilicata says "originale (elenco: Testo = Originale)"):
        # articles added since are not in it and repealed ones not marked, so a reference to an article of it is "unknown"; the law is checked as a whole
        parts = []
    return stix.Act(kind_of(a["key"]), a["date"], a["number"], a.get("title", ""), a["status"],
                    repeal_part(a.get("status_note") or ""), parts)


def merged(a: dict, b: dict):
    """A law the source splits over two pages (Lazio: "(artt. 1-90)" and "(artt. 91-209)"), as one law:
    the articles of both bodies in order, then the other parts. None for two different acts that
    share a key (another status or title)."""
    if a.get("status") != b.get("status") or (a.get("title") or "").lower()[:30] != (b.get("title") or "").lower()[:30]:
        return None
    body = [p for p in a["parts"] + b["parts"] if not p.get("name")]
    seen, arts = set(), []
    for p in body:
        for art in p["articles"]:
            d = common.desig(art["n"])
            if d and tuple(d) not in seen:
                seen.add(tuple(d))
                arts.append(art)
    arts.sort(key=lambda art: tuple(common.desig(art["n"])))
    rest = [p for p in a["parts"] + b["parts"] if p.get("name")]
    return {**a, "parts": [{**(body[0] if body else {}), "name": "", "articles": arts}] + rest}


_KEY = re.compile(r'"key":\s*"([^"]+)"')


def build() -> dict:
    acts, src = {}, {}
    dn, yn = {}, defaultdict(list)
    seen, twice = set(), set()  # keys a source gives more than once
    for path in common.models():
        for line in gzip.open(path, "rt", encoding="utf-8"):
            m = _KEY.search(line)
            if m:
                (twice if m.group(1) in seen else seen).add(m.group(1))
    first = {}
    for path in common.models():
        slug = os.path.basename(path)[:-len(".jsonl.gz")]
        for line in gzip.open(path, "rt", encoding="utf-8"):
            a = json.loads(line)
            k = a.get("key")
            if not k:
                continue
            if k in acts:
                m = merged(first[k], a) if k in first else None
                if m:
                    first[k], acts[k] = m, act_of(m)
                elif k in first and a.get("status") == "repealed" and first[k].get("status") != "repealed":
                    first[k], acts[k] = a, act_of(a)  # two copies of one law, the newer saying it was repealed
                continue
            if k in twice:
                first[k] = a
            acts[k], src[k] = act_of(a), slug
            if not k.startswith(("legge.regionale.", "legge.provinciale.")):
                continue  # regulations are indexed, but the words name a law by date and number
            r = region_of(k)
            dn[(r, a["date"], str(a["number"]))] = k
            yn[(r, a["date"][:4], str(a["number"]))].append(k)
    return {"acts": acts, "src": src, "dn": dn, "yn": dict(yn)}


def load() -> dict:
    with open(INDEX, "rb") as f:
        ix = pickle.load(f)
    ix["acts"] = {k: stix.Act(*a) for k, a in ix["acts"].items()}
    return ix


# Sardegna's database shows repealed text in square brackets, with the editors' note ("Legge abrogata
# dall'art. 4, comma 4, legge regionale 20 ottobre 2016, n. 24 ...") on an article or a comma, and
# says the law is in force all the same (its validity is "approximated"): 437 such laws were read as
# live, and bracketed commi of live laws as text in force.
_LAW_REPEALED_NOTE = re.compile(r"\s*Legge\s+abrogata\b", re.I)


def bracketed(art: dict) -> list:
    """For each comma of an article, whether it stands inside "[ ... ]" (the bracket opened and closed
    within the article)."""
    out = [False] * len(art.get("c", []))
    start = None
    for i, c in enumerate(art.get("c", [])):
        t = (c.get("t") or "").strip()
        if start is None and t.startswith("["):
            start = i
        if start is not None and t.endswith("]"):
            out[start:i + 1] = [True] * (i + 1 - start)
            start = None
    return out


def sardegna_repeals(a: dict) -> dict:
    """The law as its brackets and notes say: repealed in full when a note says "Legge abrogata", a
    bracketed comma repealed."""
    note = next((n for p in a.get("parts", []) for x in p.get("articles", [])
                 for y in [x] + x.get("c", []) for n in (y.get("notes") or []) if _LAW_REPEALED_NOTE.match(n)), None)
    if a.get("status") == "live" and note:
        a = {**a, "status": "repealed", "status_note": note}
    parts = []
    for p in a.get("parts", []):
        arts = []
        for x in p.get("articles", []):
            br = bracketed(x)
            if any(b and not c.get("x") for b, c in zip(br, x.get("c", []))):
                x = {**x, "c": [{**c, "x": True} if b else c for b, c in zip(br, x["c"])]}
                if all(c.get("x") for c in x["c"]) and not x.get("x"):
                    # every comma in brackets: the article is gone
                    x = {**x, "x": True, "note": next((n for c in x["c"] for n in (c.get("notes") or [])), "")}
            arts.append(x)
        parts.append({**p, "articles": arts})
    return {**a, "parts": parts}


def normalise() -> None:
    """Rewrite the Sardegna file as its brackets and notes say (idempotent)."""
    path = os.path.join(common.MODEL, "sardegna.jsonl.gz")
    if not os.path.exists(path):
        return
    n = 0
    with gzip.open(path, "rt", encoding="utf-8") as f, gzip.open(path + ".tmp", "wt", encoding="utf-8") as o:
        for line in f:
            if not line.strip():
                continue
            a = json.loads(line)
            b = sardegna_repeals(a)
            n += b != a
            o.write(json.dumps(b, ensure_ascii=False) + "\n")
    os.replace(path + ".tmp", path)
    print("sardegna:", n, "laws read again from their brackets and notes")


def main() -> None:
    normalise()
    ix = build()
    with open(INDEX + ".tmp", "wb") as f:
        pickle.dump({**ix, "acts": {k: tuple(a) for k, a in ix["acts"].items()}}, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(INDEX + ".tmp", INDEX)
    from collections import Counter
    print(len(ix["acts"]), "regional laws", Counter((ix["src"][k], a.status) for k, a in ix["acts"].items()))


if __name__ == "__main__":
    main()
