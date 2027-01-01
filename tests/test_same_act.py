"""An act named again: "dell'articolo 13 della legge stessa", "dell'art. 94 del d.P.R. n. 382" (tools/state/refs.py, tools/regions/region_refs.py)."""
import ast

import pytest
from test_shortnames import ACTS, D42, D152, L241, LR5, LR16, OUT, act, read  # noqa: F401
import refs as R

NONE = R.UNRES
DPR380 = "decreto.del.presidente.della.repubblica:2001-06-06;380"
DM123 = "decreto:2000-03-27;123"
USE = "Si applica l'articolo 21 {} in quanto compatibile."


@pytest.fixture
def last(read, monkeypatch):  # noqa: F811
    """The act of article 21 in a law of the State, or in one of a Region."""
    monkeypatch.setitem(ACTS, DPR380, act(DPR380))

    def one(*articles, region=None, kind="legge"):
        rows = [r for r in read(*articles, region=region, kind=kind) if r[1] == 21]
        assert len(rows) == 1, rows
        return rows[0][2]
    return one


@pytest.mark.parametrize("words", [
    # l. 236/1990, art. 8; r.d. 1101/1939, art. 72; l. 68/1961, art. 4; d.lgs. 1096/1948, art. 1
    "della legge stessa", "della legge medesima", "della legge predetta", "della legge citata", "della legge suddetta", "della legge succitata",
    "della legge anzidetta", "della legge sopracitata", "della legge sovracitata", "della legge sopra citata"])
def test_the_law_itself_is_the_last_law_named(words, last):
    assert last(["La quota prevista dall'articolo 6 della legge 7 agosto 1990, n. 241, spetta a tutti.", USE.format(words)]) == L241
    assert last(["Il decreto legislativo 3 aprile 2006, n. 152, si applica.", USE.format(words)]) == NONE


def test_the_decree_itself_says_its_kind(last):
    past = "La quota prevista dal decreto legislativo 3 aprile 2006, n. 152, e dalla legge 7 agosto 1990, n. 241, spetta a tutti. "
    assert last(past + USE.format("del decreto legislativo medesimo")) == D152
    assert last(past + USE.format("del decreto legislativo stesso")) == D152


def test_the_law_itself_may_be_the_one_that_speaks(last):
    """"entrata in vigore della presente legge ... dall'articolo 3 della legge stessa": which of the two is not said."""
    past = "La quota prevista dalla legge 7 agosto 1990, n. 241, spetta dalla data di entrata in vigore della presente legge. "
    for words in ("della legge stessa", "della stessa legge", "della medesima legge"):
        assert last(past + USE.format(words)) == NONE
    assert last("Dalla data di entrata in vigore della presente legge spetta la quota prevista dalla legge 7 agosto 1990, n. 241. "
                + USE.format("della legge stessa")) == L241


@pytest.mark.parametrize("later", [
    "come modificata dalla legge 4 maggio 1983, n. 184,", "modificata dall'articolo 3, comma 1, della legge 4 maggio 1983, n. 184,",
    "come modificata dal decreto legislativo 22 gennaio 2004, n. 42, e dalla legge 4 maggio 1983, n. 184,",
    "e successive modifiche introdotte con la legge 4 maggio 1983, n. 184,", "come da ultimo sostituita dalla legge 4 maggio 1983, n. 184,"])
@pytest.mark.parametrize("words", ["della legge stessa", "della medesima legge"])
def test_the_law_that_amended_it_is_not_the_law_itself(later, words, last):
    assert last(f"La quota prevista dalla legge 7 agosto 1990, n. 241, {later} spetta a tutti. " + USE.format(words)) == L241


def test_a_law_outside_the_collection_is_the_law_itself_too(last):
    past = "La quota prevista dalla legge 7 agosto 1990, n. 241, e dalla legge 4 maggio 1983, n. 184, spetta a tutti. "
    assert last(past + USE.format("della legge stessa")) == OUT


def test_the_law_that_converted_a_decree_is_not_said_for_sure(last):
    past = "La quota prevista dal decreto-legge 30 dicembre 1979, n. 663, convertito, con modificazioni, dalla legge 7 agosto 1990, n. 241, spetta. "
    assert last(past + USE.format("della legge stessa")) == NONE


