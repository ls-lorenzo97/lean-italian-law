"""Gather the findings of every window into one list and classify each one.

  python3 -I tools/state/findings.py

Needs data/model/state/index.pkl and data/model/state/refs/*.findings.jsonl.gz
and *.redirects.jsonl.gz (tools/state/refs.py). A finding left as a fault by
refs.py (not historical) gets:

  tier     "fault"     the provision it names is not in force (or never was)
           "cured"     the words of a redirect clause cover the reference: "i
                       riferimenti al decreto legislativo n. 50 del 2016 si
                       intendono riferiti alle corrispondenti disposizioni del
                       codice"; the words still point to a dead text, but the
                       law says how to read them. What each clause covers is
                       a reading of it (data/state-cures.json): a clause that
                       names the dead act, or a clause of the repealing act
                       for "le disposizioni abrogate" as a whole. A clause no
                       one has read yet, or one that covers the reference
                       only on a condition, still cures. An absent article or
                       comma is cured like a repealed one, once a reading
                       confirmed that it is absent
           "probable"  Normattiva lists the act as repealed in full but still
                       serves a text in force (a deferred repeal)
           "lapsed"    the decree-law it names lapsed unconverted; most such
                       references are deliberate (the chains of reiterated
                       decree-laws before 1996, the costs and effects of a
                       lapsed decree), so they are reported apart
           "unconfirmed" an article the act never had or a comma the article
                       does not have, not confirmed by a reading
                       (data/state-reviews.json): such a reference counts as a
                       fault only once it has been read and confirmed
           "repeal in doubt" Normattiva's own note says the repeal of the
                       provision named is not whole or not yet sure: it
                       starts from an event the note does not date, part of
                       the text stands, or the Constitutional Court struck
                       down the repealing provision
                       (data/state-repeal-reviews.json, tools/state/apart.py)
           "spent"     the reference sits in an annual budget act of years
                       gone by, or in a comma that authorises spending for
                       named years gone by (tools/state/apart.py): nobody
                       applies those words today
           "expired"   the citing rule has run its course by its own words:
                       an act about one case, a term gone by, a closed class
                       of past cases, a staff agreement for years gone by, or
                       a rule for named years gone by that a reading found to
                       have nothing left to do (tools/state/apart.py,
                       data/state-expired-reviews.json)
  timing   "born broken"   the target was no longer in force on the day the
                           citing act was made: the words were wrong from
                           the start. The repealing act must be older than
                           the citing act, and the text in force on the
                           citing act's date must show the target gone
                           (data/state-vigenza.json, tools/state/vigenza.py):
                           a repeal often takes effect later than the act
                           that orders it
           "broken later"  the target was in force when the citing act was
                           made and stopped being so afterwards, and no one
                           updated the reference
           ""              unknown: no repealing act in the note, a missing
                           article or comma, citing words that a later act
                           inserted, inside "((...))" or on an act younger
                           than the citing one (they may be born broken),
                           or a repeal older than the citing act
                           whose text of that date has not been read
           Where a reading of this or of another reference to the same
           provision gives the day the provision ended (target_ended,
           data/state-dates.jsonl, tools/state/dates.py), that day is judged
           and not the note's date: today's note names the last act that
           repealed the provision, and an earlier repeal is not in it (#9).
           repealer and repeal_date still say what the note says
  repealer the act the stub note names ("ABROGATO DAL D.LGS. 31 MARZO 2023,
           N. 36"), with its date; when the note says an act "HA CONFERMATO
           L'ABROGAZIONE", that act's date only bounds the repeal from above

  key      the reference itself, as tools/state/refs.py wrote it (tools/state/refkey.py):
             CITING[~annP][~artA][~comC]->TARGET[[~annQ]~artD[~comE]][#N]
           It names the row from one run to the next; the id is a row number and moves
  target_part
           the text of the cited act the tools found the cited article in, as refs.py wrote it: 0 the
           act's own articles, 1, 2, ... the texts annexed to it (the key's ~annQ), nothing where they
           placed the article in no text or the reference names no article
  unplaced why the tools placed the cited article in no text of the act, as refs.py wrote it (place()):
           "ambiguous", "annexed", "unknown", "missing" or "no articles"; nothing where target_part names
           one

Writes data/model/state/findings.jsonl.gz (one finding per line) and
data/model/state/findings-summary.json.
"""
import collections
import glob
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import index as ixm  # noqa: E402
import putoff  # noqa: E402
import refs  # noqa: E402
from desig import show_comma  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
MODEL = os.path.join(ROOT, "data", "model", "state")
REFS = os.path.join(MODEL, "refs")
REVIEWS = os.path.join(ROOT, "data", "state-reviews.json")
VIGENZA = os.path.join(ROOT, "data", "state-vigenza.json")
DATES = os.path.join(ROOT, "data", "state-dates.jsonl")
DATES_PAGES = os.path.join(ROOT, "data", "state-dates-pages.jsonl")
CURES = os.path.join(ROOT, "data", "state-cures.json")


