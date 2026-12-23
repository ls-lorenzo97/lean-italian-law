"""What every regional converter shares: polite fetching, a small HTML tree, the common format.

The common format is the state one (tools/state/parse.py) plus the status of each law; it is
described in docs/regions.md. Standard library only, like the rest of tools/.
"""
import datetime as dt
import gzip
import hashlib
import html
import json
import os
import re
import sys
import urllib.request
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
from copies import law_once  # noqa: E402
from desig import LATIN_RE, parse_desig  # noqa: E402

RAW = os.path.join(ROOT, "data", "raw", "regions")
MODEL = os.path.join(ROOT, "data", "model", "regions")
UA = "lean-italian-law/0.3 (open-data research)"


def log(*a) -> None:
    print(dt.datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def get(url: str, timeout: int = 60) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as f:
        data = f.read()
        cs = f.headers.get_content_charset() or "utf-8"
    return data.decode(cs, "replace")


def read_gz(path: str) -> str:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return f.read()


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# --- dates and article numbers ---------------------------------------------------------------

MONTHS = {m: i + 1 for i, m in enumerate(
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}


def date_it(day: str, month: str, year: str) -> str | None:
    """"3", "gennaio", "1980" -> "1980-01-03"; None if the month is not a month."""
    m = MONTHS.get(month.lower())
    if not m:
        return None
    try:
        return dt.date(int(year), m, int(day.rstrip("°º"))).isoformat()
    except ValueError:
        return None


_ART_LABEL = re.compile(r"^\s*Art(?:icolo|\.)?\s*(.*?)\s*\.?\s*$", re.I)


def desig(label: str):
    """"Art. 16 bis" -> [16, 2, 0, 0]; None if unreadable ("Art. unico" is article 1)."""
    m = _ART_LABEL.match(label)
    s = (m.group(1) if m else label).strip()
    if re.fullmatch(r"unico", s, re.I):
        return [1, 0, 0, 0]
    try:
        return list(parse_desig(s))
    except (ValueError, KeyError):
        return None


# "Art. 36 ter 1", "Art. 1 bis 1.10": an article put in between "36 ter" and "36 quater", with its second suffix written
# apart (Trento, Toscana). Written "36 ter.1", tools/desig.py and tools/cite.py read it
_SUFFIXED = rf"\d+[ \xa0\-]*(?:{LATIN_RE})\b"
_TWO = re.compile(rf"(\d+[ \xa0\-]*(?:{LATIN_RE}))[ \xa0]?(\d{{1,2}})(?:\.(\d{{1,2}}))?", re.I)
_ITEM = rf"\d+(?:[ \xa0\-]*(?:{LATIN_RE})\b(?:\.\d+(?:/\d+)?)?)?"
# cited: not the ordinal of a comma ("5 bis 1 comma"), a list with a comma left out ("8 bis 9, 10", "14 quater 14 quinquies"),
# or, after a heading, the number of its first comma ("Art. 68-bis 1. Il servizio ...")
_CITED_TWO = re.compile(rf"((?P<art>articol[oi]|\bartt?\.)\s*(?:{_ITEM}\s*(?:,|\be\b|\bed\b|\bo\b)\s*)*{_SUFFIXED})[ \xa0]([1-8])(?:\.(\d{{1,2}}))?"
                        rf"(?![\d/°ºª]|\s+\d|\s+(?:{LATIN_RE})\b|\s*comm[ai]\b(?!\s+\d))(?P<dot>\.\s)?", re.I)


def join_suffixes(t: str) -> str:
    """The citations of t with the second suffix of an article joined to the first, "36 ter 1" -> "36 ter.1" and
    "1 bis 1.10" -> "1 bis.1/10": as long as t, so that its links keep their places."""
    def joined(m):
        if m["dot"] and m["art"] == "Art.":
            return m[0]
        return f"{m[1]}.{m[3]}" + (f"/{m[4]}" if m[4] else "") + (m["dot"] or "")
    while (u := _CITED_TWO.sub(joined, t)) != t:
        t = u
    return t


def desig_of(art: dict):
    """The number of a parsed article, from its heading where that has two suffixes."""
    two = _TWO.fullmatch(_ART_LABEL.sub(r"\1", art.get("n") or "").strip())
    return desig(f"{two[1]}.{two[2]}" + (f"/{two[3]}" if two[3] else "")) if two else art.get("d")


# --- a small HTML tree -----------------------------------------------------------------------

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}


class Node:
    __slots__ = ("tag", "attrs", "kids", "parent")

    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.kids, self.parent = tag, dict(attrs), [], parent

    def cls(self) -> str:
        return self.attrs.get("class") or ""

    def has(self, c: str) -> bool:
        return c in self.cls().split()

    def find(self, pred):
        for n in self.walk():
            if pred(n):
                return n
        return None

    def walk(self):
        stack = [self]
        while stack:
            n = stack.pop()
            yield n
            stack.extend(k for k in reversed(n.kids) if isinstance(k, Node))


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {}, None)
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = Node(tag, [(k, v or "") for k, v in attrs], self.cur)
        self.cur.kids.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.kids.append(Node(tag, [(k, v or "") for k, v in attrs], self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not None and n.tag != tag:
            n = n.parent
        if n is not None and n.parent is not None:  # an end tag with no open match is ignored
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.kids.append(data)


def tree(text: str) -> Node:
    b = _Builder()
    b.feed(text)
    b.close()
    return b.root


class Text:
    """Plain text built piece by piece, with whitespace collapsed and the spans of links kept."""

    def __init__(self):
        self.parts, self.n, self.space, self.refs = [], 0, True, []

    def add(self, s: str) -> None:
        s = re.sub(r"\s+", " ", s)
        if self.space and s.startswith(" "):
            s = s[1:]
        if s:
            self.parts.append(s)
            self.n += len(s)
            self.space = s.endswith(" ")

    def gap(self) -> None:
        """A block ends: a new line, as Normattiva's texts have between paragraphs and list items
        (tools/state/refs.py reads lists by line)."""
        if not self.parts:
            return
        last = self.parts[-1]
        if last.endswith("\n"):
            return
        if last.endswith(" "):
            self.parts[-1] = last[:-1] + "\n"
        else:
            self.parts.append("\n")
            self.n += 1
        self.space = True

    def done(self) -> tuple:
        t = "".join(self.parts).rstrip()
        refs = []
        for s, e, h in self.refs:
            e = min(e, len(t))
            while s < e and t[s] == " ":
                s += 1
            while e > s and t[e - 1] == " ":
                e -= 1
            if s < e:
                refs.append([s, e, h])
        return t, refs


BLOCK = {"div", "p", "br", "li", "tr", "table", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6"}


def text_of(nodes, skip=lambda n: False, link=lambda n: None) -> tuple:
    """(text, refs) of a list of nodes and strings. skip(n) drops a node; link(n) gives the href
    to keep for an <a>, or None."""
    out = Text()

    def go(k):
        if isinstance(k, str):
            out.add(k)
            return
        if skip(k):
            return
        if k.tag in BLOCK:
            out.gap()
        href = link(k) if k.tag == "a" else None
        start = out.n
        for c in k.kids:
            go(c)
        if href:
            out.refs.append([start, out.n, href])
        if k.tag in BLOCK:
            out.gap()

    for k in nodes:
        go(k)
    return out.done()


def plain(frag) -> str:
    """The text of an HTML fragment (a string) or of a node."""
    if isinstance(frag, str):
        frag = tree(frag)
    return text_of([frag])[0]


# --- output ---------------------------------------------------------------------------------

def write_model(slug: str, acts: list) -> str:
    os.makedirs(MODEL, exist_ok=True)
    path = os.path.join(MODEL, f"{slug}.jsonl.gz")
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for a in acts:
            f.write(json.dumps(law_once(a), ensure_ascii=False, separators=(",", ":")) + "\n")
    log(path, len(acts), "acts")
    return path


def models() -> list:
    """The converted laws, one file per Region (not the findings written next to them)."""
    import glob
    return sorted(p for p in glob.glob(os.path.join(MODEL, "*.jsonl.gz"))
                  if not os.path.basename(p).startswith("findings"))


def private(name: str):
    """A copy of tools/state/<name>.py of its own, for a regional run to set its globals (paths,
    names) without touching the module the state pipeline and its tests import."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"regions_{name}", os.path.join(ROOT, "tools", "state", f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_model(slug: str) -> list:
    path = os.path.join(MODEL, f"{slug}.jsonl.gz")
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(l) for l in f]
