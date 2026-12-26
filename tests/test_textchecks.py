import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import textchecks  # noqa: E402
from textchecks import date_valid, find_dates, find_deadlines, find_repeats, repeat_is_fault  # noqa: E402


def _dates(t):
    return [(d["day"], d["month"], d["year"]) for d in find_dates(t)]


def test_named_month_dates():
    assert _dates("con legge 31 aprile 1990, n. 12, e dal 1° gennaio 2000") == [(31, 4, 1990), (1, 1, 2000)]
    assert _dates("entro il 30 febbraio") == [(30, 2, None)]
    assert _dates("il 1º Marzo 1942") == [(1, 3, 1942)]


def test_numeric_dates_need_a_four_digit_year():
    assert _dates("in data 31/04/2001 e codice ATECO 96.02.01") == [(31, 4, 2001)]


def test_date_validity():
    assert date_valid(29, 2, 2000) and not date_valid(29, 2, 1900) and not date_valid(29, 2, 2001)
    assert date_valid(29, 2, None) and not date_valid(30, 2, None)
    assert not date_valid(31, 4, 1990) and not date_valid(0, 5, 1990) and date_valid(31, 12, 1999)


def _reps(t):
    return [(r["w1"], r["sep"], r["w2"]) for r in find_repeats(t)]


def test_repeats_found_with_any_short_separator():
    assert _reps("e' data immediatamente anche anche in forma orale") == [("anche", " ", "anche")]
    assert _reps("Ogni due anni anni il comitato") == [("anni", " ", "anni")]
    assert _reps("Tipi di ricevitore\nRicevitore a supereterodina") == [("ricevitore", "\n", "Ricevitore")]
    assert _reps("risalendo via via alle anteriori") == [("via", " ", "via")]


def test_repeat_fault_rule():
    assert repeat_is_fault("anche", " ", "anche")
    assert repeat_is_fault("Il", " ", "il")
    assert not repeat_is_fault("ricevitore", "\n", "Ricevitore")  # a line break: heading then text
    assert not repeat_is_fault("via", " ", "via")  # "via via": an idiom
    assert not repeat_is_fault("terzo", " ", "terzo")  # "il terzo terzo": the third third
    assert not repeat_is_fault("e", " ", "e")  # "lettere d) e e)": single letters are labels
    assert not repeat_is_fault("di", ", ", "di")
    assert not repeat_is_fault("consegna", " ", "Consegna")  # "Sospensione della consegna Consegna temporanea": two rubrics
    assert repeat_is_fault("DEL", " ", "DEL")


def test_deadlines_need_an_obligation():
    ds = find_deadlines("Il Ministro adotta, entro il 31 dicembre 2005, un regolamento.")
    assert [(d["day"], d["month"], d["year"]) for d in ds] == [(31, 12, 2005)]
    # a condition on past events is not a deadline
    assert find_deadlines("gli impianti messi in funzione entro il 28 dicembre 2003 sono esistenti") == []
    assert find_deadlines("la registrazione non sia stata richiesta entro il 18 marzo 1990;") == []
    ds = find_deadlines("Le domande devono essere presentate entro il 30 giugno 2011.")
    assert [(d["day"], d["month"], d["year"]) for d in ds] == [(30, 6, 2011)]
    ds = find_deadlines("Entro il 31 marzo 2020 il Governo e' autorizzato ad adottare un decreto.")
    assert [(d["day"], d["month"], d["year"]) for d in ds] == [(31, 3, 2020)]


def test_repeats_inside_hyphenated_words_and_tables_are_not_candidates():
    assert _reps("non escluse dall'ambito di applicazione del bail-in in virtu' dell'articolo 49") == []
    assert _reps("di nuova attribuzione. Qualifica Qualifica funzionale funzionale nella scuola nei Ministeri --- ---") == []
    assert _reps("ruolo dei docenti laureati . . . . . . . . VII VII Personale") == []
    assert _reps("il quale chiede il parere del del curatore") == [("del", " ", "del")]


def test_a_column_table_with_broken_words_is_not_a_candidate():
    # D.L. 331/1993, art. 61, tariff: two columns printed line by line, words broken at the column edge
    t = ("di apparecchiature termi- mesi di utenza considerati\nnali per il servizio radio- in ciascuna "
         "bolletta,\nmobile pubblico terrestre congiuntamente al canone di di comunicazione (art. 318 abbonamento.")
    assert _reps(t) == []
    # a hyphen without a space joins a word, it does not break one
    assert _reps("i servizi socio-sanitari per per le persone") == [("per", " ", "per")]


