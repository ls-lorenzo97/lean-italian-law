"""Find and check every reference in the text in force of every regional law.

  python3 -I tools/regions/region_refs.py [--only toscana]

Needs data/model/state/index.pkl (tools/state/index.py) and data/model/regions/index.pkl
(tools/regions/region_index.py). The reading is the state one (tools/state/refs.py: tagged links
and words, the same historical and elliptical rules), with the regional acts added to the index
and two hooks:

  links  the sources' own links: Tuscan "/it/legge/regione.toscana/2015-01-07/1/main#art7-com6",
         "/it/decreto.legislativo/stato/2000-08-18/267/main#art15"; Demetra
         "articolo?urn=urn:nir:regione.emilia.romagna:legge:1994-05-12;19&...&anc=art24", Arianna
         "dettaglioLegge.do?urnLegge=urn:nir:regione.piemonte:legge:1995-03-01;28@2026-12-10#art1-com1"
         and Normattiva "N2Ls?urn:nir:stato:legge:1990-08-07;241~art3"
  words  "legge regionale 12 maggio 1994, n. 19", "l.r. n. 19 del 1994", "L.R. 19/1994",
         "medesima legge regionale": a law of the same Region, or of the Region named after it
         ("legge regionale della Lombardia ..."); a regional regulation is outside (not indexed)

A state act cited by a regional law is judged against the state index, a regional law against
the regional one. Writes data/model/regions/refs/<region>.jsonl.gz, .findings.jsonl.gz and
.redirects.jsonl.gz, as tools/state/refs.py does per window.
"""
import argparse
import glob
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "state"))
import common  # noqa: E402
import own_notes  # noqa: E402
import region_index  # noqa: E402
import refs as R  # noqa: E402  (tools/state/refs.py)
import index as stix  # noqa: E402  (tools/state/index.py)
import actref  # noqa: E402
import cite  # noqa: E402
import spellings  # noqa: E402
from desig import COMMA_NUM, parse_comma  # noqa: E402

OUT = os.path.join(common.MODEL, "refs")
REG = None  # the regional index
ENDED = {}  # what the Regions' later laws repealed inside a law (region_index.by_law)

REGION_NAMES = {
    "abruzzo": r"Abruzzo", "basilicata": r"Basilicata", "calabria": r"Calabria", "campania": r"Campania",
    "emilia.romagna": r"Emilia[\s\-]*Romagna", "friuli.venezia.giulia": r"Friuli[\s\-]*Venezia[\s\-]*Giulia",
    "lazio": r"Lazio", "liguria": r"Liguria", "lombardia": r"Lombardia", "marche": r"Marche", "molise": r"Molise",
    "piemonte": r"Piemonte", "puglia": r"Puglia", "sardegna": r"Sardegna", "sicilia": r"Sicilia|siciliana",
    "toscana": r"Toscana", "trentino.alto.adige": r"Trentino[\s\-]*Alto[\s\-]*Adige", "umbria": r"Umbria",
    "valle.d.aosta": r"Valle\s+d['’]\s*Aosta", "veneto": r"Veneto",
}
_MONTHS = "|".join(common.MONTHS)
_REGNAME = r"(?:\s+(?:della\s+|dell['’]\s*)?(?:Regione\s+)?(?P<reg>" + "|".join(
    f"(?P<r{i}>{p})" for i, p in enumerate(REGION_NAMES.values())) + r"))?"
_NUM = r"(?:(?:n\.\s*)?n\.|nn\.|n°|nr\.|numero)\s*"
# the month in words or in figures: "8 novembre 2000", "8/11/2000", "23- 12- 78"
_MONTH = rf"(?:(?<=\s)(?:{_MONTHS})(?=\s)|[./-]\s*\d{{1,2}}\s*[./-])"
_FORMS = (rf"(?:del\s+|n\.\s*)?(?P<d>\d{{1,2}})\s*(?:°|º)?\s*(?P<m>{_MONTH})\s*(?P<y>\d{{4}}|\d\d)\b\s*,?\s*{_NUM}(?P<n>\d+)"
          rf"|{_NUM}(?P<n4>\d+)\s*(?:,\s*)?del\s+(?P<d4>\d{{1,2}})\s*(?:°|º)?\s*(?P<m4>{_MONTH})\s*(?P<y4>\d{{4}}|\d\d)\b"
          rf"|(?:{_NUM})?(?P<n2>\d+)\s+del(?:l['’])?\s*(?:anno\s+)?(?P<y2>\d{{4}})\b"
          rf"|(?:{_NUM})?(?P<n3>\d+)\s*/\s*(?P<y3>\d{{4}}|\d{{2}})\b(?!\s*/)")
_ADJ = rf"(?:{spellings._BACK})?"
_LAW = r"(?:legge[\s-]+regionale|legge\s+reg\.|l\.\s?r\.|l\.\s?reg\.|(?<!\w)lr(?!\w))"
_REG_ACT = re.compile(rf"(?:{cite.GEN})?{_ADJ}{_LAW}{_REGNAME}\s*(?:{_FORMS})", re.I)
# A regulation of a Region is named as such, or by the decree of the President that gives it: "decreto del Presidente della Regione
# 29 dicembre 2005, n. 0463/Pres.", "d.P.P. 22 giugno 2004, n. 6-16/Leg". "D.P.R." alone is a decree of the President of the Republic.
_REGULATION = r"(?:(?:regolamento\s+|reg(?:olam|ol)?\.\s?)(?:regionale|reg\.)|r\.\s?r\.)"
_DECREE = (r"(?P<decree>decreto\s+(?:del\s+)?presidente\s+(?:della\s+(?:(?P<giunta>giunta)\s+(?:regionale|provinciale)|regione|provincia)|regionale)|"
           r"d\.\s?p\.\s?(?:g\.\s?[rp]\.|p\.|reg\.|r\.\s?reg\.)|(?<!\w)dp(?:g[rp]|p|reg)(?!\w)\.?)")
# "regolamento per la concessione di contributi ..., emanato con decreto del Presidente della Regione 4 dicembre 2007, n. 0396/Pres."
_GIVEN_BY = r"regolamento\b[^.;()]{0,250}?\b(?:(?:emanato|approvato|adottato|emesso)\s+con|di\s+cui\s+al)\s+"
_DAY = rf"(?P<d>\d{{1,2}})\s*(?:°|º)?\s*(?P<m>{_MONTH})\s*(?P<y>\d{{4}}|\d\d)\b"
_RNUM = r"(?P<n{0}>\d+(?:\s?[-\u2013]\s?\d+(?=\s?/\s?l))?)(?:\s?/\s?(?:pres|leg(?:isl)?|l|r)\b\.?)?"
_REGUL_ACT = re.compile(
    rf"(?:{cite.GEN})?{_ADJ}(?:{_REGULATION}{_REGNAME}|(?:{_GIVEN_BY})?{_DECREE})\s*,?\s*(?:(?:del\s+|n\.\s*)?{_DAY}\s*,?\s*{_NUM}{_RNUM.format('')}"
    rf"|{_NUM}{_RNUM.format('4')}\s*,?\s*del\s+{_DAY.replace('<d>', '<d4>').replace('<m>', '<m4>').replace('<y>', '<y4>')}"
    rf"|(?:{_NUM})?{_RNUM.format('2')}\s*(?:/|del(?:l['\u2019])?\s*(?:anno\s+)?)\s*(?P<y2>\d{{4}}|\d\d(?!\d))\b(?!\s*/))", re.I)
# "del regolamento 24 aprile 2006, n. 2/R": the one of the Region if it has one of that day; "legge statutaria 1/2005", the law that is its Statute
_BARE_REGULATION = re.compile(rf"(?:{cite.GEN})?{_ADJ}regolamento\s+(?:del\s+)?{_DAY}\s*,?\s*{_NUM}{_RNUM.format('')}", re.I)
_STATUTORY = re.compile(rf"(?:{cite.GEN})?{_ADJ}legge\s+statutaria(?:\s+regionale)?\s*(?:{_FORMS})", re.I)
# a law of the Province of Trento, in its own laws: "legge provinciale 12 agosto 1993, n. 20", "l.p. n. 20 del 1993"
_PLAW = r"(?:legge\s+provinciale|l\.\s?p\.)"
_PROV_ACT = re.compile(rf"(?:{cite.GEN})?{_ADJ}{_PLAW}\s*(?:{_FORMS})", re.I)
# an act of the State in the forms that Normattiva's texts seldom use: "legge 8/11/2000, n. 328", "L. 59/97", "legge n. 38 del 15 marzo 2010"
_STATE_ACT = re.compile(rf"{actref._PREP}{actref._ADJ}(?:{actref._KIND_RE})\s*,?\s*(?:{_FORMS})", re.I)
_BEFORE_TITLE = re.compile(rf"(?:{cite.GEN})?\s*{_ADJ}", re.I)
# "della medesima legge regionale", "della legge regionale stessa", "della legge regionale n. 16", "della citata legge regionale 11 agosto
# 2014": a law named before
_SAME = re.compile(rf"(?:{cite.GEN})?(?:{R._BACK}\s+{_LAW}(?:\s*(?:n\.|n°)\s*(?P<n1>\d+)|(?P<day>{R._ITS_DAY.pattern}))?|{_LAW}\s+{R._BACK}(?!\w)|{_LAW}\s*(?:n\.|n°)\s*(?P<n2>\d+))"
                   r"(?!\s*(?:\d|/|,?\s*del(?:l['\u2019])?\s*(?:anno\s+)?\d))", re.I)


def region_by_name(m) -> str | None:
    for i, r in enumerate(REGION_NAMES):
        if m.group(f"r{i}"):
            return r
    return None


def year4(y: str) -> str:
    return y if len(y) == 4 else ("20" + y if int(y) <= 30 else "19" + y)


def when_number(m) -> tuple:
    """The date, or the year, and the number that a match of one of the _FORMS gives."""
    if m["n2"]:
        return m["y2"], m["n2"]
    if m["n3"]:
        return year4(m["y3"]), m["n3"]
    d, month, y, n = (m[g] for g in (("d", "m", "y", "n") if m["n"] else ("d4", "m4", "y4", "n4")))
    return common.date_it(d, month, year4(y)) or year4(y), n


def regional_key(region: str, date, year, number) -> str | None:
    if date:
        k = REG["dn"].get((region, date, str(number)))
        if k:
            return k
        year = date[:4]
    ks = REG["yn"].get((region, str(year), str(number)), [])
    return ks[0] if len(ks) == 1 else None


