"""The front page and its pictures are written from the results, never by hand."""
import csv
import os
import re

import pytest

import readme

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_front_page_is_current():
    """README.md, README.it.md, REPRODUCE.md, CITATION.cff and assets/ match what tools/readme.py writes."""
    for rel, text in readme.outputs().items():
        text = text if text.endswith("\n") else text + "\n"
        with open(os.path.join(ROOT, rel)) as f:
            assert f.read() == text, f"{rel} is out of date: run python3 -I tools/readme.py"


def test_the_citation_names_the_author_of_the_licence():
    """The front page in both languages and CITATION.cff ask to cite the person the licence names, with the
    same title and address."""
    with open(os.path.join(ROOT, "LICENSE")) as f:
        author = re.search(r"Copyright \(c\) \d{4} (.+)", f.read()).group(1)
    given, family = author.split(" ", 1)
    for page, start in (("README.md", "## Sources and licence"), ("README.it.md", "## Fonti e licenza")):
        with open(os.path.join(ROOT, page)) as f:
            text = f.read()
        section = text.split(start)[1]
        assert f"> {author}, *{readme.CITE['title']}*, " in section, page
        assert f"author = {{{family}, {given}}}" in section, page
        for licence in ("[MIT](LICENSE)", "[CC BY 4.0](LICENSE-DATA)"):
            assert f"{licence}, © 2026 {author}: " in section, (page, licence)
    with open(os.path.join(ROOT, "LICENSE-DATA")) as f:
        assert f.readline() == "Attribution 4.0 International\n"
    with open(os.path.join(ROOT, "CITATION.cff")) as f:
        cff = f.read()
    for line in (f'  - family-names: "{family}"', f'    given-names: "{given}"', f'title: "{readme.CITE["title"]}"',
                 f'url: "{readme.CITE["url"]}"'):
        assert line in cff.splitlines(), line


def test_social_preview_is_drawn_from_the_current_banner():
    """assets/social-preview.png is 1280 x 640 and carries the hash of the banner it was drawn from."""
    import social_preview
    with open(social_preview.PNG, "rb") as f:
        got = social_preview.info(f.read())
    assert (got["width"], got["height"]) == (1280, 640)
    assert got["banner"] == social_preview.banner_hash(), \
        "assets/social-preview.png is out of date: run python3 -I tools/social_preview.py"


def test_both_languages_carry_the_same_numbers():
    """The Italian page prints 1.234 where the English prints 1,234; the numbers themselves agree."""
    def numbers(path):
        with open(os.path.join(ROOT, path)) as f:
            text = f.read()
        return [re.sub(r"[.,]", "", x) for x in re.findall(r"\b\d{1,3}(?:[.,]\d{3})+\b", text)]
    assert sorted(numbers("README.md")) == sorted(numbers("README.it.md"))


def test_local_links_resolve():
    """Every relative link and picture of the front page names a file that exists."""
    for page in ("README.md", "README.it.md", "REPRODUCE.md", "docs/codes.md"):
        base = os.path.dirname(os.path.join(ROOT, page))
        with open(os.path.join(ROOT, page)) as f:
            text = f.read()
        targets = re.findall(r"\]\(([^)\s#]+)(?:#[^)]*)?\)", text) + re.findall(r'(?:src|srcset)="([^"]+)"', text)
        for t in targets:
            if re.match(r"https?:", t):
                continue
            assert os.path.exists(os.path.normpath(os.path.join(base, t))), f"{page}: {t}"


def test_the_state_section_counts_what_it_leaves_out_as_spent_expired_or_a_repeal_in_doubt():
    """The state section says how many references are set apart as spent, expired and repeals in doubt,
    beside the cured ones, in both languages: a reader of the headline sees what was taken out of it."""
    D = readme.load()
    X = readme.derived(D)
    by = X["state_apart_by"]
    assert by["spent"] and by["expired"] and by["repeal in doubt"]
    for lang, start, end in (("en", "## State law", "## Regional law"),
                             ("it", "## Le leggi dello Stato", "## Le leggi regionali")):
        section = readme.page(D, X, lang).split(start)[1].split(end)[0]
        for tier in ("cured", "spent", "expired", "repeal in doubt"):
            assert readme.n(by[tier], lang) in section, (lang, tier)


