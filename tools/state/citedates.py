"""The date of every state act the text in force cites by type, date and number.

  python3 -I tools/state/citedates.py [--jobs 4] [--only 1990]

Needs data/model/state/index.pkl (tools/state/index.py). Reads the commi in
force of every live act (and of every act a repeal list names that is still
served in force), as tools/state/texts.py does (not Normattiva's
editorial notes, not repeal stubs, not the preamble; in a comma that rewrites
another text, only the new words; not an annexed treaty, agreement or
contract, whose "legge" may be the other party's), and every act named there
by type, date and number ("legge 9 agosto 1990, n. 241", tools/actref.py) is looked up in the
index of every state act:

  ok          an act has that type (up to the royal and lieutenancy variants a
              citation may drop: ItLaw/Checks/Identity.lean, Kind.family), date
              and number
  date        no act has that date and number, and the one act the index holds
              under that number and year has another day or month (its type may
              differ too): the citation's details are wrong. This is the fault.
              The official collection numbers acts in one series per year, laws,
              decree-laws, legislative decrees and regulations alike, so number
              and year name one act; constitutional laws have their own series
  no act      the act named does not exist: the index holds no act under that number and
              year, and either the year is one in which no act of that type was numbered
              ("legge 7 aprile 1038, n. 473", "legge 28 dicembre 2041, n. 448"), or the
              index holds the year's series and the number is beyond its last ("legge 26
              giugno 1990, n. 1651": the last of 1990 is 461), in a year before the
              last of the index, which is not over. The second fault
  type        an act has that date and number, of another type: set aside, as
              the types Normattiva gives the acts of the Kingdom and the names
              drafters gave them disagree too often to be read as faults
  capitals    the citation is written in capitals, as the lists of acts to
              repeal quote each act's title: the words are the old act's (set
              aside, whatever the lookup found)
  split number  the digits of the number run on past those read ("n. 1.350",
              "n. 24-10", "n. 1 18", "n. 2l5"): the number read is not the one written
              (set aside, whatever the lookup found)
  none        the index holds no act under that number and year, and that does not show
              that there is none (set aside): an act of the States before 1861 ("legge 13
              novembre 1859, n. 3725"), a number Normattiva's exports lack ("decreto del
              Presidente della Repubblica 30 giugno 2000, n. 230"), a year held in part,
              a decree of the Italian Social Republic, a royal decree in a list of numbered
              decrees of a minister, whose number is the ministry's ("col regio decreto 7
              agosto 1921, n. 7451, col decreto Ministeriale 7 marzo 1922, n. 1937")
  several     it holds more than one (set aside)
  own series  a decree of the President of the Council, or a "decreto
              presidenziale", under a number the index gives an act of another
              type: the Presidency numbers its internal decrees in a series of
              its own, and so does any other president (set aside)
  two series  the year is one in which the index holds two acts under many
              numbers (TWO_SERIES): the collection had a second series then, so
              a number and year do not name one act; or the citation names the
              supplementary series ("parte supplementare"), which the index
              holds only in those years (set aside)

A wrong date also says, where it can, which act the citation seems to mean: the
one act of the cited type made on the cited date under another number
("number: ..."), or the one with the cited number and day in a year at most
ten years off ("year: ..."). For an act that does not exist, the hint is the one act
of the cited type and date whose number is one digit away, or the one with the cited
number and day in a year one digit away or at most ten years off. A hint is not part of
the proof.

Writes data/model/state/citedates/<window>.jsonl.gz, one row per citation that
is not ok, with its key (as a finding's, tools/state/refkey.py, the act as the
words give it in place of the target), and summary.json with the counts.
tools/state/gen_lean.py states the faults as kernel theorems (StateGen/Dates, StateGen/NoAct).
"""
import argparse
import glob
import gzip
import json
import multiprocessing as mp
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import index as ixm  # noqa: E402
import putoff  # noqa: E402
from actref import KINDS, _ACT, _from_match  # noqa: E402
from commi import amends_other_text  # noqa: E402
from textchecks import blank_old_words  # noqa: E402
from texts import _QUOTED_ERROR, foreign, strip_brackets  # noqa: E402
import refkey  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
MODEL = os.path.join(ROOT, "data", "model", "state")
OUT = os.path.join(MODEL, "citedates")

