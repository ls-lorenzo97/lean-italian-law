"""Shared pieces for the regional fetchers and converters.

Every regional source here is fetched page by page, politely: one request at
a time per site, at least one second apart, with the project User-Agent, and
every response is kept under data/raw/regions/<regione>/ so a run can stop and
resume where it left off. Each request is logged (URL, time, bytes, SHA-256)
in data/raw/regions/<regione>/requests.jsonl; `provenance()` folds that log
into the sources file the plan asks for.

TLS is always verified. A site that sends an incomplete certificate chain
(it leaves out the intermediate) can be given that intermediate with
`cafile`: the chain is still verified up to a root in the trust store, the
way browsers complete it from the issuer's AIA link.

Nothing here works around a block: a 403, a CAPTCHA page or a login page
stops the fetch and is reported.
"""
import datetime as dt
import gzip
import hashlib
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from copies import law_once  # noqa: E402
from signs import put_right  # noqa: E402
from regions.region_keys import right_acts  # noqa: E402

UA = "lean-italian-law/0.3 (open-data research)"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data", "raw", "regions")
MODEL = os.path.join(ROOT, "data", "model", "regions")
SHARED = os.environ.get("REGIONI_OUT", os.path.join(ROOT, "data", "raw", "regioni"))  # the shared folder
# REGIONS_LOCAL=1: a trial run, nothing is copied to the shared folder
SHARE = not os.environ.get("REGIONS_LOCAL")


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def log(*a) -> None:
    print(now(), *a, file=sys.stderr, flush=True)


class Blocked(Exception):
    """The site refused us (403, CAPTCHA, login): stop and report."""