# --- the number alone ------------------------------------------------------------------------

@pytest.mark.parametrize("before, words, key", [
    # d.P.R. 895/1983, articolo unico: "all'art. 99 del d.P.R. 11 luglio 1980, n. 382 ... dell'art. 94 del decreto del Presidente della Repubblica n. 382"
    ("dal decreto legislativo 3 aprile 2006, n. 152,", "del decreto legislativo n. 152", D152), ("dal decreto legislativo 3 aprile 2006, n. 152,", "del d.lgs. n. 152", D152),
    ("dal decreto legislativo 3 aprile 2006, n. 152,", "del decreto n. 152", D152), ("dalla legge 7 agosto 1990, n. 241,", "della legge n. 241", L241),
    ("dal decreto del Presidente della Repubblica 6 giugno 2001, n. 380,", "del decreto del Presidente della Repubblica n. 380", DPR380),
    ("dal decreto del Presidente della Repubblica 6 giugno 2001, n. 380,", "del d.P.R. n. 380", DPR380),
    ("dal decreto legislativo 3 aprile 2006, n. 152, come modificato dal decreto legislativo 22 gennaio 2004, n. 42,", "del decreto legislativo n. 42", D42),
    # another kind, another number, an act not named before
    ("dal decreto legislativo 3 aprile 2006, n. 152,", "della legge n. 152", NONE), ("dal decreto legislativo 3 aprile 2006, n. 152,", "del decreto legislativo n. 15", NONE),
    ("dal decreto legislativo 3 aprile 2006, n. 152,", "del decreto del Presidente della Repubblica n. 152", NONE), ("da una legge,", "della legge n. 241", NONE)])
def test_the_number_alone_is_of_the_act_named_before(before, words, key, last):
    assert last([f"La quota prevista {before} spetta a tutti.", USE.format(words)]) == key


def test_the_number_alone_of_two_acts_says_neither(last):
    """L. 241/1990, and one of another year with the same number."""
    past = "La quota prevista dal decreto legislativo 3 aprile 2006, n. 152, e dal decreto legislativo 11 maggio 1999, n. 152, spetta a tutti. "
    assert last(past + USE.format("del decreto legislativo n. 152")) == NONE
    assert last(past + USE.format("del citato decreto legislativo n. 152")) == NONE


def test_the_number_with_its_year_is_not_a_number_alone(last):
    past = "La quota prevista dal decreto legislativo 3 aprile 2006, n. 152, spetta a tutti. "
    for words in ("del decreto legislativo n. 152 del 1999", "del decreto legislativo n. 152/1999", "del decreto legislativo n. 152, del 1999"):
        assert last(past + USE.format(words)) in (OUT, NONE)


# --- the decree itself -----------------------------------------------------------------------

@pytest.mark.parametrize("words", ["del decreto stesso", "del decreto medesimo", "dello stesso decreto", "del medesimo decreto", "del citato decreto", "del predetto decreto"])
@pytest.mark.parametrize("before, key", [
    # r.d. 1126/1926, art. 86; d.P.R. 946/1982, art. 12
    ("dal decreto legislativo 3 aprile 2006, n. 152, e dalla legge 7 agosto 1990, n. 241,", D152),
    ("dal decreto del Presidente della Repubblica 6 giugno 2001, n. 380,", DPR380),
    ("dal decreto legislativo 3 aprile 2006, n. 152, dall'articolo 8 del decreto stesso e dal medesimo decreto,", D152),
    # another decree after it, with no number or in the plural; a law alone
    ("dal decreto legislativo 3 aprile 2006, n. 152, e dal decreto del Ministro della salute,", NONE),
    ("dal decreto legislativo 3 aprile 2006, n. 152, e dai decreti di attuazione,", NONE),
    ("dal decreto legislativo 3 aprile 2006, n. 152, come modificato dal decreto legislativo 22 gennaio 2004, n. 42,", D152),
    ("dal decreto-legge 30 dicembre 1979, n. 663, e dal decreto legislativo 3 aprile 2006, n. 152,", D152),
    ("dalla legge 7 agosto 1990, n. 241,", NONE)])
