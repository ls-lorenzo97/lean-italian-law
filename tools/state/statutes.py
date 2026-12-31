"""The statute of a Region, as the act that the word "Statuto" names.

A Region with a special statute has it from a constitutional law, or from an act that a constitutional law stands behind, and
the state index holds it. The others have one that they approve themselves: tools/regions holds the text of some.

    statutes.at(t, w, ctx)  the act named at w, as refs.act_at gives it, or None where the words are of no statute held here

"Statuto" is also what a body, a company, a university or a treaty has. So the word is a Region's only
- with the name of the Region: "Statuto speciale per la Sardegna", "Statuto della Regione Umbria";
- in a Region's own acts, with a word that only a Region's has: "Statuto speciale", "Statuto di autonomia", "Statuto regionale", "Statuto
  della Regione". In a law of the State the title says which one, where it names one: "Norme di attuazione dello statuto speciale per ...";
- in those acts, alone: with a capital letter where the article speaks of no other body's statute, with a small one where the whole act
  speaks of none, or in what only the statute of the Region rules (when a law takes effect, which laws the Commissioner of the State may
  challenge).

A Region had another statute before the one in force. The acts of that time mean that one, so an act older than the statute goes to the one
before where it is held (Trentino-Alto Adige), and is left alone elsewhere.
"""
import re

SARDEGNA, AOSTA, TRENTINO_1948 = (f"legge.costituzionale:1948-02-26;{n}" for n in (3, 4, 5))
TRENTINO = "decreto.del.presidente.della.repubblica:1972-08-31;670"
FRIULI = "legge.costituzionale:1963-01-31;1"
SICILIA = "regio.decreto.legislativo:1946-05-15;455"

# region: (the first day it was surely in force, the statute), the latest first
SPECIAL = {"sardegna": [("", SARDEGNA)], "valle.d.aosta": [("", AOSTA)], "friuli.venezia.giulia": [("", FRIULI)], "sicilia": [("", SICILIA)],
           "trentino.alto.adige": [("1972-11-20", TRENTINO), ("", TRENTINO_1948)]}
ORDINARY = {"basilicata": [("2016-11-18", "legge.statutaria.basilicata:2016-11-17;1")],
            "calabria": [("2004-11-07", "legge.regionale.calabria:2004-10-19;25")],
            "campania": [("2009-07-01", "legge.regionale.campania:2009-05-28;6")],
            "emilia.romagna": [("2005-05-01", "legge.regionale.emilia.romagna:2005-03-31;13")],
            "lazio": [("2004-12-01", "legge.statutaria.regionale.lazio:2004-11-11;1")],
            "liguria": [("2005-06-01", "legge.statutaria.regionale.liguria:2005-05-03;1")],
            "lombardia": [("2008-06-15", "legge.statutaria.regionale.lombardia:2008-05-14;1")],
            "marche": [("2005-04-01", "legge.statutaria.marche:2005-03-08;1")],
            "puglia": [("2004-06-01", "legge.regionale.puglia:2004-05-12;7")],
            "umbria": [("2005-06-01", "legge.regionale.umbria:2005-04-16;21")]}
STATUTES = {**SPECIAL, **ORDINARY}
KEYS = frozenset(k for v in STATUTES.values() for _, k in v)
IN_ANNEX = frozenset((SICILIA, TRENTINO))  # the statute is annexed to the decree that approves it, which has an article 1 too
PROVINCES = {"provincia.trento": "trentino.alto.adige", "provincia.bolzano": "trentino.alto.adige"}

_DASH = r"[\s\-\u2013]*"
NAMES = {"sardegna": r"Sardegna|sarda", "valle.d.aosta": r"Valle\s+d['\u2019]\s*Aosta", "sicilia": r"Sicilia(?:na)?",
         "friuli.venezia.giulia": rf"Friuli{_DASH}Venezia{_DASH}Giulia", "trentino.alto.adige": rf"Trentino{_DASH}Alto{_DASH}Adige(?:\s*/\s*S[\u00fcu]dtirol)?",
         "emilia.romagna": rf"Emilia{_DASH}Romagna", **{r: r.capitalize() for r in ORDINARY if "." not in r}}
_NAME = "|".join(f"(?P<r{i}>{p})" for i, p in enumerate(NAMES.values()))
_OF = r"(?:per\s+(?:la|il)|del(?:la)?|di)\s+"
_STATUTE = re.compile(
    r"(?:(?:del|dello)\s+)?(?:(?P<this>presente)\s+|(?P<whose>proprio|suo|loro|relativo|rispettivo)\s+|"
    r"(?:vigente|nuovo|citato|predetto|suddetto|richiamato|medesimo|stesso)\s+)?(?P<word>statuto)\b"
    r"(?P<kind>(?:\s+(?:speciale|regionale|autonomistico|di\s+autonomia|d['\u2019]\s*autonomia))*)"
    rf"(?:(?P<sic>\s+siciliano\b)|\s+{_OF}(?:(?:regione|provincia)\s+)?(?:autonoma\s+)?(?:{_OF})?(?:{_NAME})\b|(?P<own>\s+della\s+regione\b(?:\s+autonoma\b)?))?", re.I)
