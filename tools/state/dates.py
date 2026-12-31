"""The dates of a reference to dead text: when the citing words took effect and when the cited text ended.

  python3 -I tools/state/dates.py --replay              decide every reference again from the committed
                                                        readings, with no request; exit 1 on any difference
  python3 -I tools/state/dates.py --replay --write      the same, and write what changed into the readings:
                                                        a reference whose decision needs no new fact (a
                                                        rule of date_of changed, or a column the findings
                                                        now publish) is decided again with no request, and
                                                        lists the addresses its decision asks now; one
                                                        that needs a page is listed, left as it was, exit 1.
                                                        A reading whose row takes no dates now (its result
                                                        changed: the row may come back) is passed over by
                                                        both and counted; --write keeps it and its pages.
                                                        A reading whose key no row of the findings has (the
                                                        key moved) is counted apart and listed, both exit 1,
                                                        and --write keeps it as it is.
                                                        With nothing changed the files stay as they were,
                                                        byte for byte.
  python3 -I tools/state/dates.py --sample 300          read a sample of the references to read that
                                                        would ask pages (seed 20261213 unless --seed)
  python3 -I tools/state/dates.py --all                 read every reference to read
  python3 -I tools/state/dates.py --list                only list the references to read

A reference is to read when it is a fault and data/state-dates.jsonl has no reading of it, or has one that
asked no page where a page would be asked now. A reference to read may ask no page: its reading is then the
reason why. A reading made while its reference was a fault is kept, decided again and joined when the
reference is reported apart (another tier): the day the cited text ended is the same (#9).
A reading whose reason for asking no page became another reason is decided again by --replay --write.

With no option it refuses: reading every reference is tens of thousands of requests, and reproducing the
published file needs none, since findings.py reads the committed readings.

A page is asked only at an act's own address. The findings say in which text of the cited act the cited
article stands (target_part, #14; the key says it of the citing one), and references() takes it from them
(#25). An article in an annexed text is not read: Normattiva addresses an annexed text as "<act>:N~artA",
and that the model's ~annN is its :N is not shown. Where the tools placed the cited article in no text the
findings say why (unplaced, #30; place() in refs.py). "missing": no text of the act has the article, the act's
own address is the only one that could show it, and is asked. For the other reasons it is not read.
"ambiguous": it stands in several texts of the act, and the act's own address can answer with one that is not
cited. "annexed": it stands in a text annexed to the original of the act. "unknown": the tools take it for an article of a text they could not read or the model lacks, and where
Normattiva keeps that text is not known. "no articles": the model has no article of the act.
A reading that asked no page says why (unasked), and is made again once a page would be asked for it.
--list and the runs say how many of the references to read would ask pages; --sample draws from these only,
and --all also writes the reason of the others.
A findings file that has no target_part (made before #14) or no unplaced (before #30) stops every run.

timing (findings.py) compares the citing act's date with the date of the repealing act. That is the
day the citing act was made and the day the repealing act was signed; neither is the day a text took
effect, and the citing words may be younger than the act (a later act rewrote the comma). Where a reading
here gives target_ended, timing takes that day in place of the repealing act's date (#9). Normattiva
states both days on its article pages: each version of an article is "Testo in vigore dal ... al ...".
For each fault whose target names an article, this script reads on those pages:

  text_from     S: the first day of the citing article's present version
  words_from    the first day the cited words stand in the citing article, going back version by
                version while they stay (at most 10 versions)
  target_ended  the first day Normattiva no longer prints the cited article or comma
  timing_text   when the reference broke, judged on text_from: "born broken", "broken later",
                "same day" or "not printed on that day" (Normattiva does not print the cited provision
                on that day, before it ended: not yet in force, or another article at its address)
  timing_words  the same, judged on words_from
  undated       why a date is empty

Normattiva dates a version per article, so S moves when any comma of the citing article changes;
words_from doesn't. D, the day the pages are asked for, is the day findings.csv's text was downloaded.

Reads the findings of the model (data/model/state/findings.jsonl.gz) or, when the model is not there,
the published ones (results/state/findings.csv), and joins them by their key (findings.py, 'key'). Writes
data/state-dates.jsonl, which findings.py reads: one reference per line, sorted by key, with D, the dates
and the facts each page gave it; and data/state-dates-pages.jsonl: one page per line, sorted by address,
with the day asked, the window it states, SHA-256, the day read and what it showed. A page fetched on
another day can hash differently: --replay decides from these readings. It checks the decision (date_of)
from the stored facts, the words asked and the addresses asked; it does not check the reading of a page
(read_page, comma_state, norm_words), which needs the pages again. With comma_state made to say 'absent'
for every comma, or with findings._comma made to ask the next comma, it still says 0 differ. The pages
are kept in data/raw/state/dates/ (not committed; DATES_RAW names another folder). One request every 2 seconds;
DATES_OFFLINE=1 forbids any; DATES_USER_AGENT replaces the User-Agent. A refusal (403, 409, 429, 5xx,
the site's block page or a network error) stops the run with no retry; what was read before it is kept.

Source: Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca dello Stato, licenza CC BY 4.0.
"""
import argparse
import csv
import datetime as dt
import gzip
import hashlib
import html
import http.client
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
from signs import put_right  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
RAW = os.environ.get("DATES_RAW") or os.path.join(ROOT, "data", "raw", "state", "dates")
MODEL_FINDINGS = os.path.join(ROOT, "data", "model", "state", "findings.jsonl.gz")
PUBLISHED = os.path.join(ROOT, "results", "state", "findings.csv")
BASE = "https://www.normattiva.it/uri-res/N2Ls?"
UA = os.environ.get("DATES_USER_AGENT") or "Mozilla/5.0 (compatible; open-data research)"
GAP = 2.0
STEPS = 10
PRINTED = ("printed", "unlocated")
# the notes are in capitals; a run of capitals, digits and punctuation can't take in the lower-case text of a comma
_CAPS = r"[A-Z0-9 .,;:'\u2019/-]"
_CONFIRMED = _CAPS + r"{0,200}?HA\s+CONFERMATO\s+L['\u2019]\s*ABROGAZIONE\s+DEL\s+PRESENTE\s+"
# a note ends at the number of the act it names; capitals after it ("N. 720. TABELLA A") are the text's
_COMMA_NOTE = r"COMMA\s+(?:ABROGATO|SOPPRESSO)(?:" + _CAPS + r"*?N\.\s*\d+|" + _CAPS + "*)"
TIMING = {"ended_after_source": "broken later", "ended_before_source": "born broken",
          "ended_on_source_date": "same day", "printed_after_source": "not printed on that day"}
