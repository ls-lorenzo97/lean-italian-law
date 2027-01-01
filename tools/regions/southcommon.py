"""Shared pieces for the regional fetchers of Basilicata, Calabria, Sicilia and Sardegna.

  Polite:   one request at a time per site, at least one second apart, a fixed
            User-Agent, retries with backoff on network errors and 5xx, never a
            retry on 403/401/429 (a block is noted, not worked around).
  Resumable: every downloaded file is kept under data/raw/regions/<regione>/;
            a file already there is not fetched again.
  Traced:   every request goes into the region's manifest (URL, date, bytes,
            SHA-256, HTTP status), written to sources/ in the shared folder ($REGIONI_OUT, by default data/raw/regioni).

The model rows follow the common regional format of docs/regions.md (the same shape as
tools/state/parse.py, plus status): see `law_record` and `article`.
"""
import datetime as dt
import gzip
import http.client
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from copies import law_once  # noqa: E402
from signs import put_right  # noqa: E402
from regions.region_keys import right_acts  # noqa: E402
from desig import label_of_num, parse_desig  # noqa: E402
import common  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
RAW = os.path.join(ROOT, "data", "raw", "regions")
SHARED = os.environ.get("REGIONI_OUT", os.path.join(ROOT, "data", "raw", "regioni"))  # the shared folder
UA = "lean-italian-law/0.3 (open-data research)"
PAUSE = 1.0


class Blocked(Exception):
    """The site refused us (403, 401, 429, CAPTCHA): note it and move on."""


