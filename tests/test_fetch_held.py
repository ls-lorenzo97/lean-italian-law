from actref import ActId
from fetch_held import held_of, wanted


def test_wanted_are_acts_not_found_under_their_type_and_date_or_found_under_another_type():
    sources = [
        {"requested": "legge:1983-03-28;78", "error": "legge:1983-03-28;78: no single act found; Normattiva's act "
                                                    "n. 78 of 1983 is the LEGGE 23 marzo 1983, n. 78 (Gazzetta "
                                                    "Ufficiale of 1983-03-28)"},
        {"requested": "legge:1990-01-01;1", "error": "timeout"},  # no act named: nothing to prove
        {"requested": "legge:2015-08-18;142", "key": "decreto.legislativo:2015-08-18;142"},  # wrong type
        {"requested": "decreto.legge:1936-06-18;1853", "key": "regio.decreto.legge:1936-06-18;1853"},  # loose name
        {"requested": "legge:1981-11-24;689", "key": "legge:1981-11-24;689"},
    ]
    assert wanted(sources) == ["legge:1983-03-28;78", "legge:2015-08-18;142"]


def _answer(*entries):
    return {"numeroAttiTrovati": len(entries), "listaAtti": list(entries)}


def test_held_act_is_read_from_the_search_on_number_and_year():
    law = {"numeroProvvedimento": "78", "annoProvvedimento": "1983", "denominazioneAtto": "LEGGE",
           "dataEmanazione": "1983-03-23T00:00:00Z", "descrizioneAtto": "LEGGE 23 marzo 1983, n. 78"}
    assert held_of(_answer(law)) == (1, ActId(kind="legge", year=1983, number=78, date="1983-03-23"))
    dpr = dict(law, denominazioneAtto="DECRETO DEL PRESIDENTE DELLA REPUBBLICA")
    assert held_of(_answer(law, dpr)) == (2, None)  # two acts under one number: the premise fails
    assert held_of(_answer()) == (0, None)
