"""The acts of Normattiva's "Codici" collection, as the pipeline knows them.

Each entry says where the act's articles are in the downloaded AKN file and
how other acts name it, so that a citation can be resolved to it.

  layout "docs"  the code is attached to its enacting decree, one <doc> per
                 article, named "<prefix>-art. <n>" (c.c., c.p., c.p.c., ...)
  layout "body"  the articles are <article> elements of the act's own body
                 (c.p.p., codice della strada, codice del consumo, ...);
                 enacting articles numbered "01", "02" are left out

  codice   what "del codice" / "presente codice" means inside the act:
           "SELF", another key (implementing rules: "codice" is the parent
           code), or "UNRESOLVED" when the act could mean several codes
  decreto  what "del presente decreto" / "presente decreto legislativo"
           means: "SELF" when the decree's articles are the code,
           "UNRESOLVED" when the code is an annex of the decree
  names    regular expressions (no leading preposition) for the act's name
           in running text; each is tried at a word start after a citation
  supersedes  date of the code it replaced under the same name; text older
           than this act that names it meant the old code

Act identity (kind, date, number) also resolves "decreto legislativo 3 aprile
2006, n. 152", "d.lgs. n. 152/2006", "D.Lgs. 152 del 2006" and the like.
"""
import re
from typing import NamedTuple


class Code(NamedTuple):
    key: str
    lean: str            # Lean namespace suffix: Gen.Acts.<lean>
    title: str
    kind: str            # Normattiva URN kind
    date: str            # YYYY-MM-DD of the act
    number: str
    folder: str          # data/raw/codici/<folder>
    layout: str          # "docs" or "body"
    prefix: str = ""     # docs layout: regex for the doc name before "-art."
    codice: str = "SELF"
    decreto: str = "SELF"
    names: tuple = ()
    by_number: bool = True   # does "kind date, n. number" name this act?
    decree_articles: int = 0  # numbered articles of the enacting decree itself
    rubric_line: bool = True  # may a rubric stand unbracketed on the first line?


def _f(kind_folder: str, date: str, number: str) -> str:
    return f"{kind_folder}_{date.replace('-', '')}_{number}"


RD, DLGS, DPR, DM = "regio.decreto", "decreto.legislativo", "decreto.del.presidente.della.repubblica", "decreto"
FOLDER = {RD: "REGIO DECRETO", DLGS: "DECRETO LEGISLATIVO",
          DPR: "DECRETO DEL PRESIDENTE DELLA REPUBBLICA", DM: "DECRETO"}

A = r"(?:'|’|a')"  # the sources write accented vowels as "a'"; accept both forms
CPP_NAMES = (r"codice\s+di\s+procedura\s+penale", r"c\.\s?p\.\s?p\.(?!\w)", r"cod\.\s?proc\.\s?pen\.")
CPC_NAMES = (r"codice\s+di\s+procedura\s+civile", r"c\.\s?p\.\s?c\.(?!\w)", r"cod\.\s?proc\.\s?civ\.")


def code(key, lean, title, kind, date, number, layout, **kw) -> Code:
    return Code(key, lean, title, kind, date, number, _f(FOLDER[kind], date, number), layout, **kw)


