"""State faults reported apart from the count: a repeal the source leaves in doubt, a spent provision.

Three kinds of reference to a repealed text are not counted among the faults of state law.

  repeal in doubt   Normattiva marks the provision as repealed, but its own note says the repeal is
                    not whole or not yet sure: it takes effect from an event the note does not date
                    (the repeal "ha effetto dalla data di emanazione degli atti del Presidente ..."),
                    part of the text is left in force, or the Constitutional Court struck down the
                    provision that ordered the repeal. Each case was read in the note and written down in
                    data/state-repeal-reviews.json; nothing is inferred from words. As for the Regions,
                    a text that is repealed and only kept applied for a while ("e' abrogato, ma continua
                    ad essere applicato fino alla data di entrata in vigore dei regolamenti") is not in
                    doubt: the readings of those are in the same file under "kept_applied", unused.

  spent             The reference sits in an annual budget act whose years are over, in a comma that
                    speaks of that year's budget, or in a comma of any other act that authorises or
                    covers spending for named years gone by. Nobody applies those words today, whatever
                    they cite. The rule for a comma is the one written for the Regions
                    (tools/regions/spent.py); what a state budget act is called is added here.

  expired           The citing rule has run its course by its own words, though nothing repealed it.
                    Five patterns. Four are the ones a sample read against the text in force found
                    (data/state-sample.json, docs/state.md "Which faults are errors to fix"):
                      one-off       the citing act is about one case, by its title: the transfer of one
                                    company to ENEL, the land of one owner to a land-reform body, the
                                    merger or rebirth of municipalities, a declaration of public
                                    utility, an expropriation plan, an urgent occupation, a census
                      deadline      the sentence that holds the reference sets a term gone by: so many
                                    days or months from the act's own entry into force, or a date
                                    ("non oltre il 31 dicembre 2005", "sino a tutto l'anno 1951"). Not a
                                    term for making a regulation or a decree, which may still be made
                                    after it; not a sentence with words of a rule that lasts; not a
                                    sentence where a date marks a class of cases ("i contratti stipulati
                                    entro"), however old; and not a term counted from the entry into
                                    force of a comma or article, which may have been put in later
                      closed class  the sentence is about the people in service, or the cases of a
                                    period, at a date at least 50 years back
                      past years    the citing act carries a staff agreement for a period gone by, and
                                    is older than the collective contracts that replaced such acts
                                    (D.Lgs. 3 febbraio 1993, n. 29); not for the staff that decree left
                                    under public law (police, armed forces, magistrates, diplomats,
                                    prefects)
                    The fifth only proposes, and a reading of the sentence decides
                    (data/state-expired-reviews.json):
                      years gone by the sentence sets its rule for named years, and the last of them is
                                    over ("Per l'anno 1998 le scadenze di cui agli articoli 3 e 4 ...
                                    sono prorogate di sessanta giorni")
                    A rule is read in the sentence that holds the reference, found by the words the
                    finding quotes around it; where they are not found nothing moves.

status_tier(f, tier) is the hook tools/state/findings.py gives to run(). The regional classifier
(tools/regions/region_findings.py) asks repeal_in_doubt() too, for a regional law that cites one of
these state provisions.
"""
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(os.path.dirname(HERE), "regions"))
import refs  # noqa: E402
import spent as comma_rules  # noqa: E402  (tools/regions/spent.py)

ROOT = os.path.dirname(os.path.dirname(HERE))
REPEAL_REVIEWS = os.path.join(ROOT, "data", "state-repeal-reviews.json")

NOW = 0  # the year the corpus was read (set by findings.main): a financial year is over when it is earlier
REPEALS = {"conditional": {}, "partial": {}, "provisions": {}}  # load_repeals(), set by findings.main
EXPIRED_REVIEWS = os.path.join(ROOT, "data", "state-expired-reviews.json")
EXPIRED_VERDICTS = ("ended", "lasts", "either way")
READ = {}  # load_expired(), set by findings.main
UNREAD = {}  # (act, article, comma, sentence) -> the entry to read, as status_tier() meets them


# --- a repeal the source's note leaves in doubt ---

