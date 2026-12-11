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
V.SIZES = {**V.SIZES, "own repeal:act-repealed": 20, "own repeal:article-repealed": 20}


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
    V.record(cat, out, V.json.load(open(os.path.join(ROOT, "results", "state", "verdicts.json")))["method"])


if __name__ == "__main__":
    if sys.argv[1] == "show":
        V.show(sys.argv[2])
    elif sys.argv[1] == "record":
        record(sys.argv[2], sys.argv[3])
    else:
        for cat, (k, n, w) in V.check().items():
            print(f"  {cat:30s} {k:3d}/{n:<3d} wilson95 {w}")
