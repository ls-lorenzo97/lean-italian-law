from check_quotes import check, rules_in

SRC = '''
  { article := "537", family := ⟨false, .one, false⟩, kids := 6, spouse := 0, asc := 0,
    quote := "a questi e' riservata la meta' del patrimonio" },
  { article := "538", family := ⟨false, .none, true⟩, kids := 0, spouse := 0, asc := 4,
    quote := "riservato un quarto" }
'''
ARTS = {"537": "se il genitore lascia un figlio solo, ... a questi e' riservata la meta' del patrimonio.",
        "538": "a favore di questi e' riservato un terzo del patrimonio"}


def test_rules_in_reads_article_and_quote():
    assert rules_in(SRC) == [("537", "a questi e' riservata la meta' del patrimonio"), ("538", "riservato un quarto")]


def test_check_reports_only_the_misquote():
    assert check(SRC, ARTS) == ["538: quote not found: 'riservato un quarto'"]
