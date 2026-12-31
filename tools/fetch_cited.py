"""Download the acts the corpus cites, as Normattiva consolidated AKN (vigente).

For each act that tools/cited.py resolved, one asynchronous export of the
Normattiva open-data API: an advanced search on type, number, year (and day and
month when the citation gives them), format AKN, richiestaExport V. The answer
must hold exactly one act, whose AKN urn:nir alias then gives the act's
canonical key (a citation that gives only the year gets its date from it).

Writes:
  data/raw/cited/<key>/...xml      the AKN file, as unzipped
  data/sources-cited.json          request, token, URL, time and SHA-256 per act

  python3 -I tools/fetch_cited.py              fetch what is missing
  python3 -I tools/fetch_cited.py --refetch    fetch everything again

Source: Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca
dello Stato, licenza CC BY 4.0.
"""
import argparse
import datetime as dt
import glob
import hashlib
import io
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from actref import ActId  # noqa: E402
from fetch import API, UA, safe_extract, sha256  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "cited")
MODEL = os.path.join(ROOT, "data", "model")
SOURCES = os.path.join(ROOT, "data", "sources-cited.json")
AKN = "{http://docs.oasis-open.org/legaldocml/ns/akn/3.0}"
POLL, POLLS = 4, 90  # seconds between status checks, and how many

# URN act type -> (Normattiva type code, name), from GET /tipologiche/denominazione-atto
TYPES = {
    "legge": ("PLE", "LEGGE"),
    "legge.costituzionale": ("PLC", "LEGGE COSTITUZIONALE"),
    "decreto.legge": ("PDL", "DECRETO-LEGGE"),
    "decreto.legislativo": ("PLL", "DECRETO LEGISLATIVO"),
    "decreto.del.presidente.della.repubblica": ("PPR", "DECRETO DEL PRESIDENTE DELLA REPUBBLICA"),
    "decreto.del.presidente.del.consiglio.dei.ministri": ("PCM_DPC", "DECRETO DEL PRESIDENTE DEL CONSIGLIO DEI MINISTRI"),
    "regio.decreto": ("PRD", "REGIO DECRETO"),
    "regio.decreto.legge": ("PRL", "REGIO DECRETO-LEGGE"),
    "regio.decreto.legislativo": ("RDL", "REGIO DECRETO LEGISLATIVO"),
    "decreto.legislativo.luogotenenziale": ("PLG", "DECRETO LEGISLATIVO LUOGOTENENZIALE"),
    "decreto.legge.luogotenenziale": ("DLL", "DECRETO-LEGGE LUOGOTENENZIALE"),
    "decreto.luogotenenziale": ("PLU", "DECRETO LUOGOTENENZIALE"),
    "decreto.legislativo.del.capo.provvisorio.dello.stato": ("DCS", "DECRETO LEGISLATIVO DEL CAPO PROVVISORIO DELLO STATO"),
}


def family(kind: str) -> str:
    """A regio decreto-legge is a decreto-legge, a D.Lgs.Lgt. a decreto legislativo: a citation may name them loosely."""
    return re.sub(r"^regio\.|\.luogotenenziale$|\.del\.capo\.provvisorio\.dello\.stato$", "", kind)


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def folder(key: str) -> str:
    return re.sub(r"[^A-Za-z0-9.\-]+", "_", key)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def call(method: str, url: str, body=None, attempts: int = 5):
    """(status, headers, bytes); 3xx answers are returned, not followed."""
    data = json.dumps(body).encode() if body is not None else None
    for i in range(attempts):
        headers = {"User-Agent": UA}
        if data is not None:  # the API's firewall refuses a GET that declares a JSON body
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with _OPENER.open(req, timeout=300) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            if 300 <= e.code < 400 or e.code in (400, 404, 422):
                return e.code, e.headers, e.read()
            err = e
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            err = e
        print(f"  retry {i + 1} after {err}", file=sys.stderr)
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"{method} {url}: {err}")


def request_body(act: ActId, typed: bool = True) -> dict:
    p = {"numeroProvvedimento": act.number, "annoProvvedimento": act.year,
         "titoloContainsType": "ALL_WORDS", "testoContainsType": "ALL_WORDS", "limitaAnniVigenza": False}
    if typed:
        code, name = TYPES[act.kind]
        p["filtriMap"] = {"codice_tipo_provvedimento": code}
        p["denominazioneAtto"] = name
    if act.date:
        p["meseProvvedimento"], p["giornoProvvedimento"] = int(act.date[5:7]), int(act.date[8:10])
    return {"formato": "AKN", "tipoRicerca": "A", "modalita": "C", "richiestaExport": "V",
            "parametriRicerca": p}


def export(body: dict):
    """Run one asynchronous export; (token, download URL, zip bytes, status JSON)."""
    st, _, tok = call("POST", API + "/ricerca-asincrona/nuova-ricerca", body)
    token = tok.decode().strip().strip('"')
    if st not in (200, 202) or not re.fullmatch(r"[0-9a-f\-]{36}", token):
        raise RuntimeError(f"nuova-ricerca: {st} {tok[:200]!r}")
    call("PUT", API + "/ricerca-asincrona/conferma-ricerca", {"token": token})
    for _ in range(POLLS):
        time.sleep(POLL)
        st, h, b = call("GET", API + f"/ricerca-asincrona/check-status/{token}")
        loc = h.get("x-ipzs-location")
        if st == 303 and loc:
            st2, _, blob = call("GET", loc)
            if st2 != 200:
                raise RuntimeError(f"download {loc}: {st2}")
            return token, loc, blob, json.loads(b or b"{}")
        if st != 200:
            raise RuntimeError(f"check-status {token}: {st} {b[:200]!r}")
    raise RuntimeError(f"export {token} not ready after {POLL * POLLS} s")