class Fetcher:
    """Sequential, polite HTTP client with a manifest of every request."""

    def __init__(self, region: str, pause: float = PAUSE, timeout: int = 120):
        self.region = region
        self.pause = pause
        self.timeout = timeout
        self.last = 0.0
        self.raw = os.path.join(RAW, region)
        os.makedirs(self.raw, exist_ok=True)
        self.log_path = os.path.join(self.raw, "requests.jsonl")
        self.cookies = {}

    def _wait(self):
        gap = time.monotonic() - self.last
        if gap < self.pause:
            time.sleep(self.pause - gap)

    def request(self, url: str, data: bytes | None = None, headers: dict | None = None,
                tries: int = 5, ok404: bool = False):
        """Return (status, headers, body). 404 is returned when ok404, else raised."""
        h = {"User-Agent": UA, "Accept": "*/*"}
        if self.cookies:
            h["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        if headers:
            h.update(headers)
        delay = 5
        for attempt in range(tries):
            self._wait()
            req = urllib.request.Request(url, data=data, headers=h)
            t0 = dt.datetime.now(dt.timezone.utc)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    body = r.read()
                    status, rh = r.status, dict(r.headers)
                    self._cookies(r.headers)
            except urllib.error.HTTPError as e:
                body = e.read() if hasattr(e, "read") else b""
                status, rh = e.code, dict(e.headers or {})
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, http.client.HTTPException) as e:
                self.last = time.monotonic()
                self._log(url, t0, None, b"", note=f"{type(e).__name__}: {e}")
                if attempt + 1 == tries:
                    raise
                time.sleep(delay)
                delay *= 2
                continue
            self.last = time.monotonic()
            self._log(url, t0, status, body)
            if status in (401, 403, 429):
                raise Blocked(f"{url}: HTTP {status}")
            if status == 404 and ok404:
                return status, rh, body
            if status >= 500 and attempt + 1 < tries:
                time.sleep(delay)
                delay *= 2
                continue
            if status >= 400:
                raise urllib.error.HTTPError(url, status, f"HTTP {status}", rh, None)
            return status, rh, body
        raise RuntimeError(f"{url}: out of retries")

    def _cookies(self, headers):
        for v in headers.get_all("Set-Cookie") or []:
            kv = v.split(";", 1)[0]
            if "=" in kv:
                k, val = kv.split("=", 1)
                self.cookies[k.strip()] = val.strip()

    def _log(self, url, t0, status, body, note=None):
        rec = {"url": url, "date": t0.isoformat(timespec="seconds"), "status": status,
               "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest() if body else None}
        if note:
            rec["note"] = note
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def get_file(self, url: str, rel: str, ok404: bool = False, data: bytes | None = None,
                 headers: dict | None = None):
        """Download url into raw/<rel> unless it is already there. Returns the path,
        or None for a 404 when ok404 (a marker file remembers the miss)."""
        path = os.path.join(self.raw, rel)
        miss = path + ".404"
        if os.path.exists(path):
            return path
        if os.path.exists(miss):
            return None
        os.makedirs(os.path.dirname(path), exist_ok=True)
        status, _, body = self.request(url, data=data, headers=headers, ok404=ok404)
        if status == 404:
            open(miss, "w").close()
            return None
        tmp = path + ".part"
        with open(tmp, "wb") as f:
            f.write(body)
        os.replace(tmp, path)
        return path


def file_digest(path: str) -> dict:
    with open(path, "rb") as f:
        b = f.read()
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def write_sources(region: str, info: dict, name: str = "") -> str:
    """Write the provenance file sources/<region>.json (or <name>.json) in the shared folder.
    The request log (one line per HTTP request) is summarised and attached."""
    name = name or region
    raw = os.path.join(RAW, region)
    log = os.path.join(raw, "requests.jsonl")
    reqs = []
    if os.path.exists(log):
        with open(log, encoding="utf-8") as f:
            reqs = [json.loads(line) for line in f if line.strip()]
    ok = [r for r in reqs if r.get("status") and 200 <= r["status"] < 300]
    info = dict(info)
    info["requests"] = {
        "total": len(reqs), "ok": len(ok),
        "not_found": sum(1 for r in reqs if r.get("status") == 404),
        "errors": sum(1 for r in reqs if not r.get("status") or r["status"] >= 400 and r["status"] != 404),
        "bytes": sum(r["bytes"] for r in ok),
        "first": min((r["date"] for r in reqs), default=None),
        "last": max((r["date"] for r in reqs), default=None),
    }
    out = os.path.join(SHARED, "sources", f"{name}.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1, sort_keys=True)
    # the full per-request log travels next to it, gzipped
    with open(log, "rb") as src, gzip.open(os.path.join(SHARED, "sources", f"{name}.requests.jsonl.gz"), "wb") as dst:
        dst.write(src.read())
    return out


# ---------------------------------------------------------------------------
# model rows

ISSUER = {"basilicata": "regione.basilicata", "calabria": "regione.calabria",
          "sicilia": "regione.sicilia", "sardegna": "regione.sardegna"}


def law_key(region: str, date: str, number: str, kind: str = "legge.regionale") -> str:
    return f"{kind}.{region}:{date};{number}"


def law_record(region, *, date, number, title, source, parts, status, status_note="",
               pub="", version="", kind="legge.regionale", extra=None):
    rec = {
        "key": law_key(region, date, number, kind),
        "issuer": ISSUER[region],
        "kind": kind,
        "date": date,
        "number": str(number),
        "title": title,
        "pub": pub or "",
        "version": version or "",
        "status": status,
        "status_note": status_note or "",
        "source": source,
        "parts": parts,
    }
    if extra:
        rec.update(extra)
    return rec


def desig_of(label: str):
    """[num, rank, dot, slash] for an article label ("Art. 16 bis" -> [16, 2, 0, 0]), or None."""
    if re.search(r"\bunico\b", label or "", re.I):
        return [1, 0, 0, 0]  # as common.desig: "Articolo unico" is article 1
    lab = label_of_num(label or "")
    if lab is None:
        return None
    lab = re.sub(r"\s*\(.*$", "", lab).strip(" .")
    try:
        return list(parse_desig(lab))
    except ValueError:
        # "16 bis 1", "3bis" etc.: try a few normalisations before giving up
        m = re.match(r"^(\d+)\s*[-\s]?\s*([a-z]+)\b", lab, re.I)
        if m:
            try:
                return list(parse_desig(f"{m.group(1)} {m.group(2)}"))
            except ValueError:
                return None
        return None


def article(e, n, h, commi, x=False, notes=None):
    """One article of the common format. notes: the source's notes on the article
    (repeated notes are kept once); the commi get unique ids within the article."""
    a = {"e": e, "n": n, "d": desig_of(n), "h": h or "", "c": unique_ids(commi, e)}
    if x:
        a["x"] = True
    notes = [t for t in dict.fromkeys(notes or []) if t]
    if notes:
        a["notes"] = notes
    return a


def comma(n, e, t, refs=None, x=False, notes=None):
    c = {"n": n, "e": e, "t": t, "r": refs or []}
    if x:
        c["x"] = True
    if notes:
        c["notes"] = list(dict.fromkeys(notes))
    return c


def unique_ids(commi, art_id):
    """Each comma "e" is unique within its article: a missing id becomes
    <art>__com_<i>, a repeated one gets a suffix."""
    seen = set()
    for i, c in enumerate(commi, 1):
        e = c.get("e") or f"{art_id}__com_{i}"
        base, k = e, 1
        while e in seen:
            k += 1
            e = f"{base}_{k}"
        seen.add(e)
        c["e"] = e
    return commi


# a comma head: "1.", "2 bis.", "3-ter.", "4bis)", "1)"; and the opening of a point "a)"
LATIN = (r"bis|ter|quater|quinquies|sexies|septies|octies|novies|nonies|decies|undecies|duodecies|"
         r"terdecies|quaterdecies|quinquiesdecies|quindecies|sexiesdecies|septiesdecies|octiesdecies")
# (a repealed comma may come in square brackets: "[2. Testo.]"; the bracket stays with the text)
COMMA_HEAD = re.compile(rf"^\s*\[?\s*(\d{{1,3}}(?:\s*[-\s]?\s*(?:{LATIN}))?(?:\.\d+)?)\s*[.)]\s+", re.I)
REPEAL_ONLY = re.compile(
    r"^[\s(\[«\"“]*(?:comma\s+|articolo\s+|lettera\s+)?(?:(?:abrogat[oaie]|soppress[oaie]|"
    r"dichiarat[oa]\s+(?:costituzionalmente\s+)?illegittim[oa])\b[^\n]{0,300}|omissis[\s.;:)\]»\"”]*)$", re.I)


def bracketed(t: str) -> bool:
    """Repealed text kept between square brackets (Sardinia, Calabria): the whole text is."""
    return bool(re.fullmatch(r"\[[^\[\]]*\](?:\s*\[[^\[\]]*\])*\s*[.;]?", MARK_RE.sub("", t).strip()))


def is_repeal_text(t: str) -> bool:
    """The whole text is a repeal stub ("(abrogato)", "Abrogato.", "[Comma abrogato ...]")."""
    t = t.strip()
    return bool(t) and len(t) < 400 and bool(REPEAL_ONLY.match(t))


def comma_heads(paragraphs) -> dict:
    """The paragraphs of an article that start a comma: {index: the match of its number}. "1) ..."
    is a comma head only when the article starts with one; inside a comma it is a point."""
    heads = [COMMA_HEAD.match(p) for p in paragraphs]
    paren = [bool(m) and p[:m.end()].rstrip().endswith(")") for p, m in zip(paragraphs, heads)]
    points = next((not x for p, x in zip(paragraphs, paren) if p), False)
    numbers = [m and not (x and points) and (int(re.match(r"\d+", m.group(1)).group()), int(not m.group(1).strip().isdigit())) or None
               for m, x in zip(heads, paren)]
    own = common.own_numbers(numbers, paragraphs, marks_open)
    return {i: heads[i] for i in own}


def split_commi(paragraphs, art_id):
    """Group the paragraphs of an article into commi. A paragraph that opens with a
    comma number starts a new comma; letters, numbered points and continuation
    lines join the comma before. Text before any numbered comma is a comma with
    an empty number (as for an "Articolo unico" written in one block)."""
    paragraphs = [p.strip() for p in paragraphs if p and p.strip()]
    if not any(COMMA_HEAD.match(p) for p in paragraphs):
        return unnumbered_commi(paragraphs, art_id)
    out, heads = [], comma_heads(paragraphs)
    for i, p in enumerate(paragraphs):
        m = heads.get(i)
        if m:
            num = re.sub(r"\s+", " ", m.group(1)).strip()
            sep = p[m.end(1):m.end()].strip()
            text = ("[" if p.lstrip().startswith("[") else "") + p[m.end():].strip()
            out.append({"n": f"{num}{sep}", "e": f"{art_id}__com_{len(out) + 1}", "t": text, "r": []})
        elif out:
            out[-1]["t"] += "\n" + p
        else:
            out.append({"n": "", "e": f"{art_id}__com_1", "t": p, "r": []})
    for c in out:
        if is_repeal_text(c["t"]) or bracketed(c["t"]):
            c["x"] = True
    return out


MARK_RE = re.compile("\ue000(\\w+)\ue001")


def pull_marks(text):
    """A note mark kept in the text as \\ue000N\\ue001: (text without marks, [N, ...])."""
    return MARK_RE.sub("", text), MARK_RE.findall(text)


def notes_from_marks(commi, notes, pull=pull_marks):
    """Move the note marks of each comma out of its text and into its "notes"."""
    for c in commi:
        t, ms = pull(c["t"])
        c["t"] = clean_space(t)
        got = [notes[m] for m in ms if m in notes]
        if got:
            c["notes"] = list(dict.fromkeys(c.get("notes", []) + got))
        if is_repeal_text(c["t"]) or bracketed(c["t"]):
            c["x"] = True
    return commi


# a heading of the structure between articles: "TITOLO II", "Capo I - Disposizioni generali",
# "CAPO III bis (abrogato)"; not a line of running text that starts with "Titolo II della legge"
STRUCT_HEAD = re.compile(
    rf"^\s*\[?\s*(TITOLO|CAPO|SEZIONE|PARTE|LIBRO|Titolo|Capo|Sezione|Parte|Libro)\s+"
    rf"(?:[IVXLCDM]+|\d+|(?i:unico))(?:\s*[-\s]?\s*(?i:{LATIN}))?\b\.?")
REPEALED = re.compile(r"\b(?:abrogat[oaie]|soppress[oaie])\b", re.I)
DIVISION_REPEALED = re.compile(r"^\W*(?:il\s+|la\s+)?(?:titolo|capo|sezione|parte|libro)\b[^.;]{0,80}?\b(?:abrogat|soppress)", re.I)


def struct_head(line: str) -> bool:
    m = STRUCT_HEAD.match(line)
    if not m:
        return False
    rest = line[m.end():].strip()
    return not rest or rest[0] in "-–—([:" or (m.group(1).isupper() and rest.isupper())


LEVEL = {"PARTE": 0, "LIBRO": 0, "TITOLO": 1, "CAPO": 2, "SEZIONE": 3}


def gone_entries(blocks, articles, notes=None, pull=pull_marks):
    """Divisions (Titolo, Capo ...) that the source says were repealed in full. blocks
    are {"after": index of the article before (-1: none), "lines": [...]}, the first
    line being the heading. A repealed division that still prints its articles marks
    them repealed, with the note; one with no articles left becomes a part["gone"]
    row [article before, article after, note]."""
    out = []
    for k, b in enumerate(blocks):
        text, ms = pull("\n".join(b["lines"]))
        text = clean_space(text)
        got = [notes[m] for m in ms if notes and m in notes]
        rep = [t for t in got if DIVISION_REPEALED.match(t)]
        if not rep and not (len(text) < 600 and (re.search(r"[(\[]\s*(?:abrogat|soppress)", text, re.I)
                                                  or re.fullmatch(r"\[[^\[\]]*\]\.?", text))):
            continue
        note = rep[0] if rep else text
        m = STRUCT_HEAD.match(pull(b["lines"][0])[0]) if b["lines"] else None
        level = LEVEL.get(m.group(1).upper(), 1) if m else 1
        # its articles: up to the next heading of the same or a higher level
        end = len(articles) - 1
        for nb in blocks[k + 1:]:
            m2 = STRUCT_HEAD.match(pull(nb["lines"][0])[0]) if nb["lines"] else None
            if (LEVEL.get(m2.group(1).upper(), 1) if m2 else 1) <= level:
                end = nb["after"]
                break
        own = articles[b["after"] + 1:end + 1]
        if own:
            for a in own:
                a["x"] = True
                if note not in a.get("notes", []):
                    a["notes"] = a.get("notes", []) + [note]
            continue
        i = b["after"]
        nxt = articles[i + 1] if i + 1 < len(articles) else None
        out.append([articles[i]["n"] if i >= 0 else "", nxt["n"] if nxt else "", note])
    return out


class Layout:
    """Sorts the lines (or paragraphs) of a law into its header, its articles and the
    structure headings between articles (Titolo, Capo ...), which must not end up in
    the text of the comma before them."""

    def __init__(self):
        self.head, self.arts, self.blocks, self.block = [], [], [], None

    def article(self, a: dict, key: str = "p") -> dict:
        a.setdefault(key, [])
        self.arts.append(a)
        self.block = None
        return a

    def line(self, item, plain: str, key: str = "p") -> None:
        if not self.arts:
            self.head.append(item)
            return
        cur = self.arts[-1]
        if struct_head(plain) and not quote_open(" ".join(str(x) for x in cur[key])):
            self.block = {"after": len(self.arts) - 1, "lines": [item]}
            self.blocks.append(self.block)
        elif self.block is not None:
            self.block["lines"].append(item)
        else:
            cur[key].append(item)


    def own(self, key: str = "p", plain=str) -> None:
        """Gives back to their article the lines that a converter took for the heading of another one, with what follows them:
        - the line of a PDF or of an old page that breaks before a citation ("nei casi previsti dall'" / "art. 26, e negli ...");
        - the row of a table, and the heading of an article, that name an article of another law ("Art. 3, commi 12 - 8.158.000,00");
        - the articles that a comma writes into another law ("L'articolo 14 della legge ... è sostituito dal seguente:" / "Art. 14").
        They stand between an article and the one that comes after it in the law. Where the page has lost the marks of the
        quotation, « and » are put in their place, so that the commi of the quoted article are not taken for the law's own.
        A heading printed twice, the first time with nothing under it, is one, and a table of contents is no article. Every
        article needs the line it was read from, in "line"."""
        self._contents(key, plain)
        nums, at, i, arts = [desig_of(a["n"]) for a in self.arts], [], 0, []
        while i < len(self.arts):
            art, end = self.arts[i], i + 1
            while (stop := self._run(nums, i, end, key, plain)) > end:
                run, inside = [], [b for b in self.blocks if end <= b["after"] < stop - 1 or b["after"] == end - 1]
                for k in range(end, stop):
                    run += [line for b in inside if b["after"] == k - 1 for line in b["lines"]]
                    run += [self.arts[k]["line"], *self.arts[k][key]]
                _take(art, run, key, plain)
                self.blocks = [b for b in self.blocks if b not in inside]
                end = stop
            again = end < len(nums) and nums[i] and nums[i] == nums[end] and not art[key] and not art["h"]
            at += [len(arts)] * (end - i)
            if not again:
                arts.append(art)
            i = end
        for b in self.blocks:
            if b["after"] >= 0:
                b["after"] = at[b["after"]]
        self.arts[:] = arts

    def _contents(self, key: str, plain) -> None:
        """Leaves out the table of contents before article 1: a list of headings, most of them with nothing under them."""
        first = next((k for k, a in enumerate(self.arts) if k and desig_of(a["n"]) == [1, 0, 0, 0]), 0)
        under = [[t for t in map(plain, a[key]) if not re.match(r"[\W_]*(?:$|art(?:icolo|\.)\s*\d)", t, re.I)] for a in self.arts[:first]]
        if not first or under[0] or any(COMMA_HEAD.match(t) for texts in under for t in texts) or 2 * sum(not texts for texts in under) < first:
            return
        self.blocks = [b for b in self.blocks if b["after"] >= first]
        for b in self.blocks:
            b["after"] -= first
        del self.arts[:first]

    def _run(self, nums: list, i: int, s: int, key: str, plain) -> int:
        """Where the articles from s that belong to the article i end: the index of the next article of the law, s when s is one."""
        if s >= len(nums) or not nums[i] or not nums[s]:
            return s
        text, line = "\n".join(plain(x) for x in self.arts[i][key]), plain(self.arts[s]["line"])
        cited = ROW.match(line) or CITED_LINE.match(line) and not SENTENCE_END.search(text) or not follows(nums[i], nums[s]) and CELLS.search(text[-250:])
        writes = WRITES_ARTICLE.search(text[-400:].replace("\n", " ")) or quote_open(text) and WRITTEN_ARTICLE.search(text)
        if not writes and not follows(nums[i], nums[s]):  # "Art. 18 ter", after the 18 bis that the article writes into another law
            *_, written = [None, *QUOTED_HEAD.finditer(text)]
            number = desig_of(written[1]) if written and re.search(WRITES, text[:written.start(1)], re.I) else None
            writes = number and follows(number, nums[s])
        if not cited and not writes:
            return s
        last = len(nums) if not follows(nums[i], nums[s]) else s + 7  # the same number twice: a few articles, not the law up to its annex
        for k in range(s + 1, min(last, len(nums))):
            if nums[k] and follows(nums[i], nums[k]):
                goes_on = k + 1 < len(nums) and nums[k + 1] and follows(nums[k], nums[k + 1])
                if not goes_on and follows(nums[i], nums[s]) and any(n and follows(nums[s], n) for n in nums[s + 1:k]):
                    return s  # 2, 3, 4 and a quoted 3: the law's is the first
                return k if writes else s + 1
        if follows(nums[i], nums[s]):
            return s
        k = s + 1  # the next article of the law is lost, or the law has ended
        while writes and k < len(nums) and nums[k] and nums[k][0] <= nums[i][0]:
            k += 1
        return k


# a line that goes on with a citation: "art. 26, e negli altri casi", "art. 4 della legge 8 agosto 1985"; not "art. 2", the heading of an old act
CITED_LINE = re.compile(r"\s*(?-i:art)(?:icolo|\.)\s*\d+", re.I)
ROW = re.compile(r"\s*art(?:icolo|\.)\s*\d+(?:[\s-]*(?:%s))?(?:[\s,;:.–-]*(?:comm[ai]\b|lett(?:era|\.)|lire\b|euro\b|L\.\s*\d|«\s|"
                 r"del(?:la|l['’])?\s*(?:legge|decreto|l\.|d\.))|[^:]{0,20}:\s*anno\s+\d|[\s.]+\d[\d.]*(?:\s+(?:\d[\d.]*|-+))+\s*$|"
                 r".*\b\d{1,3}(?:\.\d{3})+(?:,\d+)?(?:(?:\s*milioni)?[\W\d]*$|(?:\s+\d{1,3}(?:\.\d{3})*,\d\d)+))" % LATIN, re.I)
CELLS = re.compile(r"\bL\.?\s?R\.?(?:\s+\d[\d.,/]*){4}")  # a table of the budget: "L.R. 5 1 1 3 2 37771 CONTRIBUTI AD ENTI MORALI"
SENTENCE_END = re.compile(r"[.;:»”\"]\s*$")
# the end of a comma that writes articles into another law: "è sostituito dal seguente:", "è inserito il seguente articolo 24 bis:"
WRITES = r"\b(?:sostitui|aggiun|inseri|introdo|premess|modifica|riformula|integra)\w*\b"
WRITES_ARTICLE = re.compile(rf"{WRITES}[^.]{{0,200}}"
                            rf"(?::|\bseguent[ei](?:\s+articol[oi])?(?:\s+\d+(?:\W*{LATIN})?)?)[\s«“\"]*$", re.I)


# the first article of a quotation, after its mark: "sono aggiunti i seguenti:" / "«Art. 7 bis"
WRITTEN_ARTICLE = re.compile(r":\s*\n\s*[«“\"]\s*art(?:icolo|\.)\s*\d", re.I)

# the head of each article that stands in the text of a comma: on a line of its own, or after the colon or the mark that opens it
QUOTED_HEAD = re.compile(rf"(?:^|\n|:|[«“\"]|(?<!\w)')\s*(art(?:icolo|\.)\s*\d+(?:\W*{LATIN})?)", re.I)


def follows(a: list, b: list) -> bool:
    """Whether article b can come right after article a: 5 after 4, 4 bis after 4, 4 ter after 4 bis, 5 after 4 quater."""
    return b[0] == a[0] + 1 and b[1] <= 1 or b[0] == a[0] and b[1:] > a[1:]


def _take(art: dict, run: list, key: str, plain) -> None:
    """Adds to an article the lines that follow it, with the marks of the quotation where it writes them into another law and they have none."""
    own, texts = art[key], [plain(x) for x in run]
    if not WRITES_ARTICLE.search(" ".join(plain(x) for x in own[-3:]).strip()) or quote_open("\n".join(plain(x) for x in own)) \
            or any(re.match(r"\s*(?:[«“\"]|<<)", t) for t in texts[:4]):
        own += run
        return
    last = [COMMA_HEAD.match(plain(x)) for x in own]
    last = next((int(re.match(r"\d+", m[1])[0]) for m in reversed(last) if m), 0)
    end, inner, closing, marks = len(run), 0, None, (0, 0, 0)
    for k, t in enumerate(texts):
        m = COMMA_HEAD.match(t)
        n = int(re.match(r"\d+", m[1])[0]) if m else None
        if n == last + 1 and (n != inner + 1 or LOST_MARK.search(texts[k - 1])) and last:
            end = k
            break
        inner = n if n is not None else 0 if CITED_HEAD.match(t) else inner
        marks = tuple(x + y for x, y in zip(marks, common.quote_marks(t)))
        closed = CLOSES.search(t)
        if closed and (marks[2] % 2 if closed[1] == '"' else marks["”»".index(closed[1])] < 0):  # the page has only the mark that closes
            end, closing = k + 1, closed[1]
            break
    quoted = [{"”": "“", '"': '"'}.get(closing, "«") + run[0], *run[1:end]]
    if not closing:
        text = "\n".join(quoted)  # the bracket of an article struck out as a whole stays outside
        struck = text.count("]") > text.count("[") and re.search(r"\s*\][\]\s]*$", quoted[-1])
        cut = struck.start() if struck else len(quoted[-1])
        quoted[-1] = quoted[-1][:cut] + "»" + quoted[-1][cut:]
    own += quoted + run[end:]


CLOSES = re.compile(r"([”»\"])[\s.;,]*$")
LOST_MARK = re.compile(r"[.;]\s*['’]?\s*\.\s*$")  # "de minimis dalla disciplina comunitaria. .": the mark between the two stops is lost
CITED_HEAD = re.compile(r"\s*art(?:icolo|\.)\s*\d+", re.I)


POINT = re.compile(r"^(?:[a-z]{1,2}(?:\.\d+)?\)|\d{1,2}\)|[-–•]\s|[a-z]\.\s)", re.I)


def unnumbered_commi(paragraphs, art_id):
    """Older laws do not number their commi: each paragraph is one, except points
    ("a)", "1)", dashes) and text inside an open quotation, which join the one before."""
    out = []
    for p in paragraphs:
        # the text an amending comma quotes ("... è aggiunto il seguente comma: «...»") belongs to it
        quoted = bool(out) and out[-1]["t"].rstrip().endswith(":") and p.lstrip()[:1] != "" and p.lstrip()[:1] in "«“\"<"
        if out and (POINT.match(p) or quote_open(out[-1]["t"]) or quoted):
            out[-1]["t"] += "\n" + p
        else:
            out.append({"n": "", "e": f"{art_id}__com_{len(out) + 1}", "t": p, "r": []})
    for c in out:
        if is_repeal_text(c["t"]) or bracketed(c["t"]):
            c["x"] = True
    return out


def marks_open(curly: int, angle: int, straight: int) -> bool:
    return curly > 0 or angle > 0 or straight % 2 == 1


def quote_open(t: str) -> bool:
    """The text opens a quotation it does not close (“...”, «...», "...")."""
    return marks_open(*common.quote_marks(t))


def clean_space(s: str) -> str:
    s = unicodedata.normalize("NFC", s.replace("\xa0", " ").replace("​", ""))
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", s)
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    return s.strip()


MONTHS = {m: i + 1 for i, m in enumerate(
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}


# the Gazzetta Ufficiale, 3a Serie Speciale (from 1988), as a third witness when the list of a
# source and the text of a law disagree on its date: sources/gu-regioni-index.json
# (tools/regions/gu_regioni.py index); "LEGGE REGIONALE 12 marzo 1990, n. 4"
GU_NAMES = {"basilicata": ["REGIONE BASILICATA"], "calabria": ["REGIONE CALABRIA"],
            "sardegna": ["REGIONE SARDEGNA"], "sicilia": ["REGIONE SICILIA", "REGIONE SICILIANA"]}
GU_HEAD = re.compile(r"^(.*?)\s+(\d{1,2})\s*[°º]?\s+([a-z]+)\s+(\d{4})\s*,?\s*n\.\s*(\S+)", re.I)
GU_LAW = {"LEGGE", "LEGGE REGIONALE", "LEGGE STATUTARIA", "LEGGE STATUTARIA REGIONALE"}
_GU = {}


def gu_law_dates(region: str) -> dict:
    """(year, number) -> set of dates the GU gives for the laws of a region; {} without the index."""
    if region in _GU:
        return _GU[region]
    out = {}
    path = os.path.join(SHARED, "sources", "gu-regioni-index.json")
    if os.path.exists(path):
        for a in json.load(open(path, encoding="utf-8"))["acts"]:
            if a["emettitore"] not in GU_NAMES.get(region, []):
                continue
            m = GU_HEAD.match(a["head"])
            if not m or " ".join(m.group(1).upper().split()) not in GU_LAW:
                continue
            d = it_date(f"{m.group(2)} {m.group(3)} {m.group(4)}")
            if d:
                out.setdefault((d[:4], m.group(5).rstrip(".,;")), set()).add(d)
    _GU[region] = out
    return out


def pick_date(region: str, number: str, list_date: str, text_date: str):
    """The date of a law when the list and the text disagree: the one the GU also gives,
    else the text's. Returns (date, why)."""
    gu = gu_law_dates(region).get((list_date[:4], str(number)), set())
    if list_date in gu and text_date not in gu:
        return list_date, f"list date {list_date}, text date {text_date}: list kept (the Gazzetta Ufficiale agrees)"
    if text_date in gu:
        return text_date, f"list date {list_date}, text date {text_date}: text kept (the Gazzetta Ufficiale agrees)"
    return text_date, f"list date {list_date}, text date {text_date}: text kept"


def it_date(text: str):
    """'16 aprile 2002' or '1° aprile 2026' -> '2002-04-16', else None."""
    m = re.search(r"(\d{1,2})\s*[°º]?\s+(" + "|".join(MONTHS) + r")\s+(\d{4})", text, re.I)
    if not m:
        return None
    return f"{int(m.group(3)):04d}-{MONTHS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"


def write_model(region: str, records: list) -> str:
    out = os.path.join(SHARED, "model", f"{region}.jsonl.gz")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + ".part"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        for r in sorted(right_acts(records), key=lambda r: (r["date"], _numkey(r["number"]))):
            f.write(put_right(json.dumps(law_once(r), ensure_ascii=False, separators=(",", ":"))) + "\n")
    os.replace(tmp, out)
    return out


def _numkey(n):
    m = re.match(r"(\d+)", str(n))
    return (int(m.group(1)) if m else 0, str(n))


def summary(records: list) -> dict:
    """Counts for the report."""
    years = [r["date"][:4] for r in records if r.get("date")]
    arts = sum(len(p["articles"]) for r in records for p in r["parts"])
    return {
        "laws": len(records),
        "live": sum(1 for r in records if r["status"] == "live"),
        "repealed": sum(1 for r in records if r["status"] == "repealed"),
        "status_unknown": sum(1 for r in records if r["status"] not in ("live", "repealed")),
        "first_year": min(years, default=None), "last_year": max(years, default=None),
        "articles": arts,
        "articles_repealed": sum(1 for r in records for p in r["parts"] for a in p["articles"] if a.get("x")),
        "articles_no_desig": sum(1 for r in records for p in r["parts"] for a in p["articles"] if a.get("d") is None),
        "commi": sum(len(a["c"]) for r in records for p in r["parts"] for a in p["articles"]),
        "laws_without_articles": sum(1 for r in records if not any(p["articles"] for p in r["parts"])),
    }
