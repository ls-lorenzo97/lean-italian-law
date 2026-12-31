"""Download the first-release sources from Normattiva open data.

Writes:
  data/raw/codici/<act folder>/<file>.xml   the "Codici" collection, AKN, vigente
  data/raw/cost/art_<n>.json               Costituzione, one API answer per article
  data/raw/cost/disp_<n>.json              Disposizioni transitorie e finali
  data/sources.json                        URL, retrieval time and SHA-256 of each

Source: Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca
dello Stato, licenza CC BY 4.0.
"""
import argparse
import datetime as dt
import hashlib
import http.client
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile

API = "https://api.normattiva.it/t/normattiva.api/bff-opendata/v1/api/v1"
CODICI_URL = (API + "/collections/download/collection-preconfezionata"
              "?nome=Codici&formato=AKN&formatoRichiesta=V")
DETTAGLIO_URL = API + "/atto/dettaglio-atto"
COST = {"dataGU": "1947-12-27", "codiceRedazionale": "047U0001"}
COST_ARTICLES = 139
UA = "lean-italian-law/0.1 (open-data research)"
PAUSE = 0.5  # at most 2 requests per second

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def get(url: str, attempts: int = 4) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for i in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return r.read()
        except (urllib.error.URLError, http.client.IncompleteRead, ConnectionError) as e:
            if i == attempts - 1:
                raise
            print(f"retrying after {type(e).__name__}", file=sys.stderr)
            time.sleep(5 * (i + 1))


def post_json(url: str, body: dict, attempts: int = 4) -> bytes:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), method="POST",
        headers={"User-Agent": UA, "Content-Type": "application/json"})
    for i in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:  # 404/422 carry a JSON body too
            return e.read()
        except (urllib.error.URLError, http.client.IncompleteRead, ConnectionError) as e:
            if i == attempts - 1:
                raise
            print(f"retrying after {type(e).__name__}", file=sys.stderr)
            time.sleep(10 * (i + 1))


def safe_extract(z: zipfile.ZipFile, dest: str) -> int:
    """Extract only regular files that stay inside dest."""
    dest = os.path.realpath(dest)
    n = 0
    for info in z.infolist():
        if info.is_dir():
            continue
        target = os.path.realpath(os.path.join(dest, info.filename))
        if not target.startswith(dest + os.sep):
            raise ValueError(f"unsafe path in archive: {info.filename!r}")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with z.open(info) as src, open(target, "wb") as out:
            out.write(src.read())
        n += 1
    return n


def fetch_codici(sources: list) -> None:
    blob = get(CODICI_URL)
    dest = os.path.join(RAW, "codici")
    os.makedirs(dest, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        n = safe_extract(z, dest)
    folders = [d for d in os.listdir(dest) if os.path.isdir(os.path.join(dest, d))]
    sources.append({"id": "codici", "url": CODICI_URL, "retrieved": now(),
                    "sha256": sha256(blob), "bytes": len(blob),
                    "files": n, "acts": len(folders)})
    print(f"codici: {len(folders)} acts, {n} files")


def article_html(answer: bytes) -> str | None:
    try:
        d = json.loads(answer)
    except ValueError:
        return None
    atto = (d.get("data") or {}).get("atto") or {}
    return atto.get("articoloHtml") or None


def fetch_cost(sources: list) -> None:
    dest = os.path.join(RAW, "cost")
    os.makedirs(dest, exist_ok=True)
    jobs = [("art", n, None) for n in range(1, COST_ARTICLES + 1)]
    jobs += [("disp", n, "1") for n in range(1, 40)]
    counts = {"art": 0, "disp": 0}
    for kind, n, flag in jobs:
        body = dict(COST, idArticolo=n, versione=0)
        if flag:
            body["flagTipoArticolo"] = flag
        ans = post_json(DETTAGLIO_URL, body)
        time.sleep(PAUSE)
        for wait in (10, 30, 60):  # the API sometimes answers without text when called quickly
            if article_html(ans) is not None or kind == "disp" and n > 18:
                break
            time.sleep(wait)
            ans = post_json(DETTAGLIO_URL, body)
        if article_html(ans) is None:
            if kind == "disp":
                break  # past the last disposizione
            raise RuntimeError(f"Costituzione art. {n}: no text")
        name = f"{kind}_{n}.json"
        with open(os.path.join(dest, name), "wb") as f:
            f.write(ans)
        counts[kind] += 1
        sources.append({"id": f"cost/{name}", "url": DETTAGLIO_URL,
                        "request": body, "retrieved": now(),
                        "sha256": sha256(ans), "bytes": len(ans)})
    print(f"cost: {counts['art']} articles, {counts['disp']} disposizioni")


def main(argv: list) -> None:
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    sources: list = []
    fetch_codici(sources)
    fetch_cost(sources)
    out = {
        "attribution": ("Fonte: Normattiva (https://www.normattiva.it), "
                        "Istituto Poligrafico e Zecca dello Stato, licenza "
                        "CC BY 4.0. Testo non autentico e gratuito."),
        "sources": sources,
    }
    with open(os.path.join(ROOT, "data", "sources.json"), "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])
