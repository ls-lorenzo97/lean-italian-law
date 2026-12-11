"""Download every state act in Normattiva, in bulk, as consolidated AKN.

Normattiva's open-data API has an asynchronous export: a search is queued,
confirmed, processed on the server, and its result downloaded as one ZIP.
This script runs one export per year of enactment (1800-2026), with the
text as in force today ("V"). Acts repealed in full come back as stubs that
keep their article structure and the repeal notes, which is what the checks
need to know a target is gone. Years that the server will not export in one
piece are split into months, then into days.

The collection "Atti normativi abrogati (in originale)" is downloaded too:
it lists every act repealed in full and gives its original text, so faults
inside acts that were in force before their repeal can be found.

Writes (data/raw/ is not committed):
  data/raw/state/V/<from>_<to>.zip        one ZIP per export window
  data/raw/state/abrogati_O.zip           the repealed acts, original text
  data/sources-state.json                 every window: request, token,
                                          number of acts, bytes, SHA-256
  data/sources-state-abrogati.json        the same for the repealed acts

Usage: python3 -I tools/fetch_state.py [--years 1861-2026] [--workers 2]
                                       [--mode V|O3] [--abrogati] [--check]

--check downloads nothing: it compares each ZIP on disk with the number of acts
the server counted for its window and lists the windows that hold fewer. The
export counts a few acts it does not deliver; they are missing from the corpus.

--mode O3 runs the same yearly exports for the acts repealed in full only,
in their original text (data/raw/state/O3/, manifest
data/sources-state-repealed-original.json): the text they had while in force.

Requests carry no Content-Type unless they have a body: the Poligrafico's
firewall blocks a GET that declares JSON. Every request is retried with
backoff; a window that fails is split, never skipped silently.

Source: Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca
dello Stato, licenza CC BY 4.0.
"""
import argparse
import calendar
import concurrent.futures as cf
import datetime as dt
import hashlib
import http.client
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

API = "https://api.normattiva.it/t/normattiva.api/bff-opendata/v1/api/v1"
UA = "lean-italian-law/0.2 (open-data research)"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "state")
MANIFEST = os.path.join(ROOT, "data", "sources-state.json")
MANIFEST_ABROGATI = os.path.join(ROOT, "data", "sources-state-abrogati.json")
MANIFEST_O3 = os.path.join(ROOT, "data", "sources-state-repealed-original.json")
POLL = 15  # seconds between status checks
LOCK = threading.Lock()


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def log(*a) -> None:
    with LOCK:
        print(now(), *a, file=sys.stderr, flush=True)


def request(method: str, url: str, body=None, timeout=120):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"User-Agent": UA}
    if data is not None:
        headers["Content-Type"] = "application/json"
    for i in range(10):
        r = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(r, timeout=timeout) as f:
                return f.status, f.read()
        except urllib.error.HTTPError as e:
            b = e.read()
            if e.code in (429, 502, 503, 504, 529):
                log("busy", e.code, url[-50:]); time.sleep(30 * (i + 1)); continue
            if e.code == 409:  # firewall: back off hard, then retry
                log("firewall 409", url[-50:]); time.sleep(120 * (i + 1)); continue
            return e.code, b
        except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError, OSError) as e:
            log("retry", method, url[-50:], repr(e)[:120]); time.sleep(10 * (i + 1))
    raise RuntimeError(f"request failed: {method} {url}")


def iso(d: dt.date, end: bool) -> str:
    return d.isoformat() + ("T23:59:59.000Z" if end else "T00:00:00.000Z")


