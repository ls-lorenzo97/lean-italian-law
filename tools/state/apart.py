"""State faults reported apart from the count: a repeal the source leaves in doubt, a spent provision.

Two kinds of reference to a repealed text are not counted among the faults of state law.

  repeal in doubt   Normattiva marks the provision as repealed, but its own note says the repeal is
                    not whole or not yet sure: it takes effect from an event the note does not date
                    (the repeal "ha effetto dalla data di emanazione degli atti del Presidente ..."),
                    part of the text is left in force, or the Constitutional Court struck down the
                    provision that ordered the repeal. Each case was read in the note and written down in
                    data/state-repeal-reviews.json; nothing is inferred from words. As for the Regions,
                    a text that is repealed and only kept applied for a while ("e' abrogato, ma continua
                    ad essere applicato fino alla data di entrata in vigore dei regolamenti") is not in
                    doubt: the readings of those are in the same file under "kept_applied", unused.

  spent             The reference sits in an annual budget act whose years are over, in a comma that
                    speaks of that year's budget, or in a comma of any other act that authorises or
                    covers spending for named years gone by. Nobody applies those words today, whatever
                    they cite. The rule for a comma is the one written for the Regions
                    (tools/regions/spent.py); what a state budget act is called is added here.

status_tier(f, tier) is the hook tools/state/findings.py gives to run(). The regional classifier
(tools/regions/region_findings.py) asks repeal_in_doubt() too, for a regional law that cites one of
these state provisions.
"""
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(os.path.dirname(HERE), "regions"))
import refs  # noqa: E402
import spent as comma_rules  # noqa: E402  (tools/regions/spent.py)

ROOT = os.path.dirname(os.path.dirname(HERE))
REPEAL_REVIEWS = os.path.join(ROOT, "data", "state-repeal-reviews.json")

NOW = 0  # the year the corpus was read (set by findings.main): a financial year is over when it is earlier
REPEALS = {"conditional": {}, "partial": {}, "provisions": {}}  # load_repeals(), set by findings.main


# --- a repeal the source's note leaves in doubt ---

def load_repeals(path: str = REPEAL_REVIEWS) -> dict:
    """The repeals a reading of Normattiva's notes found conditional, partial or struck down.

    conditional  act -> its entry: every reference to the act is in doubt (none in state law so far)
    partial      act -> its entry: "kept" lists the articles [number, suffix rank] left standing
    provisions   (act, (number, suffix rank)) -> the commi [number, rank] in doubt, None for the whole
                 article; the articles of "provisions" and of "struck" together
    """
    out = {"conditional": {}, "partial": {}, "provisions": {}}
    if not os.path.exists(path) or not os.path.getsize(path):
        return out
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    for kind in ("conditional", "partial"):
        out[kind] = {r["target"]: r for r in doc.get(kind, [])}
    for r in doc.get("provisions", []) + doc.get("struck", []):
        out["provisions"][(r["target"], tuple(r["article"]))] = [tuple(c) for c in r["commas"]] if r.get("commas") else None
    return out


def repeal_in_doubt(f: dict, repeals: dict = None) -> bool:
    """The source marks the provision a finding names as repealed, and its own note leaves that in
    doubt. For an act: the whole of it (conditional), or the articles the repeal left standing and
    the act as a whole (partial). For an article or a comma repealed inside a living act: the article,
    or only the commi the note names; a reference to the article as a whole is in doubt with them."""
    repeals = REPEALS if repeals is None else repeals
    res, d = f["result"], f.get("d")
    if res == "act-repealed":
        if f["target"] in repeals["conditional"]:
            return True
        part = repeals["partial"].get(f["target"])
        return part is not None and (not d or list(d[:2]) in part["kept"])
    if res not in ("article-repealed", "comma-repealed") or not d:
        return False
    key = (f["target"], tuple(d[:2]))
    if key not in repeals["provisions"]:
        return False
    commas = repeals["provisions"][key]
    comma = f.get("target_comma")
    return commas is None or not comma or tuple(comma) in commas


# --- spent budget provisions ---

