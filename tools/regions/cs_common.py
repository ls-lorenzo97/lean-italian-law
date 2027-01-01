"""Shared pieces for the Centre-South regional converters (Lazio, Abruzzo, Molise, Campania, Puglia).

Fetching: one request at a time per site, a pause of at least one second, the project's
User-Agent, resume from the files already on disk. A refusal (403, a WAF block page, a CAPTCHA,
a login) is recorded and never worked around; TLS is always verified.

Converting: the banche dati of these regions publish each law as an HTML page. The helpers below
turn a page's text into the common regional model (docs/regions.md; the same shape as
tools/state/parse.py): articles with designation, heading and commi, references as the source
marks them, repeal stubs flagged.
"""
import copy
import datetime as dt
import gzip
import hashlib
import http.client
import http.cookiejar
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from copies import law_once  # noqa: E402
from signs import put_right  # noqa: E402
from regions.region_keys import right_acts  # noqa: E402
from desig import LATIN, comma_place, label_of_num, next_comma, parse_desig  # noqa: E402

sys.path.insert(0, HERE)
from common import Node, tree  # noqa: E402  (the shared reference helpers)
import common  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
RAW = os.path.join(ROOT, "data", "raw", "regions")
UA = "lean-italian-law/0.3 (open-data research)"
PAUSE = 1.0
SHARED = os.environ.get("REGIONI_OUT", os.path.join(ROOT, "data", "raw", "regioni"))  # the shared folder


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


class Blocked(Exception):
    """The site refused us (403, WAF page, CAPTCHA, login). Not to be worked around."""


class Resp:
    """What a request returned: status, body, headers, final url."""

    def __init__(self, status: int, content: bytes, headers, url: str):
        self.status_code, self.content, self.headers, self.url = status, content, headers, url

    @property
    def text(self) -> str:
        cs = self.headers.get_content_charset() if self.headers is not None else None
        return self.content.decode(cs or "utf-8", "replace")

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise urllib.error.HTTPError(self.url, self.status_code, f"HTTP {self.status_code}", self.headers, None)


class Http:
    """A polite client for one site: one request at a time, PAUSE seconds apart, every
    request logged (url, time, status, bytes, sha256) to <raw>/fetch-log.jsonl. Standard library
    only; TLS is verified against the system bundle (or cafile, which only adds certificates)."""

    def __init__(self, region: str, cafile: str = None, pause: float = PAUSE, block_markers=()):
        ctx = ssl.create_default_context()
        if cafile:
            ctx.load_verify_locations(cafile=cafile)
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx),
                                                  urllib.request.HTTPCookieProcessor(self.jar))
        self.pause = pause
        self.last = 0.0
        self.dir = os.path.join(RAW, region)
        os.makedirs(self.dir, exist_ok=True)
        self.log = open(os.path.join(self.dir, "fetch-log.jsonl"), "a")
        self.block_markers = block_markers

    def _wait(self):
        d = time.time() - self.last
        if d < self.pause:
            time.sleep(self.pause - d)

    def _once(self, method: str, url: str, data=None) -> Resp:
        body = urllib.parse.urlencode(data).encode() if isinstance(data, dict) else data
        req = urllib.request.Request(url, data=body, method=method, headers={"User-Agent": UA})
        try:
            with self.opener.open(req, timeout=120) as f:
                return Resp(f.status, f.read(), f.headers, f.geturl())
        except urllib.error.HTTPError as e:
            return Resp(e.code, e.read() or b"", e.headers, url)

    def request(self, method: str, url: str, attempts: int = 5, data=None) -> Resp:
        for i in range(attempts):
            self._wait()
            try:
                r = self._once(method, url, data)
            except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
                self.last = time.time()
                self._note(method, url, None, b"", type(e).__name__ + ": " + str(e)[:200])
                if isinstance(getattr(e, "reason", None), ssl.SSLCertVerificationError) or i == attempts - 1:
                    raise
                time.sleep(10 * (i + 1))
                continue
            self.last = time.time()
            self._note(method, url, r.status_code, r.content)
            if r.status_code in (401, 403, 407) or any(m in r.content for m in self.block_markers):
                raise Blocked(f"{r.status_code} {url}")
            if r.status_code >= 500 or r.status_code == 429:
                if i == attempts - 1:
                    r.raise_for_status()
                time.sleep(15 * (i + 1))
                continue
            return r
        raise RuntimeError("unreachable")

    def get(self, url: str, **kw) -> Resp:
        return self.request("GET", url, **kw)

    def post(self, url: str, **kw) -> Resp:
        return self.request("POST", url, **kw)

    def _note(self, method, url, status, body: bytes, err: str = ""):
        rec = {"t": now(), "m": method, "url": url, "status": status, "bytes": len(body),
               "sha256": sha256(body) if body else ""}
        if err:
            rec["error"] = err
        self.log.write(json.dumps(rec) + "\n")
        self.log.flush()

    def cached(self, rel: str, url: str, method: str = "GET", **kw) -> bytes:
        """The page at url, from <raw>/rel when already downloaded."""
        path = os.path.join(self.dir, rel)
        if os.path.exists(path) and os.path.getsize(path) > 0:
            with open(path, "rb") as f:
                return f.read()
        r = self.request(method, url, **kw)
        r.raise_for_status()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".part"
        with open(tmp, "wb") as f:
            f.write(r.content)
        os.replace(tmp, path)
        return r.content


# ---------------------------------------------------------------------------------------------
# HTML: the small tree of common.py, and a page's text as blocks

def parse_html(raw) -> Node:
    """The tree of a page (bytes are read as UTF-8; give str for other encodings)."""
    return tree(raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw)


def find_all(root: Node, tag: str = None, id: str = None, cls: str = None) -> list:
    return [n for n in root.walk() if n.tag != "#root" and (tag is None or n.tag == tag)
            and (id is None or n.attrs.get("id") == id) and (cls is None or n.has(cls))]


def find(root: Node, tag: str = None, id: str = None, cls: str = None):
    got = find_all(root, tag, id, cls)
    return got[0] if got else None


def text_content(n) -> str:
    """All the text under a node (like lxml's text_content)."""
    if isinstance(n, str):
        return n
    out = []
    stack = [n]
    while stack:
        k = stack.pop()
        if isinstance(k, str):
            out.append(k)
        elif k.tag not in SKIP_TAGS:
            stack.extend(reversed(k.kids))
    return "".join(out)


def squash(n) -> str:
    return " ".join(text_content(n).split()) if n is not None else ""


def drop(n: Node) -> None:
    """Remove a node from the tree (the text after it stays: it is its parent's)."""
    if n.parent is not None:
        n.parent.kids = [k for k in n.parent.kids if k is not n]
        n.parent = None


BLOCK_TAGS = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "center", "table",
              "ul", "ol", "blockquote", "dd", "dt", "dl", "pre", "section", "article", "hr"}
SKIP_TAGS = {"script", "style", "head", "title", "noscript", "template"}
_ALPHA = "abcdefghijklmnopqrstuvwxyz"


def blocks_of(el, href_of=lambda a: a.attrs.get("href") or "", keep_href=None) -> list:
    """The text of a node as a list of blocks, one per paragraph-like element:
    {"t": text, "r": [[start, end, href], ...], "cls": class of the innermost block element}.
    Items of an <ol> get the number the browser shows ("1. ", "a) "), unless their text
    already starts with one. keep_href(href) decides which links count as references."""
    keep_href = keep_href or (lambda h: bool(h.strip()) and not h.startswith(("#", "javascript", "mailto")))
    blocks = []
    cur, refs = [], []
    cls_stack = [""]

    def flush():
        nonlocal cur, refs
        t, r = _norm("".join(cur), refs)
        if t:
            blocks.append({"t": t, "r": r, "cls": cls_stack[-1]})
        cur, refs = [], []

    def walk(e, ol=None):
        if isinstance(e, str):
            cur.append(e)
            return
        tag = e.tag
        if tag in SKIP_TAGS:
            return
        if tag in ("td", "th"):
            cur.append(" ")
        block = tag in BLOCK_TAGS
        if block:
            flush()
            cls_stack.append((e.attrs.get("class") or "").strip() or cls_stack[-1])
        if tag == "li" and ol is not None:
            text = text_content(e).lstrip()
            if not re.match(r"^(\d+|[a-z])\s*[\.\)]", text):
                kind, n = ol["type"], ol["n"]
                cur.append(f"{_ALPHA[(n - 1) % 26]}) " if kind == "a" else f"{n}. ")
            ol["n"] += 1
        if tag == "a" and keep_href(e.attrs.get("href") or ""):
            start = sum(len(s) for s in cur)
            inner = text_content(e)
            cur.append(inner)
            refs.append([start, start + len(inner), href_of(e)])
        else:
            sub = None
            if tag == "ol":
                try:
                    first = int(e.attrs.get("start") or 1)
                except ValueError:
                    first = 1
                sub = {"type": "a" if (e.attrs.get("type") or "1") in ("a", "A") else "1", "n": first}
            for c in e.kids:
                walk(c, sub if tag == "ol" else (ol if tag not in ("ul", "ol") else None))
        if block:
            flush()
            cls_stack.pop()

    for c in (el.kids if isinstance(el, Node) else el):
        walk(c)
    flush()
    return blocks


