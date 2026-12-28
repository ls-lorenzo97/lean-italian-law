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
import region_index  # noqa: E402
import refs as R  # noqa: E402  (tools/state/refs.py)
import index as stix  # noqa: E402  (tools/state/index.py)
import cite  # noqa: E402
from desig import COMMA_NUM, parse_comma  # noqa: E402

OUT = os.path.join(common.MODEL, "refs")
REG = None  # the regional index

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
_NUM = r"(?:n\.|n°|nr\.|numero)\s*"
_FORMS = (rf"(?:del\s+)?(?P<d>\d{{1,2}})\s*(?:°|º)?\s+(?P<m>{_MONTHS})\s+(?P<y>\d{{4}})\s*,?\s*{_NUM}(?P<n>\d+)"
          rf"|{_NUM}(?P<n4>\d+)\s*(?:,\s*)?del\s+(?P<d4>\d{{1,2}})\s*(?:°|º)?\s+(?P<m4>{_MONTHS})\s+(?P<y4>\d{{4}})"
          rf"|{_NUM}(?P<n2>\d+)\s+del(?:l['’])?\s*(?:anno\s+)?(?P<y2>\d{{4}})\b"
          rf"|(?:{_NUM})?(?P<n3>\d+)\s*/\s*(?P<y3>\d{{4}}|\d{{2}})\b(?!\s*/)")
_ADJ = r"(?:(?:citat[ao]|predett[ao]|suddett[ao]|richiamat[ao])\s+)?"
_LAW = r"(?:legge\s+regionale|legge\s+reg\.|l\.\s?r\.|l\.\s?reg\.)"
_REG_ACT = re.compile(rf"(?:{cite.GEN})?{_ADJ}(?P<kind>{_LAW}|regolamento\s+regionale|reg\.\s?reg\.|r\.\s?r\.|"
                      rf"regolamento\s+reg\.){_REGNAME}\s*(?:{_FORMS})", re.I)
# a law of the Province of Trento, in its own laws: "legge provinciale 12 agosto 1993, n. 20", "l.p. n. 20 del 1993"
_PLAW = r"(?:legge\s+provinciale|l\.\s?p\.)"
_PROV_ACT = re.compile(rf"(?:{cite.GEN})?{_ADJ}{_PLAW}\s*(?:{_FORMS})", re.I)
_SAME = re.compile(rf"(?:{cite.GEN})?(?:stess|medesim|citat|predett|suddett|richiamat)[ao]\s+{_LAW}(?!\s*(?:n\.|n°|\d))", re.I)


def region_by_name(m) -> str | None:
    for i, r in enumerate(REGION_NAMES):
        if m.group(f"r{i}"):
            return r
    return None


def year4(y: str) -> str:
    return y if len(y) == 4 else ("20" + y if int(y) <= 30 else "19" + y)


def regional_key(region: str, date, year, number) -> str | None:
    if date:
        k = REG["dn"].get((region, date, str(number)))
        if k:
            return k
        year = date[:4]
    ks = REG["yn"].get((region, str(year), str(number)), [])
    return ks[0] if len(ks) == 1 else None


