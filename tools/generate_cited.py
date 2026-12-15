"""Generate the Lean data and theorems for the acts the corpus cites, and their results.

  python3 -I tools/generate_cited.py            write Cited/**, Cited.lean, AuditCited.lean, results/cited-*
  python3 -I tools/generate_cited.py --mutate   same, with one wrong expected id (the build must fail)

The cited acts form their own corpus (Cited.corpus), stored like the main one
(balanced trees, ItLaw.Basic). Each resolved citation becomes an ItLaw.Ref into
it, and the fault lists computed here in Python are stated as theorems that
the kernel re-proves from the data with `decide +kernel`.
"""
import csv
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from desig import show  # noqa: E402
from fetch_cited import SOURCES, family, folder  # noqa: E402
from fetch_held import HELD  # noqa: E402
from generate import ART_CHUNK, HEADER, REF_CHUNK, expected, lean_desig, lean_list, lean_tree, numbering, write  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, "data", "model")
OUT = os.path.join(ROOT, "Cited")
RESULTS = os.path.join(ROOT, "results")
HEADER_C = HEADER.replace("tools/generate.py", "tools/generate_cited.py")

ABBR = {"legge": "L.", "legge.costituzionale": "L. cost.", "decreto.legge": "D.L.",
        "decreto.legislativo": "D.Lgs.", "decreto.del.presidente.della.repubblica": "D.P.R.",
        "regio.decreto": "R.D.", "regio.decreto.legge": "R.D.L.", "regio.decreto.legislativo": "R.D.Lgs.",
        "decreto.legislativo.luogotenenziale": "D.Lgs.Lgt.", "decreto.legge.luogotenenziale": "D.L.Lgt.",
        "decreto.luogotenenziale": "D.Lgt.", "decreto.del.presidente.del.consiglio.dei.ministri": "D.P.C.M.",
        "decreto.legislativo.del.capo.provvisorio.dello.stato": "D.Lgs.C.P.S."}
IDENT = {"L.": "L", "L. cost.": "LCost", "D.L.": "DL", "D.Lgs.": "DLgs", "D.P.R.": "DPR", "R.D.": "RD",
         "R.D.L.": "RDL", "R.D.Lgs.": "RDLgs", "D.Lgs.Lgt.": "DLgsLgt", "D.L.Lgt.": "DLLgt", "D.Lgt.": "DLgt",
         "D.P.C.M.": "DPCM", "D.Lgs.C.P.S.": "DLgsCPS"}
SHORT = {"cc": "c.c.", "cp": "c.p.", "cost": "Cost.", "preleggi": "prel."}


def parse_key(key: str):
    m = re.match(r"^([a-z.]+):(\d{4})(?:-(\d{2})-(\d{2}))?;(\d+)$", key)
    kind, y, mo, d, n = m.groups()
    return kind, int(y), (f"{y}-{mo}-{d}" if mo else None), int(n)


def short_name(key: str) -> str:
    """'decreto.legislativo:1998-02-24;58' -> 'D.Lgs. 58/1998'."""
    kind, y, _, n = parse_key(key)
    return f"{ABBR.get(kind, kind)} {n}/{y}"


def lean_name(key: str) -> str:
    kind, y, _, n = parse_key(key)
    return f"{IDENT.get(ABBR.get(kind, ''), 'Act')}{n}_{y}"


def _ident(name: str) -> str:
    return "".join(w[:1].upper() + w[1:] for w in re.findall(r"[A-Za-z0-9]+", name))[:40]


def _apart(acts: list) -> None:
    """A name is a file name, and a disk that ignores case (macOS, Windows) holds two names that
    differ only in case as one file: R.D. 329/1938 annexes a "TESTO UNICO" and a "Testo unico".
    The later of two such names takes the next free number. So does the later of two equal names,
    which would otherwise be written over the first."""
    held = set()
    for a in acts:
        name, n = a["name"], 1
        while name.lower() in held:
            n += 1
            name = f"{a['name']}_{n}"
        held.add(name.lower())
        a["name"] = name