_C1 = {i: bytes([i]).decode("cp1252", errors="ignore") or "" for i in range(0x80, 0xa0)}
_FIELD = re.compile("\x13[^\x14\x15]*\x14([^\x15]*)\x15")


def clean(text: str) -> str:
    """Word field codes ("\x13autonumout \x14-\x15" -> "-"), stray control characters, and C1
    controls left by a cp1252 text read as latin-1 ("\x92" -> "’"), same length where possible."""
    if not any(ord(ch) < 0x20 and ch not in "\n\t\r" or 0x80 <= ord(ch) < 0xa0 for ch in text):
        return text
    text = _FIELD.sub(lambda m: m.group(1), text)
    return "".join(_C1.get(ord(ch), ch) if 0x80 <= ord(ch) < 0xa0 else
                   ("" if ord(ch) < 0x20 and ch not in "\n\t\r" else ch) for ch in text)


def _norm(text: str, refs: list):
    """Collapse whitespace to single spaces, trim, and move the ref spans with the text."""
    text = put_right(text)
    if any(ord(ch) < 0x20 and ch not in "\n\t\r" or 0x80 <= ord(ch) < 0xa0 for ch in text):
        # rare: clean, and drop the spans rather than misplace them
        text, refs = clean(text), []
    out = []
    mapping = [0] * (len(text) + 1)
    prev = True
    for i, ch in enumerate(text):
        mapping[i] = len(out)
        if ch in " \t\r\n\xa0   ​﻿":
            if prev:
                continue
            out.append(" ")
            prev = True
        else:
            out.append(ch)
            prev = False
    mapping[len(text)] = len(out)
    s = "".join(out).rstrip()
    rs = []
    for a, b, h in refs:
        a2, b2 = min(mapping[a], len(s)), min(mapping[b], len(s))
        if b2 > a2:
            rs.append([a2, b2, h])
    return s, rs


def join_blocks(blocks: list):
    """Join blocks with newlines, shifting ref spans."""
    text, refs, off = [], [], 0
    for b in blocks:
        t, r = b["t"], b["r"]
        if text:
            text.append("\n")
            off += 1
        text.append(t)
        refs.extend([[a + off, b + off, h] for a, b, h in r])
        off += len(t)
    return "".join(text), refs


# ---------------------------------------------------------------------------------------------
# articles and commi

_LAT = "|".join(sorted(LATIN, key=len, reverse=True))
# "Art. 1", "Art. 16 bis", "Articolo 3-ter.", "ART. 2 -", "Art.1", "Articolo unico", "Art. 7 quater1 (9)", "Art. 83.septies"
ART_HEAD = re.compile(
    rf"^\s*(?:\[\s*)?(?:A\s?rt(?:icolo|\s*\.|\s))\s*(\d+(?:[\s.\-]*(?:{_LAT})(?:\.?\s?\d+(?=\s*(?:\(|$))|\b))?(?:\.\d+)?|unico|UNICO)"
    r"\s*[\.\-–—:]?\s*", re.I)
# one head for several articles, whose text the source leaves out: "Art. 1 - Art. 4", "Art. 20. - 28", "Art. 1. - 2. (Omissis)."
SEVERAL = re.compile(r"^\s*(?:\[\s*)?Art\s*\.?\s*(\d+)\s*\.?\s*[-–—]\s*(?:Art\s*\.?\s*)?(\d+)\s*\.?\s*(\(.*)?$", re.I | re.S)
COMMA_HEAD = re.compile(rf"^\s*(?:\[\s*)?(\d+)(?:[\s\-]*({_LAT}))?\s*\.(?!\s?(?:{_LAT})\b)(?:\s+|(?=[A-Z«\"“(]))", re.I)  # "8.bis." is not 8


def desig_of(label: str):
    try:
        return list(parse_desig(label))
    except ValueError:
        return None


def art_head(text: str):
    """(label, rest) when text opens an article ("Art. 3 bis (Titolo)"), else None."""
    m = ART_HEAD.match(text)
    if not m:
        return None
    label = re.sub(r"(?<=[a-z])\.?\s?(?=\d+$)", ".", re.sub(r"\s*\.\s*(?=[a-z])|\s+", " ", m.group(1), flags=re.I).strip())
    rest = text[m.end():].strip()
    return label, rest


def several(text: str):
    """(first number, last number, the words after them) for a head of several articles, else None."""
    m = SEVERAL.match(text)
    return (int(m[1]), int(m[2]), (m[3] or "").strip()) if m and int(m[1]) < int(m[2]) else None


def _quote_balance(t: str) -> int:
    return t.count("«") - t.count("»") + t.count("“") - t.count("”")


REPEAL = re.compile(
    r"^\W*(?:\(?\s*)(?:(?:articolo|art\.|comma|commi|lettera|allegato|capo|titolo|legge|numero|periodo)\s*"
    r"(?:\w+\s*){0,3})?(?:abrogat[oaie]|soppress[oaie])\b", re.I)


def is_repeal_stub(text: str) -> bool:
    """The whole text says the provision was repealed ("Abrogato.", "(Articolo abrogato dall'art. 5
    della l.r. 12/2004)", "[...] soppresso"). Short texts only: a comma that repeals something
    else ("È abrogata la legge ...") is long and does not start this way."""
    t = text.strip(" .;[]\n\t")
    if not t or len(t) > 400:
        return False
    return bool(REPEAL.match(t))


def _comma_heads(blocks: list) -> dict:
    """The blocks of an article that start a comma: {index: the match of its number}."""
    heads, numbers, plain = [COMMA_HEAD.match(b["t"]) for b in blocks], [], {0}
    for m in heads:
        n, rank, zero = _comma_number(m) if m else (0, 0, False)
        before = max(x for x in plain if x < n) if zero else 0
        if zero:  # 02 stands after the last comma of 1, 2, ... before it, and after 01: where 2 has come it is no comma (#11)
            numbers.append((before, 100 * n + rank) if n <= before + 15 else None)
        else:
            numbers.append((n, rank) if m else None)
            plain.add(n)
    own = common.own_numbers(numbers, [b["t"] for b in blocks], lambda a, b, c: a + b > 0,
                           lambda last, n: last < n and n[0] <= last[0] + 15)
    return {i: heads[i] for i in own}


_NUMBER_ALONE = re.compile(rf"^\s*\d{{1,3}}(?:[\s\-]*(?:{_LAT}))?\s*\.\s*$", re.I)


def _comma_number(m) -> tuple:
    return comma_place(m.group(1), LATIN.get(re.sub(r"[\s\-]", "", m.group(2).lower()), 1) if m.group(2) else 0)


def _number_of_block(b: dict):
    m = COMMA_HEAD.match(b["t"]) or _NUMBER_ALONE.match(b["t"]) and COMMA_HEAD.match(b["t"] + " ")
    *n, zero = _comma_number(m) if m else (None, True)
    return None if zero else tuple(n)  # "01" is not 1 (#11)


def _comes_after(n: tuple, seen: set) -> bool:
    """"3." where one of the numbers is 2 or "2 bis", "2 ter." where one is "2 bis"."""
    return any(x[0] == n[0] - 1 for x in seen) if not n[1] else (n[0], n[1] - 1) in seen or n[1] == 2 and (n[0], 0) in seen


