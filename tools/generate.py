"""Generate the Lean corpus, reference shards and theorems, and the results files.

  python3 -I tools/generate.py              write Gen/** and results/**
  python3 -I tools/generate.py --mutate cc  same, with one wrong expected id in
                                            the first c.c. shard (build must fail)

Expected fault lists are computed here, in Python; the Lean kernel recomputes
them from the generated data, so the build passes only if both agree.
"""
import csv
import json
import os
import re
import shutil
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from codes import REGISTRY  # noqa: E402
from desig import show  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, "data", "model")
GEN = os.path.join(ROOT, "Gen")
RESULTS = os.path.join(ROOT, "results")

# Corpus order is fixed: the index of an act is its position here.
ACTS = [("cost", "cost", "Cost"), ("cost", "cost-disp", "CostDisp"),
        ("preleggi", "preleggi", "Preleggi"), ("cc", "cc", "Cc"), ("cp", "cp", "Cp")]
ACTS += [(c.key, c.key, c.lean) for c in REGISTRY]  # the rest of the Codici collection
TARGET_INDEX = {key: i for i, (key, ctx, _) in enumerate(ACTS) if ctx == key}
SHARD_NAME = {key: name for key, ctx, name in ACTS if ctx == key}
ART_CHUNK = 400
REF_CHUNK = 500


def lean_desig(d) -> str:
    return "⟨{}, {}, {}, {}⟩".format(*d)


def lean_list(items: list, per_line: int = 8) -> str:
    if not items:
        return "[]"
    lines = [", ".join(items[i:i + per_line]) for i in range(0, len(items), per_line)]
    return "[" + ",\n  ".join(lines) + "]"


def load():
    models = {k: json.load(open(os.path.join(MODEL, f"{k}.json")))
              for k in dict.fromkeys(key for key, _, _ in ACTS)}
    acts = []
    for key, ctx, name in ACTS:
        arts = [a for a in models[key]["articles"] if a["context"] == ctx]
        acts.append({"key": key, "ctx": ctx, "name": name, "urn": models[key]["urn"],
                     "articles": arts})
    cites = json.load(open(os.path.join(MODEL, "cites.json")))
    return acts, cites


MONTHS = ["GENNAIO", "FEBBRAIO", "MARZO", "APRILE", "MAGGIO", "GIUGNO", "LUGLIO", "AGOSTO", "SETTEMBRE",
          "OTTOBRE", "NOVEMBRE", "DICEMBRE"]
_REPEALER = re.compile(r"ABROGAT[OA]\s+DA(?:L|LLA|LLO|I|GLI)?\s+[A-Z.\s]*?(\d{1,2})[°ºO]?\s+([A-Z]+)\s+(\d{4}),?\s+N\.\s*(\d+)")
# Citations of repealed articles read one by one and found to name a past measure on purpose
# ("le detrazioni di anzianita' adottate ai sensi degli articoli 858 e 859"): see the file.
READINGS = os.path.join(RESULTS, "historical-readings.json")


def repealed_by_citer(art: dict, citing_urn: str) -> bool:
    """The cited article's stub ("PROVVEDIMENTO ABROGATO DAL D.LGS. 18 APRILE 2016, N. 50")
    names the citing act itself: the act repealed it and still names it on purpose (the regime
    it replaced, a status acquired under it). Same rule as tools/generate_cited.py."""
    m, c = _REPEALER.search(art.get("text") or ""), re.search(r"(\d{4})-(\d{2})-(\d{2});(\d+)", citing_urn)
    if not (art.get("repealed") and m and c and m.group(2) in MONTHS):
        return False
    return (int(m.group(3)), MONTHS.index(m.group(2)) + 1, int(m.group(1)), int(m.group(4))) == tuple(map(int, c.groups()))


def set_aside(acts, cites, readings=(), index=TARGET_INDEX) -> None:
    """Mark as historical the checked citations of repealed articles that name them on purpose:
    the citing act repealed the article itself, or a reading in READINGS says so."""
    arts = [{tuple(a["desig"]): a for a in act["articles"]} for act in acts]
    read = {(r["citing_act"], r["citing_article"], r["target_act"], r["target_article"]): r["reason"] for r in readings}
    for c in cites:
        if c["class"] not in ("internal", "corpus"):
            continue
        t = index[c["target_key"]]
        art = arts[t].get(tuple(c["article"]))
        if art is None or not art["repealed"]:
            continue
        why = ("repealed by the citing act itself" if repealed_by_citer(art, c.get("citing_urn") or "")
               else read.get((c["citing_act"], c["citing_label"], acts[t]["key"], show(tuple(c["article"])))))
        if why:
            c["class"], c["historical"] = "historical", why