def load_repeals(path: str = REPEAL_REVIEWS) -> dict:
    """The repeals a reading of Normattiva's notes found conditional, partial or struck down.

    conditional  act -> its entry: every reference to the act is in doubt (none in state law so far)
    partial      act -> its entry: "kept" lists the articles [number, suffix rank] left standing
    provisions   (act, (number, suffix rank)) -> the commi [number, rank] in doubt, None for the whole
                 article; the articles of "provisions" and of "struck" together
    """
    out = {"conditional": {}, "partial": {}, "provisions": {}}
    if not os.path.exists(path) or not os.path.getsize(path):
        return out
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    for kind in ("conditional", "partial"):
        out[kind] = {r["target"]: r for r in doc.get(kind, [])}
    for r in doc.get("provisions", []) + doc.get("struck", []):
        out["provisions"][(r["target"], tuple(r["article"]))] = [tuple(c) for c in r["commas"]] if r.get("commas") else None
    return out


def repeal_in_doubt(f: dict, repeals: dict = None) -> bool:
    """The source marks the provision a finding names as repealed, and its own note leaves that in
    doubt. For an act: the whole of it (conditional), or the articles the repeal left standing and
    the act as a whole (partial). For an article or a comma repealed inside a living act: the article,
    or only the commi the note names; a reference to the article as a whole is in doubt with them."""
    repeals = REPEALS if repeals is None else repeals
    res, d = f["result"], f.get("d")
    if res == "act-repealed":
        if f["target"] in repeals["conditional"]:
            return True
        part = repeals["partial"].get(f["target"])
        return part is not None and (not d or list(d[:2]) in part["kept"])
    if res not in ("article-repealed", "comma-repealed") or not d:
        return False
    key = (f["target"], tuple(d[:2]))
    if key not in repeals["provisions"]:
        return False
    commas = repeals["provisions"][key]
    comma = f.get("target_comma")
    return commas is None or not comma or tuple(comma) in commas


# --- spent budget provisions ---

# l. 11 dicembre 2016, n. 232: from the 2017 budget on, one law holds the budget and, in its first
# section, what the stability law used to hold: hundreds of commi of lasting rules
UNIFIED = "2016-12-11"
_UNIFIED_TITLE = re.compile(r"^\W*bilancio\s+di\s+previsione\s+dello\s+stato\b", re.I)
# what a state budget act is called beside the names the Regions use too: until 1964 each ministry
# had its own "stato di previsione", and the adjustment law is "Disposizioni per l'assestamento"
_STATE_BUDGET = re.compile(r"^\W*(?:stat[oi]\s+di\s+previsione\b"
                           r"|disposizioni\s+per\s+l['’]\s*assestamento\s+del\s+bilancio\s+dello\s+stato\b)", re.I)


def budget_act(title: str, date: str, now: int) -> bool:
    """A state annual budget act (budget, a ministry's "stato di previsione", adjustment, variation,
    provisional exercise, final account) whose years are over: those its title names, else the year
    of the act. Not the budget laws from 2017 on, which carry the old stability law."""
    title = re.sub(r"\s+", " ", title or "")
    if (date or "") >= UNIFIED and _UNIFIED_TITLE.match(title):
        return False
    if comma_rules.budget_act(title, date, now):
        return True
    m = _STATE_BUDGET.match(title)
    if not m or comma_rules._MIXED.search(title[m.end():]):
        return False
    years = comma_rules._years(title) or ([int(date[:4])] if (date or "")[:4].isdigit() else [])
    return bool(years) and max(years) < now


def spent(title: str, date: str, text: str, now: int):
    """"budget law", "spending comma" or None, for a comma (text) of an act (title, date)."""
    if budget_act(title, date, now) and comma_rules.budget_comma(text, now):
        return "budget law"
    if comma_rules.spending_comma(text, now):
        return "spending comma"
    return None


_WINDOW = {"name": None, "texts": {}}


def _squash(t: str) -> str:
    return re.sub(r"\s+", " ", t or "").strip()


