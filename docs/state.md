# All state law: references to dead text

This page covers every state act on Normattiva, not only the codes. The method is the one
[codes.md](codes.md) describes for the codes, run over the whole collection.

**A fault, in one line:** a reference in the text in force of a live state act whose words name an
act, article or comma that Normattiva's consolidated text shows as repealed or absent, and
that no clause around it makes deliberate (a repeal, an amendment, a saving clause, a quotation, a
transitional rule of the act that did the repealing).

**Born broken** means the cited text was already out of force on the date of the citing act: the
words named dead text the day they were written. **Broken later** means the cited text was in force
on that date, died afterwards, and no one updated the reference. The two are never added together
in the headline. The dates of the two acts do not always settle which it is: a repeal can be enacted
before the citing act and take effect after it (see "Timing").

## Scope

- Every act in Normattiva's open-data exports: the yearly exports of the text in force ("vigente")
  for 1861-2026, the "originale" exports of acts repealed in full for 1943-2026, and the collections
  (codes, decree-laws and conversion laws, DPRs, royal decrees, ratification laws, *testi unici*, and
  the acts repealed in full that Normattiva serves only in their original text). The
  counts by status are at the top of the results below.
- References are read only in the commi in force of live acts: not in repeal stubs, not in
  Normattiva's editorial notes, not in the notes the Gazzetta Ufficiale prints after an act, not in
  preambles ("Visto ...").
- A reference is judged only when its words name one act and one provision: type, date and number,
  a named code ("del TUF", "del codice civile"), or a bare number inside the act itself. A reference
  the extractor cannot pin down is set aside as unresolved and never reported.

## Results

<!-- numbers -->
Corpus: 204,770 acts (80,720 live, 121,616 repealed in full, 1,725 decree-laws lapsed unconverted, 709 listed as repealed but served as in force). 96 files of the exports were not read as XML and are left out (see Limits).

| Fault | Born broken | Broken later | Timing unknown | Total | Citing provisions | Dead provisions |
|---|--:|--:|--:|--:|--:|--:|
| cites an act repealed in full | 225 | 18,332 | 782 | 19,339 | 14,518 | 8,202 |
| cites a repealed article | 166 | 4,650 | 502 | 5,318 | 4,365 | 2,715 |
| cites an article the act never had | 0 | 0 | 25 | 25 | 24 | 22 |
| cites a repealed comma | 38 | 862 | 29 | 929 | 884 | 488 |
| cites a comma the article does not have | 0 | 0 | 172 | 172 | 165 | 122 |
| **all faults** | **429** | **23,844** | **1,510** | **25,783** | **19,539** | **11,549** |

