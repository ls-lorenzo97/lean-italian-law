"""The front page and its pictures are written from the results, never by hand."""
import os
import re

import readme

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_front_page_is_current():
    """README.md, README.it.md, REPRODUCE.md and assets/ match what tools/readme.py writes."""
    for rel, text in readme.outputs().items():
        text = text if text.endswith("\n") else text + "\n"
        with open(os.path.join(ROOT, rel)) as f:
            assert f.read() == text, f"{rel} is out of date: run python3 -I tools/readme.py"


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


def test_the_state_section_counts_what_it_leaves_out_as_spent_or_as_a_repeal_in_doubt():
    """The state section says how many references are set apart as spent and as repeals in doubt,
    beside the cured ones, in both languages: a reader of the headline sees what was taken out of it."""
    D = readme.load()
    X = readme.derived(D)
    by = X["state_apart_by"]
    assert by["spent"] and by["repeal in doubt"]
    for lang, start, end in (("en", "## State law", "## Regional law"),
                             ("it", "## Le leggi dello Stato", "## Le leggi regionali")):
        section = readme.page(D, X, lang).split(start)[1].split(end)[0]
        for tier in ("cured", "spent", "repeal in doubt"):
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
