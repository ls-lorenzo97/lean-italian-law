"""Name the act behind each citation of a law outside the corpus.

cite.py classifies a citation of another act as outsideCorpus and keeps only
90 characters of the act phrase. This step goes back to the article text,
reads the full act phrase with actref.parse_act (type, date, number, or the
decree a "testo unico" was enacted by) and, where the text does not name the
act, the act in an overlapping AKN <ref> href. Each citation ends as:

  resolved   a state act outside Normattiva's Codici collection: to be checked
  code       an act of the Codici collection (c.p.c., c.p.p., ...): left to the codes
  set_aside  no Italian state act identified (EU act, treaty, "stesso codice", ...)
  unresolved cite.py's verdict stands: unknown words sit between article and act

  python3 -I tools/cited.py        writes data/model/cited.json
"""
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from actref import ActId, from_akn_href, parse_act  # noqa: E402
from cite import CORPUS, _act_after, _gap_ok, from_href, historical  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, "data", "model")
CODICI = os.path.join(ROOT, "data", "raw", "codici")
PHRASE = 500  # characters of act phrase read after a citation
TAG_REACH = 250  # a tag this far after a text citation of the same article repeats it


def codici_acts(folder: str = CODICI) -> frozenset:
    """(date, number) of every act in the Codici collection, from its folder names
    ("REGIO DECRETO_19401028_1443" -> ("1940-10-28", 1443))."""
    out = set()
    for name in os.listdir(folder) if os.path.isdir(folder) else []:
        m = re.search(r"_(\d{4})(\d{2})(\d{2})_(\d+)$", name)
        if m:
            out.add((f"{m[1]}-{m[2]}-{m[3]}", int(m[4])))
    return frozenset(out)


def is_code(act: ActId, codes: frozenset) -> bool:
    """A code is matched on date and number: hrefs name codes by title
    (codice.procedura.civile), the text by enacting decree (regio.decreto)."""
    if act.date:
        return (act.date, act.number) in codes
    return any(d.startswith(f"{act.year:04d}-") and n == act.number for d, n in codes)


def _phrase(text: str, c: dict, self_key: str):
    """(start of the act phrase after the citation, gap ok) or (None, False)."""
    end = c["span"][1]
    key, raw, gap = _act_after(text, end, self_key)
    if raw is None:
        return None, False
    i = text.find(raw, end)
    return (i if i >= 0 else None), _gap_ok(gap)


def _tagged_act(art: dict, c: dict):
    """The act of an AKN <ref> over this citation, if any."""
    s0, e0 = c.get("item", c["span"])
    for r in art.get("tagged_refs", []):
        if r["start"] < max(e0, c["span"][1]) and c["span"][0] < r["end"]:
            h = from_href(r["href"])
            if h and tuple(h[1]) == tuple(c["article"]):
                a = from_akn_href(r["href"])
                if a:
                    return a, r["href"]
    return None, None


# Codes named by title only; the codes thread resolves them through its registry.
_CODE_NAME = re.compile(
    r"(?:(?:del|dello|della|delle|dal|dalla|dalle|al|alle|nel|nelle)\s+)?(?:(?:medesimo|stesso|citato)\s+)?"
    r"(?:codice\s+(?:di\s+procedura|della\s+strada|della\s+nautica|dell['\u2019]ambiente|del\s+consumo|"
    r"della\s+navigazione|antimafia|delle\s+assicurazioni)|codice\b(?!\s+(?:civile|penale))|"
    r"disposizioni\s+(?:per\s+l['\u2019]|di\s+)attuazione)", re.I)


_ANAPHOR = re.compile(r"(?:del|dello|della|dal|dalla|nel|nella|al|alla)\s+(?:medesim[oa]|stess[oa]|citat[oa]|predett[oa]|"
                      r"suddett[oa])\s+(legge|decreto(?:[\s\-]+legge|\s+legislativo)?)\b", re.I)
_ACT_START = re.compile(r"\b(?:legge|decreto|regio|d\.\s?(?:lgs|l|p\.\s?r)|testo\s+unico)\b", re.I)


def _antecedent(text: str, start: int):
    """"della medesima legge" -> the nearest act of that type named before it in the same paragraph."""
    m = _ANAPHOR.match(text, start)
    if not m:
        return None
    noun = " ".join(m.group(1).lower().replace("-", " ").split())
    want = {"legge": ("legge",), "decreto": None, "decreto legge": ("decreto.legge",),
            "decreto legislativo": ("decreto.legislativo",)}[noun]
    para = text.rfind("\n\n", 0, start) + 1
    best = None
    for a in _ACT_START.finditer(text, para, start):
        act = parse_act(text[a.start():a.start() + PHRASE])
        if act and (want is None and act.kind.startswith(("decreto", "regio.decreto")) or want and act.kind in want):
            best = act
    return best


_NOT_GENITIVE = re.compile(r"(?:d?(?:al|alla|allo|ai|agli|all['\u2019])|nel|nello|nella|nei|negli|nell['\u2019])"
                           r"(?![^\W\d_])", re.I)  # "al decreto", "e dal decreto", "nel decreto": not "del"
_NAMES_REPEAL = re.compile(r"abrogazion[ei]\s+(?:del|dello|della|dei|degli|dell['\u2019])\s*$", re.I)


def _loose(text: str, end: int, start: int):
    """Why the act named after a citation may not be its act, or None. "agli articoli 600 e 602,
    nonche' all'articolo 12 del testo unico": another article phrase stands between, and 600
    and 602 are the code's own. "di cui agli articoli 221 e 223, al decreto legislativo n. 188":
    the act is a further complement, not the articles' act."""
    if re.search(r"\barticol", text[end:start], re.I):
        return "another article phrase stands between the article and the act"
    if _NOT_GENITIVE.match(text, start):
        return "the act is not named in the genitive"
    return None


