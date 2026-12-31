"""An article written beside its act, with no "della" between the two (tools/state/refs.py): "art. 9, d.P.R. 249/1961", "l. 241/1990, art. 5"."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools", "state")]

import refs as R  # noqa: E402

L241, L689, DPR, OWN = "legge:1990-08-07;241", "legge:1981-11-24;689", "decreto.del.presidente.della.repubblica:2000-12-28;445", R.SELF


@pytest.fixture
def read(monkeypatch):
    acts = (L241, L689, DPR)
    by = {}
    for k in acts:
        kind, _, rest = k.partition(":")
        by[kind, rest[:4], rest.partition(";")[2]] = [k]
    monkeypatch.setattr(R, "IX", {"acts": dict.fromkeys(acts), "by_dn": {}, "by_kyn": by})

    def one(t, tags=()):
        ctx = R.Ctx({"key": "legge:2005-02-02;7", "date": "2005-02-02"}, 0, {}, set())
        return [(r["d"] and r["d"][0], r["comma"] and r["comma"][0], r["key"]) for r in R.extract(ctx, 0, t, list(tags))]
    return one


@pytest.mark.parametrize("t, found", [
    ("(art. 5, L. 7 agosto 1990, n. 241)", [(5, None, L241)]),
    ("l'art. 5 L. n. 241 del 1990 concernente", [(5, None, L241)]),
    ("Art. 6, comma 2, D.P.R. n. 445/2000", [(6, 2, DPR)]),
    ("(art. 85, comma 1, lettera b) d.P.R. 445/2000)", [(85, 1, DPR)]),
    ("(art.5 L.241/1990)", [(5, None, L241)]),
    ("Artt. 4 e 5, L. 241/1990", [(4, None, L241), (5, None, L241)]),
    # as with the whole name
    ("(art. 5, legge 7 agosto 1990, n. 241)", [(5, None, L241)])])
def test_an_act_whose_short_name_follows_the_article_is_the_one_of_the_article(t, found, read):
    assert read(t) == found


def test_the_letters_of_a_comma_are_no_act(read):
    assert read("all'art. 5, comma 1, lettere d. e l. si aggiunge") == [(5, 1, OWN)]
    assert read("all'art. 5, comma 1, lett. l. 241 posti") == [(5, 1, OWN)]


@pytest.mark.parametrize("t, found", [
    ("ai sensi della legge 7 agosto 1990, n. 241, articolo 5, comma 2;", [(5, 2, L241)]),
    ("(L. 7 agosto 1990, n. 241, art. 5)", [(5, None, L241)]),
    ("ai sensi della L. 241/1990 art. 5", [(5, None, L241)]),
    ("legge 7 agosto 1990, n. 241 (Nuove norme sul procedimento), artt. 4 e 5.", [(4, None, L241), (5, None, L241)]),
    ("legge 7 agosto 1990, n. 241 \u00abNuove norme\u00bb, art. 5.", [(5, None, L241)]),
    # the articles that follow the first
    ("(L. 241/1990, art. 5, comma 2, e art. 6; art. 7)", [(5, 2, L241), (6, None, L241), (7, None, OWN)])])
def test_an_act_right_before_the_article_is_the_one_of_the_article(t, found, read):
    assert read(t) == found


@pytest.mark.parametrize("t, found", [
    ("ai sensi della legge 7 agosto 1990, n. 241, e dell'articolo 5.", [(5, None, OWN)]),
    ("ai sensi della legge 7 agosto 1990, n. 241. Art. 5", [(5, None, OWN)]),
    ("ai sensi della legge 7 agosto 1990, n. 241, articolo 5 della presente legge.", [(5, None, OWN)]),
    ("ai sensi della legge 7 agosto 1990, n. 241, articolo 5 della legge 24 novembre 1981, n. 689.", [(5, None, L689)])])
def test_an_article_with_words_of_its_own_is_not_of_the_act_before(t, found, read):
    assert [r for r in read(t) if r[0]] == found


def test_in_a_list_the_first_word_says_which_comes_first(read):
    # l.r. Sicilia 14 May 1984, n. 21: "(L.R. 14 maggio 1984, n. 21, art. 9, L.R. 17 luglio 1987, n. 31, artt. 4 e 5, L. ..."
    assert read("(L. 7 agosto 1990, n. 241, art. 5, L. 24 novembre 1981, n. 689, artt. 6 e 7, D.P.R. n. 445/2000, art. 8)") == [
        (5, None, L241), (6, None, L689), (7, None, L689), (8, None, DPR)]
    assert read("(art. 5, L. 7 agosto 1990, n. 241, art. 6, comma 1, L. 24 novembre 1981, n. 689, art. 7, D.P.R. n. 445/2000)") == [
        (5, None, L241), (6, 1, L689), (7, None, DPR)]
    # with no comma before the act the article is its own, and so in brackets, or on a line of its own
    assert read("L. 7 agosto 1990, n. 241, art. 5 L. 24 novembre 1981, n. 689") == [(5, None, L689)]
    # d.P.G.R. Abruzzo: "all'articolo 65 del d.p.r. 380/2001 (articolo 8, comma 6, l.r. 28/2011)"
    for t in ("L. 7 agosto 1990, n. 241 (art. 5, comma 1, L. 24 novembre 1981, n. 689)", "L. 7 agosto 1990, n. 241 (Norme) art. 5, comma 1, L. 24 novembre 1981, n. 689",
              "L. 7 agosto 1990, n. 241\nArt. 5, comma 1, L. 24 novembre 1981, n. 689"):
        assert read(t) == [(5, 1, L689)]
    # l.r. Valle d'Aosta 43/1993: "Legge regionale 1 dicembre 1992, n. 66 art. 2, legge regionale 26 maggio 1993, n. 43"
    assert read("L. 7 agosto 1990, n. 241 art. 5, L. 24 novembre 1981, n. 689") == [(5, None, L241)]


def test_a_list_that_begins_with_an_act_and_ends_with_one_is_read_by_what_joins_its_items(read):
    # l.r. Sardegna 21/2000, art. 28: "(L.R. 14 dicembre 1976, n. 67, art. 33, L.R. 7 maggio 1981, n. 14, ... e art. 21, L.R. 29 aprile 1994, n. 18)":
    # the first act is cited whole, and each article is of the act after it
    a, b, c = "L. 7 agosto 1990, n. 241", "L. 24 novembre 1981, n. 689", "D.P.R. n. 445/2000"
    assert [r for r in read(f"({a}, art. 5, {b} e art. 7, {c})") if r[0]] == [(5, None, L689), (7, None, DPR)]
    # l.r. Sardegna 33/1995, art. 41
    assert [r for r in read(f"({a}, art. 5, {b} e art. 7, comma 4, della presente legge)") if r[0]] == [(5, None, L689), (7, 4, OWN)]
    # the first of the list is an article, whatever whole acts follow
    assert [r for r in read(f"(art. 5, {a}, {b}, art. 7, {c})") if r[0]] == [(5, None, L241), (7, None, DPR)]
    # "e" before the last act: the article before it is of the act that precedes
    assert [r for r in read(f"({a}, art. 5, e {b})") if r[0]] == [(5, None, L241)]
    # the last of the list is an article, whatever whole acts come before
    assert [r for r in read(f"({c}, {a}, art. 5, {b}, art. 7)") if r[0]] == [(5, None, L241), (7, None, L689)]


def test_a_list_that_does_not_say_which_comes_first_leaves_its_articles_unresolved(read):
    # l.r. Sardegna 26/1999, art. 9: "(..., n. 40, art. 1, L.R. 27 agosto 1992, n. 17, art. 35, comma 3, lett. b), L.R. 9 dicembre 1997, n. 32)"
    a, b, c = "L. 7 agosto 1990, n. 241", "L. 24 novembre 1981, n. 689", "D.P.R. n. 445/2000"
    assert [r for r in read(f"({a}, art. 5, {b}, art. 7, comma 3, lett. b), {c})") if r[0]] == [(5, None, R.UNRES), (7, 3, R.UNRES)]
    assert [r for r in read(f"({a}, art. 5, {b})") if r[0]] == [(5, None, R.UNRES)]


def test_an_article_on_the_line_after_the_act_is_another_row(read):
    assert read("L. 7 agosto 1990, n. 241\nArt. 5 - Sanzioni") == [(5, None, OWN)]
    assert read("L. 7 agosto 1990, n. 241,\nart. 5") == [(5, None, L241)]


def test_a_link_on_the_act_beside_the_article_is_not_a_second_citation(read):
    t = "(art. 5, L. 7 agosto 1990, n. 241)"
    link = (t.index("L."), t.index(")"), "/akn/it/act/legge/stato/1990-08-07/241/!main")
    assert read(t, [link]) == [(5, None, L241)]
    t = "(L. 7 agosto 1990, n. 241, art. 5)"
    link = (1, t.index(", art"), "/akn/it/act/legge/stato/1990-08-07/241/!main")
    assert read(t, [link]) == [(5, None, L241)]
