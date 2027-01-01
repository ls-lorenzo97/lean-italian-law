"""Spent provisions: rules whose time is over, so that what they cite no longer matters.

A regional budget is a law, and every Region passes one a year, with its adjustment
("assestamento"), its variations, its provisional exercise and its final account ("rendiconto").
Such a law holds for its financial year and nothing in it is repealed afterwards: the source keeps
it "in force" for ever. A reference in the 1987 budget to a law repealed in 2001 is not a rule
anybody can trip on today. The same holds for a comma of any other law that authorises or covers
spending for named years gone by ("Per l'anno 2003 è autorizzata la spesa di ...").

  budget_act(title, date, now)   the act is an annual budget act and its years are over
  budget_comma(text, now)        the comma speaks of the year's budget and sets nothing for later
  spending_comma(text, now)      the comma is a spending rule for named years, all of them over
  spent(title, date, text, now)  "budget law", "spending comma" or None

A budget law often carries rules that outlast its year (Puglia's and Lazio's adjustment laws
exempt pharmacists from a health card, move staff, amend other laws). So the title is not enough:
a comma of a budget law is spent only when it speaks of the year's budget (a financial year gone
by, a chapter, an appropriation, the accounts, a loan to balance them) and has no word of a
standing rule ("a decorrere da", "annualmente"). Any other comma is judged like any other rule.

A finance law ("legge finanziaria", "legge di stabilità", "disposizioni per la formazione del
bilancio") is not a budget act, and neither is one whose title announces other rules
("Assestamento del bilancio ... e disposizioni in materia di sanità"): their commi are spent only
as spending commi, a stricter reading that wants a named year and a spending rule.

now is the year the corpus was read: a year counts as over when it is earlier.
"""
import re

_YEAR = re.compile(r"(?<![\d/.-])((?:19|20)\d\d)(?:\s*[-/–]\s*((?:19|20)\d\d|\d\d)(?!\d))?")
# what an annual budget act is called, from the start of its title
_BUDGET = re.compile(
    r"^\W*(?:approvazione\s+(?:del(?:la|l['’])?\s*)?)?(?:"
    r"bilancio\s+di\s+previsione\b"
    r"|bilancio\s+(?:preventivo\s+)?(?:della\s+regione\s+|regionale\s+|annuale\s+)?(?:per\s+|dell['’]\s*)(?:l['’]\s*)?(?:anno|esercizio)\b"
    r"|assestamento\b"
    r"|rendiconto\s+generale\b|conto\s+consuntivo\b"
    r"|(?:(?:prim[ao]|second[ao]|terz[ao]|quart[ao]|ulterior[ei])\s+)?(?:provvedimento\s+di\s+)?variazion[ei]\s+(?:al|del|di)\s+bilancio\b"
    r"|(?:autorizzazione\s+all['’]\s*)?esercizio\s+provvisorio\b"
    r")", re.I)
# a title that announces rules beside the year's figures
_MIXED = re.compile(r"\b(?:disposizion[ei]|norme|modific\w+|integrazion[ei]|finanziaria|stabilit[aà]|collegat[oaie]|intervent[oi]|"
                    r"misure|rifinanziament[oi]|proroga|istituzione|disciplina|riordino)\b", re.I)


def _years(t: str) -> list:
    out = []
    for m in _YEAR.finditer(t):
        a, b = m.group(1), m.group(2)
        out.append(int(a))
        if b:
            out.append(int(b) if len(b) == 4 else int(a[:2] + b))  # "1995/97"
    return out


def budget_act(title: str, date: str, now: int) -> bool:
    """An annual budget act (budget, adjustment, variation, provisional exercise, final account)
    whose years are over: those its title names, else the year of the act."""
    title = re.sub(r"\s+", " ", title or "")
    if not _BUDGET.match(title) or _MIXED.search(title):
        return False
    years = _years(title) or ([int(date[:4])] if (date or "")[:4].isdigit() else [])
    return bool(years) and max(years) < now


# the financial years a comma names: "per l'anno 2003", "per l'esercizio finanziario 1989", "per gli
# anni 1996 e 1997", "per il triennio 2001-2003", "per ciascuno degli anni 2017, 2018 e 2019"
_FISCAL = re.compile(r"\b(?:ann[oi]|esercizi[o]?|triennio|biennio|quinquennio|annualit[aà])(?:\s+finanziari[oi])?\s+"
                     r"((?:19|20)\d\d(?:\s*(?:,|\be(?:d)?\b|-|/|–)\s*(?:(?:19|20)\d\d|\d\d)(?!\d))*)", re.I)
