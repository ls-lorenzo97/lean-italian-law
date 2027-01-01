"""Seeded samples of the state findings, for reading, and the arithmetic of
the verdicts file.

  python3 -I tools/state/verdicts.py show <category>          print the sample to read
  python3 -I tools/state/verdicts.py record <category> FILE   FILE: {row key or id: [verdict, note]}
  python3 -I tools/state/verdicts.py record-held-out FILE      the held-out sample of a tier (HELD_OUT)
  python3 -I tools/state/verdicts.py check                    recount results/state/verdicts.json

A category is a tier and a result ("fault:act-repealed"), a text check
("text:repeat"), the date of a cited act ("citedate:date") or a cited act that
does not exist ("citedate:no act"). The sample is
drawn from the published rows of that category (results/state/findings.csv,
text-faults.csv, cited-dates.csv) whose citing act is dated in the scope the
verdicts file names.

Rows are grouped first: a group is one dead provision (the cited act,
article and comma) for references, one act and wording for text faults, one
identity as the words give it ("legge 9 agosto 1990, n. 241") for dates. The
same sentence repeated in a series of decrees (the 1963-65 ENEL transfer
decrees all cite the same article) is one group, so it is read once and
weighs once. The sample is the n groups with the smallest SHA-256 of seed,
category and group key, and in each group the row with the smallest SHA-256
of seed, category and row key. Small categories are read in full, and so are
the groups of words written twice and the acts that do not exist. Keys do
not depend on the running ids, so a verdict stays attached to its citation
when the corpus grows. A row read in an earlier round that a change of the rules took out of the
sample stays in the file, under "read_before", with the verdict it got.

The held-out sample (HELD_OUT) is drawn from the whole of a tier, with a seed of its own, after the last
change to the rules that make the tier, in the same way as the samples (n groups, one row in each) but
only from the groups (dead provisions cited) with no row read before, in any tier: in a sample, in the
sample read against the text in force, among the readings the rules were tuned on
(data/state-expired-tuning.json), among the sentences for years gone by, each of which was read
(data/state-expired-reviews.json), or in an earlier held-out round. Nothing was tuned on it. The groups left out are kept in the verdicts file, so the draw can be
made again; with the same seed the same round can be recorded again, a new seed starts a new round.

A missing article and a missing comma have no sample here: they count as
faults only once read and confirmed (data/state-reviews.json), so a sample
of that tier would confirm itself. "show" still prints them, with the cited
article's table, for whoever reads the next ones.
"""
import csv
import gzip
import hashlib
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import refkey  # noqa: E402
from desig import show_comma  # noqa: E402

RESULTS = os.path.join(ROOT, "results", "state")
VERDICTS = os.path.join(RESULTS, "verdicts.json")
SEED = 20261210
SIZES = {"fault:act-repealed": 40, "fault:article-repealed": 40, "fault:comma-repealed": 40,
         "lapsed:act-lapsed": 30,
         "cured:act-repealed": 20, "cured:article-repealed": 20, "probable:act-repeal-listed": 20,
         "spent:act-repealed": 40, "spent:article-repealed": 40, "spent:comma-repealed": 20,
         "expired:act-repealed": 40, "expired:article-repealed": 40, "expired:comma-repealed": 40,
         "repeal in doubt:act-repealed": 20, "repeal in doubt:article-repealed": 20,
         "repeal in doubt:comma-repealed": 20,
         "text:date": 60, "text:deadline": 80, "text:repeat": 60, "text:repeat-group": 1000,
         "citedate:date": 60, "citedate:no act": 1000}