# The constructors of ItLaw.Checks.Kind (ItLaw/Checks/Identity.lean) and their families: the
# types a citation names most, and .other for every other type.
LEAN_KIND = {"legge": "legge", "legge.costituzionale": "leggeCostituzionale", "decreto.legge": "decretoLegge",
             "decreto.legislativo": "decretoLegislativo", "decreto.del.presidente.della.repubblica": "dpr",
             "decreto.del.presidente.del.consiglio.dei.ministri": "dpcm", "regio.decreto": "regioDecreto",
             "regio.decreto.legge": "regioDecretoLegge", "regio.decreto.legislativo": "regioDecretoLegislativo",
             "decreto.legislativo.luogotenenziale": "decretoLegislativoLuogotenenziale",
             "decreto.legge.luogotenenziale": "decretoLeggeLuogotenenziale",
             "decreto.luogotenenziale": "decretoLuogotenenziale",
             "decreto.legislativo.del.capo.provvisorio.dello.stato": "decretoLegislativoCps",
             # two older names of the same types
             "decreto.presidenziale": "dpr", "decreto.reale": "regioDecreto"}
LEAN_FAMILY = {"regioDecretoLegge": "decretoLegge", "decretoLeggeLuogotenenziale": "decretoLegge",
               "regioDecretoLegislativo": "decretoLegislativo", "decretoLegislativoLuogotenenziale": "decretoLegislativo",
               "decretoLegislativoCps": "decretoLegislativo", "decretoLuogotenenziale": "regioDecreto"}

TWO_SERIES_AT = 10  # numbers held by two acts or more in one year, from which the year had two series
# How far beyond the last number held in a year a cited number must be, for each number of the
# year the index lacks, to be beyond the year's own last (ItLaw.Checks.Unheld.lack)
PER_MISSING = 10
# The first year in which an act of the type can have been numbered (ItLaw.Checks.Kind.since): the
# first bulletins that number laws and decrees are Napoleonic; a decree-law, or a decree with the force
# of law, supposes a parliament (the Statuto of 1848); the first President of the Republic took office in 1948
SINCE, SINCE_FORCE_OF_LAW, SINCE_PRESIDENT = 1800, 1848, 1948
HINT_YEARS = 10  # how far from the cited year a hint for a wrong year looks

IX = None
SLOTS = {}  # (series, year, number) -> [key]
TWO_SERIES = set()  # years
BY_DATE = {}  # (family, date) -> [key]
BY_NUMBER = {}  # (family, number, month-day) -> [key]
HIGHEST = {}  # year -> (the last number of the ordinary series held, how many numbers below it are not)
LAST_YEAR = 0  # the last year with an act


def lean_kind(kind: str) -> str:
    return LEAN_KIND.get(kind, "other")


def family(kind: str) -> str:
    k = lean_kind(kind)
    return LEAN_FAMILY.get(k, k)


def series(kind: str) -> str:
    return "cost" if kind == "legge.costituzionale" else "ord"


def setup(ix: dict) -> None:
    """The lookups below, from an index (tools/state/index.py)."""
    global IX, SLOTS, TWO_SERIES, BY_DATE, BY_NUMBER, HIGHEST, LAST_YEAR
    IX = ix
    slots, by_date, by_number = defaultdict(list), defaultdict(list), defaultdict(list)
    for k, a in ix["acts"].items():
        if not a.date or not str(a.number or "").isdigit():
            continue
        slots[(series(a.kind), a.date[:4], str(int(a.number)))].append(k)
        by_date[(family(a.kind), a.date)].append(k)
        by_number[(family(a.kind), str(int(a.number)), a.date[5:])].append(k)
    held_twice = defaultdict(int)
    for (s, y, _), ks in slots.items():
        if s == "ord" and len(ks) > 1:
            held_twice[y] += 1
    SLOTS, BY_DATE, BY_NUMBER = dict(slots), dict(by_date), dict(by_number)
    TWO_SERIES = {y for y, n in held_twice.items() if n >= TWO_SERIES_AT}
    numbers = defaultdict(set)
    for s, y, n in slots:
        if s == "ord" and int(n):
            numbers[int(y)].add(int(n))
    HIGHEST = {y: (max(ns), max(ns) - len(ns)) for y, ns in numbers.items()}
    LAST_YEAR = max(numbers, default=0)


