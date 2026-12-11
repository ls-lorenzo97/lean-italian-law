"""Abruzzo: regional acts from the Gazzetta Ufficiale, 3a Serie Speciale "Regioni" (testo originario).

  python3 -I tools/regions/gu_regioni.py index              # the GU inventory (shared by both regions)
  python3 -I tools/regions/gu_regioni.py acts abruzzo
  python3 -I tools/regions/abruzzo.py convert                 # -> data/model/regions/abruzzo.jsonl.gz

Why not the Consiglio regionale's own banca dati: its testo vigente is on
www2.consiglio.regione.abruzzo.it/leggi_tv (linked from www.regione.abruzzo.it, "Leggi regionali -
Testi storici e vigenti"), and every host of the Consiglio (www, www2, consiglio.regione.abruzzo.it,
crabruzzo.it) closes the connection during the TLS handshake from this environment (10 December
2026; "connection reset by peer"), so the link (leggi_tv/accesso/entra_pwd.asp) could not be
opened. This is not worked around.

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

REGION = "abruzzo"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["convert"])
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    gu_regioni.convert_region(REGION, args.out)


if __name__ == "__main__":
    main()