UNLOCATED = "the cited comma can't be told apart: the cited page numbers no comma"
NO_TEXT = {  # why the tools placed the cited article in no text of its act (unplaced in the findings, #30)
    "ambiguous": "cited article in more than one text of its act, not read",
    "annexed": "cited article in an annexed text of the original act, not read",
    "unknown": "cited article taken for one of a text the tools lack or could not read, not read",
    "no articles": "cited act of which the tools have no article, not read"}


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
    s = put_right(html.unescape(s)).lower().replace("\u2019", "'").replace("\u00a0", " ")
    for a, b in (("à", "a'"), ("è", "e'"), ("é", "e'"), ("ì", "i'"), ("ò", "o'"), ("ù", "u'")):
        s = s.replace(a, b)
    # words a later act put in stand inside "((...))" in one version and without them in another
    return re.sub(r"\s+", "", s).replace("((", "").replace("))", "")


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
        rest = seg.split("article-heading-akn", 1)[1].split("</div>", 1)[-1] if "article-heading-akn" in seg \
            else seg.split("</h2>")[-1]
        # the footnotes ("AGGIORNAMENTO (10) ...") follow a dashed line, and their numbers stand in the text
        rest = re.sub(r"\(\(\s*\d+\s*\)\)|\(\d+\)", "", _plain(rest).split("-----")[0])
        # "((IL D. LGS. 30 MARZO 2001, N. 165 HA CONFERMATO L'ABROGAZIONE DEL PRESENTE ARTICOLO))": l. 93/1983 art. 6
        whole = re.fullmatch(r"\W*(" + _CONFIRMED + r"(?:ARTICOLO|PROVVEDIMENTO))\W*", rest)
        # an article whose every comma is marked keeps no text of its own (d.P.R. 616/1977 art. 82); older notes
        # stand outside "((...))" (l. 622/1959 art. 52)
        marks = [re.sub(r"\s+", " ", m).strip(" .") for m in re.findall(_COMMA_NOTE, rest)]
        if whole:
            p["state"], p["marker"] = "marker", re.sub(r"\s+", " ", whole.group(1)).strip()
        elif marks and not re.search(r"[A-Za-z0-9]", re.sub(_COMMA_NOTE, "", rest).replace("((", "").replace("))", "")):
            p["state"] = "marker"
            p["marker"] = " ".join(dict.fromkeys(marks))
    return p