def test_a_latin_binomial_is_not_a_candidate():
    # L. 234/2021: a species name whose epithet repeats the genus
    assert ("Vulpes", " ", "vulpes") not in _reps("l'allevamento di volpi (Vulpes vulpes, Vulpes Lagopus o Alopex "
                                                  "Lagopus)")
    assert _reps("del rospo comune Bufo bufo e della rana") == []
    # at the start of a sentence a capital and the same word are a slip
    assert _reps("comma 2. Il il termine decorre") == [("Il", " ", "il")]
    assert _reps("Il il termine decorre") == [("Il", " ", "il")]


def test_an_adjective_followed_by_the_same_verb_is_not_a_fault():
    # L. 190/2014: "Il Dipartimento della funzione pubblica pubblica l'elenco" (adjective, then verb)
    assert not repeat_is_fault("pubblica", " ", "pubblica")
    assert not repeat_is_fault("specifica", " ", "specifica")
    assert repeat_is_fault("risorse", " ", "risorse")


def test_a_date_that_qualifies_what_it_follows_is_not_a_deadline():
    # D.L. 90/1990, art. 13: measures adopted by a date, not a term
    assert find_deadlines("si provvede con quota parte delle maggiori entrate derivanti dai provvedimenti "
                          "adottati entro il 28 febbraio 1990 ai sensi della legge 9 ottobre 1987, n. 41") == []
    # L. 144/1999, art. 40: with an agent between participle and date
    assert find_deadlines("e' autorizzata l'esecuzione dei lotti compresi nella progettazione generale redatta "
                          "dalle imprese stesse entro il 31 dicembre 1994, approvata dal Ministero") == []
    # L. 289/2002, art. 9: terms that expired by a date
    assert find_deadlines("presentano una dichiarazione concernente tutti i periodi d'imposta per i quali i "
                          "termini per la presentazione sono scaduti entro il 31 ottobre 2002") == []
    # D.L. 50/2022, art. 26: contracts awarded on offers due by a date
    assert find_deadlines("in relazione agli appalti pubblici di lavori aggiudicati sulla base di offerte, con "
                          "termine finale di presentazione entro il 31 dicembre 2021, lo stato di avanzamento "
                          "dei lavori e' adottato") == []
    # L. 228/2012: a complement between participle and date
    assert find_deadlines("si applicano ai lavoratori autorizzati alla prosecuzione volontaria della contribuzione "
                          "entro il 4 dicembre 2011 e collocati in mobilita', i quali devono attendere") == []
    # L. 208/2015: a comma after the participle
    assert find_deadlines("si provvede mediante utilizzo delle somme gia' versate, entro il 9 dicembre 2015, "
                          "all'entrata del bilancio dello Stato") == []
    # L. 144/1999, art. 29: the participle dates the projects; the term that follows is a deadline
    ds = find_deadlines("sono tenuti a presentare i progetti definitivi, e per i progetti approvati entro il "
                        "31 dicembre 1998 non oltre il 31 ottobre 1999")
    assert [(d["day"], d["month"], d["year"]) for d in ds] == [(31, 10, 1999)]


def test_a_passive_with_its_auxiliary_still_sets_a_deadline():
    # D.Lgs. 162/2011, art. 32: a real term, already past when the act was made
    ds = find_deadlines("La prima relazione e' trasmessa alla Commissione europea entro il 30 giugno 2011 "
                        "sulla base di uno schema")
    assert [(d["day"], d["month"], d["year"]) for d in ds] == [(30, 6, 2011)]
    ds = find_deadlines("I decreti sono adottati entro il 31 marzo 2006.")
    assert [(d["day"], d["month"], d["year"]) for d in ds] == [(31, 3, 2006)]
    # coordinated participles share the auxiliary (L. 833/1978, art. 56)
    ds = find_deadlines("i singoli piani sanitari regionali sono predisposti ed approvati entro il 30 ottobre 1979")
    assert [(d["day"], d["month"], d["year"]) for d in ds] == [(30, 10, 1979)]
    # a noun with its article before the date is not a participle ("lo Stato", "il Comitato")
    ds = find_deadlines("Il Ministro adotta il piano, sentito il Comitato entro il 31 marzo 2006.")
    assert [(d["day"], d["month"], d["year"]) for d in ds] == [(31, 3, 2006)]