# the number of a comma with the signs that stand between it and its text: "6.[ Il direttore", "1[. Alle", "3.. Il", "8.bis. Nel", "4bis) Gli",
# "5 bis - I", "5 La", "2, Le", "“2 bis. L'Unità"
_SIGNS = re.compile(rf"([\s\[\]“]*)(\d{{1,3}}|[lI])([\s.\-]*(?i:(?:ter|quater|quinquies|sexies|septies|octies|novies)\s+decies|{_LAT})\b)?"
                    r"([\s.,:;)\[\]*…–\-\u2060]{0,6})(?=[A-ZÀ-Ý«“\"(\ue000])")
_SENTENCE = re.compile(r"(?<!\bn\.)(?<!\bnn\.)(?<!\bart\.)(?<!\bartt\.)(?<!\blett\.)(?<=[.;)\]»”\"])\s*$", re.I)
_GOES_ON = re.compile(r"(?:[:,]|\b(?:articol[oi]|comm[ai]|artt?\.|\w{1,3}))\s*$", re.I)
_NOTE_SIGNS = re.compile("(?:\\s*(?:\\(\\s*)?\ue000\\w+\ue001)+\\s*$")  # the marks of the notes in a page of Puglia
_LETTER = re.compile(r"\s*(“?)(?=[a-z](?:\s(?:bis|ter|quater))?\))")
_PUTS_IN = re.compile(rf"\b(?:{common._NEW_TEXT}|costituit)\w*[^\n]*(?:\bseguent[ei]\b|:)\W*$", re.I)
_BROUGHT_IN = re.compile(r"([\s\[]*(\d{1,3})\.\s+)il comma \2 è sostituito dal seguente\s*:\s*“\2\.\s*", re.I)


def _with_head(b: dict, head: str, end: int) -> dict:
    """The block with another head in the place of the first signs of its text, up to end."""
    move = len(head) - end
    return {**b, "t": head + b["t"][end:], "r": [[s + move, e + move, h] for s, e, h in b["r"] if s >= end]}


def _with_point(b: dict, m) -> dict:
    """The block with ". " after the number of its comma, and after that the brackets that stood round the number."""
    latin = re.sub(r"(?<=[a-z])\s+(?=[a-z])", "", re.sub(r"^[\s\-]*\.[\s.\-]*", " ", m[3] or ""), flags=re.I)
    number = ("1" if m[2] in "lI" else m[2]) + latin.rstrip()
    return _with_head(b, number + ". " + "".join(x for x in m[1] + m[4] if x in "[]*"), m.end())


def _puts_in(line: str) -> bool:
    """A line that ends with the words that put a text into another act ("è aggiunto il seguente:"), or begins with such a text."""
    line = _NOTE_SIGNS.sub("", line)
    return bool(re.match(r"\s*[“«\"]", line) or _PUTS_IN.search(line))


def with_points(blocks: list) -> list:
    """The blocks where the number of a comma has the point that the source lost or put among other signs. A number with no point ("5 La
    commissione", "2, Le amministrazioni", "4bis) Gli archivi", and "l. La Regione" for the first) is a comma's where it comes right
    after the last one, outside a quotation, begins a sentence, and the next number with a point comes right after it; where no number
    follows, a line of a table or of a list is told by its few words or by a number out of place. A comma that another act put in may keep
    the mark that opened it there ("“2 bis. L'Unità"), or the words ("2. il comma 2 è sostituito dal seguente: “2. Le"): they go, and so does
    the mark before a letter that comes after another ("“b) somministrare")."""
    blocks = [_with_head(b, m[1], m.end()) if (m := _BROUGHT_IN.match(b["t"])) and common.quote_marks(b["t"])[0] > 0 else b for b in blocks]
    blocks = [_with_head(b, "", m.end()) if (m := _LETTER.match(b["t"])) and m[1] and (a := _LETTER.match(before["t"])) and not a[1]
              and not _puts_in(before["t"]) else b for before, b in zip([{"t": ""}] + blocks, blocks)]
    signed = [_with_point(b, m) if (m := _SIGNS.match(b["t"])) and m[2] not in "lI" and "." in (m[3] or "") + m[4] and "“" not in m[1]
              and not COMMA_HEAD.match(b["t"]) else b for b in blocks]
    own, seen = _comma_heads([{**b, "t": b["t"] + " "} if _NUMBER_ALONE.match(b["t"]) else b for b in signed]), set()
    for i in list(own):  # "9.ter." is a comma's where "9 bis" is there, and not where the text puts it into another act
        n = _comma_number(own[i])[:2]
        if n[1] and signed[i] is not blocks[i] and "." in _SIGNS.match(blocks[i]["t"])[3] and not _comes_after(n, seen):
            del own[i]
        else:
            seen.add(n)
    blocks = [signed[i] if i in own else b for i, b in enumerate(blocks)]
    out, last, start, run, marks, listed = list(blocks), (0, 0), 0, {}, (0, 0, 0), False
    for i, b in enumerate(blocks + [None]):
        h = b and (own.get(i) or run and COMMA_HEAD.match(b["t"]))
        n = _comma_number(h) if h else (0, 0, True)
        follows = not n[2] and _comes_after(n[:2], {last})
        if b is None or i in own or follows:
            if run and (not listed if b is None else follows):
                out[:] = [_with_point(x, run[j]) if j in run else x for j, x in enumerate(out)]
                if b is not None and i not in own:  # it was hidden by a quotation that one of them opens and does not close
                    return with_points(out)
            if b is None:
                break
            last, start, run, marks, listed = last if n[2] else n[:2], i, {}, (0, 0, 0), False
        elif (m := _SIGNS.match(b["t"])) and (m[2] not in "lI" or m[3] or i < 4 and "." in m[4]) and b["t"][m.end()] not in "«“\"(":
            n = (1 if m[2] in "lI" else int(m[2]), LATIN[re.sub(r"[\s.\-]", "", m[3].lower())] if m[3] else 0)
            before, left, signs = _NOTE_SIGNS.sub("", blocks[i - 1]["t"]), "“" in m[1], m[4].strip(" [")
            begins = n == (1, 0) and i < 4 or (not _GOES_ON.search(before) if m[3] and not left else _SENTENCE.search(before))  # after the heading
            quoted = left and any(_puts_in(x["t"]) for x in blocks[start:i])
            if marks[0] + marks[1] <= 0 and _comes_after(n, {last}) and begins and not quoted and (
                    m[3] or m[2] in "lI" or signs in ("", ",") and m[4] or left and signs == "."):
                last, start, run[i] = n, i + left, m
                listed = (listed or not m[3] and len(b["t"]) < 40 and b["t"].rstrip()[-1:] != ":" or n == (1, 0) and i > 0 and not _SENTENCE.search(blocks[i - 1]["t"])
                          or m[2] == "I" and any(re.match(r"\s*II\b", x["t"]) for x in blocks))
                b = {**b, "t": b["t"][m.end():]}
            elif not (left or m[3]):
                listed = True
        marks = tuple(x + y for x, y in zip(marks, common.quote_marks(b["t"])))
    return out


def _join_numbers(blocks: list) -> list:
    """The blocks with a comma number alone on its line ("2.") put before the text it numbers; one
    that the next number follows, or nothing, is an empty comma. It is a comma's where the number
    before it is there, so the cell of a table is one only by chance, and where no clause that adds
    commi comes just before it ("sono aggiunti i seguenti:", "5 bis.")."""
    out, seen, label = [], {(0, 0)}, ""
    for b, after in zip(blocks, blocks[1:] + [None]):
        n = None if label else _number_of_block(b)
        if label:
            b = {**b, "t": label + b["t"], "r": [[s + len(label), e + len(label), h] for s, e, h in b["r"]]}
            label = ""
        elif n and _NUMBER_ALONE.match(b["t"]):
            text = after and re.match(r"\s*[A-ZÀ-Ý«\"“\[(]", after["t"])
            empty = not after or _comes_after(_number_of_block(after) or (0, 0), {n})
            if not (text or empty) or not _comes_after(n, seen) or out and re.search(r"seguent[ei]\W*$", out[-1]["t"]):
                n = None
            elif text:
                seen.add(n)
                label = b["t"].strip() + " "
                continue
            else:
                b = {**b, "t": b["t"].strip() + " "}
        if n:
            seen.add(n)
        out.append(b)
    return out