def act_hook(t: str, w: int, ctx, ci: int):
    m = _REG_ACT.match(t, w)
    own = region_index.region_of(ctx.key)
    if m:
        if not re.match(_LAW, m.group("kind"), re.I):
            return R.OUTSIDE, ("named", m.group(0)), m.end()  # a regional regulation: not indexed
        # a Province's "legge regionale" is a law of the Region Trentino-Alto Adige, not one of its own
        region = region_by_name(m) if m.group("reg") else "trentino.alto.adige" if own.startswith("provincia.") else own
        if m.group("n"):
            date = common.date_it(m.group("d"), m.group("m"), m.group("y"))
            year, n = m.group("y"), m.group("n")
        elif m.group("n4"):
            date = common.date_it(m.group("d4"), m.group("m4"), m.group("y4"))
            year, n = m.group("y4"), m.group("n4")
        elif m.group("n2"):
            date, year, n = None, m.group("y2"), m.group("n2")
        else:
            date, year, n = None, year4(m.group("y3")), m.group("n3")
        key = regional_key(region, date, year, n)
        return (key or R.OUTSIDE), ("text", f"legge.regionale.{region}:{date or year};{n}"), m.end()
    m = _PROV_ACT.match(t, w)
    if m:
        if m.group("n"):
            date, year, n = common.date_it(m.group("d"), m.group("m"), m.group("y")), m.group("y"), m.group("n")
        elif m.group("n4"):
            date, year, n = common.date_it(m.group("d4"), m.group("m4"), m.group("y4")), m.group("y4"), m.group("n4")
        elif m.group("n2"):
            date, year, n = None, m.group("y2"), m.group("n2")
        else:
            date, year, n = None, year4(m.group("y3")), m.group("n3")
        # only a Province's own laws say which Province: Trento or Bolzano otherwise
        key = regional_key(own, date, year, n) if own.startswith("provincia.") else None
        return (key or R.OUTSIDE), ("text", f"legge.provinciale.{own}:{date or year};{n}"), m.end()
    m = _SAME.match(t, w)
    if m:
        prev = [k for (c, p, k, _) in ctx.mentions if (c, p) < (ci, w) and k.startswith(("legge.regionale.", "legge.provinciale."))]
        return (prev[-1] if prev else R.UNRES), ("anaphora", m.group(0)), m.end()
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
# Sardegna by number and year: ".../legge/12/2007/articolo/25%20bis"; the Statute (".../statuto/...")
# is a state constitutional law, outside the corpus
_SARDEGNA = re.compile(r"leggiregionali\.regione\.sardegna\.it/(?P<kind>legge|statuto)/(?P<n>\d+)/(?P<y>\d{4})"
                       r"(?:/articolo/(?P<art>\d+(?:(?:%20|\s|-)?[a-z]+)?))?", re.I)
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
    return R.OUTSIDE, f"{issuer}:{kind}:{date or year};{n}"


_OWN = re.compile(r"#(?P<frag>art[\w\-]+)$")  # "#art29-com2": an article of the act itself (Umbria)


def href_hook(href: str):
    m = _OWN.match(href)
    if m:
        return R.SELF, frag_of(m.group("frag")), "own article"
    p = _ART_PARAM.search(href)
    pfrag = ("art" + p.group("frag")) if p else ""
    m = _COST.search(href)
    if m:
        return R.COST(), frag_of(m.group("frag") or pfrag), href
    m = _MARCHE.search(href)
    if m:
        if m.group("kind") != "legge":
            return R.OUTSIDE, "", href
        d = m.group("date")
        date, year = (d, d[:4]) if len(d) == 10 else (None, d)
        key, info = target_key("regione.marche", "legge", date, year, m.group("n"))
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
        if not re.fullmatch(r"legge\s+provinciale", m.group("kind"), re.I):
            return R.OUTSIDE, "", href  # a decree of the President of the Province: a regulation
        date = common.date_it(m.group("d"), m.group("m"), m.group("y"))
        key, info = target_key("regione.provincia.trento", "legge.provinciale", date, m.group("y"), m.group("n").strip())
        return key, "", info
    sid = site_id(href)
    if sid:
        m = _LAZIO.search(href)
        key = SITE_IDS.get(sid)
        return key or R.OUTSIDE, frag_of((m.group("frag") if m else "") or ""), key or ":".join(sid)
    m = _PUGLIA.search(href)
    if m:
        if m.group("k").upper() == "R":
            return R.OUTSIDE, "", f"regolamento.regionale.puglia:{m.group('y')};{m.group('n')}"
        key, info = target_key("regione.puglia", "legge", None, m.group("y"), m.group("n"))
        return key, frag_of(m.group("frag") or ""), info
    m = _SARDEGNA.search(href)
    if m:
        if m.group("kind").lower() != "legge":
            return R.OUTSIDE, "", href
        key, info = target_key("regione.sardegna", "legge", None, m.group("y"), m.group("n"))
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


def other_has(ctx, ref: dict) -> bool:
    """The state rule (a bare number that fails may mean another act the article names, if that
    act has the article live), widened: any act the article names that has the article, in force
    or not, or a repealed act whose articles the source no longer gives. In "Al comma 2
    dell'articolo 6 della l.r. 38/2001 ... La modifica dell'articolo 6, comma 2, si applica ..."
    the second article 6 is the repealed law's, not the citing law's."""
    if STATE_OTHER_HAS(ctx, ref):
        return True
    d, c = ref["d"], ref.get("comma")
    if d is None:
        return False
    for k in {k for (_, _, k, _) in ctx.mentions if k not in (R.OUTSIDE, R.UNRES, None)} - {ctx.key}:
        a = R.IX["acts"].get(k)
        if not a:
            continue
        if a.status != "live" and not any(p[1] for p in a.parts):
            return True
        for p in a.parts:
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


