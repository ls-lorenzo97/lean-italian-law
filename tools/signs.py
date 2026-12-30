"""Signs that a source sends in another code.

Normattiva and the Gazzetta Ufficiale send a few signs of some texts in the code of another machine, and they arrive as control
characters: the "°" of "legge 1° marzo 1986, n. 64" in acts that are mostly of 1987-1997, and the marks of windows-1252
("dell’art. 115", "“farista”", "articolo 114–terdecies") in a few, mostly of 2002-2012. In 11 laws of Basilicata the "°" comes
as "›", which is the same code read as windows-1252. A reader that expects the sign misses the reference. Every converter of the
state and of the Regions puts them right as it writes the model (tools/state/parse.py, write_model of the Regions).

put_right(text)   the text with these signs put right, one for one: the places of the links in it still hold

The letters that come so ("può", "nonché") are left: they came in more codes than one, and no reading depends on them. So are
the marks that come as three letters.
"""
import re

_SIGNS = {"\x9b": "°", "›": "°", "\x8c": "°", "\x80": "€", "\x85": "…", "\x91": "‘", "\x92": "’",
          "\x93": "“", "\x94": "”", "\x96": "–", "\x97": "—"}
# \x8c is a letter unless a number stands before it; "›" closes a quotation, but in every text held it is this sign after a
# number; \x80 after "â" is the second of the three letters of a mark
_SENT = re.compile("(?<=[\\dIVX])\x8c|(?<=\\d)›|(?<!â)\x80|(?<!â\x80)[\x85\x91-\x94\x96\x97\x9b]")


def put_right(t: str) -> str:
    return _SENT.sub(lambda m: _SIGNS[m.group()], t)