def comma_text(f: dict) -> str:
    """The words of the citing comma. The findings come one window of the corpus after the other,
    so each window's file is read once. Old acts have articles of several commi with no id, and
    annexes whose articles have none: among the commi of the finding's part under its ids, the
    citing one is the one that holds the words the finding quotes around its reference, looked
    for in the text as the reader cleaned it (refs.clean). Where they are in none, or in two
    different commi, nothing is guessed. A note is never the citing comma."""
    win = refs.IX.get("src", {}).get(f["citing"])
    if win != _WINDOW["name"]:
        _WINDOW.update(name=win, texts={}, cleaned={})
        path = os.path.join(refs.MODEL, "V", "%s.jsonl.gz" % win) if win else ""
        if path and os.path.exists(path):
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                for line in fh:
                    a = json.loads(line)
                    texts = _WINDOW["texts"].setdefault(a.get("key"), {})
                    for pi, p in enumerate(a.get("parts", [])):
                        for art in p["articles"]:
                            for c in art["c"]:
                                if not c.get("note") and not c.get("x"):
                                    texts.setdefault((art.get("e") or "", c.get("e") or ""), []).append((pi, c.get("t") or ""))
    found = _WINDOW["texts"].get(f["citing"], {}).get((f.get("art_e") or "", f.get("comma_e") or ""), [])
    if f.get("part") is not None:
        found = [x for x in found if x[0] == f["part"]]
    found = [t for _, t in found]
    quoted = _squash(f.get("context"))
    if quoted:
        cleaned = _WINDOW.setdefault("cleaned", {})  # a long act is asked for many times
        for t in found:
            if t not in cleaned:
                cleaned[t] = _squash(refs.clean(t))
        found = [t for t in found if quoted in cleaned[t]]
    found = sorted(set(found))
    return found[0] if len(found) == 1 else ""


# --- rules that have run their course by their own words ---

# the citing act is about one case: its title says which
ONE_OFF = re.compile(
    r"^\W*(?:"
    r"trasferimento\s+all['’]\s*ente\s+nazionale\s+per\s+l['’]\s*energia\s+elettrica\b"
    r"|trasferimento\s+in\s+propriet[aà]['’]?\s"
    r"|(?:ricostituzione|aggregazione|fusione|riunione)\s+(?:del|dei|della|delle|di)\s+(?:\w+\s+)?comun"
    r"|dichiarazione\s+di\s+pubblica\s+utilit"
    r"|approvazione\s+del\s+piano\s+particolareggiato\s+di\s+espropriazione\b"
    r"|occupazione\s+d['’]\s*urgenza\b"
    r"|(?:norme\s+(?:di|per\s+l['’])\s*esecuzione|esecuzione|indizione)\s+(?:del|dei|per\s+il|per\s+i)\s+"
    r"(?:\S+\s+){0,3}censiment"
    r")", re.I)


def one_off(title: str) -> bool:
    return bool(ONE_OFF.match(_squash(title)))


# where a sentence ends: a full stop after a word (not after the initial of "D. Lgs." or "S. Agnello"), a
# semicolon, or a new paragraph (old acts keep the paragraphs of an article in one comma)
_SENTENCE_END = re.compile(r"(?<=[a-zà-ù\d)\]'’»\"])\.(?=\s+\(*[A-ZÀ-Ù«\"])|;(?=\s)|\n")


def reference_sentence(text: str, context: str) -> str:
    """The sentence of a comma that holds a reference. refs.py quotes the reference with 160 characters
    before it and 200 after, from the comma as it cleaned it (refs.clean, which keeps the length): the
    quotation, found in the comma, places the reference. No quotation: the whole comma. A quotation the
    comma does not hold: ""."""
    if not context:
        return text
    t = refs.clean(text)
    at = t.find(context)
    if at < 0:
        return ""
    if at > 0:
        pos = at + 160  # the quotation starts 160 characters before the reference
    elif at + len(context) < len(t):
        pos = max(0, len(context) - 201)  # it ends 200 characters after it
    else:
        pos = None  # the quotation is the whole comma: nothing places the reference in it
    if pos is None:
        return text
    starts = [m.end() for m in _SENTENCE_END.finditer(t) if m.end() <= pos]
    start = starts[-1] if starts else 0
    end = next((m.end() for m in _SENTENCE_END.finditer(t, pos)), len(t))
    return text[start:end].strip()