def split_commi(blocks: list) -> list:
    """Commi of an article from its body blocks. A block that opens with the next comma number
    ("2.", "2 bis.") starts a comma; other blocks (lettere, continuation) join the current one.
    An article whose blocks carry no numbers keeps one comma per block (older laws).
    Numbers inside an open quotation (« ... ») belong to quoted text and do not split."""
    blocks = _join_numbers(with_points(blocks))
    numbered = any(COMMA_HEAD.match(b["t"]) for b in blocks)
    commi = []
    if not numbered:
        for b in blocks:
            commi.append({"n": "", "e": "", "t": b["t"], "r": [list(x) for x in b["r"]]})
    else:
        heads, cur = _comma_heads(blocks), None
        for i, b in enumerate(blocks):
            t, r, m = b["t"], b["r"], heads.get(i)
            if m:
                label = t[:m.end()].strip().lstrip("[ ")
                shift = m.end()
                lb = "[" if t.lstrip().startswith("[") else ""  # "[2. ...]": repealed, kept bracketed
                cur = {"n": label, "e": "", "t": lb + t[shift:],
                       "r": [[a - shift + len(lb), e - shift + len(lb), h] for a, e, h in r if a >= shift]}
                commi.append(cur)
            elif cur is None:
                cur = {"n": "", "e": "", "t": t, "r": [list(x) for x in r]}
                commi.append(cur)
            else:
                off = len(cur["t"]) + 1
                cur["t"] += "\n" + t
                cur["r"].extend([[a + off, e + off, h] for a, e, h in r])
    commi = split_inline(commi)
    seen = {}
    for i, c in enumerate(commi):
        base = "com_" + (re.sub(r"[^\w]+", "-", c["n"].lower()).strip("-") or f"p{i + 1}")
        seen[base] = seen.get(base, 0) + 1
        c["e"] = base if seen[base] == 1 else f"{base}_{seen[base]}"
    return commi


_INLINE = re.compile(rf"(?<=[\.;:»”\"])\s+(\d+)(?:[\s\-]*({_LAT}))?\s*\.\s+(?=[A-ZÀ-Ý«\"“])")


def split_inline(commi: list) -> list:
    """"1. Primo comma. 2. Secondo comma." in one paragraph: split at the next number, outside
    quotations, when it follows the end of a sentence and opens a capitalised one."""
    out = []
    for c in commi:
        m0 = re.match(rf"^(\d+)(?:[\s\-]*({_LAT}))?\s*\.$", c["n"] or "", re.I)
        if not m0:
            out.append(c)
            continue
        cur = comma_place(m0.group(1), LATIN.get((m0.group(2) or "").lower().replace(" ", "").replace("-", ""), 1) if m0.group(2) else 1)
        t, refs, start = c["t"], c["r"], 0
        pieces = []
        label = c["n"]
        for m in _INLINE.finditer(t):
            n = comma_place(m.group(1), LATIN.get(re.sub(r"[\s\-]", "", (m.group(2) or "").lower()), 1) if m.group(2) else 1)
            if not next_comma(cur, n):
                continue
            if _quote_balance(t[start:m.start()]) > 0 or _quote_balance(t[:m.start()]) > 0:
                continue
            pieces.append((label, start, m.start()))
            label = t[m.start():m.end()].strip()
            start = m.end()
            cur = n
        if not pieces:
            out.append(c)
            continue
        pieces.append((label, start, len(t)))
        for k, (lab, a, b) in enumerate(pieces):
            seg = t[a:b].strip()
            lead = len(t[a:b]) - len(t[a:b].lstrip())
            out.append({"n": lab, "e": "", "t": seg,
                        "r": [[x - a - lead, y - a - lead, h] for x, y, h in refs if x >= a and y <= b]})
    return out


def article(label: str, printed: str, heading: str, blocks: list, eid: str = "") -> dict:
    """An article from its body blocks. d as common.desig: "16 bis" -> [16, 2, 0, 0], "unico" ->
    [1, 0, 0, 0]."""
    d = [1, 0, 0, 0] if label.lower() == "unico" else desig_of(label)
    commi = split_commi(blocks)
    a = {"e": eid or "art_" + re.sub(r"\s+", "-", label.lower()), "n": printed, "d": d,
         "h": heading, "c": commi}
    full = " ".join(c["t"] for c in commi)
    if (commi and is_repeal_stub(full)) or (not commi and is_repeal_stub(heading)):
        a["x"] = True
        a["note"] = (full or heading)[:400]
    else:
        for c in commi:
            if is_repeal_stub(c["t"]):
                c["x"] = True
    return a


def text_part(blocks: list, heading: str = "", eid: str = "text") -> dict:
    """Text that is not under any article (an Allegato, a law printed without article heads):
    one pseudo-article with no number (n "", d null), one comma per paragraph."""
    a = article("unico", "", heading, blocks, eid=eid)
    a["d"] = None
    return a


_AFTER_A_BRACKET = re.compile("(?:[\\s.,;:()\\d\\[\\]]|\ue000\\w+\ue001)*")  # a point, or the mark of a note, or a bracket too many: "] .", "] (3)", "] 9", "]["
_ARTICLE_GONE = re.compile(r"\b(?:articolo|legge|regolamento)\b[^.]{0,120}?\b(?:abrogat|soppress[oa]\b)", re.I)
_COMMA_GONE = re.compile(r"\bcomma\b[^.]{0,120}?\b(?:abrogat|soppresso\b)", re.I)
_A_PIECE = re.compile(r"\W*(?:(?:il|la|le|i|gli)\s+|l['’])?(?:\w+\s+)?(?:parol|period|letter|numer|punt[oi]\b|incis|rubric|alinea)", re.I)  # what a note tells of


def in_brackets(texts: list, told: list, opened: bool = False, gone: bool = False) -> list:
    """For each text of an article whether it stands in square brackets from its first sign to its last. A bracket that opens a line goes
    on over the texts after it. One that is never closed is a sign of a formula, or its other half was lost: it goes to a later "]" that
    another half took ("in [dieci anni", in a text before; "2. [Alla legge", a comma read inside another); to the end where it opens the
    article and gone (a note says that the article was repealed); or else it holds the text that it opens, and no other, where told says
    that a note tells of its repeal. opened: a bracket is open before the first text."""
    pairs, open_ = [], [(0, -1)] if opened and texts else []
    for i, t in enumerate(texts):
        for m in re.finditer(r"[\[\]]", t):
            if m[0] == "[":
                open_.append((i, m.start()))
            elif open_:
                pairs.append((open_.pop(), (i, m.start())))

    def before(i, j):  # what stands before a bracket on its line, and in its text
        return texts[i][:max(j, 0)].split("\n")[-1].strip(" ["), texts[i][:max(j, 0)].strip(" \n[")
    closed = [p for p in pairs if p[0][0] == p[1][0] or not before(*p[0])[0]]
    for o in open_:
        if not before(*o)[1]:
            lost = [end for start, end in pairs if start > o and (start[0] != end[0] and before(*start)[0] or re.fullmatch(r"\d+\.", before(*start)[0]))
                    and _AFTER_A_BRACKET.fullmatch(texts[end[0]], end[1] + 1)]
            if lost:
                closed.append((o, lost[-1]))
            elif o[1] < 0 or gone and not any(t.strip() for t in texts[:o[0]]):
                closed.append((o, (len(texts), 0)))
            elif told[o[0]]:
                closed.append((o, (o[0], len(texts[o[0]]))))
    out = []
    for i, t in enumerate(texts):
        at, outside = 0, []
        for (a, x), (b, y) in sorted(closed):
            if a <= i <= b:
                x, y = x if a == i else 0, y + 1 if b == i else len(t)
                outside.append(t[at:max(x, at)])
                at = max(at, y)
        out.append(bool(t.strip() and outside) and not outside[0].strip() and all(_AFTER_A_BRACKET.fullmatch(x) for x in (*outside, t[at:])))
    return out


def _closed_too_early(texts: list) -> bool:
    """Whether the texts stand between a "[" and a "]", with one more between them that closes the first too early: a note on them tells
    whether the brackets hold it all."""
    text = "\n".join(texts).strip()
    return text.startswith("[") and text.count("]") > text.count("[") and bool(_AFTER_A_BRACKET.fullmatch(text, text.rfind("]")))