def mismatch(cited: str, held: str) -> list:
    """What differs between two identities, as ItLaw.Checks.Named.mismatches says it."""
    ck, cd = cited.split(":")[0], cited.split(":")[1].split(";")[0]
    hk, hd = held.split(":")[0], held.split(":")[1].split(";")[0]
    return (["type"] if family(ck) != family(hk) else []) + (["date"] if cd[5:] != hd[5:] else [])


def likely(aid) -> str:
    """The act the citation seems to mean: one of the cited type on the cited date under
    another number, or one with the cited number and day in a year at most HINT_YEARS off."""
    out = []
    same_day = [k for k in BY_DATE.get((family(aid.kind), aid.date), []) if k.split(";")[-1] != str(aid.number)]
    if len(same_day) == 1:
        out.append("number: " + same_day[0])
    near = [k for k in BY_NUMBER.get((family(aid.kind), str(aid.number), aid.date[5:]), [])
            if 0 < abs(int(k.split(":")[1][:4]) - aid.year) <= HINT_YEARS]
    if len(near) == 1:
        out.append("year: " + near[0])
    return "; ".join(out)


def one_digit_away(a: str, b: str) -> bool:
    """One digit written wrong, left out or put in: "1990" and "1090", "165" and "1651"."""
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    a, b = sorted((a, b), key=len)
    return len(b) == len(a) + 1 and any(b[:i] + b[i + 1:] == a for i in range(len(b)))


def likely_instead(aid) -> str:
    """The act a citation of no act seems to mean: one of the cited type and date with a number one
    digit away, or one with the cited number and day in a year one digit away or at most HINT_YEARS off."""
    out = []
    same_day = [k for k in BY_DATE.get((family(aid.kind), aid.date), []) if one_digit_away(k.split(";")[-1], str(aid.number))]
    if len(same_day) == 1:
        out.append("number: " + same_day[0])
    near = [k for k in BY_NUMBER.get((family(aid.kind), str(aid.number), aid.date[5:]), [])
            if one_digit_away(k.split(":")[1][:4], f"{aid.year:04d}") or abs(int(k.split(":")[1][:4]) - aid.year) <= HINT_YEARS]
    if len(near) == 1:
        out.append("year: " + near[0])
    return "; ".join(out)


# the Italian Social Republic, from its proclamation to its end, kept a collection of its own: "decreto
# legislativo 14 settembre 1944, n. 563, del Governo della sedicente Repubblica sociale italiana"
RSI_FROM, RSI_TO = "1943-09-23", "1945-04-25"
RSI_KINDS = {"decreto.legislativo", "decreto.legge", "legge"}


def since(kind: str) -> int:
    """Mirror of ItLaw.Checks.Kind.since."""
    if lean_kind(kind) == "dpr":
        return SINCE_PRESIDENT
    return SINCE_FORCE_OF_LAW if family(kind) in ("decretoLegge", "decretoLegislativo") else SINCE


def lack(kind: str, year: int, number: int, highest: int, missing: int, last_year: int) -> list:
    """Mirror of ItLaw.Checks.Unheld.lack: why no act has this number and year."""
    if year < since(kind) or year > last_year:
        return ["year"]
    # the last year of the index is not over, and its last number is not known
    return ["number"] if year < last_year and highest and number > highest + PER_MISSING * missing else []


# the Presidency of the Council numbers its internal decrees in a series of its own
# ("decreto del Presidente del Consiglio dei ministri 6 novembre 2015, n. 5"); a "decreto presidenziale" can be of any president
OWN_SERIES = {"decreto.del.presidente.del.consiglio.dei.ministri", "decreto.presidenziale"}


