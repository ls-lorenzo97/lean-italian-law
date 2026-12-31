"""Shared pieces for the Centre-South regional converters (Lazio, Abruzzo, Molise, Campania, Puglia).

Fetching: one request at a time per site, a pause of at least one second, the project's
User-Agent, resume from the files already on disk. A refusal (403, a WAF block page, a CAPTCHA,
a login) is recorded and never worked around; TLS is always verified.

Converting: the banche dati of these regions publish each law as an HTML page. The helpers below
turn a page's text into the common regional model (docs/regions.md; the same shape as
tools/state/parse.py): articles with designation, heading and commi, references as the source
marks them, repeal stubs flagged.
"""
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
# "Art. 1", "Art. 16 bis", "Articolo 3-ter.", "ART. 2 -", "Art.1", "Articolo unico"
ART_HEAD = re.compile(
    rf"^\s*(?:\[\s*)?(?:Art(?:icolo|\s*\.|\s))\s*(\d+(?:[\s\-]*(?:{_LAT})\b)?(?:\.\d+)?|unico|UNICO)"
    r"\s*[\.\-–—:]?\s*", re.I)
COMMA_HEAD = re.compile(rf"^\s*(?:\[\s*)?(\d+)(?:[\s\-]*({_LAT}))?\s*\.(?:\s+|(?=[A-Z«\"“(]))", re.I)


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
    label = re.sub(r"\s+", " ", m.group(1)).strip()
    rest = text[m.end():].strip()
    return label, rest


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
    blocks = _join_numbers(blocks)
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


def bracketed(a: dict, notes: list = (), opened: bool = False) -> None:
    """Some banche dati keep repealed text in square brackets, with a note ("Articolo soppresso
    dalla l.r. 5/2010, art. 11"): a comma wholly in brackets is repealed, and so is an article
    whose every comma is, or an article left without text whose note says it is gone. notes are
    the article's notes (they are not stored here: apply_notes does that)."""
    depth = 1 if opened else 0
    for c in a["c"]:
        t = c["t"].strip()
        start_in = depth > 0 or t.startswith("[")
        depth += t.count("[") - t.count("]")
        if t and start_in and (t.endswith("]") or depth > 0):
            c["x"] = True
        elif not t and any(GONE.search(n) for n in c.get("notes", [])):
            c["x"] = True
        depth = max(depth, 0)
    gone = [n for n in notes if GONE.search(n)]
    texts = [c for c in a["c"] if c["t"].strip()]
    if not texts and gone:
        a["x"] = True
        a["note"] = " ".join(gone)[:400]
    elif a["c"] and all(c.get("x") for c in a["c"]):
        a["x"] = True
        a["note"] = (" ".join(gone) or " ".join(notes))[:400] or a["c"][0]["t"][:400]


# the closing formula of a law and what follows it: not part of any article
FORMULA = re.compile(
    r"^\W*(?:La\s+presente\s+legge(?:\s+regionale)?\s+(?:sar[àa]|sara'|verr[àa]|verra'|viene|è|e')\s+pubblicat"
    r"|Il\s+presente\s+regolamento\s+(?:sar[àa]|sara'|verr[àa]|verra'|viene|è|e')\s+pubblicat"
    r"|[ÈE]['’]?\s+fatto\s+obbligo|Data\s+(?:a|in)\s+[A-Z]|Formula\s+Finale)", re.I)


NOTES_HEAD = re.compile(r"^\W*(?:Note|NOTE|Nota|NOTA|Note redazionali|Note all'articolo \S+)\s*:?\s*$")
NOTE_ITEM = re.compile(r"^\((\d+[a-z]?|[a-z])\)\s*(.+)$", re.S)
_MARK = re.compile(r"\s?\((\d+[a-z]?|[a-z])\)(?=\s|$|[.;,:\]\)»”\"])")
GONE = re.compile(r"\b(?:abrogat|soppress|illegittimit[àa] costituzionale|cessat[oa] di avere (?:efficacia|vigore))", re.I)