_MONTHS = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre"
_DATE = r"(\d{1,2})[°º]?\s*(?:%s)\s+((?:18|19|20)\d\d)" % "|".join(_MONTHS.split())
_NUMBERS = {"un": 1, "uno": 1, "una": 1, "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7,
            "otto": 8, "nove": 9, "dieci": 10, "dodici": 12, "quindici": 15, "diciotto": 18, "venti": 20,
            "ventiquattro": 24, "trenta": 30, "trentasei": 36, "quarantacinque": 45, "sessanta": 60, "novanta": 90,
            "centoventi": 120, "centottanta": 180}
_DAYS = {"giorno": 1, "giorni": 1, "mese": 31, "mesi": 31, "anno": 366, "anni": 366}
# "del presente comma", "della presente disposizione": a part that may have been put in the act later, so the
# act's date is not its start
_NOT_A_PART = r"(?!\s+(?:articol|comm|disposizion|paragraf|punt|letter|capo\b|titolo\b))"
# so many days, months or years from the act's own entry into force or publication
_FROM_OWN = re.compile(
    r"\b(?:entro|non\s+oltre|nel\s+termine\s+(?:perentorio\s+)?di)\s+(?:e\s+non\s+oltre\s+)?(?:il\s+termine\s+(?:perentorio\s+)?di\s+)?"
    r"(\d+|%s)\s+(giorn[oi]|mes[ei]|ann[oi])\s+dal(?:la|l['’])?\s*(?:data\s+(?:di|della|dell['’])\s*)?"
    r"(?:entrata\s+in\s+vigore|pubblicazione)\s+(?:del(?:la)?\s+present[ei]\b|del\s+presente\b)"
    % "|".join(sorted(_NUMBERS, key=len, reverse=True)) + _NOT_A_PART, re.I)
# a date or a year a term ends with
_BY_DATE = re.compile(r"\b(?:entro(?:\s+e\s+non\s+oltre)?|non\s+oltre|sino\s+a(?:l|ll['’])?|fino\s+a(?:l|ll['’])?|"
                      r"col\s+giorno|entro\s+il\s+termine\s+del)\s+(?:il\s+|la\s+data\s+del\s+)?" + _DATE, re.I)
_BY_YEAR = re.compile(r"\b(?:sino\s+a\s+tutto|fino\s+a\s+tutto|entro|limitatamente\s+al)\s*l['’]\s*anno\s+"
                      r"(?:di\s+imposizione\s+|d['’]\s*imposta\s+|di\s+imposta\s+)?((?:18|19|20)\d\d)\b", re.I)
# words of a rule that lasts beyond its first term
_LASTS = re.compile(r"\ba\s+(?:decorrere|partire)\s+da|\bsuccessivamente\b|\bannualmente\b|\bogni\s+anno\b|\ba\s+regime\b"
                    r"|\bin\s+via\s+permanente\b|\bdi\s+anno\s+in\s+anno\b|\bdecorr\w*\s+dall['’]\s*inizio\b"
                    r"|\banni\s+successivi\b|\bciascun\s+anno\b", re.I)