def test_the_decree_itself_is_the_one_decree_just_named(before, key, words, last):
    assert last([f"La quota prevista {before} spetta a tutti.", USE.format(words)]) == key


# --- in the law of a Region ------------------------------------------------------------------

REG = dict(region="lazio", kind="legge.regionale")
STATE_THEN_REGION = "La quota prevista dalla legge 7 agosto 1990, n. 241, e dalla legge regionale 11 agosto 2014, n. 16, spetta a tutti."


@pytest.mark.parametrize("before, words, key", [
    # the last law, of the State or of the Region
    (STATE_THEN_REGION, "della legge stessa", LR16), (STATE_THEN_REGION, "della medesima legge", LR16), (STATE_THEN_REGION, "della legge n. 16", LR16),
    ("La quota prevista dalla legge regionale 11 agosto 2014, n. 16, e dalla legge 7 agosto 1990, n. 241, spetta a tutti.", "della legge stessa", L241),
    # the law of the Region itself
    ("La quota prevista dalla legge regionale 11 agosto 2014, n. 16, e dalla legge 7 agosto 1990, n. 241, spetta a tutti.", "della legge regionale stessa", LR16),
    (STATE_THEN_REGION, "della legge regionale medesima", LR16), (STATE_THEN_REGION, "della l.r. medesima", LR16), (STATE_THEN_REGION, "della legge regionale citata", LR16),
    (STATE_THEN_REGION, "della legge regionale n. 16", LR16), (STATE_THEN_REGION, "della l.r. n. 16", LR16), (STATE_THEN_REGION, "della citata legge regionale n. 16", LR16),
    # not the one that amended it, nor the one that speaks, nor another number
    ("La quota prevista dalla legge regionale 11 agosto 2014, n. 16, come modificata dalla legge regionale 22 marzo 2012, n. 5, spetta a tutti.", "della legge regionale stessa", LR16),
    ("La quota prevista dalla legge regionale 11 agosto 2014, n. 16, come modificata dalla legge regionale 22 marzo 2012, n. 5, spetta a tutti.", "della medesima legge regionale", LR16),
    ("La quota prevista dalla legge regionale 11 agosto 2014, n. 16, come modificata dalla legge regionale 22 marzo 2012, n. 5, spetta a tutti.", "della legge regionale n. 5", LR5),
    ("La quota prevista dalla legge regionale 11 agosto 2014, n. 16, spetta dalla data della presente legge.", "della legge regionale stessa", NONE),
    ("La quota prevista dalla legge regionale 11 agosto 2014, n. 16, spetta dalla data della presente legge.", "della medesima legge regionale", NONE),
    (STATE_THEN_REGION, "della legge regionale n. 6", NONE), (STATE_THEN_REGION, "della legge regionale n. 241", NONE)])
def test_a_law_named_again_in_the_law_of_a_region(before, words, key, last):
    assert last([before, USE.format(words)], **REG) == key


def test_the_act_that_amended_one_of_another_kind_is_the_act_itself(last):
    """L. 296/2006, art. 1, c. 577: "del decreto legislativo n. 165, come modificato dal decreto-legge n. 223 ... dello stesso decreto-legge"."""
    past = ["La quota prevista dal decreto legislativo 3 aprile 2006, n. 152, spetta a tutti.",
            "Si applica la legge 7 agosto 1990, n. 241, come modificata dall'articolo 34, comma 1, del decreto legislativo 22 gennaio 2004, n. 42. "]
    for words in ("dello stesso decreto legislativo", "del decreto legislativo medesimo", "del decreto stesso"):
        assert last(past[0], past[1] + USE.format(words)) == D42 and last([past[0], past[1] + USE.format(words)]) == D42
    assert last([past[0], past[1] + USE.format("della stessa legge")]) == L241