The faults sit in 9,511 live acts. Judged references: 548,018 (414,864 to an article that is there, and to its comma where the article's commi are numbered without doubt, 91,763 to a live act as a whole).

555 of the faults cite a text whose repeal was enacted before the citing act. Read in the text in force on the citing act's date (data/state-vigenza.json), 429 were already out of force (born broken), 119 were still in force (the repeal took effect later: broken later) and 7 are left without a timing.

Reported apart, not in the headline:

| Tier | Result | References | Citing provisions |
|---|---|--:|--:|
| cured: the dead text is cited, but a clause of the law redirects the reference | cites an act repealed in full | 6,820 | 4,728 |
| cured: the dead text is cited, but a clause of the law redirects the reference | cites a repealed article | 1,202 | 967 |
| cured: the dead text is cited, but a clause of the law redirects the reference | cites a repealed comma | 74 | 73 |
| spent: the citing provision is an entry of a budget act for a year gone by, or a spending rule for named years gone by | cites an act repealed in full | 2,592 | 1,548 |
| spent: the citing provision is an entry of a budget act for a year gone by, or a spending rule for named years gone by | cites a repealed article | 844 | 768 |
| spent: the citing provision is an entry of a budget act for a year gone by, or a spending rule for named years gone by | cites an article the act never had | 2 | 2 |
| spent: the citing provision is an entry of a budget act for a year gone by, or a spending rule for named years gone by | cites a repealed comma | 39 | 37 |
| spent: the citing provision is an entry of a budget act for a year gone by, or a spending rule for named years gone by | cites a comma the article does not have | 1 | 1 |
| repeal in doubt: Normattiva marks the cited provision as repealed, but its own note leaves part of it in force, starts the repeal from an event it does not date, or says the repealing provision was struck down (data/state-repeal-reviews.json) | cites an act repealed in full | 5 | 5 |
| repeal in doubt: Normattiva marks the cited provision as repealed, but its own note leaves part of it in force, starts the repeal from an event it does not date, or says the repealing provision was struck down (data/state-repeal-reviews.json) | cites a repealed article | 29 | 28 |
| repeal in doubt: Normattiva marks the cited provision as repealed, but its own note leaves part of it in force, starts the repeal from an event it does not date, or says the repealing provision was struck down (data/state-repeal-reviews.json) | cites a repealed comma | 10 | 9 |
| lapsed: mostly deliberate references within chains of reiterated decree-laws | cites a decree-law that lapsed unconverted | 161 | 133 |
| probable: Normattiva's own data disagree with themselves | cites an act Normattiva lists as repealed but still serves as in force | 3,755 | 2,848 |
| unconfirmed: the article or comma is absent from Normattiva's text, but a reading did not confirm the reference is wrong (data/state-reviews.json) | cites a comma the article does not have | 74 | 65 |

Of the 8,096 cured references, 6,044 are covered by the plain words of their redirect clause; for 2,052 the clause sets a condition, or can be read more narrowly, and that was not checked reference by reference (data/state-cures.json).

| Read in full | References read | Confirmed | Not confirmed |
|---|--:|--:|--:|
| cites an article the act never had | 27 | 27 | 0 |
| cites a comma the article does not have | 247 | 173 | 74 |

3 of the confirmed references sit in a spent provision and are reported apart, not as faults.

| Text fault | Occurrences | Acts |
|---|--:|--:|
| impossible date | 61 | 59 |
| deadline already passed on the day the words were published | 58 | 46 |
| word written twice | 406 | 332 |

| Citation of an act by type, date and number | Citations | Citing acts | Identities cited |
|---|--:|--:|--:|
| the date is wrong: no act has that date and number, and the one act held under that number and year has another day or month | 3,623 | 2,580 | 2,521 |

Of these, 1,024 name another type than the act held there, too. For 389 the index holds one act of the cited type made on the cited day under another number, so the number may be what is wrong; for 572, one with the cited number and day in a year at most ten years off. Checked: 445,454 citations by type, date and number. Set aside, not counted: 2,062 name the date and number of an act of another type; 1,244 are written in capitals (the titles that lists of acts to repeal quote); 40 have a number whose digits run on past those read ("n. 1.350", "n. 24-10"); 450 name a number and year under which Normattiva holds no act; 150 name a year in which the collection had two series of numbers, or its supplementary series; and 15 name a decree of the President of the Council under a number the collection gives an act of another type (the Presidency numbers its internal decrees apart).

| Sample | Population (distinct references / groups) | Read | Confirmed | Wilson 95% lower bound |
|---|--:|--:|--:|--:|
| fault:act-repealed | 18,759 / 8,202 | 40 | 38 | 0.835 |
| fault:article-repealed | 5,174 / 2,715 | 40 | 40 | 0.912 |
| fault:comma-repealed | 912 / 488 | 40 | 40 | 0.912 |
| text:date | 61 / 61 | 60 | 60 | 0.940 |
| text:deadline | 58 / 58 | 58 | 58 | 0.938 |
| text:repeat | 385 / 378 | 60 | 60 | 0.940 |
| citedate:date | 3,534 / 2,521 | 60 | 59 | 0.911 |
| cured:act-repealed | 6,623 / 1,716 | 20 | 15 | 0.531 |
| cured:article-repealed | 1,182 / 526 | 20 | 15 | 0.531 |
| lapsed:act-lapsed | 161 / 126 | 30 | 7 | 0.118 |
| probable:act-repeal-listed | 3,667 / 1,111 | 20 | 20 | 0.839 |
| repeal in doubt:act-repealed | 5 / 1 | 1 | 1 | 0.207 |
| repeal in doubt:article-repealed | 29 / 16 | 16 | 16 | 0.806 |
| repeal in doubt:comma-repealed | 9 / 5 | 5 | 5 | 0.566 |
| spent:act-repealed | 2,519 / 619 | 40 | 36 | 0.769 |
| spent:article-repealed | 841 / 132 | 40 | 35 | 0.739 |
| spent:comma-repealed | 39 / 31 | 20 | 14 | 0.481 |

| Stage | Wall time |
|---|--:|
| parse (tools/state/parse.py --jobs 3, both modes) | 20 min 04 s |
| index (tools/state/index.py) | 0 min 39 s |
| references (tools/state/refs.py --jobs 4) | 2 min 11 s |
| text checks (tools/state/texts.py) | 1 min 12 s |
| cited dates (tools/state/citedates.py --jobs 4) | 2 min 33 s |
| findings (tools/state/findings.py) | 0 min 31 s |
| Lean generation (tools/state/gen_lean.py) | 0 min 12 s |
| kernel checks (lake build StateGen) | 21 min 16 s |
| axiom audit (lake env lean AuditState.lean) | 0 min 19 s |

Measured on a cloud container with 4 vCPU and 15 GB of memory. The parse time is the last full run (3 jobs); two later fixes to the reader re-read only the acts they touch, in 17 s. Downloading the exports is not timed: it depends on the Normattiva API. The largest single Lean process in the kernel checks peaked at 3.4 GB; Lake runs up to 4 at a time here.
<!-- /numbers -->

**Reported apart** are six tiers that are not counted as faults. *Cured*: the cited text is dead,
but the words of a redirect clause cover the reference ("i riferimenti al decreto legislativo n. 50
del 2016 si intendono riferiti alle corrispondenti disposizioni del codice"), so the law itself says
how to read the old words (see "Redirect clauses"). *Spent*: the reference sits in a provision that
nobody applies today, whatever it cites (see "Spent provisions"). *Repeal in doubt*: Normattiva marks
the cited provision as repealed, but the source itself leaves the repeal open (see "Repeals in
doubt"). *Lapsed*: the cited act is a decree-law that
lapsed unconverted; most such references are deliberate (a reiterated decree naming its predecessor,
a law saving the effects of lapsed decrees), and the sample shows how many are not. *Probable*:
Normattiva lists the cited act as repealed in full but still serves a text in force (a deferred
repeal), so the reference may still be good. *Unconfirmed*: the cited article or comma is absent
from Normattiva's text of the act. An absent provision is as often a feature of that text as a slip
in the law, so these two results are read in full, not sampled: every such reference is in
[`data/state-reviews.json`](../data/state-reviews.json) with its reading, and only the confirmed
ones count as faults. A reference no one has read yet stays unconfirmed. An absent article was
checked, where in doubt, against the act's original text (Normattiva's format O). An absent comma
was read against the page Normattiva serves for the article and against the citing words. The
references the reading did not confirm are of a few kinds: two commi that Normattiva prints as one,
or a comma printed after a table or after a quoted amendment (article 46 of decreto-legge 24 aprile
2014, n. 66 has a comma 6 the export does not mark); a comma of the text that an amending article
inserts, cited through the amending article; the place-holder commi of a *testo unico* published in
three versions; a bare "comma 2" that belongs to another text named nearby; a numbered point "5)"
cited as a comma.

**Spent provisions.** A reference is *spent* in two cases. The first: it sits in an annual budget
act whose years are over (a "Bilancio di previsione dello Stato", a ministry's "Stato di
previsione", an "assestamento", a "rendiconto", a law of "variazioni al bilancio"), in a comma that
speaks of that year's budget. The second: in any other act, it sits in a comma that authorises or
covers spending for named financial years, all of them gone by, and sets nothing for the years to
come ("e' autorizzata l'ulteriore spesa di lire 75 miliardi per l'anno 1988"). The dead text named
there was applied, if ever, in a year that is closed: there is nothing left to fix. The rule for a
comma is the one written for the Regions ([`tools/regions/spent.py`](../tools/regions/spent.py));
[`tools/state/apart.py`](../tools/state/apart.py) adds what a state budget act is called. The budget
laws from the one for 2017 on also carry the measures the old finance law carried, so they are read
comma by comma like any other act. This is a rule on words, and the sample shows where it is weak:
in a long comma of a finance law or a decree-law the money can be for one year while another
sentence of the same comma, the one that holds the reference, sets a rule with no year. Those rows
are marked uncertain in the verdicts.

**Repeals in doubt.** Normattiva's stub says "abrogato", but its own update note says the repeal is
not whole or not yet sure. The rule is the one used for the Regions ([regions.md](regions.md)), and
three cases are recorded in [`data/state-repeal-reviews.json`](../data/state-repeal-reviews.json),
each one read: a repeal that takes effect from an event the note does not date (the repeal "ha
effetto dalla data di emanazione degli atti del Presidente che fissano i criteri e limiti", for the
staff rules of the 1988 law on the Presidency of the Council; "Fino alla data di istituzione del
Comitato di cui all'articolo 4 resta in vigore l'articolo 3-bis", for the 2006 decree on emission
allowances); a repeal with an exception that has no end (the 2008 decree-law that exempted the
first home from the municipal property tax: its comma 4 "continua ad applicarsi" for the
municipalities of the special-statute Regions); a repeal ordered by a provision the Constitutional
Court later struck down, as the note says (the articles of the local-government code on
metropolitan cities, repealed by a decree-law of 2012: judgment 220/2013). The file has 18 such entries.
They were found by reading the notes of every repealed provision a fault names: 258 groups of notes
carry a word of exception or condition other than a calendar date; 121 tie the repeal to a condition
or keep the text applied, and were read one by one. A regional reference to one of these provisions
is reported the same way.

Not in doubt, as for the Regions, is a text that is repealed for sure and only kept applied for a
while: "e' abrogato, ma continua ad essere applicato fino alla data di entrata in vigore dei
regolamenti" (the 1992 decree on auditors, repealed in 2010; the old banking rules, repealed in
1993), or "Fino all'adozione dei provvedimenti attuativi previsti dal presente decreto, continuano a
trovare applicazione le disposizioni previgenti" (the civil protection code of 2018). The repeal
happened, so a reference to such a text points to repealed text and is a fault; most of the
awaited measures came long ago. Where the measure has not come yet, the reference still works
through the transitional rule (see Limits). The 24 texts of this kind that the reading met are
listed in the same file under "kept_applied", which the classifier does not use: 167 faults cite
them. Also not in doubt: a condition the note dates or reports as met, a saving for pending
proceedings or a closed class of cases.

Both tiers, and a wider search for redirect clauses, are the three checks first made on the regional
laws, applied to state law in December 2026. Before them this page counted 29,376 faults; 3,478 of
those are now spent, 44 are repeals in doubt and 71 are cured.

**Citing provisions** counts distinct (act, article, comma) that hold a faulty reference; **dead
provisions** counts distinct (act, article, comma) cited. The same sentence repeated in a series of
decrees (the 1963-65 ENEL transfer decrees, for example) counts once in each.

**Redirect clauses.** The extractor lists every act named in a sentence with redirect words ("si
intendono riferiti", "il richiamo si intende"). Only a reading tells whose references the sentence
redirects, so each clause is read and [`data/state-cures.json`](../data/state-cures.json) records
what its words cover: every reference to the act; some articles or one comma only; the references
of the acts it names only ("i riferimenti alla legge 26 febbraio 1987, n. 49" in the public
contracts code and its regulation); or nothing, when the act is named as the place of the
references and not as what they point to ("i riferimenti al regolamento CEE n. 543/69 contenuti
negli articoli 124 e 127 del testo unico"). A reference is cured by the first clause whose words
cover it, and is a fault when every clause that names its target was read and none covers it.

The file also holds the clauses the extractor cannot list because they name no act. A repealing act
often redirects "il rinvio alle disposizioni abrogate" as a whole; such a clause applies to the
references whose stub note names that act as the repealer. 26 are recorded: article 275 of the
local-government code (1,664 references), article 304 of the workplace-safety decree, article 354 of
the insurance code, article 214 of the TUF, article 46 of the 2015 decree on wage support, and
others. Nine clauses set a condition, or can be read more narrowly, and that was not checked
reference by reference. By far the largest is article 2115 of the military code, which redirects
only the references to provisions "riprodotti nel presente codice e nel regolamento" (1,832
references). Their references stay cured and are counted apart in the sentence under the tiers
table; in the samples they are read as uncertain, which counts as not confirmed. A clause that
redirects to "the corresponding provisions" counts as covering a reference even where no provision
corresponds.

A third group are the clauses the extractor does not list for an act because their words are not
the usual ones, or sit far from the act's name; the file marks them "added". In December 2026 they
were looked for in the whole corpus: every sentence with redirect wording that names, by year and
number, a repealed act a fault points to was listed and read. Six clauses came out of it that no
one had read, among them: "Ogni riferimento al decreto legislativo 18
maggio 2018, n. 65, e' da intendersi alle corrispondenti disposizioni di cui al decreto legislativo
4 settembre 2024, n. 138" (the cybersecurity law of 2024, 28 references); article 15 of the 2024
decree on permits for renewable energy, first read for the Regions (35 state references); "Tutti i
richiami alla soppressa Agenzia di cui al citato articolo 102 sono da intendere riferiti al
Ministero dell'interno" (the agency of the municipal secretaries, suppressed in 2010).

**Timing.** A stub note names the act that repealed a provision, and that act's date is taken as
the date of the repeal. When it is the same as or later than the citing act's date, the reference is
*broken later*. When it is earlier, the two dates do not decide: a repeal often takes effect months
after the act that orders it. The banking code of 1 September 1993 repealed the 1990 rules on bank
groups from 1 January 1994, and a law of 4 December 1993 that cites them cited text in force. For
these references [`tools/state/vigenza.py`](../tools/state/vigenza.py) downloads from Normattiva the
cited act as in force on the citing act's date and judges it with the rules used for today's text:
if the provision is already a repeal stub there, the reference is *born broken*; if it is still in
force, the reference is *broken later*. Every reading is in
[`data/state-vigenza.json`](../data/state-vigenza.json). A reference to a decree-law that had
already lapsed is born broken by its dates alone.

**Timing unknown** covers: acts repealed before 1943, which Normattiva serves only in the
"abrogati in originale" collection, without the repealing act; stub notes that name no repealing
act; articles and commi that are absent rather than repealed (the text does not say when they went,
or whether they ever were); repeals dated before the citing act that the text of that date does not
decide (the article number is not in it, or two articles share it); and citing words inside
Normattiva's amendment brackets "((...))", put there by a later act whose date the stub does not
give. The last rule keeps "broken later" honest: a 1990 law whose comma was rewritten in 2015 to
cite an act repealed in 2010 is not counted as broken later.

**The date of a cited act.** A citation names an act by type, date and number ("legge 9 agosto
1990, n. 241"). The official collection numbers the acts of a year in one series, laws, decree-laws,
legislative decrees and regulations alike (constitutional laws have a series of their own), so
number and year name one act, and a citation whose day or month is not that act's is wrong:
article 53, comma 3, of decreto legislativo 3 luglio 2017, n. 117 cites "legge 9 agosto 1990, n.
241", and act 241 of 1990 is the law of 7 August. `tools/state/citedates.py` looks up every
citation with a full date in the commi in force of live acts (and of the acts Normattiva lists as
repealed but still serves in force), read as the references above are (not
notes, not the old words an amendment replaces; a preamble Normattiva prints inside article 1 is
read, as the act's own words), and also skips annexed treaties,
agreements and contracts, whose "legge" may be the other party's. The words alone do not say which
detail is wrong, the date or the number: where the index shows it, a row says which act the
citation seems to mean, the one act of the cited type made on the cited date under another number
("number: ...") or the one with the cited number and day in a year at most ten years off ("year:
..."). That is a hint, not part of the finding. Each row of
[`results/state/cited-dates.csv`](../results/state/cited-dates.csv) carries a key built as a
finding's (see "The key"), with the act as the words give it in place of the target:
`decreto.legislativo:2017-07-03;117~art53~com3->legge:1990-08-09;241`. The 11 acts the codes cite with a wrong date
([codes.md](codes.md)) are all among the rows; the codes' other citations of that list, two with
only a wrong type and one with no date, are set aside here or not read, as below.

Set aside, and not counted: a citation whose date and number are those of an act of another type
(the types Normattiva gives the acts of the Kingdom and the names drafters gave them, regio decreto
or regio decreto-legge, decreto luogotenenziale or decreto legislativo luogotenenziale, disagree too
often to be read as faults; a citation that differs in type and date is counted); a citation in
capitals, as the repeal lists quote each act's title; a number whose digits run on past those read
("n. 1.350", "n. 24-10", "n. 1 18"); a number and year under which the index holds no act (an act
Normattiva does not hold, or a wrong number) or more than one; and the years in which the
collection kept a second series under the same numbers. Those years are found from the index, as
the years in which ten or more numbers are held by two acts: 1861-1862, 1871, 1881-1882, 1891-1910,
1943 and 1946. A citation that names the supplementary series ("parte supplementare") is set aside
in any year, and so is a decree of the President of the Council cited under a number the
collection gives an act of another type: the Presidency numbers its internal decrees in a series
of its own ("decreto del Presidente del Consiglio dei ministri 6 novembre 2015, n. 5").

**The key.** Every row of [`results/state/findings.csv`](../results/state/findings.csv) carries a
`key`, built by [`tools/state/refkey.py`](../tools/state/refkey.py) from the reference itself:

```
CITING[~annP][~artA][~comC]->TARGET[~artD[~comE]][#N]
```

`decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51~com6` is the reference of art. 15,
comma 13, of D.M. 10 settembre 2010, n. 249 to art. 51, comma 6, of l. 449/1997. The acts are written
as in the `citing` and `target` columns, the articles and commi as
[`tools/desig.py`](../tools/desig.py) shows a designation ("Art. 3-bis." is `3-bis`). Comma 01, which
an amendment put before comma 1, stays `01`. A label that is not a designation is written in lower
case ("Articolo unico" is `unico`). `~ann2` says the citing words stand in the second text annexed to
the act, by its place in the parsed act, and the act's own articles write nothing: art. 30 of a
regulation annexed to a decree is not art. 30 of the decree.

`#N` is written where the comma names the same provision more than once, and says which time the row
is, in the order of the words. Every reference the tools read as naming that provision counts,
whether or not it is a finding. One that is no finding (it is historical, or stands in a range that
holds, or was left unresolved after its act was read) is no row but keeps its place, so a `#2` can
stand without a `#1`, and the number of a row does not change when a later run judges the others
differently. A reference for which the tools read no act names no provision and is not counted.

Three things the key does not say. Where the commi of an article carry no number, it does not say
which comma: the count runs over the article, and a reference to the same provision in another comma
of that article takes part in it. It writes the target as the tools read it (the `d` and
`target_comma` columns), not which of the target's texts holds the article. And `#N` says the order
and nothing else: where a text repeats its own words, or the parsed act holds an article twice, two
rows are equal in every other column and only `#N` tells them apart.

The `id` is the row's number in one run. The Lean files name each finding by it, and it moves
whenever the findings are generated again: quote a row by its key. The key changes when an amendment
renumbers the citing article or comma or names the same provision once more in the same comma, when
a text is annexed to the citing act before the one the words stand in, and when the tools read the
comma differently (another target, one more reference found). In a shell the key goes between single
quotes: it holds `;` and `>`.

## How each finding is proved

Every reported reference is a theorem the Lean kernel checks with `decide +kernel`; the only axiom
used is `propext` ([`results/state/axioms.txt`](../results/state/axioms.txt)).

- **Articles and commi.** For each cited act, `StateGen/Targets/ShardNNN.lean` holds the act's
  article table (`parts`) and the list of every judged reference to it: the faulty ones carry their
  finding id, the ones that are fine carry id 0. The theorems state that filtering the whole list
  with the kernel's `dangling` / `toRepealed` (and `missingComma` / `toRepealedComma` for commi)
  gives exactly the list of finding ids. So the kernel proves both directions over all judged
  references: every reported reference fails, and no reference judged fine fails. A long list of
  comma references is checked in pieces of 100, citations of the same comma side by side, and the
  theorem over the whole list follows from the pieces (`ItLaw/Checks/Split.lean`): the 2007 budget
  law (legge 27 dicembre 2006, n. 296), cited by 1,314 comma references, needed 8.7 GB of memory in
  one check and needs 1.7 GB in pieces.
- **Acts.** `StateGen/ActRefs/ShardNNN.lean` lists every judged reference to another act with that
  act's status (`StateGen/Statuses.lean`), and proves that `toRepealedAct`, `toLapsedAct` and
  `toRepealListedAct` return exactly the finding ids.
- **Text faults.** `StateGen/Text/ShardNNN.lean` proves each impossible date, past deadline and
  repeated word with the same kernel definitions the codes use (`ItLaw/Checks/Text.lean`).
- **Dates of cited acts.** `StateGen/Dates/ShardNNN.lean` lists each wrong citation as two
  identities, the one its words give and the one the index holds under that number and year, with
  the definitions the codes use (`ItLaw/Checks/Identity.lean`). Theorem `oneActEach` proves that
  each pair has one number and one year (one numbering slot), and theorem `wrong` that
  `wrongDetails` gives, for every row, the details that differ: the date, and the type where it
  differs too. That the index holds one act under the number and year is the index's fact, recorded
  in the row (`hits` in [`results/state/cited-dates.csv`](../results/state/cited-dates.csv)), not
  something the kernel sees.

What the kernel does not prove is the reading: that the words name that act and that provision, that
Normattiva's table is right, that the reference is not deliberate. That is what the samples below
measure.

## How the samples were read

For each category the population is the distinct references (the same citation written twice in
one comma counts once), split into groups first: one group per dead provision (cited
act, article, comma) for references, one per act and wording for text faults. The sample is the n
groups with the smallest SHA-256 of seed, category and group, and in each group the row with the
smallest SHA-256 of seed, category and row (seed 20261210, citing acts of every date). A fix that
removes a false positive therefore replaces only that group. Each sampled row was read in full by
Claude (an AI, not a person), against the citing text and the cited act's table, and marked
confirmed, false positive or uncertain; uncertain counts as not confirmed. The verdicts, with a note
on every row that is not confirmed, are in
[`results/state/verdicts.json`](../results/state/verdicts.json), and `tools/state/verdicts.py check`
recounts them. The two results that are read in full (an absent article, an absent comma) have no
sample: their fault tier holds only what the reading confirmed, so a sample of it would confirm
itself. The "Read in full" table above gives the outcome of the reading.

The two tiers added in December 2026 have samples of their own. A spent row is confirmed when the
citing provision is an entry of a budget act, or an authorisation or cover of spending, for years
gone by and holds no rule that lasts; it is uncertain when part of the comma may still apply. A
repeal-in-doubt row is confirmed when the note does leave open the repeal of the provision the
reference names: the note is read rightly, which is not to say the provision is in force. That tier
is small, and its sample is one row for each of the 22 provisions it names.

The dates of cited acts (added in December 2026) are grouped by the identity the words give, so the
same wrong date copied from decree to decree is one group. A row is confirmed when its words, read
in their comma, are the citing act's own and name the act by a type, date and number that no act
has: the act meant, found from the subject of the citation, has another date or another number than
the words give, and the act held under that number and year is another act or the same act with
another date. The one row not confirmed of the 60 is uncertain: a decree assigning a university post,
of a kind the collection does not number, cites "decreto del Presidente della Repubblica 1° aprile
1967, n. 62", and n. 62 of 1967 is a law on new chairs. One false positive found in the reading (a
law of San Marino named in an agreement annexed to a ratification act) became the rule on annexed
agreements before the final sample was drawn; the rules on run-on numbers, the supplementary series
and the Presidency's own numbering came from reading the rows the sample is least sure of (the
oldest years, and every decree of the President of the Council), and none of them removed a row of
the final sample.

The reading went in rounds. Most false positives found in a round became a rule of the extractor,
the pipeline was run again, and the rows the new sample brought in were read; a row still in the
final sample keeps the verdict it got when it was read. The false positives left in the final
sample are in the verdicts file with their notes. A sample used this way flatters the result: the
rules were tuned on the rows that were read, so the sample ends cleaner than the population it was
drawn from. The absent commi measure the gap. Their last sample had 39 of 40 groups confirmed, and
the full reading that replaced it confirmed 123 of 163 groups (173 of 247 references), because the
false positives it found sit in provisions the sample had not drawn and its table of the cited
article could not show (see "Reported apart"). The Wilson bounds in the table are therefore the
best case, not a guarantee, and a category is only as good as its last unbiased reading. The rules
added this way: amendment attributions ("come modificato dall'articolo 14
del decreto-legge ..."), saving clauses for lapsed decrees ("restano validi gli atti ..."), quoted
replacement text running over several commi, repeal stubs of other articles, articles the citing law
itself inserts, items listed under "sono abrogati:", the Gazzetta's notes merged into the last comma,
commi that Normattiva runs together (after a replacement whose closing quote is missing, or after an
update marker "(77)"), articles of a code that Normattiva labels "149-bis." without "Art.", saving
clauses that follow the reference ("Gli atti adottati in applicazione del decreto-legge n. 902
restano validi", "i cui effetti sono stati fatti salvi"), lists of the decrees that amended a text,
the older repeal formula "rimangono abrogati:", Latin species names, old reduplications ("tratto
tratto"), blank forms, and deadlines restated by a *testo unico* that gathers earlier laws. A code
named by an act older than the code means the code in force at the time: "codice di procedura
penale" in an act before 24 October 1989 is the 1930 code, and the codes that replaced those of
1865, 1889 and 1913 (civil code and civil procedure 1942, penal code and penal procedure 1931) are
set aside as unresolved when an older act names them, because Normattiva does not serve the older
codes.

## Limits

- Only judged references are checked. Unresolved references, references inside deliberate clauses
  (set aside as "historical"), and references inside a range whose other articles are there ("articoli
  da 3 a 20") are not faults here, so the counts are lower bounds.
- The consolidated text is Normattiva's. An article Normattiva lost, or a repeal it recorded wrongly,
  is reported as it shows; that is what the "probable" tier and the absent-provision rows' read rate
  are for.
- Texts of 1950s-1960s acts were digitised from paper; an impossible date or a doubled word there may
  be a digitisation slip rather than an error in the Gazzetta. The text faults are faults of the text
  Normattiva publishes.
- A word written twice is reported as the text shows it. At least 13 of the 406 are not slips:
  "mano mano" is an idiom (4), and a table printed as text in columns side by side puts the last
  word of one column next to the same word in the next (legge 29 dicembre 1994, n. 747; legge 3
  febbraio 1997, n. 31; decreto ministeriale 5 giugno 1991, n. 353: 9 in all). The sample of 60 did
  not draw any of them.
- Timing is dated by acts, not by the day each comma took its current words (see "Timing unknown").
  The citing act's date is the date it bears, not the day it was published or came into force: a
  repeal that took effect between the two is read as still in force.
- A reference that was born broken is not always a slip. A law can name a repealed text on purpose
  without any of the clauses the extractor knows (a tax rule for past years, a pension computed
  under the old law). The fault says the words name dead text, not that the legislator erred.
- The "spent" tier is a rule on words, checked by sample: a comma that pays for one year and also
  sets a rule with no year can be in it (15 of the 100 rows read were not confirmed, 13 of them
  uncertain and two wrong; see "Spent provisions"), so a few references that still matter are
  reported apart and not as faults. The count of faults is a floor.
- "Repealed" means Normattiva shows the provision as repealed. A reference may still work through a
  transitional rule: 167 faults cite a text that is repealed but kept applied until a measure the
  source does not date (see "Repeals in doubt"). Where that measure has not come, the reference is
  not yet broken in practice.
- A comma is judged missing or repealed only where the cited article's commi are numbered from 1
  and no number is used twice. Elsewhere a reference to a comma counts as fine once its article is
  there, so "judged fine" does not mean every cited comma was found.
- An article numbered "01", put before article 1 by a later act, takes the designation of article
  1. Where one of the two is repealed and the other is not, the pair is read as live (decreto-legge
  23 giugno 1995, n. 244: its article 1 is repealed, its article 01 is not).
- What a redirect clause covers is a reading of its words, by Claude, not a ruling. The clauses that
  name no act were searched in the repealing acts dated 1958 or later; 253 faults have an older
  repealer that was not searched, and 85 have a stub note that names none. A clause in a third act,
  neither the repealer nor one that names the dead act, is not found. A clause that was itself
  repealed later is not applied (article 184 of the privacy code of 2003: 133 faults). Among the
  clauses that name a dead act without the extractor listing them, those for acts with eight or
  more faulty references were read in full; for the other acts only the sentences found by their
  wording were read (a word for the reference, then "si intendono" or the like, with the act's year
  and number in between). On a new run, a clause the extractor lists and no one has read keeps its
  references cured, and a test names it.
- The corpus is what Normattiva's export delivers. A second download of the 166 yearly exports
  (10 December 2026) returned the same count for every year but 2026, which has one act more,
  published since; its folders and those of the collections name 204,773 identifiers, against the
  204,770 acts of this run (the new act and the two base64 acts below). The export counts 17 acts
  it does not deliver. Four are on the website and in no ZIP: legge 23 dicembre 1998, n. 454,
  decreto del Presidente della Repubblica 30 giugno 2000, n. 230 (the prison regulation), decreto
  del Presidente del Consiglio dei ministri 14 ottobre 2026, n. 223 and decreto 21 ottobre 2026,
  n. 224. They are not in the corpus: a reference to them is set aside as outside the corpus, never
  reported as a fault, and their own references are not read. The other 13 are counted in 1939
  (four) and in February to June 1940 (nine), where the numbering has gaps the website cannot show
  either (numbers 2245-2248 of 1939, 559-567 of 1940). `tools/fetch_state.py --check` lists the
  windows where the server's count and the files differ. The count of a window is not a count of
  acts either: an act dated on the first day after a window is delivered by both windows (169 acts
  in that download), and the index keeps it once.
- One identifier can name several acts. Until 1912 the supplementary series of the royal decrees
  reused the numbers of the main one, and Normattiva gives both acts the same type, date, number
  and URN: 337 identifiers are shared by 687 acts in the yearly exports. The index keeps one text
  for each identifier, the first in the export's order (the main-series act in about three cases
  out of four), so 350 texts are not in the corpus, 149 of them in force. In 187 of the 337 the
  acts do not share a status, and a reference to the identifier is judged against the text kept.
  Outside three repeal lists, 151 links in 142 other acts point to such an identifier; four of
  them are published faults, and in all four the text kept is the act the words name:
  `regio.decreto:1902-03-27;81~ann2~art30->regio.decreto:1902-01-30;29`,
  `regio.decreto:1905-09-28;358~art2->regio.decreto:1905-01-22;38`,
  `legge:1906-07-19;367~ann2~art37->regio.decreto:1902-01-26;22` and
  `regio.decreto:1907-06-30;667~ann2~art86->regio.decreto:1905-02-26;71`.
- 96 files of the exports were not read in the run these results come from. A download of 10
  December 2026 shows what they are. 25 of them hold their XML as base64 text (22 acts; decreto legislativo 25 settembre 2026, n. 186 and decreto-legge 16
  ottobre 2026, n. 185 are in no other file). The reader now decodes them, but the results on this
  page were not regenerated: those two acts enter at the next full run. The other 71 are members of
  the royal decrees collection cut at 1 MiB; the yearly exports hold all 71 acts whole, and the
  index reads the yearly export first.
- A wrong date of a cited act is judged against the index, so it rests on one premise: that the
  collection numbers a year's acts in one series. The years in which the index shows a second
  series are set aside; where it holds a second series only in part (the supplementary series of
  the royal decrees, whose acts it holds in some years only, see below), a citation of an act of that series that the index does not hold, and that does not say
  "parte supplementare", is reported against the main-series act under its number. 78 of the
  3,623 rows cite an act of 1912 or earlier; the sample drew two and confirmed both.
- A row says which detail is wrong only in the sense of the kernel's check: the date, and the type
  where it differs too. The number may be the detail that is wrong instead (the row's hint, where
  the index gives one, says so), or the citation may be a slip of the digitisation of the
  Gazzetta. Either way the words name an act that does not exist.
- The act held under the number is taken as the collection's. In two rows it is an ordinanza or
  a decreto ministeriale (both of 1987), types the series rarely holds, so there the premise that
  it is the act under that number rests on Normattiva's record alone.
- Regional law is not covered yet, and neither is the date of an act a regional law cites.

## Reproduce

```
python3 -I tools/fetch_state.py --years 1861-2026          # yearly exports (vigente)
python3 -I tools/fetch_state.py --mode O3 --years 1943-2026  # repealed in full, original text
python3 -I tools/fetch_collections.py                     # the collections
python3 -I tools/fetch_state.py --check                    # windows that hold fewer acts than the server counted
python3 -I tools/state/parse.py --jobs 4
python3 -I tools/state/parse.py --mode O3 --jobs 4
python3 -I tools/state/index.py
python3 -I tools/state/refs.py --jobs 4
python3 -I tools/state/texts.py --jobs 4
python3 -I tools/state/citedates.py --jobs 4                # the date of every act cited by type, date and number
python3 -I tools/state/findings.py
python3 -I tools/state/vigenza.py                          # repeals dated before the citing act: the text in force on its date
python3 -I tools/state/findings.py                         # again, with those readings (data/state-vigenza.json)
python3 -I tools/state/gen_lean.py
lake build StateGen                                        # not in `lake build`: about 106,000 kernel checks
lake env lean AuditState.lean > results/state/axioms.txt
python3 -I tools/state/report.py --write
```
