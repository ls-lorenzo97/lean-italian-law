"""Shared helpers for the North-West regional fetchers (Liguria, Piemonte,
Lombardia, Veneto, Valle d'Aosta): a polite HTTP client that keeps every
answer on disk, a provenance log, and the writer of the common format.

Rules kept by the client (see the common format in docs/regions.md):
  - one request at a time per host, at least PAUSE seconds apart;
  - the User-Agent names the project;
  - TLS is always verified (the default SSL context);
  - a block (401, 403, 429, a "Request Rejected" page, a reset connection)
    is never retried with other headers: it raises Blocked, which the
    fetchers write into the provenance file and move past;
  - every answer is saved under data/raw/regions/<regione>/ and a second run
    reads it from there, so a stopped download resumes where it stopped.
"""
import datetime as dt
import gzip
import hashlib
import http.client
import http.cookiejar
import json
import os
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
from copies import law_once  # noqa: E402
from signs import put_right  # noqa: E402
from regions.region_keys import right_acts  # noqa: E402

UA = "lean-italian-law/0.3 (open-data research)"
PAUSE = 1.0
RAW = os.path.join(ROOT, "data", "raw", "regions")
MODEL = os.path.join(ROOT, "data", "model", "regions")
SHARED = os.environ.get("REGIONI_OUT", os.path.join(ROOT, "data", "raw", "regioni"))  # the shared folder


class Blocked(Exception):
    """The site refused us (status, WAF page or reset). Not retried."""


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def safe_name(s: str) -> str:
    """A file name for a URN or URL tail ("urn:nir:...;31" -> "urn_nir_..._31")."""
    return re.sub(r"[^A-Za-z0-9.@-]+", "_", s).strip("_")[:180]


_REJECT = re.compile(rb"<title>\s*(Request Rejected|Access Denied|Attention Required)", re.I)


class Client:
    """Polite GET/POST with cookies, on-disk cache and a JSON-lines log."""

    def __init__(self, region: str, pause: float = PAUSE, timeout: int = 120):
        self.region = region
        self.dir = os.path.join(RAW, region)
        os.makedirs(self.dir, exist_ok=True)
        self.pause = pause
        self.timeout = timeout
        self.last = {}
        self.jar = http.cookiejar.CookieJar()
        ctx = ssl.create_default_context()  # verifies certificates and host names
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar),
            urllib.request.HTTPSHandler(context=ctx))
        self.log_path = os.path.join(self.dir, "requests.jsonl")
        self.requests = 0

    def path(self, rel: str) -> str:
        return os.path.join(self.dir, rel)

    def _wait(self, host: str):
        t = self.last.get(host)
        if t is not None:
            d = time.monotonic() - t
            if d < self.pause:
                time.sleep(self.pause - d)

    def _log(self, entry: dict):
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def fetch(self, url: str, rel: str | None = None, data: dict | None = None,
              headers: dict | None = None, attempts: int = 4, refresh: bool = False) -> bytes:
        """The body at url; cached at rel (relative to the region's raw dir)."""
        if rel and not refresh and os.path.exists(self.path(rel)):
            with open(self.path(rel), "rb") as f:
                return f.read()
        host = urllib.parse.urlsplit(url).hostname
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        h = {"User-Agent": UA}
        h.update(headers or {})
        err = None
        for i in range(attempts):
            self._wait(host)
            req = urllib.request.Request(url, data=body, headers=h,
                                         method="POST" if body is not None else "GET")
            status = None
            try:
                with self.opener.open(req, timeout=self.timeout) as r:
                    status = r.status
                    b = r.read()
                    ctype = r.headers.get("Content-Type", "")
                    disp = r.headers.get("Content-Disposition", "")
            except urllib.error.HTTPError as e:
                self.last[host] = time.monotonic()
                self.requests += 1
                status = e.code
                self._log({"url": url, "post": data, "status": e.code, "at": now()})
                if e.code in (401, 403, 407, 429):
                    raise Blocked(f"{e.code} {url}") from e
                if e.code == 404:
                    raise
                err = e
                time.sleep(5 * (i + 1))
                continue
            except (urllib.error.URLError, http.client.HTTPException, ConnectionError,
                    socket.timeout, TimeoutError) as e:
                self.last[host] = time.monotonic()
                self.requests += 1
                self._log({"url": url, "post": data, "error": repr(e)[:200], "at": now()})
                err = e
                reason = getattr(e, "reason", e)
                if isinstance(reason, ConnectionResetError) and i >= 1:
                    raise Blocked(f"connection reset {url}") from e
                time.sleep(5 * (i + 1))
                continue
            self.last[host] = time.monotonic()
            self.requests += 1
            if _REJECT.search(b[:400]):
                self._log({"url": url, "post": data, "status": status, "rejected": True, "at": now()})
                raise Blocked(f"rejected page {url}")
            entry = {"url": url, "status": status, "at": now(), "bytes": len(b),
                     "sha256": sha256(b), "type": ctype}
            if data is not None:
                entry["post"] = data
            if disp:
                entry["disposition"] = disp
            if rel:
                entry["file"] = rel
                p = self.path(rel)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                tmp = p + ".part"
                with open(tmp, "wb") as f:
                    f.write(b)
                os.replace(tmp, p)
            self._log(entry)
            return b
        raise err