def load():
    """(acts, rows, sources). Each fetched act gives one Lean act for its own articles,
    plus one per annexed text made of articles. For an approval decree (one or two
    articles approving an annexed text, like the TULPS) the annexed text is the act
    its citations mean, and the decree's own articles are not used."""
    sources = {s["requested"]: s for s in json.load(open(SOURCES))["acts"]}
    acts = []
    for key in sorted({s["key"] for s in sources.values() if "key" in s}):
        m = json.load(open(os.path.join(MODEL, "cited", folder(key) + ".json")))
        src = next(s for s in sources.values() if s.get("key") == key)
        base = {"base": key, "urn": m["urn"], "source": src, "anomalies": m["anomalies"]}
        if m["approval_decree"]:
            (annex, arts), = m["annexes"].items()
            acts.append(dict(base, key=key, name=lean_name(key), short=short_name(key), part=annex,
                             articles=arts, main=True))
            continue
        acts.append(dict(base, key=key, name=lean_name(key), short=short_name(key), part=None,
                         articles=m["articles"], main=True))
        for annex, arts in sorted(m["annexes"].items()):
            acts.append(dict(base, key=f"{key}#{annex}", name=f"{lean_name(key)}_{_ident(annex)}",
                             short=f"{short_name(key)}, {annex}", part=annex, articles=arts, main=False))
    _apart(acts)
    rows = json.load(open(os.path.join(MODEL, "cited.json")))
    return acts, rows, sources


MONTHS = ["GENNAIO", "FEBBRAIO", "MARZO", "APRILE", "MAGGIO", "GIUGNO", "LUGLIO", "AGOSTO", "SETTEMBRE",
          "OTTOBRE", "NOVEMBRE", "DICEMBRE"]
_REPEALER = re.compile(r"ABROGAT[OA]\s+DA(?:L|LLA|LLO|I|GLI)?\s+[A-Z.\s]*?(\d{1,2})[°ºO]?\s+([A-Z]+)\s+(\d{4}),?\s+N\.\s*(\d+)")


def _repealed_by_citer(art: dict, citing_urn: str) -> bool:
    """The cited article's stub ("PROVVEDIMENTO ABROGATO DAL D.LGS. 7 SETTEMBRE 2005, N. 209")
    names the citing code itself: the code repealed it and still names it on purpose (the
    regime it replaced, a status acquired under it), so the citation is not stale."""
    m, c = _REPEALER.search(art.get("text") or ""), re.search(r"(\d{4})-(\d{2})-(\d{2});(\d+)", citing_urn)
    if not (art.get("repealed") and m and c and m.group(2) in MONTHS):
        return False
    return (int(m.group(3)), MONTHS.index(m.group(2)) + 1, int(m.group(1)), int(m.group(4))) == tuple(map(int, c.groups()))


LEAN_KIND = {"legge": "legge", "legge.costituzionale": "leggeCostituzionale", "decreto.legge": "decretoLegge",
             "decreto.legislativo": "decretoLegislativo", "decreto.del.presidente.della.repubblica": "dpr",
             "decreto.del.presidente.del.consiglio.dei.ministri": "dpcm", "regio.decreto": "regioDecreto",
             "regio.decreto.legge": "regioDecretoLegge", "regio.decreto.legislativo": "regioDecretoLegislativo",
             "decreto.legislativo.luogotenenziale": "decretoLegislativoLuogotenenziale",
             "decreto.legge.luogotenenziale": "decretoLeggeLuogotenenziale",
             "decreto.luogotenenziale": "decretoLuogotenenziale",
             "decreto.legislativo.del.capo.provvisorio.dello.stato": "decretoLegislativoCps"}


