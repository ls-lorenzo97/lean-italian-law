"""The dates of a reference to dead text: when the citing words took effect and when the cited text ended.

  python3 -I tools/state/dates.py                       read what data/state-dates.json lacks
  python3 -I tools/state/dates.py --sample 300          a sample of the references not yet read
                                                        (seed 20261213 unless --seed)
  python3 -I tools/state/dates.py --list                only list the references it lacks
  python3 -I tools/state/dates.py --replay              decide every reference again from the committed
                                                        readings, with no request; exit 1 on any difference

timing (findings.py) compares the citing act's date with the date of the repealing act. That is the
day the citing act was made and the day the repealing act was signed; neither is the day a text took
effect, and the citing words may be younger than the act (a later act rewrote the comma). Normattiva
states both days on its article pages: each version of an article is "Testo in vigore dal ... al ...".
For each fault whose target names an article, this script reads on those pages:

  text_from     S: the first day of the citing article's present version
  words_from    the first day the cited words stand in the citing article, going back version by
                version while they stay (at most 10 versions)
  target_ended  the first day Normattiva no longer prints the cited article or comma
  timing_text   when the reference broke, judged on text_from: "born broken", "broken later",
                "same day" or "not yet in force" (the cited act was published but not in force)
  timing_words  the same, judged on words_from
  undated       why a date is empty

Normattiva dates a version per article, so S moves when any comma of the citing article changes;
words_from doesn't. D, the day the pages are asked for, is the day findings.csv's text was downloaded.

Reads the findings of the model (data/model/state/findings.jsonl.gz) or, when the model is not there,
the published ones (results/state/findings.csv). Writes data/state-dates.json, which findings.py reads:
every page read (address, day asked, the window it states, SHA-256, day read, what it showed) and, per
reference, the dates and the facts each page gave it. The pages are kept in data/raw/state/dates/ (not
committed; DATES_RAW names another folder). One request every 2 seconds; DATES_OFFLINE=1 forbids any;
DATES_USER_AGENT replaces the User-Agent. A refusal (403, 409, 429, 5xx, the site's block page or a
network error) stops the run with no retry; what was read before it is kept.

Source: Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca dello Stato, licenza CC BY 4.0.
"""
import argparse
import csv
import datetime as dt
import gzip
import hashlib
import html
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import findings  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
RAW = os.environ.get("DATES_RAW") or os.path.join(ROOT, "data", "raw", "state", "dates")
MODEL_FINDINGS = os.path.join(ROOT, "data", "model", "state", "findings.jsonl.gz")
PUBLISHED = os.path.join(ROOT, "results", "state", "findings.csv")
BASE = "https://www.normattiva.it/uri-res/N2Ls?"
UA = os.environ.get("DATES_USER_AGENT") or "Mozilla/5.0 (compatible; open-data research)"
GAP = 2.0
STEPS = 10
PRINTED = ("printed", "unlocated")
TIMING = {"ended_after_source": "broken later", "ended_before_source": "born broken",
          "ended_on_source_date": "same day", "printed_after_source": "not yet in force"}


class Refused(Exception):
    """Normattiva refused or failed: nothing is cached, and the run stops."""


# --- one page: what it states, from its bytes alone ---

def day(s: str) -> dt.date:
    if re.match(r"\d{4}-", s):
        return dt.date.fromisoformat(s)
    d, m, y = (int(p) for p in s.split("-"))
    return dt.date(y, m, d)


