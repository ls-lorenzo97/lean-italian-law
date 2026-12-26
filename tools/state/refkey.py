"""The key of a reference: the name a finding keeps from one run to the next (#3).

  CITING[~annP][~artA][~comC]->TARGET[[~annQ]~artD[~comE]][#N]

  decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51~com6
  legge:2006-02-08;54~art4~com1->regio.decreto:1940-10-28;1443~ann1~art710

The citing act and the act named are written as the tools key them. "~ann2" says the words stand in the
second text annexed to the citing act, by its place in the parsed act; the act's own articles write
nothing. After the act named it says the same of the article named, where the tools found that article
in a text (the finding's target_part, #14): art. 710 of the code of civil procedure is art. 710 of the
first text annexed to r.d. 1443/1940, not of the decree. An article the tools placed in no text (it is
missing, or the tools stop at the status of the act and do not choose one of its texts) is written
as the act's own, and target_part tells the two apart. The citing article and comma are their labels,
and the article and comma named are their designations, as tools/desig.py shows one ("Art. 3-bis." is
"3-bis"). "#N" is written where the comma names the same provision more than once, and says which
time this is (number_keys).

tools/state/refs.py gives the key to every reference it reports, where it has every reference of the
comma at hand (the regional tools run the same function); tools/state/findings.py carries it, and
tools/state/gen_lean.py publishes it and refuses two findings with one key.
"""
import collections
import functools
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import desig  # noqa: E402  (tools/desig.py)

_NOT_PLAIN = re.compile(r"[^0-9a-z.\-/]+")


@functools.lru_cache(maxsize=None)
def _label(label: str, article: bool) -> str:
    """A citing article's or comma's label as the key writes it: "Art. 3 bis" is "3-bis" and "13." is "13",
    as tools/desig.py shows a designation. Zeros before the number stay ("01." is comma 01, which an
    amendment put before comma 1), and the number of a footnote after the label goes ("Art. 133 (15)"; a
    comma labelled "(1)" is comma 1). A label that is not a designation ("Articolo unico", "A)") is written
    in lower case, with hyphens for spaces and no other sign; an empty label gives ""."""
    s = (label or "").strip()
    if article:
        s = re.sub(r"^art[a-z]*\.?\s*", "", s, flags=re.I)
    s = re.sub(r"(?<=\S)\s*\(\d+\)$", "", s).rstrip(".) ")
    if s[:1].isdigit():  # a letter is a letter: "C." is not the Roman numeral
        try:
            return re.match(r"0*(?=\d)", s).group() + desig.show(desig.parse_desig(s))
        except ValueError:
            pass
    return _NOT_PLAIN.sub("", re.sub(r"\s+", "-", s.lower())).strip(".-")


def reference_key(f: dict) -> str:
    """The reference a finding is about: the citing act, its part, article and comma, and the act, part,
    article and comma they name. number_keys adds the place where one comma names the provision more than
    once."""
    k = f["citing"] + ("~ann%d" % f["part"] if f.get("part") else "")
    a, c = _label(f.get("article") or "", True), _label(f.get("comma") or "", False)
    k += ("~art" + a if a else "") + ("~com" + c if c else "") + "->" + (f.get("target") or "")
    if f.get("d"):
        k += ("~ann%d" % f["target_part"] if f.get("target_part") else "") + "~art" + desig.show(tuple(f["d"]))
        tc = f.get("target_comma")
        if tc:  # [6, 1] is comma 6, [25, 2] comma 25-bis and [0, 1] comma 01
            k += "~com" + desig.show_comma(tc)
    return k


def gone(reading: dict, keys) -> bool:
    """Whether the row a reading was made of is no longer a row of the findings. A reading names its row by its
    key (data/state-sample.json; data/state-expired-tuning.json too). When no row has the key, the tools no longer
    report the row, or they report it under another key (they now read a comma they did not, or the article
    anew): the two look the same from here, and by its old key a row under another key would name another
    provision. So the reading says it, in "gone", with the reason; ValueError until it does, and where it says
    so of a key that is a row. keys: the keys of the findings."""
    if reading["key"] in keys:
        if reading.get("gone"):
            raise ValueError(f"{reading['key']} is said to be gone, and it is a row of the findings")
        return False
    if not reading.get("gone"):
        raise ValueError(f"{reading['key']} names no row of the findings: if its row is there under another key, write "
                         "the reading by that key; if the tools no longer report it, say why in the reading (\"gone\")")
    return True


def gone_rows(readings: list, keys) -> set:
    """The keys of the readings whose rows are gone (gone). ValueError where a reading and the findings do not
    agree, with every such reading in it, one to a line: after the findings are made again several rows may have
    gone or changed key, and one run says them all."""
    out, bad = set(), []
    for r in readings:
        try:
            if gone(r, keys):
                out.add(r["key"])
        except ValueError as e:
            bad.append(str(e))
    if bad:
        raise ValueError("\n".join(bad))
    return out


_NAMED = re.compile(r"(?P<target>[^~#]+)(?:(?:~ann\d+)?~art(?P<d>[^~#]+)(?:~com(?P<comma>[^~#]+))?)?(?:#\d+)?")


def named(key: str) -> tuple:
    """The provision a key names, as a finding writes it in its columns: the act, the article's designation
    ("[648, 3, 1, 0]") and the comma's ("[25, 2]"), each "" where the key names none. It is reference_key
    read the other way round, for a reading whose row is no longer a finding and which has only its key to
    say what it was about. The text of the act the article stands in ("~ann1") and the place among equal
    references ("#2") are not part of it. A string that is not the key of a reference gives ValueError."""
    m = _NAMED.fullmatch(key.partition("->")[2])
    if not m:
        raise ValueError(f"not the key of a reference: {key!r}")
    d = comma = ""
    if m["d"]:
        d = json.dumps(list(desig.parse_desig(m["d"])))
        if m["comma"]:
            num, _, lat = m["comma"].partition("-")
            c = desig.parse_comma(num, lat) if num.isdigit() else None
            if c is None:
                raise ValueError(f"not the key of a reference: {key!r}")
            comma = json.dumps(c)  # [6, 1] is comma 6, [25, 2] comma 25-bis and [0, 1] comma 01
    return m["target"], d, comma


def number_keys(keys: list) -> list:
    """The keys of a list of references in order: each one's own, with "#1", "#2", ... where two or more of
    the list share it. The list holds every reference read as naming a provision, not only the ones
    reported, so that the number of one does not depend on what was made of the others. A reference that stands alone carries no
    number: if a later run finds a second one, the first changes its key, and whatever was stored under
    the old one stops joining instead of joining the wrong reference. That holds where one becomes two
    or two become one. Where three share a key before or after, a mention that comes or goes moves
    the numbers after it, and what was stored under a numbered key can join another mention."""
    total, seen, out = collections.Counter(keys), collections.Counter(), []
    for k in keys:
        seen[k] += 1
        out.append(k + ("#%d" % seen[k] if total[k] > 1 else ""))
    return out