def test_the_act_last_said_by_its_short_name_is_the_act_itself(last):
    """D.P.R. 345/2001, art. 2: "di cui all'articolo 4 della legge ... dell'articolo 3 della legge medesima"."""
    given = "La legge 7 agosto 1990, n. 241, di seguito denominata legge, si applica."
    past = "La quota prevista dalla legge 4 maggio 1983, n. 184, spetta ai soggetti di cui all'articolo 4 della legge. "
    for words in ("della legge medesima", "della medesima legge"):
        assert last(given, past + USE.format(words)) == L241
        assert last(given, past.split(" ai soggetti")[0] + ". " + USE.format(words)) == OUT


@pytest.mark.parametrize("words", ["della citata legge", "della predetta legge", "della suddetta legge", "della legge richiamata", "della legge predetta"])
def test_a_law_cited_before_is_not_the_one_that_speaks(words, last):
    """L. 130/1958, art. 7: "dall'art. 22 della legge 3 giugno 1950, n. 375 ... della presente legge ... al successivo art. 23 della citata legge"."""
    past = "La quota prevista dalla legge 7 agosto 1990, n. 241, spetta dalla data di entrata in vigore della presente legge. "
    assert last(past + USE.format(words)) == L241


@pytest.mark.parametrize("words", ["della medesima legge", "della legge stessa"])
def test_what_is_written_into_another_act_does_not_count(words, last):
    """L. 298/1985: "all'articolo 13 della legge 28 febbraio 1985, n. 47, le parole: "..." ... All'articolo 38, quarto comma, della medesima legge"."""
    past = ("All'articolo 5 della legge 7 agosto 1990, n. 241, le parole: \"di cui alla legge 4 maggio 1983, n. 184\" sono sostituite dalle seguenti: "
            "\"di cui alla legge 4 maggio 1983, n. 184, alla data di entrata in vigore della presente legge\". ")
    assert last(past + f"All'articolo 21 {words}, il primo comma e' abrogato.") == L241


def test_an_act_said_by_its_number_alone_is_named_there(last):
    """D.P.R. 1344/1968: "a norma degli articoli 19, 20, 22 e 54 della citata legge n. 132; visti gli articoli 3, 4, 9 e 54 della citata legge"."""
    past = "La quota prevista dalla legge 7 agosto 1990, n. 241, e dalla legge 4 maggio 1983, n. 184, spetta a tutti. Si applica la citata legge n. 241. "
    for words in ("della citata legge", "della legge stessa", "della medesima legge"):
        assert last(past + USE.format(words)) == L241
        assert last(past.replace("n. 241. ", "n. 7. ") + USE.format(words)) == NONE


@pytest.mark.parametrize("before, words, key", [
    # d.l. 162/2019, art. 20: "dall'articolo 3 del citato decreto del Presidente del Consiglio dei ministri 21 marzo 2018"
    ("dal decreto legislativo 3 aprile 2006, n. 152,", "del citato decreto del Presidente del Consiglio dei ministri 21 marzo 2018", NONE),
    ("dal decreto legislativo 3 aprile 2006, n. 152,", "del citato decreto ministeriale", NONE), ("dal decreto legislativo 3 aprile 2006, n. 152,", "del predetto decreto del Ministro", NONE),
    ("dal decreto legislativo 3 aprile 2006, n. 152,", "del medesimo decreto di attuazione", NONE), ("dal decreto legislativo 3 aprile 2006, n. 152,", "del citato decreto 21 marzo 2018", NONE),
    ("dal decreto legislativo 3 aprile 2006, n. 152,", "del citato decreto e delle norme di attuazione", D152),
    ("dal decreto del Presidente della Repubblica 6 giugno 2001, n. 380, e dal decreto legislativo 3 aprile 2006, n. 152,", "del medesimo decreto del Presidente della Repubblica", DPR380),
    # l. 445/1908, art. 48: "dell'art. 25 della citata legge 25 giugno 1906"; l. 87/1958, art. 9: "della citata legge 1952, n. 610"
    ("dalla legge 7 agosto 1990, n. 241,", "della citata legge 25 giugno 1906", NONE), ("dalla legge 7 agosto 1990, n. 241,", "della medesima legge di conversione", NONE),
    ("dalla legge 7 agosto 1990, n. 241,", "della citata legge finanziaria", NONE), ("dalla legge 7 agosto 1990, n. 241,", "della citata legge delega", NONE),
    ("dalla legge 7 agosto 1990, n. 241, e dalla legge 4 maggio 1983, n. 184,", "della citata legge 1990, n. 241", L241),
    ("dalla legge 7 agosto 1990, n. 241,", "della citata legge di cui al comma 1", L241)])
