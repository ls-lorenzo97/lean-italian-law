#!/usr/bin/env python3
"""An act of a Region under its own day and number, where its source gives others.

A key says which act it is: legge.regionale.sicilia:2000-12-23;30. It has the day on which the law was
promulgated. Some pages print another at the head of the act: the day of the bulletin, that of the
vote, or a slip in the day, the year or the number (Sicily's l.r. 30/2000 is of 23 December, its page
says 23 October; Valle d'Aosta's l.r. 6/1998 stands in the Gazzetta as 6/1988). A few pages show the
text of another act.

data/region-keys.json lists these acts, each with the key of the source, the right one and why, and the
acts whose page has another act's text. The converters take them from there (right_acts, called by each
function that writes the acts of a Region), and keep the key of the source in "source_key".

Run as a program it lists the acts whose key is in doubt, with what is known of each, and writes
nothing:

  python3 -I tools/regions/region_keys.py

Three things speak against a day:
- the Gazzetta Ufficiale, 3a Serie Speciale, gives another day to the law with the same number and title;
- the other laws of the Region cite the law with another day (each law counts once);
- the laws of a year are numbered in the order of their days, and the day is out of that order.
An act later than the Gazzetta that prints it is listed too, and so are two acts with one number in one
year: a copy, or a wrong number. Needs
data/model/regions, and the Gazzetta's index if it is there (data/raw/regioni/sources, or $REGIONI_OUT).
"""
import collections
import datetime as dt
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

ROOT = os.path.dirname(os.path.dirname(HERE))
TABLE = os.path.join(ROOT, "data", "region-keys.json")
MONTHS = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre",
          "ottobre", "novembre", "dicembre")

_REGIONS = ("abruzzo", "basilicata", "calabria", "campania", "emilia.romagna", "friuli.venezia.giulia", "lazio",
            "liguria", "lombardia", "marche", "molise", "piemonte", "puglia", "sardegna", "sicilia", "toscana",
            "umbria", "valle.d.aosta", "veneto")

_table = None


def table() -> dict:
    """{"acts": [{key, right, why}], "other_text": [{key, why}]}"""
    global _table
    if _table is None:
        with open(TABLE, encoding="utf-8") as f:
            _table = json.load(f)
        _table["to"] = {r["key"]: r["right"] for r in _table["acts"]}
        _table["not_its_text"] = {r["key"]: r["why"] for r in _table["other_text"]}
    return _table


def right_key(key: str) -> str:
    return table()["to"].get(key, key)


def with_key(law: dict, key: str) -> dict:
    """The act under this key; the key of the source stays in "source_key"."""
    day, _, number = key.split(":", 1)[1].partition(";")
    out = {**law, "key": key, "date": day, "number": number, "source_key": law["key"]}
    if law.get("version") == law["date"]:
        out["version"] = day
    return out


def right_act(law: dict) -> dict:
    key = law.get("key")
    if key in table()["not_its_text"]:
        law = {**law, "parts": [], "text_missing": table()["not_its_text"][key]}
    return with_key(law, right_key(key)) if right_key(key) != key else law


def _articles(law: dict) -> int:
    return sum(len(p["articles"]) for p in law["parts"])


def one_of_each(laws: list) -> list:
    """The acts, each once: the copy that stood under a wrong key goes where the source also has the act
    under the right one, and gives it its text if that one has none. Two pages of the source with one key
    that differ in text or status both stay (region_index puts them together)."""
    out, at = [], {}
    for law in laws:
        same = [i for i in at.get(law["key"], []) if law.get("source_key") != out[i].get("source_key")
                or (out[i]["parts"], out[i]["status"]) == (law["parts"], law["status"])]
        if not same:
            at.setdefault(law["key"], []).append(len(out))
            out.append(law)
            continue
        i = same[0]
        kept, copy = (law, out[i]) if "source_key" in out[i] and "source_key" not in law else (out[i], law)
        if _articles(copy) and not _articles(kept):
            kept = {**kept, **{k: copy[k] for k in ("parts", "source", "source_key") if k in copy}}
            kept.pop("text_missing", None)
        out[i] = kept
    return out


def right_acts(laws) -> list:
    return one_of_each([right_act(a) for a in laws])


def day_in(text: str):
    """The first day written out in the text ("8 agosto 2025", "1° marzo 2004") as "2025-08-08", else None."""
    m = re.search(rf"\b(\d{{1,2}})\s*[°º]?\s+({'|'.join(MONTHS)})\s+(\d{{4}})\b", text, re.I)
    return _day(int(m[3]), MONTHS.index(m[2].lower()) + 1, int(m[1])) if m else None


