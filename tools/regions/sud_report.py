"""Numbers for the report on the regional laws of Basilicata, Calabria, Sicilia and Sardegna.

  python3 -I tools/regions/sud_report.py basilicata calabria sardegna sicilia

For each region: counts from model/<regione>.jsonl.gz (acts by kind and status, period,
articles, commi, repealed parts, notes, link forms), the numbers missing in each year's
sequence of laws, and a check against the Gazzetta Ufficiale, 3a Serie Speciale "Regioni"
(from 1988), which republishes regional laws: the index of every issue is
sources/gu-regioni-index.json (written by tools/regions/gu_regioni.py index). A law of the
GU counts as present when the model has a law of the same year and number; when the dates
differ the pair is listed apart (some are misprints of the GU, some of the source).

Writes sources/report-sud.json under the shared folder (REGIONI_OUT or /mnt/project-files/regioni).
"""
import collections
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import southcommon as sc  # noqa: E402

GU_NAMES = {"basilicata": ["REGIONE BASILICATA"], "calabria": ["REGIONE CALABRIA"],
            "sardegna": ["REGIONE SARDEGNA"], "sicilia": ["REGIONE SICILIA", "REGIONE SICILIANA"]}
# the head of a GU entry: "LEGGE REGIONALE 12 marzo 1990, n. 4" (as tools/regions/gu_regioni.py)
GU_HEAD = re.compile(r"^(.*?)\s+(\d{1,2})\s*[°º]?\s+([a-z]+)\s+(\d{4})\s*,?\s*n\.\s*(\S+)", re.I)
GU_LAW = {"LEGGE", "LEGGE REGIONALE", "LEGGE STATUTARIA", "LEGGE STATUTARIA REGIONALE"}


def load(region):
    path = os.path.join(sc.SHARED, "model", f"{region}.jsonl.gz")
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def link_forms(commi):
    forms, ex = collections.Counter(), {}
    for c in commi:
        for _, _, h in c["r"]:
            f = re.sub(r"\d+", "N", h)
            forms[f] += 1
            ex.setdefault(f, h)
    return [{"form": f, "count": n, "example": ex[f]} for f, n in forms.most_common(10)]


def number_gaps(laws):
    """Numbers missing between 1 and the highest law number of each year."""
    by_year = collections.defaultdict(set)
    for r in laws:
        if r["kind"] == "legge.regionale" and r["number"].isdigit():
            by_year[r["date"][:4]].add(int(r["number"]))
    gaps = {}
    for y, ns in sorted(by_year.items()):
        miss = [n for n in range(1, max(ns) + 1) if n not in ns]
        if miss:
            gaps[y] = miss
    return gaps


def gu_check(region, laws, idx):
    names = GU_NAMES[region]
    gu, nohead = [], 0
    for a in idx["acts"]:
        if a["emettitore"] not in names:
            continue
        m = GU_HEAD.match(a["head"])
        if not m:
            nohead += bool(re.match(r"\s*LEGGE", a["head"], re.I))
            continue
        if " ".join(m.group(1).upper().split()) not in GU_LAW:
            continue
        d = sc.it_date(f"{m.group(2)} {m.group(3)} {m.group(4)}")
        gu.append((d, m.group(5).rstrip(".,;"), a))
    have = {(r["date"][:4], r["number"]): r for r in laws if r["kind"].startswith("legge")}
    top = collections.defaultdict(int)
    for y, n in have:
        if n.isdigit():
            top[y] = max(top[y], int(n))
    missing, other_date = [], []
    for d, n, a in gu:
        r = have.get((d[:4], n))
        if r is None:
            m = {"gu": f"{d};{n}", "gu_date": a["gu_date"], "code": a["code"], "title": a["title"][:160]}
            if n.isdigit() and int(n) > top[d[:4]]:
                m["note"] = f"il numero supera l'ultima legge del {d[:4]} nella fonte (n. {top[d[:4]]})"
            missing.append(m)
        elif r["date"] != d:
            other_date.append({"gu": f"{d};{n}", "source": r["date"], "code": a["code"]})
    return {"gu_laws": len(gu), "gu_laws_without_date": nohead,
            "first_gu": min((a["gu_date"] for _, _, a in gu), default=""),
            "missing_here": missing, "other_date": other_date}


def stats(region, recs, idx):
    arts = [a for r in recs for p in r["parts"] for a in p["articles"]]
    commi = [c for a in arts for c in a["c"]]
    laws = [r for r in recs if r["kind"].startswith("legge")]
    dates = sorted(r["date"] for r in recs if r["date"])
    out = {
        "acts": len(recs),
        "kinds": dict(collections.Counter(r["kind"] for r in recs)),
        "status": {f"{k}:{s or 'unknown'}": n for (k, s), n in
                   sorted(collections.Counter((r["kind"], r["status"]) for r in recs).items())},
        "period": [dates[0], dates[-1]] if dates else [],
        "acts_without_articles": sum(1 for r in recs if not any(p["articles"] for p in r["parts"])),
        "live_without_articles": sum(1 for r in recs if r["status"] == "live"
                                     and not any(p["articles"] for p in r["parts"])),
        "with_version": sum(1 for r in recs if r.get("version")),
        "articles": len(arts),
        "articles_repealed": sum(1 for a in arts if a.get("x")),
        "articles_no_number": sum(1 for a in arts if not a.get("d")),
        "articles_with_notes": sum(1 for a in arts if a.get("notes")),
        "commi": len(commi),
        "commi_repealed": sum(1 for c in commi if c.get("x")),
        "commi_with_notes": sum(1 for c in commi if c.get("notes")),
        "parts_gone": sum(len(p.get("gone", [])) for r in recs for p in r["parts"]),
        "annex_parts": sum(1 for r in recs for p in r["parts"] if p["name"]),
        "links": sum(len(c["r"]) for c in commi),
        "link_forms": link_forms(commi),
        "number_gaps": number_gaps(laws),
    }
    if idx and region in GU_NAMES:
        out["gazzetta_ufficiale"] = gu_check(region, laws, idx)
    return out


def main(argv):
    regions = argv or ["basilicata", "calabria", "sardegna", "sicilia"]
    ip = os.path.join(sc.SHARED, "sources", "gu-regioni-index.json")
    idx = json.load(open(ip, encoding="utf-8")) if os.path.exists(ip) else None
    path = os.path.join(sc.SHARED, "sources", "report-sud.json")
    rep = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    for region in regions:
        if not os.path.exists(os.path.join(sc.SHARED, "model", f"{region}.jsonl.gz")):
            print(f"{region}: no model yet", file=sys.stderr)
            continue
        rep[region] = stats(region, load(region), idx)
        s = rep[region]
        g = s.get("gazzetta_ufficiale", {})
        print(region, json.dumps({k: s[k] for k in ("acts", "status", "period", "articles", "commi",
                                                    "acts_without_articles")}, ensure_ascii=False),
              f"GU: {g.get('gu_laws')} laws, {len(g.get('missing_here', []))} not here, "
              f"{len(g.get('other_date', []))} other date; gaps in {len(s['number_gaps'])} years")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print(path)


if __name__ == "__main__":
    main(sys.argv[1:])