def comma_state(p: dict, comma: str) -> tuple:
    """(state, marker) of a comma in an article page: printed, marker, absent, or unlocated when the page
    numbers no comma at all (older texts), so the comma can't be told apart from the article. The fallback
    takes an item of a numbered list for a comma when the list puts each item on a line of its own and no span
    carries that number: with spans "1." and "3." and "<br> 2. il bilancio" inside comma 1, comma 2 comes out
    printed (rare: it needs a page whose comma 2 went without a note)."""
    if not comma or p["state"] != "printed":
        return p["state"], p["marker"]
    num, _, suf = comma.partition("-")
    numpat = num + (r"\s*-?\s*" + suf if suf else "") + r"\s*\."
    marker = r"^\W*(?:COMMA\s+(?:ABROGATO|SOPPRESSO)|" + _CONFIRMED + r"COMMA)"
    h = p["_html"]
    for part in re.split(r'<span class="comma-num-akn">', h)[1:]:
        m = re.match(r"\s*" + numpat + r"\s*</span>", part)
        if m:
            rest = _plain(part[m.end():])
            if re.match(marker, rest):
                return "marker", rest[:rest.find("))") + 2] if "))" in rest else rest[:160]
            return "printed", None
    # the markup can miss a comma: one a later act put in, "((5. ...))", or plain text after the last span,
    # "<br> 25-bis." (d.l. 95/2012 art. 15). A number anywhere else ("n. 6.", "comma 5.") starts no comma.
    m = re.search(r"(?:<br\s*/?>|\(\()\s*" + numpat + r"(?:\s|&nbsp;)", h)
    if not m:
        return ("absent" if "comma-num-akn" in h else "unlocated"), None
    return ("marker", None) if re.match(marker, _plain(h[m.end():m.end() + 2000])[:260]) else ("printed", None)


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
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                    status, body = r.status, r.read()
            except urllib.error.HTTPError as e:
                status, body = e.code, e.read()
        except (OSError, http.client.HTTPException) as e:  # IncompleteRead and BadStatusLine are not OSError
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


class NotRead(Exception):
    """The committed readings lack a page, or a fact of one, that the decision of a reference asks for."""


class Readings:
    """The same pages from the committed readings: what each page stated, and what it gave this reference."""

    def __init__(self, pages: dict, reads: list):
        self.pages, self.reads = pages, reads
        self.log = []

    def _fact(self, url, k):
        for x in reversed(self.reads):
            if x["url"] == url and k in x:
                return x[k]
        raise NotRead(f"{k} of {url}")

    def read(self, urn, article, when, why):
        url = BASE + urn + "~art" + article + ("@originale" if when == "originale" else "!vig=" + when.isoformat())
        self.log.append({"url": url, "why": why})
        if url not in self.pages:
            raise NotRead(url)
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