SCOPE = ("1861-01-01", "2026-12-31")
HELD_OUT = {"tier": "expired", "n": 30, "seed": "heldout-20261216-r2"}
TUNING = os.path.join(ROOT, "data", "state-expired-tuning.json")  # the readings the expired tier's rules were tuned on
YEARS_READ = os.path.join(ROOT, "data", "state-expired-reviews.json")  # the sentences for years gone by, all read
SAMPLE_READ = os.path.join(ROOT, "data", "state-sample.json")  # the sample read against the text in force
METHOD = (
    "Group sample: the population of a category is split into groups (the dead provision cited: act, article, "
    "comma; for text faults the act, kind and wording), the n groups with the smallest SHA-256 of seed, category "
    "and group are drawn, and in each group the row with the smallest SHA-256 of seed, category and row. Each row "
    "was read in full against the citing text and the cited act's article and comma table. A cured row is "
    "confirmed when the words of its redirect clause cover the reference, and uncertain when they cover it only "
    "on a condition not checked for that row. A spent row is confirmed when the citing provision is an entry of a "
    "budget act, or an authorisation or cover of spending, for years gone by and holds no rule that lasts; "
    "uncertain when part of it may still apply. An expired row is confirmed when the sentence that holds the "
    "reference has run its course by its own words: the act is about one case and the case is done (a transfer to "
    "ENEL, a municipality rebuilt, a declaration of public utility), a term for a one-off task, faculty or "
    "delegation has gone by, a class of past cases closed fifty years ago or more, a staff agreement for years gone by, or a "
    "rule for named years gone by that has nothing left to do; uncertain when part of the sentence may still apply, and a false positive when a date it names "
    "marks a class of cases rather than the end of the rule. A repeal-in-doubt row is confirmed when the source's note does "
    "leave open the repeal of the provision cited (a part left in force that the reference names, a start tied to "
    "an event the note does not date, or a repeal ordered by a provision the Constitutional Court struck down): "
    "the note is read rightly, which is not to say the provision is in force. A row of a cited act's date is "
    "confirmed when its words, read in their comma, are the citing act's own and name the act by a type, date and "
    "number that no act has: the act meant, found from the subject of the citation, has another date or another "
    "number than the words give, and the act Normattiva holds under that number and year is another act or the "
    "same act with another date. A citation of an act that does not exist is confirmed when its words, read in "
    "their comma, are the citing act's own, give that type, date and number, and are not of an act of another "
    "State or of a State before 1861; each was also looked up on Normattiva's website in December 2026, which "
    "holds none of them. A group of words written twice is confirmed when the sentence, read in its "
    "comma, needs the group once; a false positive when the second is a word of its own (the next cell of a "
    "table, the name of a rank). The results that count only once "
    "read (a missing article, a missing comma) "
    "have no sample: every such reference is in data/state-reviews.json with its reading. 'uncertain' counts as "
    "not confirmed. wilson95_lower is the Wilson score lower bound (95%) of the confirmed share.")


def act_date(key: str) -> str:
    m = re.search(r":(\d{4}-\d{2}-\d{2});", key)
    return m.group(1) if m else ""


def key_of(r: dict) -> str:
    if "cited" in r:
        return "|".join([r["act"], r["part"], r["article"] or "", r["comma"] or "", r["cited"], r["surface"]])
    if "kind" in r:
        return "|".join([r["act"], r["part"], r["article"] or "", r["comma"] or "", r["kind"],
                         r["surface"] or (r["w1"] + r["sep"] + r["w2"])])
    return "|".join([r["citing"], r["article"] or "", r["comma"] or "", r["target"], r["d"], r["target_comma"] or "",
                     r["result"]])


def published() -> dict:
    """category -> {key: row}, within the scope."""
    out = {}
    with open(os.path.join(RESULTS, "findings.csv"), newline="") as f:
        for r in csv.DictReader(f):
            if SCOPE[0] <= act_date(r["citing"]) <= SCOPE[1]:
                out.setdefault(f"{r['tier']}:{r['result']}", {}).setdefault(key_of(r), r)
    with open(os.path.join(RESULTS, "text-faults.csv"), newline="") as f:
        for r in csv.DictReader(f):
            if SCOPE[0] <= act_date(r["act"]) <= SCOPE[1]:
                out.setdefault(f"text:{r['kind']}", {}).setdefault(key_of(r), r)
    path = os.path.join(RESULTS, "cited-dates.csv")
    if os.path.exists(path):
        with open(path, newline="") as f:
            for r in csv.DictReader(f):
                if r["result"] in ("date", "no act") and SCOPE[0] <= act_date(r["act"]) <= SCOPE[1]:
                    out.setdefault(f"citedate:{r['result']}", {}).setdefault(key_of(r), r)
    return out