def judge(aid) -> dict:
    """The lookup of one cited identity: result, the act held under its number and year, how
    many acts are held there, what differs, and a hint."""
    cited = aid.key
    slot = SLOTS.get((series(aid.kind), str(aid.year), str(aid.number)), [])
    row = {"result": "ok", "cited": cited, "held": "", "hits": len(slot), "mismatch": [], "likely": "",
           "highest": 0, "missing": 0}
    if cited in IX["acts"]:
        return row
    same = IX["by_dn"].get((aid.date, str(aid.number)), [])
    if any(family(IX["acts"][k].kind) == family(aid.kind) for k in same):
        return row
    if same:
        return dict(row, result="type", held=same[0], mismatch=mismatch(cited, same[0]))
    if str(aid.year) in TWO_SERIES:
        return dict(row, result="two series")
    if not slot:
        if series(aid.kind) == "ord" and aid.kind not in OWN_SERIES:
            row["highest"], row["missing"] = HIGHEST.get(aid.year, (0, 0))
        why = lack(aid.kind, aid.year, int(aid.number), row["highest"], row["missing"], LAST_YEAR)
        if not why or (aid.kind in RSI_KINDS and RSI_FROM <= aid.date <= RSI_TO):
            return dict(row, result="none")
        return dict(row, result="no act", mismatch=why, likely=likely_instead(aid))
    if len(slot) > 1:
        return dict(row, result="several")
    if aid.kind in OWN_SERIES and family(IX["acts"][slot[0]].kind) != family(aid.kind):
        return dict(row, result="own series", held=slot[0])
    return dict(row, result="date", held=slot[0], mismatch=mismatch(cited, slot[0]), likely=likely(aid))


# signs a scan of the Gazzetta puts between "decreto" and "legge" (a soft hyphen, "=", a dash)
_DASHES = {0xad: "-", ord("="): "-", **{c: "-" for c in range(0x2010, 0x2016)}}
# "decreti-legge 3 aprile 1985, n. 114, e 13 luglio 1985, n. 255": the first is a decree-law
_PLURAL = re.compile(r"\bdecreti(?=[\s\-]+legge\b)", re.I)
# an update note Normattiva left in the text of the comma ("---- AGGIORNAMENTO (1) La L. ... ha disposto")
_NOTE = re.compile(r"AGGIORNAMENTO\s*\(\d+")
# a type word glued to the word before ("decreti-legge" seen as "legge"): not a type of its own
_GLUED = re.compile(r"[\w\-]$")
# the end of the words an amendment replaces ('le parole: "legge 22 dicembre 1990, n. 441" sono
# sostituite'), for a comma whose quotes run out of step: a closing quote right after a word, then the
# verb in lower case ('sostituito dal seguente: "Sono abrogati ..."' is the new text, and the act's own)
_OLD_WORDS = re.compile(r"[^\"“”«»]{0,300}?(?<=\S)[\"”»]\s*,?\s*(?:ovunque\s+ricorr\w+\s*,)?\s*"
                        r"(?:sono|è|e'|vengono|viene)\s+(?:sostituit|soppress|abrogat)")
# "regio decreto 4 aprile 1889, n. 3240 (serie 3ª, parte supplementare)": the series the
# collection kept apart until 1910, which the index holds only for some years
# "n. 1.350", "n. 24-10", "n. 1 18", "n. 870/1178": the digits of the number run on past
# those read, so the number read is not the number written. So does "n. 2l5", with a letter for a digit
_RUN_ON = re.compile(r"[.,\-/]?\d| \d|[lLiIoO](?:\d|\b)")
_SUPPLEMENTARY = re.compile(r"\s*\([^()]{0,40}?parte\s+supplementare", re.I)


# "col regio decreto 7 agosto 1921, n. 7451, col decreto Ministeriale 7 marzo 1922, n. 1937": the decrees
# of one list, numbered in the register of the ministry that made them and not in the collection
_MINISTRY = re.compile(r"\bdecret[oi]\s+ministerial[ei]\s+\d{1,2}\s*[°º]?\s+[a-z]+\s+\d{4},?\s+n\.?\s*\d", re.I)


def prepare(t: str) -> str:
    """The words of a comma that are its own, same length: amendment brackets out, the old words
    of an amendment blanked, an update note blanked, the dashes of a decree-law read as one."""
    t = strip_brackets(t).translate(_DASHES)
    t = _PLURAL.sub(lambda m: m.group(0)[:-1] + ("O" if m.group(0)[-1].isupper() else "o"), t)
    note = _NOTE.search(t)
    if note:
        t = t[:note.start()] + " " * (len(t) - note.start())
    if amends_other_text(t):
        t = blank_old_words(t)
    return t