def _mismatch(cited: str, held: str) -> list:
    """What differs between the cited identity and the held one (ItLaw/Checks/Identity.lean, Named.mismatches)."""
    ck, _, cd, _ = parse_key(cited)
    hk, _, hd, _ = parse_key(held)
    return (["type"] if family(ck) != family(hk) else []) + (["date"] if cd and cd[5:] != hd[5:] else [])


def details(held: list, rows: list):
    """(named, proved, noted) for data/sources-held.json (tools/fetch_held.py): named are the Lean
    data, one per act downloaded under the citation's number and year; proved, those whose type
    or date differs, with one act under that number and year; noted, the rest without data."""
    citing = {}
    for r in rows:
        if r["status"] == "resolved":
            c = f"{r['citing_act']} {r['citing_label']}"
            if c not in citing.setdefault(r["act_key"], []):
                citing[r["act_key"]].append(c)
    named, proved, noted = [], [], []
    for h in held:
        key = h["cited"]
        base = {"cited": short_name(key), "cited_date": parse_key(key)[2], "citing": citing.get(key, []),
                "normattiva": (h["search"].get("found") or [""])[0], "hits": h["search"]["hits"]}
        if "held" not in h:
            noted.append(dict(base, reason=h.get("error", "")))
            continue
        got = h["held"]["urn"].split(":", 3)[3]  # urn:nir:stato:<kind>:<date>;<number>
        n = {"id": len(named), "cited_key": key, "held_key": got, "hits": h["search"]["hits"]}
        named.append(n)
        mm = _mismatch(key, got)
        same = n["hits"] == 1 and parse_key(key)[1] == parse_key(got)[1] and parse_key(key)[3] == parse_key(got)[3]
        if same and mm:
            proved.append(dict(base, id=n["id"], held=short_name(got), held_date=parse_key(got)[2], mismatch=mm,
                               proved=True))
        elif not mm:
            continue
        else:
            noted.append(dict(base, reason=f"{n['hits']} acts under that number and year"))
    return named, proved, noted


def _lean_id(key: str) -> str:
    kind, y, date, n = parse_key(key)
    mo, d = (int(date[5:7]), int(date[8:10])) if date else (0, 0)
    return f"⟨.{LEAN_KIND[kind]}, {y}, {mo}, {d}, {n}⟩"


def gen_details(named: list, proved: list) -> str:
    rows = ",\n  ".join(f"⟨{n['id']}, {_lean_id(n['cited_key'])}, {_lean_id(n['held_key'])}, {n['hits']}⟩" for n in named)
    exp = ", ".join(f"({p['id']}, [{', '.join('.' + m for m in p['mismatch'])}])" for p in proved)
    return (HEADER_C + "import ItLaw.Checks.Identity\n\nopen ItLaw.Checks\n\nnamespace Cited.Details\n\n"
            "/-- Acts that citations name by a type or date Normattiva does not hold under their number and year:\n"
            "the act as the words give it, as the URN of the act Normattiva holds under that number and year\n"
            "gives it (data/sources-held.json), and how many acts Normattiva's search finds there. -/\n"
            f"def named : List Named := [\n  {rows}]\n\n"
            "/-- One act under each number and year: the premise of the comparison. -/\n"
            "theorem oneActEach : named.all Named.sameSlot = true := by decide +kernel\n\n"
            "/-- What is wrong in each citation: the type, the date, or both. -/\n"
            f"theorem wrong : wrongDetails named = [{exp}] := by decide +kernel\n\nend Cited.Details\n")


_TESTO_UNICO = re.compile(r"\s*(?:del|dal|nel|al|dello|dallo|nello|allo)\s+(?:citato\s+|predetto\s+)?testo\s+unico\b", re.I)


_CONVERTS = re.compile(r"\b(?:e'|sono|è)\s+convertit[oi]\s+in\s+legge\b", re.I)
_RATIFIES = re.compile(r"autorizzat[oa]\s+a\s+ratificare|\bad\s+aderire\b|piena\s+ed?\s+intera\s+esecuzione", re.I)