# a term for making a regulation or a decree does not end the power to make it; a delegation to legislate does
_REGULATION = re.compile(r"\bregolament|\bdecret[oi]\b", re.I)
_MAKE = re.compile(r"\b(?:adott|adozion|eman)\w*", re.I)
_DELEGATION = re.compile(r"\bdelegat[oaie]\b|\bdelega\b", re.I)
# a date that names a class rather than ends a rule: the plants in operation by then, the contracts made by
# then, the rights matured by then, the teachers come back by then. The rule lasts for that class, so a
# sentence that names one is not read as a term gone by, however old the class (a miss on the safe side). In
# the passive of the present or the future ("le domande sono presentate entro") the participle sets a term
# instead, unless the verb takes "essere" of itself ("sono rientrati entro", "si sono costituite entro"); and an auxiliary or
# a modal verb between the participle and the term ("i notai in esercizio sono ammessi sino al") makes the term the verb's.
# Another verb does not ("piani adottati dalla Regione, sottopone al CIPE entro"): the date stays the participle's, a miss
# on the safe side.
_PARTICIPLE = re.compile(r"\b(?P<p>(?:stipulat|sottoscritt|ultimat|costituit|nat|rilasciat|emess|maturat|iscritt|assunt|"
                       r"conseguit|realizzat|costruit|immatricolat|acquistat|rientrat|iniziat|avviat|conclus|presentat|"
                       r"pervenut|ammess|concess|autorizzat|approvat|aggiudicat|deliberat|finanziat|sostenut|effettuat|"
                       r"eseguit|avvenut|decedut|cessat|divenut|assegnat|attribuit|riconosciut|trasferit|accertat|"
                       r"notificat|depositat|raggiunt|compiut|prestat|liquidat|erogat|bandit|indett|commess|apert|"
                       r"esportat|importat|godut|percepit|adottat|vendut|pagat|versat|corrispost|dichiarat|"
                       r"intervenut|sottopost|ottenut|rilevat|inoltrat|immess)[oaie]"
                       r"|richiest[oi]|prodott[ae]"  # not the nouns "richiesta", "richieste", "prodotto", "prodotti"
                       r"|entrat[oaie]\s+in(?!\s+vigore)|aventi\s+scadenza|in\s+esercizio)\b", re.I)
_NEAR = re.compile(r"\W*(?:\w+\W+){0,6}")
_AUX = re.compile(r"\b(?:è|e'|sono|viene|vengono|venga|vengano|sia|siano|sarà|saranno|verrà|verranno|essere)\W+"
                  r"(?:(?:già|gia'|comunque)\W+)?\(*$", re.I)
_VERB = re.compile(r"\b(?:è|e'|sono|sia|siano|sarà|saranno|può|puo'|possono|deve|devono|dovrà|dovranno|ha|hanno|"
                   r"resta|restano|rimane|rimangono|applica|applicano|applicabil[ei])\b", re.I)
_OF_ITSELF = re.compile(r"(?:rientrat|entrat|nat|decedut|cessat|divenut|pervenut|avvenut|iniziat|maturat)[oaie]", re.I)


def names_class(sentence: str, at: int) -> bool:
    """The term word at this place follows a participle that names a class of cases."""
    near = [m for m in _PARTICIPLE.finditer(sentence, max(0, at - 140), at) if _NEAR.fullmatch(sentence, m.end(), at)]
    if not near:
        return False
    m = near[-1]  # the participle nearest the term decides
    if _VERB.search(sentence, m.end("p"), at):
        return False
    aux = _AUX.search(sentence, max(0, m.start() - 30), m.start())
    if not aux or _OF_ITSELF.match(m.group("p")) or re.search(r"\bsi\s*$", sentence[:aux.start()], re.I):
        return True  # no passive: the participle names the class ("si sono costituite": a pronominal verb)
    return False


def _count(word: str) -> int:
    return int(word) if word.isdigit() else _NUMBERS[word.lower()]


def term_over(sentence: str, date: str, now: int) -> bool:
    """The sentence sets a term, and every term it sets ended before the year now."""
    if not sentence or _LASTS.search(sentence):
        return False
    if _REGULATION.search(sentence) and _MAKE.search(sentence) and not _DELEGATION.search(sentence):
        return False
    ends = []
    for m in _FROM_OWN.finditer(sentence):
        if not (date or "")[:4].isdigit():
            return False
        y, mo, d = (int(x) for x in date[:10].split("-"))
        ends.append(y + (mo - 1 + _count(m.group(1)) * _DAYS[m.group(2).lower()] / 30.5) / 12)
    for m, year in [(m, int(m.group(2))) for m in _BY_DATE.finditer(sentence)] + \
                   [(m, int(m.group(1))) for m in _BY_YEAR.finditer(sentence)]:
        if names_class(sentence, m.start()):
            return False
        ends.append(year)
    return bool(ends) and max(ends) < now