def _plain(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def norm_words(s: str) -> str:
    s = html.unescape(s).lower().replace("\u2019", "'").replace("\u00a0", " ")
    for a, b in (("à", "a'"), ("è", "e'"), ("é", "e'"), ("ì", "i'"), ("ò", "o'"), ("ù", "u'")):
        s = s.replace(a, b)
    return re.sub(r"\s+", "", s)


def read_page(body: bytes, article: str) -> dict:
    """The window an article page states ("Testo in vigore dal ... al ..."), its heading, and what it shows:
    printed, marker (the article is a repeal stub), other_article (the site answered with another
    article), not_yet (not yet in force on the day asked) or no_page."""
    t = body.decode("utf-8", "replace")
    j = t.find('<div class="bodyTesto">')
    k = t.find('<div class="d-flex justify-content-between', j)
    seg = t[j:k] if j >= 0 else ""
    # the notes quote other texts, with their own comma numbers and repeal markers (l. 349/1989 art. 2)
    n = seg.find('class="note-akn"')
    seg = seg[:seg.rfind("<", 0, n)] if n > 0 else seg
    head = re.search(r'<h2 class="article-num-akn" id="([^"]*)">([^<]*)</h2>', seg)
    text = _plain(seg)
    fr = re.search(r'id="artInizio"[^>]*>\s*(?:&nbsp;)?\s*([0-9]{1,2}-[0-9]{1,2}-[0-9]{4})', t)
    to = re.search(r'id="artFine"[^>]*>\s*(?:&nbsp;)?\s*([0-9]{1,2}-[0-9]{1,2}-[0-9]{4})', t)
    p = {"from": day(fr.group(1)).isoformat() if fr else None, "to": day(to.group(1)).isoformat() if to else None,
         "heading": head.group(2).strip() if head else None, "marker": None, "_text": text, "_html": seg}
    alnum = lambda s: re.sub(r"[^0-9a-z]", "", s.lower())  # noqa: E731
    if j < 0:
        p["state"] = "no_page"
    elif not head or alnum(head.group(1).replace("art_", "")) != alnum(article):
        p["state"] = "other_article"
    elif "NON ANCORA ESISTENTE O VIGENTE" in text:
        p["state"] = "not_yet"
    elif "art_abrogato-akn" in seg or re.match(
            r"^Art\S*\s*\S+\s*\W*(ARTICOLO|PROVVEDIMENTO)\s+(ABROGATO|SOPPRESSO)",
            _plain(seg[seg.find('<h2 class="article-num-akn"'):])):  # art. 1's page opens with the preamble
        p["state"] = "marker"
    else:
        p["state"] = "printed"
    if p["state"] == "marker":
        m = re.search(r"\(\(\s*(?:ARTICOLO|PROVVEDIMENTO)\s+(?:ABROGATO|SOPPRESSO)\s+(.*?)\)\)", text) or \
            re.search(r"(?:ARTICOLO|PROVVEDIMENTO)\s+(?:ABROGATO|SOPPRESSO)\s+[^.]*(?:\.\s*\d+)?", text)
        p["marker"] = m.group(0) if m else None
    if p["state"] == "printed":
        # an article whose every comma is marked keeps no text of its own: d.P.R. 616/1977 art. 82
        rest = seg.split("article-heading-akn", 1)[1].split("</div>", 1)[-1] if "article-heading-akn" in seg \
            else seg.split("</h2>")[-1]
        rest = _plain(rest)
        marks = re.findall(r"\(\(\s*COMMA\s+(?:ABROGATO|SOPPRESSO)[^)]*\)\)", rest)
        if marks and not re.search(r"[A-Za-z0-9]", re.sub(r"\(\([^)]*\)\)", "", rest)):
            p["state"] = "marker"
            p["marker"] = " ".join(dict.fromkeys(re.sub(r"\s+", " ", x) for x in marks))
    return p


def comma_state(p: dict, comma: str) -> tuple:
    """(state, marker) of a comma in an article page: printed, marker, absent, or unlocated when the page
    numbers no comma at all (older texts), so the comma can't be told apart from the article."""
    if not comma or p["state"] != "printed":
        return p["state"], p["marker"]
    num, _, suf = comma.partition("-")
    numpat = num + (r"\s*-?\s*" + suf if suf else "") + r"\s*\."
    marker = r"^\W*COMMA\s+(ABROGATO|SOPPRESSO)"
    h = p["_html"]
    for part in re.split(r'<span class="comma-num-akn">', h)[1:]:
        m = re.match(r"\s*" + numpat + r"\s*</span>", part)
        if m:
            rest = _plain(part[m.end():])
            if re.match(marker, rest):
                return "marker", rest[:rest.find("))") + 2] if "))" in rest else rest[:160]
            return "printed", None
    # the markup can miss a comma: an inserted "((1. ...))", or plain text after the last span
    m = re.search(r"(?:^|[\s(])" + numpat + r"\s", p["_text"])
    if not m:
        return ("absent" if "comma-num-akn" in h else "unlocated"), None
    return ("marker", None) if re.match(marker, p["_text"][m.end():m.end() + 60]) else ("printed", None)


# --- where the pages come from: Normattiva through a cache, or the committed readings ---

class Site:
    """Pages from Normattiva, kept in RAW; every call is logged as a reading of the reference."""

    def __init__(self, offline=False):
        self.offline, self.last, self.pages, self.log, self.requests = offline, 0.0, {}, [], 0

    def _get(self, url: str):
        os.makedirs(RAW, exist_ok=True)
        k = os.path.join(RAW, hashlib.sha256(url.encode()).hexdigest()[:32])
        if os.path.exists(k + ".json"):
            with open(k + ".json") as f:
                meta = json.load(f)
            with open(k + ".body", "rb") as f:
                return meta, f.read()
        if self.offline:
            raise Refused("offline and not kept: " + url)
        time.sleep(max(0.0, GAP - (time.time() - self.last)))
        self.requests += 1
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                status, body = r.status, r.read()
        except urllib.error.HTTPError as e:
            status, body = e.code, e.read()
        except OSError as e:
            raise Refused(f"{e!r} from {url}")
        self.last = time.time()
        if status in (403, 409, 429) or status >= 500 or b"bloccata dai sistemi di protezione" in body[:2000]:
            raise Refused(f"{status} from {url}")
        meta = {"url": url, "status": status, "retrieved": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "fingerprint": "sha256:" + hashlib.sha256(body).hexdigest()}
        with open(k + ".body", "wb") as f:
            f.write(body)
        with open(k + ".json", "w") as f:
            json.dump(meta, f, indent=1)
        return meta, body

    def read(self, urn, article, when, why):
        asked = when if when == "originale" else when.isoformat()
        url = BASE + urn + "~art" + article + ("@originale" if when == "originale" else "!vig=" + asked)
        if url not in self.pages:
            meta, body = self._get(url)
            p = read_page(body, article) if meta["status"] == 200 else {
                "from": None, "to": None, "heading": None, "marker": None, "_text": "", "_html": "", "state": "no_page"}
            p.update(url=url, asked=asked, status=meta["status"], sha256=meta["fingerprint"].split(":")[1],
                     read_on=meta["retrieved"][:10])
            self.pages[url] = p
        self.log.append({"url": url, "why": why})
        return self.pages[url]

    def comma(self, p, tc):
        st = comma_state(p, tc)
        self.log[self._last(p)].update(comma=st[0], comma_marker=st[1])
        return st

    def words(self, p, wn):
        got = p["state"] == "printed" and wn in norm_words(p["_text"])
        self.log[self._last(p)]["words"] = got
        return got

    def _last(self, p):
        return max(i for i, x in enumerate(self.log) if x["url"] == p["url"])


class Readings:
    """The same pages from data/state-dates.json: what each page stated, and what it gave this reference."""

    def __init__(self, pages: dict, reads: list):
        self.pages, self.reads = pages, reads
        self.log = []

    def _fact(self, url, k):
        return next(x[k] for x in reversed(self.reads) if x["url"] == url and k in x)

    def read(self, urn, article, when, why):
        url = BASE + urn + "~art" + article + ("@originale" if when == "originale" else "!vig=" + when.isoformat())
        self.log.append({"url": url, "why": why})
        return self.pages[url]

    def comma(self, p, tc):
        if not tc or p["state"] != "printed":
            return p["state"], p["marker"]
        return self._fact(p["url"], "comma"), self._fact(p["url"], "comma_marker")

    def words(self, p, wn):
        return self._fact(p["url"], "words")


# --- one reference: the dates ---

def classify(S, E, last_printed_from, printed_on_S):
    if last_printed_from and day(last_printed_from) <= S < E:
        return "ended_after_source"
    if S >= E:
        return "ended_on_source_date" if S == E else "ended_before_source"
    return "ended_after_source" if printed_on_S else "printed_after_source"


def walk_back(src, urn, article, start, holds):
    """From start, go back version by version while holds(page) is False. (page that holds or None, pages)."""
    pages, p = [start], start
    for _ in range(STEPS):
        if holds(p):
            return p, pages
        if not p["from"]:
            return None, pages
        p = src.read(urn, article, day(p["from"]) - dt.timedelta(days=1), "walk back")
        pages.append(p)
        if p["state"] in ("not_yet", "other_article", "no_page"):
            return None, pages
    return (p if holds(p) else None), pages


def date_of(ref: dict, src, D: dt.date) -> dict:
    """The dates of one reference. ref: citing_urn, citing_article, target_urn, target_article, comma (of the
    target, '' for the article) and words. src: Site or Readings."""
    cu, ca, tu, ta, tc = ref["citing_urn"], ref["citing_article"], ref["target_urn"], ref["target_article"], ref["comma"]
    out = dict.fromkeys(findings.DATE_COLUMNS)
    out["marker"] = None
    c = src.read(cu, ca, D, "citing on D")
    if c["state"] != "printed" or not c["from"]:
        out["undated"] = {"other_article": "citing article not served at its URN",
                          "not_yet": "citing article not in force on D"}.get(c["state"], "citing article not printed on D")
        return out
    S = day(c["from"])
    out["text_from"] = c["from"]
    wn = norm_words(ref["words"])
    words_reason = None
    if src.words(c, wn):
        w, p = c["from"], c
        for _ in range(STEPS):
            if not p["from"]:
                break
            prev = src.read(cu, ca, day(p["from"]) - dt.timedelta(days=1), "citing, walking back for the words")
            if not src.words(prev, wn):
                break
            w, p = prev["from"], prev
        else:
            w, words_reason = None, f"the words stand in {STEPS} versions walked back"
        out["words_from"] = w
    else:
        words_reason = "words not found in the citing article on D"

    t = src.read(tu, ta, D, "cited on D")
    st, _ = src.comma(t, tc)
    if st in PRINTED:
        out.update(text_from=None, words_from=None, undated="cited provision printed on D")
        return out
    if t["state"] in ("other_article", "no_page", "not_yet"):
        src.read(tu, ta, "originale", "cited, original text")
        out.update(text_from=None, words_from=None, undated="cited article shown neither on D nor in the original text")
        return out
    holds = lambda p: src.comma(p, tc)[0] in PRINTED  # noqa: E731
    found, pages = walk_back(src, tu, ta, t, holds)
    if found is None:
        out.update(text_from=None, words_from=None)
        if pages[-1]["state"] in ("not_yet", "other_article"):
            marked = [p for p in pages if p["state"] in ("printed", "marker") and src.comma(p, tc)[0] == "marker"]
            out["undated"] = ("ended before the first version Normattiva serves" if marked
                              else "no version prints the cited provision")
        else:
            out["undated"] = f"no version prints it in {STEPS} versions walked back"
        return out
    after = pages[pages.index(found) - 1]
    E = day(after["from"])
    out["target_ended"] = E.isoformat()
    out["marker"] = src.comma(after, tc)[1] or src.comma(t, tc)[1]

    def on(when, why):
        if when >= day(found["from"]):
            return classify(when, E, found["from"], None)
        return classify(when, E, found["from"], src.comma(src.read(tu, ta, when, why), tc)[0] in PRINTED)

    out["timing_text"] = TIMING[on(S, "cited on text_from")]
    if out["words_from"]:
        out["timing_words"] = TIMING[on(day(out["words_from"]), "cited on words_from")]
    else:
        out["undated"] = words_reason
    return out


# --- the run ---

def load_rows() -> list:
    if os.path.exists(MODEL_FINDINGS):
        with gzip.open(MODEL_FINDINGS, "rt", encoding="utf-8") as f:
            return [json.loads(line) for line in f]
    with open(PUBLISHED, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def words_of(context: str, number: str) -> str:
    """The cited words: from just before the target's number nearest character 160 of the context, whole
    words only (the published context starts 160 characters before the reference and keeps 240)."""
    hits = [m.start() for m in re.finditer(r"(?<![0-9])" + re.escape(number) + r"(?![0-9])", context)]
    if not hits:
        return context
    at = min(hits, key=lambda i: abs(i - 160))
    start = context.rfind(" ", 0, max(0, at - 40)) + 1 if at > 40 else 0
    end = len(context) if len(context) < 240 else context.rfind(" ") + 1 or len(context)
    return context[start:end].strip()


def references(rows: list) -> list:
    """[(key, reference)] for every finding with a key, in the order of the findings."""
    out = []
    for k, r in zip(findings.dates_keys(rows), rows):
        if not k:
            continue
        d, tc = findings._list(r["d"]), findings._list(r.get("target_comma"))
        out.append((k, {"citing_urn": "urn:nir:stato:" + r["citing"], "citing_article": findings._article(r["article"]),
                        "target_urn": "urn:nir:stato:" + r["target"], "target_article": findings._designation(d),
                        "comma": findings._comma(tc), "words": words_of(r.get("context") or "", str(d[0]))}))
    return out


def load() -> dict:
    if os.path.exists(findings.DATES):
        with open(findings.DATES, encoding="utf-8") as f:
            return json.load(f)
    return {"pages": [], "references": []}


def save(doc: dict, D: str) -> None:
    out = {
        "about": "For each fault whose target names an article: the day the citing article's present text took "
                 "effect (text_from), the first day the cited words stand in it (words_from), the first day "
                 "Normattiva no longer prints the cited provision (target_ended), and when the reference broke on "
                 "each of the two days. Read by tools/state/dates.py from Normattiva's article pages on D and "
                 "the versions before it. pages: every page read, with the window it states and its SHA-256. "
                 "references: per reference, the dates and what each page gave it. A page fetched on another "
                 "day can hash differently: the replay is from these readings.",
        "source": "Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca dello Stato, CC BY 4.0",
        "D": D,
        "pages": sorted(doc["pages"], key=lambda p: p["url"]),
        "references": sorted(doc["references"], key=lambda r: r["key"]),
    }
    with open(findings.DATES + ".tmp", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(findings.DATES + ".tmp", findings.DATES)


PAGE_FIELDS = ("url", "asked", "status", "from", "to", "sha256", "read_on", "state", "heading", "marker")


def replay(doc: dict, refs: dict) -> list:
    """Every committed reference decided again from the committed readings: [(key, column, file, replay)]."""
    pages = {p["url"]: dict(p, _text="", _html="") for p in doc["pages"]}
    D = dt.date.fromisoformat(doc["D"])
    bad = []
    for r in doc["references"]:
        got = date_of(refs[r["key"]], Readings(pages, r["reads"]), D)
        bad += [(r["key"], c, r.get(c), got[c]) for c in findings.DATE_COLUMNS + ("marker",) if r.get(c) != got[c]]
    return bad


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int)
    ap.add_argument("--seed", type=int, default=20261213)
    ap.add_argument("--on", help="D, the day the pages are asked for (default: the file's, else today)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--replay", action="store_true")
    a = ap.parse_args()
    doc = load()
    refs = references(load_rows())
    if a.replay:
        bad = replay(doc, dict(refs))
        print(len(doc["references"]), "references replayed,", len(bad), "differ")
        for b in bad[:20]:
            print(*b)
        sys.exit(1 if bad else 0)
    D = a.on or doc.get("D") or dt.date.today().isoformat()
    if doc.get("D") and doc["D"] != D:
        sys.exit(f"data/state-dates.json was read on D {doc['D']}, not {D}")
    have = {r["key"] for r in doc["references"]}
    todo = [x for x in refs if x[0] not in have]
    if a.sample:
        order = {k: i for i, (k, _) in enumerate(todo)}
        todo = sorted(random.Random(a.seed).sample(todo, min(a.sample, len(todo))), key=lambda x: order[x[0]])
    print(len(have), "references read,", len(todo), "to read, D", D)
    if a.list:
        for k, _ in todo:
            print(k)
        return
    site, kept = Site(offline=os.environ.get("DATES_OFFLINE") == "1"), {p["url"] for p in doc["pages"]}
    try:
        for i, (k, ref) in enumerate(todo):
            site.log = []
            got = date_of(ref, site, dt.date.fromisoformat(D))
            doc["references"].append(dict(key=k, **got, reads=site.log))
            for url in {x["url"] for x in site.log} - kept:
                doc["pages"].append({f: site.pages[url][f] for f in PAGE_FIELDS})
                kept.add(url)
            if i % 25 == 24 or i == len(todo) - 1:
                save(doc, D)
                print(i + 1, "/", len(todo), site.requests, "requests", flush=True)
    except Refused as e:
        save(doc, D)
        sys.exit(f"stopped after {site.requests} requests: {e}")


if __name__ == "__main__":
    main()
