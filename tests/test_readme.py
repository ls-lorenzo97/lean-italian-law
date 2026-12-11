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