# where all that the President decrees is in one series of numbers in a year, or all the regulations are: the year and the number are enough
_ONE_SERIES = ("friuli.venezia.giulia", "provincia.bolzano", "provincia.trento")


def regulation(m, own: str) -> tuple:
    """The regulation that a match of _REGUL_ACT names, and its words: (key or None, "regolamento.regionale.lazio:2002-09-06;1"). A
    decree of the President can be no regulation, and is one here only by its day, but for the Regions of one series."""
    decree = m.group("decree")
    region = own if decree else region_by_name(m) if m.group("reg") else "trentino.alto.adige" if own.startswith("provincia.") else own
    if m["n2"]:
        when, n = year4(m["y2"]), m["n2"]
    else:
        d, month, y, n = (m[g] for g in (("d", "m", "y", "n") if m["n"] else ("d4", "m4", "y4", "n4")))
        when = common.date_it(d, month, year4(y)) or year4(y)
    key = regulation_key(region, when, n, by_year=not decree or region in _ONE_SERIES)
    return key, f"{'decreto.presidente' if decree else 'regolamento.regionale'}.{region}:{when};{region_index.regulation_number(n)}"


def regulation_key(region: str, when: str, number: str, by_year: bool = True):
    """The regulation of a day and a number, or the one of the year with that number where it is alone (by_year); or None."""
    n = region_index.regulation_number(number)
    of_year = REG["ryn"].get((region, when[:4], n), ())
    return REG["rdn"].get((region, when, n)) or (of_year[0] if by_year and len(of_year) == 1 else None)


_SHORT = {}  # the pattern of the short titles, and the table it was made of


def short_title():
    """The pattern of the short titles by which the laws of Trento are cited: "legge provinciale sulla scuola". The year may follow, alone
    or in the date or the number ("legge urbanistica provinciale 4 marzo 2008, n. 1", "legge provinciale di contabilità 7/1979")."""
    table = REG.get("short") or {}
    if _SHORT.get("of") is not table:
        titles = "|".join(r"\s+".join(re.escape(x).replace("'", "['\u2019]") for x in title.split()) for title in sorted(table, key=len, reverse=True))
        _SHORT.update(of=table, rx=re.compile(rf"(?P<title>{titles or '(?!)'})(?![\w'\u2019])"
                                              rf"(?:\s+(?:del\s+)?(?:\d{{1,2}}[°º]?\s+(?:{_MONTHS})\s+|\d+/)?(?P<year>(?:19|20)\d\d)\b)?", re.I))
    return _SHORT["rx"]


def short_key(m) -> str | None:
    """The law that a short title names; another year than the law's own is of another law."""
    key = REG["short"][" ".join(m.group("title").replace("\u2019", "'").lower().split())]
    return key if m.group("year") in (None, key.split(":")[1][:4]) else None


def act_hook(t: str, w: int, ctx, ci: int):
    own = region_index.region_of(ctx.key)
    m = _REGUL_ACT.match(t, w)
    if m:
        key, info = regulation(m, own)
        return key or R.OUTSIDE, ("text", info), m.end()
    m = _REG_ACT.match(t, w)
    if m:
        # a Province's "legge regionale" is a law of the Region Trentino-Alto Adige, not one of its own
        region = region_by_name(m) if m.group("reg") else "trentino.alto.adige" if own.startswith("provincia.") else own
        when, n = when_number(m)
        key = regional_key(region, when, None, n)
        return (key or R.OUTSIDE), ("text", f"legge.regionale.{region}:{when};{n}"), m.end()
    m = _PROV_ACT.match(t, w)
    if m:
        when, n = when_number(m)
        # only a Province's own laws say which Province: Trento or Bolzano otherwise
        key = regional_key(own, when, None, n) if own.startswith("provincia.") else None
        return (key or R.OUTSIDE), ("text", f"legge.provinciale.{own}:{when};{n}"), m.end()
    m = _BARE_REGULATION.match(t, w)
    key = m and REG["rdn"].get((own, common.date_it(m["d"], m["m"], year4(m["y"])), region_index.regulation_number(m["n"])))
    if key:
        return key, ("text", key), m.end()
    m = _STATUTORY.match(t, w)
    if m:
        when, n = when_number(m)
        held = [k for k in REG["acts"] if k.startswith("legge.statutaria.") and k.split(":")[0].endswith("." + own) and k.split(":")[1].startswith(when) and k.endswith(";" + n)]
        return (held[0] if len(held) == 1 else R.OUTSIDE), ("text", f"legge.statutaria.{own}:{when};{n}"), m.end()
    m = short_title().match(t, _BEFORE_TITLE.match(t, w).end()) if own == "provincia.trento" else None
    if m and short_key(m):
        return short_key(m), ("text", short_key(m)), m.end()
    m = _SAME.match(t, w)
    if m:
        day = m["day"] and R.its_day(m["day"]) or ""
        return R.anaphora(ctx, ci, w, "legge regionale", m["n1"] or m["n2"], m.group(0), day), ("anaphora", m.group(0)), m.end()
    m = None if R._ACT.match(t, w) else _STATE_ACT.match(t, w)
    if m:
        kind = next(k for i, (_, k) in enumerate(actref.KINDS) if m[f"k{i}"])
        when, n = when_number(m)
        key = R.resolve_key(kind, when if "-" in when else None, int(when[:4]), int(n))
        return (key or R.OUTSIDE), ("text", f"{kind}:{when};{n}"), m.end()
    return None


_TOSC = re.compile(r"^/it/(?P<kind>[a-z.]+)/(?P<issuer>[a-z.]+)/(?P<date>\d{4}(?:-\d\d-\d\d)?)/(?P<n>\d+)(?:/[^#]*)?(?:#(?P<frag>.*))?$")
_TOSC2 = re.compile(r"^/it/(?P<region>[a-z.]+)/regione/(?P<kind>[a-z.]+):(?P<date>\d{4}-\d\d-\d\d)/(?P<n>\d+)(?:#(?P<frag>.*))?$")
_URN = re.compile(r"urn:nir:(?P<issuer>[a-z.]+):(?P<kind>[a-z.]+):(?P<date>\d{4}(?:-\d\d-\d\d)?);(?P<n>\d+)"
                  r"(?:@[\w\-]*)?(?:[~#](?P<frag>[\w\-]+))?")
# "urn:nir:legge:stato;1977-12-27;984#art15": kind and issuer the other way round (Demetra)
_URN2 = re.compile(r"urn:nir:(?P<kind>[a-z.]+):(?P<issuer>stato|regione\.[a-z.]+);(?P<date>\d{4}(?:-\d\d-\d\d)?);(?P<n>\d+)"
                   r"(?:[~#](?P<frag>[\w\-]+))?")
# the issuer of a state act other than "stato" in a URN, with its kind: the index's kind
_ISSUERS = {("presidente.repubblica", "decreto"): "decreto.del.presidente.della.repubblica",
            ("presidente.consiglio.ministri", "decreto"): "decreto.del.presidente.del.consiglio.dei.ministri"}
_ANC = re.compile(r"[&?]anc=(?P<frag>[\w\-]+)")
_ART_PARAM = re.compile(r"[&?](?:amp;)?art=(?P<frag>[\w\-]+)")  # Marche: "...;281&art=4-com5"
# Marche links its own laws by date and number: "leggi/trova.php?info=legge:1995-02-20;15&art=3-com2"
_MARCHE = re.compile(r"consiglio\.marche\.it/[\w/]*trova\.php\?info=(?P<kind>legge|regolamento|statuto)"
                     r":(?P<date>\d{4}(?:-\d\d-\d\d)?);(?P<n>\d+)")
# Lazio and Campania link a law by the site's own id, which each act's "source" carries; Puglia by
# year and number ("azione.asp?K=1998LV28#art5": l.r. 28/1998, art. 5; "RV" a regulation)
_LAZIO = re.compile(r"consiglio\.regione\.lazio\.it/(?:consiglio-regionale/)?\?vw=leggiregionalidettaglio"
                    r"&(?:amp;)?id=(?P<id>\d+)(?:&(?:amp;)?sv=(?P<sv>\w+))?(?:#(?P<frag>[\w\-]+))?")
_CAMPANIA = re.compile(r"regione\.campania\.it/normativa/item\.php\?pgCode=(?P<id>G19I23[18]R\d+)")
_PUGLIA = re.compile(r"bussolanormativa\.consiglio\.puglia\.it/public/leges/azione\.asp\?K=(?P<y>\d{4})(?P<k>[LR])[VS](?P<n>\d+)"
                     r"(?:#(?P<frag>[\w\-]+))?", re.I)
# Sardegna by number and year: ".../legge/12/2007/articolo/25%20bis"; the Statute (".../statuto/3/1948/...")
# is a constitutional law of the State
_SARDEGNA = re.compile(r"leggiregionali\.regione\.sardegna\.it/(?P<kind>legge|statuto)/(?P<n>\d+)/(?P<y>\d{4})"
                       r"(?:/articolo/(?P<art>\d+(?:(?:%20|\s|-)?[a-z]+)?))?", re.I)
# the acts of the State in the archive of Trento, by the name of their page
_ARCHIVE_STATE = ("legge", "legge.costituzionale", "decreto.legge", "decreto.legislativo", "regio.decreto",
                  "decreto.del.presidente.della.repubblica")
SITE_IDS = {}  # ("lazio", "123") or ("campania", "G19I231R456") -> key, from the acts' sources


# Trento: a law's page "codice-provinciale/Pages/legge.aspx?uid=13821", a link "doc_dispatcher.aspx?app=clex&at_id=13821"
# (the same id), or an archive page named by the act ("archivio/Pages/Legge provinciale 29 agosto 1988, n. 28_760.aspx")
_TRENTO_ID = re.compile(r"(?:consiglio\.provincia\.tn\.it/.*[?&]uid=|doc_dispatcher\.aspx\?app=clex&(?:amp;)?at_id=)(?P<id>\d+)")
_TRENTO_PAGE = re.compile(rf"codice-provinciale/archivio/Pages/(?P<kind>[^/]*?)\s+(?P<d>\d{{1,2}})\s+(?P<m>{_MONTHS})\s+"
                          rf"(?P<y>\d{{4}}),\s*n\.\s*(?P<n>[^_/]+?)_\d+\.aspx", re.I)


