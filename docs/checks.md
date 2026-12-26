# Further checks: commi, dates, deadlines, repeated words

These checks follow the method of the article-level checks: Python reads the text and hands the
kernel *data* (no strings to parse, only numbers and Unicode code points); the definitions in
`ItLaw/Checks/*.lean` decide what is a fault; each published list is a theorem proved by
`decide +kernel`. `lake env lean AuditChecks.lean` lists the axioms of every generated theorem: only
`propext`, or none. `python3 -I tools/gen_checks.py --mutate` adds a wrong id to
the first comma list, and the build then fails, as it must.

Pipeline: `fetch.py → akn.py → cite.py → generate.py → gen_checks.py → lake build`.
`gen_checks.py` imports `generate.py` (acts, corpus order, Lean printers) and must run after it.

## Definitions (what the kernel checks)

| Check | Lean definition | Fault when |
|---|---|---|
| Missing comma | `missingComma` (`ItLaw/Checks/Commi.lean`) | the cited article is in the corpus and not repealed, its comma count is certain, and no comma carries the cited designation |
| Repealed comma | `toRepealedComma` | the cited comma exists but is a repeal stub ("COMMA ABROGATO DAL ..."); references reached through a range ("commi da 1 a 5") are not counted |
| Not judged | `notLanded` | article absent, repealed, or comma count uncertain: set aside, never reported as a fault |
| Impossible date | `DateMention.valid` (`ItLaw/Checks/Text.lean`) | day 0, or day above the days of that month (29 February is allowed when no year is written; leap years are Gregorian) |
| Expired deadline | `expiredAtPublication` | a valid date with a year, introduced by "entro (il)", "non oltre il" in a clause that imposes something (deve, provvede, è adottato ...), falls before the act's own date |
| Repeated word | `Repeat.fault` | the same word twice (case folded, at least two letters), separated only by spaces, and not a reduplication (via via, piano piano, passo passo, così così, quasi quasi, appena appena, poco poco, bene bene, pian pian) or a fraction (terzo, quarti ...), and not a lower-case word followed by a capital |

Groups of words written twice ("su un su un"; `repeatedGroups`, in the same file) and citations of an act
that does not exist (`noSuchAct` in `ItLaw/Checks/Identity.lean`) are checked on every state act, the codes
included: [`state.md`](state.md).

The month names and exception lists are code points in Lean; theorems `monthNames_spell`,
`reduplications_spell` and `fractions_spell` show they spell the intended words (Char lists, no axioms).

## Decisions and what they cost if wrong

- **Comma count from the source layout.** Newer codes have `<paragraph>` with `<num>`; inserted commi
  are often unnumbered paragraphs or inline lines starting "1-bis.", which we read as commi. Normattiva
  also gives many articles as one block with the labels "1.", "2." at line starts (regolamento del
  codice della strada, c.p.a., disp. att. c.p.p., codice del turismo): these are read by their labels,
  after a rubric if one is printed first. Old codes separate commi by blank lines, but amended passages
  put a comma on a new line after a full stop: we split there. The table is *uncertain*, and not judged,
  when the numbers skip (1, 3), when a label is written wrongly ("2 Le parti", "2-bis) Le utenze"), when
  a list item is printed as a block ("3) per le cause ..."), when a capital line follows a list item,
  and, in the old layout, when a sentence break falls inside an amended passage, where Normattiva
  sometimes joins two commi on one line (c.p.c. 817). Cost if wrong: a false fault; so every reported
  fault is re-read (`results/checks/verdicts.json`, keyed by what the fault is, and
  `tests/test_checks_verdicts.py` fails while any published fault lacks a confirmed verdict).
- **Self references.** "secondo comma" alone is read as the citing article's own comma only when no
  article was named earlier in the sentence, the phrase is not relative ("comma precedente"), not
  anaphoric ("del citato articolo"), and not after another number ("615, secondo comma"). Cost if
  wrong: a reference to another article's comma would be judged against the wrong article; the rules
  err towards skipping.