def urn_of(xml_path: str) -> str:
    for _, el in ET.iterparse(xml_path):
        if el.tag == AKN + "FRBRalias" and el.get("name") == "urn:nir":
            return el.get("value")
    raise ValueError(f"{xml_path}: no urn:nir alias")


_URN = re.compile(r"^urn:nir:[a-z.]+:([a-z.]+):(\d{4})-(\d{2})-(\d{2});(\d+)")


def act_of_urn(urn: str) -> ActId:
    m = _URN.match(urn)
    if not m:
        raise ValueError(f"unexpected urn {urn!r}")
    kind, y, mo, d, n = m.groups()
    return ActId(kind, int(y), int(n), f"{y}-{mo}-{d}")


def fetch_one(act: ActId) -> dict:
    tries = [request_body(act, typed=True)]
    if act.date:  # the citation may name the type loosely (decreto legislativo vs ... luogotenenziale)
        tries.append(request_body(act, typed=False))
    for body in tries:
        token, url, blob, status = export(body)
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            xmls = [i.filename for i in z.infolist() if i.filename.endswith(".xml")]
            if len(xmls) != 1:
                print(f"  {act.key}: {len(xmls)} acts in the answer", file=sys.stderr)
                continue
            dest = os.path.join(RAW, folder(act.key))
            shutil.rmtree(dest, ignore_errors=True)
            os.makedirs(dest)
            safe_extract(z, dest)
        path = glob.glob(os.path.join(dest, "**", "*.xml"), recursive=True)[0]
        urn = urn_of(path)
        found = act_of_urn(urn)
        if found.number != act.number or found.year != act.year or (act.date and found.date != act.date):
            raise RuntimeError(f"{act.key}: Normattiva answered {urn}")
        return {"requested": act.key, "key": found.key, "urn": urn,
                "file": os.path.relpath(path, ROOT), "url": url, "token": token,
                "request": {"url": API + "/ricerca-asincrona/nuova-ricerca", "body": body},
                "retrieved": now(), "sha256": sha256(blob), "bytes": len(blob),
                "xml_sha256": sha256(open(path, "rb").read()), "status": status}
    same = same_number(act)
    raise RuntimeError(f"{act.key}: no single act found" + (f"; {same}" if same else ""))


def same_number(act: ActId):
    """What Normattiva holds under the citation's number and year, when the citation's type or date
    finds nothing: the official collection numbers acts by year, so one act is expected."""
    p = {"numeroProvvedimento": act.number, "annoProvvedimento": act.year, "titoloContainsType": "ALL_WORDS",
         "testoContainsType": "ALL_WORDS", "limitaAnniVigenza": False,
         "paginazione": {"paginaCorrente": 1, "numeroElementiPerPagina": 10}}
    st, _, b = call("POST", API + "/ricerca/avanzata", p)
    found = json.loads(b or b"{}") if st == 200 else {}
    if found.get("numeroAttiTrovati") != 1:
        return None
    a = found["listaAtti"][0]
    return (f"Normattiva's act n. {act.number} of {act.year} is the {a['descrizioneAtto']} "
            f"(Gazzetta Ufficiale of {a['dataGU']})")


def wanted() -> list:
    rows = json.load(open(os.path.join(MODEL, "cited.json")))
    acts = {}
    for r in rows:
        if r["status"] == "resolved":
            acts[r["act_key"]] = ActId(**r["act"])
    return [acts[k] for k in sorted(acts)]


def main(argv: list) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    p.add_argument("--refetch", action="store_true", help="download again the acts already held")
    a = p.parse_args(argv)
    old = json.load(open(SOURCES)) if os.path.exists(SOURCES) else {"acts": []}
    have = {s["requested"]: s for s in old["acts"]}
    out = []
    for act in wanted():
        s = have.get(act.key)
        if s and "file" in s and not a.refetch and os.path.exists(os.path.join(ROOT, s["file"])):
            out.append(s)
            continue
        try:
            s = fetch_one(act)
        except (RuntimeError, ValueError, zipfile.BadZipFile) as e:
            print(f"FAILED {act.key}: {e}", file=sys.stderr)
            out.append({"requested": act.key, "error": str(e), "retrieved": now()})
            continue
        print(f"{act.key} -> {s['urn']} ({s['bytes']} bytes)")
        out.append(s)
        with open(SOURCES, "w") as f:  # save progress
            json.dump({"attribution": ATTRIBUTION, "acts": out + [x for k, x in have.items()
                                                                  if k not in {o['requested'] for o in out}]},
                      f, indent=1, ensure_ascii=False)
    with open(SOURCES, "w") as f:
        json.dump({"attribution": ATTRIBUTION, "acts": sorted(out, key=lambda s: s["requested"])},
                  f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"{sum('urn' in s for s in out)} acts, {sum('error' in s for s in out)} failed")


ATTRIBUTION = ("Fonte: Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca dello Stato, "
               "licenza CC BY 4.0. Testo non autentico e gratuito.")

if __name__ == "__main__":
    main(sys.argv[1:])