def site_id(url: str):
    m = _TRENTO_ID.search(url or "")
    if m:
        return ("provincia.trento", m.group("id"))
    m = _LAZIO.search(url or "")
    if m and (m.group("sv") or "vigente") == "vigente":
        return ("lazio", m.group("id"))
    m = _CAMPANIA.search(url or "")
    if m:
        return ("campania", m.group("id"))
    return None


# Bolzano: "/akn/it-bz/act/lp/pab/2017-08-07/12/!main#art_36__para_1__point_f", a provincial law, "reg" a regulation, and for the State
# "/akn/it/act/decreto_legislativo/stato/1992-12-30/502/ita@/!main#art_4". Normattiva's own form has no "ita@"
_BOLZANO = re.compile(r"^/akn/(?:it-bz|it-32|it(?=.*/ita@))/(?P<kind>[a-z]+/[\w\-]+)/(?P<issuer>[\w\-]+)/(?P<date>\d{4}(?:-\d\d-\d\d)?)/(?P<n>[^/#]+)"
                      r"/(?:ita@[^/]*/)?!main(?:#(?P<frag>.*))?$")
_BOLZANO_ISSUERS = {"pab": "regione.provincia.bolzano", "taa": "regione.trentino.alto.adige"}
_BOLZANO_FRAG = re.compile(r"art_(?P<art>\d+(?:-[a-z]+)?)(?:__para_(?P<comma>\d+(?:-[a-z]+)?))?(?=__|$)", re.I)


def bolzano_frag(f: str) -> str:
    """"art_9-quinquies__para_9-bis" -> "art_9quinquies-com9bis", the form tools/state/refs.py reads."""
    m = _BOLZANO_FRAG.match(f or "")
    return "" if not m else "art_" + m["art"].replace("-", "").lower() + (f"-com{m['comma'].replace('-', '').lower()}" if m["comma"] else "")


_COST = re.compile(r"urn:nir:(?:costituzione:stato|stato:costituzione)\b(?:[^#~]*[#~](?P<frag>[\w\-]+))?")
_FRAG = re.compile(r"^art(?:_|icolo)?(\d+)([a-z]*)(?:-com(?:ma)?(\d+)([a-z]*))?", re.I)


def frag_of(f: str) -> str:
    """"art7-com6" -> "art_7-com6", the form tools/state/refs.py reads; "" when unreadable."""
    m = _FRAG.match(f or "")
    if not m:
        return ""
    num, lat, c, clat = m.groups()
    return f"art_{num}{lat.lower()}" + (f"-com{c}{(clat or '').lower()}" if c else "")


def target_key(issuer: str, kind: str, date: str | None, year, n: str):
    if (issuer, kind) in _ISSUERS:
        issuer, kind = "stato", _ISSUERS[(issuer, kind)]
    # a link with a wrong day ("urn:nir:stato:legge:1970-05-21;281" for the law of 16 May) falls back on
    # the year and number, when one act has them
    if issuer == "stato":
        k = R.resolve_key(kind, date, year, n) or (date and R.resolve_key(kind, None, date[:4], n))
        return k or R.OUTSIDE, f"{kind}:{date or year};{n}"
    m = re.match(r"regione\.(.+)$", issuer)
    if m and kind in ("legge", "legge.provinciale"):
        region = m.group(1)
        k = regional_key(region, date, year, n) or (date and regional_key(region, None, date[:4], n))
        return k or R.OUTSIDE, f"legge.regionale.{region}:{date or year};{n}"
    if m and kind == "regolamento":
        return regulation_key(m.group(1), date or year, n) or R.OUTSIDE, f"regolamento.regionale.{m.group(1)}:{date or year};{n}"
    return R.OUTSIDE, f"{issuer}:{kind}:{date or year};{n}"


_OWN = re.compile(r"#(?P<frag>art[\w\-]+)$")  # "#art29-com2": an article of the act itself (Umbria); "#art_29__para_2" (Bolzano)


def href_hook(href: str):
    m = _OWN.match(href)
    if m:
        return R.SELF, bolzano_frag(m.group("frag")) or frag_of(m.group("frag")), "own article"
    m = _BOLZANO.match(href)
    if m:
        family, kind = m.group("kind").split("/")
        d, issuer = m.group("date"), _BOLZANO_ISSUERS.get(m.group("issuer"), m.group("issuer"))
        kind = {"lp": "legge", "reg": "regolamento"}.get(kind, kind.replace("_", ".")) if family == "act" else m.group("kind")
        key, info = target_key(issuer, kind, d if len(d) == 10 else None, d[:4], m.group("n"))
        return key, bolzano_frag(m.group("frag")), info
    p = _ART_PARAM.search(href)
    pfrag = ("art" + p.group("frag")) if p else ""
    m = _COST.search(href)
    if m:
        return R.COST(), frag_of(m.group("frag") or pfrag), href
    m = _MARCHE.search(href)
    if m:
        d = m.group("date")
        date, year = (d, d[:4]) if len(d) == 10 else (None, d)
        key, info = target_key("regione.marche", m.group("kind"), date, year, m.group("n"))
        return key, frag_of(pfrag), info
    m = _TOSC.match(href)
    if m:
        d = m.group("date")
        date, year = (d, d[:4]) if len(d) == 10 else (None, d)
        key, info = target_key(m.group("issuer"), m.group("kind"), date, year, m.group("n"))
        return key, frag_of(m.group("frag") or ""), info
    m = _TOSC2.match(href)
    if m:
        key, info = target_key("regione." + m.group("region"), m.group("kind"), m.group("date"), None, m.group("n"))
        return key, frag_of(m.group("frag") or ""), info
    m = _TRENTO_PAGE.search(href)
    if m:
        kind = ".".join(m.group("kind").lower().split())
        date = common.date_it(m.group("d"), m.group("m"), m.group("y"))
        issuer = "stato" if kind in _ARCHIVE_STATE else "regione.provincia.trento"
        if issuer != "stato" and kind.startswith("decreto.del.presidente.della."):
            kind = "regolamento"
        key, info = target_key(issuer, kind, date, m.group("y"), m.group("n").strip())
        return key, "", info
    sid = site_id(href)
    if sid:
        m = _LAZIO.search(href)
        key = SITE_IDS.get(sid)
        return key or R.OUTSIDE, frag_of((m.group("frag") if m else "") or ""), key or ":".join(sid)
    m = _PUGLIA.search(href)
    if m:
        kind = "regolamento" if m.group("k").upper() == "R" else "legge"
        key, info = target_key("regione.puglia", kind, None, m.group("y"), m.group("n"))
        return key, frag_of(m.group("frag") or ""), info
    m = _SARDEGNA.search(href)
    if m:
        if m.group("kind").lower() == "legge":
            key, info = target_key("regione.sardegna", "legge", None, m.group("y"), m.group("n"))
        else:  # the Statute, l.cost. 3/1948, or a constitutional law that changed it
            key, info = target_key("stato", "legge.costituzionale", None, m.group("y"), m.group("n"))
        art = re.sub(r"%20|\s|-", "", m.group("art") or "")
        return key, frag_of("art" + art if art else ""), info
    m = _URN.search(href) or _URN2.search(href)
    if m:
        a = _ANC.search(href)
        d = m.group("date")
        date, year = (d, d[:4]) if len(d) == 10 else (None, d)
        key, info = target_key(m.group("issuer"), m.group("kind"), date, year, m.group("n"))
        return key, frag_of((a.group("frag") if a else m.group("frag")) or pfrag), info
    if href.startswith("/akn/"):
        return None  # Normattiva's own form: the state reading
    return R.OUTSIDE, "", href


_ITEM_HEAD = re.compile(r"[ \t]*(?:[a-z]{1,2}|\d{1,2})\)\s*(?:l['\u2019]\s*)?")
# A table of a budget law gives a law by its number alone, at the head of the row: "17/2024, art. 24 – Disposizioni
# relative al compendio immobiliare" (l.r. Lazio 22/2026), "27/98 Art. 38 - Rifiuti solidi urbani", and under it, still of
# the same law, "Art. 39 - Discariche dimesse" (l.r. Lazio 9/2005)
_ROW = re.compile(r"[ \t]*(?P<n>\d{1,3})[ \t]?/[ \t]?(?P<y>(?:19|20)\d\d|\d\d)(?P<more>[ \t]?[-\u2013][ \t]?\d{1,3}/\d{2,4})?"
                  r"(?![\d/])[ \t]*[,:;.\u2013-]?[ \t]*")
_ROW_TITLE = re.compile(r"[ \t]*(?:l\.?[ \t]?r\.?|legg[ei][ \t]+reg(?:ional[ei]|\.))[ \t]*", re.I)  # the head of the column
_ROW_UNDER = re.compile(r"art(?:icol[oi]|t?\.)[ \t]*\d[^\n]{0,25}?[ \t][-\u2013][ \t]", re.I)


def row_act(t: str, pos: int, ctx, ci: int):
    """The law a row of a table names by its number, where the article at `pos` opens the row or follows that number. The
    law is regional if the column's title says so; if not, the article is another act's, and which is not known."""
    line = t.rfind("\n", 0, pos) + 1
    row = _ROW.fullmatch(t, line, pos)
    if row is None and (t[line:pos].strip() or not _ROW_UNDER.match(t, pos)):
        return None
    above = [x for before in (ctx.texts or [])[:ci] for x in before.split("\n")] + t[:line].split("\n")[:-1]
    while row is None and above:
        row = _ROW.match(above.pop())
    if row is None:
        return None
    if row.group("more") or not any(_ROW_TITLE.fullmatch(x) for x in above):
        return R.UNRES, ("act-before", "")
    number = f"{row.group('n')}/{row.group('y')}"
    key = regional_key(region_index.region_of(ctx.key), None, year4(row.group("y")), row.group("n"))
    return (key or R.OUTSIDE), ("lead-in", number)


def lead_in(t: str, pos: int, tags: list, ctx, ci: int):
    """The state reading of a list under a lead-in ("le seguenti disposizioni della l.r. 51/2014:
    a) articolo 8, comma 8;"), and the same with numbered items ("1) articolo 8, comma 8;"), which
    the regional texts use; and the law a row of a table names by its number."""
    r = STATE_LEAD_IN(t, pos, tags, ctx, ci) or row_act(t, pos, ctx, ci)
    if r is not None:
        return r
    line = t.rfind("\n", 0, pos) + 1
    if not _ITEM_HEAD.fullmatch(t, line, pos):
        return None
    first = None
    for fm in re.finditer(r"(?:^|\n)[ \t]*1\)\s", t[:pos]):
        first = fm.start()
    if first is None:
        return None
    colon = t.rfind(":", 0, first + 1)
    if colon < 0 or t[colon + 1:first + 1].strip():
        return None
    return R.list_act(t, colon, tags, ctx, ci)


