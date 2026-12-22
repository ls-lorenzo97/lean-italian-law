"""Second copies: a source sometimes prints the same comma, or the same article, twice.

Each copy would be read as a provision of its own, and every reference in it would be counted twice
(issue 10). The converters keep the first print and leave out the copies. A copy has the same number
and the same words; two versions of a comma or of an article, with any word changed, both stay,
because the page does not say which one is in force.

commi_once     "1, 2, 1, 2" is "1, 2": a run of commi printed again right after itself
               (D.P.R. 315/1997, art. 2; Sardegna, l.r. 29/1998, art. 5)
articles_once  the articles of one part, each kept once (Basilicata, l.r. 30/2001: the page prints
               articles 1 to 12, then 2 to 12, then 3 to 12 ...)
law_once       both, on every part of a law; an annex is read apart from the law it is attached to
"""
import re

_NOTE_NUM = re.compile(r"\(\(\d+\)\)")  # Normattiva's "((3))": the number of a note, not text


def _words(s) -> str:
    return " ".join(_NOTE_NUM.sub(" ", s or "").split())


def _comma(c: dict) -> tuple:
    return _words(c.get("n")), _words(c["t"]), bool(c.get("note"))


def commi_once(commi: list) -> list:
    """The commi without a run that repeats the run right before it. A run needs a comma with a
    number and text: lines with no number ("OMISSIS", the rules of a table) may well repeat. Two runs
    with other commi between them stay: they can be two lists of the same article."""
    out, keys, i = list(commi), [_comma(c) for c in commi], 0
    while i < len(out):
        for k in range(1, (len(out) - i) // 2 + 1):
            if keys[i] == keys[i + k] and keys[i:i + k] == keys[i + k:i + 2 * k] \
                    and any(n and t for n, t, _ in keys[i:i + k]):
                del out[i + k:i + 2 * k], keys[i + k:i + 2 * k]
                break
        else:
            i += 1
    return out


def articles_once(articles: list) -> list:
    """The articles without the later ones that have the same number, heading and commi as one
    before. An article with no number or no text stays: nothing shows that it is a copy."""
    seen, out = set(), []
    for a in articles:
        key = (_words(a["n"]).lower(), _words(a["h"]), tuple(_comma(c) for c in a["c"]))
        if key[0] and any(t for _, t, _ in key[2]):
            if key in seen:
                continue
            seen.add(key)
        out.append(a)
    return out


def law_once(law: dict) -> dict:
    """Leaves the second copies out of a converted law, in place."""
    for part in law.get("parts", []):
        for a in part["articles"]:
            a["c"] = commi_once(a["c"])
        part["articles"] = articles_once(part["articles"])
    return law
