"""Download Normattiva's ready-made collections, one ZIP each.

The yearly exports of tools/fetch_state.py are the main source. Before 1954
the export service often drops the connection, while the ready-made
collections ("collezioni preconfezionate") come in one request each. They
fill the old years: the Regi decreti (about 91,000 acts), the royal
legislative decrees, the lieutenant's legislative decrees, the DPRs before
1954. Acts a yearly export already holds are read from that export only
(tools/state/index.py keeps the first source of each act).

Writes (data/raw/ is not committed):
  data/raw/state/V/zz-<collection>.zip        one ZIP per collection, AKN, text in force
  data/raw/state/O3/zz-<collection>.zip       the acts repealed in full, original text
  data/sources-state-collections.json         request, bytes, SHA-256, retrieval time

Usage: python3 -I tools/fetch_collections.py [--only "Regi decreti"]

Source: Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca
dello Stato, licenza CC BY 4.0.
"""
import argparse
import datetime as dt
import hashlib
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

API = "https://api.normattiva.it/t/normattiva.api/bff-opendata/v1/api/v1"
UA = "lean-italian-law/0.2 (open-data research)"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "state", "V")
RAW_O3 = os.path.join(ROOT, "data", "raw", "state", "O3")
MANIFEST = os.path.join(ROOT, "data", "sources-state-collections.json")
COLLECTIONS = ["Regi decreti", "Regi decreti legislativi", "Decreti legislativi luogotenenziali", "DPR",
               "DL e leggi di conversione", "Leggi costituzionali", "Testi Unici", "Codici", "Leggi di ratifica",
               "Atti normativi abrogati (in originale)"]
# the acts repealed in full come in their original text (format O), read like the O3 yearly exports
ORIGINAL = {"Atti normativi abrogati (in originale)"}


def log(*a) -> None:
    print(dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), *a, flush=True)


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _file_url(url: str) -> str:
    """The collection endpoint answers with a redirect to a one-time file URL."""
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with opener.open(req, timeout=120) as r:
            raise OSError("no redirect: HTTP %d" % r.status)
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
            return urllib.parse.urljoin(url, e.headers["Location"])
        raise


def target(name: str) -> str:
    return os.path.join(RAW_O3 if name in ORIGINAL else RAW, "zz-" + slug(name) + ".zip")


def fetch(name: str) -> dict:
    """Download one collection, resuming with HTTP ranges: the connection is cut
    every few minutes, and the file (hundreds of MB) takes longer. While the
    server prepares the file it answers 503 "Cache fill in progress"."""
    url = API + "/collections/download/collection-preconfezionata?" + urllib.parse.urlencode(
        {"nome": name, "formato": "AKN", "formatoRichiesta": "O" if name in ORIGINAL else "V"})
    out = target(name)
    part = out + ".part"
    total = None
    for i in range(300):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if total is not None and have == total:
            break
        try:
            furl = _file_url(url)
            headers = {"User-Agent": UA, "Accept": "*/*"}
            if have:
                headers["Range"] = "bytes=%d-" % have
            req = urllib.request.Request(furl, headers=headers)
            with urllib.request.urlopen(req, timeout=600) as r:
                cr = r.headers.get("Content-Range") or ""
                m = re.match(r"bytes (\d+)-\d+/(\d+)", cr)
                if r.status == 206 and m and int(m.group(1)) == have:
                    total = int(m.group(2))
                    mode = "ab"
                else:  # the whole file: start over
                    total = int(r.headers.get("Content-Length") or 0) or None
                    have, mode = 0, "wb"
                with open(part, mode) as f:
                    while True:
                        b = r.read(1 << 20)
                        if not b:
                            break
                        f.write(b)
            if total is None:
                break  # no length announced: what came is the file
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get("Retry-After") or 30) if e.code == 503 else 30 * min(i + 1, 10)
            log("wait", name, "HTTP", e.code, "have", have, "retry in", max(wait, 15))
            time.sleep(max(wait, 15))
        except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError, OSError) as e:
            log("resume", name, "have", os.path.getsize(part) if os.path.exists(part) else 0, "of", total,
                repr(e)[:120])
            time.sleep(10)
    else:
        raise RuntimeError("download failed: " + name)
    try:
        with zipfile.ZipFile(part) as z:
            n = sum(1 for x in z.infolist() if x.filename.lower().endswith(".xml"))
            bad = z.testzip()
    except zipfile.BadZipFile as e:
        os.remove(part)
        raise RuntimeError("bad zip: %s (%s)" % (name, e))
    if bad:
        os.remove(part)
        raise RuntimeError("corrupt member %s in %s" % (bad, name))
    h = hashlib.sha256()
    with open(part, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    size = os.path.getsize(part)
    os.replace(part, out)
    log("ok", name, n, "files", size, "bytes")
    return {"collection": name, "request": url, "file": os.path.relpath(out, ROOT), "xml_files": n,
            "bytes": size, "sha256": h.hexdigest(),
            "retrieved": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--only", default="")
    a = p.parse_args()
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(RAW_O3, exist_ok=True)
    m = json.load(open(MANIFEST)) if os.path.exists(MANIFEST) else {
        "attribution": "Fonte: Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca dello Stato, "
                       "licenza CC BY 4.0", "collections": {}}
    for name in COLLECTIONS:
        if a.only and name != a.only:
            continue
        if os.path.exists(target(name)) and name in m["collections"]:
            continue  # already here
        try:
            m["collections"][name] = fetch(name)
        except RuntimeError as e:
            log("FAILED", e)
            continue
        with open(MANIFEST + ".tmp", "w") as f:
            json.dump(m, f, ensure_ascii=False, indent=1)
        os.replace(MANIFEST + ".tmp", MANIFEST)


if __name__ == "__main__":
    main()