CLOSED = 50  # a class of people in service, or of cases of a period, this many years back or more is closed
_CLASS = re.compile(r"\b(?:in\s+servizio|in\s+carica|in\s+posizione\s+di\s+comando|assunt[oaie]|inquadrat[oaie]|"
                    r"riammess[oaie]|cessat[oaie]\s+dal\s+servizio|collocat[oaie]\s+a\s+riposo)\b[^.;:]{0,80}?"
                    r"\balla\s+data\s+(?:del(?:l['’])?\s*" + _DATE + r"|di\s+entrata\s+in\s+vigore\s+del(?:la)?\s+present[ei]?\b"
                    + _NOT_A_PART + r"|dell['’]\s*entrata\s+in\s+vigore\s+del(?:la)?\s+present[ei]?\b" + _NOT_A_PART + ")",
                    re.I)
_PERIOD = re.compile(r"\bnel\s+periodo\s+(?:compreso\s+)?(?:dal|tra\s+il)\s+" + _DATE + r"\s+(?:al|all['’]|e\s+il)\s*" + _DATE,
                     re.I)


def closed_class(sentence: str, date: str, now: int) -> bool:
    """The sentence is about the people in service at a date, or the cases of a period, at least CLOSED years
    back."""
    for m in _CLASS.finditer(sentence or ""):
        year = int(m.group(2)) if m.group(2) else int(date[:4]) if (date or "")[:4].isdigit() else now
        if year <= now - CLOSED:
            return True
    return any(int(m.group(4)) <= now - CLOSED for m in _PERIOD.finditer(sentence or ""))


CONTRACTS = "1993-02-03"  # D.Lgs. 3 febbraio 1993, n. 29: the terms of public staff, set by collective contract
_AGREEMENT = re.compile(r"\baccordo\b.{0,120}?\b(?:triennio|biennio|quadriennio|periodo)\s+((?:19|20)\d\d)\s*[-/–]\s*"
                        r"((?:19|20)?\d\d)\b", re.I)


# the staff D.Lgs. 29/1993 (art. 2, comma 4) left under public law: their agreements stayed acts of law, and a later
# one need not end an earlier one
_PUBLIC_LAW_STAFF = re.compile(r"\bpolizia\b|\bforze\s+armate\b|\bmilitar|\bcarabinieri\b|\bguardia\s+di\s+finanza\b|"
                               r"\bpenitenziari|\bforestale\b|\bmagistrat|\bdiplomatic|\bprefettizi", re.I)


def past_agreement(title: str, date: str, now: int) -> bool:
    """The act carries a staff agreement for a period gone by, from before the collective contracts, for staff the
    contracts came to cover."""
    m = _AGREEMENT.search(_squash(title))
    if not m or not date or date >= CONTRACTS or _PUBLIC_LAW_STAFF.search(title):
        return False
    end = m.group(2)
    return (int(end) if len(end) == 4 else int(m.group(1)[:2] + end)) < now


# the years a rule is made for: "per l'anno 1993", "nell'esercizio finanziario 1988", "per il triennio 2001-2003"
_YEARS = (r"(?:19|20)\d\d(?:\s*(?:,|\b(?:ed?|al)\b|-|–|/)\s*(?:per\s+)?(?:il\s+|l['’]\s*anno\s+)?(?:(?:19|20)\d\d|\d\d)(?!\d))*")
_FOR_YEARS = re.compile(
    r"\b(?:per|ne(?:l|i|gli|lla|lle|ll['’])|entro|(?:limitatamente|relativamente)\s+a(?:l|i|gli|lla|lle|ll['’]))\s*"
    r"(?:(?:l['’]|il|i|la|gli|le|ciascuno\s+degli)\s*)?(?:(?:solo|sola|primo|corrente)\s+)?"
    r"(?:(?:ann[oi]|annat[ae]|esercizi[o]?|biennio|triennio|quadriennio|quinquennio|stagion[ei]|campagn[ae]|period[oi])\s+(?:[a-z]+\s+){0,2}?)?"
    r"(" + _YEARS + r")", re.I)
# brackets and quotation marks hold the titles of the laws cited, with the years of those laws
_ASIDE = re.compile(r"\([^()]*\)|«[^«»]*»|“[^“”]*”|\"[^\"]*\"|''[^']*''")

