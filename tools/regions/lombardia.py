"""Lombardia: fetch the catalogue of regional laws and convert it.

  python3 -I tools/regions/lombardia.py fetch
  python3 -I tools/regions/lombardia.py convert   # -> data/model/regions/lombardia.jsonl.gz

Sources:
  - the catalogue "CRL - Leggi Regionali della Lombardia" on the regional
    open-data portal (https://www.dati.lombardia.it/d/abjw-hhay), licence
    CC0 1.0, one row per law: date, number, title, BURL date and number,
    status ("vigente", "abrogata", "abrogata sotto condizione"), date of the
    last change, and links to the text on normelombardia;
  - the texts themselves on normelombardia.consiglio.regione.lombardia.it
    (NIR 2.0 XML, HTML, plain text). That host answers every request from
    here with its firewall page "Request Rejected" (a block, not an error),
    so the fetcher tries one text, records the answer and stops: it does not
    retry with other headers.

Without the texts each act is written with its catalogue data and empty parts.
"""
import argparse
import csv
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nordovest import (Blocked, Client, SHARED, act_key, clean, now,  # noqa: E402
                       read_log, write_json, write_model, MODEL)
from gu_catalog import merge_missing  # noqa: E402
from region_keys import day_in, one_of_each, with_key  # noqa: E402

REGION = "lombardia"
DATASET = "abjw-hhay"
META = f"https://www.dati.lombardia.it/api/views/{DATASET}.json"
CSV = f"https://www.dati.lombardia.it/api/views/{DATASET}/rows.csv?accessType=DOWNLOAD"
LICENSE = ("Catalogo \"CRL - Leggi Regionali della Lombardia\", Consiglio regionale della Lombardia, "
           "pubblicato su dati.lombardia.it (https://www.dati.lombardia.it/d/abjw-hhay), "
           "licenza Creative Commons CC0 1.0 Universal.")
STATUS = {"vigente": "live", "abrogata": "repealed"}  # "abrogata sotto condizione": left "" (unknown)
KINDS = [("Legge Regionale", "legge.regionale"), ("Regolamento Regionale", "regolamento.regionale"),
         ("Regolamento Interno", "regolamento.consiglio.regionale"),
         ("L.R. Statutaria", "legge.statutaria.regionale")]


def fetch(args):
    c = Client(REGION)
    c.fetch(META, rel="catalog/meta.json", refresh=True)
    raw = c.fetch(CSV, rel="catalog/rows.csv", refresh=True)
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    print(f"{len(rows)} rows in the catalogue", file=sys.stderr)
    probe = {"at": now()}
    first = next((r for r in rows if r.get("link_testo_xml")), None)
    if first:
        url = first["link_testo_xml"].replace("http://", "https://", 1)
        probe["url"] = url
        try:
            c.fetch(url, rel="probe/text.xml", attempts=1, refresh=True)
            probe["answer"] = "ok"
        except Blocked as e:
            probe["answer"] = f"blocked: {e}"
        except Exception as e:  # noqa: BLE001
            probe["answer"] = f"error: {e!r}"[:300]
    write_json(c.path("probe.json"), probe)
    print("text probe:", probe.get("answer"), file=sys.stderr)


def _iso(d: str):
    d = (d or "").strip()
    if not d:
        return None
    dd, mm, yy = d.split("/")
    return f"{yy}-{mm}-{dd}"


def convert_rows(rows: list) -> list:
    acts = []
    for r in rows:
        # tipo_doc is "legger" on every row; the kind is in the citation
        kind = next((k for w, k in KINDS if r["estremi"].startswith(w)), None)
        if kind is None:
            raise ValueError(f"unknown act type: {r['estremi']!r}")
        date = _iso(r["data_legge"])
        number = r["numero_legge"].strip()
        raw_status = clean(r["stato_legge"])
        st = STATUS.get(raw_status.lower())
        a = {
            "key": act_key(kind, REGION, date, number),
            "issuer": f"regione.{REGION}",
            "kind": kind, "date": date, "number": number,
            "title": clean(r["titolo"]),
            "pub": _iso(r.get("data_BURL") or r.get("data_burl") or ""),
            "version": None,
            "status": st or "",
            "status_note": raw_status,
            "source": r.get("link_testo_html") or "",
            "parts": [],
            "catalog": {"id": r["ids"], "estremi": clean(r["estremi"]),
                        "burl": clean(r.get("numero_BURL") or r.get("numero_burl") or ""),
                        "last_change": _iso(r["data_ultima_modifica"]),
                        "xml": r.get("link_testo_xml") or ""},
            "text_missing": "normelombardia rejects automated requests (Request Rejected)",
        }
        # the citation and the column of the day disagree on 14 rows, and the citation is right: the laws
        # that cite these, and the Gazzetta, give its day (l.r. 15/2025 is of 8 August, the column says 31
        # July); for ten of them the catalogue has a second row with the right day in both
        day = day_in(a["catalog"]["estremi"])
        acts.append(with_key(a, act_key(kind, REGION, day, number)) if day and day != date else a)
    return one_of_each(acts)


def convert(args):
    c = Client(REGION)
    with open(c.path("catalog/rows.csv"), encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    acts = convert_rows(rows)
    acts, gu_added, gu_prov = merge_missing(acts, REGION)
    out = write_model(REGION, acts, args.out)
    log = read_log(REGION)
    with open(c.path("probe.json"), encoding="utf-8") as f:
        probe = json.load(f)
    sources = {
        "region": REGION,
        "license": LICENSE,
        "bulk": [{k: log[f][k] for k in ("url", "at", "bytes", "sha256") if k in log[f]}
                 for f in ("catalog/meta.json", "catalog/rows.csv") if f in log],
        "texts": {"host": "normelombardia.consiglio.regione.lombardia.it", "probe": probe},
        "acts": len(acts),
        "gu_catalogue": {"added": gu_added, "index": gu_prov,
                         "rule": "acts of the GU 3a Serie Speciale with no act of the same kind, year and number here; catalogue only"},
        "converted": now(),
    }
    write_json(os.path.join(args.sources, f"{REGION}.json"), sources)
    print(f"wrote {out}: {len(acts)} acts", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch")
    cv = sub.add_parser("convert")
    cv.add_argument("--out", default=MODEL)
    cv.add_argument("--sources", default=os.path.join(MODEL, "sources"))
    args = ap.parse_args()
    if args.cmd == "fetch":
        fetch(args)
    else:
        convert(args)


if __name__ == "__main__":
    main()