def test_the_words_after_can_say_another_act(before, words, key, last):
    assert last([f"La quota prevista {before} spetta a tutti.", USE.format(words)]) == key


def test_in_words_written_into_another_act_only_those_words_count(last):
    """L. 296/2006, art. 1, c. 1076: "le parole: "... dell'articolo 214 del citato regio decreto" sono sostituite"."""
    past = "All'articolo 5 della legge 7 agosto 1990, n. 241, le parole: \"di cui alla legge 4 maggio 1983, n. 184\" sono soppresse; "
    assert last(past + "le parole: \"ai sensi dell'articolo 21 della citata legge\" sono sostituite dalle seguenti: \"in via ordinaria\".") == NONE
    assert last(past + "le parole: \"la legge 7 agosto 1990, n. 241, ai sensi dell'articolo 21 della citata legge\" sono sostituite dalle seguenti: \"in via ordinaria\".") == L241


def test_a_stray_number_sign_before_the_date(last):
    """"dell'art. 9 della legge n. 8 agosto 2019, n. 86", l.r. Abruzzo 17/2025: a mistake for "della legge 8 agosto 2019, n. 86"."""
    before = "La legge 4 maggio 1983, n. 184, si applica. "
    assert last(before + USE.format("della legge n. 7 agosto 1990, n. 241,")) == L241
    assert last(before + USE.format("del decreto legislativo n.3 aprile 2006, n. 152,")) == D152
    assert last(before + USE.format("della legge n. 7 agosto 1990, n. 241,"), **REG) == L241
    assert last(before + USE.format("della legge regionale n. 11 agosto 2014, n. 16,"), **REG) == LR16
    assert last("L'articolo 3 della legge regionale n. 11 agosto 2014, n. 16, e' abrogato. " + USE.format("della medesima legge regionale"), **REG) == LR16


@pytest.fixture
def by_year(monkeypatch):
    """The acts are found by the year and the number too."""
    monkeypatch.setattr(R, "resolve_key", lambda kind, date, year, number: next(
        (k for k in ACTS if k.startswith(f"{kind}:{year or date[:4]}") and k.endswith(f";{number}")), None))


@pytest.mark.parametrize("words, act", [
    # l.r. Marche 15/2015, art. 3; regolamento Umbria 2/2008; l.r. Puglia 8/2014, art. 4
    ("(d.lgs. 152/2006, art. 21)", D152), ("il D.Lgs. 152/2006 (art. 21, punti 11 e 12)", D152), ("il d.lgs. 152/2006, articoli 21 e seguenti,", D152),
    ("(d.P.R. 6 giugno 2001, n. 380, art. 21)", DPR380), ("(l. 241/1990, art. 21)", L241)])
def test_the_act_written_before_the_article_with_its_letters(words, act, last, by_year):
    assert last(f"Si applica {words} in quanto compatibile.") == act


def test_no_pattern_of_the_tool_is_defined_twice():
    """A second _ACT_WORD took the place of the first, and "(d.lgs. 155/2010, art. 5)" was read as an article of the law that speaks."""
    names = [t.id for n in ast.parse(open(R.__file__, encoding="utf-8").read()).body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)]
    assert sorted({n for n in names if names.count(n) > 1}) == []


@pytest.mark.parametrize("words, noun, act", [
    ("il d.lgs. 3 aprile 2006, n. 152,", "decreto legislativo", D152), ("il D. Lgs. 3 aprile 2006, n. 152,", "decreto", D152), ("il dlgs 3 aprile 2006, n. 152,", "decreto legislativo", D152),
    ("il d.P.R. 6 giugno 2001, n. 380,", "decreto del Presidente della Repubblica", DPR380), ("la l. 7 agosto 1990, n. 241,", "legge", L241), ("la L. 7 agosto 1990, n. 241,", "legge", L241)])