def test_deadlines_in_an_amending_provision_come_from_the_new_text_only():
    from textchecks import blank_old_words
    # D.Lgs. 517/1993, art. 13: a new comma whose term had passed when the decree was made
    t = ("Nell'art. 11: il comma 4 e' sostituito dal seguente: \" 4. ... In relazione al disposto di cui al comma 2, "
         "l'I.N.P.S. provvede, entro il 30 agosto 1993, alla ripartizione fra le regioni dei contributi.\";")
    assert blank_old_words(t) == t
    ds = find_deadlines(blank_old_words(t))
    assert [(d["day"], d["month"], d["year"]) for d in ds] == [(30, 8, 1993)]
    # the words being replaced, or the words an insertion follows, are not new text
    t = ("all'articolo 5, comma 1, le parole: «entro il 31 marzo 1990» sono sostituite dalle seguenti: "
         "«entro il 30 giugno 1990» e il Ministro provvede")
    b = blank_old_words(t)
    assert len(b) == len(t) and "31 marzo" not in b and "30 giugno 1990" in b
    # D.L. 77/2021, art. 39: a comma before the verb
    t = ("le parole \"con uno dei decreti di cui al comma 6, in cui e' stabilito anche un programma da completarsi "
         "entro il 31 dicembre 2018\", sono sostituite dalle seguenti \"con uno o piu' decreti\"")
    assert "2018" not in blank_old_words(t)
    t = "le parole «entro il 31 marzo 1990», ovunque ricorrano, sono soppresse"
    assert "31 marzo" not in blank_old_words(t)
    t = "dopo le parole: «adotta entro il 31 marzo 1990» sono inserite le seguenti: «, sentite le regioni,»"
    assert "31 marzo" not in blank_old_words(t)


# --- a group of words written twice ---------------------------------------------

def _groups(t):
    from textchecks import find_groups
    return [(g["w1"], g["sep"], g["w2"]) for g in find_groups(t)]


def test_a_group_of_words_written_twice_is_found_once():
    # D.Lgs. 82/2005, art. 1: the case that asked for this check
    assert _groups("firma elettronica qualificata su un su un dispositivo") == [("su un", " ", "su un")]
    # D.Lgs. 28/2010: "di cui di cui alle lettere"
    assert _groups("di cui di cui alle lettere c) e d)") == [("di cui", " ", "di cui")]
    # a longer group, with a number in it
    assert _groups("dal primo comma dell'articolo 31 dell'articolo 31 puo' essere") == [
        ("dell'articolo 31", " ", "dell'articolo 31")]
    t = "un metodo di previsione della propagazione da utilizzare per la pianificazione della propagazione da " \
        "utilizzare per la pianificazione delle bande"
    assert _groups(t) == [("della propagazione da utilizzare per la pianificazione", " ",
                           "della propagazione da utilizzare per la pianificazione")]


def test_a_group_gives_its_place_and_its_words():
    from textchecks import find_groups
    t = "Le agevolazioni di cui al cui al comma 1-bis"
    (g,) = find_groups(t)
    assert t[g["span"][0]:g["span"][1]] == "cui al cui al"
    assert g["text"] in t


def test_letter_case_and_the_number_of_spaces_do_not_part_the_two_halves():
    assert _groups("Per la  per la radiodiffusione") == [("Per la", "  ", "per la")]
    # Normattiva's brackets are blanked before the text is read
    assert _groups("i dati di   cui di cui alle lettere") == [("di   cui", " ", "di cui")]


def test_a_single_word_is_a_group_only_with_an_apostrophe():
    # the check of single words (find_repeats) reads the others
    assert _groups("Ogni due anni anni il comitato") == []
    # L. 232/1990: "in linea diretta, l'ufficio l'ufficio di appartenenza"
    assert _groups("in linea diretta, l'ufficio l'ufficio di appartenenza") == [("l'ufficio", " ", "l'ufficio")]
    assert _groups("la sospensione dall'incarico, e' e' ammesso ricorso") == [("e'", " ", "e'")]
    # a word four times is a column, not a group
    assert _groups("comune comune comune comune") == []


def test_punctuation_or_a_line_break_between_the_words_makes_no_group():
    assert _groups("in fisica, in chimica, in chimica industriale") == []
    assert _groups("lire 100 milioni, lire 100 milioni, lire 200 milioni") == []
    assert _groups("della notifica\ndella notifica") == []
    assert _groups("di cui all'articolo 98 all'articolo 98-bis") == []
    assert _groups("al comma 3 al comma 3.1") == []
    # cells of a table: numbers alone, or parted by a rule
    assert _groups("150 200 150 200") == []
    assert _groups("Titolo I _ Titolo I _ Titolo II") == []
    # a size: "maglie 100 x 100 x 0,5 m", "di 1m x 1m x 20 mm"
    assert _groups("n. 4 maglie 100 x 100 x 1 m di spessore") == [] and _groups("tavola di 1m x 1m x 20 mm") == []