def _not_set_out(act, d):
    """Why the act's articles cannot hold article d although the citation is right, or None:
    a law of one article converting a decree-law (whose articles it sets out or amends in its
    text), or a law ratifying a treaty whose text Normattiva does not carry."""
    arts = act["articles"]
    if len(arts) == 1:
        text = arts[0].get("text") or ""
        if _CONVERTS.search(text) and not re.search(r"\btesto\s+seguente\b", text, re.I):
            return "a law of a single article converting a decree-law: the article is the decree-law's"
        if str(d[0]) in re.findall(r"^\s*Art\.\s*(\d+)\b", text, re.M):
            return "a law of a single article that sets out the converted text: the article is in that text"
    if len(arts) <= 3 and any(_RATIFIES.search(a.get("text") or "") for a in arts):
        return "an article of the treaty the law ratifies, whose text Normattiva's file does not carry"
    return None


def build_refs(acts, rows, sources):
    """One Ref per resolved citation, to the act's own articles (or the annexed text of an
    approval decree). When the article is not there but is in exactly one annexed text of
    the same act, a second Ref to that text is added: the kernel proves both facts."""
    index = {a["key"]: i for i, a in enumerate(acts)}
    pos_of = [{tuple(x["desig"]): i for i, x in enumerate(a["articles"])} for a in acts]
    refs, missing = [], []
    for r in rows:
        if r["status"] != "resolved":
            continue
        s = sources.get(r["act_key"], {})
        if "key" not in s:
            missing.append(dict(r, status="not_found", reason=f"act not found on Normattiva: {s.get('error', '')}"))
            continue
        t = index[s["key"]]
        d = tuple(r["article"])
        homes = [j for j, a in enumerate(acts) if a["base"] == s["key"] and not a["main"] and d in pos_of[j]]
        home = t if d in pos_of[t] else homes[0] if len(homes) == 1 else None
        if home is not None and _repealed_by_citer(acts[home]["articles"][pos_of[home][d]], r.get("citing_urn") or ""):
            missing.append(dict(r, status="historical", reason="repealed by the citing act itself"))
            continue
        why = home is None and _not_set_out(acts[t], d)
        if why:
            missing.append(dict(r, status="set_aside", reason=why))
            continue
        if d not in pos_of[t] and len(homes) == 1 and _TESTO_UNICO.match(r.get("target_raw") or ""):
            t = homes[0]  # "articolo 7 del testo unico ... sulle acque": the words name the annexed text
        ref = dict(r, id=len(refs), target=t, d=d, pos=pos_of[t].get(d, len(acts[t]["articles"])),
                   act_key=s["key"], twin=None)
        refs.append(ref)
        if d not in pos_of[t]:
            if len(homes) == 1:
                j = homes[0]
                refs.append(dict(r, id=len(refs), target=j, d=d, pos=pos_of[j][d], act_key=s["key"], twin=ref["id"]))
                ref["twin"] = refs[-1]["id"]
    return refs, missing


def gen_act(act) -> str:
    arts = [f"⟨{lean_desig(a['desig'])}, {'true' if a['repealed'] else 'false'}⟩" for a in act["articles"]]
    chunks = [arts[i:i + ART_CHUNK] for i in range(0, len(arts), ART_CHUNK)] or [[]]
    out = [HEADER_C, "import ItLaw.Basic\n", "open ItLaw\n", f"namespace Cited.Acts.{act['name']}\n"]
    for k, ch in enumerate(chunks):
        out.append(f"def part{k} : Act := {lean_tree(ch)}\n")
    out.append(f"/-- {act['short']} ({act['urn']}): {len(arts)} articles; in-order traversal is source order. -/")
    out.append("def arts : Act := " + lean_tree([(f"part{k}", len(ch)) for k, ch in enumerate(chunks)], sized=True) + "\n")
    out.append("/-- Positions in the tree are positions in source order (see `Tree.get_eq`). -/")
    out.append("theorem wf : arts.wf = true := by decide +kernel\n")
    out.append(f"end Cited.Acts.{act['name']}\n")
    return "\n".join(out)