_GONE_LEAD = re.compile(r"\b(?:soppress|abolit|abrogat|cessat)[oaie]\b", re.I)


# the amending formulas the regional texts add to the state ones: "La tabella A/1 ... viene sostituita
# dalla seguente", "l'art. 2 della legge regionale n. 42 ... è integrato con l'aggiunta del seguente
# comma", "sono eliminate le parole da ... a ..."
_REG_NOVELLA = re.compile(
    r"\b(?:viene|vengono)\s+(?:rispettivamente\s+)?(?:sostituit|soppress|aggiunt|inserit)[aeio]\b"
    r"|\b(?:e['\u2019]|è|sono|viene|vengono)\s+(?:cos[iì]\s+)?integrat[aeio]\s+(?:con\s+l['\u2019]\s*aggiunta|da[il]?\s+seguent|come\s+segue)"
    r"|\b(?:sono|e['\u2019]|è|vengono|viene)\s+eliminat[aeio]\s+(?:le\s+parole|la\s+parola)"
    # "le parole: “1° dicembre 2012” sono, in entrambi i casi, sostituite dalle seguenti", "sono, rispettivamente, sostituite dalle date"
    r"|\b(?:e['\u2019]|è|sono)\s*,\s*(?:in\s+entrambi\s+i\s+casi|rispettivamente)\s*,\s*sostituit[aeio]\b"
    # "L'art. 36 della legge regionale 22 maggio 1985, n. 37 è così sostituito:" (Puglia also drops the
    # accent: "e così sostituito:")
    r"|\b(?:e['\u2019]|è|sono|viene|vengono)\s+cos[iì]\s+(?:sostituit|modificat|integrat)[aeio]\b"
    r"|\be\s+cos[iì]\s+(?:sostituit|modificat|integrat)[aeio]\s*:"
    # the accent the wrong way round (Piemonte, Veneto): "Dopo l'articolo 34 della l.r. 9/2004, é inserito il seguente"
    r"|\b\u00e9\s+(?:cos[iì]\s+)?(?:inserit|sostituit|aggiunt|soppress|modificat|integrat)[aeio]\b"
    # the imperative of Calabria and Emilia-Romagna: "dopo le parole «...» aggiungere le parole", "eliminare
    # le parole ... e sostituirle con"
    r"|\b(?:eliminare|sopprimere|aggiungere|inserire|sostituire)\s+(?:le\s+parole|la\s+parola|il\s+seguente|la\s+seguente|"
    r"i\s+seguenti|le\s+seguenti|il\s+periodo)"
    # a comma that ends another's effect: "il comma 5 dell'articolo 28 bis della l.r. 33/2013 ... cessa di avere
    # effetto", "cessano di applicarsi le disposizioni di cui alla legge ..."
    r"|\bcessa(?:no)?\s+di\s+(?:avere\s+(?:effetto|efficacia)|produrre\s+effett|applicarsi)\b"
    # an authentic interpretation speaks of the law as it stood: "si interpreta nel senso di applicazione
    # dell'articolo 125 ... del d.lgs. 163/2006 ... e dell'articolo 36 ... del d.lgs. 50/2016"
    r"|\bsi\s+interpreta(?:no)?\s+nel\s+senso\b", re.I)


# "Sono o restano abrogate le disposizioni provinciali indicate nell'allegato A della presente legge",
# "Nell'ordinamento della Provincia ... non trovano più applicazione ... le leggi regionali indicate
# nell'allegato B" (Trento 1998/15 and the regulations of 2008, 2013 and 2023 that repeal on purpose
# what was already gone): the annex is the list the act repeals, row by row, not citing text
_LIST_ANNEX = re.compile(r"\b(?:indicat|elencat|riportat|contenut|individuat|inclus)[oaie]\s+(?:nell['’]\s*|negli\s+|nei\s+)"
                         r"allegat[oi]\s+((?:[A-Z]|\d{1,2})\b(?:\s*(?:,|e)\s*(?:[A-Z]|\d{1,2})\b)*)"
                         r"(?!\s*(?:del|della|dello|al|alla)\s+(?!presente|questo|questa)\w)", re.I)
