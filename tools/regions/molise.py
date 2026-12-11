"""Molise: regional acts from the Gazzetta Ufficiale, 3a Serie Speciale "Regioni" (testo originario).

  python3 -I tools/regions/gu_regioni.py index              # the GU inventory (shared by both regions)
  python3 -I tools/regions/gu_regioni.py acts molise
  python3 -I tools/regions/molise.py convert                 # -> data/model/regions/molise.jsonl.gz

Why not the Consiglio regionale's own banca dati: every page of consiglio.regione.molise.it
answers HTTP 500 with a FortiWeb "Web Page Blocked!" page (Attack ID 20000018) to this environment,
www.consiglio.regione.molise.it presents a self-signed certificate (TLS cannot be verified), and
www.regione.molise.it and www3.regione.molise.it close the connection (10 December 2026). The block
is not worked around.

So this converter reads the acts the GU 3a Serie Speciale republished (from 1988, the first year
of its online archive). The text is the one first published, not the coordinated one: amendments
are not applied and "status" is left empty (not known from this source), with a status_note that
says so. Acts before 1988 and acts the GU did not republish are missing.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gu_regioni  # noqa: E402

REGION = "molise"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["convert"])
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    gu_regioni.convert_region(REGION, args.out)


if __name__ == "__main__":
    main()