def gen_corpus(acts) -> str:
    imports = "".join(f"import Cited.Acts.{a['name']}\n" for a in acts)
    body = lean_tree([f"Cited.Acts.{a['name']}.arts" for a in acts])
    return (HEADER_C + imports + "open ItLaw\n\nnamespace Cited\n\n"
            "/-- The acts the corpus cites, in fixed order: " + ", ".join(a["short"] for a in acts) + ". -/\n"
            f"def corpus : Corpus := {body}\n\nend Cited\n")


def gen_numbering(acts) -> str:
    out = [HEADER_C, "import Cited.Corpus\n", "open ItLaw\n", "namespace Cited.Numbering\n"]
    for a in acts:
        n = a["name"]
        breaks, wit, gaps = numbering(a)
        out.append(f"def wit{n} : List (Nat × Nat) := {lean_list([f'({i}, {j})' for i, j in wit], 10)}\n")
        out.append(f"/-- {a['short']}: every designation strictly follows the previous one, except at these positions. -/")
        out.append(f"theorem {n}_order : orderBreaks Cited.Acts.{n}.arts = "
                   f"{lean_list([str(x) for x in breaks], 20)} := by decide +kernel\n")
        out.append(f"/-- {a['short']}: the witness list covers exactly the articles that need a predecessor. -/")
        out.append(f"theorem {n}_needs : needsPred Cited.Acts.{n}.arts = wit{n}.map Prod.fst := by decide +kernel\n")
        out.append(f"/-- {a['short']}: articles whose predecessor designation (bis before ter, .1 before .2) is missing. -/")
        out.append(f"theorem {n}_gaps : gapFaults Cited.Acts.{n}.arts wit{n} = "
                   f"{lean_list([str(x) for x in gaps], 20)} := by decide +kernel\n")
    out.append("end Cited.Numbering\n")
    return "\n".join(out)


def gen_refs(refs, acts, mutate: bool) -> str:
    out = [HEADER_C, "import Cited.Corpus\n", "open ItLaw\n", "namespace Cited.Refs\n"]
    chunks = [refs[i:i + REF_CHUNK] for i in range(0, len(refs), REF_CHUNK)]
    for k, ch in enumerate(chunks):
        exp = expected(acts, ch)
        if mutate and k == 0:
            exp["dangling"] = exp["dangling"] + [ch[0]["id"]]
        items = [f"⟨{r['id']}, {r['target']}, {lean_desig(r['d'])}, {r['pos']}⟩" for r in ch]
        dl = lean_list([str(x) for x in exp["dangling"]], 20)
        rp = lean_list([str(x) for x in exp["toRepealed"]], 20)
        out.append(f"def refs{k} : List Ref := {lean_list(items, 4)}\n")
        out.append("/-- Every citation of a cited act either sits at its claimed position or is listed here. -/")
        out.append(f"theorem unresolved{k} : unresolved Cited.corpus refs{k} = {dl} := by decide +kernel\n")
        out.append("/-- The listed citations name an article that exists nowhere in the cited act. -/")
        out.append(f"theorem dangling{k} : dangling Cited.corpus refs{k} = {dl} := by decide +kernel\n")
        out.append("/-- Citations that land on an article Normattiva shows as repealed. -/")
        out.append(f"theorem toRepealed{k} : toRepealed Cited.corpus refs{k} = {rp} := by decide +kernel\n")
    out.append("end Cited.Refs\n")
    return "\n".join(out)