def test_the_front_page_reports_the_wrong_dates_of_cited_acts():
    """The count of citations whose date is not the cited act's is in the table at a glance and in the
    state section of both languages, its sample is in the trust table, its file in the results files,
    and its step in REPRODUCE.md."""
    D = readme.load()
    X = readme.derived(D)
    assert X["state_citedate"] == sum(1 for r in D["sd"] if r["result"] == "date") > 0
    for lang, start, end, top in (("en", "## State law", "## Regional law", "## At a glance"),
                                  ("it", "## Le leggi dello Stato", "## Le leggi regionali", "## In sintesi")):
        text = readme.page(D, X, lang)
        glance = text.split(top)[1].split("\n## ")[0]
        assert readme.n(X["state_citedate"], lang) in glance, lang
        assert readme.n(X["state_citedate"], lang) in text.split(start)[1].split(end)[0], lang
        assert "results/state/cited-dates.csv" in text, lang
        assert readme.KIND_NAME[lang]["citedate"] in text, lang
    assert "tools/state/citedates.py" in readme.outputs()["REPRODUCE.md"]


def test_the_front_page_reports_the_acts_that_do_not_exist_and_the_groups_written_twice():
    """The citations of an act that does not exist, and the groups of words written twice, are in the state
    section, in the table at a glance and in the trust table of both languages."""
    D = readme.load()
    X = readme.derived(D)
    assert X["state_noact"] == sum(1 for r in D["sd"] if r["result"] == "no act") > 0
    groups = X["state_text_by"]["repeat-group"]
    assert groups == sum(1 for r in D["st"] if r["kind"] == "repeat-group") > 0
    assert X["reg_text_by"]["repeat-group"] > 0
    for lang, start, end, top in (("en", "## State law", "## Regional law", "## At a glance"),
                                  ("it", "## Le leggi dello Stato", "## Le leggi regionali", "## In sintesi")):
        text = readme.page(D, X, lang)
        assert readme.n(X["state_noact"], lang) in text.split(top)[1].split("\n## ")[0], lang
        section = text.split(start)[1].split(end)[0]
        assert readme.n(X["state_noact"], lang) in section and readme.n(groups, lang) in section, lang
        for kind in ("noact", "repeat-group"):
            assert f"| {readme.KIND_NAME[lang][kind]} | " in text, (lang, kind)


def test_the_headline_sample_note_measures_the_fault_tier_as_it_is_now():
    """The sample was drawn before rules took more rows out of the fault tier: the note counts the confirmed rows
    still in it and sets the estimate against the tier the headline counts, in both languages."""
    D = readme.load()
    X = readme.derived(D)
    now = D["sample"]["now"]
    assert now["fault_total"] == X["state_faults"]
    c = now["shares"]["confirmed"]
    for lang in ("en", "it"):
        note = readme.sample_note(D, X, lang)
        assert readme.pct(c["of_tier"], lang) in note and readme.pct(c["of_tier_high"], lang) in note, lang
        assert readme.n(X["state_faults"], lang) in note and readme.n(int(round(c["estimate"], -2)), lang) in note
        # the references that came in after the draw are in the total and not in the estimate
        assert {"en": "is on the low side", "it": "è per difetto"}[lang] in note, lang