def gap_of(a, d):
    """The note on the repeal of an article that the source of an act leaves out for it, by the numbers that are missing; or None."""
    return next((note for lo, hi, note in a.gone if lo < d[0] and (hi is None or d[0] < hi)), None)


def other_has(ctx, ref: dict) -> bool:
    """The state rule (a bare number that fails may mean another act the article names, if that
    act has the article live), widened: any act the article names that has the article, in force
    or not, or a repealed act whose articles the source no longer gives. In "Al comma 2
    dell'articolo 6 della l.r. 38/2001 ... La modifica dell'articolo 6, comma 2, si applica ..."
    the second article 6 is the repealed law's, not the citing law's. The articles that a page of
    Trento leaves out do not count: "dei soggetti di cui all'articolo 2" (l.p. 23/1990, art. 39) is
    of the law's own, repealed too, and not of l.p. 10/2001, whose articles 2 to 14 are gone."""
    if STATE_OTHER_HAS(ctx, ref):
        return True
    d, c = ref["d"], ref.get("comma")
    if d is None:
        return False
    for k in R.acts_named(ctx, ref):
        a = R.IX["acts"].get(k)
        if not a:
            continue
        if a.status != "live" and not any(p[1] for p in a.parts) or region_index.only_ended(a):
            return True
        for p in a.parts if gap_of(a, d) is None else a.parts[1:]:
            hit = p[1].get(d)
            if hit and (c is None or c in hit[1] or not hit[1]):
                return True
    return False


STATE_LEAD_IN = R.lead_in
STATE_OTHER_HAS = R.other_has


# "legge regionale 3 maggio 2007, n. 27 (Misure di razionalizzazione delle spese per il personale.
# Modifiche alla legge regionale 5 agosto 2003, n. 44)": the regional sources cite an act with its
# title in brackets, and a title names the acts it amended. Such a mention is the title's, not a
# reference of the citing law. The bracket opens right after an act's number and starts like a title
# (a capital, not "art." or an act, which tools/cite.py reads as a source note).
_TITLE_OPEN = re.compile(r"(?:\bn\.?\s*\d+(?:\s*/\s*(?:\d{2,4}|R))?|\b\d{4})\s*,?\s*$")
_TITLE_HEAD = re.compile(r"\s*[«“\"]?[A-ZÀ-Ý][a-zà-ÿ]"
                         # a title in lower case (Liguria): "decreto ministeriale 4 agosto 1988 n. 375 (norme di
                         # esecuzione della legge 11 giugno 1971 n. 426, sulla disciplina del commercio)"
                         r"|\s*[«“\"]?(?:norme|nuove\s+norme|disposizioni|disciplina|modifiche|testo\s+unico|istituzione|"
                         r"interventi|misure|riordino|ordinamento|organizzazione|regolamento|attuazione|approvazione|"
                         r"provvedimenti|tutela|riforma|codice|legge\s+(?:finanziaria|quadro|di\s+stabilit)|bilancio|"
                         r"assestamento|rendiconto|ratifica|delega|recepimento|semplificazione|promozione|valorizzazione)\b")
_STATE_HISTORICAL = R.historical


def in_title(t: str, at: int) -> bool:
    i = t.rfind("(", 0, at)
    if i < 0 or ")" in t[i:at] or "\n" in t[i:at]:
        return False
    return bool(_TITLE_OPEN.search(t, max(0, i - 30), i) and _TITLE_HEAD.match(t, i + 1)
                and not cite._NOTE_HEAD.match(t, i + 1))


# "come modificata da ultimo dalla legge regionale 2 aprile 2002, n. 13", "come modificato, per ultimo,
# dalla presente legge": who amended, as refs._AMENDER, with "da ultimo" between
_AMENDER_LAST = re.compile(r"(?:modificat|introdott|inserit|sostituit|aggiunt|integrat)[oaie]\s*,?\s*"
                           r"(?:da|per|in)\s+ultimo\s*,?\s*(?:da\w*['\u2019]?|con)\s*(?:il|la|l['\u2019]|i|gli|le|lo)?\s*$", re.I)


# "il regolamento regionale 29 maggio 1998, n. 16 (Norme di attuazione ... (Tutela della salute ...) della legge ..., n. 21),
# ancorché abrogato dall'articolo 29 ...": the title in brackets, however long, stands between the act and what is said of it
_THOUGH_GONE = re.compile(r"\s*\((?:[^()]|\([^()]*\))*\)\s*,?\s*(?:ancorch|bench)\S+\s+abrogat[oaie]\b", re.I)
_GONE_LEAD = re.compile(r"\b(?:soppress|abolit|abrogat|cessat)[oaie]\b", re.I)


# --- the amending formulas the regional texts add to the state ones ---
# a piece of a law's text: what an amendment adds, replaces or takes away, and where it does so. "Si aggiungono i seguenti parametri
# della tabella A", "va inserita la seguente annotazione" and "le domande vengono inserite in graduatoria" amend nothing
_PIECE = (r"(?:(?:parol[ae]|comm[ai]|articol[oi]|letter[ae]|numer[oi]|punt[oi]|period[oi]|capovers[oi]|aline[ae]|fras[ei]|espression[ei]"
          r"|dizion[ei]|dicitur[ae]|locuzion[ei]|incis[oi]|trattin[oi]|lineett[ae]|paragraf[oi]|disposizion[ei]|definizion[ei]|test[oi])\b"
          r"|(?:artt?|lett)\.)")
# each number is read whole: a long run of them must not be tried in every way it can be cut
_NTH = r"(?:(?:altr|nuov|stess|ulterior|ultim|prim|second|terz|quart|quint|due|tre)\w*\s+(?:e\s+)?|\d+(?!\d)\s*(?:[°ºª]\s*)?)*"
_MARK = "\"«“‘'\u2019<"  # what opens a quotation
_FOLLOWING = rf"(?:il|la|i|le)\s+seguent[ei]\b(?=\s*(?:[:;,{_MARK}]|$)|\s+{_NTH}{_PIECE})"
_A_PIECE = rf"(?:(?:il|la|i|le|gli|lo|una?)\s+|(?:l|un)['\u2019]\s*){_NTH}(?:{_PIECE}|(?:allegat[oi]|tabell[ae]|elenc(?:o|hi)|cifr[ae]|dat[ae])\b)"
# the words of one sentence: the dot of "art. 38 della L.R. 9 gennaio 1995, n. 2" does not end it, a dot before a capital does
_WORDS = r"(?:[^.;:]|\.(?!\s+(?-i:[A-ZÈ])))"
# words of a law in quotation marks: "le parole: «di trasferimento»", "la parola "Assemblea"", "l'espressione “...”"
_QUOTED = rf"(?:le\s+(?:seguenti\s+)?parole|la\s+parola|l['\u2019]\s*espressione)\s*(?:\.\.\.|:)?\s*[{_MARK}]"
_IS = r"\b(?:e['\u2019]|è|\u00e9|sono|viene|vengono)\s+"
_COME = r"\b(?:viene|vengono)\s+(?:(?:integralmente|interamente|rispettivamente)\s+)?"
# "vengono aggiunti, dopo il terzo comma, i seguenti ..."
_WHERE = rf"(?:,{_WORDS}{{0,80}}?,\s*)?"
_BY = (rf"(?:(?:da(?:l|lla|i|lle|gli)?|con(?:\s+(?:il|la|i|le|gli))?)\s+|(?:dall|con\s+l)['\u2019]\s*)"
       rf"(?:seguent[ei]\b|present[ei]\b|anness[oaie]\b|{_NTH}(?:{_PIECE}|(?:allegat[oi]|tabell[ae]|cifr[ae]|dat[ae]|legg[ei])\b)"
       rf"|(?:[^\s.;:]+\s+){{0,3}}[{_MARK}])")
# where an amendment works, at the head of a sentence: "Nell'allegato A della legge ...", "Al terzo comma dellart. 24", "Dopo l'art. 6"
_PLACE = (r"(?:^|[.;:\[\]]\s|\d\)\s)\W{0,10}(?:(?:al(?:lo|la|le)?|agli|ai|nel(?:lo|la|le)?|negli|nei|dopo\s+(?:il|i|la|le|gli))\s+"
          rf"|(?:all|nell)['\u2019]?\s*){_NTH}(?:art(?:icol[oi]\b|t?\.)|(?:punto|n\.)\s*\d"
          r"|(?:comm[ai]|letter[ae]|rigo|allegat[oi]|tabell[ae]|legg[ei]|regolamento)\b)")
# a provision named as the subject: a bare article, since a preposition would be one word with it ("dell'articolo", "dalla legge");
# or what a law grants, which ends with it
_ORDINAL = r"(?:(?:altr|corrispondent|precedent|relativ|seguent|prim|second|terz|quart|quint|ultim)[oaei]\s*(?:,\s*|e\s+)?)*"
_PROVISION = (r"(?<!\bcon\s)\b(?:l['\u2019]\s*art(?:icolo\b|\.)|gli\s+art(?:icoli\b|t?\.)|la\s+l\.\s?r\."
              rf"|(?:il|i|la|le)\s+{_ORDINAL}(?:regio\s+)?(?:legg[ei]|comm[ai]|regolament[oi]|decret[oi]|disposizion[ei]|norm[ae]|disciplin[ae]"
              r"|titolo\s+[IVX]+|disposto\s+di\s+cui|esenzioni)\b)")
_NO_MORE = r"pi(?:ù|u['\u2019]?)"
_ENDS = (r"(?:\bcessa(?:no)?\s+(?:di\s+(?:avere\s+(?:effetto|efficacia|applicazione)|trovare\s+applicazione|produrre\s+effett[oi]|applicarsi"
         r"|essere\s+applicat[aeio])|la\s+(?:sua|loro|propria)\s+efficacia)\b"
         rf"|\bnon\s+(?:si\s+applica(?:no)?\s+{_NO_MORE}|(?:è|sono)\s+{_NO_MORE}\s+applicabil[ei]|trova(?:no)?\s+{_NO_MORE}\s+applicazione))")