def theorems_in(paths) -> list:
    out = []
    for p in paths:
        ns: list = []
        for line in open(p):
            w = line.split()
            if line.startswith("namespace "):
                ns.append(w[1])
            elif line.startswith("end ") and ns and w[1] == ns[-1]:
                ns.pop()
            elif line.startswith("theorem "):
                out.append(".".join(ns + [w[1]]))
    return out


def classify(refs, exp) -> dict:
    """id -> dangling | annexOnly | toRepealed for the refs that are not plainly fine.
    annexOnly: the act's own articles lack it (proved dangling there) but its annexed
    text has it (proved by the twin Ref)."""
    by_id = {r["id"]: r for r in refs}
    kind = {}
    for i in exp["dangling"]:
        tw = by_id[i]["twin"]
        kind[i] = "annexOnly" if tw is not None and by_id[tw]["twin"] == i and tw not in exp["dangling"] else "dangling"
    kind.update({i: "toRepealed" for i in exp["toRepealed"]})
    return kind


def citing_urn(r) -> str:
    return r.get("citing_urn") or ""


def write_results(acts, refs, set_aside, exp, numbering_rows, wrong=((), ())) -> dict:
    os.makedirs(RESULTS, exist_ok=True)
    kind = classify(refs, exp)
    with open(os.path.join(RESULTS, "cited-refs.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "result", "citing_act", "citing_article", "cited_act", "cited_article", "pos",
                    "act_from", "twin", "tag_conflict", "citation_text"])
        for r in refs:
            a = acts[r["target"]]
            res = kind.get(r["id"], "ok" if r["twin"] is None or r["twin"] > r["id"] else "ok (annex twin)")
            w.writerow([r["id"], res, r["citing_act"], r["citing_label"], a["short"] + (f" [{a['part']}]" if a["part"] and a["main"] else ""),
                        show(r["d"]), r["pos"], r["how"], "" if r["twin"] is None else r["twin"],
                        r.get("tag_conflict") or "", " ".join(r["text"].split())])
    with open(os.path.join(RESULTS, "cited-faults.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "kind", "basis", "citing_act", "citing_article", "citing_urn", "cited_act", "cited_urn",
                    "cited_article", "cited_text", "citation_text"])
        for r in refs:
            if r["id"] not in kind:
                continue
            a = acts[r["target"]]
            art = a["articles"][r["pos"]] if r["pos"] < len(a["articles"]) else None
            if kind[r["id"]] == "annexOnly":
                tw = refs[r["twin"]]
                art = {"text": f"only in {acts[tw['target']]['short']}: " + acts[tw["target"]]["articles"][tw["pos"]]["text"]}
            w.writerow([r["id"], kind[r["id"]], "proved", r["citing_act"], r["citing_label"], citing_urn(r),
                        a["short"], a["urn"], show(r["d"]), " ".join((art or {}).get("text", "").split())[:300],
                        " ".join(r["text"].split())])
    with open(os.path.join(RESULTS, "cited-set-aside.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["status", "reason", "citing_act", "citing_article", "cited_article", "act", "act_phrase",
                    "citation_text"])
        for r in set_aside:
            w.writerow([r["status"], r.get("reason", ""), r["citing_act"], r["citing_label"],
                        show(tuple(r["article"])), r.get("act_key") or "",
                        " ".join((r.get("target_raw") or "").split())[:120], " ".join(r["text"].split())])
    with open(os.path.join(RESULTS, "cited-acts.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["act", "part", "urn", "articles", "repealed", "citations", "consolidated_to",
                    "retrieved", "zip_sha256", "file"])
        for i, a in enumerate(acts):
            s = a["source"]
            cons = re.search(r"/CONSOLIDATED/(\d{8})", open(os.path.join(ROOT, s["file"]), errors="replace").read(4000))
            part = a["part"] or ("own articles" if any(b["base"] == a["base"] and not b["main"] for b in acts) else "")
            w.writerow([a["short"] if a["main"] else a["short"].split(", ", 1)[0], part, a["urn"], len(a["articles"]),
                        sum(x["repealed"] for x in a["articles"]),
                        sum(1 for r in refs if r["target"] == i and (r["twin"] is None or r["twin"] > r["id"])),
                        cons.group(1) if cons else "", s["retrieved"], s["sha256"], s["file"]])
    counts = {
        "acts": len({a["base"] for a in acts}),
        "lean_acts": len(acts),
        "articles": sum(len(a["articles"]) for a in acts),
        "checked_refs": len(refs),
        "approval_decrees": [{"act": a["short"], "annex": a["part"]} for a in acts if a["main"] and a["part"]],
        "dangling": sum(1 for k in kind.values() if k == "dangling"),
        "annexOnly": sum(1 for k in kind.values() if k == "annexOnly"),
        "toRepealed": len(exp["toRepealed"]),
        "cited_refs": sum(1 for r in refs if r["twin"] is None or r["twin"] > r["id"]),
        "set_aside": {s: sum(1 for r in set_aside if r["status"] == s)
                      for s in ("code", "set_aside", "unresolved", "historical", "not_found")},
        "not_fetched": sorted({short_name(r["act_key"]) for r in set_aside if r["status"] == "not_found"}),
        "wrong_details": list(wrong[0]),
        "wrong_details_noted": list(wrong[1]),
        "tag_conflicts": [{"citing": f"{r['citing_act']} {r['citing_label']}", "article": show(r["d"]),
                           "text_act": acts[r["target"]]["short"], "tag_act": r["tag_conflict"]}
                          for r in refs if r.get("tag_conflict")],
        "numbering": numbering_rows,
        "label_anomalies": [dict(x, act=a["short"]) for a in acts for x in a["anomalies"]],
    }
    with open(os.path.join(RESULTS, "cited-counts.json"), "w") as f:
        json.dump(counts, f, indent=1, ensure_ascii=False)
        f.write("\n")
    return counts