def rank(cat: str, key: str) -> str:
    return hashlib.sha256(f"{SEED}:{cat}:{key}".encode()).hexdigest()


def group_of(r: dict) -> str:
    """The dead provision a reference names (act, article, comma), an act and wording, or the
    identity a citation gives (the same wrong date copied from decree to decree is one group)."""
    if "cited" in r:
        return r["cited"]
    if "kind" in r:
        return "|".join([r["act"], r["kind"], r["surface"] or (r["w1"] + r["sep"] + r["w2"])])
    return "|".join([r["target"], r["d"] or "", r["target_comma"] or ""])


def groups(cat: str, pub: dict) -> dict:
    out = {}
    for k, r in pub.get(cat, {}).items():
        out.setdefault(group_of(r), []).append(k)
    return out


def sample(cat: str, pub: dict) -> list:
    """One row key from each of the n groups with the smallest seeded hashes: a uniform
    random sample of groups that stays put when other rows come or go (a fix that
    removes a false positive replaces only that group in the sample)."""
    gs = groups(cat, pub)
    order = sorted(gs, key=lambda g: rank(cat, g))[:SIZES.get(cat, 40)]
    return [min(gs[g], key=lambda k: rank(cat, k)) for g in order]


def held_rank(key: str) -> str:
    return hashlib.sha256(f"{HELD_OUT['seed']}:{key}".encode()).hexdigest()


def findings_rows() -> list:
    """Every row of results/state/findings.csv, the repeats of a reference ("#2" in the key) too."""
    with open(os.path.join(RESULTS, "findings.csv"), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_groups(pub: dict, v: dict) -> set:
    """The groups of the held-out tier (the dead provision cited) that a row read before the held-out draw belongs
    to, whatever the tier of that row: a row of any sample (in it or read before; a row read in a sample of the
    tier that has left it still names its group by its key); a row of an earlier held-out round; a row of the
    readings the tier's rules were tuned on (TUNING) or of the sample read against the text in force
    (SAMPLE_READ), which the rules were also drawn from; a row in a comma with a sentence read for the years gone by
    that it names (YEARS_READ), since a reading put it in the tier or kept it out. A dead provision with a row read anywhere is left out
    of the draw. A row of those two files that is no longer a finding, and says so (refkey.gone), names its group
    by its key, as a row that left a sample does (refkey.named): the provision was read all the same. A key that
    names no row stops the draw until its reading says the row is gone or is written by the key the row has now:
    by its old key a row under another key would name another group, and the group read would come back into
    the draw. A reading that says so of a key that is a row stops it too, and so does a key that names neither
    a row nor a provision. Every such reading of the two files is named, with its file."""
    tier = HELD_OUT["tier"] + ":"
    in_tier = {group_of(r) for cat, rows in pub.items() if cat.startswith(tier) for r in rows.values()}
    by_key = {k: group_of(r) for cat, rows in pub.items() if not cat.startswith("text:") for k, r in rows.items()}
    out = set()
    for cat, block in v.get("categories", {}).items():
        if cat.startswith("text:"):
            continue
        for r in block["rows"] + block.get("read_before", []):
            if r["key"] in by_key:
                out.add(by_key[r["key"]])
            elif cat.startswith(tier):
                out.add("|".join(r["key"].split("|")[3:6]))
    for r in v.get("held_out", {}).get("read_before", []):
        out.add(by_key.get(r["key"]) or "|".join(r["key"].split("|")[3:6]))
    by_row_key = {r["key"]: group_of(r) for r in findings_rows()}
    bad = []
    for path in (TUNING, SAMPLE_READ):
        with open(path, encoding="utf-8") as f:
            rows = json.load(f)["rows"]
        try:
            lost = refkey.gone_rows(rows, by_row_key)
            out |= {"|".join(refkey.named(k)) for k in sorted(lost)}
            out |= {by_row_key[r["key"]] for r in rows if r["key"] not in lost}
        except ValueError as e:
            bad += [f"{os.path.basename(path)}: {line}" for line in str(e).splitlines()]
    if bad:
        raise SystemExit("\n".join(bad))
    with open(YEARS_READ, encoding="utf-8") as f:
        read = {(r["act"], r["article"], r["comma"]) for r in json.load(f)["sentences"]}
    out |= {group_of(r) for r in findings_rows() if (r.get("citing"), r.get("article"), r.get("comma")) in read}
    return out & in_tier


def held_out(pub: dict, excluded: set = frozenset()) -> list:
    """One row from each of the n groups of the tier, of any result, with the smallest SHA-256 of the held-out
    seed and the group, leaving out the groups read before (read_groups); in each group the row with the
    smallest SHA-256 of the seed and the row key. By group, as the samples are: a dead provision cited by a series
    of decrees weighs once (the same sentence citing a different provision in each decree does not)."""
    gs = {}
    for cat, rows in pub.items():
        if cat.startswith(HELD_OUT["tier"] + ":"):
            for k, r in rows.items():
                if group_of(r) not in excluded:
                    gs.setdefault(group_of(r), []).append(k)
    order = sorted(gs, key=held_rank)[:HELD_OUT["n"]]
    return [min(gs[g], key=held_rank) for g in order]


def wilson_lower(k: int, n: int, z: float = 1.959963984540054) -> float:
    if n == 0:
        return 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - a) / d