def build_refs(acts, cites):
    index = [{tuple(a["desig"]): i for i, a in enumerate(act["articles"])} for act in acts]
    refs = []
    for c in cites:
        if c["class"] not in ("internal", "corpus"):
            continue
        t = TARGET_INDEX[c["target_key"]]
        d = tuple(c["article"])
        pos = index[t].get(d, len(acts[t]["articles"]))
        refs.append(dict(c, id=len(refs), target=t, d=d, pos=pos))
    return refs


def expected(acts, refs):
    """Python mirror of the Lean checks."""
    out = {"dangling": [], "toRepealed": []}
    for r in refs:
        arts = acts[r["target"]]["articles"]
        if r["pos"] < len(arts) and tuple(arts[r["pos"]]["desig"]) == r["d"]:
            if arts[r["pos"]]["repealed"]:
                out["toRepealed"].append(r["id"])
        else:
            out["dangling"].append(r["id"])
    return out


def pred(d):
    num, suf, dot, slash = d
    if slash > 2:
        return (num, suf, dot, slash - 1)
    if dot > 1:
        return (num, suf, dot - 1, 0)
    if suf > 2 and dot == 0 and slash == 0:
        return (num, suf - 1, 0, 0)
    return None


def numbering(act):
    ds = [tuple(a["desig"]) for a in act["articles"]]
    breaks = [i for i in range(1, len(ds)) if not ds[i - 1] < ds[i]]
    pos = {d: i for i, d in enumerate(ds)}
    wit, gaps = [], []
    for i, d in enumerate(ds):
        p = pred(d)
        if p is None:
            continue
        j = pos.get(p)
        wit.append((i, j if j is not None else len(ds)))
        if j is None:
            gaps.append(i)
    return breaks, wit, gaps


def lean_tree(items: list, sized: bool = False) -> str:
    """A balanced ItLaw.Tree literal in source order, the shape Tree.ofList builds.
    With sized=True, items are (name, leaves) pairs naming trees defined elsewhere."""
    if not items:
        return ".nil"
    if len(items) == 1:
        return items[0][0] if sized else f"(.leaf {items[0]})"
    h = len(items) // 2
    left = sum(n for _, n in items[:h]) if sized else h
    return f"(.node {left} {lean_tree(items[:h], sized)} {lean_tree(items[h:], sized)})"


def write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


HEADER = "-- Generated by tools/generate.py from Normattiva open data (CC BY 4.0). Do not edit.\n"


def gen_act(act) -> str:
    arts = [f"⟨{lean_desig(a['desig'])}, {'true' if a['repealed'] else 'false'}⟩"
            for a in act["articles"]]
    chunks = [arts[i:i + ART_CHUNK] for i in range(0, len(arts), ART_CHUNK)] or [[]]
    out = [HEADER, "import ItLaw.Basic\n", "open ItLaw\n", f"namespace Gen.Acts.{act['name']}\n"]
    for k, ch in enumerate(chunks):
        out.append(f"def part{k} : Act := {lean_tree(ch)}\n")
    out.append("/-- " + f"{act['key']} ({act['ctx']}): {len(arts)} articles; in-order traversal is source order. -/")
    out.append("def arts : Act := " + lean_tree([(f"part{k}", len(ch)) for k, ch in enumerate(chunks)], sized=True) + "\n")
    out.append("/-- Positions in the tree are positions in source order (see `Tree.get_eq`). -/")
    out.append("theorem wf : arts.wf = true := by decide +kernel\n")
    out.append(f"end Gen.Acts.{act['name']}\n")
    return "\n".join(out)


def gen_corpus(acts) -> str:
    imports = "".join(f"import Gen.Acts.{a['name']}\n" for a in acts)
    body = lean_tree([f"Gen.Acts.{a['name']}.arts" for a in acts])
    return (HEADER + imports + "open ItLaw\n\nnamespace Gen\n\n"
            "/-- The corpus, in fixed order: " + ", ".join(a["ctx"] for a in acts) + ". -/\n"
            f"def corpus : Corpus := {body}\n\nend Gen\n")