_LIST_VERB = re.compile(r"\babrogat[oaie]\b|\bnon\s+(?:trova(?:no)?|ha(?:nno)?)\s+pi[uù]\s+applicazion|"
                        r"\bnon\s+pi[uù]\s+applicat[oaie]\b|\bcessa(?:no)?\s+di\s+(?:avere\s+efficacia|applicarsi)\b", re.I)
_LISTED_ANNEXES = {}


def listed_annexes(act: dict) -> set:
    """The names of the annexes the act's articles say it repeals ("allegato a"), lowercased."""
    key = act["key"]
    if key not in _LISTED_ANNEXES:
        out = set()
        for p in act.get("parts", []):
            if re.match(r"\s*allegat", p.get("name") or "", re.I):
                continue
            for a in p.get("articles", []):
                for c in a.get("c", []):
                    for s in re.split(r"(?<=[.;])\s+", c.get("t") or ""):
                        if not _LIST_VERB.search(s):
                            continue
                        for m in _LIST_ANNEX.finditer(s):
                            out.update("allegato " + g.lower() for g in re.split(r"\s*(?:,|\be\b)\s*", m.group(1)) if g)
        _LISTED_ANNEXES.clear()  # one act at a time
        _LISTED_ANNEXES[key] = out
    return _LISTED_ANNEXES[key]


def in_listed_annex(ctx) -> bool:
    names = listed_annexes(ctx.act)
    if not names:
        return False
    for p in ctx.act.get("parts", []):
        if any(a is ctx.art for a in p.get("articles", [])):
            name = re.sub(r"\s+", " ", (p.get("name") or "").strip().lower())
            return any(name == n or name.startswith(n + " ") or name.startswith(n + ".") or name.startswith(n + " -")
                       for n in names)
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
        spans["regional amending comma"] = [(0, len(t))] if _REG_NOVELLA.search(t) else []
        spans["repeal list annex"] = [(0, len(t))] if in_listed_annex(ctx) else []
        spans["regional redirect clause"] = [ab for ab in redirect_spans(t) if ab not in cite.redirect_spans(t)]
    why = _STATE_HISTORICAL(ref, t, spans, ctx)
    if why is None and in_title(t, ref["item"][0]):
        return "title of another act"
    s0 = min(ref["item"][0], ref["span"][0])
    if why is None and _AMENDER_LAST.search(t, max(0, s0 - 60), s0):
        return "amending article"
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
_KNOWN = ("live", "repealed", "lapsed", "repeal-listed")


def check(ref: dict, ctx) -> tuple:
    """The state check, but a law whose source gives no status (a bulletin's original text: Veneto,
    Abruzzo, Molise) is neither in force nor repealed as far as this run knows: "unknown"."""
    r = STATE_CHECK(ref, ctx)
    a = R.IX["acts"].get(ref.get("target"))
    if a is not None and a.status not in _KNOWN and r[0] == "ok-act":
        return "unknown", "status not given"
    return r


STATE_CHECK = R.check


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
    return bool(said and _NAMES_ACT.search(note, said[-1].end()))


def setup() -> None:
    global REG
    ix = stix.load()
    REG = region_index.load()
    ix["acts"].update(REG["acts"])
    ix.setdefault("src", {}).update(REG["src"])
    R.IX = ix
    R.HREF_HOOK, R.ACT_HOOK = href_hook, act_hook
    R.lead_in, R.other_has, R.historical = lead_in, other_has, historical
    R.TAG_COMMA_HOOK = tag_comma
    R.NAMES_ACT_HOOK = names_act
    R.comma_of = comma_of
    R.check, R.clean = check, clean
    # a law whose status the source does not give (an original text) is read too: its findings are
    # kept apart by tools/regions/region_findings.py ("status not given")
    R.CITING = ("live", "repeal-listed", "")
    for path in common.models():  # the texts refs.act_record reads again
        win = os.path.basename(path)[:-len(".jsonl.gz")]
        for line in gzip.open(path, "rt", encoding="utf-8"):
            act = json.loads(line)
            sid = site_id(act.get("source"))
            if sid and act.get("key"):
                SITE_IDS[sid] = act["key"]
            if act.get("key") and REG["src"].get(act["key"]) == win:
                R._TEXTS[act["key"]] = {"file": None, "win": win, "texts": [
                    (art.get("e"), c.get("e"), c.get("t") or "") for pt in act["parts"] for art in pt["articles"] for c in art["c"]]}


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
