"""Every fault the further checks publish has been read, and confirmed."""
from checks_verdicts import comma_key, coverage, norm


def test_keys_ignore_hyphens_spaces_and_case():
    r = {"citing_act": "cc", "citing_article": "317 bis", "reference": "article", "target_act": "cc",
         "target_article": "336", "comma": "2", "kind": "repealedComma"}
    assert comma_key(r) == norm("cc|317-bis|article|cc|336|2|repealedcomma")


def test_every_published_fault_is_confirmed():
    for check, (faults, judged, confirmed) in coverage().items():
        assert judged == faults, f"{check}: {faults - judged} published faults have no verdict"
        assert confirmed == faults, f"{check}: {faults - confirmed} published faults are not confirmed"


def test_no_published_fault_rests_on_text_not_yet_in_force():
    # Normattiva prints amendments before they take effect (tools/deferred.py). A comma
    # reference made in, or pointing into, such an article may not be wrong in the law in
    # force: none is published. A slip in the words (a repeated word, a date) is a fault
    # of the text whenever it applies, but its verdict must say whether it is in force.
    import pytest
    from checks_verdicts import published, verdicts
    from deferred import corpus
    try:
        later = {(norm(act), norm(label)) for act, arts in corpus().items() for label in arts}
    except FileNotFoundError:
        pytest.skip("Normattiva sources not downloaded")
    ver = verdicts()
    for check, keys in published().items():
        for key in keys:
            p = key.split("|")
            places = [(p[0], p[1])] + ([(p[3], p[4])] if check == "comma" else [])
            if not later & set(places):
                continue
            assert check != "comma", f"{key}: article not yet in force as printed"
            assert ver[check].get(key, {}).get("in_force"), \
                f"{check} {key}: the article prints text not yet in force; the verdict must say (in_force)"