def _index():
    sys.path.insert(0, HERE)
    sys.path.insert(0, os.path.dirname(HERE))
    import index as ixm
    return ixm.load()


def show(cat: str) -> None:
    pub = published()
    keys = sample(cat, pub)
    ix = _index() if cat.endswith(("comma-missing", "article-missing")) else None
    print(f"{cat}: {len(keys)} groups of {len(groups(cat, pub))} ({len(pub.get(cat, {}))} rows)")
    for i, k in enumerate(keys, 1):
        r = pub[cat][k]
        if cat.startswith("citedate:"):
            print(f"\n#{i} {r['id']} {r['act']} {r['article']} c.{r['comma']} part {r['part']} [{r['surface']}]\n"
                  f"   held: {r['held']} ({r['hits']}) {r['mismatch']} {r['likely']}\n   {r['context'][:420]}")
            continue
        if cat.startswith("text:"):
            ctx = (r.get("context") or r.get("clause") or "").replace("\n", " / ")
            print(f"\n#{i} {r['id']} {r['act']} {r['article']} c.{r['comma']} part {r['part']} [{r['surface'] or r['w1'] + r['sep'] + r['w2']}]"
                  f" act date {r['act_date']}\n   {ctx[:420]}")
            continue
        print(f"\n#{i} {r['id']} {r['citing']} {r['article']} c.{r['comma']} -> {r['target']} art {r['d']} c {r['target_comma']}"
              f" | {r['timing']} | {r['how']}\n   ctx: {r['context']}\n   note: {r['detail'][:200]}"
              + (f"\n   cured by: {r['cured_by']}" if r.get("cured_by") else ""))
        if ix is not None:
            a = ix["acts"].get(r["target"])
            d = tuple(json.loads(r["d"]))
            if a:
                for pi, p in enumerate(a.parts):
                    if cat.endswith("comma-missing") and d in p[1]:
                        cm = sorted(p[1][d][1])
                        print(f"   target part {pi} art {d[:2]} commi: {[show_comma(c) for c in cm]}")
                    if cat.endswith("article-missing"):
                        near = sorted(x for x in p[1] if abs(x[0] - d[0]) <= 2)
                        nums = [x[0] for x in p[1]]
                        print(f"   target part {pi} '{p[0][:30]}': {len(p[1])} arts, {min(nums) if nums else '-'}..{max(nums) if nums else '-'}"
                              f", near: {[x[:2] for x in near][:12]}, unreadable {p[3]}")


