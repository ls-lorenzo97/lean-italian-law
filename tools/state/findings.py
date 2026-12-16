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
                       only on a condition, still cures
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
                           article or comma, citing words inside "((...))"
                           that a later act inserted (they may be born
                           broken), or a repeal older than the citing act
                           whose text of that date has not been read
  repealer the act the stub note names ("ABROGATO DAL D.LGS. 31 MARZO 2023,
           N. 36"), with its date; when the note says an act "HA CONFERMATO
           L'ABROGAZIONE", that act's date only bounds the repeal from above

  key      the reference itself, so that a row keeps its name at the next run (the
           id is a row number and moves):
             CITING[~annP][~artA][~comC]->TARGET[~artD[~comE]][#N]
           the citing act; "~ann2" when the words stand in the second text annexed
           to it, by its place in the parsed act (nothing for the act's own
           articles); the citing article and comma, and the article and comma
           named, as tools/desig.py shows a designation ("Art. 3-bis." is "3-bis");
           "#N" when the same comma holds more than one reference the tools judged
           dead to the same provision: its place among them, in this file's order.
           One set aside as historical is no row but keeps its place, so that the
           others keep theirs whatever a later run makes of it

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
import desig  # noqa: E402  (tools/desig.py)
import index as ixm  # noqa: E402
import refs  # noqa: E402
from actref import _ACT, _from_match  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
MODEL = os.path.join(ROOT, "data", "model", "state")
REFS = os.path.join(MODEL, "refs")
REVIEWS = os.path.join(ROOT, "data", "state-reviews.json")
VIGENZA = os.path.join(ROOT, "data", "state-vigenza.json")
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
        return "fault" if review == "confirmed" else "unconfirmed"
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


def timing_of(res: str, citing_date: str, rdate, confirmed: bool, inserted: bool, in_force) -> str:
    """When the reference broke. rdate is the date of the repealing act (for a lapsed decree-law, the day
    it lapsed); in_force is the reading of the target in the text in force on the citing act's date."""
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
        # "((...))" were put there by a later act, whose date we do not know here
        return "broken later"
    return ""


_BY = re.compile(r"\b(?:DAL|DALLA|DALL['’]|DAGLI|DALLO)\s*", re.I)
_LAPSE_DAYS = 60  # a decree-law not converted within 60 days of publication lapses (Cost. art. 77)


_MONTHS = {m: i + 1 for i, m in enumerate(
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}
_DATE_N = re.compile(r"(\d{1,2})[°º]?\s+(%s)\s+(\d{4})\s*,?\s*n\.\s*(\d+)" % "|".join(_MONTHS), re.I)
_CONFIRMED = re.compile(r"\bHA\s+CONFERMATO\s+L['\u2019]\s*ABROGAZIONE", re.I)


REPEALER_HOOK = None  # tools/regions/region_findings.py: the notes of the regional sources


def repealer(note: str):
    """(key or None, date or None, confirmed) for the act a stub note names: "ARTICOLO ABROGATO DAL
    D.LGS. 31 LUGLIO 2020, N. 101", or "IL D.LGS. 24 MARZO 2025, N. 33 HA CONFERMATO L'ABROGAZIONE"
    (confirmed: the repeal itself may be older)."""
    if REPEALER_HOOK is not None:
        r = REPEALER_HOOK(note)
        if r is not None:
            return r
    note = refs.note_text(note)
    confirmed = bool(_CONFIRMED.search(note))
    m = _BY.search(note)
    start = m.end() if m and not confirmed else 0
    a = _ACT.search(note, start)
    if a and a.start() - start < 40:
        aid = _from_match(a)
        k = refs.resolve_key(aid.kind, aid.date, aid.year, aid.number)
        if k:
            return k, refs.IX["acts"][k].date, confirmed
        if aid.date:
            return None, aid.date, confirmed
    if not m and not confirmed:
        return None, None, False
    dn = _DATE_N.search(note, start)  # "DAL D. M. 30 APRILE 1999, N. 224", "DAL DECRETO 21 DICEMBRE 2010, N. 258"
    if not dn or dn.start() - start > 40:
        return None, None, confirmed
    date = "%s-%02d-%02d" % (dn.group(3), _MONTHS[dn.group(2).lower()], int(dn.group(1)))
    ks = refs.IX["by_dn"].get((date, dn.group(4)), [])
    return (ks[0] if len(ks) == 1 else None), date, confirmed


def add_days(date: str, n: int) -> str:
    import datetime
    d = datetime.date.fromisoformat(date) + datetime.timedelta(days=n)
    return d.isoformat()


_NOT_PLAIN = re.compile(r"[^0-9a-z.\-/]+")


def _label(label: str, article: bool) -> str:
    """A citing article's or comma's label as the key writes it: "Art. 3 bis" is "3-bis" and "13." is "13",
    as tools/desig.py shows a designation. A label that is not one ("Articolo unico", "A)") is written in
    lower case, with hyphens for spaces and no other sign; an empty label gives ""."""
    s = (label or "").strip()
    if article:
        s = re.sub(r"^art(?:icolo|\.)?\s*", "", s, flags=re.I)
    s = s.rstrip(". ")
    if s[:1].isdigit():  # a letter is a letter: "C." is not the Roman numeral
        try:
            return desig.show(desig.parse_desig(s))
        except ValueError:
            pass
    return _NOT_PLAIN.sub("", re.sub(r"\s+", "-", s.lower())).strip(".-")


def reference_key(f: dict) -> str:
    """The reference a finding is about: the citing act, its part, article and comma, and the act, article
    and comma they name. number_keys adds the place where one comma holds it more than once."""
    k = f["citing"] + ("~ann%d" % f["part"] if f.get("part") else "")
    a, c = _label(f.get("article"), True), _label(f.get("comma"), False)
    k += ("~art" + a if a else "") + ("~com" + c if c else "") + "->" + (f.get("target") or "")
    if f.get("d"):
        k += "~art" + desig.show(tuple(f["d"]))
        tc = f.get("target_comma")
        if tc:  # [6, 1] is comma 6 and [25, 2] comma 25-bis
            k += "~com" + desig.show((tc[0], tc[1] if tc[1] > 1 else 0, 0, 0))
    return k


def number_keys(keys: list) -> list:
    """The keys of a list of references in order: each one's own, with "#1", "#2", ... where two or more of
    the list share it. A reference that stands alone carries no number: if a later run finds a second one,
    the first changes its key, and whatever was stored under the old one stops joining instead of joining
    the wrong reference."""
    total, seen, out = collections.Counter(keys), collections.Counter(), []
    for k in keys:
        seen[k] += 1
        out.append(k + ("#%d" % seen[k] if total[k] > 1 else ""))
    return out


def main() -> None:
    import apart  # what is reported apart from the faults; it reads the corpus through refs, like run()
    ix = ixm.load()
    apart.NOW = int(max(a.date for a in ix["acts"].values())[:4])
    apart.REPEALS = apart.load_repeals()
    run(ix, REFS, MODEL, load_reviews(), "S", tier_hook=apart.status_tier, readings=load_vigenza(),
        cure_readings=load_cures())


def run(ix: dict, refs_dir: str, model_dir: str, reviews: dict, prefix: str, words_date=None,
        gated=READ, own_repeal=None, tier_hook=None, cure_scope=None, readings=None, cure_readings=None) -> None:
    """words_date(f): the latest day the citing words may date from (the citing act, or a later act
    that rewrote the comma), for sources that say so in notes; None for state law, where words a
    later act put in carry "((...))" (f["inserted"]). gated: the results that count as faults only
    once a reading confirmed them (reviews). own_repeal: the tier of a fault whose target the citing
    act itself repealed (None: kept as a fault). tier_hook(f, tier): the tier to keep instead (None:
    as found). cure_scope(redirect record): the citing acts a redirect clause covers, None for all
    (None: every clause covers all); a clause with a reading in cure_readings (load_cures) is judged by
    that reading instead. readings: the text in force on a date (load_vigenza)."""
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
    out, aside, summary = [], [], collections.Counter()
    for path in sorted(glob.glob(os.path.join(refs_dir, "*.findings.jsonl.gz"))):
        for line in gzip.open(path, "rt", encoding="utf-8"):
            f = json.loads(line)
            f["_at"] = len(out) + len(aside)  # its place in the files
            citing_date = acts[f["citing"]].date if f["citing"] in acts else ""
            if f["historical"]:
                aside.append(dict(f, citing_date=citing_date))  # no finding, but it keeps its place (key)
                continue
            target = f["target"]
            d = tuple(f["d"]) if f["d"] else None
            res = f["result"]
            ta = acts.get(target)
            rkey, rdate, confirmed = None, None, False
            if res in ("act-repealed", "article-repealed", "comma-repealed", "act-repeal-listed"):
                rkey, rdate, confirmed = repealer(f["detail"])
            elif res == "act-lapsed" and ta:
                rdate = add_days(ta.date, _LAPSE_DAYS)
            # words a later act may have written (state: "((...))"; regional sources: notes that date the comma)
            later_words = bool(f.get("inserted")) or bool(words_date is not None and rdate and words_date(f) >= rdate)
            timing = timing_of(res, citing_date, rdate, confirmed, later_words,
                               readings.get(vigenza_key(target, d, f.get("target_comma"), citing_date)))
            cured_by = None
            if "repealed" in res or "lapsed" in res:
                named = []
                for k, cd, art_e, scope in cures.get(target, ()):
                    # a clause whose words someone read is judged by that reading (cure_of); another one
                    # by the scope the caller gives it
                    if (cd is None or cd == d) and [k, art_e] not in named and (
                            scope is None or f["citing"] in scope or (target, k, art_e) in cure_readings["clauses"]):
                        named.append([k, art_e])
                cured_by, f["cure"] = cure_of(dict(f, repealer=rkey), named, cure_readings)
            if res in gated:
                f["review"] = reviews.get(review_key(f), "not read")
            tier = tier_of(res, cured_by, f.get("review"))
            if own_repeal and tier == "fault" and rkey and rkey == f["citing"]:
                tier = own_repeal
            if tier_hook is not None:
                tier = tier_hook(f, tier)
            f.update({"citing_date": citing_date, "target_title": ta.title[:160] if ta else "",
                      "repealer": rkey, "repeal_date": rdate, "timing": timing, "cured_by": cured_by, "tier": tier})
            out.append(f)
            summary[(tier, res, timing)] += 1

    def order(f):
        return (f["citing_date"], f["citing"], f.get("art_e") or "", f.get("comma_e") or "")

    # the key of each finding: its place is counted among the findings and the references set aside as
    # historical together, in the order the findings are sorted in and, within it, the order of the files
    every = sorted(out + aside, key=lambda f: (order(f), f["_at"]))
    for f, k in zip(every, number_keys([reference_key(f) for f in every])):
        f["key"] = k
        del f["_at"]
    out.sort(key=order)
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


if __name__ == "__main__":
    main()