# --- what speaks against a day ---------------------------------------------------------------

_CITED = re.compile(
    r"\b(?P<act>legg[ei]|l\s?\.?|regolament[oi]|r\s?\.?|reg\s?\.)\s*"
    r"(?P<of>regional[ei]|provincial[ei]|reg\s?\.|prov\s?\.|r\s?\.?|p\s?\.?)\s*(?:del\s+|dell['’]\s*)?"
    rf"(?P<d>\d{{1,2}})\s*[°ºo]?\s*(?:(?P<month>{'|'.join(MONTHS)})\s*|[./-]\s*(?P<m>\d{{1,2}})\s*[./-]\s*)"
    r"(?P<y>\d{4}|\d\d)\b\s*,?\s*n(?:umero|r)?\s*[.°º]*\s*(?P<n>\d+)\b", re.I)


def _day(y: int, m: int, d: int):
    try:
        return dt.date(y, m, d).isoformat()
    except ValueError:
        return None


def _act(kind: str) -> str:
    """"legge" or "regolamento" for the acts that have one series of numbers a year, else ""."""
    act, _, of = kind.partition(".")
    return act if act in ("legge", "regolamento") and of.startswith(("regionale", "provinciale")) else ""


def days_cited(region: str, laws) -> dict:
    """(legge or regolamento, year, number) -> {day: how many laws of the Region cite it with that day}.
    A law does not count for itself."""
    province = region.startswith("provincia.")
    out = collections.defaultdict(lambda: collections.defaultdict(set))
    for law in laws:
        own = (_act(law["kind"]), str(law.get("date"))[:4], str(law.get("number")))
        for c in _CITED.finditer(" ".join(json.dumps(law, ensure_ascii=False).split())):
            if (c["of"][0] in "pP") != province:
                continue
            year = int(c["y"]) if len(c["y"]) == 4 else int(c["y"]) + (1900 if int(c["y"]) > 30 else 2000)
            day = _day(year, MONTHS.index(c["month"].lower()) + 1 if c["month"] else int(c["m"]), int(c["d"]))
            cited = ("legge" if c["act"][0] in "lL" else "regolamento", str(year), c["n"])
            if day and cited != own:
                out[cited][day].add(law["key"])
    return {k: {d: len(by) for d, by in v.items()} for k, v in out.items()}


def out_of_order(days: dict, number: int, day: str) -> int:
    """How many of the four laws before and the four after this number (number -> day) would stand on
    the wrong side of it if it had this day."""
    return (sum(days[n] > day for n in range(number - 4, number) if n in days)
            + sum(days[n] < day for n in range(number + 1, number + 5) if n in days))


def _words(title: str) -> set:
    return set(re.findall(r"[a-zà-ù]{5,}", title.lower().replace("'", " ").replace("’", " ")))


def same_title(a: str, b: str) -> bool:
    a, b = _words(a), _words(b)
    return bool(a & b) and 2 * len(a & b) >= min(len(a), len(b))


def _witnesses(law: dict, acts: list) -> dict:
    """day -> code of the Gazzetta's acts that are this law, but for the one it was read from."""
    return {d: code for d, code, title in acts
            if code not in (law.get("source") or "") and same_title(title, law.get("title") or "")}


def _held(laws) -> dict:
    """(legge or regolamento, year) -> {number: [the acts with it]}"""
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for law in laws:
        if _act(law["kind"]) and law.get("date") and str(law.get("number")).isdigit():
            out[_act(law["kind"]), law["date"][:4]][int(law["number"])].append(law)
    return out


def same_number(laws: list) -> list:
    """The keys of the acts that share a number in one year, though a year has one series of numbers."""
    return [keys for by_number in _held(laws).values() for acts in by_number.values()
            if len(keys := sorted({a["key"] for a in acts})) > 1]


def printed_before(laws) -> list:
    """(key, day of the Gazzetta) of the acts that the Gazzetta they were read from printed before their day."""
    out = []
    for law in laws:
        m = re.search(r"dataPubblicazioneGazzetta=(\d{4}-\d\d-\d\d)", law.get("source") or "")
        if m and m.group(1) < (law.get("date") or ""):
            out.append((law["key"], m.group(1)))
    return out