# The first four are the first release's acts (kept in tools/akn.py ACTS).
REGISTRY = [
    code("cpc", "Cpc", "Codice di procedura civile", RD, "1940-10-28", "1443", "docs",
         prefix=r"CODICE DI PROCEDURA CIVILE", names=CPC_NAMES, decree_articles=3),
    code("cpmp", "Cpmp", "Codice penale militare di pace", RD, "1941-02-20", "303", "docs",
         prefix=r"Codice penale militare di pace", names=(r"codice\s+penale\s+militare\s+di\s+pace", r"c\.\s?p\.\s?m\.\s?p\.(?!\w)"),
         by_number=False),  # R.D. 303/1941 enacted both military codes
    code("cpmg", "Cpmg", "Codice penale militare di guerra", RD, "1941-02-20", "303", "docs",
         prefix=r"Codice penale militare di guerra", names=(r"codice\s+penale\s+militare\s+di\s+guerra", r"c\.\s?p\.\s?m\.\s?g\.(?!\w)"),
         by_number=False),
    code("dacpm", "Dacpm", "Disposizioni di coordinamento, transitorie e di attuazione dei codici penali militari",
         RD, "1941-09-09", "1023", "body", codice="UNRESOLVED"),
    code("dacpc", "Dacpc", "Disposizioni di attuazione del codice di procedura civile", RD, "1941-12-18", "1368", "docs",
         prefix=r"DISPOSIZIONI DI ATTUAZIONE DEL CODICE DI PROCEDURA CIVILE", codice="cpc", decreto="UNRESOLVED",
         names=(r"disposizioni\s+(?:di|per\s+l')\s*attuazione\s+(?:del\s+)?(?:codice\s+di\s+procedura\s+civile|c\.\s?p\.\s?c\.)",
                r"disp\.\s?att\.\s?c\.\s?p\.\s?c\.(?!\w)")),
    code("dacc", "Dacc", "Disposizioni per l'attuazione del codice civile e disposizioni transitorie", RD, "1942-03-30", "318", "docs",
         prefix=r"Disposizioni per l'attuazione del Codice Civile e disposizioni transitorie", codice="cc", decreto="UNRESOLVED",
         rubric_line=False,
         names=(r"disposizioni\s+(?:di|per\s+l')\s*attuazione\s+(?:del\s+)?(?:codice\s+civile|c\.\s?c\.)",
                r"disp\.\s?att\.\s?c\.\s?c\.(?!\w)")),
    code("cnav", "Cnav", "Codice della navigazione", RD, "1942-03-30", "327", "docs",
         prefix=r"Codice della navigazione", names=(r"codice\s+della\s+navigazione", r"cod\.\s?nav\."),
         decree_articles=2),
    code("regnav", "Regnav", "Regolamento per l'esecuzione del codice della navigazione (navigazione marittima)",
         DPR, "1952-02-15", "328", "docs", prefix=r"Regolamento per l'esecuzione del codice della navigazione",
         codice="cnav", names=(r"regolamento\s+per\s+l'esecuzione\s+del\s+codice\s+della\s+navigazione",)),
    code("cpost", "Cpost", "Codice postale e delle telecomunicazioni", DPR, "1973-03-29", "156", "docs",
         prefix=r"Codice postale e delle telecomunicazioni", names=(r"codice\s+postale\s+e\s+delle\s+telecomunicazioni",),
         decree_articles=3),
    code("cpp", "Cpp", "Codice di procedura penale", DPR, "1988-09-22", "447", "body",
         decreto="UNRESOLVED", names=CPP_NAMES),
    code("dacpp", "Dacpp", "Norme di attuazione, di coordinamento e transitorie del codice di procedura penale",
         DLGS, "1989-07-28", "271", "docs", prefix=r"Norme(?: di attuazione del Codice di Procedura Penale)?",
         codice="cpp", decreto="UNRESOLVED", decree_articles=1,
         names=(r"norme\s+di\s+attuazione,?\s+di\s+coordinamento\s+e\s+transitorie\s+del\s+(?:codice\s+di\s+procedura\s+penale|c\.\s?p\.\s?p\.)",
                r"disposizioni\s+di\s+attuazione\s+del\s+(?:codice\s+di\s+procedura\s+penale|c\.\s?p\.\s?p\.)",
                r"disp\.\s?att\.\s?c\.\s?p\.\s?p\.(?!\w)")),
    code("regcpp", "Regcpp", "Regolamento per l'esecuzione del codice di procedura penale", DM, "1989-09-30", "334", "body",
         codice="cpp", names=(r"regolamento\s+per\s+l'esecuzione\s+del\s+codice\s+di\s+procedura\s+penale",)),
    code("cds", "Cds", "Nuovo codice della strada", DLGS, "1992-04-30", "285", "body",
         names=(r"(?:nuovo\s+)?codice\s+della\s+strada", r"cod\.\s?str\.", r"c\.\s?d\.\s?s\.(?!\w)")),
    code("regcds", "Regcds", "Regolamento di esecuzione e di attuazione del nuovo codice della strada", DPR, "1992-12-16", "495",
         "body", codice="cds",
         names=(r"regolamento\s+di\s+esecuzione\s+e\s+di\s+attuazione\s+del\s+(?:nuovo\s+)?codice\s+della\s+strada",)),
    code("ptrib", "Ptrib", "Disposizioni sul processo tributario", DLGS, "1992-12-31", "546", "body", codice="UNRESOLVED"),
    code("privacy", "Privacy", "Codice in materia di protezione dei dati personali", DLGS, "2003-06-30", "196", "body",
         names=(r"codice\s+in\s+materia\s+di\s+protezione\s+dei\s+dati\s+personali",)),
    code("cce", "Cce", "Codice delle comunicazioni elettroniche", DLGS, "2003-08-01", "259", "body",
         names=(r"codice\s+delle\s+comunicazioni\s+elettroniche",)),
    code("cbc", "Cbc", "Codice dei beni culturali e del paesaggio", DLGS, "2004-01-22", "42", "body",
         decreto="UNRESOLVED", names=(r"codice\s+dei\s+beni\s+culturali(?:\s+e\s+del\s+paesaggio)?",)),
    code("cpi", "Cpi", "Codice della proprieta' industriale", DLGS, "2005-02-10", "30", "body",
         names=(rf"codice\s+della\s+propriet{A}\s+industriale",)),
    code("cad", "Cad", "Codice dell'amministrazione digitale", DLGS, "2005-03-07", "82", "body",
         names=(r"codice\s+dell'amministrazione\s+digitale",)),
    code("nautica", "Nautica", "Codice della nautica da diporto", DLGS, "2005-07-18", "171", "body",
         names=(r"codice\s+della\s+nautica\s+da\s+diporto",)),
    code("consumo", "Consumo", "Codice del consumo", DLGS, "2005-09-06", "206", "body",
         names=(r"codice\s+del\s+consumo",)),
    code("cap", "Cap", "Codice delle assicurazioni private", DLGS, "2005-09-07", "209", "body",
         names=(r"codice\s+delle\s+assicurazioni\s+private",)),
    code("tua", "Tua", "Norme in materia ambientale", DLGS, "2006-04-03", "152", "body",
         codice="UNRESOLVED", names=(r"codice\s+dell'ambiente",)),
    code("cpo", "Cpo", "Codice delle pari opportunita' tra uomo e donna", DLGS, "2006-04-11", "198", "body",
         names=(rf"codice\s+delle\s+pari\s+opportunit{A}",)),
    code("contratti06", "Contratti06", "Codice dei contratti pubblici (2006)", DLGS, "2006-04-12", "163", "body",
         names=(r"codice\s+dei\s+contratti\s+pubblici\s+(?:di|relativi\s+a)\s+lavori,?\s+servizi\s+e\s+forniture",)),
    code("regcpi", "Regcpi", "Regolamento di attuazione del codice della proprieta' industriale", DM, "2010-01-13", "33", "body",
         codice="cpi"),
    code("com", "Com", "Codice dell'ordinamento militare", DLGS, "2010-03-15", "66", "body",
         names=(r"codice\s+dell'ordinamento\s+militare",)),
    code("cpa", "Cpa", "Codice del processo amministrativo", DLGS, "2010-07-02", "104", "docs",
         prefix=r"Allegato 1 Codice del processo amministrativo", decreto="UNRESOLVED", by_number=False,
         names=(r"codice\s+del\s+processo\s+amministrativo", r"c\.\s?p\.\s?a\.(?!\w)")),
    code("cpaatt", "Cpaatt", "Codice del processo amministrativo, allegato 2: norme di attuazione", DLGS, "2010-07-02", "104",
         "docs", prefix=r"Allegato 2 Norme di attuazione", codice="cpa", decreto="UNRESOLVED", by_number=False),
    code("cpatrans", "Cpatrans", "Codice del processo amministrativo, allegato 3: norme transitorie", DLGS, "2010-07-02", "104",
         "docs", prefix=r"Allegato 3 Norme transitorie", codice="cpa", decreto="UNRESOLVED", by_number=False),
    code("cpacoord", "Cpacoord", "Codice del processo amministrativo, allegato 4: norme di coordinamento e abrogazioni",
         DLGS, "2010-07-02", "104", "docs", prefix=r"Allegato 4 Norme di coordinamento e abrogazioni ?",
         codice="cpa", decreto="UNRESOLVED", by_number=False),
    code("regcontratti", "Regcontratti", "Regolamento di esecuzione del codice dei contratti pubblici (2010)", DPR,
         "2010-10-05", "207", "body", codice="contratti06"),
    code("turismo", "Turismo", "Codice della normativa statale in tema di ordinamento e mercato del turismo", DLGS,
         "2011-05-23", "79", "docs", prefix=r"Allegato 1 Codice della normativa statale in tema di turismo",
         decreto="UNRESOLVED", by_number=False, names=(r"codice\s+del\s+turismo", r"codice\s+della\s+normativa\s+statale\s+in\s+tema\s+di\s+ordinamento\s+e\s+mercato\s+del\s+turismo")),
    code("antimafia", "Antimafia", "Codice delle leggi antimafia e delle misure di prevenzione", DLGS, "2011-09-06", "159", "body",
         names=(r"codice\s+delle\s+leggi\s+antimafia(?:\s+e\s+delle\s+misure\s+di\s+prevenzione)?", r"codice\s+antimafia")),
    code("contratti16", "Contratti16", "Codice dei contratti pubblici (2016)", DLGS, "2016-04-18", "50", "body"),
    code("cgc", "Cgc", "Codice di giustizia contabile", DLGS, "2016-08-26", "174", "docs",
         prefix=r"Allegato 1 Codice della giustizia contabile", decreto="UNRESOLVED", by_number=False,
         names=(r"codice\s+(?:di|della)\s+giustizia\s+contabile",)),
    code("cgcatt", "Cgcatt", "Codice di giustizia contabile, allegato 2: norme di attuazione", DLGS, "2016-08-26", "174", "docs",
         prefix=r"Allegato 2 Norme di attuazione del Codice della Giustizia contabile", codice="cgc", decreto="UNRESOLVED",
         by_number=False),
    code("cgctrans", "Cgctrans", "Codice di giustizia contabile, allegato 3: norme transitorie e abrogazioni", DLGS,
         "2016-08-26", "174", "docs", prefix=r"Allegato 3 Norme transitorie e abrogazioni", codice="cgc",
         decreto="UNRESOLVED", by_number=False),
    code("cts", "Cts", "Codice del Terzo settore", DLGS, "2017-07-03", "117", "body",
         names=(r"codice\s+del\s+terzo\s+settore",)),
    code("protciv", "Protciv", "Codice della protezione civile", DLGS, "2018-01-02", "1", "body",
         names=(r"codice\s+della\s+protezione\s+civile",)),
    code("cci", "Cci", "Codice della crisi d'impresa e dell'insolvenza", DLGS, "2019-01-12", "14", "body",
         names=(r"codice\s+della\s+crisi\s+d'impresa(?:\s+e\s+dell'insolvenza)?",)),
    code("contratti23", "Contratti23", "Codice dei contratti pubblici (2023)", DLGS, "2023-03-31", "36", "body"),
    code("incentivi", "Incentivi", "Codice degli incentivi", DLGS, "2025-11-27", "184", "body",
         names=(r"codice\s+degli\s+incentivi",)),
]

