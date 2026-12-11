"""Valle d'Aosta: record why no law could be fetched.

  python3 -I tools/regions/valle_d_aosta.py fetch    # one try per host, writes probe.json
  python3 -I tools/regions/valle_d_aosta.py convert  # writes the provenance file only

The coordinated texts are in the Consiglio Valle's database "Leggi e regolamenti"
(https://www.consiglio.vda.it/app/leggieregolamenti). Every host of the Consiglio
closes the connection during the TLS handshake from here ("connection reset by
peer"), the same answer the first survey got; the fetcher tries once per host
and records it, without retrying another way.

What is reachable is the Region's site (www.regione.vda.it), which carries the
Bollettino Ufficiale only as PDF issues: the laws as published, not the text
in force, and not in a form this converter reads.

So the model is a catalogue: the laws and regulations of the Region republished
in the Gazzetta Ufficiale, 3a Serie Speciale, from 1988 (the index built by
tools/regions/gu_regioni.py, read through gu_catalog.py): date, number, title,
status "" and no text. Laws before 1988 are missing.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nordovest import Blocked, Client, now, write_json, write_model, MODEL  # noqa: E402
from gu_catalog import INDEX, catalogue, index_provenance, read_index  # noqa: E402

REGION = "valle.d.aosta"
SLUG = "valle-d-aosta"
HOSTS = ["https://www.consiglio.vda.it/app/leggieregolamenti",
         "https://consiglio.vda.it/",
         "https://www.regione.vda.it/affari_legislativi/bollettino_ufficiale/default_i.asp"]


def fetch(args):
    c = Client(SLUG)
    out = []
    for u in HOSTS:
        e = {"url": u, "at": now()}
        try:
            b = c.fetch(u, attempts=2)
            e["answer"] = f"ok ({len(b)} bytes)"
        except Blocked as x:
            e["answer"] = f"blocked: {x}"
        except Exception as x:  # noqa: BLE001
            e["answer"] = f"error: {x!r}"[:300]
        print(u, e["answer"], file=sys.stderr)
        out.append(e)
    write_json(c.path("probe.json"), out)


def convert(args):
    import json
    c = Client(SLUG)
    with open(c.path("probe.json"), encoding="utf-8") as f:
        probe = json.load(f)
    acts = catalogue(REGION, read_index(args.index)) if os.path.exists(args.index) else []
    for a in acts:
        a["text_missing"] = ("solo catalogo: i siti del Consiglio Valle chiudono la connessione da qui; "
                             "testo originario in Gazzetta Ufficiale")
    path = write_model(SLUG, acts, args.out) if acts else None
    write_json(os.path.join(args.sources, f"{SLUG}.json"), {
        "region": REGION, "acts": len(acts), "probe": probe, "converted": now(),
        "catalogue": {"index": index_provenance(args.index) if acts else None,
                      "from": "Gazzetta Ufficiale, 3a Serie Speciale (Regioni), 1988-",
                      "acts": len(acts)},
        "note": ("Consiglio Valle: connessione chiusa durante l'handshake TLS da questo ambiente "
                 "(tunnel chiuso a monte, non un 403); il Bollettino Ufficiale regionale e' solo in PDF. "
                 "Il modello e' un catalogo dalla Gazzetta Ufficiale (dal 1988), senza testi e senza stato.")})
    print(f"wrote {path}: {len(acts)} acts", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch")
    cv = sub.add_parser("convert")
    cv.add_argument("--sources", default=os.path.join(MODEL, "sources"))
    cv.add_argument("--out", default=MODEL)
    cv.add_argument("--index", default=INDEX)
    args = ap.parse_args()
    fetch(args) if args.cmd == "fetch" else convert(args)


if __name__ == "__main__":
    main()
