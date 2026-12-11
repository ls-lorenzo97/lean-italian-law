"""Amendments Normattiva prints before they take effect (tools/deferred.py)."""
from deferred import deferred_marks, note_starts, split_notes

NOTE_138 = ("AGGIORNAMENTO (138) Il D.Lgs. 3 aprile 2026, n. 74 ha disposto (con l'art. 20, comma 2, "
            "lettera a)) che \"Le seguenti disposizioni [...] hanno effetto contestualmente a decorrere "
            "dal 1° gennaio 2027: a) articolo 4\".")
ART_147 = ("Art. 147. 1. L'Aeronautica militare comprende: a) Arma aeronautica; b) Corpo del genio. "
           "2. ((Gli articoli 148 e 149 stabiliscono la ripartizione.)) ((138)) --------------- " + NOTE_138)


def test_start_dates_of_a_note():
    assert note_starts(NOTE_138) == [(2027, 1, 1)]
    assert note_starts("che \"Le disposizioni dell'articolo 27 entrano in vigore il 31 ottobre 2027\"") \
        == [(2027, 10, 31)]
    assert note_starts("si applicano: a) alle violazioni a partire dall'11 gennaio 2027") == [(2027, 1, 11)]
    assert note_starts("la modifica dello specchio C del Quadro I decorre dal 1° gennaio 2027") \
        == [(2027, 1, 1)]
    assert note_starts("si applicano: [...] b) per gli esercizi aventi inizio il 1° gennaio 2027 o in data "
                       "successiva") == [(2027, 1, 1)]


def test_an_end_date_is_not_a_start():
    # a rule suspended or extended until a date is not an amendment waiting to start
    assert note_starts("fino al 31 dicembre 2026 non trova applicazione l'articolo 12, comma 1") == []
    assert note_starts("In via sperimentale, fino al 31 dicembre 2027, il termine e' esteso") == []
    assert note_starts("per gli anni 2023, 2024, 2025 e 2026 e' sospeso l'aggiornamento") == []


def test_notes_are_split_from_the_body():
    body, notes = split_notes(ART_147)
    assert body.rstrip(" -").endswith("((138))")
    assert list(notes) == ["138"] and notes["138"].startswith("Il D.Lgs. 3 aprile 2026")


def test_a_marked_amendment_starting_after_the_download_is_deferred():
    assert deferred_marks(ART_147, "2026-12-09") == {"138": "2027-01-01"}
    # in force on the day it starts
    assert deferred_marks(ART_147, "2027-01-01") == {}


def test_a_note_without_its_mark_in_the_body_is_not_deferred():
    # the note belongs to an amendment of another article (Normattiva repeats it)
    text = "Art. 2208. 1. Testo invariato. --------------- " + NOTE_138
    assert deferred_marks(text, "2026-12-09") == {}


def test_an_older_note_with_a_past_start_is_not_deferred():
    text = ("Art. 9. 1. ((Testo nuovo.)) ((37)) ------------- AGGIORNAMENTO (37) Il D.Lgs. 26 aprile 2016, "
            "n. 91 ha disposto (con l'art. 2) che le presenti modifiche si applicano a decorrere dal "
            "1° gennaio 2017.")
    assert deferred_marks(text, "2026-12-09") == {}