def export(params: dict, out: str, fmt: str = "V", maxwait: int = 5400) -> dict:
    """One asynchronous export; returns its manifest entry."""
    body = {"formato": "AKN", "richiestaExport": fmt, "modalita": "C",
            "tipoRicerca": "A", "parametriRicerca": params}
    st, tok = request("POST", API + "/ricerca-asincrona/nuova-ricerca", body)
    tok = tok.decode().strip()
    if st not in (200, 202) or len(tok) > 64:
        raise RuntimeError(f"nuova-ricerca {st}: {tok[:200]}")
    st, b = request("PUT", API + "/ricerca-asincrona/conferma-ricerca", {"token": tok})
    if st == 204:
        return {"token": tok, "acts": 0, "bytes": 0}
    t0 = time.time()
    status = {}
    while True:
        time.sleep(POLL)
        st, b = request("GET", API + "/ricerca-asincrona/check-status/" + tok)
        try:
            status = json.loads(b)
        except ValueError:
            status = {}
        stato = status.get("stato")
        if st == 204:
            return {"token": tok, "acts": 0, "bytes": 0}
        if stato == 3:
            break
        if stato in (4, 5) or st >= 400:
            raise RuntimeError(f"export failed {st} {status or b[:200]}")
        if time.time() - t0 > maxwait:
            raise RuntimeError("export timed out")
    acts = status.get("totAtti") or 0
    url = API + "/collections/download/collection-asincrona/" + tok
    # The server streams the ZIP chunked and sometimes cuts it short: retry the
    # same token a few times, then let the caller split the window (smaller ZIPs).
    for i in range(4):
        try:
            h = hashlib.sha256()
            n = 0
            r = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(r, timeout=600) as f, open(out + ".part", "wb") as o:
                while True:
                    c = f.read(1 << 20)
                    if not c:
                        break
                    o.write(c); h.update(c); n += len(c)
            with zipfile.ZipFile(out + ".part") as z:  # a cut ZIP has no central directory
                if acts and not any(not x.is_dir() for x in z.infolist()):
                    raise zipfile.BadZipFile("empty")
            os.replace(out + ".part", out)
            return {"token": tok, "acts": acts, "bytes": n, "sha256": h.hexdigest()}
        except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError, OSError,
                zipfile.BadZipFile) as e:
            log("download retry", tok, repr(e)[:120]); time.sleep(15 * (i + 1))
    if os.path.exists(out + ".part"):
        os.remove(out + ".part")
    raise RuntimeError("download failed " + tok)


def delivered(path: str) -> int:
    """The acts a ZIP of the export holds: one XML file for each. Not one folder: acts that share
    type, date and number (the royal decrees of the supplementary series) share a folder."""
    with zipfile.ZipFile(path) as z:
        return sum(1 for x in z.infolist() if x.filename.lower().endswith(".xml"))


def shortfalls(m: dict, mode: str = "V") -> list:
    """The windows whose ZIP holds fewer acts than the server counted (totAtti):
    [(window, counted, held)]. The export leaves a few acts out and still counts them
    (legge 23 dicembre 1998, n. 454; d.P.R. 30 giugno 2000, n. 230), so the count of
    the manifest is not the count of the corpus."""
    out = []
    for key, e in sorted(m["windows"].items()):
        path = os.path.join(RAW, mode, key + ".zip")
        if e.get("acts", 0) > 0 and os.path.exists(path):
            held = delivered(path)
            if held < e["acts"]:
                out.append((key, e["acts"], held))
    return out


def windows_for_year(y: int):
    return [(dt.date(y, 1, 1), dt.date(y, 12, 31))]


def split(a: dt.date, b: dt.date):
    if (a.year, a.month) != (b.year, b.month):  # split by month
        out = []
        d = a
        while d <= b:
            last = dt.date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])
            out.append((d, min(last, b)))
            d = last + dt.timedelta(days=1)
        return out
    if a == b:
        return None
    mid = a + (b - a) // 2
    return [(a, mid), (mid + dt.timedelta(days=1), b)]


def load_manifest() -> dict:
    if os.path.exists(MANIFEST):
        with open(MANIFEST) as f:
            return json.load(f)
    return {"attribution": ("Fonte: Normattiva (https://www.normattiva.it), "
                            "Istituto Poligrafico e Zecca dello Stato, licenza "
                            "CC BY 4.0. Testo non autentico e gratuito."),
            "windows": {}, "collections": {}}


