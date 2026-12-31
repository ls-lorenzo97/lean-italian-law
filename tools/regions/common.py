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
from signs import put_right  # noqa: E402
from regions.region_keys import right_acts  # noqa: E402
from desig import LATIN_RE, parse_desig  # noqa: E402

RAW = os.path.join(ROOT, "data", "raw", "regions")
MODEL = os.path.join(ROOT, "data", "model", "regions")
UA = "lean-italian-law/0.3 (open-data research)"


def quote_marks(t: str) -> tuple:
    """How many quotations a text opens more than it closes, “...” and «...», and how many " it has."""
    return t.count("“") - t.count("”"), t.count("«") - t.count("»"), t.count('"')


_LAT = LATIN_RE if isinstance(LATIN_RE, str) else LATIN_RE.pattern
# a quoted text that starts with a comma ("4. Agli"), or with the number of an article or of a part
QUOTED_COMMA = re.compile(rf"\s*(?:\d+(?:[\s-]*(?:{_LAT})\b)?[\s.]*\(|(\d{{1,3}})(?![\d.]*\d)"
                          r"|(?:art|articolo|capo|titolo|sezione|parte|allegato)\b)", re.I)
# "Art. 5 bis (Titolo). - 1. Gli", "7-bis - 1. La": an article whose first comma is on the line of its number
QUOTED_FIRST = re.compile(r"\W*(?:art(?:icolo|\s*\.)?\s*\d[^\n]*?[).]\s*[-–—]?"
                          rf"|\d+(?:[\s-]*(?:{_LAT})\b)?[\s.]*(?:\([^)]*\)[\s.]*)?[-–—])\s*1\s*\.", re.I)
QUOTED_HEAD = re.compile(r"\s*(?:art(?:icolo|\s*\.)?\s*(\d+)|(?:capo|titolo|sezione|parte)\b)", re.I)


QUOTED_ARTICLE = re.compile(r"\s*art(?:icolo|\s*\.)?\s*\d", re.I)  # any number may follow the head of a second quoted article
_STRAIGHT_OPENS = re.compile(r"(?<![^\s(:])\"(?=\w)")  # in "1. La "Terra Italia" gestisce": the first and the second


def quoted_number(t: str, starts):
    """The number that a quotation left open by a text starts with ("“4. Agli oneri": 4), 0 where any
    number may follow (the quotation starts with the next block, or with "Art. 5" or "Capo II" for a comma), None
    where it starts with other words."""
    opened = []
    for m in re.finditer("[“«”»\"]", t):
        if m[0] in "“«" or m[0] == '"' and (not opened or t[opened[-1] - 1] != '"' or _STRAIGHT_OPENS.match(t, m.start())):
            opened.append(m.end())
        elif opened:
            opened.pop()
    if opened and not t[opened[-1]:].strip() and re.search(r"(?:^|:)\s*$", t[:opened[-1] - 1]):
        return 0
    return next((int(m[1] or 0) for m in (starts.match(t, p) for p in reversed(opened)) if m), None)


_NEW_TEXT = r"(?:sostitu|inseri|aggiun|modific|introdo)"
AMENDS = re.compile(rf"\b(?:{_NEW_TEXT}\w*[^\n]*(?:\bseguent[ei]\b|:)|cos[iì]['’]?\s+(?:{_NEW_TEXT}|costituit))", re.I)
# "è sostituito dal seguente: «", or with the head of the quoted article before the mark
QUOTES = re.compile(rf"(?:{AMENDS.pattern})[^\n:]*:?(?:\s*\n\s*art[^\n]*)?\s*[“«\"]", re.I)
AT_END = re.compile(r"[”»\"][\s.;,”»\"]*$")
_TERM_AT_END = re.compile(r"(?:“[^“”«»\".;:]*”|«[^“”«»\".;:]*»)[\s.;,]*$")  # "in due classi, «classe A» e «classe B»."


def _names(clause: str, n: tuple) -> bool:
    """The clause before a quotation names the quoted comma ("I commi 1 e 4 sono così modificati:")."""
    return bool(re.match(rf"[^“«\"\n]*\bcommi\b[^“«\"\n]*\b{n[0]}\b[^“«\"\n]*{_NEW_TEXT}", clause, re.I))