class Client:
    """One polite HTTP client per site."""

    def __init__(self, region: str, pause: float = 1.0, cafile: str | None = None,
                 timeout: int = 120):
        self.region = region
        self.dir = os.path.join(RAW, region)
        os.makedirs(self.dir, exist_ok=True)
        self.pause = pause
        self.timeout = timeout
        self.last = 0.0
        self.logf = open(os.path.join(self.dir, "requests.jsonl"), "a", encoding="utf-8")
        ctx = ssl.create_default_context()
        if cafile:
            ctx.load_verify_locations(cafile)
        # verify the whole chain up to a root, never stop at an intermediate
        if hasattr(ssl, "VERIFY_X509_PARTIAL_CHAIN"):
            ctx.verify_flags &= ~ssl.VERIFY_X509_PARTIAL_CHAIN
        self.opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))

    def path(self, name: str) -> str:
        return os.path.join(self.dir, name)

    def get(self, url: str, data: dict | None = None, name: str | None = None,
            refresh: bool = False, check=None) -> bytes:
        """GET (or POST form `data`) `url`; cache the body as `name`.

        `check(body)` may raise ValueError on a body that is not what we
        asked for (an error page): the request is retried, then fails.
        """
        if name:
            p = self.path(name)
            if os.path.exists(p) and not refresh:
                with open(p, "rb") as f:
                    return f.read()
        body_data = urllib.parse.urlencode(data).encode() if data is not None else None
        err, ok, bad_body = None, False, 0
        for attempt in range(6):
            wait = self.pause - (time.monotonic() - self.last)
            if wait > 0:
                time.sleep(wait)
            req = urllib.request.Request(url, data=body_data, headers={
                "User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/json,*/*"})
            try:
                with self.opener.open(req, timeout=self.timeout) as r:
                    body = r.read()
                    final = r.geturl()
                self.last = time.monotonic()
                if check:
                    check(body)
                ok = True
                break
            except urllib.error.HTTPError as e:
                self.last = time.monotonic()
                if e.code in (401, 403, 407, 429) and attempt >= 2:
                    raise Blocked(f"{url}: HTTP {e.code}")
                if e.code == 404:
                    raise
                err = e
            except ValueError as e:  # the body failed `check`: try once more, then give up
                self.last = time.monotonic()
                err = e
                bad_body += 1
                if bad_body >= 2:
                    break
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                self.last = time.monotonic()
                err = e
            time.sleep(min(60, 2 ** attempt * 2))
        if not ok:
            raise RuntimeError(f"{url}: {err}")
        rec = {"url": url, "final": final if final != url else None,
               "post": data, "retrieved": now(), "bytes": len(body),
               "sha256": hashlib.sha256(body).hexdigest(), "file": name}
        self.logf.write(json.dumps({k: v for k, v in rec.items() if v is not None},
                                   ensure_ascii=False) + "\n")
        self.logf.flush()
        if name:
            p = self.path(name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            tmp = p + ".part"
            with open(tmp, "wb") as f:
                f.write(body)
            os.replace(tmp, p)
        return body


def _num_key(n):
    m = re.match(r"(\d+)(.*)$", n or "")
    return (int(m.group(1)), m.group(2)) if m else (10 ** 9, n or "")


def _label(n: str) -> str:
    m = re.match(r"^\s*Art(?:icolo|\.)?\s*(.*?)\s*\.?\s*$", n or "", re.I)
    s = (m.group(1) if m else (n or "")).strip()
    return re.sub(r"[^0-9A-Za-z.]+", "-", s).strip("-").lower()


def _notes_of(x: dict) -> None:
    """One list of the source's notes: "note" (why a part is marked repealed) joins "notes"."""
    notes = list(x.get("notes") or [])
    one = x.pop("note", None)
    if one and one not in notes:
        notes.insert(0, one)
    if notes:
        x["notes"] = notes
    else:
        x.pop("notes", None)


def finalize(law: dict) -> dict:
    """The details of the common format that every converter shares (docs/regions.md):
    an id for every article and an id unique within its article for every comma, the
    source's notes as lists, "Articolo unico" as article 1, "r" always present."""
    from desig import parse_desig
    _notes_of(law)
    seen_art = set()
    for part in law.get("parts", []):
        for i, a in enumerate(part.get("articles", [])):
            if a.get("d") is None and re.fullmatch(r"\s*Art(?:icolo|\.)?\s*unico\s*\.?\s*", a.get("n") or "", re.I):
                a["d"] = [1, 0, 0, 0]
            elif a.get("d") is None and a.get("n"):
                try:
                    a["d"] = list(parse_desig(_label(a["n"]).replace("-", " ")))
                except (ValueError, KeyError, AttributeError):
                    pass
            if not a.get("e"):
                lab = _label(a.get("n"))
                a["e"] = ("art_" + lab) if lab else f"art_{i + 1}"
                if part.get("name"):
                    a["e"] = re.sub(r"[^0-9A-Za-z]+", "-", part["name"]).strip("-").lower() + "_" + a["e"]
            base, k = a["e"], 2
            while a["e"] in seen_art:
                a["e"] = f"{base}~{k}"
                k += 1
            seen_art.add(a["e"])
            _notes_of(a)
            seen = set()
            for j, c in enumerate(a.get("c", [])):
                c.setdefault("r", [])
                _notes_of(c)
                if not c.get("e") or c["e"] in seen:
                    c["e"] = (c["e"] + f"~{j + 1}") if c.get("e") else f"c{j + 1}"
                seen.add(c["e"])
    return law


def write_model(region: str, laws: list, also_shared: bool = True) -> str:
    """Write <region>.jsonl.gz, one act per line, in key order."""
    os.makedirs(MODEL, exist_ok=True)
    out = os.path.join(MODEL, f"{region}.jsonl.gz")
    laws = sorted((finalize(law_once(a)) for a in right_acts(laws)), key=lambda a: (a["kind"], a["date"] or "", _num_key(a["number"])))
    with gzip.open(out + ".part", "wt", encoding="utf-8") as f:
        for a in laws:
            f.write(put_right(json.dumps(a, ensure_ascii=False, separators=(",", ":"))) + "\n")
    os.replace(out + ".part", out)
    if also_shared and SHARE and os.path.isdir(SHARED):
        d = os.path.join(SHARED, "model")
        os.makedirs(d, exist_ok=True)
        with open(out, "rb") as fi, open(os.path.join(d, f"{region}.jsonl.gz"), "wb") as fo:
            fo.write(fi.read())
    return out


def provenance(region: str, info: dict, also_shared: bool = True) -> str:
    """Fold the request log into sources/<region>.json.

    `info` carries what the converter knows: site, licence as declared by the
    site, counts. The request log itself is summarised (number, bytes, first
    and last time) and listed in full, latest request per URL.
    """
    logp = os.path.join(RAW, region, "requests.jsonl")
    reqs = {}
    if os.path.exists(logp):
        with open(logp, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                key = (r["url"], json.dumps(r.get("post"), sort_keys=True))
                reqs[key] = r
    rows = sorted(reqs.values(), key=lambda r: r["retrieved"])
    out = dict(info)
    out["requests"] = {
        "count": len(rows),
        "bytes": sum(r["bytes"] for r in rows),
        "first": rows[0]["retrieved"] if rows else None,
        "last": rows[-1]["retrieved"] if rows else None,
        "user_agent": UA,
        "list": rows,
    }
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    p = os.path.join(MODEL, f"sources-{region}.json")
    os.makedirs(MODEL, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    if also_shared and SHARE and os.path.isdir(SHARED):
        d = os.path.join(SHARED, "sources")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, f"{region}.json"), "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    return p


ROMAN_MONTHS = {"gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4, "maggio": 5,
                "giugno": 6, "luglio": 7, "agosto": 8, "settembre": 9, "ottobre": 10,
                "novembre": 11, "dicembre": 12}


def it_date(day: str, month: str, year: str) -> str | None:
    """"4", "dicembre", "2015" -> "2015-12-04"."""
    m = ROMAN_MONTHS.get(month.lower().strip())
    if not m:
        return None
    try:
        return dt.date(int(year), m, int(day.replace("°", "").replace("º", ""))).isoformat()
    except ValueError:
        return None