READ = ("article-missing", "comma-missing")  # results that count only once a reading confirmed them


def review_key(f: dict) -> tuple:
    """What a reading is attached to: the citing provision and the article, or the comma, it names."""
    d = tuple(f["d"]) if f["d"] else None
    if f["result"] == "comma-missing":
        return ("comma", f["citing"], f["article"], f["comma"], f["target"], d, tuple(f["target_comma"]))
    return (f["citing"], f["part"], f["article"], f["comma"], f["target"], d)


def load_reviews(path: str = REVIEWS) -> dict:
    """The reading of every reference to a missing article or comma: key -> verdict."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    return {review_key(dict(r, result=res)): r["verdict"] for res in READ for r in doc.get(res, [])}


def tier_of(res: str, cured_by, review) -> str:
    """The tier of a finding; review is the verdict of its reading, for the results that need one."""
    if res == "act-repeal-listed":
        return "probable"
    if res in READ:
        # an article or comma the model lacks is often a gap in Normattiva's text, a comma the source
        # merged into its neighbour, or a bare number that belongs to another text
        if review != "confirmed":
            return "unconfirmed"
    if cured_by:
        return "cured"
    return "lapsed" if res == "act-lapsed" else "fault"


def cure_key(f: dict) -> tuple:
    """The reference a reading of a redirect clause is attached to."""
    return (f["citing"], f["article"], f["comma"], f["target"], tuple(f["d"]) if f["d"] else None,
            tuple(f["target_comma"]) if f.get("target_comma") else None)


def load_cures(path: str = CURES) -> dict:
    """The reading of the redirect clauses: what each one's words cover.

    clauses  (target, clause act, clause article) -> its readings, each "covers" all, none or
             uncertain, for the references it names: those to some "articles" (and one "comma"), those
             of some "citing" acts or of acts dated "citing_before", those to a text "repealed_by" an act,
             those whose repeal "note" holds some words ("337, comma 1": what that comma repealed)
    added    target -> the clauses a reading found that the extractor does not list for it
    general  repealing act -> its clauses for "the provisions this act repeals": they name no act, so
             they hold for every reference to a text that act repealed
    rows     (reference, clause act, clause article) -> the verdict of a reference read by itself
    """
    out = {"clauses": collections.defaultdict(list), "added": collections.defaultdict(list),
           "general": collections.defaultdict(list), "rows": {}}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    for c in doc.get("clauses", []) + doc.get("general", []):
        if not isinstance(c.get("note", []), list):
            raise ValueError(f"{path}: the note of clause {c['clause']} is a remark, not a list of words: it goes in 'why'")
    for c in doc.get("clauses", []):
        out["clauses"][(c["target"], c["clause"][0], c["clause"][1])].append(c)
        if c.get("added") and c["clause"] not in out["added"][c["target"]]:
            out["added"][c["target"]].append(c["clause"])
    for c in doc.get("general", []):
        out["general"][c["repealed_by"]].append(c)
    for r in doc.get("rows", []):
        out["rows"][(cure_key(r), r["clause"][0], r["clause"][1])] = r["verdict"]
    return out


def _names(c: dict, f: dict) -> bool:
    """Whether a reading of a clause speaks of this reference."""
    d = list(f["d"][:2]) if f["d"] else None
    if "articles" in c and d not in c["articles"]:
        return False
    if "comma" in c and (not f.get("target_comma") or f["target_comma"][0] != c["comma"]):
        return False
    if "citing" in c and f["citing"] not in c["citing"]:
        return False
    if "citing_before" in c and not f["citing"].split(":")[1][:10] < c["citing_before"]:
        return False
    if "note" in c and not any(w in (f.get("detail") or "") for w in c["note"]):
        return False  # a clause for what one comma repealed: the source's note names the comma
    return "repealed_by" not in c or c["repealed_by"] == f.get("repealer")


def _general(cures: dict, f: dict) -> list:
    return cures["general"].get(f.get("repealer") or "", [])


def clause_reading(cures: dict, f: dict, clause) -> str:
    """What a redirect clause does for one reference, by the reading of its words: "covered", "not
    covered", "uncertain", or "not read" when nobody read that clause for that target. A clause names
    every act in its sentence; only the reading tells the act whose references it redirects ("i
    riferimenti alla legge n. 225 si intendono riferiti ...") from the act that holds them
    ("contenuti nella legge n. 68") and tells whose references it means."""
    row = cures["rows"].get((cure_key(f), clause[0], clause[1]))
    if row:
        return row
    read = cures["clauses"].get((f["target"], clause[0], clause[1]), []) + \
        [c for c in _general(cures, f) if c["clause"] == list(clause)]
    if not read:
        return "not read"
    said = [c["covers"] for c in read if _names(c, f)]
    return "covered" if "all" in said else "uncertain" if "uncertain" in said else "not covered"


def cure_of(f: dict, candidates: list, cures: dict) -> tuple:
    """The clause that redirects a reference to a dead text, and its reading: the first clause, among
    those the extractor lists, those a reading added for the target and those of the act that repealed
    it, whose words cover the reference; else the first one read as uncertain or not read yet.
    (None, "not covered") when every clause was read and none covers it: the reference is a fault."""
    clauses = list(candidates)
    for c in cures["added"].get(f["target"], []) + [g["clause"] for g in _general(cures, f)]:
        if c not in clauses:
            clauses.append(c)
    if not clauses:
        return None, None
    read = [(c, clause_reading(cures, f, c)) for c in clauses]
    for want in (("covered",), ("uncertain", "not read")):
        for c, r in read:
            if r in want:
                return c, r
    return None, "not covered"


def vigenza_key(target: str, d, comma, date: str) -> tuple:
    return (target, tuple(d) if d else None, tuple(comma) if comma else None, date)


def load_vigenza(path: str = VIGENZA) -> dict:
    """What the text in force on a date says of a provision: (act, article, comma, date) -> in force
    (True, False, or None when that text does not tell). Read by tools/state/vigenza.py."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    return {vigenza_key(r["target"], r["d"], r["comma"], r["date"]): r["in_force"] for r in doc["readings"]}


DATED = ("act-repealed", "article-repealed", "article-missing", "comma-repealed", "comma-missing")
DATE_COLUMNS = ("text_from", "words_from", "target_ended", "timing_text", "timing_words", "undated")
_RANK = {2: "bis", 3: "ter", 4: "quater", 5: "quinquies", 6: "sexies", 7: "septies", 8: "octies", 9: "novies",
         10: "decies", 11: "undecies", 12: "duodecies", 13: "terdecies", 14: "quaterdecies", 15: "quinquiesdecies"}


def _list(x):
    """A field of a finding: a list in the model, its JSON text (or "") in the published file."""
    if isinstance(x, str):
        return json.loads(x) if x else None
    return x


def _article(label: str) -> str:
    """'Art. 3-bis.' -> '3bis', 'Articolo unico' -> '1': the article as Normattiva's URN writes it; '' when
    the URN has no form for it ('Art. 14.1.', a dot), as _designation, and when the label carries another
    number or word after the number and its Latin word: 'Art. 1 bis 5' is not art. 1-bis, and 'Art. 71 octies
    decies' is not art. 71-octies (#26). A parenthesis after the article is a note or a rubric ('Art. 6-ter
    (2)'), and the article is the one before it."""
    if "unico" in (label or "").lower():
        return "1"
    m = re.fullmatch(r"\s*Art(?:icolo|\.)?\s*(\d+)\s*-?\s*([a-z]*)\s*\.?\s*(?:\([^()]*\)\s*\.?\s*)?", label or "", re.I)
    return (m.group(1) + m.group(2).lower()) if m else ""


def _designation(d) -> str:
    """[number, rank, dot, slash] -> '42bis'; '' when the URN has no form for it (a dot or a slash)."""
    n, r, dot, slash = d
    if dot or slash or (r > 1 and r not in _RANK):
        return ""
    return str(n) + (_RANK[r] if r > 1 else "")


def _comma(c) -> str:
    """[25, 2] -> '25-bis', [0, 1] -> '01' (tools/desig.py, parse_comma); '' for no comma."""
    if c and c[0] == 0:
        return show_comma(c)
    return "" if not c else str(c[0]) + ("-" + _RANK[c[1]] if c[1] > 1 and c[1] in _RANK else "")


def datable(f: dict) -> bool:
    """Whether a finding takes the dates of a reading, whatever its tier: its result is in DATED, and its citing
    article and named article have a form in Normattiva's URN. Its dates are stored under its key."""
    d = _list(f["d"])
    return f["result"] in DATED and bool(d) and bool(_article(f["article"])) and bool(_designation(d))


def dated(f: dict) -> bool:
    """Whether tools/state/dates.py asks pages for this finding: a fault that takes dates."""
    return f["tier"] == "fault" and datable(f)


def reading_of(f: dict, dates: dict):
    """The reading of a finding (load_dates), or None: where it has none, or takes no dates. A reading made while
    the finding was a fault stays its reading when it is reported apart: the tier says whether the reference
    counts, not when the text it names ended (#9)."""
    return dates.get(f["key"]) if datable(f) else None


def _provision(key: str) -> str:
    """The cited provision in the key of a reference (refs.refkey): the act, the text, the article and the comma."""
    return key.partition("->")[2].partition("#")[0]


def ended_days(dates: dict) -> dict:
    """The day each cited provision ended, by provision, from the readings that give one. The day is the cited
    text's and not the citing one's, so two readings of one provision cannot differ: it stops if they do."""
    out = {}
    for key, got in dates.items():
        day = got.get("target_ended")
        if day and out.setdefault(_provision(key), day) != day:
            raise ValueError(f"{_provision(key)}: one reading says it ended on {out[_provision(key)]}, another on {day}")
    return out


def ended_of(f: dict, dates: dict, days: dict):
    """The day the provision a finding names ended, or None: its reading's or, where that gives none or there is none,
    that of another reference to the same provision (days: ended_days). Not another's for a finding whose article the
    tools placed in no text: its key does not say which article it is. And not from an article to its commi, or back:
    Normattiva marks a whole article as repealed where one of its commi was (l. 5 agosto 1978, n. 468, art. 17).
    A repeal put off to a day that someone read (tools/state/putoff.py) has the day in its line."""
    if putoff.day_of(f.get("detail")):
        return putoff.day_of(f["detail"])
    if not datable(f):
        return None
    placed = f.get("target_part") not in (None, "")
    return (dates.get(f["key"]) or {}).get("target_ended") or (days.get(_provision(f["key"])) if placed else None)


def join_dates(rows: list, dates: dict) -> None:
    """Give each finding the date columns of its reading (reading_of): empty where it has none, with "not read" in
    undated for one dated() names. target_ended is the provision's (ended_of), and may stand beside "not read"."""
    days = ended_days(dates)
    for f in rows:
        got = reading_of(f, dates)
        f.update({c: (got or {}).get(c) for c in DATE_COLUMNS})
        f["target_ended"] = ended_of(f, dates, days)
        if got is None and dated(f):
            f["undated"] = "not read"


def load_dates(path: str = DATES) -> dict:
    """The dates of each reference, read by tools/state/dates.py: key -> {column: value}, and under "asked" how
    many pages the reading asked (none where it says why no page is asked)."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    return {r["key"]: {c: r.get(c) for c in DATE_COLUMNS} | {"asked": len(r.get("reads") or [])} for r in rows}


def timing_of(res: str, citing_date: str, rdate, confirmed: bool, inserted: bool, in_force, ended=None) -> str:
    """When the reference broke. rdate is the date of the repealing act (for a lapsed decree-law, the day
    it lapsed); in_force is the reading of the target in the text in force on the citing act's date; ended is
    the first day the target was no longer there, where a reading of its own pages gives it (target_ended)."""
    if ended and citing_date:
        # the day itself: the note names the last repeal only, and its act may take effect on another day (#9)
        if ended <= citing_date:
            return "born broken"  # words a later act put in are younger still
        # absent text has no note of a repeal, and may have come after the citing act as well as gone after it
        return "" if inserted or res in ("article-missing", "comma-missing") else "broken later"
    if not rdate or not citing_date:
        return ""
    if citing_date > rdate:
        if res == "act-lapsed":
            return "born broken"
        # the repealing act is older than the citing act, but its repeal may have taken effect later:
        # the text in force on the citing act's date decides, and nothing is assumed without it
        if in_force is False:
            return "born broken"
        if in_force is True and not inserted:
            return "broken later"
        return ""
    if not confirmed and not inserted:
        # a confirmed repeal may be older than the act that confirms it; words inside
        # "((...))", or that cite an act younger than the citing one, were put there by a
        # later act, whose date we do not know here
        return "broken later"
    return ""


_LAPSE_DAYS = 60  # a decree-law not converted within 60 days of publication lapses (Cost. art. 77)


REPEALER_HOOK = None  # tools/regions/region_findings.py: the notes of the regional sources


def repealer(note: str, f=None):
    """(key or None, date or None, confirmed) for the act a stub note names (refs.repealing_act). f: the finding the note is on, for the hook."""
    if REPEALER_HOOK is not None:
        r = REPEALER_HOOK(note, f)
        if r is not None:
            return r
    return refs.repealing_act(note)


def add_days(date: str, n: int) -> str:
    import datetime
    d = datetime.date.fromisoformat(date) + datetime.timedelta(days=n)
    return d.isoformat()


def main() -> None:
    import apart  # what is reported apart from the faults; it reads the corpus through refs, like run()
    ix = ixm.load()
    apart.NOW = int(max(a.date for a in ix["acts"].values())[:4])
    apart.REPEALS = apart.load_repeals()
    apart.READ = apart.load_expired(apart.EXPIRED_REVIEWS)
    run(ix, REFS, MODEL, load_reviews(), "S", tier_hook=apart.status_tier, readings=load_vigenza(),
        cure_readings=load_cures(), dates=load_dates())
    unread = apart.to_read(apart.UNREAD)
    if unread:
        print("sentences that may have run their course and that nobody has read:", len(unread), "(data/state-expired-reviews.json)")
        print(*unread, sep="\n")


def run(ix: dict, refs_dir: str, model_dir: str, reviews: dict, prefix: str, words_date=None,
        gated=READ, own_repeal=None, tier_hook=None, cure_scope=None, readings=None, cure_readings=None,
        dates=None) -> None:
    """words_date(f): the latest day the citing words may date from (the citing act, or a later act
    that rewrote the comma), for sources that say so in notes; None for state law, where words a
    later act put in carry "((...))" (f["inserted"]). gated: the results that count as faults only
    once a reading confirmed them (reviews). own_repeal: the tier of a fault whose target the citing
    act itself repealed (None: kept as a fault). tier_hook(f, tier): the tier to keep instead (None:
    as found). cure_scope(redirect record): the citing acts a redirect clause covers, None for all
    (None: every clause covers all); a clause with a reading in cure_readings (load_cures) is judged by
    that reading instead. readings: the text in force on a date (load_vigenza). dates: the dates of each
    reference (load_dates), added as columns beside timing, which takes from them the day the target ended (ended_of);
    None adds none."""
    refs.IX = ix
    readings = readings if readings is not None else {}
    cure_readings = cure_readings if cure_readings is not None else load_cures(path="")
    acts = ix["acts"]
    cures = collections.defaultdict(list)  # target -> [(redirecting act, d)]
    for path in sorted(glob.glob(os.path.join(refs_dir, "*.redirects.jsonl.gz"))):
        for line in gzip.open(path, "rt", encoding="utf-8"):
            rec = json.loads(line)
            key, art_e, comma_e, target, d, comma, _ = rec
            if target:
                cures[target].append((key, tuple(d) if d else None, art_e, cure_scope(rec) if cure_scope else None))
    out, summary = [], collections.Counter()
    days = ended_days(dates or {})
    for path in sorted(glob.glob(os.path.join(refs_dir, "*.findings.jsonl.gz"))):
        for line in gzip.open(path, "rt", encoding="utf-8"):
            f = json.loads(line)
            if f["historical"]:
                continue
            if not f.get("key"):
                raise SystemExit(f"{path}: a reference without a key: run tools/state/refs.py again "
                                 "(tools/regions/region_refs.py for the regions)")
            target = f["target"]
            d = tuple(f["d"]) if f["d"] else None
            res = f["result"]
            ta = acts.get(target)
            citing_date = acts[f["citing"]].date if f["citing"] in acts else ""
            rkey, rdate, confirmed = None, None, False
            if res in ("act-repealed", "article-repealed", "comma-repealed", "act-repeal-listed"):
                rkey, rdate, confirmed = repealer(f["detail"], f)
            elif res == "act-lapsed" and ta:
                rdate = add_days(ta.date, _LAPSE_DAYS)
            # words a later act may have written (state: "((...))"; regional sources: notes that date the comma)
            written = words_date(f) if words_date is not None else citing_date
            later_words = bool(f.get("inserted")) or bool(words_date is not None and rdate and written >= rdate)
            # ... or wrote for certain: they cite an act younger than every day the source gives them (#55)
            later_words = later_words or bool(ta and written and ta.date > written)
            timing = timing_of(res, citing_date, rdate, confirmed, later_words,
                               readings.get(vigenza_key(target, d, f.get("target_comma"), citing_date)),
                               ended_of(f, dates or {}, days))
            if res in gated:
                f["review"] = reviews.get(review_key(f), "not read")
            cured_by = None
            if "repealed" in res or "lapsed" in res or f.get("review") == "confirmed":
                named = []
                for k, cd, art_e, scope in cures.get(target, ()):
                    # a clause whose words someone read is judged by that reading (cure_of); another one
                    # by the scope the caller gives it
                    if (cd is None or cd == d) and [k, art_e] not in named and (
                            scope is None or f["citing"] in scope or (target, k, art_e) in cure_readings["clauses"]):
                        named.append([k, art_e])
                cured_by, f["cure"] = cure_of(dict(f, repealer=rkey), named, cure_readings)
            tier = tier_of(res, cured_by, f.get("review"))
            if own_repeal and tier == "fault" and rkey and rkey == f["citing"]:
                tier = own_repeal
            f.update({"citing_date": citing_date, "target_title": ta.title[:160] if ta else "",
                      "repealer": rkey, "repeal_date": rdate, "timing": timing, "cured_by": cured_by})
            if tier_hook is not None:  # which finds the act and the day of the repeal in f
                tier = tier_hook(f, tier)
            f["tier"] = tier
            out.append(f)
            summary[(tier, res, timing)] += 1
    out.sort(key=lambda f: (f["citing_date"], f["citing"], f.get("art_e") or "", f.get("comma_e") or ""))
    if dates is not None:
        join_dates(out, dates)
    with gzip.open(os.path.join(model_dir, "findings.jsonl.gz"), "wt", encoding="utf-8") as o:
        for i, f in enumerate(out):
            f["id"] = "%s%06d" % (prefix, i + 1)
            o.write(json.dumps(f, ensure_ascii=False) + "\n")
    rows = [{"tier": t, "result": r, "timing": tm, "n": n} for (t, r, tm), n in sorted(summary.items())]
    with open(os.path.join(model_dir, "findings-summary.json"), "w", encoding="utf-8") as o:
        json.dump({"findings": len(out), "by": rows}, o, ensure_ascii=False, indent=1)
    by_tier = collections.Counter()
    for (t, r, tm), n in summary.items():
        by_tier[t] += n
    print(len(out), "findings", dict(by_tier))
    for (t, r, tm), n in sorted(summary.items(), key=lambda x: -x[1]):
        print("  %-9s %-18s %-13s %6d" % (t, r, tm, n))
    return out


if __name__ == "__main__":
    main()
