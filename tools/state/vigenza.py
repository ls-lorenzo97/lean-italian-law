"""The text in force on the day a citing act was made, for the references that may be born broken.

  python3 -I tools/state/vigenza.py            read what data/state-vigenza.json lacks
  python3 -I tools/state/vigenza.py --list     only list the readings it lacks

A stub note names the act that repealed a provision ("ARTICOLO ABROGATO DAL D.LGS. 1 SETTEMBRE 1993,
N. 385") and findings.py takes that act's date as the date of the repeal. But a repeal often takes effect
later than the act that orders it: the banking code of 1 September 1993 repealed from 1 January 1994, the
2023 procurement code from 1 July 2023, the 2000 consolidated text on administrative documents from its
entry into force months later. When the citing act is dated after the repealing act, only the text in
force on the citing act's date says whether the reference was dead from the start.

Normattiva serves that text: the page of an act at "!vig=<date>" links its Akoma Ntoso export for that
date. This script downloads it, reads it with the parser of the corpus (parse.py) and judges the cited
provision the way index.py and refs.py judge today's text: the act is gone when all its articles are
stubs, an article or comma is gone when it is a stub. A designation the text of that date does not show,
or that two articles share with different fates, is not a reading.

Reads the findings of the model (data/model/state/findings.jsonl.gz) or, when the model is not there,
the published ones (results/state/findings.csv). Writes data/state-vigenza.json, which findings.py reads,
and keeps the downloaded texts in data/raw/state/vigenza/ (not committed).

Source: Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca dello Stato, licenza CC BY 4.0.
"""
import argparse
import csv
import datetime as dt
import gzip
import hashlib
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import findings  # noqa: E402
import index as ixm  # noqa: E402
import parse  # noqa: E402
import putoff  # noqa: E402
import refs  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
RAW = os.path.join(ROOT, "data", "raw", "state", "vigenza")
MODEL_FINDINGS = os.path.join(ROOT, "data", "model", "state", "findings.jsonl.gz")
PUBLISHED = os.path.join(ROOT, "results", "state", "findings.csv")
SITE = "https://www.normattiva.it"
UA = "Mozilla/5.0 (compatible; open-data research)"
REPEALS = ("act-repealed", "article-repealed", "comma-repealed", "act-repeal-listed")
_EXPORT = re.compile(r"/do/atto/caricaAKN\?dataGU=(\d+)&(?:amp;)?codiceRedaz=([0-9A-Z]+)&(?:amp;)?dataVigenza=\d+")
_DATE = re.compile(r":(\d{4}-\d{2}-\d{2});")


def _value(x):
    """A field of a finding: a list in the model, its JSON text (or "") in the published file."""
    if isinstance(x, str):
        return json.loads(x) if x else None
    return x


def keys_of(rows: list) -> list:
    """For each finding, the reading its timing depends on, or None when the dates decide: the reference
    names a repealed provision and the repealing act is older than the citing act. A repeal put off to a day someone
    read has the day in its line (tools/state/putoff.py), and Normattiva's text would not show it."""
    out = []
    for r in rows:
        date = r.get("citing_date") or (_DATE.search(r["citing"]) or [None, ""])[1]
        if r["result"] in REPEALS and r.get("repeal_date") and date > r["repeal_date"] and not putoff.day_of(r.get("detail")):
            out.append(findings.vigenza_key(r["target"], _value(r["d"]), _value(r.get("target_comma")), date))
        else:
            out.append(None)
    return out


def candidates(rows: list) -> list:
    return sorted({k for k in keys_of(rows) if k}, key=lambda k: (k[0], k[3], k[1] or (), k[2] or ()))


def in_force(act: dict, d, comma):
    """Was the provision in force in this text of the act? True, False, or None when the text does not
    tell: the designation is not there, sits in more than one part, or is shared by a live article and
    a repealed one."""
    status, _ = ixm.status_of(act, set())
    if status != "live":
        return False
    if d is None:
        return True
    d = tuple(d)
    a = ixm.Act(act["kind"], act["date"], act["number"], act.get("title", ""), status, "", ixm.parts_of(act),
                ixm.loose_designations(act["parts"]))
    pi, _ = refs.choose_part(a, d, None)
    if pi is None:
        return None
    fates = {m[d][0] for m in (ixm.article_map([x]) for x in act["parts"][pi]["articles"] if not x.get("noart"))
             if d in m}
    if len(fates) != 1:
        return None  # "Art. 01" and "Art. 1": one designation, two articles
    rep, commi, _, _ = a.parts[pi][1][d]
    if rep:
        return False
    if comma is None:
        return True
    comma = tuple(comma)
    if comma not in commi or not refs.trusted(commi):
        return None
    return not commi[comma]


