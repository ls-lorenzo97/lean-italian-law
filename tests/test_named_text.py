"""The text that a decree approves has articles of its own: "articolo 7, comma 6, del testo unico" is not article 7 of the decree (named_annex in
tools/state/refs.py)."""
import gzip
import json

import pytest
from test_shortnames import ACTS, L241, act, read  # noqa: F401

D141, RD262 = "decreto.legislativo:2026-08-05;141", "regio.decreto:1942-03-16;262"


def text(numbers, commi):
    return {(n, 0, 0, 0): (False, {(c, 1): False for c in range(1, commi + 1)}, "", {}) for n in numbers}


@pytest.fixture
def place(read, tmp_path, monkeypatch):  # noqa: F811
    """The text of the act and the result for the one article cited: (part, result)."""
    body, tu, pre, code = text(range(1, 10), 4), text(range(1, 372), 8), text(range(1, 32), 2), text(range(1, 2970), 5)
    monkeypatch.setitem(ACTS, D141, act(D141)._replace(parts=[("", body, 9, 0), ("Testo unico", tu, 371, 0), ("Testo unico-Allegato 1", {}, 0, 0)]))
    monkeypatch.setitem(ACTS, RD262, act(RD262)._replace(parts=[("", text([1, 2], 1), 2, 0), ("Codice civile", code, 2969, 0),
                                                               ("Disposizioni sulla legge in generale", pre, 31, 0)]))

    def one(words, after=""):
        read(f"Si applica {words} in quanto compatibile.{after}", region=None, kind="legge", date="2026-10-02")
        rows = [json.loads(x) for x in gzip.open(tmp_path / "refs" / "w.jsonl.gz", "rt", encoding="utf-8")]
        return [(r[5], r[9]) for r in rows if r[4] in (D141, RD262)][0]
    return one


@pytest.mark.parametrize("words, where", [
    # d.lgs. 33/2025, art. 224: "ai sensi dell'articolo 7, comma 6, del testo unico delle disposizioni legislative in materia di adempimenti e accertamento"
    ("l'articolo 7, comma 6, del testo unico delle disposizioni legislative in materia di adempimenti e accertamento", (1, "ok")),
    ("l'articolo 7, comma 6, lettera a), del testo unico in materia di adempimenti e accertamento, di cui al decreto legislativo 5 agosto 2026, n. 141,", (1, "ok")),
    ("l'articolo 7, commi 5 e 6, del testo unico di cui al decreto legislativo 5 agosto 2026, n. 141,", (1, "ok")),
    ("l'articolo 300 del testo unico in materia di adempimenti e accertamento", (1, "ok")), ("l'articolo 400 del testo unico in materia di adempimenti e accertamento", (None, "article-missing")),
    # the decree
    ("l'articolo 7, comma 3, del decreto legislativo 5 agosto 2026, n. 141,", (0, "ok")), ("l'articolo 7, comma 6, del decreto legislativo 5 agosto 2026, n. 141,", (0, "comma-missing")),
    ("l'articolo 7, comma 3, del decreto legislativo 5 agosto 2026, n. 141, recante il testo unico degli adempimenti,", (0, "ok")),
    # the code, and the provisions before it
    ("l'articolo 2 del codice civile", (1, "ok")), ("l'articolo 2, comma 4, del codice civile", (1, "ok")), ("l'articolo 2043 del codice civile", (1, "ok"))])
def test_the_text_called_by_its_name_is_the_one_annexed(words, where, place):
    assert place(words) == where