def gen_numbering(acts, mutate=None) -> str:
    out = [HEADER, "import Gen.Corpus\n", "open ItLaw\n", "namespace Gen.Numbering\n"]
    for a in acts:
        n = a["name"]
        breaks, wit, gaps = numbering(a)
        w = lean_list([f"({i}, {j})" for i, j in wit], 10)
        out.append(f"def wit{n} : List (Nat × Nat) := {w}\n")
        out.append(f"/-- {a['ctx']}: every designation strictly follows the previous one, except at these positions. -/")
        out.append(f"theorem {n.lower()}_order : orderBreaks Gen.Acts.{n}.arts = {lean_list([str(x) for x in breaks], 20)} := by decide +kernel\n")
        out.append(f"/-- {a['ctx']}: the witness list covers exactly the articles that need a predecessor. -/")
        out.append(f"theorem {n.lower()}_needs : needsPred Gen.Acts.{n}.arts = wit{n}.map Prod.fst := by decide +kernel\n")
        out.append(f"/-- {a['ctx']}: articles whose predecessor designation (bis before ter, .1 before .2) is missing. -/")
        out.append(f"theorem {n.lower()}_gaps : gapFaults Gen.Acts.{n}.arts wit{n} = {lean_list([str(x) for x in gaps], 20)} := by decide +kernel\n")
    out.append("end Gen.Numbering\n")
    return "\n".join(out)


def gen_refs(name: str, refs: list, acts, mutate: bool) -> str:
    out = [HEADER, "import Gen.Corpus\n", "open ItLaw\n", f"namespace Gen.Refs.{name}\n"]
    chunks = [refs[i:i + REF_CHUNK] for i in range(0, len(refs), REF_CHUNK)]
    for k, ch in enumerate(chunks):
        exp = expected(acts, ch)
        if mutate and k == 0:
            exp["dangling"] = exp["dangling"] + [ch[0]["id"]]
        items = [f"⟨{r['id']}, {r['target']}, {lean_desig(r['d'])}, {r['pos']}⟩" for r in ch]
        dl = lean_list([str(x) for x in exp["dangling"]], 20)
        rp = lean_list([str(x) for x in exp["toRepealed"]], 20)
        out.append(f"def refs{k} : List Ref := {lean_list(items, 4)}\n")
        out.append(f"/-- Every reference in this shard either sits at its claimed position or is listed here. -/")
        out.append(f"theorem unresolved{k} : unresolved corpus refs{k} = {dl} := by decide +kernel\n")
        out.append(f"/-- The listed references cite a designation that exists nowhere in the target act. -/")
        out.append(f"theorem dangling{k} : dangling corpus refs{k} = {dl} := by decide +kernel\n")
        out.append(f"/-- References that land on a repealed article. -/")
        out.append(f"theorem toRepealed{k} : toRepealed corpus refs{k} = {rp} := by decide +kernel\n")
    out.append(f"end Gen.Refs.{name}\n")
    return "\n".join(out)