- **Which article a comma belongs to.** "il comma 1 dell'articolo 232, i commi 2, 3 e 4 dell'articolo
  233": a comma phrase directly before "dell'articolo N" belongs to N, never to the article before it. A
  bare comma closely followed by another comma of a named article ("dal comma 4 ovvero quella prevista
  dal comma 6 dell'articolo 292") is skipped, as is a citation whose act may be named later in the
  sentence ("articoli 430, secondo comma; 431 a 433; 438 del codice di procedura civile"), one of the
  repealed code ("del codice abrogato"), a rubric printed before "1." with its source notes, and a
  citation written before the cited act existed (c.p.m.p. 1941 citing "il codice di procedura penale"
  means the 1930 code) unless the passage was amended later. In a regolamento or in the disposizioni di
  attuazione of a code, "del codice" names the parent code.
- **What is read.** The words of each article, its heading and, in a cited act, each table cell on
  its own (`table_cells` in the models of `tools/akn_cited.py`; a cell is one text, so the columns of a
  table never meet). Text inside a reference or an amendment mark ("((...))") is read like the rest.
  Editorial notes ("Note all'art. ...", which quote the texts an article cites) and update notes are
  not: they are not the act. Over the cited acts the notes hold 21,777 dates, 2 of them impossible,
  both slips of the notes: the note to D.P.R. 396/2000 art. 109 quotes art. 60 of R.D. 1238/1939 with
  "art. 7 della legge 31 giugno 1912, n. 555", and the note to L. 234/1989 art. 8 gives "G.U. n. 42
  del 29 febbraio 1986". Neither is published as a fault of the act. Before table cells were read, 66
  dates in tables were lost (63 in D.P.R. 115/2002, 3 in L. 449/1997); a scan of the downloaded files
  against the models now finds 2 dates outside them, both where the source has no space before the
  day ("della legge))7 agosto 1990", D.Lgs. 59/2010 art. 65; "decreto legislativo16 novembre 2015",
  D.Lgs. 385/1993 art. 69-bis): neither is a deadline or impossible.
- **Comma references in provisions that amend other acts are skipped** ("sono apportate le seguenti modificazioni",
  quoted new text). Their comma numbers refer to the amended act, often not in the corpus.
- **Deadlines: lower bound only.** Normattiva gives each article's current text but not the date of the
  amendment that inserted a passage. Any passage was published on or after the act's own date, so a
  deadline before that date is certainly past: sound, but it misses deadlines inserted after they had
  passed. Counts of expired deadlines that compare with the version date or with today
  measure something else (a deadline that has since passed is normal, not a drafting fault).
- **Deadlines in a provision that amends another act come from its new text.** The words it replaces
  are blanked first: a quoted passage followed by "sono sostituite", "è soppresso", "sono abrogate"
  (with or without "ovunque ricorrano"), or preceded by "dopo le parole" or "prima delle parole"
  (`blank_old_words` in `tools/textchecks.py`). What is left, the new text and the article's own
  provisions, is read like any other. A term already past when the amending act was made is as
  expired as one in an act's own text. Cost if wrong: a replaced passage written without quotes would
  be read as new; every expired deadline is re-read, so this cannot publish a false fault unseen.
  Until this version such provisions were skipped whole; reading them found 7 of the 10 expired
  deadlines below, among them D.Lgs. 517/1993 art. 13, which rewrites a comma of D.Lgs. 502/1992 with
  "provvede, entro il 30 agosto 1993, alla ripartizione" in a decree of 7 December 1993.
- **A date that qualifies what it follows is not a deadline.** "maggiori entrate derivanti dai
  provvedimenti adottati entro il 28 febbraio 1990", "progettazione redatta dalle imprese stesse entro il
  31 dicembre 1994", "i termini ... sono scaduti entro il 31 ottobre 2002", "offerte, con termine finale
  di presentazione entro il 31 dicembre 2021": a participle without an auxiliary (optionally with its
  agent, "dalle imprese"), "scaduto", or "con termine" before "entro" dates a thing, it does not set a
  term. A participle after an auxiliary is a passive that sets one ("e' trasmessa alla Commissione entro
  il", "sono predisposti ed approvati entro il"), and a word after an article is a noun ("sentito il
  Comitato entro il"). Cost if wrong: a term written as an apposition ("con decreto del Ministro, adottato
  entro il 31 marzo 2012") is skipped, so the test misses it; it never adds a false fault. The first run
  over the 676 cited acts reported 9 expired deadlines; 6 were dates of this kind.
- **Text not yet in force.** Normattiva prints an amendment as soon as it is published, between
  "((" and "))" with a note mark, and the update note after the article gives its start ("hanno
  effetto ... a decorrere dal 1° gennaio 2027"). On the day of the download, 159 articles of the corpus
  and 62 of the cited acts carry a marked note whose start is later (an amendment printed before it
  takes effect, or a rule that applies from a later date): 141 in the codice dell'ordinamento militare
  (Corpo unico della Sanità militare, 1 January 2027), 10 in the c.c. (giudici di pace, 31 October
  2027; sustainability reporting, D.Lgs. 125/2024, financial years from 2027 and 2028), 4 in the c.p.p.
  (28 February 2027), 2 in the codice delle assicurazioni (D.Lgs. 125/2024), 1 each in the codice della
  strada and the processo tributario (`python3 -I tools/deferred.py` lists them all;
  `results/checks/not-yet-in-force.csv`). A comma reference made in such an article, or pointing into
  one, may not be wrong in the law in force, and a reference into one may be about to break:
  `tests/test_checks_verdicts.py` fails if a published comma fault touches one (none does). A slip in
  the words is a fault whenever the passage applies, so a repeated word or a date there may be published,
  but its verdict must say whether the passage is in force (`in_force`): D.Lgs. 446/1997 art. 5-bis
  "con con" is in comma 3, in force; the article's note only makes an interpretation apply from 2027.
  A date after "fino al" ends a rule and is not a start.
- **Repeated words: whole words, spaces only, same case pattern, not across table columns.** A word joined by a
  hyphen is not a word of its own ("del bail-in in virtù"), and a pair within 80 characters of dot
  leaders or rules (". . . .", "---") is in a table, whose columns repeat words: neither is a candidate. A lower-case word followed by the same
  word with a capital is two rubrics or sentences whose full stop is missing ("Sospensione della consegna
  Consegna temporanea", c.p.p. 709). In "a), a" and "i) i" the first word is a list label, "Totale.\nTotale"
  is a table; punctuation between the words therefore excludes a candidate. Words broken at a column
  edge ("termi- nali", hyphen then space) mark a table too (D.L. 331/1993 art. 61, a tariff printed in
  two interleaved columns). A capital word followed by the same word in lower case inside a sentence
  is a Latin species name ("volpi (Vulpes vulpes"); at the start of a sentence the pair is a slip ("Il
  il"). A feminine adjective that is also a verb is grammatical twice ("il Dipartimento della funzione
  pubblica pubblica l'elenco", L. 190/2014): `adjectiveVerbs` (pubblica, specifica) in Lean. Notes and
  repeal stubs are not scanned; headings are, and so is each table cell of a cited act on its own: a
  repeat inside one cell is a candidate like any other (D.P.R. 115/2002 art. 302, "disposizioni di
  attuazione del del codice di procedura penale" in its correspondence table).

## Results

The whole corpus (the 48 acts: the Constitution, the preleggi and the 46 texts of Normattiva's *Codici*
collection, with the annexes of the c.p.a. and the c.g.c. as acts of their own; 49 Lean acts, as the
Constitution's transitional provisions are one), all proved:

- 16,465 comma references, 12,795 judged; **42 faults** (13 missing commi, 29 repealed commi), every one
  re-read and confirmed. Examples: protezione civile art. 32 cites "articolo 2, secondo comma, della
  Costituzione" (art. 2 Cost. is one comma); c.p.p. art. 381 cites "articolo 319 comma 4" of the c.p.
  (one comma since 1990); c.p.p. art. 157-ter cites art. 581, c.1-ter (repealed in 2024); cod. strada
  art. 9 still cites its own repealed comma 8-bis; c.c. art. 92 cites art. 90, quarto comma (one comma
  left). A first run reported 509: most came from articles given as one block (read as one comma), the
  rest from the causes listed above.
- **8 repeated words**, all slips: disp. att. c.p.c. 18 "anni anni"; reg. cod. nav. 328 "di di";
  c.p.p. 347 "anche anche"; cod. strada 107 "del del" and 237 "le le"; privacy 104 "per per";
  cod. consumo 135-octies "di di"; cod. ordinamento militare 812 "genio genio".
- 10,463 dates, 0 impossible; 61 deadlines in a clause with an obligation, 0 before the act's date.

The date and repeated-word checks also run over the 676 acts the corpus cites (713 texts with their
annexes, models from `tools/akn_cited.py`): 110,399 dates, 0 impossible; 1,123 deadlines, **10 expired
when the act was made**, every one re-read:

- D.Lgs. 162/2011 art. 32: first report to the Commission "entro il 30 giugno 2011", decree of 14
  September 2011.
- D.Lgs. 101/2020 art. 105: report "entro il 22 luglio 2020", decree of 31 July 2020.
- L. 266/1999 art. 19: "Entro il 30 aprile 1999 il Ministero ... definisce", law of 28 July 1999.
- D.Lgs. 517/1993 art. 13: the new art. 11, comma 4, of D.Lgs. 502/1992, "l'I.N.P.S. provvede, entro
  il 30 agosto 1993, alla ripartizione", decree of 7 December 1993.
- L. 662/1996 art. 2, four terms in the law's own commi: comma 138 ("entro il 31 luglio 1996, ovvero
  entro il 5 settembre 1996"), comma 141 ("da presentare entro il 20 dicembre 1996") and comma 153
  ("Entro il 15 gennaio 1996 sono emanate le disposizioni"), law of 23 December 1996. Commi 138 and
  141 cite forms approved by decrees of May and June 1996: the law repeats terms set earlier that year,
  which does not make them less past.
- L. 144/1999 art. 39: the new last sentence of art. 31, comma 29, of L. 448/1998, "Per l'anno 1999
  detta deliberazione e' adottata entro il 28 febbraio 1999", law of 17 May 1999.
- L. 166/2002 art. 13: the new art. 1, comma 1, of L. 443/2001, "In sede di prima applicazione della
  presente legge il programma e' approvato dal CIPE entro il 31 dicembre 2001", law of 1 August 2002.

**31 repeated words**, all slips, among them TUF art. 190-bis "di di", L. 104/1992 art. 41
"Il Il", TULPS art. 181 "fatto fatto", legge fallimentare art. 125 "del del", TUEL art. 204 "dal dal",
D.Lgs. 208/2021 art. 31 "persone persone", L. 153/1969 art. 29 "data data", D.P.R. 115/2002 art. 302
"del del" in a table (all in `results/checks/repeated-words.csv`, each with its verdict). The first run
reported 29 more than the 4 of the 28 acts read before; 3 were false (a column table, "Vulpes vulpes",
"funzione pubblica pubblica") and are excluded by the rules above. The comma check does not run on
them: their models keep no comma structure.

## Limits

- Letter-level references ("lettera c) del secondo comma") are not checked.
- An article whose comma count is uncertain is set aside, so faults there are missed.
- Ordinals beyond "ventesimo" and "ultimo"/"penultimo" are not resolved.
- The deadline test cannot see amendment dates (see above).
- **References that will break later are not a published list.** Such a reference points to an
  article or comma that an amendment already published will remove when it starts. Normattiva's open
  data has no reliable record of those: the multi-version *Codici* collection stops at versions of
  2025, and the per-act multi-version export answers with a server error. What the current text
  shows is above (text not yet in force): 221 articles carry a note with a later start, 36 distinct
  notes. 5 of them remove something; 4 remove words or a period (cod. ord. militare art. 725, processo
  tributario art. 68, D.P.R. 633/1972 art. 61, L. 4/1929 art. 20). One removes commi: the repeal of
  commi 6, 7 and 8 of art. 4 of the IVA decree (D.P.R. 633/1972, by D.L. 146/2021), postponed to 1
  January 2036 by D.Lgs. 186/2025. One reference of the corpus points there: codice del Terzo settore
  art. 101, comma 8, "articolo 4, comma 7, lettera b), del decreto del Presidente della Repubblica 26
  ottobre 1972, n. 633": it will break on 1 January 2036 unless the provision is amended first (read by
  hand; not a kernel-proved list, since the comma check does not cover cited acts). One reference to a
  repealed article is made from text not yet in force: cod. ord. militare art. 2214-decies, in force
  from 1 January 2027, cites art. 859, repealed in 2019, for measures taken under it; it is not a fault.