def bracketed(a: dict, notes: list = (), opened: bool = False, act_gone: bool = False) -> None:
    """Some banche dati keep repealed text in square brackets, with a note ("Articolo soppresso
    dalla l.r. 5/2010, art. 11"): a comma wholly in brackets is repealed, and so is an article
    whose every comma is, or an article left without text whose note says it is gone. notes are
    the article's notes (they are not stored here: apply_notes does that). act_gone: a note says
    that the act itself was repealed."""
    first = next((i for i, c in enumerate(a["c"]) if c["t"].strip()), len(a["c"]))
    own = [*a.get("notes", []), *(n for c in a["c"][:first] for n in c.get("notes", []))]  # those on the article, or on a paragraph with no text before it
    gone = act_gone or any(_ARTICLE_GONE.search(n) for n in own)
    told = [gone or any(GONE.search(n) and not _A_PIECE.match(n) for n in (*own, *c.get("notes", []))) for c in a["c"]]
    within = in_brackets([c["t"] for c in a["c"]], told, opened, gone)
    whole = gone and _closed_too_early([c["t"] for c in a["c"]])
    for c, inside in zip(a["c"], within):
        said = [n for n in c.get("notes", []) if (_COMMA_GONE if c["t"].strip() else GONE).search(n)]
        if inside or whole or said and (not c["t"].strip() or _closed_too_early([c["t"]])):
            c["x"] = True
    gone = [n for n in notes if GONE.search(n)]
    gone = [n for n in gone if not _A_PIECE.match(n)] or gone  # "Lettera abrogata dall'articolo 1 ...": of another law than the article
    texts = [c for c in a["c"] if c["t"].strip()]
    if not texts and gone:
        a["x"] = True
        a["note"] = " ".join(gone)
    elif a["c"] and all(c.get("x") for c in a["c"]):
        a["x"] = True
        a["note"] = " ".join(gone) or " ".join(notes) or a["c"][0]["t"][:400]


# the closing formula of a law and what follows it: not part of any article
FORMULA = re.compile(
    r"^\W*(?:La\s+presente\s+legge(?:\s+regionale)?\s+(?:sar[àa]|sara'|verr[àa]|verra'|viene|è|e')\s+pubblicat"
    r"|Il\s+presente\s+regolamento\s+(?:sar[àa]|sara'|verr[àa]|verra'|viene|è|e')\s+pubblicat"
    r"|[ÈE]['’]?\s+fatto\s+obbligo|Data\s+(?:a|in)\s+[A-Z]|Formula\s+Finale)", re.I)


NOTES_HEAD = re.compile(r"^\W*(?:Note|NOTE|Nota|NOTA|note(?=\s*:)|Note redazionali|Note all'articolo \S+)\s*:?\s*$")
_PUBLISHED = re.compile(r"^\(1\)\s*Pubblicat[ao]\s+su", re.I)  # the first note of a law of Lazio, which may go on in a line of its own
# the mark of a note: "1", "1a"; put between two others, "1a.1", "2b1", "3.1.1", "3aa", "7 bis"; one for two notes, "2-3"
MARK_ID = r"\d{1,3}(?:[.\-]\d{1,3}|[a-z]{1,4}(?![a-z])\d*)*(?:\s(?:bis|ter|quater))?"
NOTE_ITEM = re.compile(rf"^\(({MARK_ID}|[a-z])\)\s*(.+)$", re.S)
_ALONE = re.compile(rf"\(({MARK_ID}|[a-z])\)")
_MARK = re.compile(rf"\s?\(({MARK_ID}|[a-z])\)(?=\s|$|[.;,:(\]\)»”\"])")
_MARKS_AT_THE_END = re.compile(rf"(?:\s*\({MARK_ID}\))+\s*$")
GONE = re.compile(r"\b(?:abrogat|soppress|illegittimit[àa] costituzionale|cessat[oa] di avere (?:efficacia|vigore))", re.I)


def notes_start(blocks: list) -> int:
    """Where the notes at the end of a page start: a "Note" line, a line "(1) Pubblicata sul ...", or
    else a closing run of paragraphs that all open with a note number, from "(1)"; len(blocks) if
    there are none."""
    i = next((i for i, b in enumerate(blocks) if NOTES_HEAD.match(b["t"])), None)
    i = next((i for i, b in enumerate(blocks) if _PUBLISHED.match(b["t"])), None) if i is None else i
    if i is not None:
        return i
    start = len(blocks)
    for j in range(len(blocks) - 1, -1, -1):
        m = NOTE_ITEM.match(blocks[j]["t"])
        if not m:
            break
        if m.group(1) == "1":
            start = j
    return start


def notes_after(blocks: list) -> dict:
    """The editorial notes at the end of a page (see notes_start): {"15": "La Corte ..."}."""
    out = {}
    start = notes_start(blocks)
    if start >= len(blocks):
        return out
    cur = None
    for b in blocks[start + (1 if NOTES_HEAD.match(blocks[start]["t"]) else 0):]:
        m = NOTE_ITEM.match(b["t"])
        if m:
            cur = m.group(1)
            out[cur] = (out[cur] + "\n" + m.group(2).strip()) if cur in out else m.group(2).strip()
        elif alone := _ALONE.fullmatch(b["t"].strip()):  # the note is in the next lines
            cur = alone.group(1)
        elif cur:
            out[cur] = out[cur] + "\n" + b["t"] if cur in out else b["t"]
        else:  # text under "Note:" with no number: a note on the whole act
            out[""] = (out.get("", "") + "\n" + b["t"]).strip()
    return out


ALLEGATO = re.compile(r"^\W*(?:ALLEGAT[OI]|Allegat[oi]|TABELLA|Tabella|ANNESSO|Annesso|PROSPETTO|Prospetto)\b"
                      r"(?:\s*(?:n\.\s*)?[\w\"“”']{1,6})?\s*[:.\-–]?\s*(?:\(\d+[a-z]?\))?\s*$")


def allegato_parts(arts: list) -> list:
    """The allegati printed after the last article ("ALLEGATO 2", then its text): parts of the
    law, each with its text as one pseudo-article (see text_part)."""
    if not arts or not arts[-1].get("_allegati"):
        return []
    parts = []
    for name, blocks in arts[-1].pop("_allegati"):
        parts.append({"name": name, "articles": [text_part(blocks)] if blocks else []})
    return parts


def _cut(text: str, refs: list, spans: list):
    """text without the [start, end) spans, with the ref spans moved to match."""
    if not spans:
        return text, refs
    keep = []
    pos = 0
    for a, b in sorted(spans):
        keep.append((pos, a))
        pos = b
    keep.append((pos, len(text)))
    out, mapping, n = [], {}, 0
    for a, b in keep:
        for i in range(a, b):
            mapping[i] = n
            n += 1
        out.append(text[a:b])
    new = "".join(out)

    def at(i, end=False):
        j = i - 1 if end else i
        while 0 <= j < len(text) and j not in mapping:
            j += -1 if end else 1
        if not 0 <= j < len(text):
            return n if not end else 0
        return mapping[j] + (1 if end else 0)

    rs = [[at(a), at(b, True), h] for a, b, h in refs]
    rs = [[a, b, h] for a, b, h in rs if b > a]
    lead = len(new) - len(new.lstrip())
    new = new.strip()
    out = []
    for a, b, h in rs:
        a, b = max(a - lead, 0), min(b - lead, len(new))
        while a < b and new[a] == " ":
            a += 1
        while b > a and new[b - 1] == " ":
            b -= 1
        if b > a:
            out.append([a, b, h])
    return new, out


def apply_notes(arts: list, notes: dict, mark=None) -> None:
    """Take the note markers ("(15)", or mark) out of numbers, headings and commi, and keep the
    notes they point to: on the comma (c["notes"]) for a marker in its text, on the article
    (a["notes"]) for a marker in its number or heading. An article (or comma) left without text
    whose note says it was repealed or declared unconstitutional is marked gone ("x")."""
    mark = mark or _MARK
    shared = notes or {}
    for a in arts:
        notes = {**shared, **a.pop("_notes", {})}
        if not notes:
            continue
        def strip(t, used):
            spans = []
            for m in mark.finditer(t):
                if m.group(1) in notes:
                    used.append(m.group(1))
                    spans.append((m.start(), m.end()))
            return spans

        own = []
        for k in ("h", "n"):
            sp = strip(a[k], own)
            a[k] = _cut(a[k], [], sp)[0] if sp else a[k]
        every = list(own)
        for c in a["c"]:
            used = []
            sp = strip(c["t"], used)
            if sp:
                c["t"], c["r"] = _cut(c["t"], c["r"], sp)
            if used:
                c["notes"] = list(dict.fromkeys(c.get("notes", []) + [notes[n] for n in used]))
                every += used
        if own:
            a["notes"] = list(dict.fromkeys(a.get("notes", []) + [notes[n] for n in own]))
        if every:  # an article in brackets is marked already, without the note that says who repealed it
            bracketed(a, [notes[n] for n in dict.fromkeys(every)], a.get("_open", False))