def test_an_act_named_with_its_letters_is_named_again(words, noun, act, last):
    assert last(f"Si applica {words} in quanto compatibile. " + USE.format(("della medesima " if noun == "legge" else "del medesimo ") + noun)) == act


@pytest.fixture
def minister(monkeypatch):
    monkeypatch.setitem(ACTS, DM123, act(DM123))


def test_the_regulation_given_by_a_decree_of_the_minister_has_its_short_name(minister, read):  # noqa: F811
    """D.M. 148/1997, art. 1; d.l. 255/2001, art. 1: "il regolamento adottato con decreto del Ministro ..., d'ora in avanti denominato
    "regolamento""."""
    for words in ("nel Regolamento adottato con decreto del Ministro della pubblica istruzione 27 marzo 2000, n. 123,", "nel regolamento di cui al decreto ministeriale 27 marzo 2000, n. 123,"):
        rows = read(f'Le norme contenute {words} di seguito denominato "regolamento", si intendono modificate.', "Si applica l'articolo 21 del regolamento.", kind="legge", region=None)
        assert [r[2] for r in rows if r[1] == 21] == [DM123]


def test_the_words_that_follow_are_of_another_act_only_if_they_name_what_it_does(last):
    past = "L'imposta e' dovuta per i veicoli di cui all'articolo 5 del decreto legislativo 3 aprile 2006, n. 152, e "
    assert last(past + "per quelli di cui all'articolo 21 dello stesso decreto legislativo di potenza superiore a 10 cavalli.") == D152
    assert last(past + "per quelli di cui all'articolo 21 dello stesso decreto di concessione.") == NONE
    law = "La quota di cui all'articolo 5 della legge 7 agosto 1990, n. 241, spetta a tutti; l'articolo 21 della citata legge "
    assert last(law + "di guerra si applica.") == last(law + "di bilancio si applica.") == last(law + "di conversione si applica.") == NONE
    assert last("La domanda di cui all'articolo 21 della legge 7 agosto 1990, n. 241, consente ai sensi della stessa legge di fruire del beneficio.") == L241


def test_the_law_that_introduced_the_rules_is_no_amendment_of_the_law_before(last):
    """l.r. Lazio 12/1981, art. 35: "trova applicazione la disciplina introdotta dalla legge regionale 17 aprile 1978, n. 18 in ordine ai
    finanziamenti disposti ai sensi dell'articolo 1, lettera a) della stessa legge"."""
    past = "La quota prevista dalla legge 4 maggio 1983, n. 184, spetta a tutti. "
    for words in ("la disciplina introdotta dalla", "l'indennita' aggiunta con la", "il nuovo termine inserito nella tabella dalla"):
        assert last(past + f"Si applica {words} legge 7 agosto 1990, n. 241, ai sensi dell'articolo 21 della stessa legge.") == L241
    # l. 542/1988, art. 3: "legge 27 dicembre 1953, n. 968, sulla concessione di indennizzi ..., modificato dalla legge 31 luglio 1954, n. 607, ...
    # dall'articolo 31 della legge medesima"
    assert last(past + "Si applica l'indennita', aggiunta con la legge 7 agosto 1990, n. 241, ai sensi dell'articolo 21 della stessa legge.") == L241
    for words in (", sulla concessione di indennizzi e contributi per danni di guerra, modificato dalla", "introdotto dall'articolo 2 della", ", nel testo sostituito dalla", ", recante norme di cui si e' detto nella parte che precede e altre ancora, come modificata dalla"):
        assert last(f"La quota prevista dall'articolo 6 della legge 7 agosto 1990, n. 241{words} legge 4 maggio 1983, n. 184, spetta a tutti. " + USE.format("della stessa legge")) == L241