BY_KEY = {c.key: c for c in REGISTRY}

# Codes that replaced an older code of the same name: text written before the
# date that names the code meant the old one (art. 207 disp. att. c.p.p. sends
# such references to the "corresponding provisions", not to the same numbers).
SUPERSEDED_BEFORE = {"cpp": "1988-09-22", "cds": "1992-04-30", "cc": "1942-03-16",
                     "cpc": "1940-10-28", "cp": "1930-10-19"}

# Enactment dates of every act a citation can resolve to, first release included.
ENACTED = {"cost": "1947-12-27", "preleggi": "1942-03-16", "cc": "1942-03-16",
           "cp": "1930-10-19", **{c.key: c.date for c in REGISTRY}}

# Act kinds as written in running text.
_KIND_TEXT = {
    DLGS: r"(?:decreto\s+legislativo|d\.\s?lgs\.?|d\.\s?leg\.?|d\.\s?legisl\.)",
    DPR: r"(?:decreto\s+del\s+presidente\s+della\s+repubblica|d\.\s?p\.\s?r\.?)",
    RD: r"(?:regio\s+decreto|r\.\s?d\.)",
    DM: r"(?:decreto\s+(?:del\s+)?minist\w+[^,;:]{0,80}?|d\.\s?m\.)",
}
MONTHS = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
          "agosto", "settembre", "ottobre", "novembre", "dicembre"]


