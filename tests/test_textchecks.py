import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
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