def notes_start(blocks: list) -> int:
    """Where the notes at the end of a page start: a "Note" line, or else a closing run of
    paragraphs that all open with a note number, from "(1)"; len(blocks) if there are none."""
    i = next((i for i, b in enumerate(blocks) if NOTES_HEAD.match(b["t"])), None)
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
        elif cur:
            out[cur] += "\n" + b["t"]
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
        if every and not a.get("x"):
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


def _skip_index(blocks: list, numbers: list) -> list:
    """numbers without those of an index: the heads after a line "Sommario" or "Indice", up to the
    first of them again, with no numbered comma among them."""
    i = next((i for i, n in enumerate(numbers) if n), 0)
    j = next((j for j in range(i + 1, len(numbers)) if numbers[j] == numbers[i]), 0)
    if not j or not any(_INDEX.match(b["t"]) for b in blocks[:i]) or any(COMMA_HEAD.match(b["t"]) for b in blocks[i:j]):
        return numbers
    return [None] * j + numbers[j:]


def _cut_structure(body: list) -> tuple:
    """Split off the headings of the next Capo/Titolo/Sezione that close an article's body:
    (body, heading blocks)."""
    for j, b in enumerate(body):
        if STRUCT.match(b["t"]) and all(len(x["t"]) < 400 and not COMMA_HEAD.match(x["t"]) for x in body[j:]):
            return body[:j], body[j:]
    return body, []


STRUCT_GONE = re.compile(r"\b(?:titolo|capo|sezione|parte|libro)\b[^.;]{0,160}?\b(?:abrogat|soppress)", re.I)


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
            nums = [m.group(1) for b in seg[:2] for m in mark.finditer(b["t"]) if m.group(1) in notes]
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
                b.setdefault("note", note)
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


def _inline_notes(head: str, body: list) -> tuple:
    """Notes printed inside an article, after the text they annotate ("(1) Articolo abrogato
    dall'articolo 1, comma 47 della legge regionale 29 dicembre 2018, n. 60."): a paragraph that
    opens with a marker already seen in the article, or, closing the article, one that reads as
    an editorial note although its marker is missing from the text.
    (body without them, {"1": text}, [notes with no marker in the text])."""
    seen = {m.group(1) for m in _MARK.finditer(head)}
    keep, notes, orphans = [], {}, []
    for i, b in enumerate(body):
        m = NOTE_ITEM.match(b["t"])
        if m and m.group(1) in seen:
            k = m.group(1)
            notes[k] = (notes[k] + "\n" + m.group(2).strip()) if k in notes else m.group(2).strip()
            continue
        if m and NOTE_LIKE.match(m.group(2)) and all(NOTE_ITEM.match(x["t"]) for x in body[i:]):
            orphans.append(m.group(2).strip())
            continue
        seen.update(x.group(1) for x in _MARK.finditer(b["t"]))
        keep.append(b)
    return keep, notes, orphans


def _number_of_head(b: dict, heading_cls) -> tuple:
    """The number of the article that a block is the head of, None for another block."""
    h = art_head(b["t"])
    if not h:
        return None
    label, rest = h
    short = len(rest) <= 3 or re.match(r"^[\(\[«“\"].*[\)\]»”\"]\.?$", rest) \
        or (len(rest) < 300 and not re.search(r"[.;:]\s*$", rest) and not COMMA_HEAD.match(rest)) \
        or b["cls"] in heading_cls
    return (0, 0, 0, 0) if label.lower() == "unico" else short and desig_of(label) and tuple(desig_of(label)) or None


def _fills_gap(hidden: list, last: int, following: int) -> bool:
    """Among the hidden numbers are the three or more that lack between the last one and the following."""
    n = last
    for d in hidden:
        n += bool(d) and d[0] == n + 1
    return n - last >= 3 and following == n + 1


_RULE = re.compile(r"\b(?:è|sono|si|sarà|saranno|viene|vengono|deve|devono|può|possono|(?:sostituit|abrogat|aggiunt|inserit|soppress)[oaie]"
                   r"|omissis)\b|\b(?:e|puo|sara)['’](?!\w)", re.I)
_POINT = re.compile(r"^\W*(?:[a-z]{1,2}\s?\)|[A-Z]\s?[)–-]\s|1\s+[A-ZÀ-Ý])")  # "a) i comuni", "A - Fascia protetta", "1 Requisiti"
_HEAD_MARK = re.compile(r"^\(\d[\da-z.]*\)$")