# and what may stand between: ", per quanto attiene gli esercizi alberghieri: a) gli articoli", "nel territorio provinciale le norme"
_MEANWHILE = (rf"(?:\s*,{_WORDS}{{0,160}}?(?=[,:])|\s+(?:nel|nella|in|sul)\s{_WORDS}{{0,160}}?)?"
              r"(?:,|\s*:\s*\w\))?\s+(?:tutt[ei]\s+)?")
_THIS = r"\bpresent[ei]\s+(?:legge|regolamento|testo\s+unico|articol[oi]|norm[ae]|disposizion[ei])\b"
_REG_NOVELLA = re.compile("|".join([
    # "La tabella A/1 allegata alla legge regionale 17 maggio 1980, n. 45, viene sostituita dalla seguente", "vengono aggiunte le
    # parole", "All'ultimo comma dell'art. 5 viene aggiunto: <<"; not "il presidente viene sostituito dal vicepresidente"
    r"\b(?:viene|vengono)\s+(?:rispettivamente\s+)?soppress[aeio]\b",
    rf"{_COME}sostituit[aeio]\s+(?:o\s+aggiunt[aeio]\s+|integralmente\s+)?"
    rf"(?:{_BY}|(?:(?:da|con)\s+)?{_A_PIECE}|(?:da|con)\s*:|come\s+segue\b|secondo\s+l[ae]\s+seguent[ei]\b)",
    rf"{_COME}(?:aggiunt|inserit)[aeio]\s*(?::|{_WHERE}(?:{_FOLLOWING}|{_A_PIECE}|quanto\s+segue\b|[\"«“<]))",
    # the place, and then what is put there: "Nell'allegato A della legge ... viene aggiunto ... il seguente ufficio"
    rf"{_PLACE}{_WORDS}{{0,400}}?{_COME}(?:sostituit|aggiunt|inserit)[aeio]\b",
    # the place and the words of the law in quotation marks, whatever is done with them: "sono stralciate", "deve intendersi", "sono sostuite"
    rf"{_PLACE}{_WORDS}{{0,240}}?\b{_QUOTED}", rf"\bdopo\s+{_QUOTED}[^;]{{0,200}}?{_COME}(?:aggiunt|inserit)[aeio]\b",
    r"\b(?:viene|vengono)\s+modificat[aeio]\s+(?:ed?\s+integrat[aeio]\s+)?dalla\s+presente\s+legge\b",
    # "l'art. 2 della legge regionale n. 42 ... è integrato con l'aggiunta del seguente comma", "è stato sostituito con il seguente";
    # not "è integrata con i seguenti dati"
    rf"{_IS}(?:cos[iì]\s+)?integrat[aeio]\s+(?:con\s+l['\u2019]\s*(?:aggiunta|istituzione)|da[il]?\s+seguent|come\s+segue|nei\s+seguenti\s+termini)",
    rf"{_IS}(?:stat[aeio]\s+)?(?:sostituit|modificat|integrat)[aeio]\s+con\s+(?:il|la|i|le)\s+seguent[ei]\b"
    r"(?!\s+(?:informazion|component|dat[io]\b))",
    # "è introdotto il seguente", "sono introdotti, dopo il secondo comma, i seguenti"; "Nella legge regionale 9 marzo 1988, n. 9, sono
    # introdotte le seguenti modifiche", not the changes of a budget; "è premesso il seguente comma"
    rf"{_IS}(?:introdott[aeio]\s*{_WHERE}(?!le\s+seguenti\s+disposizioni\b)|premess[aeio]\s+){_FOLLOWING}",
    rf"{_PLACE}{_WORDS}{{0,300}}?\b(?:introdott|apportat)[ae]\s+l[ae]\s+seguent[ei]\s+"
    r"(?:modific|integrazion|variazion)",
    # "sono eliminate le parole da ... a ...", "è eliminata la frase", "vengono eliminate le abrogazioni dei commi 5 e 6"
    rf"{_IS}eliminat[aeio]\s+(?:{_FOLLOWING}|(?:il|la|i|le)\s+(?:{_PIECE}|(?:riferiment[oi]|abrogazion[ei])\b)"
    rf"|l['\u2019]\s*(?:{_PIECE}|abrogazione\b))",
    # Bolzano changes the annex with its offices in words of its own: "Nell'allegato 1 del decreto ... il Dipartimento ... assume la seguente
    # denominazione", "nel Dipartimento ... è incorporata la Ripartizione 10", "è rettificata la versione italiana"; "All'art. 35 del
    # Regolamento ..., il comma 3 è eliminato" (Puglia); "L'allegato A dell'articolo 1 ... è integrato con il programma"
    rf"{_PLACE}{_WORDS}{{0,400}}?(?:\bassum(?:e|ono)\s+la\s+(?:seguente\s+)?denominazione\b|{_IS}(?:incorporat|eliminat)[aeio]\b)",
    rf"{_IS}rettificata\s+la\s+(?:versione|denominazione)\b",
    rf"(?:^|\.\s)\W{{0,10}}l['\u2019]\s*allegato\b{_WORDS}{{0,200}}?{_IS}integrato\s+con\b",
    # "sono, rispettivamente sostituiti"
    r"\b(?:e['\u2019]|è|sono)\s*,\s*rispettivamente\s*,?\s*sostituit[aeio]\b",
    # "è così sostituito:" (Puglia also drops the accent: "e così sostituito:"), "è ulteriormente così modificato", "e' cosi' integrato",
    # "sono così aggiornati e modificati", "sarà così sostituita"
    rf"(?:{_IS}|\b(?:va|vanno|risulta|risultano|sar(?:à|a['\u2019]|anno))\s+)(?:(?:ulteriormente|rispettivamente)\s+)?cos[iìí]['\u2019]?\s+"
    r"(?:(?:interamente|ulteriormente|come\s+di\s+seguito|aggiornat[aeio]\s+e)\s+)?(?:sostituit|modificat|integrat|riformulat)[aeio]\b",
    r"\be\s+cos[iì]['\u2019]?\s+(?:sostituit|modificat|integrat)[aeio]\s*:",
    r"\bsono\s+(?:conseguentemente|stat[ei])\s+modificat[ei]\s*:",
    # "L art. 14 della legge regionale 20 gennaio 1975, n. 6 e sostituito dal seguente:", "e aggiunto il seguente comma", "e aggiunto:"
    r"\be\s+(?:sostituit[aeio]|(?:modificat|integrat)[oa])\s+da(?:l|lla|i|lle)\s+seguent[ei]\b",
    r",\s*sostituit[aeio]\s+da(?:l|lla|i|lle)\s+seguent[ei]\s*:",
    # "L'appendice E ... è stata aggiornata ... ed integralmente sostituita: essa cambia denominazione in ..."
    r"\bed\s+integralmente\s+sostituit[aeio]\s*:",
    rf"\be\s+(?:aggiunt|inserit)[oa]\s*(?::|(?:,{_WORDS}{{0,80}}?,\s*)?\b(?:il|la)\s+seguente\b)",
    # the accent the wrong way round (Piemonte, Veneto): "Dopo l'articolo 34 della l.r. 9/2004, é inserito il seguente"
    r"\b\u00e9\s+(?:inserit|sostituit|aggiunt|soppress|modificat|integrat)[aeio]\b",
    # the imperative of Calabria and Emilia-Romagna: "dopo le parole «...» aggiungere le parole", "eliminare le parole ... e
    # sostituirle con", "sostituire il comma 8 con il seguente"; not "sono tenuti ad inserire la seguente clausola"
    r"(?<!\bper\s)(?<!\bad\s)(?<!\bdi\s)\b(?:(?:eliminare|sopprimere|aggiungere|inserire|sostituire)"
    r"(?:\s*:|\s+(?:(?:il|la|i|le)\s+seguent[ei]|le\s+parole|la\s+parola|la\s+frase|il\s+periodo)\b|\s+(?:dopo\s+)?[\"«“<])"
    r"|sostituire\s+(?:il\s+|la\s+|i\s+|le\s+|l['\u2019]\s*)(?:[^\s.;:]+\s+){1,8}?con(?:\s*:|\s+(?:il|la|i|le)\s+seguent[ei]\b)"
    rf"|aggiungere\s+{_WORDS}{{0,80}}?:\s*[\"«“<])",
    # "dopo la parola ... vanno aggiunte le seguenti parole", "si aggiunge la parola", "si aggiunge: "12) fiume Sarno""
    rf"\b(?:va|vanno)\s+(?:aggiunt|inserit|sostituit)[aeio]\s+(?:{_FOLLOWING}|(?:le\s+parole|la\s+parola)\b)",
    rf"\bsi\s+(?:aggiung|sostituisc)(?:e|ono)\s*(?::\s*[\"«“<]|{_WHERE}{_FOLLOWING}|(?:le\s+parole|la\s+parola|il\s+comma\s+seguente)\b"
    r"|(?:[^\s.;:]+\s+){1,8}?con\s+(?:il|la|i|le)\s+seguent[ei]\b)",
    # "sostituisce l'allegato "B" alla legge regionale 17 agosto 1984, n. 41"; "L'art. 10 della presente legge sostituisce il decreto ...",
    # "le disposizioni della presente legge: a) sostituiscono le seguenti norme statali"
    rf"\bsostituisc(?:e|ono)\s+(?:l['\u2019]\s*allegato|la\s+tabella|gli\s+allegati|le\s+tabelle)\s+{_WORDS}{{0,80}}?\ball[ae]\s+legg[ei]\b",
    rf"{_THIS}\s*(?::\s*\w\)\s*)?(?:\w+\s+e\s+)?sostituisc(?:e|ono)\s*(?:,{_WORDS}{{0,60}}?,\s*)?{_PROVISION}",
    rf"\bsostituisce\s+inoltre\s+{_PROVISION}",
    # "La presente legge modifica e integra gli articoli 10 e 11", "Il presente articolo parzialmente modifica gli artt. 1 e 2"; not "dalla
    # presente legge, che modifica ...". "Le nuove strutture ... modificano ed integrano l'allegato A, della legge ..."
    rf"{_THIS}\s+(?:\w+mente\s+)?modifica(?:no)?\s+(?:ed?\s+integra(?:no)?\s+)?{_PROVISION}",
    r"\bmodificano\s+ed\s+integrano\s+l['\u2019]\s*allegato\b",
    # "La presente legge abroga: a) ...", "Con la presente legge si abrogano ...", "stabiliscono la data di abrogazione delle seguenti ..."
    rf"{_THIS}\s+(?:si\s+|sostituisce\s+ed?\s+)?abroga(?:no)?\b",
    r"\bdata\s+di\s+abrogazione\s+delle\s+seguenti\s+disposizioni\b",
    # misprints: "n. 41sono aggiunte le seguenti parole", "n.3 aggiunta la seguente frase", "è sostituto dal seguente"
    r"\d(?:sono\s+aggiunt[aeio]\b|\s+aggiunt[aeio]\s+(?:il|la|i|le)\s+seguent[ei]\b)",
    r"\b(?:(?:e['\u2019]|è|sono)\s+sostitut[aeio]|sono\s+sostituire)\s+da(?:l|lla|i|lle)\s+seguent",
    # "sono in fine aggiunte", "sono infine aggiunte", "è nel solo testo tedesco sostituita"
    rf"{_IS}(?:in\s?fine|nel\s+(?:solo\s+)?testo\s+(?:tedesco|italiano)),?\s+(?:sostituit|aggiunt|inserit|soppress|modificat)[aeio]\b",
    # a comma that ends another's effect: "cessano di applicarsi le disposizioni di cui alla legge ...", "cessa di essere applicata la legge
    # ...", "il comma 5 dell'articolo 28 bis della l.r. 33/2013 ... cessa di avere effetto", "L'art. 38 della L.R. 9 gennaio 1995, n.2, cessa
    # la sua efficacia", "non si applicano più in Piemonte le disposizioni di cui al R.D. ..."; not "La convenzione stipulata ai sensi
    # dell'articolo 5 ... cessa la propria efficacia", "non si applicano più le trattenute di cui agli articoli 2 e 8"
    rf"\bcessa(?:no)?(?:\s*,{_WORDS}{{0,80}}?,)?\s+(?:l['\u2019]\s*applicazione|gli\s+effetti)\s+del(?:l['\u2019]\s*|(?:la|le)?\s+)"
    r"(?:legg[ei]|norm[ae]|disposizion[ei]|articolo|comma)\b",
    rf"{_PROVISION}{_WORDS}{{0,240}}?{_ENDS}", rf"{_ENDS}{_MEANWHILE}{_PROVISION}",
    # "a decorrere dalla data di entrata in vigore della presente legge non si applicano nel territorio regionale le disposizioni della l. ...";
    # not "Nel primo triennio dall'entrata in vigore ...", "Agli appostamenti fissi già costituiti alla data di entrata in vigore ..."
    r"(?:\ba\s+decorrere\s+|(?:^|\.\s)\W{0,10})dal(?:la\s+data\s+di\s+|l['\u2019]\s*)entrata\s+in\s+vigore\s+della\s+presente\s+legge"
    rf"\s+non\s+si\s+applica(?:no)?\s+(?:nel\s+territorio\s+regionale\s+)?{_PROVISION}",
    # an authentic interpretation speaks of the law as it stood: "si interpreta nel senso di applicazione
    # dell'articolo 125 ... del d.lgs. 163/2006 ... e dell'articolo 36 ... del d.lgs. 50/2016"
    r"\bsi\s+interpreta(?:no)?\s+nel\s+senso\b"]), re.I)