def save_manifest(m: dict) -> None:
    with LOCK:
        tmp = MANIFEST + ".tmp"
        with open(tmp, "w") as f:
            json.dump(m, f, indent=1, ensure_ascii=False, sort_keys=True)
            f.write("\n")
        os.replace(tmp, MANIFEST)


def fetch_window(m: dict, a: dt.date, b: dt.date, mode: str = "V") -> int:
    """mode "V": every act, text in force. mode "O3": acts repealed in full
    (classe 3), original text."""
    key = f"{a.isoformat()}_{b.isoformat()}"
    out = os.path.join(RAW, mode, key + ".zip")
    if key in m["windows"] and (m["windows"][key]["acts"] == 0 or os.path.exists(out)):
        return m["windows"][key]["acts"]
    params = {"dataInizioEmanazione": iso(a, False), "dataFineEmanazione": iso(b, True)}
    if mode == "O3":
        params["classeProvvedimento"] = "3"
    try:
        e = export(params, out, "O" if mode == "O3" else "V")
    except RuntimeError as err:
        parts = split(a, b)
        log("split", key, err)
        if not parts:
            with LOCK:
                m["windows"][key] = {"error": str(err)[:300], "acts": -1, "retrieved": now()}
            save_manifest(m)
            return 0
        return sum(fetch_window(m, x, y, mode) for x, y in parts)
    e.update({"request": params, "format": "O" if mode == "O3" else "V", "retrieved": now()})
    with LOCK:
        m["windows"][key] = e
    save_manifest(m)
    log("ok", key, e["acts"], "acts", e["bytes"], "bytes")
    return e["acts"]


def fetch_abrogati(m: dict) -> None:
    name = "Atti normativi abrogati (in originale)"
    url = (API + "/collections/download/collection-preconfezionata?"
           + urllib.parse.urlencode({"nome": name, "formato": "AKN", "formatoRichiesta": "O"}))
    out = os.path.join(RAW, "abrogati_O.zip")
    for i in range(6):
        try:
            h = hashlib.sha256(); n = 0
            r = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(r, timeout=7200) as f, open(out + ".part", "wb") as o:
                while True:
                    c = f.read(1 << 20)
                    if not c:
                        break
                    o.write(c); h.update(c); n += len(c)
            os.replace(out + ".part", out)
            entry = {"url": url, "bytes": n, "sha256": h.hexdigest(), "retrieved": now()}
            with open(MANIFEST_ABROGATI, "w") as f:  # its own file: the year
                json.dump(entry, f, indent=1)    # exports may run at the same time
                f.write("\n")
            log("ok abrogati", n, "bytes")
            return
        except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError, OSError) as e:
            log("abrogati retry", repr(e)[:160]); time.sleep(60 * (i + 1))
    raise RuntimeError("abrogati download failed")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--years", default="1800-2026")
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--abrogati", action="store_true")
    p.add_argument("--mode", default="V", choices=["V", "O3"])
    p.add_argument("--check", action="store_true", help="list the windows that hold fewer acts than the server counted")
    a = p.parse_args()
    global MANIFEST
    if a.mode == "O3":
        MANIFEST = MANIFEST_O3
    os.makedirs(os.path.join(RAW, a.mode), exist_ok=True)
    m = load_manifest()
    if a.check:
        for key, counted, held in shortfalls(m, a.mode):
            print(key, "the server counts", counted, "acts, the ZIP holds", held)
        return
    if a.abrogati:
        fetch_abrogati(m)
        return
    y0, y1 = (int(x) for x in a.years.split("-"))
    years = list(range(y1, y0 - 1, -1))
    total = 0
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(lambda y: sum(fetch_window(m, s, e, a.mode) for s, e in windows_for_year(y)), y): y
                for y in years}
        for f in cf.as_completed(futs):
            try:
                total += f.result()
            except Exception as e:  # report it and go on with the other years
                log("FAILED", futs[f], repr(e)[:300])
    log("done", total, "acts")


if __name__ == "__main__":
    main()