STRUCT = re.compile(r"^\W*(?:CAPO|Capo|TITOLO|Titolo|SEZIONE|Sezione|PARTE|Parte|LIBRO|Libro)\s+(?:[IVXLC]+|\d+|UNICO|unico|PRIMO|SECONDO|TERZO)\b")


def _index_like(blocks, heads, upto) -> bool:
    """The heads found so far read like an index ("Indice", or the list of articles that opens
    some texts): no numbered comma anywhere among them, and only a few short lines between heads
    (rubrics, Titolo and Capo lines, "comma 48 ..." sub-entries)."""
    lines = 0
    for k, (i, _, _) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else upto
        between = [b for b in blocks[i + 1:end] if not ART_HEAD.match(b["t"])]
        if k + 1 == len(heads):  # after the last line of an index come other lines (Allegati, preamble)
            between = between[:3]
        if any(len(b["t"]) > 600 or COMMA_HEAD.match(b["t"]) for b in between):
            return False
        lines += len(between)
    return lines <= 6 * len(heads)


_INDEX = re.compile(r"^\W*(?:s\s*o\s*m\s*m\s*a\s*r\s*i\s*o|i\s*n\s*d\s*i\s*c\s*e)\W*$", re.I)


def _skip_index(blocks: list, heading_cls) -> tuple:
    """The number of each block that is a head, without those of an index, and the numbers of that index: the
    lines of any length after a line "Sommario" or "Indice" that name an article, up to the first of them
    again ("Art. 1, comma 2 ..." goes on with it), with no numbered comma among them."""
    numbers = [_number_of_head(b, heading_cls) for b in blocks]
    k = next((k for k, b in enumerate(blocks) if _INDEX.match(b["t"])), None)
    if k is None or any(numbers[:k]):
        return numbers, set()
    lines = [_number_of_head(b, heading_cls, True) for b in blocks]
    i = next((i for i in range(k, len(lines)) if lines[i]), 0)
    j = next((j for j in range(i + 1, len(lines)) if lines[j] == lines[i]), 0)
    while j and lines[j + 1:j + 2] == [lines[i]]:
        j += 1
    if not j or any(COMMA_HEAD.match(b["t"]) for b in blocks[i:j]):
        return numbers, set()
    return [None] * j + numbers[j:], {n for n in lines[i:j] if n}


def _come_again(numbers: list, heads: list, i: int) -> bool:
    """More than a third of the articles so far come again from block i on: what a page holds of the articles of its
    index (the pages of a long law share them), and not an article or two printed twice."""
    seen = {numbers[h[0]] for h in heads}
    return 3 * len(seen & set(numbers[i:])) > len(seen)


_A_SUM = re.compile(r"\d\.\d{3}\b|[€£]|\beuro\b", re.I)


def cut_structure(body: list) -> tuple:
    """Split off the headings of the next Capo/Titolo/Sezione that close an article's body:
    (body, heading blocks). The parts of an accounting text are no headings: they come after a colon,
    or with their sums ("ENTRATA", "TITOLO I", "Entrate proprie", "L. 9.900.000")."""
    for j, b in enumerate(body):
        if STRUCT.match(b["t"]) and all(len(x["t"]) < 400 and not COMMA_HEAD.match(x["t"]) for x in body[j:]):
            if j and body[j - 1]["t"].rstrip().endswith(":") or any(_A_SUM.search(x["t"]) for x in body[j:]):
                break
            return body[:j], body[j:]
    return body, []


STRUCT_GONE = re.compile(r"\b(?:titolo|capo|sezione|parte|libro)\b[^.;]{0,160}?\b(?:abrogat|soppress)", re.I)


# "Articolo abrogato per effetto dell'abrogazione dell'intero Capo IV della presente legge come previsto dall'articolo 1 ..."
_WITH_ITS_CHAPTER = re.compile(r"\bper\s+effetto\s+dell['’]\s*abrogazione\s+dell['’]\s*intero\s+(?:titolo|capo)\b", re.I)


_LEVEL = {"libro": 0, "parte": 1, "titolo": 2, "capo": 3, "sezione": 4}


def _level(t: str) -> int:
    m = re.match(r"^\W*(\w+)", t)
    return _LEVEL.get(m.group(1).lower(), 5) if m else 5


def gone_structures(arts: list, notes: dict, mark=None) -> list:
    """A Titolo/Capo/Sezione whose heading carries a note saying it was repealed ("Il presente
    titolo ... è stato abrogato dall'articolo 87 ..."): its articles, up to the next heading of the
    same or a higher level, are marked gone with that note (their text, if the source still shows
    it, is kept); one with no articles left is returned as [number of the article before, number
    of the article after, note], for part["gone"]."""
    mark = mark or _MARK
    out = []
    for k, a in enumerate(arts):
        after = a.get("_after") or []
        heads = [i for i, b in enumerate(after) if STRUCT.match(b["t"])]
        for j, i in enumerate(heads):
            seg = after[i:heads[j + 1] if j + 1 < len(heads) else len(after)]
            nums = [m.group(1) for b in seg for m in mark.finditer(b["t"]) if m.group(1) in notes]
            inline = [NOTE_ITEM.match(b["t"]).group(2) for b in seg[1:] if NOTE_ITEM.match(b["t"])]
            gone = [notes[n] for n in nums if STRUCT_GONE.search(notes[n])] + \
                [t for t in inline if STRUCT_GONE.search(t)]
            if not gone:
                continue
            note = gone[0]
            lv = _level(after[i]["t"])
            nxt = arts[k + 1] if k + 1 < len(arts) else None
            if nxt is None or any(_level(after[i2]["t"]) <= lv for i2 in heads[j + 1:]):
                out.append([(a["d"] or [0])[0], (nxt["d"] or [None])[0] if nxt else None, note])
                continue
            for b in arts[k + 1:]:
                b["x"] = True
                if not b.get("note") or _WITH_ITS_CHAPTER.search(b["note"]):
                    b["note"] = note
                b["notes"] = list(dict.fromkeys(b.get("notes", []) + [note]))
                if any(STRUCT.match(x["t"]) and _level(x["t"]) <= lv for x in b.get("_after") or []):
                    break
    return out


NOTE_LIKE = re.compile(
    r"^(?:(?:Articolo|Articoli|Comma|Commi|Lettera|Lettere|Numero|Numeri|Periodo|Periodi|Parole|Parola|Rubrica|Capo"
    r"|Titolo|Allegato|Tabella|Alinea|Il presente|La presente|Le parole|L'articolo|Il comma)\b.{0,120}?"
    r"\b(?:sostituit|abrogat|aggiunt|modificat|inserit|soppress|integrat|riformulat|dichiarat|prorogat|differit)"
    r"|La Corte costituzionale|Vedi\b|Cfr\.)", re.S)


OMISSIS = re.compile(r"^\W*omissis\W*(?:\(\d+[a-z]?\)\W*)*$", re.I)


def _before_a_note(blocks: list, marks: set) -> bool:
    """After the blocks comes a note with one of these marks, and no comma before it."""
    for b in blocks:
        m = NOTE_ITEM.match(b["t"])
        if m and m.group(1) in marks or COMMA_HEAD.match(b["t"]):
            return bool(m)
    return False