def test_the_title_of_the_law_named_is_not_another_law(last):
    """l.r. Friuli 14/2016, art. 4: "legge regionale 1° settembre 1982, n. 75 (Testo unico delle leggi regionali in materia di edilizia
    residenziale pubblica)"; regolamento Puglia 8/2016, art. 1: "di seguito nominata legge regionale"."""
    for title in ("(Testo unico delle leggi regionali in materia di edilizia)", "(Modifiche alla legge regionale 4 maggio 1983, n. 184)", ", di seguito nominata legge regionale,",
                  ", in seguito definita \u00ablegge regionale\u00bb,"):
        assert last(f"La quota prevista dalla legge regionale 11 agosto 2014, n. 16 {title} spetta a tutti. " + USE.format("della medesima legge regionale"), **REG) == LR16
    assert last("La quota prevista dalla legge regionale 11 agosto 2014, n. 16, e dalle leggi regionali di settore spetta a tutti. "
                + USE.format("della medesima legge regionale"), **REG) == NONE


def test_the_number_alone_after_the_law_named_again(last):
    """l.r. Marche 16/1974, art. 2: "la normativa di cui all'art. 22 della suddetta legge 1684"."""
    past = "La quota prevista dalla legge 7 agosto 1990, n. 241, e dalla legge 4 maggio 1983, n. 184, spetta a tutti. "
    assert last(past + USE.format("della suddetta legge 241")) == L241
    assert last(past + USE.format("della suddetta legge 1990")) == last(past + USE.format("della suddetta legge 13 novembre 1859")) == NONE


def test_the_number_and_the_year_name_the_act_itself(last, by_year):
    """D.M. 104/2016, art. 7: "dell'articolo 11, comma 5, del citato decreto del Presidente della Repubblica 309 del 1990", which the
    article has not named before."""
    assert last("La domanda va al Ministro. " + USE.format("del citato decreto del Presidente della Repubblica 380 del 2001")) == DPR380
    assert last("La quota prevista dalla legge 7 agosto 1990, n. 241, spetta a tutti. " + USE.format("della citata legge 241 del 1990")) == L241


@pytest.mark.parametrize("words, key", [
    # l. 486/1895, all. T, art. 19: "dall'articolo 12 della citata legge 10 agosto 1893, o costituenti immobilizzazione"; r.d. 453/1913, art. 154
    ("della citata legge 7 agosto 1990", L241), ("della citata legge del 7 agosto 1990", L241), ("della stessa legge 7 agosto 1990", L241),
    ("della citata legge 4 maggio 1983", OUT), ("del predetto decreto legislativo 3 aprile 2006", D152), ("del detto decreto 3 aprile 2006", D152),
    # l. 445/1908, art. 48: "della citata legge 25 giugno 1906", after the law of 1888; r.d. 3304/1885: "della predetta legge 13 novembre 1859"
    ("della citata legge 25 giugno 1906", NONE), ("della citata legge 3 aprile 2006", NONE), ("del citato decreto 7 agosto 1990", NONE)])
def test_the_day_alone_is_of_the_act_named_before(words, key, last):
    past = "La quota prevista dalla legge 7 agosto 1990, n. 241, dal decreto legislativo 3 aprile 2006, n. 152, e dalla legge 4 maggio 1983, n. 184, spetta. "
    assert last(past + USE.format(words)) == key


def test_the_day_of_two_acts_named_before_says_neither(last, monkeypatch):
    other = "legge:1990-08-07;250"
    monkeypatch.setitem(ACTS, other, act(other))
    past = "La quota prevista dalla legge 7 agosto 1990, n. 241, e dalla legge 7 agosto 1990, n. 250, spetta. "
    assert last(past + USE.format("della citata legge 7 agosto 1990")) == NONE
    assert last(past.replace("n. 250", "n. 260") + USE.format("della citata legge 7 agosto 1990")) == NONE  # one that the collection does not hold


def test_the_year_tells_apart_two_acts_of_one_number(last, monkeypatch):
    """L. 405/1990, art. 6: "del citato decreto n. 633 del 1972", where the article gives the decree once with a wrong day; d.lgs. 95/2017, art. 2."""
    other = "decreto.legislativo:2010-03-08;380"
    monkeypatch.setitem(ACTS, other, act(other))
    past = "La quota prevista dal decreto del Presidente della Repubblica 6 giugno 2001, n. 380, e dal decreto legislativo 8 marzo 2010, n. 380, spetta. "
    assert last(past + USE.format("del citato decreto n. 380 del 2001")) == DPR380
    assert last(past + USE.format("del citato decreto n. 380 del 2010")) == other
    assert last(past + USE.format("del citato decreto n. 380/2010")) == other
    assert last(past + USE.format("del citato decreto legislativo del 2010, n. 380")) == other  # d.P.R. 440/1999, art. 29
    assert last(past + USE.format("del citato decreto n. 380")) == NONE
    past = "La quota prevista dal decreto del Presidente della Repubblica 6 giugno 2001, n. 380, spetta. "
    assert last(past + USE.format("del citato decreto n. 380 del 2002")) == DPR380  # a slip in the year: no other was named


