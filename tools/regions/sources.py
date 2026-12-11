"""Where every regional text came from: data/sources-regions.json.

  python3 -I tools/regions/sources.py

One entry per Region, in the form each converter writes (tools/regions/<region>.py; the Regions
converted by the shared fetchers drop theirs in data/raw/regions/sources/<region>.json): the site, the
terms it states, the bulk files with their SHA-256, and for sites read one page at a time the
number of pages, their bytes and one SHA-256 over the sorted list of the pages' own SHA-256 (the
raw pages are not committed; anyone who fetches them again can compare). Regions whose site
refused this environment carry the probe that was refused.
"""
import glob
import gzip
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

OUT = os.path.join(common.ROOT, "data", "sources-regions.json")
SHARED = os.path.join(common.RAW, "sources")


def pages(paths: list) -> dict:
    """Count, bytes, a manifest hash and the first and last time of a set of fetched pages."""
    hashes, size, times = [], 0, []
    for p in sorted(paths):
        with gzip.open(p) as f:
            data = f.read()
        hashes.append(hashlib.sha256(data).hexdigest())
        size += len(data)
        times.append(os.path.getmtime(p))
    if not paths:
        return {"count": 0}
    stamp = lambda t: common.dt.datetime.fromtimestamp(t, common.dt.timezone.utc).isoformat(timespec="seconds")
    return {"count": len(paths), "bytes": size, "sha256_of_sorted_sha256": hashlib.sha256("\n".join(sorted(hashes)).encode()).hexdigest(),
            "first": stamp(min(times)), "last": stamp(max(times))}


def acts(slug: str) -> int:
    p = os.path.join(common.MODEL, f"{slug}.jsonl.gz")
    return sum(1 for _ in gzip.open(p, "rt")) if os.path.exists(p) else 0


def emilia_romagna() -> dict:
    raw = os.path.join(common.RAW, "emilia-romagna")
    return {"region": "emilia.romagna", "acts": acts("emilia-romagna"),
            "site": "https://demetra.regione.emilia-romagna.it/al/ (Demetra, Assemblea legislativa)",
            "license": ("The site's legal notes reserve all rights in its documents and marks "
                        "(https://demetra.regione.emilia-romagna.it/al/copyright). The laws themselves are official "
                        "acts, outside copyright (l. 633/1941, art. 5). The pages are not redistributed: only the "
                        "references found, a short context and the editor's repeal notes."),
            "pages": pages(glob.glob(os.path.join(raw, "*", "*.html.gz"))),
            "page_form": "https://demetra.regione.emilia-romagna.it/al/articolo?urn=er:assemblealegislativa:legge:{year};{number}"}


def toscana() -> dict:
    raw = os.path.join(common.RAW, "toscana")
    zips = json.load(open(os.path.join(raw, "zips.json"))) if os.path.exists(os.path.join(raw, "zips.json")) else []
    return {"region": "toscana", "acts": acts("toscana"),
            "site": "https://raccoltanormativa.consiglio.regione.toscana.it/ (Raccolta Normativa, Consiglio regionale)",
            "license": "Creative Commons CC BY 3.0 (the site's 'Scarica i dati' page)",
            "bulk": [{k: z[k] for k in ("url", "bytes", "sha256")} for z in zips],
            "bulk_note": "the zips were last rebuilt at the end of 2021 (newest note 2021-12-28): every law they hold "
                         "in force, and every law from 2021 on, was read again from its act page",
            "pages": pages(glob.glob(os.path.join(raw, "acts", "*.xml.gz"))),
            "page_form": "https://raccoltanormativa.consiglio.regione.toscana.it/articolo?urndoc=urn:nir:regione.toscana:legge:{date};{number}"}


def main() -> None:
    out = {"emilia.romagna": emilia_romagna(), "toscana": toscana()}
    for p in sorted(glob.glob(os.path.join(SHARED, "*.json"))):
        s = json.load(open(p, encoding="utf-8"))
        out.setdefault(s.get("region") or os.path.basename(p)[:-5], s)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(dict(sorted(out.items())), f, ensure_ascii=False, indent=1)
        f.write("\n")
    common.log(OUT, len(out), "Regions")


if __name__ == "__main__":
    main()