# "Si applica l'articolo 33 del decreto legislativo 163/2006 ... È conseguentemente abrogato l'articolo 2 della legge ...": a rule, and a
# sentence that repeals
_REPEALS_TOO = re.compile(rf"{_IS}(?:altres[iì]|conseguentemente|espressamente|inoltre|pertanto)\s+abrogat[aeio]\b", re.I)
# "Modifica dell'art. 4 della legge regionale 1° agosto 1973, n. 17 ... .": the source leaves out what the article does (Sardegna, Lazio)
# or gives the heading as the first comma (Sicilia); "Integrazione legge regionale 49/77"; not "Proroga dei termini ... di cui
# all'articolo 10", "Variazioni al bilancio"
_CHANGE = r"(?:modific(?:a|he|azion[ei])|integrazion[ei]|sostituzion[ei]|abrogazion[ei])"
_HEADING = re.compile(rf"\W*(?:ulteriori\s+)?{_CHANGE}(?:\s+ed?\s+{_CHANGE})?\s+"
                      rf"(?:(?:(?:a|di|al(?:la|le)?|ai|agli|del(?:la)?|degli)\s+|(?:all|dell)['\u2019]\s*){_NTH})?"
                      r"(?:art(?:icol[oi]\b|t?\.)|(?:comm[ai]|legg[ei]|decret[oi]|regolament[oi])\b|l\.\s?r\.)", re.I)
# the dots of "D.P. Reg. 20 agosto 1960" and "D. Lgs. 3 aprile 2006" end no sentence; that of "tabella A. È abrogato" does
_SENTENCE = re.compile(r"\S(?:[^.]|(?<=\b[A-Z])\.(?=\s+[A-Z][a-z]{0,3}\.)|\.(?!\s+[A-ZÈ]))*\.?")


def amending_spans(t: str) -> list:
    """Where a comma amends, repeals or ends another act: all of it, or the one sentence that repeals after a rule, or the
    heading of an amending article."""
    if _REG_NOVELLA.search(t):
        return [(0, len(t))]
    return [m.span() for i, m in enumerate(_SENTENCE.finditer(t)) if _REPEALS_TOO.search(m[0]) or i == 0 and _HEADING.match(m[0])]


# "Sono o restano abrogate le disposizioni provinciali indicate nell'allegato A della presente legge",
# "Nell'ordinamento della Provincia ... non trovano più applicazione ... le leggi regionali indicate
# nell'allegato B" (Trento 1998/15 and the regulations of 2008, 2013 and 2023 that repeal on purpose
# what was already gone), "sono soppressi gli organi collegiali elencati nell'allegata tabella B" (Trento
# 1995/1): the annex is the list of what the act repeals or suppresses, row by row, not citing text
_ANNEX_NAME = r"(?:[A-Z](?:/\d+)?|\d{1,2})\b"
_LIST_ANNEX = re.compile(r"(?<!\bnon\s)(?<!\bnon\sespressamente\s)(?<!\bquell[ei]\s)"  # "ad eccezione di quelle indicate nell'allegato A"
                         r"\b(?:indicat|elencat|riportat|contenut|individuat|inclus)[oaie]\s+"
                         r"(?:nell['’]\s*|ne(?:gli|i|lla)\s+)(?:allegat[ae]\s+)?(?:"
                         # the only annex of the act: "nell'allegato elenco", "nell'allegato alla presente deliberazione"
                         r"allegato\s+(?:elenco|alla\s+presente|a\s+questa)\b"
                         rf"|(allegat|tabell)[oaie]\s+({_ANNEX_NAME}(?:\s*(?:,|e)\s*{_ANNEX_NAME})*)"
                         rf"(?!/|\s*(?:,|e)\s*{_ANNEX_NAME})"  # all the names
                         # not another act's: "nell'allegato B della legge regionale 5/2000", "nella tabella H' allegata alla legge ..."
                         r"(?!['’)\s]*(?:allegat[oaie]\s+)?"
                         r"(?:(?:del|della|dello|al|alla)\s+(?!presente|questo|questa)|(?:dell|all)['’]\s*)\w))", re.I)
# "le disposizioni abrogate da questa legge" say nothing of an annex
_LIST_VERB = re.compile(r"(?<!\bnon\s)\b(?:sono|restano|rimangono)\s+(?:\w+\s+)?(?:abrogat|soppress)[oaie]\b"
                        r"|\bnon\s+(?:trova(?:no)?|ha(?:nno)?)\s+pi[uù]\s+applicazion|\bnon\s+pi[uù]\s+applicat[oaie]\b"
                        r"|\bcessa(?:no)?\s+di\s+(?:avere\s+efficacia|applicarsi)\b", re.I)
_LISTED_ANNEXES = {}


def listed_annexes(act: dict) -> set:
    """The names of the annexes the act's articles say it repeals or suppresses ("allegato a", "tabella b"; "allegato" where
    the words give no letter), lowercased."""
    key = act["key"]
    if key not in _LISTED_ANNEXES:
        out = set()
        for p in act.get("parts", []):
            if re.match(r"\s*allegat", p.get("name") or "", re.I):
                continue
            for a in p.get("articles", []):
                for c in a.get("c", []):
                    t = c.get("t") or ""
                    if not _LIST_ANNEX.search(t):
                        continue
                    for i, j in cite.quoted_spans(t):  # "le parole: “nei casi indicati nell’Allegato A” sono soppresse"
                        t = t[:i] + " " * (j - i) + t[j:]
                    for s in re.split(r"(?<=\.)\s+", t):
                        # a verb before the colon holds for each letter: "Sono abrogate: a) ...; b) ..."
                        lead, colon, _ = s.partition(":")
                        every = colon and _LIST_VERB.search(lead.rpartition(";")[2])
                        for item in [s] if every else re.split(r"(?<=;)\s+", s):
                            if not _LIST_VERB.search(item):
                                continue
                            for m in _LIST_ANNEX.finditer(item):
                                if not m[1]:
                                    out.add("allegato")
                                    continue
                                kind = "allegato " if m[1].lower() == "allegat" else "tabella "
                                out.update(kind + g.lower() for g in re.split(r"\s*(?:,|\be\b)\s*", m[2]) if g)
        _LISTED_ANNEXES.clear()  # one act at a time
        _LISTED_ANNEXES[key] = out
    return _LISTED_ANNEXES[key]


def in_listed_annex(ctx) -> bool:
    names = listed_annexes(ctx.act)
    if not names:
        return False
    annexes = [(p, a) for p in ctx.act.get("parts", []) if re.match(r"\s*(?:allegat|tabell)", p.get("name") or "", re.I)
               for a in p.get("articles", [])]
    for p, a in annexes:
        if a is ctx.art:
            name = p["name"].strip()
            if name == "Allegati":  # Marche prints them in one part, each under its own heading
                name = ctx.art["c"][0]["t"]
            name = re.sub(r"\s+", " ", name.strip().lower())
            return ("allegato" in names and len(annexes) == 1
                    or any(name == n or name.startswith((n + " ", n + ".")) for n in names - {"allegato"}))
    return False