def download(key: str, date: str, pause: float = 1.2) -> bytes:
    """The act's Akoma Ntoso as in force on the date, from its page on the site. Cached in RAW."""
    os.makedirs(RAW, exist_ok=True)
    path = os.path.join(RAW, hashlib.sha1(f"{key}@{date}".encode()).hexdigest() + ".xml")
    if os.path.exists(path) and os.path.getsize(path) > 500:
        with open(path, "rb") as f:
            return f.read()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    opener.addheaders = [("User-Agent", UA)]
    last = None
    for attempt in range(4):
        try:
            time.sleep(pause)
            with opener.open(f"{SITE}/uri-res/N2Ls?urn:nir:stato:{key}!vig={date}", timeout=120) as f:
                page = f.read().decode("utf-8", "replace")
            m = _EXPORT.search(page)
            if not m:
                return b""  # the site has no text of this act for that date
            time.sleep(pause)
            url = f"{SITE}/do/atto/caricaAKN?dataGU={m.group(1)}&codiceRedaz={m.group(2)}&dataVigenza={date.replace('-', '')}"
            with opener.open(url, timeout=300) as f:
                data = f.read()
            if data.lstrip(b"\xef\xbb\xbf \t\r\n")[:5] == b"<?xml":
                with open(path + ".part", "wb") as o:
                    o.write(data)
                os.replace(path + ".part", path)
                return data
            last = "not an XML document"
        except OSError as e:
            last = repr(e)
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"{key} at {date}: {last}")


def read(key: tuple) -> dict:
    target, d, comma, date = key
    out = {"target": target, "d": list(d) if d else None, "comma": list(comma) if comma else None, "date": date}
    data = download(target, date)
    if not data:
        return dict(out, in_force=None, why="no text for that date")
    act = parse.parse_xml(parse.xml_bytes(data), "vigenza")
    if act["key"] != target:
        return dict(out, in_force=None, why=f"the site answered with {act['key']}")
    verdict = in_force(act, d, comma)
    out.update(in_force=verdict, version=act.get("version"))
    if verdict is None:
        out["why"] = "not told by the text of that date"
    return out


def load_rows() -> list:
    if os.path.exists(MODEL_FINDINGS):
        with gzip.open(MODEL_FINDINGS, "rt", encoding="utf-8") as f:
            return [json.loads(line) for line in f]
    with open(PUBLISHED, newline="") as f:
        return list(csv.DictReader(f))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    p.add_argument("--list", action="store_true", help="print the texts to read, and download nothing")
    a = p.parse_args()
    doc = {"readings": []}
    if os.path.exists(findings.VIGENZA):
        with open(findings.VIGENZA, encoding="utf-8") as f:
            doc = json.load(f)
    have = {findings.vigenza_key(r["target"], r["d"], r["comma"], r["date"]) for r in doc["readings"]}
    todo = [k for k in candidates(load_rows()) if k not in have]
    print(len(have), "readings,", len(todo), "to read")
    if a.list:
        for k in todo:
            print(*k)
        return
    for i, k in enumerate(todo):
        doc["readings"].append(read(k))
        if i % 25 == 24 or i == len(todo) - 1:
            save(doc)
            print(i + 1, "/", len(todo), flush=True)


def save(doc: dict) -> None:
    doc = {
        "about": "For every reference to a repealed provision whose repealing act is older than the citing "
                 "act: was the provision in force on the citing act's date? Read by tools/state/vigenza.py from "
                 "Normattiva's text in force on that date (the act's page at !vig=<date>, Akoma Ntoso export), "
                 "with the parser and the rules of the corpus. in_force null: that text does not tell. "
                 "tools/state/findings.py calls such a reference born broken only when in_force is false.",
        "source": "Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca dello Stato, CC BY 4.0",
        "read_on": doc.get("read_on") or dt.date.today().isoformat(),
        "readings": sorted(doc["readings"], key=lambda r: (r["target"], r["date"], r["d"] or [], r["comma"] or [])),
    }
    with open(findings.VIGENZA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(findings.VIGENZA + ".tmp", findings.VIGENZA)


if __name__ == "__main__":
    main()