def unasked(ref: dict):
    """Why no page is asked for a reference, or None where its pages are asked. Normattiva addresses an annexed
    text as "<act>:N~artA"; that our ~annN is its :N is not shown, and the act's own address serves another
    article. An article the tools placed in no text (target_part None, see references) has its reason (NO_TEXT).
    It may stand in more than one: r.d. 391/1933 has an art. 2 and the regulation annexed to it has one, "art. 2 del
    regolamento approvato con regio decreto ..." is the regulation's, and the decree's own address is not shown to
    answer with it. A reference says both texts, or why it lacks the cited one. One that does not is the caller's
    mistake, and says which (ValueError)."""
    try:
        citing, cited = ref["citing_part"], ref["target_part"]
    except KeyError as e:
        raise ValueError(f"the reference does not say its {e.args[0]}") from None
    if citing or cited:
        return ("citing" if citing else "cited") + " article in an annexed text, not read"
    if cited is None and ref.get("unplaced") not in NO_TEXT:
        raise ValueError(f"the reference does not say why its cited article is in no text: {ref.get('unplaced')!r}")
    return NO_TEXT[ref["unplaced"]] if cited is None else None


def date_of(ref: dict, src, D: dt.date) -> dict:
    """The dates of one reference. ref: citing_urn, citing_article, target_urn, target_article, comma (of the
    target, '' for the article), words, and the text each article stands in: citing_part (None for the act's
    own, else the number of the annexed text) and target_part (0 for the act's own, 1, 2, ... for an annexed
    text, None where the article is in a text the tools did not choose: references). src: Site or Readings."""
    cu, ca, tu, ta, tc = ref["citing_urn"], ref["citing_article"], ref["target_urn"], ref["target_article"], ref["comma"]
    out = dict.fromkeys(findings.DATE_COLUMNS)
    out["marker"] = None
    out["undated"] = unasked(ref)
    if out["undated"]:
        return out
    c = src.read(cu, ca, D, "citing on D")
    if c["state"] != "printed" or not c["from"]:
        out["undated"] = {"other_article": "citing article not served at its URN",
                          "not_yet": "citing article not in force on D"}.get(c["state"], "citing article not printed on D")
        return out
    wn = norm_words(ref["words"])
    # a page that does not hold the cited words is not shown to be the citing text
    if not src.words(c, wn):
        out["undated"] = "words not found in the citing article on D"
        return out
    S = day(c["from"])
    out["text_from"] = c["from"]
    words_reason, oldest = None, None
    w, p = c["from"], c
    for _ in range(STEPS):
        if not p["from"]:
            break
        prev = src.read(cu, ca, day(p["from"]) - dt.timedelta(days=1), "citing, walking back for the words")
        if not src.words(prev, wn):
            break
        w, p = prev["from"], prev
    else:
        w, oldest, words_reason = None, p["from"], f"the words stand in {STEPS} versions walked back"
    if w is None and words_reason is None:
        words_reason = "a version with the words states no first day"
    out["words_from"] = w

    t = src.read(tu, ta, D, "cited on D")
    st, _ = src.comma(t, tc)
    if st in PRINTED:
        out.update(text_from=None, words_from=None,
                   undated=UNLOCATED if st == "unlocated" else "cited provision printed on D")
        return out
    if t["state"] in ("other_article", "no_page", "not_yet"):
        o = src.read(tu, ta, "originale", "cited, original text")
        out.update(text_from=None, words_from=None, undated=(
            "cited article shown neither on D nor in the original text"
            if o["state"] in ("other_article", "no_page", "not_yet") else
            "cited article shown in the original text only, not on D"))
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
    if src.comma(found, tc)[0] == "unlocated":
        # the version before numbers no comma: its end is the article's, and the comma may have gone earlier
        out.update(text_from=None, words_from=None, undated=UNLOCATED)
        return out
    after = pages[pages.index(found) - 1]
    E = day(after["from"])
    out["target_ended"] = E.isoformat()
    out["marker"] = src.comma(after, tc)[1] or src.comma(t, tc)[1]

    def on(when, why):
        """(case, None), or (None, reason) when the source leaves out the comma on that day only."""
        if when >= day(found["from"]):
            return classify(when, E, found["from"], None), None
        p = src.read(tu, ta, when, why)
        st = src.comma(p, tc)[0]
        if st == "unlocated":
            return None, UNLOCATED
        if st == "absent" and p["from"]:
            # d.l. 95/2012 art. 15 from 1-1-2017 ends at comma 11-ter; the versions around it print 25-bis
            prev = src.read(tu, ta, day(p["from"]) - dt.timedelta(days=1), why + ", the version before")
            if src.comma(prev, tc)[0] in PRINTED:
                return None, "cited comma missing from Normattiva's version of that day only"
        return classify(when, E, found["from"], st in PRINTED), None

    case, gap = on(S, "cited on text_from")
    out["timing_text"] = TIMING.get(case)
    if out["words_from"]:
        case, gap_w = on(day(out["words_from"]), "cited on words_from")
        out["timing_words"] = TIMING.get(case)
        out["undated"] = gap_w or gap
    else:
        # the words are older than the oldest version read: if that version already stands in the cited
        # provision's last printed version, before it ended, the reference broke later whatever their first day
        if oldest and day(found["from"]) <= day(oldest) < E:
            out["timing_words"] = TIMING["ended_after_source"]
        out["undated"] = words_reason or gap
    return out