def test_the_names_of_an_axiom_file_are_read_whole(tmp_path):
    """A name may hold a prime or end in one: it runs to the last quote before what the theorem depends on.
    A line that begins with a quote and has neither form of an audit's line is refused. Any other line is
    not a theorem: Lean goes on with a long list of axioms on a line that begins with a blank."""
    path = tmp_path / "axioms.txt"
    path.write_text("'A.foo' depends on axioms: [propext]\n'A.foo'' depends on axioms: [propext,\n"
                    " Classical.choice]\n'A.it's' does not depend on any axioms\nBuild completed successfully.\n")
    assert readme.theorems(path) == ["A.foo", "A.foo'", "A.it's"]
    path.write_text("'A.foo' is not known\n")
    with pytest.raises(ValueError):
        readme.theorems(path)


def test_a_theorem_that_two_audits_name_is_counted_once():
    """Audit.lean and AuditChecks.lean both name the theorems of ItLaw/Checks, so their lines are in two axiom
    files. The page counts the theorems, not the lines, and its three numbers add up."""
    lines = {}
    for key, path in (("codes", "axioms.txt"), ("cited", "cited-axioms.txt"), ("checks", "checks/axioms.txt"),
                      ("state", "state/axioms.txt"), ("regions", "regions/axioms.txt")):
        with open(os.path.join(ROOT, "results", *path.split("/"))) as f:
            lines[key] = {line[1:line.rindex("' d")]: line for line in f if line.startswith("'")}
    different = {t for listed in lines.values() for t in listed}
    # One name in two files is one theorem where both audits print it from one module: a hand-written one,
    # which each audit imports from ItLaw, with the same axioms in both files.
    twice = [t for t in different if sum(t in listed for listed in lines.values()) > 1]
    assert [t for t in twice if not t.startswith("ItLaw.")] == []
    assert [t for t in twice if len({listed[t] for listed in lines.values() if t in listed}) > 1] == []
    D = readme.load()
    X = readme.derived(D)
    assert X["thm_total"] == len(different)
    assert X["thm_total"] == D["thm"]["state"] + D["thm"]["regions"] + X["thm_codes"]
    for lang, more, total in (("en", ": {} more theorems", "In all, {} theorems."),
                              ("it", ": altri {} teoremi", "In tutto, {} teoremi.")):
        text = readme.page(D, X, lang)
        assert more.format(readme.n(X["thm_codes"], lang)) in text, lang
        assert total.format(readme.n(X["thm_total"], lang)) in text, lang
    # a name that a second file repeats does not move the total, whatever the files hold today
    D["thm_names"]["regions"] = D["thm_names"]["regions"] + D["thm_names"]["state"][:3]
    assert readme.derived(D)["thm_total"] == len(different)


def test_the_front_page_says_how_to_ask_who_cites_a_provision():
    """The section on who cites a provision has the counts of the tables and the command, the files are in the table of
    results, in both languages, and REPRODUCE.md has the step that makes them."""
    D = readme.load()
    X = readme.derived(D)
    counts = D["citations"]
    for lang, start in (("en", "## Who cites a provision"), ("it", "## Chi cita una disposizione")):
        text = readme.page(D, X, lang)
        section = text.split(start)[1].split("\n## ")[0]
        assert "python3 -I tools/who_cites.py" in section and "docs/citations.md" in section, lang
        most = counts["state"]["most cited"]
        assert readme.act_name(most["act"], lang) in section and readme.n(most["acts"], lang) in section, lang
        for corpus in ("state", "regions"):
            assert readme.n(counts[corpus]["references"], lang) in section, (lang, corpus)
            for said in counts[corpus]["named in the texts read"].values():
                assert f"{said['found']} {'of' if lang == 'en' else 'su'} {said['named']}" in section, (lang, corpus)
            for file, rows in counts[corpus]["rows"].items():
                line = next(ln for ln in text.splitlines() if ln.startswith(f"| [`results/citations/{file}`]"))
                assert line.endswith(f"| {readme.n(rows, lang)} |"), (lang, file)
    assert "tools/citations.py" in readme.outputs()["REPRODUCE.md"]
    assert "tools/recall.py --draw 270" in readme.outputs()["REPRODUCE.md"]
    assert "tools/regions/gu_regioni.py texts lombardia veneto" in readme.outputs()["REPRODUCE.md"]