def still_quoted(numbers: list, texts: list, own: int, held: int, other: bool) -> bool:
    """The commi from the block held to the last of an article are of the text that the comma of the
    block own quotes ("è sostituito dal seguente: «Art. 5"), with no mark that closes it in between:
    - they go on from the quoted numbers (not other), and nothing says that the quotation ended: the
      text before them does not end with a mark, and the first of them does not amend a text; or
    - the last of them, which quotes no text itself, ends with a mark that no mark in them opens."""
    if not QUOTES.search("\n".join(texts[own:held])):
        return False
    if not other and (not AT_END.search(texts[held - 1]) or _TERM_AT_END.search(texts[held - 1])) and not AMENDS.search(texts[held]):
        return True
    last = held
    for i in range(held + 1, len(numbers)):
        last = i if numbers[i] and numbers[i] > numbers[last] else last
    for i in range(last, len(numbers)):
        end = AT_END.search(texts[i])
        single, double, straight = quote_marks("\n".join(texts[held:i + 1]))
        if end and (single < 0 or double < 0 or straight % 2 and '"' in end[0]):
            return not AMENDS.search("\n".join(texts[last:i + 1]))
    return False


def own_numbers(numbers: list, texts: list, is_open, admits=lambda last, n: True, starts=QUOTED_COMMA) -> list:
    """The blocks of an article that start one of its commi, by index; or, with starts=QUOTED_HEAD,
    the blocks of a law that start its articles. numbers: (4, 0) for a block that opens with "4.",
    (4, 2) with "4 bis.", None for the others; is_open(*quote_marks): a quotation is open;
    admits(last, number): a number that may come after the last one.
    A number in an open quotation is of the quoted text, unless it follows the last one outside and
    - the quotation is never closed ("“4. Agli oneri ... accantonamenti”.", with a mark too few), or
    - it does not go on from the quoted numbers, and no later number outside is the same (a mark too
      many closes the quotation further on).
    After such a quotation the numbers must grow: its text may go on with those of other articles.
    The commi that still_quoted finds, from the held one to the end of the article, are not taken."""
    own, marks, last, held, quoted, grow, i = [], (0, 0, 0), (0, 0), None, None, False, -1
    while i + 1 < len(numbers) or held and (held[1] or is_open(*marks)):
        i += 1
        n = numbers[i] if i < len(numbers) else None
        if (i == len(numbers) and own and starts is QUOTED_COMMA and not held[2]
                and still_quoted(numbers, texts, own[-1], held[0], held[1])):
            break
        if i == len(numbers) or n and held and held[1] and n > numbers[held[0]] and not is_open(*marks):
            i, marks, held, grow = held[0] - 1, (0, 0, 0), None, True
            continue
        if starts is QUOTED_COMMA and is_open(*marks) and (_names(texts[own[-1]], n) if n and own else QUOTED_ARTICLE.match(texts[i])):
            quoted = 0
        if n and is_open(*marks):
            other = quoted not in (0, last[0])
            if n == (last[0] + 1, 0) or other and last < n < (last[0] + 1, 0):
                held = (i, other, quoted not in (None, 0, last[0], n[0])) if not held or other and not held[1] else held
            quoted = n[0]
        elif n and admits(last, n) and (n > last or not grow):
            own.append(i)
            last, marks, held = n, (0, 0, 0), None
        marks = tuple(a + b for a, b in zip(marks, quote_marks(texts[i])))
        if is_open(*marks):
            first = quoted_number(texts[i], starts)
            quoted = 1 if starts is QUOTED_COMMA and QUOTED_FIRST.match(texts[i]) else quoted if first is None else first
        else:
            quoted, held = None, held if held and held[1] else None
    return own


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
    """"3", "gennaio", "1980" -> "1980-01-03"; None if the month is not a month. In figures it may keep its signs: "7", "-09-", "1992"."""
    m = MONTHS.get(month.lower()) or int(re.sub(r"\D", "", month) or 0)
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


_DOT_LATIN = re.compile(rf"(?<=\d)\.(?=\s?(?:{LATIN_RE})\b)", re.I)


def join_suffixes(t: str) -> str:
    """The citations of t with the second suffix of an article joined to the first, "36 ter 1" -> "36 ter.1" and
    "1 bis 1.10" -> "1 bis.1/10", and with no point before the first ("61.bis", as the regulations of Campania write):
    as long as t, so that its links keep their places."""
    t = _DOT_LATIN.sub(" ", t)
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
    acts = right_acts(acts)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for a in acts:
            f.write(put_right(json.dumps(law_once(a), ensure_ascii=False, separators=(",", ":"))) + "\n")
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
