"""Check that every quote in the rules slice is verbatim Normattiva text.

  python3 -I tools/check_quotes.py      exit 1 if any quote is not a substring
                                        of its c.c. article text
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES = os.path.join(ROOT, "ItLaw", "Rules", "Legittima.lean")

_RULE = re.compile(r'article\s*:=\s*"([^"]+)".*?quote\s*:=\s*"((?:[^"\\]|\\.)*)"', re.S)


def rules_in(src: str) -> list:
    return [(a, q.replace('\\"', '"')) for a, q in _RULE.findall(src)]


def check(src: str, articles: dict) -> list:
    bad = []
    for art, quote in rules_in(src):
        text = " ".join(articles.get(art, "").split())
        if " ".join(quote.split()) not in text:
            bad.append(f"{art}: quote not found: {quote!r}")
    return bad


def main() -> int:
    model = json.load(open(os.path.join(ROOT, "data", "model", "cc.json")))
    arts = {a["label"]: a["text"] for a in model["articles"]}
    src = open(RULES).read()
    bad = check(src, arts)
    for b in bad:
        print(b)
    print(f"{len(rules_in(src))} quotes checked, {len(bad)} not found")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
