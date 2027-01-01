"""Seeded samples of the regional findings, for reading, and the arithmetic of the verdicts file:
tools/state/verdicts.py run on results/regions.

  python3 -I tools/regions/region_verdicts.py show <category>          print the sample to read
  python3 -I tools/regions/region_verdicts.py record <category> FILE   FILE: {row key or id: [verdict, note]}
  python3 -I tools/regions/region_verdicts.py check                    recount results/regions/verdicts.json

The sample is drawn as for the state (groups by the dead provision cited, seeded SHA-256 ranks), so
a verdict stays with its citation when the regional corpus grows. Comma-missing and article-missing
references are read in full in data/region-reviews.json instead: only the confirmed ones are faults.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools", "state"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import common  # noqa: E402

V = common.private("verdicts")  # tools/state/verdicts.py, a copy that reads results/regions

V.RESULTS = os.path.join(ROOT, "results", "regions")
V.VERDICTS = os.path.join(V.RESULTS, "verdicts.json")
V.SIZES = {**V.SIZES, "own repeal:act-repealed": 20, "own repeal:article-repealed": 20,
           "spent:act-repealed": 40, "spent:article-repealed": 40, "spent:comma-repealed": 20,
           "named on purpose:act-repealed": 40, "named on purpose:article-repealed": 40, "named on purpose:comma-repealed": 20,
           "repeal in doubt:act-repealed": 20, "repeal in doubt:article-repealed": 20}

METHOD = (
    "Group sample: the population of a category is split into groups (the dead provision cited: act, article, "
    "comma; for text faults the act, kind and wording), the n groups with the smallest SHA-256 of seed, category "
    "and group are drawn, and in each group the row with the smallest SHA-256 of seed, category and row. Each row "
    "was read in full against the citing law's text, the source's note on the cited provision and, for a state "
    "act, Normattiva's article and comma table. A cured row is confirmed when the words of its saving clause "
    "cover the reference, and uncertain when they cover it only on a reading not settled for that row. A spent "
    "row is confirmed when the citing provision is an entry of a budget law, or an authorisation of spending, for "
    "years gone by and holds no rule that lasts; uncertain when part of it may still apply. An expired row is "
    "confirmed when the whole clause, read again beside the reading of its sentence in "
    "data/region-expired-reviews.json, shows that the sentence has nothing left to do: it asks for something to be "
    "done once by a term gone by, it goes on until a day gone by, the law is about one case and the case is settled, "
    "a staff agreement covers years gone by, or the time that the sentence set itself is over, as the note of its reading "
    "tells (what it waited for came, the Region repealed the old rule that it kept going, the matter was ordered anew, "
    "or what it speaks of is past); uncertain when part of the sentence may still apply, and a false "
    "positive when what it orders lasts. A named-on-purpose row is confirmed when the whole clause, read again beside "
    "the reading of its sentence in data/region-purpose-reviews.json, shows that its words speak of what was done under "
    "the law cited, keep that law in force, say that it is gone or say how it is to be read; uncertain when they can "
    "also be read as naming a law in force, and a false positive when they do name it so. A repeal-in-doubt row "
    "is confirmed when the source's note, or the act that repeals, does leave open the repeal of the provision cited "
    "(a part left standing that the reference names, a start tied to an event that nothing dates, or a law kept for "
    "the citing one): the repeal is read rightly, which is not to say the provision is in force. A group of words "
    "written twice is confirmed when the sentence, read in its comma, needs the group once; a false positive when the "
    "second is a word of its own (the next cell of a table). 'uncertain' counts as not confirmed. wilson95_lower is "
    "the Wilson score lower bound (95%) of the confirmed share. Article-missing and comma-missing references are read "
    "one by one in data/region-reviews.json and count as faults only when confirmed there, so their rows here "
    "carry the reading's note.")


def _index():
    import region_refs
    region_refs.setup()
    return region_refs.R.IX


V._index = _index


def record(cat: str, path: str) -> None:
    got = json.load(open(path, encoding="utf-8"))
    pub = V.published()
    out = []
    for k in V.sample(cat, pub):
        v = got.get(k) or got.get(pub[cat][k]["id"])
        if v is None:
            raise SystemExit(f"{cat}: no verdict for {pub[cat][k]['id']} {k}")
        out.append(tuple(v))
    V.record(cat, out, METHOD)


if __name__ == "__main__":
    if sys.argv[1] == "show":
        V.show(sys.argv[2])
    elif sys.argv[1] == "record":
        record(sys.argv[2], sys.argv[3])
    else:
        for cat, (k, n, w) in V.check().items():
            print(f"  {cat:30s} {k:3d}/{n:<3d} wilson95 {w}")