# --- the run ---

def load_rows() -> list:
    if os.path.exists(MODEL_FINDINGS):
        with gzip.open(MODEL_FINDINGS, "rt", encoding="utf-8") as f:
            return [json.loads(line) for line in f]
    with open(PUBLISHED, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def words_of(context: str, number: str) -> str:
    """The cited words: from just before the target's number nearest character 160 of the context to the end
    of the reference's clause (the first ";"), whole words only. The context is first cut as gen_lean.py cuts
    the published one (whitespace collapsed, 240 characters, starting 160 before the reference), so the model's
    findings and the published file give the same words."""
    context = re.sub(r"\s+", " ", context or "")[:240]
    hits = [m.start() for m in re.finditer(r"(?<![0-9])" + re.escape(number) + r"(?![0-9])", context)]
    if not hits:
        return context
    at = min(hits, key=lambda i: abs(i - 160))
    start = context.rfind(" ", 0, max(0, at - 40)) + 1 if at > 40 else 0
    end = len(context) if len(context) < 240 else context.rfind(" ") + 1 or len(context)
    semi = context.find(";", at)
    return context[start:end if semi < 0 else min(end, semi)].strip()


def references(rows: list) -> list:
    """[(key, reference)] for every finding that takes dates (findings.datable), in the order of the findings,
    whatever its tier: pages are asked for the faults only (findings.dated), and main sees to it. The text of
    the citing article is in the key; the text of the cited one is the finding's target_part: a number in the
    model, its text in the published file ("0" is the act's own articles there, "" no text). Where the tools
    placed the article in no text it is 0 if no text of the act has the article ("missing"), since the act's own
    address is the only one that could show it, and None otherwise, with the reason in unplaced."""
    out = []
    for r in filter(findings.datable, rows):
        d, tc = findings._list(r["d"]), findings._list(r.get("target_comma"))
        part = re.search(r"~ann(\d+)", r["key"].partition("->")[0])
        target_part, unplaced = r.get("target_part"), r.get("unplaced") or None
        if target_part in (None, ""):
            target_part = 0 if unplaced == "missing" else None
        out.append((r["key"], {"citing_urn": "urn:nir:stato:" + r["citing"], "citing_article": findings._article(r["article"]),
                        "target_urn": "urn:nir:stato:" + r["target"], "target_article": findings._designation(d),
                        "comma": findings._comma(tc), "words": words_of(r.get("context") or "", str(d[0])),
                        "citing_part": int(part.group(1)) if part else None,
                        "target_part": None if target_part is None else int(target_part), "unplaced": unplaced}))
    return out


def _lines(path: str) -> list:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def load() -> dict:
    return {"pages": _lines(findings.DATES_PAGES), "references": _lines(findings.DATES)}


def _write(path: str, rows: list) -> None:
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(path + ".tmp", path)


def save(doc: dict) -> None:
    _write(findings.DATES_PAGES, sorted(doc["pages"], key=lambda p: p["url"]))
    _write(findings.DATES, sorted(doc["references"], key=lambda r: r["key"]))


PAGE_FIELDS = ("url", "asked", "status", "from", "to", "sha256", "read_on", "state", "heading", "marker")


def asked(reads: list) -> list:
    """The addresses a reading asked and why, in the order it asked them."""
    return [(x["url"], x["why"]) for x in reads]


def carried(reads: list, log: list) -> list:
    """The reads of a reading for the addresses its decision asks now (log): each with the facts its address
    gave. The decision finds a fact by its address, in the last entry that has it (Readings._fact), so an entry
    takes the facts of every entry of the reading with its address, a later one over an earlier: whichever
    entry had them, and for whatever reason the address was asked."""
    out = []
    for y in log:
        x = {}
        for z in reads:
            if z["url"] == y["url"]:
                x.update(z)
        out.append(dict(x, url=y["url"], why=y["why"]))
    return out


def replay(doc: dict, refs: dict) -> list:
    """Every committed reference decided again from the committed readings: [(key, column, file, replay)]. The
    words searched are compared too, since the readings record what was found and not what words_of now gives.
    A decision that asks an address or a fact the readings lack (NotRead) is reported as a 'page' not in the
    readings; any other error is a mistake in the decision and is not caught. The pages are common to the
    readings, so the addresses are compared as well: a reading whose 'reads' are not the addresses its decision
    asks now, each for the same reason and in that order, is reported at the first that differs (#26).
    The replay does not read a page again: read_page, comma_state and norm_words are not run, and a stored
    comma or words fact is given back whatever comma or words are asked now (the words asked are compared
    above, the comma asked is not). A reading whose key refs lacks (its row takes no dates now, or no row has its
    key) is passed over; main counts the two apart."""
    pages = {p["url"]: dict(p, _text="", _html="") for p in doc["pages"]}
    bad = []
    for r in doc["references"]:
        if r["key"] not in refs:
            continue
        if r.get("words") != refs[r["key"]]["words"]:
            bad.append((r["key"], "words", r.get("words"), refs[r["key"]]["words"]))
        src = Readings(pages, r["reads"])
        try:
            got = date_of(refs[r["key"]], src, dt.date.fromisoformat(r["D"]))
        except NotRead:
            bad.append((r["key"], "page", None, "not in the readings"))
            continue
        bad += [(r["key"], c, r.get(c), got[c]) for c in findings.DATE_COLUMNS + ("marker",) if r.get(c) != got[c]]
        was, now = asked(r["reads"]), asked(src.log)
        if was != now:
            i = next((i for i, (a, b) in enumerate(zip(was, now)) if a != b), min(len(was), len(now)))
            bad.append((r["key"], "reads", was[i] if i < len(was) else None, now[i] if i < len(now) else None))
    return bad


def redecide(doc: dict, refs: dict) -> tuple:
    """The committed readings decided again from themselves, with no request: (readings, keys that need a
    page). A reference stays as it was unless its decision changes, or the addresses it asks and why (it then
    lists the ones asked now, each with the facts its address gave: carried); one whose words changed, or whose
    new decision asks for a page or a fact the readings lack (NotRead), needs the pages and is left as it was.
    A reading whose key refs lacks is kept as it is, with its pages."""
    pages = {p["url"]: dict(p, _text="", _html="") for p in doc["pages"]}
    out, need = [], []
    for r in doc["references"]:
        if r["key"] not in refs:
            out.append(r)
            continue
        ref, src = refs[r["key"]], Readings(pages, r["reads"])
        try:
            got = date_of(ref, src, dt.date.fromisoformat(r["D"]))
        except NotRead:
            got = None
        same_words = r.get("words") == ref["words"]
        if got is None or (not same_words and src.log):
            need.append(r["key"])
            out.append(r)
        elif (same_words and all(r.get(c) == got[c] for c in findings.DATE_COLUMNS + ("marker",))
              and asked(r["reads"]) == asked(src.log)):
            out.append(r)
        else:
            out.append(dict(key=r["key"], D=r["D"], words=ref["words"], **got, reads=carried(r["reads"], src.log)))
    used = {x["url"] for r in out for x in r["reads"]}
    return {"pages": [p for p in doc["pages"] if p["url"] in used], "references": out}, need


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int)
    ap.add_argument("--all", action="store_true", help="read every reference to read (see the top of this file)")
    ap.add_argument("--seed", type=int, default=20261213)
    ap.add_argument("--on", help="D, the day the pages are asked for (default: the file's, else today)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--write", action="store_true", help="with --replay: write the readings decided again")
    a = ap.parse_args()
    doc, rows = load(), load_rows()
    if any(c not in r for r in rows for c in ("target_part", "unplaced")):
        sys.exit("the findings do not say in which text of the cited act the cited article stands (target_part, #14), or "
                 "why it is in none (unplaced, #30): they were made before it, and an article would be taken for one "
                 "placed in no text; make them again (tools/state/refs.py, tools/state/findings.py, "
                 "tools/state/gen_lean.py)")
    refs = references(rows)
    dated_now, any_row = {k for k, _ in refs}, {r["key"] for r in rows}
    orphans = [r["key"] for r in doc["references"] if r["key"] not in any_row]
    passed = sum(1 for r in doc["references"] if r["key"] not in dated_now) - len(orphans)
    replayed = len(doc["references"]) - passed - len(orphans)
    lost = f" {len(orphans)} in no row of the findings" if orphans else ""
    if a.replay and a.write:
        doc, need = redecide(doc, dict(refs))
        save(doc)
        print(replayed, "references decided again with no request,", passed, "not dated now and kept,"
              + (lost + " and kept," if orphans else ""), len(need), "need a page")
        for k in need[:20]:
            print(k)
        for k in orphans[:20]:
            print("in no row of the findings:", k)
        sys.exit(1 if need or orphans else 0)
    if a.replay:
        bad = replay(doc, dict(refs))
        print(replayed, "references replayed,", passed, "not dated now," + (lost + "," if orphans else ""), len(bad),
              "differ")
        for k in orphans[:20]:
            print("in no row of the findings:", k)
        for b in bad[:20]:
            print(*b)
        sys.exit(1 if bad or orphans else 0)
    was = {r["D"] for r in doc["references"]}
    D = a.on or min(was, default=None) or dt.date.today().isoformat()
    if was - {D}:
        sys.exit(f"data/state-dates.jsonl was read on D {', '.join(sorted(was))}, not {D}")
    have = {r["key"]: r for r in doc["references"]}
    faults = {r["key"] for r in rows if findings.dated(r)}
    # a reading that asked no page says why none was asked: once the reason no longer holds it is made again
    todo = [x for x in refs if (x[0] in faults if x[0] not in have else
                                not have[x[0]]["reads"] and unasked(x[1]) is None)]
    asks = [x for x in todo if unasked(x[1]) is None]
    print(len(have), "references read,", len(todo), f"to read ({len(asks)} would ask pages), D", D)
    if a.sample:
        order = {k: i for i, (k, _) in enumerate(asks)}
        todo = sorted(random.Random(a.seed).sample(asks, min(a.sample, len(asks))), key=lambda x: order[x[0]])
    if a.list:
        for k, _ in todo:
            print(k)
        return
    if not (a.sample or a.all):
        sys.exit("give --sample N, or --all to read every one of them; --replay checks the readings with no request")
    site, kept = Site(offline=os.environ.get("DATES_OFFLINE") == "1"), {p["url"] for p in doc["pages"]}
    try:
        for i, (k, ref) in enumerate(todo):
            site.log = []
            got = date_of(ref, site, dt.date.fromisoformat(D))
            if k in have:
                doc["references"] = [r for r in doc["references"] if r["key"] != k]
            doc["references"].append(dict(key=k, D=D, words=ref["words"], **got, reads=site.log))
            for url in {x["url"] for x in site.log} - kept:
                doc["pages"].append({f: site.pages[url][f] for f in PAGE_FIELDS})
                kept.add(url)
            if i % 25 == 24 or i == len(todo) - 1:
                save(doc)
                print(i + 1, "/", len(todo), site.requests, "requests", flush=True)
    except Refused as e:
        save(doc)
        sys.exit(f"stopped after {site.requests} requests: {e}")


if __name__ == "__main__":
    main()