# l. 11 dicembre 2016, n. 232: from the 2017 budget on, one law holds the budget and, in its first
# section, what the stability law used to hold: hundreds of commi of lasting rules
UNIFIED = "2016-12-11"
_UNIFIED_TITLE = re.compile(r"^\W*bilancio\s+di\s+previsione\s+dello\s+stato\b", re.I)
# what a state budget act is called beside the names the Regions use too: until 1964 each ministry
# had its own "stato di previsione", and the adjustment law is "Disposizioni per l'assestamento"
_STATE_BUDGET = re.compile(r"^\W*(?:stat[oi]\s+di\s+previsione\b"
                           r"|disposizioni\s+per\s+l['’]\s*assestamento\s+del\s+bilancio\s+dello\s+stato\b)", re.I)


def budget_act(title: str, date: str, now: int) -> bool:
    """A state annual budget act (budget, a ministry's "stato di previsione", adjustment, variation,
    provisional exercise, final account) whose years are over: those its title names, else the year
    of the act. Not the budget laws from 2017 on, which carry the old stability law."""
    title = re.sub(r"\s+", " ", title or "")
    if (date or "") >= UNIFIED and _UNIFIED_TITLE.match(title):
        return False
    if comma_rules.budget_act(title, date, now):
        return True
    m = _STATE_BUDGET.match(title)
    if not m or comma_rules._MIXED.search(title[m.end():]):
        return False
    years = comma_rules._years(title) or ([int(date[:4])] if (date or "")[:4].isdigit() else [])
    return bool(years) and max(years) < now


def spent(title: str, date: str, text: str, now: int):
    """"budget law", "spending comma" or None, for a comma (text) of an act (title, date)."""
    if budget_act(title, date, now) and comma_rules.budget_comma(text, now):
        return "budget law"
    if comma_rules.spending_comma(text, now):
        return "spending comma"
    return None


_WINDOW = {"name": None, "texts": {}}


def _squash(t: str) -> str:
    return re.sub(r"\s+", " ", t or "").strip()


def comma_text(f: dict) -> str:
    """The words of the citing comma. The findings come one window of the corpus after the other,
    so each window's file is read once. Old acts have articles of several commi with no id, and
    annexes whose articles have none: among the commi of the finding's part under its ids, the
    citing one is the one that holds the words the finding quotes around its reference, looked
    for in the text as the reader cleaned it (refs.clean). Where they are in none, or in two
    different commi, nothing is guessed. A note is never the citing comma."""
    win = refs.IX.get("src", {}).get(f["citing"])
    if win != _WINDOW["name"]:
        _WINDOW.update(name=win, texts={}, cleaned={})
        path = os.path.join(refs.MODEL, "V", "%s.jsonl.gz" % win) if win else ""
        if path and os.path.exists(path):
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                for line in fh:
                    a = json.loads(line)
                    texts = _WINDOW["texts"].setdefault(a.get("key"), {})
                    for pi, p in enumerate(a.get("parts", [])):
                        for art in p["articles"]:
                            for c in art["c"]:
                                if not c.get("note") and not c.get("x"):
                                    texts.setdefault((art.get("e") or "", c.get("e") or ""), []).append((pi, c.get("t") or ""))
    found = _WINDOW["texts"].get(f["citing"], {}).get((f.get("art_e") or "", f.get("comma_e") or ""), [])
    if f.get("part") is not None:
        found = [x for x in found if x[0] == f["part"]]
    found = [t for _, t in found]
    quoted = _squash(f.get("context"))
    if quoted:
        cleaned = _WINDOW.setdefault("cleaned", {})  # a long act is asked for many times
        for t in found:
            if t not in cleaned:
                cleaned[t] = _squash(refs.clean(t))
        found = [t for t in found if quoted in cleaned[t]]
    found = sorted(set(found))
    return found[0] if len(found) == 1 else ""


# --- the tier ---

def status_tier(f: dict, tier: str) -> str:
    """The tier to keep for a state finding. Only a fault moves: one whose repeal the source leaves
    in doubt is "repeal in doubt"; one in a budget act or a spending comma of years gone by is
    "spent", and f["spent"] says which of the two rules held. The doubt comes first: it is about
    the provision cited, whatever the citing words are."""
    if tier != "fault":
        return tier
    if repeal_in_doubt(f):
        return "repeal in doubt"
    a = refs.IX["acts"].get(f["citing"])
    why = spent(a.title, a.date, comma_text(f), NOW) if a is not None else None
    if why:
        f["spent"] = why
        return "spent"
    return tier