def heading_lines(heading: str, body: list) -> int:
    """How many blocks between "Art. N" and comma 1 are the heading, or go on with it, where the
    source breaks it on more lines: all of them, when they are in brackets from the first to the
    last ("(Modifiche all'articolo 13", "della l.r. 25/1996)"), or are short, with no list and none
    of the words of a rule ("La l.r. 2/1990 è abrogata."). None, where the number and the heading of
    the next article are among them ("255", "(Capitoli)")."""
    n = next((i for i, b in enumerate(body) if _number_of_block(b)), 0)
    text = " ".join(b["t"].strip() for b in body[:n])
    if not n or not re.match(r"^\s*\[?\s*1\s*\.", body[n]["t"]) or OMISSIS.match(text) or NOTE_ITEM.match(text) \
            or not re.match(r"(?!\W*giurisprudenza).*[^\W\d_]{2}", text, re.I) or any(ART_HEAD.match(b["t"]) for b in body[:n]) \
            or re.search(r"^\W*\d+\W*\n\s*\(", "\n".join(b["t"] for b in body[:n]), re.M):
        return 0
    if (not heading or _HEAD_MARK.match(heading)) and re.match(r"^\(.*\)\.?$", text) and text.count("(") == text.count(")"):
        return n
    rule = len(text) >= 400 or _RULE.search(text) or any(b["t"].rstrip().endswith((":", ";")) or _POINT.match(b["t"]) for b in body[:n])
    return 0 if rule or text.endswith(",") else n


def articles_from_blocks(blocks: list, heading_cls=(), cut_formula=True) -> tuple:
    """Split a law's blocks into (preamble blocks, articles). An article head is a block that
    is only "Art. N" (with, at most, its heading in brackets or after a dash), whose number
    comes after the previous head's; the heading is the rest of that block or the next block
    when bracketed or marked with one of heading_cls. A head in an open quotation is of the quoted
    text, or of the law where common.own_numbers says it of a comma, or where with those that follow
    it fills a gap of three or more in the heads outside. A head that skips numbers is of
    a quoted text with no opening mark, where the number that follows the last head's comes later
    and before its own next."""
    heads = []
    numbers = _skip_index(blocks, [_number_of_head(b, heading_cls) for b in blocks])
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
            if heads and d <= prev and (d == first or len(heads) >= 3) and _index_like(blocks, heads, i):
                heads, prev, held = [], None, None  # the heads so far were an index ("Indice": one line per article)
            if prev is None or d > prev:
                after = prev and d > following and [n for n in numbers[i + 1:] if n in (following, (d[0] + 1, 0, 0, 0))]
                if after and after[0] == following:
                    continue
                if not heads:
                    first = d
                heads.append((i, *art_head(b["t"])))
                prev, quote, held = d, 0, None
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
        body, after = _cut_structure(blocks[i + 1:end])
        head_t = blocks[i]["t"]
        printed_m = ART_HEAD.match(head_t)
        printed = head_t[:printed_m.end()].strip().lstrip("[ ").rstrip("-–—:").strip()
        opened = head_t.lstrip().startswith("[") and head_t.count("[") > head_t.count("]")
        heading = rest.lstrip("] ").strip() if head_t.lstrip().startswith("[") else rest
        mk = re.search(r"(?:\s*\(\d+\))+\s*$", heading)
        if mk and not re.match(r"^\(\d+\)$", heading[:mk.start()].strip() or "x"):
            printed += " " + mk.group(0).strip()  # note markers on the head: notes on the article
            heading = heading[:mk.start()].strip()
        if not heading and body and not OMISSIS.match(body[0]["t"]) \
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
        mk = re.search(r"(?:\s*\(\d+\))+\s*$", heading)
        if mk and heading[:mk.start()].strip():
            printed += " " + mk.group(0).strip()
            heading = heading[:mk.start()].strip()
        if re.match(r"^\(.*\)\.?$", heading) and heading.count("(") == 1 and not re.match(r"^\(\d+\)$", heading):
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
    laws = sorted(laws, key=lambda x: (x["kind"], x["date"] or "", _numkey(x["number"])))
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