def main(argv: list) -> None:
    acts, rows, sources = load()
    refs, missing = build_refs(acts, rows, sources)
    set_aside = [r for r in rows if r["status"] != "resolved"] + missing
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    for a in acts:
        write(os.path.join(OUT, "Acts", f"{a['name']}.lean"), gen_act(a))
    write(os.path.join(OUT, "Corpus.lean"), gen_corpus(acts))
    write(os.path.join(OUT, "Numbering.lean"), gen_numbering(acts))
    write(os.path.join(OUT, "Refs.lean"), gen_refs(refs, acts, "--mutate" in argv))
    held = json.load(open(HELD))["acts"] if os.path.exists(HELD) else []
    named, proved, noted = details(held, rows)
    write(os.path.join(OUT, "Details.lean"), gen_details(named, proved))
    write(os.path.join(ROOT, "Cited.lean"), HEADER_C + "import Cited.Corpus\nimport Cited.Details\nimport Cited.Numbering\n"
          "import Cited.Refs\n")
    lean_files = [os.path.join(r, f) for r, _, fs in os.walk(OUT) for f in sorted(fs) if f.endswith(".lean")]
    write(os.path.join(ROOT, "AuditCited.lean"), HEADER_C + "import Cited\n\n"
          + "".join(f"#print axioms {t}\n" for t in sorted(theorems_in(sorted(lean_files)))))
    exp = expected(acts, refs)
    numbering_rows = {}
    for a in acts:
        b, wit, g = numbering(a)
        numbering_rows[a["short"]] = {"order_breaks": [a["articles"][i]["label"] for i in b],
                                      "needs_pred": len(wit), "gaps": [a["articles"][i]["label"] for i in g]}
    counts = write_results(acts, refs, set_aside, exp, numbering_rows, (proved, noted))
    print(json.dumps({k: counts[k] for k in ("acts", "articles", "checked_refs", "cited_refs", "dangling", "annexOnly",
                                             "toRepealed", "set_aside")}))


if __name__ == "__main__":
    main(sys.argv[1:])