def read_log(region: str) -> dict:
    """The last successful log entry for each saved file."""
    out = {}
    p = os.path.join(RAW, region, "requests.jsonl")
    if not os.path.exists(p):
        return out
    with open(p, encoding="utf-8") as f:
        for line in f:
            e = json.loads(line)
            if e.get("file") and e.get("sha256"):
                out[e["file"]] = e
    return out


def write_model(region: str, acts: list, out_dir: str | None = None) -> str:
    """Write <region>.jsonl.gz (one act per line, sorted by key)."""
    out_dir = out_dir or MODEL
    os.makedirs(out_dir, exist_ok=True)
    p = os.path.join(out_dir, f"{region}.jsonl.gz")
    acts = sorted(right_acts(acts), key=lambda a: (a["kind"], a["date"] or "", _numkey(a["number"])))
    with gzip.open(p + ".part", "wt", encoding="utf-8") as f:
        for a in acts:
            f.write(put_right(json.dumps(law_once(a), ensure_ascii=False, separators=(",", ":"))) + "\n")
    os.replace(p + ".part", p)
    return p


def _numkey(n):
    m = re.match(r"(\d+)", str(n or ""))
    return (int(m.group(1)) if m else 0, str(n))


def write_json(path: str, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(path + ".part", path)


def act_key(kind: str, region: str, date: str, number) -> str:
    """"legge.regionale.liguria:2017-12-28;31" from kind "legge.regionale"."""
    return f"{kind}.{region}:{date};{number}"


def unique_ids(art: dict) -> None:
    """Each comma's "e" unique within its article: the sources repeat ids ("cla") or leave
    them out; such a comma gets "<article id>-c<position>"."""
    seen = set()
    for i, c in enumerate(art["c"]):
        if not c.get("e") or c["e"] == "cla" or c["e"] in seen:
            c["e"] = f"{art.get('e') or 'art'}-c{i + 1}"
        seen.add(c["e"])


def unique_article_ids(parts: list) -> None:
    """Each article's "e" unique within the act. The sources sometimes leave the
    id out or repeat it (Liguria: two articles with id "art3"); such an article
    gets an id from its printed number ("art4", "art4-2" for 4 bis) or, when the
    number is unreadable too, from its position ("art-pos5")."""
    seen, k = set(), 0
    for part in parts:
        for a in part.get("articles", []):
            k += 1
            if a.get("e") and a["e"] not in seen:
                seen.add(a["e"])
                continue
            d = a.get("d")
            cand = (f"art{d[0]}" + (f"-{d[1]}" if d[1] else "") + (f".{d[2]}" if d[2] else "")) if d else ""
            if not cand or cand in seen:
                cand = f"art-pos{k}"
            a["e"] = cand
            seen.add(cand)


def gone_runs(seq: list) -> list:
    """seq: ("art", desig) and ("gone", note) in document order -> part["gone"]:
    [[number of the article before, number of the article after, note]]."""
    out = []
    for i, (kind, v) in enumerate(seq):
        if kind != "gone":
            continue
        before = next((d for k, d in reversed(seq[:i]) if k == "art" and d), None)
        after = next((d for k, d in seq[i + 1:] if k == "art" and d), None)
        out.append([before[0] if before else 0, after[0] if after else None, v])
    return out


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip()


# ------------------------------------------------------------ text helpers

def norm(text: str, refs: list):
    """Collapse runs of spaces (keeping line breaks) and shift ref spans
    (the same rule as tools/state/parse.py)."""
    out = []
    mapping = [0] * (len(text) + 1)
    prev_space = False
    for i, ch in enumerate(text):
        mapping[i] = len(out)
        if ch in " \t\r\xa0":
            if prev_space:
                continue
            out.append(" ")
            prev_space = True
        elif ch == "\n":
            if out and out[-1] == " ":
                out.pop()
                mapping[i] = len(out)
            if out and out[-1] == "\n":
                continue  # no empty lines
            out.append("\n")
            prev_space = True
        else:
            out.append(ch)
            prev_space = False
    mapping[len(text)] = len(out)
    s = "".join(out)
    s2 = s.strip()
    lead = len(s) - len(s.lstrip())
    n = len(s2)
    rs = [[min(n, max(0, mapping[a] - lead)), min(n, max(0, mapping[b] - lead)), h] for a, b, h in refs]
    return s2, [r for r in rs if r[1] > r[0]]


def desig_of(num: str):
    """[num, latin rank, 0, 0] from "Art. 16 bis" or None ("Articolo unico")."""
    from desig import label_of_num, parse_desig
    if re.match(r"^\s*Art(?:icolo|\.)?\s*unico\b", num or "", re.I):
        return [1, 0, 0, 0]  # as the other regional converters read it
    if num:
        # typing slips in the sources: "Art .18", "Art..49.", "Art, 29 bis", "At. 13."
        num = re.sub(r"^\s*Ar?t(icolo)?\s*[.,]+\s*", lambda m: "Articolo " if m.group(1) else "Art. ", num, flags=re.I)
        num = re.sub(r"(\d+)\.\s+(\d+)\.?\s*$", r"\1.\2", num)  # "Art. 11. 2." = article 11.2
    label = label_of_num(num) if num else None
    if not label:
        return None
    try:
        return list(parse_desig(label))
    except ValueError:
        return None


# A comma or article whose whole text says it is gone.
STUB = re.compile(r"^\W*(?:\(?\s*omissis\s*\)?|(?:articolo|comma|lettera|capo|titolo)?\s*"
                  r"(?:abrogat[oaie]|soppress[oaie])(?:\s+(?:dal|dall'|dall’|con|ai sensi|a decorrere)[^\n]{0,300})?)\W*$",
                  re.I)


def is_stub(t: str) -> bool:
    return bool(t) and len(t) < 400 and bool(STUB.match(t))


# ------------------------------------------------------- a small HTML tree

from html.parser import HTMLParser  # noqa: E402

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr"}


class Node:
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag, attrs=None, parent=None):
        self.tag, self.attrs, self.children, self.parent = tag, dict(attrs or {}), [], parent

    def cls(self) -> set:
        return set((self.attrs.get("class") or "").split())

    def has(self, c: str) -> bool:
        return c in self.cls()

    def elems(self):
        return [c for c in self.children if isinstance(c, Node)]

    def iter(self):
        yield self
        for c in self.children:
            if isinstance(c, Node):
                yield from c.iter()

    def find(self, pred):
        return next((n for n in self.iter() if pred(n)), None)

    def text(self) -> str:
        return "".join(c if isinstance(c, str) else c.text() for c in self.children)


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root")
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.cur)
        self.cur.children.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not None and n.tag != tag:
            n = n.parent
        if n is not None and n.parent is not None:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def parse_html(s: str) -> Node:
    b = _Builder()
    b.feed(s)
    b.close()
    return b.root
