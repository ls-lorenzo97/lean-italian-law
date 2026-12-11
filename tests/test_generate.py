from generate import lean_tree


def test_tree_of_one_and_none():
    assert lean_tree([]) == ".nil"
    assert lean_tree(["a"]) == "(.leaf a)"


def test_tree_counts_left_leaves_and_keeps_order():
    assert lean_tree(["a", "b", "c"]) == "(.node 1 (.leaf a) (.node 1 (.leaf b) (.leaf c)))"


def test_tree_of_named_parts_uses_their_sizes():
    # parts already built as trees: (name, number of leaves)
    assert lean_tree([("p0", 400), ("p1", 400), ("p2", 50)], sized=True) == "(.node 400 p0 (.node 400 p1 p2))"


from generate import repealed_by_citer, set_aside  # noqa: E402


def _act(key, arts):
    return {"key": key, "ctx": key, "articles": [{"desig": [n, 0, 0, 0], "label": str(n), "repealed": bool(stub),
                                                  "text": stub or "Testo."} for n, stub in arts]}


def test_article_repealed_by_the_citing_code_itself():
    art = {"repealed": True, "text": "PROVVEDIMENTO ABROGATO DAL D.LGS. 18 APRILE 2016, N. 50"}
    assert repealed_by_citer(art, "urn:nir:stato:decreto.legislativo:2016-04-18;50~art217")
    assert not repealed_by_citer(art, "urn:nir:stato:decreto.legislativo:2023-03-31;36~art1")
    assert not repealed_by_citer(dict(art, repealed=False), "urn:nir:stato:decreto.legislativo:2016-04-18;50")


def _cite(citing, label, urn, key, n):
    return {"class": "corpus", "citing_act": citing, "citing_label": label, "citing_urn": urn,
            "target_key": key, "article": [n, 0, 0, 0]}


def test_set_aside_marks_historical_citations_of_repealed_articles():
    acts = [_act("cc", [(1, None), (2, "ARTICOLO ABROGATO DAL D.LGS. 6 SETTEMBRE 2005, N. 206"),
                        (3, "ARTICOLO ABROGATO DALLA L. 9 GENNAIO 2019, N. 3")])]
    urn = "urn:nir:stato:decreto.legislativo:2005-09-06;206~art146"
    cites = [_cite("consumo", "146", urn, "cc", 1), _cite("consumo", "146", urn, "cc", 2),
             _cite("consumo", "147", urn, "cc", 3), _cite("consumo", "148", urn, "cc", 3)]
    readings = [{"citing_act": "consumo", "citing_article": "147", "target_act": "cc", "target_article": "3",
                 "reason": "past measure under the repealed article", "note": "..."}]
    set_aside(acts, cites, readings, index={"cc": 0})
    assert [(c["class"], c.get("historical")) for c in cites] == [
        ("corpus", None), ("historical", "repealed by the citing act itself"),
        ("historical", "past measure under the repealed article"), ("corpus", None)]
