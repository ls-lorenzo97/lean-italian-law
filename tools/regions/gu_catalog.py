"""Catalogue entries from the Gazzetta Ufficiale, 3a Serie Speciale (Regioni).

Regional laws and regulations are republished in the GU's regional series
since 1988. tools/regions/gu_regioni.py index builds an index of that series
(sources/gu-regioni-index.json in the shared folder: for each act the GU date and number, the editorial code,
the issuing Region, the heading "LEGGE REGIONALE 12 agosto 1987 , n. 78" and
the title). This module reads that file, without any request, and gives:

  - the catalogue of a Region whose own database cannot be reached
    (Valle d'Aosta);
  - the acts a regional database lacks (Veneto before October 2004, the
    Lombardia regulations missing from the open-data catalogue, a few laws
    elsewhere), added as catalogue entries: date, number, title, no text.

An act is added only when the model has no act of the same kind, year and
number, so a date printed differently in the two sources does not make a
second copy. Status stays "" (the GU does not say whether an act is in force).
"""
import hashlib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INDEX = os.path.join(os.environ.get("REGIONI_OUT", os.path.join(ROOT, "data", "raw", "regioni")), "sources", "gu-regioni-index.json")
PAGE = ("https://www.gazzettaufficiale.it/atto/regioni/caricaDettaglioAtto/originario?"
        "atto.dataPubblicazioneGazzetta={d}&atto.codiceRedazionale={c}")
ISSUERS = {"lombardia": "REGIONE LOMBARDIA", "veneto": "REGIONE VENETO", "liguria": "REGIONE LIGURIA",
           "piemonte": "REGIONE PIEMONTE", "valle.d.aosta": "REGIONE VALLE D'AOSTA"}
MONTHS = {m: i + 1 for i, m in enumerate(
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}
_HEAD = re.compile(r"^(LEGGE REGIONALE|REGOLAMENTO REGIONALE)\s+(\d{1,2})[°º]?\s+(\w+)\s+(\d{4})\s*,?\s*n\.\s*(\d+)", re.I)
_CODE = re.compile(r"\s*\(\s*[0-9A-Z]{6,10}\s*\)\s*$")
# Acts that the Gazzetta's index files under a Region that did not make them, by their code: the Region that did. Its own site has each
# of them, with the same day, number and title, and what they say agrees ("Rendiconto generale dell'Amministrazione della regione Liguria").
MISFILED = {**{f"093R{n:04d}": "liguria" for n in range(813, 827)},  # l.r. 36-49/1993, under Veneto, which has its own 36-49/1993
            "089R0918": "provincia.trento", "089R0919": "provincia.trento",  # l.p. 5 and 6/1989, under Bolzano
            "094R0888": "puglia",  # r.r. 1/1994, under Valle d'Aosta
            "095R0667": "lombardia",  # l.r. 19/1995, under Veneto
            "095R0754": "sicilia",  # l.r. 34/1995, under Valle d'Aosta
            "095R1109": "lazio",  # l.r. 37/1995, under Abruzzo
            "097R0614": "basilicata"}  # l.r. 29/1997, under Molise
KINDS = {"legge regionale": "legge.regionale", "regolamento regionale": "regolamento.regionale"}


def read_index(path: str = INDEX) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def index_provenance(path: str = INDEX) -> dict:
    with open(path, "rb") as f:
        data = f.read()
    return {"file": "sources/gu-regioni-index.json", "built_by": "tools/regions/gu_regioni.py index",
            "site": "https://www.gazzettaufficiale.it", "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def catalogue(region: str, index: dict, last_year: int = 2026) -> list:
    """Acts of a Region in the GU index, one per key (the first publication)."""
    out, seen = [], set()
    for x in index.get("acts", []):
        if x.get("emettitore") != ISSUERS[region] or x.get("code") in MISFILED:
            continue
        m = _HEAD.match(x.get("head") or "")
        if not m or m.group(3).lower() not in MONTHS:
            continue
        y, mo, dd = int(m.group(4)), MONTHS[m.group(3).lower()], int(m.group(2))
        if not 1970 <= y <= last_year:
            continue  # a misprinted year ("2094")
        kind = KINDS[re.sub(r"\s+", " ", m.group(1).lower())]
        date, number = f"{y:04d}-{mo:02d}-{dd:02d}", str(int(m.group(5)))
        key = f"{kind}.{region}:{date};{number}"
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "key": key, "issuer": f"regione.{region}", "kind": kind, "date": date, "number": number,
            "title": _CODE.sub("", x.get("title") or "").strip(), "pub": None, "version": None,
            "status": "", "status_note": "dal sommario della Gazzetta Ufficiale, 3a Serie Speciale; stato non noto",
            "source": PAGE.format(d=x["gu_date"], c=x["code"]), "parts": [],
            "catalog": {"source": "Gazzetta Ufficiale, 3a Serie Speciale (Regioni)", "gu_date": x["gu_date"],
                        "gu_num": x.get("gu_num"), "code": x["code"], "head": x.get("head")},
            "text_missing": "solo catalogo: testo non scaricato",
        })
    return out


def merge_missing(acts: list, region: str, path: str = INDEX):
    """Add to acts the GU acts with no act of the same kind, year and number.
    Returns (acts, added, provenance); without the index file, nothing is added."""
    if not os.path.exists(path):
        return acts, 0, None
    have = {(a["kind"], (a.get("date") or "")[:4], a.get("number")) for a in acts}
    add = [g for g in catalogue(region, read_index(path)) if (g["kind"], g["date"][:4], g["number"]) not in have]
    return acts + add, len(add), index_provenance(path)