# The regional wordings of a redirect clause that tools/cite.py does not read: "I riferimenti ... alla
# legge 27 dicembre 1977, n. 968 devono ritenersi sostituiti con il riferimento ..." (Trento), "i
# riferimenti ... s'intendono sostituiti con il riferimento ...", "si intendono riferimenti alla l.
# 234/2012" (Toscana), "si intendono, in applicazione dell'articolo 67 del d.lgs. 118/2011, riferiti
# al comma 4" (Liguria). The old references between the subject and these words are named on purpose.
_REG_REDIRECT = re.compile(
    r"\b(?:dev(?:e|ono)|debbono)\s+(?:ritenersi|intendersi|considerarsi)\s+(?:sostituit|riferit|effettuat|fatt)[oaie]\b"
    r"|(?:\bsi\s+|\bs['\u2019]\s*)intend(?:e|ono)\s+(?:sostituit[oaie]|riferiment[oi])\b"
    r"|(?:\bsi\s+|\bs['\u2019]\s*)intend(?:e|ono)\s*,(?:(?!\.\s+[A-Z\u00c8])[^;]){0,160}?,\s*(?:riferit|fatt|effettuat)[oaie]\b", re.I)


def redirect_spans(t: str) -> list:
    """The old references a redirect clause names, in the state wordings (cite.redirect_spans) and
    the regional ones: from the clause's subject ("i riferimenti") to its redirect words."""
    out = list(cite.redirect_spans(t))
    for m in _REG_REDIRECT.finditer(t):
        start = max((e.end() for e in cite._CLAUSE_END.finditer(t, 0, m.start())), default=0)
        subject = cite._REDIRECTED.search(t, start, m.start())
        if subject and (subject.start(), m.start()) not in out:
            out.append((subject.start(), m.start()))
    return out


def historical(ref: dict, t: str, spans: dict, ctx):
    if "regional amending comma" not in spans:
        spans["repeal list annex"] = [(0, len(t))] if in_listed_annex(ctx) else []
        spans["regional amending comma"] = amending_spans(t)
        spans["regional redirect clause"] = [ab for ab in redirect_spans(t) if ab not in cite.redirect_spans(t)]
    why = _STATE_HISTORICAL(ref, t, spans, ctx)
    if why is None and in_title(t, ref["item"][0]):
        return "title of another act"
    s0 = min(ref["item"][0], ref["span"][0])
    if why is None and _AMENDER_LAST.search(t, max(0, s0 - 60), s0):
        return "amending article"
    if why is None and _THOUGH_GONE.match(t, ref["span"][1]):
        return "said to be repealed or old"
    colon = t.rfind(":", 0, s0)
    if why is None and colon >= 0 and _GONE_LEAD.search(t, R.sentence_start(t, colon), colon):
        # "Le Aziende UUSSLL continuano a svolgere le funzioni dei seguenti organi già soppressi: ...
        # c) la commissione di cui all'art. 8 della l. 475/1968": each item names what is gone, on purpose
        return "said to be repealed or old"
    return why


# "Alla <ref href="...#art21octies-com2bis-let3bis">lettera c bis) del comma 2 dell'articolo 21 octies</ref>":
# the regional links name a comma too, and now and then the wrong one. When the words of the link, or the
# few just before it ("al comma 2 dell'<ref>articolo 5</ref>"), name commas and none is the link's, the
# words win and only the article is checked. Words that name no comma leave the link's comma standing.
_LAT = "|".join(sorted(R.LATIN, key=len, reverse=True))
_COMMA_SAID = re.compile(r"\bcomm[ai]\s+(" + COMMA_NUM + r")(?:[\s\-]*(" + _LAT + r")\b)?"
                         r"|(?:\b(?:del|al|dal|nel|il)\s+(?=\d)|(?=\d+\s*[º°ª]))(\d+)\s*[º°ª]?\s*(?:(" + _LAT + r")\s+)?comma\b"
                         r"|\b(" + "|".join(cite.ORD) + r")\s+comma\b|\bcomm[ai]\s+(" + "|".join(cite.ORD) + r")\b"
                         r"|\b([IVX]{1,4})\s+comma\b", re.I)
_ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}


def said_commas(t: str, s: int, e: int) -> set:
    out = set()
    for m in _COMMA_SAID.finditer(t, max(0, s - 30), e):
        if m.group(1):
            out.add(parse_comma(m.group(1), m.group(2)))  # None for "comma 01 bis": it is not the link's comma 1
        elif m.group(3):
            out.add(parse_comma(m.group(3), m.group(4)))
        elif m.group(5) or m.group(6):
            out.add((cite.ORD[(m.group(5) or m.group(6)).lower()], 1))
        elif m.group(7).upper() in _ROMAN and m.group(7).isupper():
            out.add((_ROMAN[m.group(7).upper()], 1))
    return out


def tag_comma(t: str, s: int, e: int, comma):
    said = said_commas(t, s, e)
    return comma if not said or comma in said else None


_ARTS = re.compile(r"\bart(?:t)?\.|\barticol", re.I)


def table(t: str) -> bool:
    """A table of correspondence that the source ran into a comma (Trentino-Alto Adige 2018/2, art.
    339: the annexes after the last comma, one of them a table of old and new articles, "art. 40,
    comma 2 art. 14 LR n. 10/1998 ..."): thousands of article numbers in a row, not citing text."""
    if len(t) < 20000:
        return False
    return len(_ARTS.findall(t)) * 40 > len(t)


def clean(t: str) -> str:
    """The state cleaning, a table blanked, and an article with two suffixes written as the reader of citations knows it
    (same length, so link offsets still hold)."""
    return " " * len(t) if table(t) else common.join_suffixes(STATE_CLEAN(t))


STATE_CLEAN = R.clean


_ACT_START = re.compile(r"\b(?=[ldrt]\.|legg|decret|r\.?d|regi|regol|reg\.|d\.?p|dlgs|dl\b|lr\b|ll|dd)", re.I)
# "le leggi regionali 23 gennaio 1986, n. 7 e 21 gennaio 1987, n. 7": what comes before the number of one act alone
_LISTS = [(r"leggi\s+regionali|leggi\s+reg\.|ll\.?\s?rr\.?|l\.\s?r\.", "legge regionale "), (r"leggi\s+provinciali|ll\.?\s?pp\.?", "legge provinciale "),
          (r"decreti\s+legislativi", "decreto legislativo "), (r"decreti[\s-]+legge", "decreto-legge "), (r"regi\s+decreti", "regio decreto "),
          (r"decreti\s+del\s+Presidente\s+della\s+Repubblica|dd\.?\s?pp\.?\s?rr\.?", "decreto del Presidente della Repubblica "),
          (r"regolamenti\s+(?:regionali|reg\.)|rr\.?\s?rr\.?", "regolamento regionale "),
          *((rf"decreti\s+del\s+Presidente\s+della\s+{of}", f"decreto del Presidente della {one} ") for of, one in (
              (r"regione", "Regione"), (r"provincia", "Provincia"), (r"giunta\s+regionale", "Giunta regionale"), (r"giunta\s+provinciale", "Giunta provinciale"))),
          (r"leggi(?:\s+statali)?|ll\.", "legge ")]
_LIST = re.compile("(?:" + "|".join(f"({said})" for said, _ in _LISTS) + r")\s*", re.I)
_NUMBER = re.compile(_FORMS, re.I)
# between two acts of a list, with the title of the first: "28 gennaio 1982, n. 8 \"Interventi ...\", 29 dicembre 1988, n. 62"
_NEXT = re.compile(r"(?:\s*(?:\([^()]{0,200}\)|[«\"“][^«»\"“”]{0,300}[»\"”]))?(?:\s*[,;]\s*(?:(?:ed?|nonch[eé]['’]?)\s+)?|\s+(?:ed?|nonch[eé]['’]?)\s+)"
                   r"(?:del(?:la)?\s+)?", re.I)


def _act_said(t: str, w: int, ctx, ci: int):
    """The act that the words at w name by its number: (key, how, end), or None."""
    said = act_hook(t, w, ctx, ci)
    if said is not None:
        return said if said[1][0] == "text" else None
    m = R._ACT.match(t, w)
    if m is None:
        return None
    act = R._from_match(m)
    return R.resolve_key(act.kind, act.date, act.year, act.number) or R.OUTSIDE, ("text", act.key), m.end()


def _acts_said(t: str, w: int, ctx, ci: int) -> list:
    """The acts named at w, one or a list of the same kind: [(key, how, start, end)]."""
    m = _LIST.match(t, w)
    one = _LISTS[m.lastindex - 1][1] if m else None
    if m is None or not _NUMBER.match(t, m.end()):
        said = _act_said(t, w, ctx, ci)
        return [(said[0], said[1], w, said[2])] if said else []
    out, at = [], m.end()
    while at is not None and _NUMBER.match(t, at):
        said = _act_said(one + t[at:at + 80], 0, ctx, ci)
        if said is None:
            break
        end = at + said[2] - len(one)
        out.append((said[0], said[1], at if out else w, end))
        after = _NEXT.match(t, end)
        at = after.end() if after else None
    return out


_IN_BRACKETS = re.compile(r"(?<!\s)\s*\($")


def named_acts(ctx, ci: int, t: str, tags: list, refs: list) -> list:
    """The acts a comma names by their number with no article and no link: "la sanatoria di cui alla legge 28 febbraio 1985, n. 47".
    Normattiva puts a link on nearly every act, and tools/state/refs.py reads a whole act from its link alone; the Regions put
    few or none. The words that name the act of an article (refs), those a link stands on, the law that converted a decree, and
    the title of the act just named ("legge provinciale 7 agosto 2006, n. 5 (legge provinciale sulla scuola 2006)") are left out."""
    taken = [r["act"] for r in refs if r.get("act")] + [(s, e) for s, e, _ in tags]
    named = {r["act"][1] if r.get("act") else r["span"][1]: r["key"] for r in refs if r.get("act") or r["d"] is None}
    out, end = [], 0
    for w in (m.start() for m in _ACT_START.finditer(t)):
        if w < end:
            continue
        for key, how, s, end in _acts_said(t, w, ctx, ci):
            before = _IN_BRACKETS.search(t, max(0, s - 5), s)
            if before and named.get(before.start()) == key:
                continue
            named[end] = key
            if not any(a < end and s < b for a, b in taken) and not R._CONVERTED_BY.search(t, max(0, s - 60), s):
                out.append({"key": key, "d": None, "comma": None, "how": ("text-act", how[1]), "span": (s, end), "item": (s, end)})
    return out


