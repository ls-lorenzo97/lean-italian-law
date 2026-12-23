from desig import comma_place, next_comma, numbering_faults, parse_comma, parse_desig, show_comma


def test_plain_number():
    assert parse_desig("1") == (1, 0, 0, 0)


def test_latin_suffixes():
    assert parse_desig("42 bis") == (42, 2, 0, 0)
    assert parse_desig("155 quinquies") == (155, 5, 0, 0)
    assert parse_desig("2645 ter") == (2645, 3, 0, 0)


def test_hyphenated_suffix():
    assert parse_desig("612-bis") == (612, 2, 0, 0)


def test_long_latin_variants_share_a_rank():
    assert parse_desig("1 quindecies") == parse_desig("1 quinquiesdecies") == (1, 15, 0, 0)
    assert parse_desig("1 duodevicies") == parse_desig("1 octiesdecies") == (1, 18, 0, 0)
    assert parse_desig("1 undevicies") == parse_desig("1 noviesdecies") == (1, 19, 0, 0)
    assert parse_desig("9 nonies") == parse_desig("9 novies") == (9, 9, 0, 0)


def test_dot_subnumber():
    assert parse_desig("648 ter.1") == (648, 3, 1, 0)
    assert parse_desig("2409-duodecies.1") == (2409, 12, 1, 0)
    assert parse_desig("2506.1") == (2506, 0, 1, 0)


def test_slash_designation():
    assert parse_desig("314/2") == (314, 0, 0, 2)


def test_roman_numeral():
    assert parse_desig("XVIII") == (18, 0, 0, 0)
    assert parse_desig("XIII") == (13, 0, 0, 0)


def test_order_follows_the_code():
    labels = ["314", "314/2", "314/3", "315", "2409 duodecies", "2409 duodecies.1", "2409 terdecies"]
    ds = [parse_desig(x) for x in labels]
    assert ds == sorted(ds)


def _arts(*labels, context="cc"):
    return [{"context": context, "desig": parse_desig(x), "label": x} for x in labels]


def test_gap_when_ter_without_bis():
    faults = numbering_faults(_arts("1", "1 ter"))
    assert [(f["kind"], f["label"]) for f in faults] == [("gap", "1 ter")]


def test_duplicate():
    faults = numbering_faults(_arts("5", "5"))
    assert [(f["kind"], f["label"]) for f in faults] == [("duplicate", "5")]


def test_no_fault_for_clean_run():
    assert numbering_faults(_arts("1", "1 bis", "1 ter", "2", "2.1", "2.2", "314/2", "314/3")) == []


def test_dot_gap():
    assert [(f["kind"], f["label"]) for f in numbering_faults(_arts("2", "2.2"))] == [("gap", "2.2")]


def test_contexts_are_separate_runs():
    arts = _arts("1", context="preleggi") + _arts("1", context="cc")
    assert numbering_faults(arts) == []


def test_compound_latin_suffixes_of_the_newer_codes():
    # codice del consumo 67-viciessemel, privacy 2-sexdecies, comunicazioni 98-vicies-semel
    assert parse_desig("67-viciessemel") == (67, 21, 0, 0)
    assert parse_desig("98-vicies-semel") == (98, 21, 0, 0)
    assert parse_desig("67-viciesbis") == (67, 22, 0, 0)
    assert parse_desig("98-vicies-bis") == (98, 22, 0, 0)
    assert parse_desig("2-sex-decies") == parse_desig("2-sexdecies") == (2, 16, 0, 0)
    assert parse_desig("2-septies-decies") == (2, 17, 0, 0)
    assert parse_desig("98 vicies sexies") == (98, 26, 0, 0)
    assert parse_desig("1 viciessepties") == (1, 27, 0, 0)
    assert parse_desig("1 duodetricies") == (1, 28, 0, 0)
    assert parse_desig("1 undetricies") == (1, 29, 0, 0)
    assert parse_desig("1 tricies") == (1, 30, 0, 0)


def test_compound_suffix_order_follows_the_code():
    labels = ["98-vicies", "98-vicies-semel", "98-vicies-bis", "98-vicies-ter", "99"]
    ds = [parse_desig(x) for x in labels]
    assert ds == sorted(ds) and len(set(ds)) == 5


def test_article_label_forms_of_body_layout():
    from desig import label_of_num
    assert label_of_num("Art. 3-bis.") == "3-bis"
    assert label_of_num("Articolo 29-viciessemel") == "29-viciessemel"
    assert label_of_num("Articolo 1 ") == "1"
    assert label_of_num("Art. 01.") == "01"
    assert label_of_num("Articolo unico.") is None


def test_latin_spelling_variants():
    from desig import parse_desig
    assert parse_desig("29-quattuordecies") == parse_desig("29-quaterdecies")
    assert parse_desig("5-septemdecies") == parse_desig("5-septiesdecies")


def test_a_comma_with_a_zero_before_its_number():
    # an amendment puts comma 01 before comma 1, or 02 before 2 (#11)
    for plain in (0, 1):  # a comma with no Latin word has rank 0 in the codes, 1 in the state and regional tools
        assert parse_comma("1", None, plain) == (1, plain)
        assert parse_comma("10", None, plain) == (10, plain)
        assert parse_comma("01", None, plain) == (0, 1)
        assert parse_comma("02", None, plain) == (0, 2)
        assert parse_comma("0.1", None, plain) == (0, 1)  # as some sources write it
        assert parse_comma("25", "bis", plain) == (25, 2)
        # what the pair cannot hold is no other comma
        assert parse_comma("01", "bis", plain) is None
        for num in ("0", "00", "001"):
            assert parse_comma(num, None, plain) is None
        for num, lat in (("1", None), ("10", None), ("01", None), ("09", None), ("25", "bis"), ("3", "vicies")):
            assert show_comma(parse_comma(num, lat, plain)) == num + (f"-{lat}" if lat else "")
    assert parse_comma("3", "") == (3, 1)
    assert parse_comma("3", "primo") is None


def test_the_comma_that_comes_next_when_01_is_not_1():
    def nxt(a, b):
        return next_comma(comma_place(*a), comma_place(*b))
    assert comma_place("3", 1) == (3, 1, False) and comma_place("01", 1) == comma_place("0.1", 1) == (1, 1, True)
    assert comma_place("10", 2) == (10, 2, False)
    for a, b in ((("1", 1), ("2", 1)), (("1", 1), ("1", 2)), (("1", 2), ("2", 1)),  # as before
                 (("01", 1), ("02", 1)), (("01", 1), ("01", 2)), (("01", 1), ("1", 1)), (("02", 1), ("1", 1)),
                 (("1", 1), ("02", 1)), (("1", 2), ("02", 1)), (("02", 1), ("2", 1)), (("02", 1), ("3", 1))):
        assert nxt(a, b), (a, b)
    for a, b in ((("1", 1), ("1", 1)), (("2", 1), ("1", 1)), (("1", 1), ("01", 1)), (("2", 1), ("02", 1)),
                 (("01", 1), ("3", 1)), (("01", 1), ("1", 2)), (("01", 1), ("03", 1))):
        assert not nxt(a, b), (a, b)