def test_texts_older_than_the_tax_codes_are_said_to_be():
    """Since 1 January 2027 eight tax codes stand in the place of d.P.R. 917/1986 and of other acts: a page made from texts downloaded
    before that day says so, and one made from later texts does not."""
    D = readme.load()
    X = readme.derived(D)
    said = {"en": "Since 1 January 2027", "it": "Dal 1\u00b0 gennaio 2027"}
    for days, there in ((("2026-12-09", "2026-12-10"), True), (("2027-01-12", "2027-01-13"), False)):
        for lang, words in said.items():
            text = readme.page(dict(D, state_days=days), X, lang)
            assert (words in text) is there, (lang, days)


def test_the_limits_say_what_the_reader_was_measured_to_miss():
    """The share of the citations that the tools find was measured (docs/citations.md): the limits give it, and do not say that it is unknown."""
    D = readme.load()
    X = readme.derived(D)
    found, named = (sum(D["citations"][c]["named in the texts read"][kind][k] for c in ("state", "regions") for kind in ("article", "act")) for k in ("found", "named"))
    for lang, heading, words in (("en", "## Limits", f"{found} of {named} citations"), ("it", "## Limiti", f"{found} citazioni su {named}")):
        limits = readme.page(D, X, lang).split(heading)[1].split("\n## ")[0]
        assert words in limits and "not measured" not in limits and "non è misurata" not in limits


def test_the_regional_section_says_where_later_laws_tell_of_a_repeal():
    D = readme.load()
    X = readme.derived(D)
    with open(os.path.join(ROOT, "results", "regions", "repeal-clauses.csv"), encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    laws, articles, commi = (sum(1 for r in rows if (bool(r["article"]), bool(r["comma"])) == x) for x in ((False, False), (True, False), (True, True)))
    for lang, start, end in (("en", "## Regional law", "\n## "), ("it", "## Le leggi regionali", "\n## ")):
        text = readme.page(D, X, lang)
        section = text.split(start)[1].split(end)[0]
        said = next(p for p in section.split("\n") if "results/regions/repeal-clauses.csv" in p)
        assert all(readme.n(x, lang) in said for x in (laws, articles, commi)), lang
        assert readme.n(len(rows), lang) in next(ln for ln in text.splitlines() if ln.startswith("| [`results/regions/repeal-clauses.csv`]"))


def test_the_gaps_name_the_years_whose_laws_have_no_text():
    g = {"name": "Lombardia", "text_laws": 800, "first": "1971", "last": "2026", "empty": "", "textless": "1971-1986, 2012-2023"}
    short = {**g, "name": "Umbria", "textless": "1971"}  # a year or two of laws all repealed say nothing of the source
    assert readme.gaps([g, short], "en").endswith(": Lombardia no text for the laws of 1971-1986 and 2012-2023.")
    assert readme.gaps([g, short], "it").endswith(": Lombardia nessun testo per le leggi degli anni 1971-1986 e 2012-2023.")


def test_the_regions_read_in_an_original_text_are_told_apart():
    """Of Lombardia the source says which laws are in force, of the others not even that: the front page says each."""
    D = readme.load()
    X = readme.derived(D)
    known = {"en": "Lombardia's catalogue says which laws are in force", "it": "Il catalogo della Lombardia dice quali leggi sono in vigore"}
    gone = {"en": "a catalogue of titles with no text", "it": "un catalogo dei titoli senza testo"}
    many = {"en": "Seven Regions and Provinces", "it": "Sette tra Regioni e Province"}
    for lang in ("en", "it"):
        text = readme.page(D, X, lang)
        assert known[lang] in text and gone[lang] not in text
        assert f"- {many[lang]}" in text
        none = text.split(known[lang])[0].rsplit("\n", 1)[1]
        assert "Lombardia" not in none and "Veneto" in none
    assert not [a for a, t in readme.outputs().items() if a.startswith("assets/") and re.search("catalogue only|solo catalogo", t)]