def _inline_notes(head: str, body: list) -> tuple:
    """Notes printed inside an article, after the text they annotate ("(1) Articolo abrogato
    dall'articolo 1, comma 47 della legge regionale 29 dicembre 2018, n. 60."): a paragraph that
    opens with a marker already seen in the article, or, closing the article, one that reads as
    an editorial note although its marker is missing from the text. So is what stands between two notes
    whose marks both come before the first: a note with no marker in the text, or more of the first.
    (body without them, {"1": text}, [notes with no marker in the text])."""
    seen = {m.group(1) for m in _MARK.finditer(head)}
    keep, notes, orphans = [], {}, []
    k, others = None, set()  # the marker of the last note, and the other ones that came before it
    for i, b in enumerate(body):
        m = NOTE_ITEM.match(b["t"])
        if m and m.group(1) in seen:
            k, others = m.group(1), seen - {m.group(1)}
            notes[k] = (notes[k] + "\n" + m.group(2).strip()) if k in notes else m.group(2).strip()
            continue
        between = _before_a_note(body[i:], others)
        if m and NOTE_LIKE.match(m.group(2)) and (between or all(NOTE_ITEM.match(x["t"]) for x in body[i:])):
            orphans.append(m.group(2).strip())
            continue
        if between:
            notes[k] += "\n" + b["t"].strip()
            continue
        seen.update(x.group(1) for x in _MARK.finditer(b["t"]))
        keep.append(b)
    return keep, notes, orphans


def _number_of_head(b: dict, heading_cls, any_length=False) -> tuple:
    """The number of the article that a block is the head of, None for another block: the first of several. A line
    that begins with "art." in small letters goes on with the text before it, unless its number is all it has."""
    h = art_head(b["t"])
    if not h:
        return None
    label, rest = h
    quoted = re.match(r"^[\(\[«“\"].*[\)\]»”\"]\.?$", rest)
    if rest and not quoted and re.match(r"\W*art", b["t"]):
        return None
    short = any_length or len(rest) <= 3 or quoted or several(b["t"]) \
        or (len(rest) < 300 and not re.search(r"[.;:]\s*$", rest) and not COMMA_HEAD.match(rest)) \
        or b["cls"] in heading_cls
    return (0, 0, 0, 0) if label.lower() == "unico" else short and desig_of(label) and tuple(desig_of(label)) or None


_HEAD_NUMBER = re.compile(rf"\W*(\d{{1,3}})\s*\.?\s*(?:\({MARK_ID}\)\s*)*")


def _with_its_word(blocks: list, numbers: list) -> tuple:
    """The blocks and the numbers of their heads, with "Art." before a line that is only the number of the one article
    that lacks between two heads ("255", between "Art. 254" and "Art. 256")."""
    blocks, numbers = list(blocks), list(numbers)
    heads = [i for i, n in enumerate(numbers) if n]
    for i, j in zip(heads, heads[1:]):
        lost = numbers[i][0] + 1
        k = next((k for k in range(i + 1, j) if (m := _HEAD_NUMBER.fullmatch(blocks[k]["t"])) and int(m.group(1)) == lost), None)
        if k and numbers[j][0] == lost + 1:
            blocks[k], numbers[k] = {**blocks[k], "t": "Art. " + re.sub(r"^\D+", "", blocks[k]["t"]).strip()}, (lost, 0, 0, 0)
    return blocks, numbers


def _fills_gap(hidden: list, last: int, following: int) -> bool:
    """Among the hidden numbers are the three or more that lack between the last one and the following."""
    n = last
    for d in hidden:
        n += bool(d) and d[0] == n + 1
    return n - last >= 3 and following == n + 1


_RULE = re.compile(r"\b(?:è|sono|si|sarà|saranno|viene|vengono|deve|devono|può|possono|(?:sostituit|abrogat|aggiunt|inserit|soppress)[oaie]"
                   r"|omissis)\b|\b(?:e|puo|sara)['’](?!\w)", re.I)
_POINT = re.compile(r"^\W*(?:[a-z]{1,2}\s?\)|[A-Z]\s?[)–-]\s|1\s+[A-ZÀ-Ý])")  # "a) i comuni", "A - Fascia protetta", "1 Requisiti"


# "lettera a)", "lettere a) e b)", "numero 4)": brackets that close nothing
_LETTERS = re.compile(r"\b(lett(?:er[ae]|\.)|numer[oi]|punt[oi])(?:\s*(?:,|e|ed|o)?\s*\b(?:[a-z]{1,2}|\d{1,2})(?:[\s.]?(?:bis|ter|quater))?\))+", re.I)


def _bracketed_lines(lines: list) -> int:
    """How many lines, from the first, are the text in round brackets that begins with it, where its bracket closes
    at the end of a line; 0 where it closes before that, or not before a numbered comma."""
    text = ""
    for n, line in enumerate(lines, 1):
        text = f"{text} {line.strip()}".strip()
        if n > 1 and (COMMA_HEAD.match(line) or len(text) > 1000):
            return 0
        depth, words = 0, _LETTERS.sub(r"\1", _NOTE_SIGNS.sub("", _MARKS_AT_THE_END.sub("", text)))
        for i, ch in enumerate(words):
            depth += (ch == "(") - (ch == ")")
            if not depth:
                return 0 if words[i + 1:].strip(" .") else n
    return 0


def heading_lines(heading: str, body: list) -> int:
    """How many blocks between "Art. N" and the text are the heading, or go on with it, where the
    source breaks it on more lines: those in brackets from the first to the last ("(Modifiche
    all'articolo 13", "della l.r. 25/1996)"), or, before comma 1, short lines with no list and none
    of the words of a rule ("La l.r. 2/1990 è abrogata."). None, where the number and the heading of
    the next article are among them ("255", "(Capitoli)")."""
    first = [heading] if heading else []
    if (whole := _bracketed_lines(first + [b["t"] for b in body])) > 1:
        return whole - len(first)
    n = next((i for i, b in enumerate(body) if _number_of_block(b)), 0)
    text = " ".join(b["t"].strip() for b in body[:n])
    if not n or not re.match(r"^\s*\[?\s*1\s*\.", body[n]["t"]) or OMISSIS.match(text) or NOTE_ITEM.match(text) \
            or not re.match(r"(?!\W*giurisprudenza).*[^\W\d_]{2}", text, re.I) or any(ART_HEAD.match(b["t"]) for b in body[:n]) \
            or re.search(r"^\W*\d+\W*\n\s*\(", "\n".join(b["t"] for b in body[:n]), re.M):
        return 0
    rule = len(text) >= 400 or _RULE.search(text) or any(b["t"].rstrip().endswith((":", ";")) or _POINT.match(b["t"]) for b in body[:n])
    return 0 if rule or text.endswith(",") else n


def _commi_go_on(blocks: list, head: int, quoted: int) -> bool:
    """After an article of a quotation the commi go on with the number that follows the highest one before it: the article that they are
    of goes on. Only past twenty, the numbers of one long article; few commi may jump by a slip of the page."""
    def numbers(a, b):
        return [int(m[1]) for x in blocks[a:b] for m in [COMMA_HEAD.match(x["t"])] if m and not m[2]]
    last = max(numbers(head + 1, quoted), default=0)
    return last >= 20 and next((n for n in numbers(quoted, len(blocks)) if n >= last), 0) == last + 1