_SPECIAL = re.compile(r"speciale|autonom", re.I)
_OF_A_BODY = re.compile(r"\s*,?\s*(?:(?:del(?:l[aeo])?|dei|degli|di)\s|dell['\u2019]|(?:consortile|comunale|provinciale|organico|aziendale|societario|sociale|tipo|stesso)\b)", re.I)
_APPROVED = re.compile(r"\s*,?\s*approvat[oa]\s+(?:con|dal)\s+(?!legge\b|l\.)", re.I)  # by a decree or a resolution, as a body's is
# "dichiarata urgente ai sensi dell'articolo 33 dello Statuto ed entra in vigore", "impugnato dal Commissario dello Stato ai sensi dell'art. 28 dello Statuto"
_TAKES_EFFECT = re.compile(r"\s*,?\s*(?:ed?\s+|essa\s+|la\s+(?:presente\s+)?legge\s+)?(?:[ei]ntr(?:a|er)|dal\s+commissario\s+dello\s+stato)", re.I)
_FOR_SICILY = re.compile(r"\s*,?\s*dal\s+commissario\s+dello\s+stato\s+per\s+la\s+(?:regione\s+siciliana|sicilia)\b", re.I)
_URGENT = re.compile(r"\b(?:dichiarat[ao]\s+urgente|impugnat[oaie])\b[^;]{0,200}$", re.I)
_OTHER = re.compile(rf"\bstatut[oi]\s+(?:(?:del(?:l[aeo])?|dei|degli|di)\s+|dell['\u2019]\s*)(?!(?:regione|autonomia)\b|(?:{'|'.join(NAMES.values())})\b)", re.I)
# "La Regione, in attuazione dell'articolo 5 del proprio Statuto, promuove ...", and not "La Regione partecipa al consorzio che, ai sensi ..."
_OF_THE_REGION = re.compile(r"\bLa\s+Regione\b(?:(?!\b(?:che|(?:il|la|i|le)\s+qual[ei])\b)[^.;:]|(?<=\b[Aa]rt)\.|(?<=\b[Aa]rtt)\.|(?<=\bn)\.){0,300}$", re.I)
_ANY = re.compile(r"\bstatut[oi]\b", re.I)
_WITH_NUMBER = re.compile(r"\bart(?:icol[oi]|t?\.)\s*\d[^;:]*$", re.I)
_REGIONAL = re.compile(r"[a-z.]*?\.(?:(?:regionale|provinciale|provincia|regione)\.|statutaria\.(?=\w+:))(?P<region>[^:]+):")


def in_force(region: str, day: str):
    """The statute that an act of that day means, or None where it is not held."""
    return next((key for since, key in STATUTES[region] if day >= since), None)


def by_name(words: str):
    """The statute in force of the Region that the words name, or None."""
    m = _STATUTE.fullmatch(re.sub(r"^(?:lo|il)\s+", "", words))
    region = m and named_region(m)
    return STATUTES[region][0][1] if region else None


def named_region(m):
    """The Region that a match of _STATUTE names."""
    return "sicilia" if m["sic"] else next((r for i, r in enumerate(NAMES) if m[f"r{i}"]), None)


def region_of(ctx):
    """The Region whose statute the act means by the word alone: its own, or for a law of the State the only one its title names."""
    m = _REGIONAL.match(ctx.key)
    if m:
        region = PROVINCES.get(m["region"], m["region"])
        return region if region in STATUTES else None
    title = ctx.act.get("title") or ""
    named = {r for r, p in NAMES.items() if r in SPECIAL and re.search(rf"\b(?:{p})\b", title, re.I)}
    return next(iter(named)) if len(named) == 1 and re.search(r"\bstatut[oi]\b", title, re.I) else None


def of_no_other(act) -> bool:
    """Whether every time an act of a Region says "statuto" alone, it is for an article of it: no body of which it speaks has one."""
    for text in (c.get("t") or "" for p in act.get("parts") or () for a in p["articles"] for c in a["c"]):
        for m in _ANY.finditer(text):
            named = _STATUTE.match(text, m.start())
            if not (named and named.end() > m.end()) and not _WITH_NUMBER.search(text[max(0, m.start() - 160):m.start()]) or _OF_A_BODY.match(text, m.end()):
                return False
    return bool(act.get("parts"))


def alone(t: str, m, ctx) -> bool:
    """Whether "Statuto" with no other word is the Region's."""
    if ctx.part or _OF_A_BODY.match(t, m.end()) or _APPROVED.match(t, m.end()):
        return False
    if _TAKES_EFFECT.match(t, m.end()) or _URGENT.search(t, 0, m.start()):
        return True
    if not _REGIONAL.match(ctx.key):
        return True  # the title of the law of the State is about this statute
    if _OTHER.search(ctx.act.get("title") or "") or any(_OTHER.search(x) for x in ctx.texts or [t]):
        return False
    return m["word"][0] == "S" or of_no_other(ctx.act)


def at(t: str, w: int, ctx):
    """(key, how, end) for the statute of a Region named at w, "@outside" for another one, or None where no statute is named or the
    words after it say what it is ("Statuto dei lavoratori")."""
    m = _STATUTE.match(t, w)
    if not m:
        return None
    named = named_region(m) or _FOR_SICILY.match(t, m.end()) and "sicilia"
    its_own = m["kind"] or m["own"] or m["whose"] in ("proprio", "suo") and _OF_THE_REGION.search(t, 0, m.start())
    own = named or (None if m["whose"] and not its_own or m["this"] else region_of(ctx))
    if ctx.key in KEYS and (m["this"] or own and any(ctx.key == k for _, k in STATUTES[own])) and not _OF_A_BODY.match(t, m.end()):
        return "@self", ("named", "Statuto"), m.end()
    if own and (named or (own in SPECIAL if _SPECIAL.search(m["kind"]) else its_own or alone(t, m, ctx))):
        key = in_force(own, ctx.act.get("date") or "")
        if key:
            return key, ("named", "Statuto"), m.end()
    return None if _OF_A_BODY.match(t, m.end()) else ("@outside", ("named", "Statuto"), m.end())