def test_group_fault_rule():
    from textchecks import group_is_fault
    assert group_is_fault("su un", " ", "su un")
    assert group_is_fault("Per la", "  ", "per la")
    assert group_is_fault("e'", " ", "e'")
    assert group_is_fault("per cento", " ", "per cento")  # "nel limite del 27 per cento per cento dei posti"
    assert group_is_fault("a livello", " ", "a livello")
    assert group_is_fault("oneri a", " ", "oneri a")
    assert not group_is_fault("su un", ", ", "su un")
    assert not group_is_fault("su un", "\n", "su un")
    assert not group_is_fault("su un", "", "su un")
    assert not group_is_fault("su un", " ", "su una")
    assert not group_is_fault("anni", " ", "anni")  # one word: the other check
    # "la capitaneria di porto di Porto Torres": a name that starts with the word before it
    assert not group_is_fault("di porto", " ", "di Porto")


def test_phrases_that_repeat_a_word_on_purpose_are_not_faults():
    from textchecks import group_is_fault
    for w in ("a mano", "a poco", "ad uno", "ad una", "a due", "a grado"):
        assert not group_is_fault(w, " ", w), w  # "a mano a mano", "ad uno ad uno"
    # "di volta in volta in rapporto", "caso per caso per i Tribunali", "dal 35 al cento per cento per infortunio"
    for w in ("volta in", "anno in", "caso per", "tempo per", "cento per", "anno per", "tanto in", "mano a", "ruolo a"):
        assert not group_is_fault(w, " ", w), w
    assert not group_is_fault("tre mesi in", " ", "tre mesi in")  # "di tre mesi in tre mesi in relazione"
    assert not group_is_fault("in 5", " ", "in 5")  # "da 101 a 200 chilometri, in 5 in 5 chilometri"
    # Codice civile, art. 1948: "Obbligazione del fideiussore del fideiussore", who stands surety for the surety
    assert not group_is_fault("del fideiussore", " ", "del fideiussore")
    assert not group_is_fault("tessuti non", " ", "tessuti non")  # "i tessuti non tessuti non possono": nonwovens
    assert group_is_fault("e non", " ", "e non")  # L. 232/1999: "e non e non puo' essere giudicata"
    assert group_is_fault("legge 25", " ", "legge 25")  # "della legge 25 legge 25 luglio 1952, n. 991"


def test_a_list_whose_next_item_starts_as_the_last_one_is_told_apart():
    from textchecks import growing_list
    # "in scienze biologiche o in chimica o in chimica industriale": two degrees
    assert growing_list("o in chimica")
    assert growing_list("e del commercio")  # "dell'industria e del commercio e del commercio con l'estero"
    assert growing_list("per il latino e")
    assert growing_list("degli enti o del fondo di finanziamento")
    # only small words: there is no item to grow
    for w in ("e la", "e degli", "e non", "ed in"):
        assert not growing_list(w), w
    assert growing_list("o e'")  # L. 99/1993: "o e' o e' stata loro dipendente": is or has been
    assert not growing_list("su un") and not growing_list("della direttiva")


def test_the_word_lists_are_the_kernels():
    """Each list of words in ItLaw/Checks/Text.lean, as its `_spell` theorem spells it, is the one the tools use."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ItLaw", "Checks", "Text.lean")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    lean = {}
    for name, body in re.findall(r"^theorem (\w+)_spell : \w+ =\n(.*?)\.map \(", text, re.S | re.M):
        lean[name] = {"".join(re.findall(r"'(\\?.)'", w)).replace("\\", "") for w in re.findall(r"\[((?:'\\?.'(?:, )?)+)\]", body)}
    ours = {"distributives": textchecks.DISTRIBUTIVE, "toWords": textchecks.TO, "linkWords": textchecks.LINKS,
            "chained": textchecks.CHAINED, "negated": textchecks.NEGATED, "reduplications": textchecks.REDUPLICATIONS,
            "fractions": textchecks.FRACTIONS, "adjectiveVerbs": textchecks.ADJECTIVE_VERBS}
    assert {k: lean[k] for k in ours} == {k: set(v) for k, v in ours.items()}


def test_a_decimal_is_not_cut_at_its_comma():
    assert textchecks.find_groups("con aliquote del 3,5 per cento 5 per cento e del 7 per cento") == []
    assert textchecks.find_groups("con aliquote del 2.5 per cento 5 per cento e del 7 per cento") == []
    assert [r["w1"] for r in textchecks.find_groups("nella misura fino al 100 per cento per cento della spesa")] == ["per cento"]