# "per il corrente esercizio finanziario", "per l'esercizio in corso": the year of the law
_THIS_YEAR = re.compile(r"\b(?:corrente|presente)\s+(?:esercizio|anno\s+finanziario)\b|\b(?:esercizio(?:\s+finanziario)?|anno\s+finanziario)\s+in\s+corso\b", re.I)
# a spending rule: it authorises, sets aside or covers a sum. A sum alone is not one ("il valore di
# euro 200.000" is a threshold), and "L. 10 agosto 1964" is a law
_SPEND = re.compile(r"\bautorizzat[oaie]\b(?:(?!\.\s+[A-ZÈ])[^;]){0,120}?\b(?:spes[ae]|contribut[oi]|stanziament[oi]|finanziament[oi]|"
                    r"limit[ei]\s+d['’i]\s*impegno|concession[ei]|erogazion[ei]|somm[ae])\b"
                    r"|\bstanziament[oi]\b|\bcapitol[oi]\b|\bcap\.\s*(?:n\.\s*)?\d|\bU\.?\s?P\.?\s?B\b|\boner[ei]\b"
                    r"|\b(?:fa|fanno|far[aà]|faranno)\s+carico\b|\bsi\s+fa\s+fronte\b|\bprelevament[oi]\b|\bmissione\s+\d+"
                    r"|\b(?:ri|de)finanziat[oaie]\b|\blimit[ei]\s+d['’i]\s*impegno\b|\bindebitamento\b|\bmutu[oi]\b"
                    r"|\bin\s+termini\s+di\s+(?:competenza|cassa)\b", re.I)
# what a budget speaks of: its tables, chapters, appropriations, accounts, loans and sums
_BUDGET_WORDS = re.compile(
    r"\bstat[oi]\s+di\s+previsione\b|\bcapitol[oi]\b|\bcap\.\s*(?:n\.\s*)?\d|\bU\.?\s?P\.?\s?B\b|\bunit[aà]\s+previsional\w+"
    r"|\bstanziament[oi]\b|\bresidu[oi]\b|\brendiconto\b|\bconto\s+(?:generale|consuntivo|del\s+patrimonio)\b"
    r"|\bin\s+termini\s+di\s+(?:competenza|cassa)\b|\bfond[oi]\s+di\s+riserva\b|\bfond[oi]\s+global[ei]\b|\bmutu[oi]\b"
    r"|\bindebitamento\b|\bdisavanzo\b|\bavanzo\b|\belenc(?:o|hi)\s+n\b|\bbilancio\b|\besercizio\s+(?:finanziario|provvisorio)\b"
    r"|\bmissione\s+\d+|\b(?:lire|euro|Lit\.)\s*\d|[£€]\s*\d|\d[\d.,]*\s*(?:euro|lire)\b|\b\d+(?:[.,]\d+)?\s+(?:milion[ei]|miliard[oi])\b", re.I)
# a rule that stands for the years to come, whatever law carries it
_STANDING = re.compile(r"\ba\s+(?:decorrere|partire)\s+da|\bannualmente\b|\bogni\s+anno\b|\ba\s+regime\b", re.I)
# a rule for the years to come
_LASTING = re.compile(r"\ba\s+(?:decorrere|partire)\s+da|\bsuccessiv[oi]\b|\bannualmente\b|\bogni\s+anno\b|\bannu[oaie]\b|\ba\s+regime\b"
                      r"|\bpermanent[ei]\b|\bfino\s+a(?:l|ll['’])?\s", re.I)


# the title of a cited law, in brackets after its number: "n. 26 (Assestamento ... per l'esercizio
# finanziario 2013)". Its year and its words are not the comma's own; a chapter or a sum in
# brackets ("(cap. 3120)", "(euro 51.645,69)") is
_CITED_TITLE = re.compile(r"(?<=\d)\s*\((?!\s*(?:cap|U\.?\s?P\.?\s?B|euro|lire|L\.|€|£))[^()]{12,}\)", re.I)


def _own(text: str) -> str:
    return _CITED_TITLE.sub(" ", text or "")


def spending_comma(text: str, now: int, date: str = "") -> bool:
    """A comma that authorises or covers spending for named financial years, or for the current one of a law of
    this date, all of them over, and sets nothing for the years to come."""
    text = _own(text)
    years = [y for m in _FISCAL.finditer(text) for y in _years(m.group(1))]
    if date[:4].isdigit() and _THIS_YEAR.search(text):
        years.append(int(date[:4]))
    if not years or max(years) >= now:
        return False
    return bool(_SPEND.search(text)) and not _LASTING.search(text)


def budget_comma(text: str, now: int) -> bool:
    """A comma that speaks of the year's budget: it names financial years gone by, or the
    budget's own things, and sets no standing rule. Read only in a budget act."""
    text = _own(text)
    years = [y for m in _FISCAL.finditer(text) for y in _years(m.group(1))]
    if (years and max(years) >= now) or _STANDING.search(text):
        return False
    return bool(years) or bool(_BUDGET_WORDS.search(text))


def spent(title: str, date: str, text: str, now: int):
    if budget_act(title, date, now) and budget_comma(text, now):
        return "budget law"
    if spending_comma(text, now, date or ""):
        return "spending comma"
    return None