def test_an_act_given_once_with_a_wrong_day_is_the_act_itself(last):
    past = "La quota prevista dal decreto del Presidente della Repubblica 6 giugno 2001, n. 380, e dal decreto del Presidente della Repubblica 7 giugno 2001, n. 380, spetta. "
    assert last(past + USE.format("del citato decreto n. 380 del 2001")) == DPR380


def test_the_day_alone_of_a_law_of_a_region(last):
    past = "La quota prevista dalla legge regionale 11 agosto 2014, n. 16, e dalla legge regionale 19 marzo 2014, n. 4, spetta. "
    reg = dict(region="lazio", kind="legge.regionale")
    assert last(past + USE.format("della citata legge regionale 11 agosto 2014"), **reg) == LR16
    assert last(past + USE.format("della citata legge regionale 12 agosto 2014"), **reg) == NONE


# --- an article "as amended by this law" is of the law that is amended ---

@pytest.mark.parametrize("words", [
    # l.r. Umbria 5/2014, art. 23; l.p. Bolzano 9/1989; l.r. Umbria 3/2021, art. 20; l.r. Toscana 66/2011
    ", comma 1, come modificato dall'articolo 16 della presente legge,", ", come da ultimo sostituito dalla presente legge,",
    ", così come inserito dall'articolo 3, comma 2, della presente legge,", " come modificato dalla presente legge,",
    ", come introdotto dal presente articolo,", ", come modificato dal comma 1 del presente articolo,", ", come modificato dal precedente articolo 16,",
    ", nel testo modificato dalla presente legge,"])
def test_an_article_amended_by_this_law_is_of_another_law(words, last):
    past = "La quota prevista dalla legge 7 agosto 1990, n. 241, spetta a tutti. "
    assert last(past + f"Si applica l'articolo 21{words} in quanto compatibile.") == NONE


@pytest.mark.parametrize("words", [
    ", come previsto dalla presente legge,", ", commi 1 e 2, della presente legge,", ", come definito dal presente articolo,", " e dalla presente legge",
    ". Come modificato dalla presente legge, il termine scade"])
def test_an_article_of_this_law_stays_its_own(words, last):
    assert last(f"Si applica l'articolo 21{words} in quanto compatibile.") not in (NONE, None)


# --- an article in a bracket that closes before the act is not of that act ---

@pytest.mark.parametrize("bracket", [
    # l.r. Puglia 25/2012, art. 15: the bracket is the title of article 27, and tells where that article came from
    "Vigilanza - legge 7 agosto 1990, n. 241, art. 4; decreto legislativo 31 marzo 1998, n. 114, articoli 20 e 21",
    "Contributo di costruzione - Legge 7 agosto 1990, n. 241, art. 21"])
def test_an_article_in_a_bracket_is_not_of_the_act_after_it(bracket, last):
    assert last(f"La vigilanza compete ai Comuni, ai sensi dell'articolo 27 ({bracket}) del decreto legislativo 3 aprile 2006, n. 152.") == NONE


@pytest.mark.parametrize("words", [
    "(in attuazione della legge 23 agosto 1988, n. 400 e dell'articolo 21, comma 1, lettera a) della legge 7 agosto 1990, n. 241)",
    "(di cui all'articolo 21) della legge 7 agosto 1990, n. 241", "e all'articolo 21) della legge 7 agosto 1990, n. 241"])
def test_a_bracket_that_belongs_to_the_number_changes_nothing(words, last):
    assert last(f"I contributi previsti {words} sono concessi.") == L241