def judge_text(raw: str) -> list:
    """Every act named in the comma by type, date and number, with its lookup."""
    t = prepare(raw)
    out = []
    for m in _ACT.finditer(t):
        if not m.group("n"):
            continue  # no day and month: nothing to check
        k = next(i for i in range(len(KINDS)) if m.group(f"k{i}"))
        s = m.start(f"k{k}")
        if _GLUED.search(t, max(0, s - 1), s) or _QUOTED_ERROR.search(t, max(0, s - 80), s):
            continue
        if _OLD_WORDS.match(t, m.end()):
            continue  # the words an amendment replaces, where the quotes are out of step for blank_old_words
        row = judge(_from_match(m))
        surface = re.sub(r"\s+", " ", t[s:m.end()])
        if row["result"] != "ok" and surface == surface.upper():
            row["result"] = "capitals"
        elif row["result"] != "ok" and _RUN_ON.match(t, m.end()):
            row["result"] = "split number"
        elif row["result"] != "ok" and _SUPPLEMENTARY.match(t, m.end()):
            row["result"] = "two series"
        context, kind = t[max(0, s - 160):m.end() + 100], row["cited"].split(":")[0]
        if row["mismatch"] == ["number"] and family(kind) in ("regioDecreto", "dpr") and _MINISTRY.search(context):
            row.update(result="none", mismatch=[], likely="")
        row.update(surface=surface, span=[s, m.end()], context=context)
        out.append(row)
    return out


def check_text(raw: str) -> list:
    return [r for r in judge_text(raw) if r["result"] != "ok"]


def process(job) -> tuple:
    path, out = job
    win = os.path.basename(path)[:-len(".jsonl.gz")]
    stats, read = {}, []  # every citation of the window, in the order of its words
    with gzip.open(path, "rt", encoding="utf-8") as f, gzip.open(out + ".tmp", "wt", encoding="utf-8") as o:
        for line in f:
            act = putoff.marked(json.loads(line))
            key = act.get("key")
            a = IX["acts"].get(key) if key else None
            if a is None or a.status not in ("live", "repeal-listed") or IX.get("src", {}).get(key, win) != win:
                continue
            for pi, part in enumerate(act["parts"]):
                if foreign(act, pi):
                    continue  # an annexed treaty, agreement or contract: its laws may be the other party's
                for art in part["articles"]:
                    if art.get("x"):
                        continue
                    for c in art.get("c", []):
                        if c.get("note") or c.get("x") or not c.get("t"):
                            continue
                        for r in judge_text(c["t"]):
                            read.append({"act": key, "part": pi, "article": art.get("n"), "art_e": art.get("e"),
                                         "comma": c.get("n"), **r})
        # the key, as a finding's (tools/state/refkey.py): the act as the words give it is the target, and "#N"
        # tells apart the same act named twice where the citing labels are the same. Every citation read counts,
        # found or not, so the number of a row does not depend on what was made of the others; the count runs
        # over the window, as tools/state/refs.py counts, since a window can hold two records of one act
        keys = refkey.number_keys([refkey.reference_key({"citing": r["act"], "part": r["part"], "article": r["article"],
                                                          "comma": r["comma"], "target": r["cited"]}) for r in read])
        for r, k in zip(read, keys):
            stats["checked"] = stats.get("checked", 0) + 1
            if r["result"] == "ok":
                continue
            stats[r["result"]] = stats.get(r["result"], 0) + 1
            o.write(json.dumps(dict(r, key=k), ensure_ascii=False) + "\n")
    os.replace(out + ".tmp", out)
    return win, stats


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--only", default="")
    a = p.parse_args()
    setup(ixm.load())
    src = sorted(glob.glob(os.path.join(MODEL, "V", "*.jsonl.gz")))
    if a.only:
        src = [s for s in src if a.only in os.path.basename(s)]
    os.makedirs(OUT, exist_ok=True)
    jobs = [(s, os.path.join(OUT, os.path.basename(s))) for s in src]
    total = {}
    with mp.get_context("fork").Pool(a.jobs) as pool:
        for _, stats in pool.imap_unordered(process, jobs):
            for k, v in stats.items():
                total[k] = total.get(k, 0) + v
    if not a.only:
        with open(os.path.join(OUT, "summary.json"), "w") as f:
            json.dump({"counts": dict(sorted(total.items())), "two_series": sorted(TWO_SERIES),
                       "last_year": LAST_YEAR}, f, indent=1)
            f.write("\n")
    for k in sorted(total):
        print("  %-12s %8d" % (k, total[k]))
    print("  two series:", ", ".join(sorted(TWO_SERIES)))


if __name__ == "__main__":
    main()
