"""Citations of the codes that name a provision on purpose as it was (status "historical",
the same name and rules as the cited-laws list): they leave the checks and are listed in
results/historical.csv with their reason."""
from cite import cites_for_article


def _why(text, key, heading=None, known=None):
    art = {"heading": heading, "text": text, "tagged_refs": [], "amended": []}
    return [(c["class"], c["target_key"], tuple(c["article"])[0], c.get("historical"))
            for c in cites_for_article(art, key, known)]


def test_repealing_comma_names_what_it_repeals():
    t = "1. Sono abrogati gli articoli 15 e 16 del codice civile."
    assert _why(t, "cpp") == [("historical", "cc", 15, "repealing comma"), ("historical", "cc", 16, "repealing comma")]


def test_redirect_clause_names_the_old_article():
    t = ("1. I riferimenti all'articolo 213 del codice della navigazione si intendono fatti all'articolo 5 "
         "del presente codice.\n2. Si applica l'articolo 4 del codice della navigazione.")
    assert _why(t, "nautica") == [("historical", "cnav", 213, "redirect clause"), ("internal", "nautica", 5, None),
                                  ("corpus", "cnav", 4, None)]  # the new provision is a live reference


def test_redirect_clause_listing_old_articles():
    t = ("1. Tutti i riferimenti al codice della navigazione si intendono riferiti al presente codice. In particolare:\n"
         "a) l'articolo 213 del codice della navigazione deve intendersi riferito all'articolo 5 del presente codice;\n"
         "b) gli articoli 214 e 215 del codice della navigazione devono intendersi rispettivamente riferiti agli "
         "articoli 6 e 7 del presente codice.")
    assert [(c, n) for c, _, n, _ in _why(t, "nautica")] == [
        ("historical", 213), ("internal", 5), ("historical", 214), ("historical", 215), ("internal", 6), ("internal", 7)]


def test_adaptation_clause_is_not_a_redirect():
    # com 2149, contratti23 153: the subject is a power or a rule, not a reference
    t = ("7. Le facolta' previste dall'articolo 1389, per il personale del Corpo della Guardia di finanza, si "
         "intendono riferite al Ministro dell'economia e delle finanze.")
    assert _why(t, "com") == [("internal", "com", 1389, None)]
    t = ("1. Si applicano i seguenti articoli:\na) articolo 71, salvo che la disposizione sull'avviso di "
         "pre-informazione si intende riferita all'avviso periodico indicativo;")
    assert _why(t, "contratti23") == [("internal", "contratti23", 71, None)]


def test_redirect_words_must_be_passive_and_in_the_same_sentence():
    # cpp 520: "intende contestare i fatti"; cci 308: the redirect is the next sentence
    t = "1. Quando intende contestare i fatti o le circostanze indicati negli articoli 516 e 517, il pubblico ministero."
    assert [c for c, _, _, _ in _why(t, "cpp")] == ["internal", "internal"]
    t = ("1. Con l'avvertimento sulle conseguenze di cui all'articolo 10, comma 3. La comunicazione s'intende "
         "fatta con riserva delle eventuali contestazioni.")
    assert _why(t, "cci") == [("internal", "cci", 10, None)]


def test_source_note_in_the_heading():
    got = _why("1. Il responsabile e' nominato.", "regcontratti",
               heading="Responsabile del procedimento (art. 7 del codice civile)")
    assert got == [("historical", "cc", 7, "source note in the heading")]


def test_heading_that_cites_without_a_note_is_checked():
    got = _why("1. Testo.", "dacc", heading="Attuazione dell'articolo 7 del codice civile")
    assert got == [("corpus", "cc", 7, None)]


def test_rubric_printed_in_brackets_is_not_a_note():
    # cci 20, cap 114-bis: Normattiva prints some rubrics in brackets; a note starts with the article or the act
    got = _why("1. Testo.", "cci", heading="(Sospensione di cause di scioglimento di cui agli articoli 2446 e 2447 "
                                          "del codice civile)")
    assert [c for c, _, _, _ in got] == ["corpus", "corpus"]
    t = "(Disposizioni specifiche ai giudizi di cui all'articolo 119 del codice civile)\n1. Gli atti sono impugnati."
    assert _why(t, "dacc") == [("corpus", "cc", 119, None)]
    t = "1. Il Comitato e' istituito.\n(Sospensione di cui all'articolo 5 del codice civile)"
    assert _why(t, "cpo") == [("corpus", "cc", 5, None)]


def test_note_naming_the_implemented_code_article():
    # regcds: "(Artt. 3 e 4 Cod. Str.)" names the code articles the regulation implements, as they were
    got = _why("(Artt. 3 e 4 Cod. Str.)\n\n1. Testo.", "regcds")
    assert got == [("historical", "cds", 3, "source note after the rubric"),
                   ("historical", "cds", 4, "source note after the rubric")]
    got = _why("1. Testo.", "regcds", heading="(Art. 10 Cod. Str.) Provvedimento di autorizzazione")
    assert got == [("historical", "cds", 10, "source note in the heading")]


def test_source_note_after_the_rubric_in_the_text():
    t = "Pianificazione (Articolo 3 del codice civile)\n1. Si applica l'articolo 5 del codice civile."
    assert _why(t, "protciv") == [("historical", "cc", 3, "source note after the rubric"), ("corpus", "cc", 5, None)]


def test_amending_comma_names_the_provision_it_amended():
    t = ("1. All'articolo 5 del codice civile, dopo il primo comma e' aggiunto il seguente: \"Testo.\".\n"
         "2. Si applica l'articolo 5 del codice civile.")
    assert _why(t, "dacc") == [("historical", "cc", 5, "amending comma"), ("corpus", "cc", 5, None)]


def test_citation_inside_quoted_words_is_not_the_codes_own():
    t = "1. Nel testo resta la formula: \"ai sensi dell'articolo 30 del codice civile\".\n2. Si applica l'articolo 31 del codice civile."
    assert _why(t, "cap") == [("historical", "cc", 30, "quoted text"), ("corpus", "cc", 31, None)]


def test_source_note_line():
    t = "1. Il Comitato e' istituito.\n(articoli 4 e 9 del codice civile)"
    assert {(c, w) for c, _, _, w in _why(t, "cpo")} == {("historical", "source note")}


def test_ordinary_citation_stays_checked():
    t = "1. Si applica l'articolo 2043 del codice civile.\n2. Si applica l'articolo 7."
    assert [c for c, _, _, _ in _why(t, "cpp", known={"cpp": {(7, 0, 0, 0)}})] == ["corpus", "internal"]