# "ai sensi dell'art. 44 della legge n. 7/2000" in a regulation that cites l.r. 7/2000 (Friuli-Venezia Giulia 33/2020)
_LAW_ALONE = re.compile(rf"(?P<back>{R._BACK}\s+)?(?:legge|l\.)\s*(?:{_NUM})?(?P<n>\d+)\s*(?:/|,?\s*del\s+)\s*(?P<y>\d{{4}}|\d\d)\s*$", re.I)


def laws_named(ctx) -> tuple:
    """The laws of its Region that an act names as such, by year and number, and those of the State that it names with their day."""
    if not hasattr(ctx, "laws"):
        act = ctx.act
        commi = [c.get("t") or "" for p in act.get("parts") or () for a in p["articles"] for c in a["c"]] or ctx.texts or []
        whole = "\n".join([act.get("title") or "", *commi])
        regional = {when_number(m) for m in _REG_ACT.finditer(whole) if not m.group("reg")}
        state = {when_number(m) for m in _STATE_ACT.finditer(whole)}
        ctx.laws = {(when[:4], n) for when, n in regional}, {(when[:4], n) for when, n in state if "-" in when}
    return ctx.laws


def holds(key: str, d, comma) -> bool:
    """Whether an act has the article and the comma cited, in force or not."""
    a = R.IX["acts"].get(key)
    arts = [p[1][d] for p in a.parts if d in p[1]] if a and d else []
    return any(comma is None or comma in commi or not commi for _, commi, *_ in arts)


def of_the_region(ref: dict, ctx, t: str) -> str | None:
    """The law of the Region that "legge n. 7/2000" is, where the act has named it as a regional law and has not named the one of
    the State with its day: when the words point back ("della predetta legge n. 52 del 1991"), or the law of the State does not
    have the article and the comma, and the Region's has them or its source gives no status, and the index no list of its articles."""
    start, end = ref.get("act") or ref["span"]
    m = _LAW_ALONE.search(t, max(0, start - 20), end) if ref["how"][0] in ("text", "text-act") and not ref["key"].startswith("legge.regionale.") else None
    if m is None or m.end() != end:
        return None
    law, (regional, state) = (year4(m["y"]), m["n"]), laws_named(ctx)
    key = regional_key(region_index.region_of(ctx.key), None, *law) if law in regional and law not in state else None
    if key is None or ref["d"] is None and not m["back"]:
        return None
    ours = ref["d"] is None or holds(key, ref["d"], ref.get("comma")) or not R.IX["acts"][key].parts
    return key if ours and (m["back"] or not holds(ref["key"], ref["d"], ref.get("comma"))) else None


def extract(ctx, ci: int, t: str, tags: list) -> list:
    """The references of a comma, with the acts it names in words alone, but for those in words that the source strikes: one that
    keeps its texts up to date leaves what was repealed or annulled in its place, in square brackets. A bulletin gives a text as
    it was made, and strikes nothing."""
    refs = STATE_EXTRACT(ctx, ci, t, tags)
    refs += named_acts(ctx, ci, t, tags, refs)
    for r in refs:
        key = of_the_region(r, ctx, t)
        if key:
            r.update(key=key, how=(r["how"][0], key))
    if ctx.act.get("status") != "live":
        return refs
    if not hasattr(ctx, "struck"):
        ctx.struck = own_notes.struck_words(ctx.art)
    return [r for r in refs if not any(start <= r["item"][0] < end for start, end in ctx.struck[ci])]


STATE_EXTRACT = R.extract
STATE_LINKS = R.coded_links


def linked(t: str, tags: list, ctx) -> list:
    """The links of a comma as tools/state/refs.py takes them. Puglia writes some to another act than the words name: to the
    regulation of a year and number on the words of the law ("art. 5, comma 6 della L.R. n. 9/2017"), or to l.r. 1/2022 on
    "legge regionale 11 febbraio 2002, n. 1". Such a link, and the one on the number of its article before it, goes to the act
    that the words say, where the source of a Region gives it with the day, or the year, that they give."""
    out, said = STATE_LINKS(t, tags, ctx), {}
    for link in reversed(out):
        key, frag, info = R.href_act(link[2])
        if _REGUL_ACT.match(t, link[0]) or _REG_ACT.match(t, link[0]):
            new, how, end = act_hook(t, link[0], ctx, 0)
            day, cut = how[1].split(":")[1].split(";")[0], re.match(r"\s\d", t[end:])  # "l.r. 9/20 17" is not of 2020
            said[key] = new if new in REG["acts"] and new.split(":")[1].startswith(day) and not cut else key
        if said.get(key, key) != key:
            link[2] = f"={said[key]}|{frag}|{info}"
    return out


_KNOWN = ("live", "repealed", "lapsed", "repeal-listed")


def check(ref: dict, ctx) -> tuple:
    """The state check, but a law whose source gives no status (a bulletin's original text: Veneto,
    Abruzzo, Molise) is neither in force nor repealed as far as this run knows: "unknown". Of the
    note on a repealed law, the words on the one article cited, where another act repealed it."""
    r = STATE_CHECK(ref, ctx)
    if r[0] == "act-repealed" and ref["d"]:
        d, words = region_index.on_one_article(r[1])
        return r[0], words if d == tuple(ref["d"]) else r[1]
    a = R.IX["acts"].get(ref.get("target"))
    if a is not None and a.status not in _KNOWN and r[0] == "ok-act":
        return "unknown", "status not given"
    if a is not None and region_index.only_ended(a) and (
            r[0] in ("ok", "ok-act", "ok-range", "comma-missing", "unresolved") or r[0] == "comma-repealed" and ref.get("comma_to")):
        return "unknown", "no articles"
    return r


STATE_CHECK = R.check
STATE_CHOOSE_PART = R.choose_part


def choose_part(a, d, self_part):
    """The state rule, and the articles that a source leaves out because they were repealed: those with a suffix, and those after
    the last one it shows, come into the act's own list as they are cited."""
    pi, how = STATE_CHOOSE_PART(a, d, self_part)
    note = gap_of(a, d) if pi is None and how in ("unknown", "missing") and not self_part else None
    if note is not None:
        a.parts[0][1][d] = (True, {}, note, {})
        return 0, "left out"
    return pi, how


# Trento numbers the commi put in after "4 bis" as "4 bis 1", "4 bis 2": "l'articolo 84, comma 4 bis 1"
# names neither comma 4-bis nor comma 4, and its comma is left unread (the article is still checked)
_SUB_COMMA = re.compile(r"\bcomma\s+\d+\s*[-\s]?(?:" + _LAT + r")\s*\.?\s*\d", re.I)
STATE_COMMA_OF = R.comma_of


def comma_of(gap: str):
    stop = re.search(r"\barticol[oi]\b|\bartt?\.|;", gap, re.I)
    if _SUB_COMMA.search(gap[:stop.start()] if stop else gap):
        return None
    return STATE_COMMA_OF(gap)


_NAMES_ACT = re.compile(r"\b(?:l\.?\s*[rp]\b|(?:legge|regolamento|decreto)\s+(?:regionale|provinciale)\b|r(?:eg)?\.\s*r(?:eg)?\b|"
                        r"d\.\s*p\.\s*(?:g\.\s*)?[prg]\b)[^;]{0,40}?\d", re.I)


def names_act(note: str) -> bool:
    """Whether a note names the act that repealed as the regional sources do, after the words of the repeal: "abrogata dalla
    l.r. 28/98", "abrogato dall'art. 14, comma 1, lett. a), numero 1), l.r. 29 marzo 2024, n. 16". Which act it is,
    region_findings.repealer says."""
    said = list(re.finditer(r"abrogat|abrogazione|soppress", note, re.I))
    return bool(said and (_NAMES_ACT.search(note, said[-1].end()) or short_title().search(note, said[-1].end())))


def parsed(line: str) -> dict:
    """The act of a line of the model, without what its Region's later laws repealed in it."""
    return region_index.marked(json.loads(line), ENDED)


def setup(clauses: str | None = region_index.CLAUSES) -> None:
    global REG, ENDED
    ix = stix.load()
    REG = region_index.load(clauses)
    ENDED = region_index.by_law(region_index.clause_rows(clauses))
    ix["acts"].update(REG["acts"])
    ix.setdefault("src", {}).update(REG["src"])
    R.IX = ix
    R.HREF_HOOK, R.ACT_HOOK = href_hook, act_hook
    R.lead_in, R.other_has, R.historical = lead_in, other_has, historical
    R.TAG_COMMA_HOOK = tag_comma
    R.NAMES_ACT_HOOK = names_act
    R.comma_of = comma_of
    R.check, R.clean, R.extract, R.choose_part, R.coded_links = check, clean, extract, choose_part, linked
    R.parsed = parsed
    # a law whose status the source does not give (an original text) is read too: its findings are
    # kept apart by tools/regions/region_findings.py ("status not given")
    R.CITING = ("live", "repeal-listed", "")
    for path in common.models():  # the texts refs.act_record reads again
        win = os.path.basename(path)[:-len(".jsonl.gz")]
        texts = {}  # a law that its source gives on two pages comes in two records: the words of both
        for line in gzip.open(path, "rt", encoding="utf-8"):
            act = json.loads(line)
            sid = site_id(act.get("source"))
            if sid and act.get("key"):
                SITE_IDS[sid] = act["key"]
            if act.get("key") and REG["src"].get(act["key"]) == win:
                texts.setdefault(act["key"], []).extend(
                    (art.get("e"), c.get("e"), c.get("t") or "") for pt in act["parts"] for art in pt["articles"] for c in art["c"])
        R._TEXTS.update((key, {"file": None, "win": win, "texts": said}) for key, said in texts.items())


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--only", default="")
    a = p.parse_args()
    setup()
    os.makedirs(OUT, exist_ok=True)
    src = common.models()
    if a.only:
        src = [s for s in src if a.only in os.path.basename(s)]
    total, agg = 0, {}
    for s in src:
        win, n, stats = R.process((s, os.path.join(OUT, os.path.basename(s))))
        total += n
        for k, v in stats.items():
            agg[k] = agg.get(k, 0) + v
        print(win, n, "refs", flush=True)
    print("refs", total)
    for k, v in sorted(agg.items(), key=lambda x: -x[1]):
        print(f"  {k:32} {v}")


if __name__ == "__main__":
    main()