# "per l'anno 1999 e successivi", "per gli anni successivi": the rule goes on. "I due esercizi successivi" and "i successivi
# esercizi 2001 e 2002" have an end
_LATER = r"(?:successiv[oi]|seguenti|futur[oi])"
_GOES_ON = re.compile(
    r"(?<!\bdue )(?<!\btre )\b(?:anni|annualit[aà]|esercizi[o]?|bilanci)\s+(?:finanziari[o]?\s+)?" + _LATER + r"\b"
    r"|\b" + _LATER + r"\s+(?:anni|esercizi[o]?|bilanci)\b(?!\s+(?:finanziari\s+)?(?:19|20)\d\d)"
    r"|\b(?:19|20)\d\d\s*,?\s*(?:e|ed)\s+(?:(?:in\s+|ne|a|per\s+)(?:i|gli|quelli|lli)\s+)?" + _LATER + r"\b", re.I)


def years_gone_by(sentence: str, now: int) -> bool:
    """The sentence sets its rule for named years, the last of them is over, and nothing says that the rule goes on."""
    before, sentence = None, sentence.replace("((", "  ").replace("))", "  ")  # words that a later act put in
    while before != sentence:
        before, sentence = sentence, _ASIDE.sub(" ", sentence)
    if _GOES_ON.search(sentence):
        return False
    years = []
    for m in _FOR_YEARS.finditer(sentence):
        found = re.findall(r"\d+", m.group(1))
        years += [int(y) if len(y) == 4 else int(found[0][:2] + y) for y in found]  # "1985/86"
    return bool(years) and max(years) < now


def load_expired(path: str) -> dict:
    """The readings of the sentences that may have run their course: (act, article, comma, sentence) -> verdict."""
    with open(path, encoding="utf-8") as fh:
        return {(r["act"], r["article"], r["comma"], r["sentence"]): r["verdict"] for r in json.load(fh)["sentences"]}


def to_read(unread: dict) -> list:
    """The sentences that nobody has read, as lines for the file, with the verdict left open."""
    return [json.dumps({**{k: v for k, v in e.items() if k != "sentence"}, "verdict": "", "sentence": e["sentence"]},
                       ensure_ascii=False) for _, e in sorted(unread.items())]


def read_as_ended(f: dict, sentence: str) -> bool:
    """The sentence sets a rule for named years gone by, and a reading says that it has nothing left to do. One that
    nobody has read goes into UNREAD."""
    if not years_gone_by(sentence, NOW):
        return False
    key = f["citing"], f["article"], f["comma"], sentence
    if key not in READ:
        UNREAD[key] = {"act": f["citing"], "article": f["article"], "comma": f["comma"], "why": "years gone by", "sentence": sentence}
    return READ.get(key) == "ended"


def expired(title: str, date: str, sentence: str, now: int):
    """Which of the four patterns says the citing rule has run its course, or None."""
    if one_off(title):
        return "one-off"
    if term_over(sentence, date, now):
        return "deadline"
    if closed_class(sentence, date, now):
        return "closed class"
    if past_agreement(title, date, now):
        return "past years"
    return None


# --- the tier ---

def status_tier(f: dict, tier: str) -> str:
    """The tier to keep for a state finding. Only a fault moves: one whose repeal the source leaves
    in doubt is "repeal in doubt"; one in a budget act or a spending comma of years gone by is
    "spent", and f["spent"] says which of the two rules held; one in a rule that has run its course
    by its own words is "expired", and f["expired"] says which of the five patterns. The doubt comes
    first: it is about the provision cited, whatever the citing words are."""
    if tier != "fault":
        return tier
    if repeal_in_doubt(f):
        return "repeal in doubt"
    a = refs.IX["acts"].get(f["citing"])
    if a is None:
        return tier
    text = comma_text(f)
    why = spent(a.title, a.date, text, NOW)
    if why:
        f["spent"] = why
        return "spent"
    sentence = reference_sentence(text, f.get("context") or "")
    why = expired(a.title, a.date, sentence, NOW)
    if why is None and text and read_as_ended(f, _squash(sentence or f.get("context") or "")):
        why = "years gone by"
    if why:
        f["expired"] = why
        return "expired"
    return tier