def doubtful(region: str, laws: list, gazzetta: dict) -> list:
    """The acts whose day is in doubt, each with the key that others give it. gazzetta: (legge or
    regolamento, year, number) -> [(day, code, title)]."""
    cited, held, out = days_cited(region, laws), _held(laws), []
    years = collections.defaultdict(dict)  # (legge or regolamento, number, "-01-30") -> {year: cited}
    for (act, year, n), days in cited.items():
        for day, laws_citing in days.items():
            years[act, n, day[4:]][year] = laws_citing
    for (act, year), by_number in list(held.items()):
        days = {n: min(a["date"] for a in acts) for n, acts in by_number.items()}
        for n, law in [(n, law) for n, acts in by_number.items() for law in acts]:
            day, said, near = law["date"], cited.get((act, year, str(n)), {}), {**days, n: law["date"]}
            gu = _witnesses(law, gazzetta.get((act, year, str(n)), []))
            pub = law.get("pub") if re.match(r"\d{4}-", law.get("pub") or "") else ""
            now, own = out_of_order(near, n, day), said.get(day, 0)

            def doubt(other, others, then):
                key = law["key"].replace(f":{day};", f":{other};", 1)
                out.append({"key": law["key"], "right": key, "gazzetta": gu.get(other, ""), "cited": others,
                            "cited_as_source": own, "out_of_order": now, "out_of_order_then": then, "pub": pub,
                            "title": law.get("title") or "", "source": law.get("source") or ""})

            for other in sorted({*gu, *said} - {a["date"] for a in by_number[n]} - {day}):
                then, others = out_of_order(near, n, other), said.get(other, 0)
                if day in gu or then > now or others < own or (pub and day <= pub < other):
                    continue
                if other in gu or others >= max(3, 3 * own) or (others >= 2 and not own and then < now):
                    doubt(other, others, then)
            if now < 3 and len(by_number[n]) == 1 and (not pub or 0 <= int(pub[:4]) - int(year) <= 1):
                continue  # nothing else against the year: a law of another year that is not held has the day and number too
            for year2, others in sorted(years[act, str(n), day[4:]].items()):  # the same day and number, in another year
                if year2 != year and others > own and not held.get((act, year2), {}).get(n):
                    doubt(f"{year2}{day[4:]}", others, 0)
    return out


def region_named(issuer: str, act: str) -> str:
    """The Region or Province whose act it is, from the issuer and the kind of act as the Gazzetta prints
    them: it files acts of Trentino-Alto Adige under its two Provinces."""
    issuer = issuer.upper()
    if "ALTO ADIGE" in issuer or "TRENTO" in issuer or "BOLZANO" in issuer:
        province = next((p for p in ("trento", "bolzano") if p.upper() in issuer), "")
        return f"provincia.{province}" if province and "PROVINCIALE" in act.upper() else "trentino.alto.adige"
    return next((r for r in _REGIONS if r.upper().replace(".", " ") in re.sub(r"\W", " ", issuer)), "")


def gazzetta_index() -> dict:
    """Region -> (legge or regolamento, year, number) -> [(day, code, title)]; {} without the index."""
    import gu_catalog
    import southcommon
    path = os.path.join(southcommon.SHARED, "sources", "gu-regioni-index.json")
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        acts = json.load(f)["acts"]
    for a in acts:
        m = southcommon.GU_HEAD.match(a["head"])
        if not m or a["code"] in gu_catalog.MISFILED:
            continue
        head = " ".join(m.group(1).upper().split())
        region = region_named(a["emettitore"], head)
        act = next((x for x in ("legge", "regolamento") if head in (x.upper(), f"{x.upper()} REGIONALE", f"{x.upper()} PROVINCIALE")), "")
        day = southcommon.it_date(f"{m.group(2)} {m.group(3)} {m.group(4)}")
        if region and act and day:
            out[region][act, day[:4], m.group(5).rstrip(".,;")].append((day, a["code"], a["title"]))
    return out


def main():
    import common
    gu = gazzetta_index()
    for path in common.models():
        region = os.path.basename(path)[:-len(".jsonl.gz")].replace("-", ".")
        with gzip.open(path, "rt", encoding="utf-8") as f:
            laws = [json.loads(line) for line in f]
        for d in doubtful(region, laws, gu[region]):
            print(json.dumps(d, ensure_ascii=False))
        for key, day in printed_before(laws):
            print(json.dumps({"key": key, "printed": day}, ensure_ascii=False))
        for keys in same_number(laws):
            print(json.dumps({"same number": keys}, ensure_ascii=False))


if __name__ == "__main__":
    main()