def _words_name_other(text: str, end: int, act) -> bool:
    """"... n. 43 e dall'articolo 452-quaterdieces del codice penale", linked to the D.P.R.:
    the words right after a link name a code or another act, so the link is wrong."""
    m = re.compile(r"[^\W\d_]*(?:\s*,)?\s*").match(text, end)
    after = text[m.end():m.end() + PHRASE]
    if re.match(r"(?:del|dello|della|dal|dalla|nel|nella)\s+(?:codice|cod\.)", after, re.I):
        return True
    other = parse_act(after) if re.match(r"(?:del|dello|della|dei|degli)\s", after, re.I) else None
    return bool(other and act and (other.number, other.year) != (act.number, act.year))


def resolve_article(art: dict, cites: list, self_key: str, codes: frozenset) -> list:
    """Resolution rows for the outsideCorpus and unresolved citations of one article."""
    rows, spans = [], {}
    for c in cites:
        if c["class"] not in ("outsideCorpus", "unresolved"):
            continue
        text = art["heading"] if c["where"] == "heading" else art["text"]
        if c.get("item") and re.fullmatch(r"0\d+", (text or "")[c["item"][0]:c["item"][1]]):
            c = dict(c, article=[0, 0, int((text or "")[c["item"][0]:c["item"][1]]), 0])  # "articolo 03": tools/akn_cited.py
        act, how, href, conflict = None, None, None, None
        start = None
        tagged_only = c["extraction"] == "tagged" and str(c.get("target_raw") or "").startswith("/akn/")
        if tagged_only:
            act, how, href = from_akn_href(c["target_raw"]), "tagged", c["target_raw"]
            if _words_name_other(text or "", c["span"][1], act):
                rows.append(dict(c, status="unresolved", reason="the words after the link name another act"))
                continue
        else:
            start, gap_ok = _phrase(text or "", c, self_key)
            if c["class"] == "unresolved" and not gap_ok:
                rows.append(dict(c, status="unresolved", reason="words between article and act"))
                continue
            why = start is not None and _loose(text, c["span"][1], start)
            if why:
                rows.append(dict(c, status="unresolved", reason=why))
                continue
            if start is not None:
                act = parse_act(text[start:start + PHRASE])
                how = "text" if act else None
            if c["extraction"] == "tagged":
                t, href = _tagged_act(art, c)
                if act and t and (t.date, t.number) != (act.date, act.number) and act.date:
                    conflict = t.key  # the words are the law; the tag is markup (reported)
                if not act and t:
                    act, how = t, "tagged"
        if act is None and c["class"] == "unresolved" and start is not None:
            act = _antecedent(text, start)
            how = "anaphora" if act else None
        if act is None:
            if c["class"] == "unresolved" and start is not None and _CODE_NAME.match(text, start):
                rows.append(dict(c, status="code", reason="named code"))
            elif c["class"] == "unresolved":
                rows.append(dict(c, status="unresolved", reason="act named only by reference"))
            elif start is not None and _CODE_NAME.match(text, start):
                rows.append(dict(c, status="code", reason="named code"))
            else:
                rows.append(dict(c, status="set_aside", reason="no Italian state act identified"))
            continue
        if act.kind == "decreto":  # Normattiva's link for a ministerial decree (/act/decreto/ministero...)
            rows.append(dict(c, status="set_aside", reason="a ministerial decree, not one of the acts downloaded here"))
            continue
        row = dict(c, act_key=act.key, act=act._asdict(), how=how, href=href, tag_conflict=conflict)
        row["status"] = "code" if is_code(act, codes) else "resolved"
        why = row["status"] == "resolved" and (historical(art, c, spans)  # shared with tools/cite.py
                                               or _NAMES_REPEAL.search((text or "")[max(0, c["span"][0] - 40):c["span"][0]])
                                               and "names the repeal of the article")
        if why:
            row.update(status="historical", reason=why)
        rows.append(row)
    # An AKN tag on a comma ("art_71-com5") repeats a text citation of the same article
    # close before it; the words win, and a tag naming another act is recorded as a conflict.
    out = []
    texts = [r for r in rows if r.get("how") in ("text", "anaphora")]
    for r in rows:
        if r["extraction"] == "tagged" and str(r.get("target_raw") or "").startswith("/akn/"):
            twin = [t for t in texts if tuple(t["article"]) == tuple(r["article"]) and t["where"] == r["where"]
                    and t["span"][0] <= r["span"][0] <= t["span"][1] + TAG_REACH]
            if twin:
                if r.get("act_key") and r["act_key"] != twin[0].get("act_key") and not twin[0].get("tag_conflict"):
                    twin[0]["tag_conflict"] = r["act_key"]
                continue
        out.append(r)
    return out


def all_resolved() -> list:
    codes = codici_acts()
    cites = json.load(open(os.path.join(MODEL, "cites.json")))
    by_art: dict = {}
    for c in cites:
        by_art.setdefault((c["citing_act"], c["citing_pos"]), []).append(c)
    rows = []
    for key in CORPUS:
        act = json.load(open(os.path.join(MODEL, f"{key}.json")))
        for i, a in enumerate(act["articles"]):
            rows += resolve_article(a, by_art.get((key, i), []), key, codes)
    return rows


def main(argv: list) -> None:
    rows = all_resolved()
    with open(os.path.join(MODEL, "cited.json"), "w") as f:
        json.dump(rows, f, ensure_ascii=False)
    print(Counter(r["status"] for r in rows))
    print(Counter(r["act_key"] for r in rows if r["status"] == "resolved").most_common())


if __name__ == "__main__":
    main(sys.argv[1:])