def check() -> dict:
    """Recount the verdicts file: per category, confirmed / read and the Wilson bound."""
    v = json.load(open(VERDICTS))
    out = {}
    for cat, block in list(v["categories"].items()) + ([("held out: " + v["held_out"]["tier"], v["held_out"])]
                                                        if "held_out" in v else []):
        rows = block["rows"]
        k = sum(1 for r in rows if r["verdict"] == "confirmed")
        out[cat] = (k, len(rows), round(wilson_lower(k, len(rows)), 3))
    return out


def record(cat: str, verdicts: list, method: str = "", earlier: dict = None) -> None:
    """Write the verdicts of one category, in sample order: [(verdict, note), ...] with
    verdict "confirmed", "false positive" or "uncertain" (counted as not confirmed). The rows of the
    category's last record that are no longer in the sample, and the earlier readings given by row key
    ({key: (verdict, note)}), are kept under "read_before"."""
    pub = published()
    keys = sample(cat, pub)
    if len(verdicts) != len(keys):
        raise SystemExit(f"{cat}: {len(verdicts)} verdicts for a sample of {len(keys)}")
    v = json.load(open(VERDICTS)) if os.path.exists(VERDICTS) else {
        "judged_by": "Claude (AI), not a person", "seed": SEED, "scope": list(SCOPE), "categories": {}}
    rows = []
    for k, (verdict, note) in zip(keys, verdicts):
        assert verdict in ("confirmed", "false positive", "uncertain"), verdict
        rows.append({"key": k, "group": group_of(pub[cat][k]), "id": pub[cat][k]["id"], "verdict": verdict, "note": note})
    old = v["categories"].get(cat, {})
    before = {r["key"]: r for r in old.get("read_before", [])}
    for r in old.get("rows", []):
        before[r["key"]] = {"key": r["key"], "id": r["id"], "verdict": r["verdict"], "note": r["note"]}
    ids = {k: r["id"] for rows_ in pub.values() for k, r in rows_.items()}
    for k, (verdict, note) in (earlier or {}).items():
        assert verdict in ("confirmed", "false positive", "uncertain"), verdict
        before[k] = {"key": k, "id": before.get(k, {}).get("id") or ids.get(k, ""), "verdict": verdict, "note": note}
    before = [before[k] for k in sorted(before) if k not in set(keys)]
    n_ok = sum(1 for r in rows if r["verdict"] == "confirmed")
    v["categories"][cat] = {"population_rows": len(pub.get(cat, {})), "population_groups": len(groups(cat, pub)),
                            "read": len(rows), "confirmed": n_ok,
                            "wilson95_lower": round(wilson_lower(n_ok, len(rows)), 3), "rows": rows}
    if before:
        v["categories"][cat]["read_before"] = before
    if method:
        v["method"] = method
    with open(VERDICTS + ".tmp", "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, indent=1)
    os.replace(VERDICTS + ".tmp", VERDICTS)


def record_file(cat: str, path: str) -> None:
    """Record a category from a file of verdicts by row key or id: {key or id: [verdict, note]}; one file holds
    the readings of one tier. An entry that names a row of this category's result the sample no longer holds, by
    key or by id, is kept as read before, in this tier or in another one a rule moved it to since it was read, and
    so is one named by a key of this result that is no longer a finding; an entry of another result is left for
    its own category. An id that names no row stops the recording, as that reading would be lost."""
    with open(path, encoding="utf-8") as f:
        got = json.load(f)
    pub = published()
    keys = sample(cat, pub)
    out = []
    for k in keys:
        v = got.get(k) or got.get(pub[cat][k]["id"])
        if v is None:
            raise SystemExit(f"{cat}: no verdict for {pub[cat][k]['id']} {k}")
        out.append(tuple(v))
    by_key = {k: c for c, rows in pub.items() for k in rows}
    by_id = {r["id"]: (c, k) for c, rows in pub.items() for k, r in rows.items()}
    suffix = "|" + cat.split(":", 1)[1]
    earlier = {}
    for name, v in got.items():
        if name in pub.get(cat, {}) or name in by_key:
            c, k = (cat if name in pub.get(cat, {}) else by_key[name]), name
        elif name in by_id:
            c, k = by_id[name]
        elif "|" in name:
            c, k = (cat if name.endswith(suffix) else None), name
        else:
            raise SystemExit(f"{cat}: {name} names no row; give the row by its key")
        if c and c != cat and c.split(":", 1)[1] == cat.split(":", 1)[1]:
            if c in SIZES and k in sample(c, pub):
                raise SystemExit(f"{cat}: {name} is in the sample of {c}: record it there")
            c = cat  # a row a rule moved to another tier since it was read: a reading of this category
        if c == cat and k not in keys:
            earlier[k] = tuple(v)
    record(cat, out, METHOD, earlier)


def record_held_out(path: str) -> None:
    """Record the held-out sample from a file of verdicts by row key or id: {key or id: [verdict, note]}. With the
    seed of the round on file, the same round is recorded again (to mend a note, or after the findings were made
    again); with a new seed, the rows of the round on file are read before the new draw and kept under
    "read_before". The groups read before the draw are kept with it, so the draw can be made again."""
    with open(path, encoding="utf-8") as f:
        got = json.load(f)
    pub = published()
    v = json.load(open(VERDICTS))
    old = v.get("held_out", {})
    before = {r["key"]: r for r in old.get("read_before", [])}
    olds = {r["key"]: {"key": r["key"], "id": r["id"], "verdict": r["verdict"], "note": r["note"]}
            for r in old.get("rows", [])}
    if old and old.get("seed") != HELD_OUT["seed"]:
        before.update(olds)  # an earlier round counts as read before this draw
    while True:
        v["held_out"] = {"read_before": list(before.values())}
        excluded = read_groups(pub, v)
        keys = held_out(pub, excluded)
        # a row of the round on file that it no longer draws (it left the tier, or a new row of its group comes
        # first) was read before: its group is left out like any other, and the draw is made again
        displaced = {k: r for k, r in olds.items() if k not in keys and k not in before}
        if not displaced:
            break
        before.update(displaced)
    tier = {k: r for c, rows in pub.items() if c.startswith(HELD_OUT["tier"] + ":") for k, r in rows.items()}
    rows = []
    for k in keys:
        x = got.get(k) or got.get(tier[k]["id"])
        if x is None:
            raise SystemExit(f"held out: no verdict for {tier[k]['id']} {k}")
        assert x[0] in ("confirmed", "false positive", "uncertain"), x[0]
        rows.append({"key": k, "group": group_of(tier[k]), "id": tier[k]["id"], "verdict": x[0], "note": x[1]})
    n_ok = sum(1 for r in rows if r["verdict"] == "confirmed")
    eligible = [r for r in tier.values() if group_of(r) not in excluded]
    v["held_out"] = dict(HELD_OUT, population_rows=len(tier),
                         population_groups=len({group_of(r) for r in tier.values()}),
                         eligible_rows=len(eligible), eligible_groups=len({group_of(r) for r in eligible}),
                         read=len(rows), confirmed=n_ok, wilson95_lower=round(wilson_lower(n_ok, len(rows)), 3),
                         rows=rows, excluded_groups=sorted(excluded))
    before = [before[k] for k in sorted(before) if k not in set(keys)]
    if before:
        v["held_out"]["read_before"] = before
    with open(VERDICTS + ".tmp", "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, indent=1)
    os.replace(VERDICTS + ".tmp", VERDICTS)


if __name__ == "__main__":
    if sys.argv[1] == "show":
        show(sys.argv[2])
    elif sys.argv[1] == "record":
        record_file(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "record-held-out":
        record_held_out(sys.argv[2])
    else:
        for cat, (k, n, w) in check().items():
            print(f"  {cat:30s} {k:3d}/{n:<3d} wilson95 {w}")