def write_results(acts, refs) -> dict:
    os.makedirs(RESULTS, exist_ok=True)
    exp = expected(acts, refs)
    kind = {i: "dangling" for i in exp["dangling"]}
    kind.update({i: "toRepealed" for i in exp["toRepealed"]})
    cols = ["id", "kind", "basis", "extraction", "via_range", "citing_act", "citing_article", "citing_urn",
            "target_act", "target_article", "target_urn", "citation_text"]
    with open(os.path.join(RESULTS, "faults.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in refs:
            if r["id"] not in kind:
                continue
            t = acts[r["target"]]
            label = show(r["d"])
            w.writerow([r["id"], kind[r["id"]], "proved", r["extraction"],
                        "yes" if r.get("via_range") else "no", r["citing_act"],
                        r["citing_label"], r["citing_urn"], t["key"], label,
                        f"{t['urn']}~art{label.replace('-', '')}",
                        " ".join(r["text"].split())])
    with open(os.path.join(RESULTS, "refs.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "citing_act", "citing_article", "target_act", "target_article", "pos", "extraction"])
        for r in refs:
            w.writerow([r["id"], r["citing_act"], r["citing_label"], acts[r["target"]]["key"],
                        show(r["d"]), r["pos"], r["extraction"]])
    return exp


def write_historical(acts, cites) -> None:
    """results/historical.csv: the citations set aside as historical, with their reason and
    the state of the cited article (live, repealed, missing); nothing is dropped."""
    arts = [{tuple(a["desig"]): a for a in act["articles"]} for act in acts]
    with open(os.path.join(RESULTS, "historical.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["reason", "citing_act", "citing_article", "citing_urn", "target_act", "target_article",
                    "target_state", "citation_text"])
        for c in cites:
            if c["class"] != "historical":
                continue
            a = arts[TARGET_INDEX[c["target_key"]]].get(tuple(c["article"]))
            c["target_state"] = "missing" if a is None else "repealed" if a["repealed"] else "live"
            w.writerow([c["historical"], c["citing_act"], c["citing_label"], c.get("citing_urn", ""), c["target_key"],
                        show(tuple(c["article"])), c["target_state"], " ".join(c["text"].split())])


def main(argv: list) -> None:
    mutate = argv[argv.index("--mutate") + 1] if "--mutate" in argv else None
    acts, cites = load()
    set_aside(acts, cites, json.load(open(READINGS)) if os.path.exists(READINGS) else ())
    refs = build_refs(acts, cites)
    if os.path.isdir(GEN):
        shutil.rmtree(GEN)
    for a in acts:
        write(os.path.join(GEN, "Acts", f"{a['name']}.lean"), gen_act(a))
    write(os.path.join(GEN, "Corpus.lean"), gen_corpus(acts))
    write(os.path.join(GEN, "Numbering.lean"), gen_numbering(acts))
    shards = []
    for key, name in SHARD_NAME.items():
        mine = [r for r in refs if r["citing_act"] == key]
        if mine:
            write(os.path.join(GEN, "Refs", f"{name}.lean"), gen_refs(name, mine, acts, mutate == key))
            shards.append(name)
    write(os.path.join(ROOT, "Gen.lean"), HEADER + "import Gen.Corpus\nimport Gen.Numbering\n"
          + "".join(f"import Gen.Refs.{n}\n" for n in shards))
    theorems = []
    for root, _, files in [w for d in (GEN, os.path.join(ROOT, "ItLaw")) for w in os.walk(d)]:
        for fn in sorted(f for f in files if f.endswith(".lean")):
            ns: list = []
            for line in open(os.path.join(root, fn)):
                w = line.split()
                if line.startswith("namespace "):
                    ns.append(w[1])
                elif line.startswith("end ") and ns and w[1] == ns[-1]:
                    ns.pop()
                elif line.startswith("theorem "):
                    theorems.append(".".join(ns + [w[1]]))
    write(os.path.join(ROOT, "Audit.lean"), HEADER + "import Gen\nimport ItLaw\n\n"
          + "".join(f"#print axioms {t}\n" for t in sorted(theorems)))
    exp = write_results(acts, refs)
    with open(os.path.join(RESULTS, "outside-corpus.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["class", "citing_act", "citing_article", "cited_article", "act_phrase", "citation_text"])
        for c in cites:
            if c["class"] in ("outsideCorpus", "unresolved"):
                w.writerow([c["class"], c["citing_act"], c["citing_label"], show(tuple(c["article"])),
                            " ".join((c.get("target_raw") or "").split()), " ".join(c["text"].split())])
    write_historical(acts, cites)
    counts = {
        "acts": {a["ctx"]: {"articles": len(a["articles"]),
                            "repealed": sum(x["repealed"] for x in a["articles"])} for a in acts},
        "citations": {c: sum(1 for x in cites if x["class"] == c)
                      for c in ("internal", "corpus", "outsideCorpus", "unresolved", "historical")},
        # set aside as naming a provision as it was, by reason; and those whose article is repealed
        "historical": dict(sorted(Counter(x["historical"] for x in cites if x["class"] == "historical").items())),
        "historical_of_repealed": sum(x["class"] == "historical" and x["target_state"] == "repealed" for x in cites),
        "checked_refs": len(refs),
        "dangling": len(exp["dangling"]), "toRepealed": len(exp["toRepealed"]),
        "numbering": {a["ctx"]: dict(zip(("order_breaks", "needs_pred", "gaps"),
                                         (len(x) for x in numbering(a)))) for a in acts},
        "label_anomalies": [{"act": a["ctx"], "article": x["label"], "text_label": x["label_in_text"]}
                            for a in acts for x in a["articles"] if "label_in_text" in x],
        # documents Normattiva names with another article's number (the heading's number is used)
        "name_anomalies": [{"act": a["ctx"], "article": x["label"], "named": x["label_in_name"]}
                           for a in acts for x in a["articles"] if "label_in_name" in x],
    }
    with open(os.path.join(RESULTS, "counts.json"), "w") as f:
        json.dump(counts, f, indent=1, ensure_ascii=False)
    print(json.dumps({k: counts[k] for k in ("checked_refs", "dangling", "toRepealed")}))


if __name__ == "__main__":
    main(sys.argv[1:])