def articles_from_blocks(blocks: list, heading_cls=(), cut_formula=True) -> tuple:
    """Split a law's blocks into (preamble blocks, articles). An article head is a block that
    is only "Art. N" (with, at most, its heading in brackets or after a dash), whose number
    comes after the previous head's; the heading is the rest of that block or the next block
    when bracketed or marked with one of heading_cls. A head in an open quotation is of the quoted
    text, or of the law where common.own_numbers says it of a comma, or where with those that follow
    it fills a gap of three or more in the heads outside. A head that skips numbers is of
    a quoted text with no opening mark, where the number that follows the last head's comes later
    and before its own next, or where the law's index does not have it."""
    heads = []
    numbers, index = _skip_index(blocks, heading_cls)
    blocks, numbers = _with_its_word(blocks, numbers)
    prev = first = held = quoted = None
    quote, i = 0, -1
    while i + 1 < len(blocks) or held and (held[1] or quote > 0):
        i += 1
        d, following = numbers[i] if i < len(blocks) else None, prev and (prev[0] + 1, 0, 0, 0)
        if i == len(blocks) or d and quote <= 0 and held and (
                held[1] and d > numbers[held[0]] or _fills_gap(numbers[held[0]:i], prev[0], d[0])):
            i, quote, held = held[0] - 1, 0, None
            continue
        b = blocks[i]
        if d and quote > 0:
            other = prev and quoted not in (0, prev[0])
            if d == following or other and prev < d < following:
                held = (i, other) if not held or other and not held[1] else held
            quoted = d[0]
        elif d:
            if heads and d <= prev and (d == first or len(heads) >= 3) and _index_like(blocks, heads, i) and _come_again(numbers, heads, i):
                heads, prev, held = [], None, None  # the heads so far were an index ("Indice": one line per article)
            if prev is None or d > prev:
                after = prev and d > following and [n for n in numbers[i + 1:] if n in (following, (d[0] + 1, 0, 0, 0))]
                if after and after[0] == following or prev and d > following and index and d not in index or heads and _commi_go_on(blocks, heads[-1][0], i):
                    continue
                if not heads:
                    first = d
                heads.append((i, *art_head(b["t"])))
                prev, quote, held = (several(b["t"])[1], 0, 0, 0) if several(b["t"]) else d, 0, None
                continue
        if heads and (quote > 0 or not art_head(b["t"])):  # quotations matter inside articles only
            quote += _quote_balance(b["t"])                # (a title, an index line may leave one open)
            starts = common.quoted_number(b["t"], common.QUOTED_HEAD) if quote > 0 else None
            quoted = quoted if starts is None and quote > 0 else starts
    if not heads:
        return blocks, []
    pre = blocks[:heads[0][0]]
    arts = []
    for k, (i, label, rest) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else len(blocks)
        body, after = cut_structure(blocks[i + 1:end])
        head_t = blocks[i]["t"]
        many = several(head_t)
        if many:
            words = [{**blocks[i], "t": many[2]}] if many[2] else []
            for n in range(many[0], many[1] + 1):
                a = article(str(n), f"Art. {n}", "", copy.deepcopy(words + body))
                if head_t.lstrip().startswith("["):
                    a["_open"] = True
                    bracketed(a, [], True)
                arts.append(a)
            if after:
                arts[-1]["_after"] = after
            continue
        printed_m = ART_HEAD.match(head_t)
        printed = head_t[:printed_m.end()].strip().lstrip("[ ").rstrip("-–—:").strip()
        opened = head_t.lstrip().startswith("[") and head_t.count("[") > head_t.count("]")
        heading = rest.lstrip("] ").strip() if head_t.lstrip().startswith("[") else rest
        mk = _MARKS_AT_THE_END.search(heading)
        if mk:
            printed += " " + mk.group(0).strip()  # note markers on the head: notes on the article
            heading = heading[:mk.start()].strip()
        body = with_points(body)
        if not heading and body and not OMISSIS.match(body[0]["t"]) and not COMMA_HEAD.match(body[0]["t"].lstrip("«“")) \
                and (re.match(r"^[\(\[«“].*[\)\]»”]\.?$", body[0]["t"])
                     or (heading_cls and body[0]["cls"] in heading_cls)):
            heading = body[0]["t"]
            body = body[1:]
        elif not heading and len(body) > 1 and not COMMA_HEAD.match(body[0]["t"]) \
                and re.match(r"^\s*\[?\s*1\s*\.", body[1]["t"]) and COMMA_HEAD.match(body[1]["t"]) \
                and len(body[0]["t"]) < 300 and not body[0]["t"].rstrip().endswith((":", ";")) \
                and not NOTE_ITEM.match(body[0]["t"]):
            heading = body[0]["t"]  # an unbracketed heading line before comma 1
            body = body[1:]
        more = heading_lines(heading, body)
        heading = " ".join([heading, *(b["t"].strip() for b in body[:more])]).strip()
        body = body[more:]
        mk = _MARKS_AT_THE_END.search(heading)
        if mk and heading[:mk.start()].strip():
            printed += " " + mk.group(0).strip()
            heading = heading[:mk.start()].strip()
        if re.match(r"^\(.*\)\.?$", heading) and heading.count("(") == 1 and not _MARKS_AT_THE_END.match(heading):
            heading = heading.strip(".")[1:-1].strip()
        elif re.match(r"^\[[^\[\]]*\]\.?$", heading):
            heading = heading.strip(".")[1:-1].strip()  # "[Rubrica]": the heading of a repealed article
        allegati = []
        if k + 1 == len(heads):
            j0 = next((j for j, b in enumerate(body) if j > 0 and ALLEGATO.match(b["t"])), None)
            if j0 is not None:
                for b in body[j0:]:
                    if ALLEGATO.match(b["t"]):
                        allegati.append((b["t"].strip(), []))
                    else:
                        allegati[-1][1].append(b)
                body = body[:j0]
        if cut_formula and k + 1 == len(heads):
            for j, b in enumerate(body):
                if j > 0 and (FORMULA.match(b["t"]) or NOTES_HEAD.match(b["t"])):
                    body = body[:j]
                    break
        body, local, orphans = _inline_notes(printed + " " + heading, body)
        a = article(label, printed, heading, body)
        if local:
            a["_notes"] = local
        if orphans:
            a["notes"] = orphans
        if allegati:
            a["_allegati"] = allegati
        if after:
            a["_after"] = after
        if opened:
            a["_open"] = True
        if not a.get("x"):
            bracketed(a, [], opened)
        arts.append(a)
    return pre, arts


# ---------------------------------------------------------------------------------------------
# output

def write_model(region: str, laws: list, dest: str = None) -> str:
    dest = dest or os.path.join(ROOT, "data", "model", "regions")
    os.makedirs(dest, exist_ok=True)
    path = os.path.join(dest, f"{region}.jsonl.gz")
    laws = sorted(right_acts(laws), key=lambda x: (x["kind"], x["date"] or "", _numkey(x["number"])))
    for law in laws:
        for part in law_once(law)["parts"]:
            seen = {}
            for a in part["articles"]:
                for k in [k for k in a if k.startswith("_")]:
                    del a[k]
                seen[a["e"]] = seen.get(a["e"], 0) + 1
                if seen[a["e"]] > 1:  # two versions of an article on the page: ids stay unique
                    a["e"] = f"{a['e']}_{seen[a['e']]}"
    with gzip.open(path + ".part", "wt", encoding="utf-8") as f:
        for law in laws:
            f.write(put_right(json.dumps(law, ensure_ascii=False, separators=(",", ":"))) + "\n")
    os.replace(path + ".part", path)
    return path


def _numkey(n):
    m = re.match(r"(\d+)", str(n or ""))
    return (int(m.group(1)) if m else 0, str(n))


def law_key(kind: str, region: str, date: str, number) -> str:
    return f"{kind}.{region}:{date};{number}"


def fetch_log_summary(region: str) -> dict:
    """Totals of the fetch log: requests, bytes, statuses."""
    path = os.path.join(RAW, region, "fetch-log.jsonl")
    out = {"requests": 0, "bytes": 0, "statuses": {}, "first": None, "last": None}
    if not os.path.exists(path):
        return out
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            out["requests"] += 1
            out["bytes"] += r.get("bytes", 0)
            k = str(r.get("status"))
            out["statuses"][k] = out["statuses"].get(k, 0) + 1
            out["first"] = out["first"] or r["t"]
            out["last"] = r["t"]
    return out


def it_date(s: str):
    """"28 dicembre 2020" / "28/12/2020" / "1° febbraio 1980" -> "2020-12-28", or None."""
    s = s.strip().lower().replace("°", "").replace("º", "")
    m = re.match(r"^(\d{1,2})[/\.\-](\d{1,2})[/\.\-](\d{4})$", s)
    if m:
        return f"{int(m.group(3)):04d}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    m = re.match(r"^(\d{1,2})\s+([a-z]+)\s+(\d{4})$", s)
    if m and (m.group(2) in MONTHS or m.group(2) in MISSPELT):
        mo = MONTHS.get(m.group(2)) or MISSPELT[m.group(2)]
        return f"{int(m.group(3)):04d}-{mo:02d}-{int(m.group(1)):02d}"
    return None


# month names misspelt in the sources ("27 febbario 1975")
MISSPELT = {"febbario": 2, "febraio": 2, "gennnaio": 1, "setembre": 9, "settmbre": 9, "ottobere": 10, "dicemre": 12}
MONTHS = {"gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4, "maggio": 5, "giugno": 6, "luglio": 7,
          "agosto": 8, "settembre": 9, "ottobre": 10, "novembre": 11, "dicembre": 12}