def identity_rx(kind: str, date: str, number: str) -> str:
    """The ways an act is named by kind, date and number."""
    y, m, d = date.split("-")
    k = _KIND_TEXT[kind]
    day = str(int(d))
    full = rf"{day}(?:°|\s?o)?\s+{MONTHS[int(m) - 1]}\s+{y},?\s*(?:n\.|numero)\s*{number}\b"
    short = rf"(?:n\.\s*)?{number}\s*(?:/\s*|del(?:l')?\s*(?:anno\s+)?){y}\b"
    return rf"{k}\s*(?:{full}|{short})"


def _phrase_list():
    """(regex, key) pairs for cite.py, most specific first. A key "#k" means the
    act was named by kind, date and number: its low article numbers may be the
    enacting decree's own (see DECREE_ARTICLES)."""
    out = []
    for c in REGISTRY:
        for n in c.names:
            out.append((n, c.key))
    # "codice dei contratti pubblici" is the name of three codes; the decree that follows says which
    contracts = r"codice\s+dei\s+contratti\s+pubblici,?\s+(?:di\s+cui\s+al(?:l['\u2019])?|approvato\s+con(?:\s+il)?)\s*"
    for c in REGISTRY:
        if c.title.startswith("Codice dei contratti pubblici"):
            out.append((contracts + identity_rx(c.kind, c.date, c.number), c.key))
    out.append((contracts + r"decreto\s+legislativo\s+(?:recante\s+il\s+codice\s+)?di\s+attuazione\s+"
                r"(?:dell['\u2019]articolo\s+1\s+)?della\s+legge\s+(?:21\s+giugno\s+2022,\s*)?n\.\s*78\b", "contratti23"))
    groups: dict = {}
    for c in REGISTRY:
        groups.setdefault((c.kind, c.date, c.number), []).append(c)
    for (kind, date, number), cs in groups.items():
        named = [c for c in cs if c.by_number]
        # R.D. 303/1941 enacted both military codes; D.Lgs. 104/2010, 174/2016 and
        # 79/2011 have their own articles beside the annexed code
        key = "#" + named[0].key if len(named) == 1 else "UNRESOLVED"
        out.append((identity_rx(kind, date, number), key))
    return out


PHRASES = _phrase_list()
DECREE_ARTICLES = {c.key: c.decree_articles for c in REGISTRY}

# AKN hrefs: /akn/it/act/<kind>/<authority>/<date>/<number>/!main#art_<n>
_CODE_KINDS = {"cpc": "codice.procedura.civile", "cpp": "codice.procedura.penale"}


def href_key(href: str):
    """Key of a registry act named by an AKN href, "#key" when the article
    could be the enacting decree's, "UNRESOLVED" when the number is shared, else None."""
    m = re.search(r"/akn/it/act/([^/]*)/[^/]*/(\d{4}-\d\d-\d\d)/(\d+)/", href)
    if not m:
        return None
    kind, date, number = m.groups()
    cs = [c for c in REGISTRY if c.date == date and c.number == number]
    if not cs:
        return None
    named = [c for c in cs if c.by_number]
    if len(named) != 1:
        return "UNRESOLVED"
    c = named[0]
    return c.key if _CODE_KINDS.get(c.key) == kind else "#" + c.key
