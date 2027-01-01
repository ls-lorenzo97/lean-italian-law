# All state law: references to dead text

This page covers every state act on Normattiva, not only the codes. The method is the one
[codes.md](codes.md) describes for the codes, run over the whole collection.

**A fault, in one line:** a reference in the text in force of a live state act whose words name an
act, article or comma that Normattiva's consolidated text shows as repealed or absent, and
that no clause around it makes deliberate (a repeal, an amendment, a saving clause, a quotation, a
transitional rule of the act that did the repealing).

**A fault is not always an error to fix.** The kernel proves that the words name dead text. Whether
anyone should change them is another question: the citing rule may have spent its effect (a
deadline gone by, a one-off measure, a closed set of past cases). Where the words of the rule say so,
the reference is reported apart as *expired* (see "Expired provisions"). A sample read against the
text in force puts the errors to fix at about 12,000 references, a little less than half of what is
left in the fault tier: see "Which faults are errors to fix" for the count and its interval. The
count is on the low side: references that entered the tier after the sample was drawn are not in it.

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
- The Constitution, which no export of acts holds, is a cited act too: its 139 articles, from the model of the
  codes (tools/akn.py). Five of them were repealed by the constitutional law 18 October 2001, n. 3 (artt. 115, 124,
  128, 129 and 130), and many statutes and laws still send to them. Its commi have no number in the source, so
  none is judged. "Costituzione" is read by the words around it: of the International Labour Organization or of
  another state it is another act, in the text of a treaty or of an act of the Universal Postal Union it is the
  Italian one only where the words say so, an article with paragraphs ("articolo 31, paragrafo 2") is not its own, and
  "la costituzione di parte civile" or a heading "(Costituzione)" is no act, also where Normattiva links it.
  The transitional provisions, which have numbers of their own, are not judged.
- "Statuto" names an act where it is the statute of a Region (`tools/state/statutes.py`): with the Region's name
  ("Statuto speciale per la Sardegna", l.cost. 3/1948), or alone in the rules that apply one ("Norme di
  attuazione dello statuto speciale per ..."). For Trentino-Alto Adige an act before 20 November 1972 means the
  statute of 1948, which Normattiva still gives as in force, and a later one means the testo unico of 1972. The
  article of a body's statute is outside the corpus. "Del proprio statuto" is the Region's only where the
  sentence begins with the Region.
- References are read only in the commi in force of live acts: not in repeal stubs, not in
  Normattiva's editorial notes, not in the notes the Gazzetta Ufficiale prints after an act, not in
  preambles ("Visto ...").
- What stands twice is read once ([#10](https://github.com/ls-lorenzo97/lean-italian-law/issues/10)): a run
  of commi that the export prints again right after itself (D.P.R. 315/1997, artt. 2 and 6;
  tools/copies.py), and an act named by a short name and then by its full one, with a link on each
  ("Codice dei contratti pubblici, di cui al decreto legislativo 12 aprile 2006, n. 163";
  tools/state/refs.py). Two versions of an article whose words differ both stay (d.lgs. 259/2003,
  art. 11): the export does not say which one is in force.
- Signs that Normattiva sends in another code than the text's are put right as the model is written
  (tools/signs.py): the "°" of "legge 1° marzo 1986, n. 64" in 719 acts, mostly of 1987-1997, and the marks of
  windows-1252 ("dell’art. 115", "articolo 114–terdecies") in 22, mostly of 2003-2011. As they came, the words
  named no act, or another article.
- A reference is judged only when its words name one act and one provision: type, date and number,
  a named code ("del TUF", "del codice civile"), or a bare number inside the act itself. A reference
  the extractor cannot pin down is set aside as unresolved and never reported.

## Results

<!-- numbers -->
Corpus: 204,770 acts (80,701 live, 122,010 repealed in full, 1,735 decree-laws lapsed unconverted, 324 listed as repealed but served as in force). 96 files of the exports were not read as XML and are left out (see Limits).

| Fault | Born broken | Broken later | Timing unknown | Total | Citing provisions | Dead provisions |
|---|--:|--:|--:|--:|--:|--:|
| cites an act repealed in full | 275 | 18,618 | 1,708 | 20,601 | 14,717 | 9,875 |
| cites a repealed article | 189 | 5,597 | 628 | 6,414 | 5,069 | 3,297 |
| cites an article the act never had | 0 | 0 | 24 | 24 | 23 | 24 |
| cites a repealed comma | 60 | 1,135 | 62 | 1,257 | 1,062 | 680 |
| cites a comma the article does not have | 0 | 0 | 214 | 214 | 194 | 153 |
| **all faults** | **524** | **25,350** | **2,636** | **28,510** | **20,491** | **14,029** |

The faults sit in 8,078 live acts. Judged references: 591,869 (464,603 to an article that is there, and to its comma where the article's commi are numbered without doubt, 80,110 to a live act as a whole).

625 of the faults cite a text whose repeal was enacted before the citing act. Read in the text in force on the citing act's date (data/state-vigenza.json), 507 were already out of force (born broken), 112 were still in force (the repeal took effect later: broken later) and 6 are left without a timing.

452 of the faults cite a text that Normattiva still serves as in force, though the day a clause put its repeal off to has come: the clause and the day are in data/state-put-off-repeals.json, read by Claude (AI). 56 more cite an act that Normattiva lists as repealed and still serves as in force: the clause that ended it is in the same file.

Reported apart, not in the headline:

| Tier | Result | References | Citing provisions |
|---|---|--:|--:|
| cured: the dead text is cited, but a clause of the law redirects the reference | cites an act repealed in full | 7,078 | 5,413 |
| cured: the dead text is cited, but a clause of the law redirects the reference | cites a repealed article | 1,588 | 1,244 |
| cured: the dead text is cited, but a clause of the law redirects the reference | cites a repealed comma | 145 | 122 |
| cured: the dead text is cited, but a clause of the law redirects the reference | cites a comma the article does not have | 49 | 45 |
| spent: the citing provision is an entry of a budget act for a year gone by, or a spending rule for named years gone by | cites an act repealed in full | 2,706 | 1,663 |
| spent: the citing provision is an entry of a budget act for a year gone by, or a spending rule for named years gone by | cites a repealed article | 968 | 800 |
| spent: the citing provision is an entry of a budget act for a year gone by, or a spending rule for named years gone by | cites an article the act never had | 2 | 2 |
| spent: the citing provision is an entry of a budget act for a year gone by, or a spending rule for named years gone by | cites a repealed comma | 51 | 44 |
| spent: the citing provision is an entry of a budget act for a year gone by, or a spending rule for named years gone by | cites a comma the article does not have | 1 | 1 |
| expired: the sentence that holds the reference has run its course by its own words: an act about one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement for years gone by, or a rule for named years gone by, where a reading says that it has nothing left to do (data/state-expired-reviews.json) | cites an act repealed in full | 3,800 | 3,161 |
| expired: the sentence that holds the reference has run its course by its own words: an act about one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement for years gone by, or a rule for named years gone by, where a reading says that it has nothing left to do (data/state-expired-reviews.json) | cites a repealed article | 429 | 376 |
| expired: the sentence that holds the reference has run its course by its own words: an act about one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement for years gone by, or a rule for named years gone by, where a reading says that it has nothing left to do (data/state-expired-reviews.json) | cites an article the act never had | 5 | 5 |
| expired: the sentence that holds the reference has run its course by its own words: an act about one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement for years gone by, or a rule for named years gone by, where a reading says that it has nothing left to do (data/state-expired-reviews.json) | cites a repealed comma | 142 | 114 |
| expired: the sentence that holds the reference has run its course by its own words: an act about one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement for years gone by, or a rule for named years gone by, where a reading says that it has nothing left to do (data/state-expired-reviews.json) | cites a comma the article does not have | 7 | 7 |
| repeal in doubt: Normattiva marks the cited provision as repealed, but its own note leaves part of it in force, starts the repeal from an event it does not date, or says the repealing provision was struck down (data/state-repeal-reviews.json) | cites an act repealed in full | 9 | 9 |
| repeal in doubt: Normattiva marks the cited provision as repealed, but its own note leaves part of it in force, starts the repeal from an event it does not date, or says the repealing provision was struck down (data/state-repeal-reviews.json) | cites a repealed article | 32 | 31 |
| repeal in doubt: Normattiva marks the cited provision as repealed, but its own note leaves part of it in force, starts the repeal from an event it does not date, or says the repealing provision was struck down (data/state-repeal-reviews.json) | cites a repealed comma | 11 | 10 |
| lapsed: mostly deliberate references within chains of reiterated decree-laws | cites a decree-law that lapsed unconverted | 176 | 140 |
| probable: Normattiva's own data disagree with themselves | cites an act Normattiva lists as repealed but still serves as in force | 1,318 | 842 |
| unconfirmed: the article or comma is absent from Normattiva's text, but a reading did not confirm the reference is wrong (data/state-reviews.json) | cites an article the act never had | 1 | 1 |
| unconfirmed: the article or comma is absent from Normattiva's text, but a reading did not confirm the reference is wrong (data/state-reviews.json) | cites a comma the article does not have | 128 | 86 |

Of the 8,860 cured references, 6,331 are covered by the plain words of their redirect clause; for 2,529 the clause sets a condition, or can be read more narrowly, and that was not checked reference by reference (data/state-cures.json).

| Read in full | References read | Confirmed | Not confirmed |
|---|--:|--:|--:|
| cites an article the act never had | 32 | 31 | 1 |
| cites a comma the article does not have | 399 | 271 | 128 |

Of the confirmed references 15 sit in a spent or expired provision and 49 are redirected by a clause of the law: they are reported apart, not as faults.

Dates (tools/state/dates.py): 309 of the 19,990 faults whose target names an article have a reading (data/state-dates.jsonl): 243 asked Normattiva's article pages, and 214 of them have the day the cited provision ended; 66 asked no page, and say why. 40 more readings are of references reported apart. 623 of the 19,990 name an article the tools placed in no text of its act: 452 `annexed`, 61 `ambiguous`, 59 `unknown`, 51 `missing` (see "Dates").

2,759 references are timed by the day a reading says the cited text ended, not by the date of the act today's note names: every reference to a provision takes the day a reading of one of them gives. 89 of them have no timing all the same: their words were put in by a later act, or the text has no note of a repeal. In 165 that day comes before the note's date: an earlier repeal, or one with effect from an earlier day. 4 of these were born broken, which the note's date does not show: the text was gone when the citing act was made.

| Text fault | Occurrences | Acts |
|---|--:|--:|
| impossible date | 60 | 58 |
| deadline already passed on the day the words were published | 62 | 48 |
| word written twice | 439 | 359 |
| group of words written twice | 244 | 205 |

| Citation of an act by type, date and number | Citations | Citing acts | Identities cited |
|---|--:|--:|--:|
| the date is wrong: no act has that date and number, and the one act held under that number and year has another day or month | 3,796 | 2,689 | 2,658 |
| there is no such act: the number is beyond the last of its year, or no act of that type was numbered in that year | 215 | 205 | 194 |

Of the citations of an act that does not exist, 133 have a number beyond the last of its year and 82 a year without acts of that type. For 168 the index holds one act that the words seem to mean: the same type and date and a number one digit away, or the same number and day in a year one digit away or at most ten years off.

Of the wrong dates, 1,057 name another type than the act held there, too. For 400 the index holds one act of the cited type made on the cited day under another number, so the number may be what is wrong; for 603, one with the cited number and day in a year at most ten years off. Checked: 458,023 citations by type, date and number. Set aside, not counted: 2,547 name the date and number of an act of another type; 2,049 are written in capitals (the titles that lists of acts to repeal quote); 48 have a number whose digits run on past those read ("n. 1.350", "n. 24-10"); 264 name a number and year under which Normattiva holds no act, which alone does not show that there is none (an act of the States before 1861, a number Normattiva's exports lack, a year held in part, a decree of the Italian Social Republic, the number of a ministry's register); 178 name a year in which the collection had two series of numbers, or its supplementary series; and 25 name a decree of the President of the Council, or a "decreto presidenziale", under a number the collection gives an act of another type (the Presidency numbers its internal decrees apart).

| Sample | Population (distinct references / groups) | Read | Confirmed | Wilson 95% lower bound |
|---|--:|--:|--:|--:|
| fault:act-repealed | 19,923 / 9,875 | 40 | 37 | 0.801 |
| fault:article-repealed | 6,245 / 3,297 | 40 | 40 | 0.912 |
| fault:comma-repealed | 1,240 / 680 | 40 | 39 | 0.871 |
| text:date | 60 / 60 | 60 | 60 | 0.940 |
| text:deadline | 62 / 61 | 61 | 61 | 0.941 |
| text:repeat | 418 / 410 | 60 | 60 | 0.940 |
| text:repeat-group | 234 / 229 | 229 | 224 | 0.950 |
| citedate:date | 3,701 / 2,658 | 60 | 59 | 0.911 |
| citedate:no act | 214 / 194 | 194 | 176 | 0.858 |
| cured:act-repealed | 6,875 / 2,085 | 20 | 16 | 0.584 |
| cured:article-repealed | 1,567 / 665 | 20 | 16 | 0.584 |
| expired:act-repealed | 3,776 / 952 | 40 | 39 | 0.871 |
| expired:article-repealed | 423 / 283 | 40 | 39 | 0.871 |
| expired:comma-repealed | 135 / 96 | 40 | 40 | 0.912 |
| lapsed:act-lapsed | 175 / 134 | 30 | 8 | 0.142 |
| probable:act-repeal-listed | 1,305 / 409 | 20 | 20 | 0.839 |
| repeal in doubt:act-repealed | 9 / 1 | 1 | 1 | 0.207 |
| repeal in doubt:article-repealed | 32 / 18 | 18 | 18 | 0.824 |
| repeal in doubt:comma-repealed | 10 / 5 | 5 | 5 | 0.566 |
| spent:act-repealed | 2,667 / 688 | 40 | 36 | 0.769 |
| spent:article-repealed | 953 / 150 | 40 | 34 | 0.709 |
| spent:comma-repealed | 49 / 40 | 20 | 14 | 0.481 |
| expired, held out (the groups none of whose rows was read before) | 1,129 / 592 | 30 | 30 | 0.886 |

Read in an earlier round and no longer in a sample, as a change of the rules took the row out of the tier or out of the sample (kept in results/state/verdicts.json under "read_before"): citedate:date 3 (3 confirmed); citedate:no act 1 (1 confirmed); cured:act-repealed 7 (4 confirmed, 3 uncertain); cured:article-repealed 9 (5 confirmed, 4 uncertain); expired:act-repealed 27 (27 confirmed); expired:article-repealed 39 (36 confirmed, 2 false positives, 1 uncertain); expired:comma-repealed 32 (23 confirmed, 2 false positives, 7 uncertain); fault:act-repealed 14 (14 confirmed); fault:article-repealed 19 (19 confirmed); fault:comma-repealed 22 (20 confirmed, 2 false positives); lapsed:act-lapsed 4 (1 confirmed, 3 false positives); probable:act-repeal-listed 17 (13 confirmed, 4 uncertain); repeal in doubt:act-repealed 1 (1 confirmed); spent:act-repealed 7 (7 confirmed); spent:article-repealed 9 (9 confirmed); spent:comma-repealed 3 (3 confirmed); text:date 1 (1 confirmed); text:deadline 2 (2 confirmed); text:repeat 4 (4 confirmed). Read in an earlier held-out round of the expired tier, drawn again with a new seed: 36 (35 confirmed, 1 uncertain).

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

**Reported apart** are seven tiers that are not counted as faults. *Cured*: the cited text is dead,
but the words of a redirect clause cover the reference ("i riferimenti al decreto legislativo n. 50
del 2016 si intendono riferiti alle corrispondenti disposizioni del codice"), so the law itself says
how to read the old words (see "Redirect clauses"). *Spent*: the reference sits in a provision that
nobody applies today, whatever it cites (see "Spent provisions"). *Expired*: the sentence that holds
the reference has run its course by its own words (see "Expired provisions"). *Repeal in doubt*: Normattiva marks
the cited provision as repealed, but the source itself leaves the repeal open (see "Repeals in
doubt"). *Lapsed*: the cited act is a decree-law that
lapsed unconverted; most such references are deliberate (a reiterated decree naming its predecessor,
a law saving the effects of lapsed decrees), and the sample shows how many are not. *Probable*:
Normattiva lists the cited act as repealed in full but still serves a text in force (a deferred
repeal), so the reference may still be good. Where Claude read what ends the act, the reference is
judged like any other (see "Acts listed as repealed, with a text still served"). *Unconfirmed*: the
cited article or comma is absent from Normattiva's text of the act. An absent provision is as often a feature of that text as a slip
in the law, so these two results are read in full, not sampled: every such reference is in
[`data/state-reviews.json`](../data/state-reviews.json) with its reading, and only the confirmed
ones count as faults, unless a clause redirects them. A reference no one has read yet stays
unconfirmed. An absent article was checked, where in doubt, against the act's original text
(Normattiva's format O). An absent comma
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

**Expired provisions.** A reference is *expired* when the sentence that holds it has run its course
by its own words. The sentence is the one of the citing comma around the words of the reference: a
comma of a finance law can set a deadline in one sentence and a lasting rule in the next. Five
patterns, tried in this order ([`tools/state/apart.py`](../tools/state/apart.py)); the last only
proposes a sentence, and a reading of it decides:

- *One case.* The title of the act says it deals with one case: the transfer of a company to ENEL
  (1963-1965), a transfer of land under the land reform, a municipality rebuilt, merged or joined to
  another, a declaration of public utility, a detailed plan of expropriation, an urgent occupation,
  the running of a census. The rule reads the title only, not a date; every act it matches today
  was made between 1923 and 1986.
- *A term gone by.* The sentence sets an end, and the end has passed: "entro sei mesi dalla data di
  entrata in vigore del presente decreto" (counted from the act's own date, but not from the entry
  into force of "il presente comma" or "la presente disposizione", which may have been put in the act
  later), "fino al 31 dicembre 1959", "limitatamente all'anno 1986". Not when the sentence also says
  the rule lasts ("a decorrere da", "a regime", "ogni anno", "per gli anni successivi"). Not when the
  sentence names a regulation or a decree and the making of one ("adottare", "adozione", "emanare"),
  unless it delegates: a term for making a regulation does not end the power to make it, and the
  rule leaves out every sentence with both words, whatever they refer to, so "del presente decreto"
  and a "piano adottato" in the same sentence are enough (a delegation is different: its term ends
  it). And not when a date of the sentence marks a class of cases rather than an end: a participle
  that names the cases, six words or fewer before the date ("i docenti ... rientrati in Italia entro
  il 31 dicembre 2019", "le imprese che si sono costituite entro il 10 giugno 1988", "le infrazioni
  commesse fino al", "le successioni aperte entro"), however old the class. A participle in the
  passive of the present or the future ("le domande sono presentate entro") sets a term, not a
  class, and an auxiliary or a modal verb between the participle and the date ("i notai in esercizio
  sono ammessi sino al") makes the date the verb's; another verb does not ("piani adottati dalla
  Regione, sottopone al CIPE entro il 31 dicembre 1981"). A noun is no participle ("richiesta",
  "prodotti"). These are misses on the safe side: a rule that names a class and has run its course
  anyway stays in the fault tier.
- *A closed class.* The sentence is about the people in service, in office, hired or retired at a
  date, or about a period between two dates, fifty years ago or more: "il personale ... in servizio
  alla data di entrata in vigore della presente legge", in a law of 1958.
- *Past years.* An act made before the 1993 reform of public employment carries a staff agreement
  for a period that has ended: "accordo sindacale, per il triennio 1985-1987". Not for the staff the
  reform left under public law (the police, the armed forces, the magistrates, the diplomats, the
  prefects), whose agreements stayed acts of law: a later one need not end an earlier one.
- *Years gone by.* The sentence sets its rule for named years, and the last of them is over: "Per
  l'anno 2007 non si applicano le disposizioni di cui al comma 2 dell'articolo 22 del decreto-legge 4
  luglio 2006, n. 223". Not when it says that the rule goes on ("per l'anno 1950 e successivi"). The
  years of a title in brackets or quotation marks are those of the act cited, and do not count; the
  years in words that a later act put in, between "((" and "))", do. A year does not always end a
  rule: "a decorrere dall'anno 2019" can stand beside it, 1974 can be the day by which a diploma was
  given, and 2009 the measure of a limit that stays. So Claude (an AI) read each of the 824 sentences
  that it proposes: 725 have nothing left to do, 73 order something that goes on, and 26 can be read
  in both ways. Only the first are set apart. The readings are in
  [`data/state-expired-reviews.json`](../data/state-expired-reviews.json), each with its sentence and,
  where the reference stays a fault, the reason. A reading holds for its place in the act and for the
  words it was made on: a new sentence stays a fault until someone reads it, and
  tools/state/findings.py prints it.

The first four patterns are the ones the readings of the sample in "Which faults are errors to fix" found.
The rules were written on 70 rows that a first version of them moved, each read
([`data/state-expired-tuning.json`](../data/state-expired-tuning.json)): 65 had run their course and
5 had not, and the rules were narrowed until none of the 5 is moved (a test holds them in the fault
tier); 51 of the 65 are moved now. They were checked against that sample's 200 rows: they take 32 of
them out of the fault tier and none of its 93 confirmed ones. 62 of its 89 spent rules stay, because
the four rules as written do not catch them. Like the spent tier, they are rules on words, checked by
sample (see "How the samples were read"). The tier came after that sample was read: before it this
page counted 25,783 faults, and the four rules set 2,965 of those apart. The fifth came on 1 January
2027, for 833 faults. It takes six more of the sample's 200 rows out of the fault tier, all read as
false positives a fortnight before (four spent rules and two names of a decree-law misread), and
again none of the confirmed ones.

**Repeals put off to a later day.** A law can order a repeal without saying the day: "Dal primo giorno del
sesto mese successivo alla data di entrata in vigore del regolamento di cui all'articolo 17, comma 13, sono
abrogati: [...] b) la legge 26 febbraio 1987, n. 49". Normattiva writes the clause in a note under the text
and goes on serving the text as in force after the regolamento is made. Claude (AI) read such clauses, looked
for the act each one waits for, and recorded the day in
[`data/state-put-off-repeals.json`](../data/state-put-off-repeals.json), with the words of the clause and the
page that gives the day. The tools then treat the text as they treat any repealed one
([`tools/state/putoff.py`](../tools/state/putoff.py)): a reference to it is judged as such, and the
references that the repealed text itself makes are no longer read. In the results the note of such a text ends with the name
of that file. The day, and not the date of the act that orders the repeal, says whether a reference was born
broken. The same file lists the clauses read and not applied, with the reason: the day has not come, no page
read gives it, or the clause was itself repealed first. `python3 -I tools/state/putoff.py` lists the
clauses nobody has read yet: 326 at the last run, many of which end only some words or some cases.

**Acts listed as repealed, with a text still served.** Normattiva publishes the original text of the acts it
holds repealed in full. Some of the acts in that list are served among the acts in force too, so its data
disagree with themselves, and a reference to them is only "probable". The references judged here name 49 such
acts, and Claude (AI) looked for the clause that ends each one. Seven had ended. In five of them Normattiva marks
nearly every article as repealed, as in the text on cultural heritage of 1999 (d.lgs. 490/1999), which article 184
of the code of 2004 repealed. A note under the text of the rules on vocational schools of 2010 (d.P.R. 87/2010) says
that they are repealed from the school year 2022/2023. Nothing in the text of the decree on air navigation of
1923 (r.d. 2207/1923) says that article 1329 of the code of navigation repealed it. All seven are now treated as
repealed from the day of the clause. 22 are in force: no act in the data orders the repeal of the whole act, or
the decree it waits for has not been made. The other 20 end when the new tax codes and the reform on disability
take effect, on 1 January 2027 (one, on materials for drinking water, on 31 December 2026): the texts read here
are of early December 2026, and the references to these acts stay "probable", with the result `act-repeal-listed`
in [`results/citations/`](../results/citations/). The readings of the other 29 are in the same file, under "listed"
and "left".

**The tax codes of 1 January 2027.** Eight codes ("testi unici") that gather the tax laws apply from 1 January 2027, and
from that day repeal what they gather: d.lgs. 173/2024 (penalties), 174/2024 (minor taxes), 175/2024 (tax courts), 33/2025
(collection), 123/2025 (registration tax and others), 10/2026 (VAT), 117/2026 (income taxes) and 141/2026 (returns and
assessment). They end d.P.R. 917/1986 (arts. 1-191), d.P.R. 602/1973, d.lgs. 546/1992 and d.lgs. 471/1997, most of d.P.R. 633/1972 and
d.P.R. 600/1973, and many single articles. Each says that references to what it repeals are to be read as references to its own
articles, so most of the references to the old acts will be cured, not broken. Nothing of this is in the results: the texts read
here are of 9 and 10 December 2026, when the old acts were in force. On 1 January 2027 Normattiva already showed d.P.R.
917/1986 and d.P.R. 602/1973 as repealed, but did not yet have the words of the budget law for 2027 (l. 242/2026), which changes many acts from the same day. The
texts will be downloaded again when it has them.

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

The same holds for a provision that is absent rather than repealed, once a reading has confirmed
that the act does not have it (`data/state-reviews.json`). A renumbered act is the usual case:
d.lgs. 12 dicembre 2003, n. 344 gave the income tax code new numbers and redirects the references to
the old ones, so d.lgs. 507/1993, which cites "art. 67, comma 2" of the code for the rates of
depreciation, still points to a rule, today in article 102. Until December 2026 the clauses were
asked only about repealed provisions (#38); asked about the confirmed absent ones too, they cover 35
references, 27 of them to that code, 32 of which had been counted as faults. Two references are read
by themselves: a comma of 2015 in d.lgs. 471/1997, an act older than the clause, cites the new
numbers, and a decree-law of 1993 cites a comma that was replaced before the clause.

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
the date of the repeal. An act can be emptied by several repeals, one article at a time, so for an
article of a repealed act the note is that article's own, and the act's where the article is in none
of its texts, where its note names no act, or where an older act repealed the whole act (d.P.R.
554/1999 repealed r.d. 422/1923, and d.P.R. 327/2001 its article 32 again) (#54). A note that says
that an act "ha confermato l'abrogazione" does not decide the timing: the repeal may be older. When the
date of the repeal is the same as or later than the citing act's date, the reference is
*broken later*. When it is earlier, the two dates do not decide: a repeal often takes effect months
after the act that orders it. The banking code of 1 September 1993 repealed the 1990 rules on bank
groups from 1 January 1994, and a law of 4 December 1993 that cites them cited text in force. For
these references [`tools/state/vigenza.py`](../tools/state/vigenza.py) downloads from Normattiva the
cited act as in force on the citing act's date and judges it with the rules used for today's text:
if the provision is already a repeal stub there, the reference is *born broken*; if it is still in
force, the reference is *broken later*. Every reading is in
[`data/state-vigenza.json`](../data/state-vigenza.json). A reference to a decree-law that had
already lapsed is born broken by its dates alone.

Where the commi of an article were repealed by different acts, each comma has a line of its own. A
reference to one comma takes the act its line names, and a reference to the whole article the act of
the last repeal.

Today's note names the last act that repealed a provision, and an earlier repeal is not in it. Art. 7
of l. 1 marzo 1986, n. 64 carries the note of d.l. 22 giugno 2012, n. 83, which repealed the whole
law, and Normattiva's page of the article shows it suppressed by l. 19 dicembre 1992, n. 488 from 1 May
1993: d.l. 1 ottobre 1996, n. 510 cited it when it was gone
(`decreto.legge:1996-10-01;510~art4~com12->legge:1986-03-01;64~art7`). So where a reading gives the
day the cited provision ended (`target_ended`, see "Dates"), that day is judged and not the note's date
(#9): the reference is *born broken* if the provision was gone on the citing act's date, and *broken
later* if it ended after it. The day also settles a repeal that a later act only confirmed. `repealer`
and `repeal_date` still say what the note says.

The day belongs to the cited provision and not to the reference, so every reference to the same
provision takes it: the same act, text, article and comma, or the same article with no comma. It does
not pass from an article to its commi. D.P.R. 10 novembre 1999, n. 469 repealed only the third comma of
art. 17 of l. 5 agosto 1978, n. 468, and Normattiva's page marks the whole article as repealed from 30
December 1999: a law of 2007 that cites its first comma, still in force then, is *broken later*
(`legge:2007-12-24;244~art1~com4->legge:1978-08-05;468~art17~com1`). Most provisions have no reading,
and there the note, and the text of the citing act's date where it was read, are all there is (see
"Limits").

**Timing unknown** covers: acts repealed before 1943, which Normattiva serves only in the "abrogati
in originale" collection, without the repealing act; stub notes that name no repealing act; articles
and commi that are absent rather than repealed (the text does not say when they went, or whether
they ever were there; and where a reading says they went after the citing act, they may have come
after it too: art. 26 of l. 23 agosto 1988, n. 400 cites a comma that Normattiva shows from 2000 to
2003); repeals dated before the citing act that the text of that date does not decide (the article
number is not in it, or two articles share it); and citing words that a later act put in, whose date
the stub does not give: those inside Normattiva's amendment brackets "((...))", and those that cite an
act younger than the citing one, which cannot be the original words unless the tools took one act for
another (#55). The last rule keeps
"broken later" honest: a 1990 law whose comma was rewritten in 2015 to cite an act repealed in 2010
is not counted as broken later. A reading of the day the cited text ended does not change that rule,
and `timing_words` dates such words (see "Dates"); only a text gone before the citing act itself
makes them born broken whatever their day.

**Dates.** `timing` compares the citing act's date with the date of the repealing act: the day an
act was made and the day another was signed. Neither is the day a text took effect, and the citing
words can be younger than the act. Normattiva states those days on its article pages, where each
version of an article is "Testo in vigore dal ... al ...".
[`tools/state/dates.py`](../tools/state/dates.py) reads them for each fault whose target names an
article, and `findings.csv` carries them beside `timing`, which takes `target_ended` from them and
stays a judgement on the citing act's date (see "Timing"):

- `text_from`: the first day of the citing article's present version on Normattiva.
- `words_from`: the first day the cited words stand in the citing article, found by going back
  version by version while they stay, at most 10 versions.
- `target_ended`: the first day Normattiva no longer prints the cited article or comma.
- `timing_text` and `timing_words`: when the reference broke, judged on `text_from` and on
  `words_from`: *born broken*, *broken later*, *same day*, or *not printed on that day* when
  Normattiva does not print the cited provision on that day, before it ended (it was not yet in
  force, or another article stands at its address). Where the words still stand in the oldest of
  the 10 versions and that version already cites the provision in force, `timing_words` is *broken
  later* with no `words_from`.
- `undated`: why a date is empty, such as "citing article not served at its URN" or "no version
  prints the cited provision". "not read" means `data/state-dates.jsonl` has no reading yet.

Pages are asked for the faults only. A reading made while its reference was a fault stays its reading
when a change of the rules reports the reference apart (as *expired*): the row keeps its dates, and
they are decided again with the others. A row that has no reading of its own, or one that gives no day,
takes `target_ended` from another reference to the same provision; `undated` says "not read" beside it
for a fault that has none.

A row carries no date at all when the cited words are not found on the citing page (the page is not
shown to be the citing text), when either article stands in an annexed text (the reader does not yet
build Normattiva's address of one), when the tools placed the cited article in no text of its act for
a reason other than that no text has it, and when a cited comma stands in a version that numbers no comma
(the end of that version is the article's, and the comma may have gone before it).

A page is asked only at an act's own address. The key says in which text the citing article stands,
the findings say it of the cited one (`target_part`, #14), and `references()` takes it from them
(#25). Where the tools placed the cited article in no text of its act, the `unplaced` column says why
(#30), by the word `place()` in `tools/state/refs.py` gives it:

- `missing`: no text of the act has the article. The act's own address is the only one that could show
  it, and is asked. It is so of every row that *cites an article the act never had*, and of some that
  cite an act repealed in full, where the tools stop at the act and do not judge the article. For words
  that name the citing act itself ("presente regolamento") the text meant is the one they stand in.
- `ambiguous`: the article stands in more than one text of the act, and is not read. "Art. 2 del
  regolamento approvato con regio decreto 6 febbraio 1933, n. 391": the decree has an art. 2 and the
  regulation annexed to it has one, and the act's own address can answer with the one that is not cited.
- `annexed`: the article stands in a text annexed to the original of the act, and is not read. The stub
  that Normattiva serves of a repealed act often lacks its annexes; the export of the acts repealed in
  full has them (`legge:1957-07-30;673~artunico->regio.decreto.legge:1925-04-07;405~art83`: the
  personnel regulation that r.d.l. 405/1925 approved). The tools do not say which annex it is.
- `unknown`: the tools take the article for one of a text they do not have, and it is not read: one of
  an annex they could not split, one whose number they could not read, or one beyond the last article
  of an act that has three or fewer: such an act may approve a text that the source does not serve.
- `no articles`: the tools read no article of the act, and the article is not read. No row of state law
  has it today.

The numbers at the top of this page say how many faults have each. A reading that asked no page says
why, and is made again once a page would be asked for it. `--list` and the runs say how many of the
references to read would ask pages. `--sample N` draws from these only, so that N references are read
on Normattiva; `--all` writes the reason of the others too.

Before #25 the reader asked the act's own address whatever the text. Of the 331 readings of rows
that were faults then, 29 had been made that way: 21 of an article in an annexed text and 8 of one in
an act repealed in full that the tools placed in no text. 27 said "cited article shown neither on D nor in
the original text": the 21, and 6 of the 8, all six of a text the act approves. The other 2 cite
art. 2 of the regulation of r.d. 391/1933 and carried a date, the day the whole decree was repealed,
read at the decree's own address: the decree has an art. 2 of its own, and the page was not shown to
be the regulation's. All 29 are decided again with no request and carry the reason, and the two
dates are not kept.

Normattiva dates a version per article, so `text_from` moves whenever any comma of the citing article
changes; `words_from` does not. Where they differ, `timing_words` dates the words. In
`decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51~com6`, `timing` and `timing_words`
disagree. D.M. 10 settembre 2010, n. 249, art. 15, comma 13, cites art. 51, comma 6, of l. 449/1997.
On Normattiva comma 6 is marked repealed from 29 January 2011, after the citing act's 10 September 2010,
so `timing` says *broken later*. But art. 15 took effect on 15 February 2011, when the comma was gone:
`words_from` 2011-02-15, `target_ended` 2011-01-29, `timing_words` *born broken*.

[`data/state-dates.jsonl`](../data/state-dates.jsonl) holds one reference per line, sorted by key,
with D, its dates and what each page gave it.
[`data/state-dates-pages.jsonl`](../data/state-dates-pages.jsonl) holds one page per line, sorted by
address, with the day asked, the window it states, its SHA-256 and the day it was read. The pages
themselves stay out of the repository (`data/raw/state/dates/`), and a page fetched on another day
can hash differently, so `python3 -I tools/state/dates.py --replay` decides every reference again
from the readings alone. It checks the decision from the stored facts, the words asked and the
addresses asked: the pages are common to the readings, so it compares the addresses a reading lists,
and the reason each was asked for, with the ones its decision asks now, in their order, and reports
the first that differs (#26). It reports an address or a fact the readings lack. It does not read a
page again, so it does not check `read_page`, `comma_state` or `norm_words`. A stored fact about a
comma is given back whatever comma is asked now: with `comma_state` made to say "absent" for every
comma, or with `findings._comma` made to ask the next comma, the replay still says 0 differ. When a
rule of the decision changes, or the findings publish a column the reader uses,
`python3 -I tools/state/dates.py --replay --write` decides the readings again and writes
what changed, with no request; a reference that needs a page it has not read is listed and left as it
was. A reading whose row takes no dates now (its result changed, as from a repealed to a lapsed
act) stays in the file: both commands pass it over and say how many they passed over ("not dated
now"), and `--write` keeps it and its pages, since the row may come back. A reading whose key no row of the
findings has (a key moved, as a numbered key does when a mention comes or goes) is counted apart
("in no row of the findings") and listed, and both commands exit 1; `--write` keeps it as it is. The
readings are joined to the rows by `key`, described below.

**The date of a cited act.** A citation names an act by type, date and number ("legge 9 agosto
1990, n. 241"), also under the abbreviations of its time ("R. decreto-legge 9 gennaio 1940-XVIII, n. 2",
"REGIO D.L.", "D.L.L.", "D.Lgs. C.P.S.") and with a slip between the year and the number ("1977, n 952"): the reader is
[`tools/actref.py`](../tools/actref.py), the same for every tool. The official collection numbers the acts of a year in one series, laws, decree-laws,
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
("n. 1.350", "n. 24-10", "n. 1 18"); a number and year under which the index holds no act, where that
does not show that there is none (see the next paragraph), or more than one; and the years in which the
collection kept a second series under the same numbers. Those years are found from the index, as
the years in which ten or more numbers are held by two acts: 1861-1862, 1871, 1881-1882, 1891-1910,
1943 and 1946. A citation that names the supplementary series ("parte supplementare") is set aside
in any year, and so is a decree of the President of the Council cited under a number the
collection gives an act of another type: the Presidency numbers its internal decrees in a series
of its own ("decreto del Presidente del Consiglio dei ministri 6 novembre 2015, n. 5").

**Acts that do not exist.** Article 171 of the environment code (decreto legislativo 3 aprile 2006, n.
152) cites "legge 26 giugno 1990, n. 1651", and the acts of 1990 end at number 461: the law of that day is
number 165. A citation under whose number and year the index holds no act is not a fault by that alone,
because the index may lack the act. It is one in two cases, and the row says which (`mismatch`):

- *the year*: no act of that type can have been numbered in it. The year is after the last one in the index
  ("legge 28 dicembre 2041, n. 448"), or before 1800 ("legge 7 aprile 1038, n. 473"), 1848 for a decree-law
  or legislative decree, 1948 for a decree of the President of the Republic;
- *the number*: it is beyond the last number of its year. The index holds the whole series of nearly every
  year from 1911 on, so its last number is the year's last. Where it lacks numbers below the last
  (`highest` and `missing` in the row), it may lack the last ones too, so the number must be beyond the last
  by more than ten for each number missing: nine of 1940 are, its last is 2073, and "regio decreto 26 ottobre
  1940, n. 2096" is set aside. The last year of the index is not over, and no number of it is judged.

What stays set aside, as `none`: the acts of the States before 1861 ("legge 13 novembre 1859, n. 3725", the
Casati law on schools, of the kingdom of Sardinia); acts that Normattiva's website has and its exports lack
("decreto del Presidente della Repubblica 30 giugno 2000, n. 230"); the years of the 1800s held in part; the
decrees of the Italian Social Republic, which had a collection of its own; constitutional laws and decrees
of the President of the Council, which have series of their own, and a "decreto presidenziale", which may be of either kind; and a royal decree in a list of numbered
decrees of a minister, whose number is the one of the ministry's register ("col regio decreto 7 agosto 1921, n.
7451, col decreto Ministeriale 7 marzo 1922, n. 1937", on water concessions). Every citation reported was read in its
comma, and each act was looked up on Normattiva's website by its type, date and number (26 December 2026):
the site has none of them. (19 rows are not among those: they came when the old names of acts were read, and were read in
their comma only.) The hint in a row, where there is one, is the act of the same type and date whose
number is one digit away, or the act of the same number and day in a year one digit away or at most ten years
off.

**Groups of words written twice.** Article 1, comma 1, letter s), of the digital administration code (decreto
legislativo 7 marzo 2005, n. 82) defines the digital signature as one "basata su un su un sistema di chiavi
crittografiche". `tools/textchecks.py` finds two words or more written twice in a row, or one with an
apostrophe ("l'ufficio l'ufficio"), with only spaces between; `tools/state/texts.py`
leaves out what the layout repeats, as for single words: tables, names in capitals one after the other, the
head of a line below the first, a pair beside another pair. A phrase that repeats its words on purpose is not
a slip ("a mano a mano", "di volta in volta", "di tre mesi in tre mesi", "fideiussore del fideiussore",
"tessuti non tessuti"), nor is a second one that takes a capital ("la capitaneria di porto di Porto Torres");
these two rules are in the Lean definition (`Repeat.groupFault`). An office of the State before the budget
estimates ("Ragioneria generale dello Stato dello stato di previsione") is not one either. Two forms are not
reported, because the words can be right (139 in all, counted in the tool's output): the item of a list and the
start of the next, longer one ("dell'industria e del commercio e del commercio con l'estero", "o in chimica o in
chimica industriale"), and a verb after a relative clause ("ogni Stato che diviene parte del Protocollo diviene
parte del Protocollo come modificato"). About 20 of them read as slips all the same ("o l'esportazione o
l'esportazione siano soddisfatte"), and no rule on the words alone tells them from the others. A group with a comma or another sign between the
two is not read at all. Every group reported was read.

**The key.** Every row of [`results/state/findings.csv`](../results/state/findings.csv) carries a
`key`, built by [`tools/state/refkey.py`](../tools/state/refkey.py) from the reference itself:

```
CITING[~annP][~artA][~comC]->TARGET[[~annQ]~artD[~comE]][#N]
```

`decreto:2010-09-10;249~art15~com13->legge:1997-12-27;449~art51~com6` is the reference of art. 15,
comma 13, of D.M. 10 settembre 2010, n. 249 to art. 51, comma 6, of l. 449/1997. The acts are written
as in the `citing` and `target` columns, the articles and commi as
[`tools/desig.py`](../tools/desig.py) shows a designation ("Art. 3-bis." is `3-bis`). Comma 01, which
an amendment put before comma 1, is `01` on both sides of the arrow, and the `target_comma` column
has it as `[0, 1]`, where comma 1 is `[1, 1]` and comma 25-bis `[25, 2]`. A label that is not a
designation is written in lower case ("Articolo unico" is `unico`). `~ann2` says the citing words
stand in the second text annexed to the act, by its place in the parsed act, and the act's own
articles write nothing: art. 30 of a regulation annexed to a decree is not art. 30 of the decree.

After the arrow it says the same of the cited article.
`legge:2006-02-08;54~art4~com1->regio.decreto:1940-10-28;1443~ann1~art710` cites art. 710 of the code
of civil procedure, which is the first text annexed to r.d. 1443/1940 and not the decree. The
`target_part` column carries the number: `0` for the act's own articles, `1`, `2`, ... for the texts
annexed to it. It is the text the tools found the article in (`choose_part` in
[`tools/state/refs.py`](../tools/state/refs.py)):

- Where the words name the act, by type, date and number or by a link, it is the act's own articles
  if they have one of that number, and otherwise the annexed text that alone has one. The tools do
  not choose where two annexed texts have it, or where an annexed text has it and the act itself has
  three articles or fewer (a decree that approves a text: the words may mean either). The rule is
  the same where the act the words name is the citing act.
- Where the act is a law that converted a decree-law ("Conversione in legge del ...") and the article is
  not one of its own, it is the decree's: "articolo 7 della legge 19 giugno 1940, n. 762" is article 7 of
  r.d.l. 2/1940. The row then names the decree as the cited act. Where the law is repealed as a whole and
  the decree is not, or is only listed as repealed, the row stays on the law. It is not a finding where the
  law is in force and prints the article itself, and the decree is gone: l. 1766/1927, on the civic uses, has
  one article, which ends "dal testo seguente:", and the 43 articles of that text follow.
- Where the words name no act ("articolo 5") or say "presente legge", "presente regolamento" and
  the like, it is the text the words stand in. "Presente legge" or "presente decreto" said in an
  annexed text is the act's own articles, unless the annexed text has the number and they have not.
  Otherwise an article that the annexed text the words stand in does not have is read in the one
  other annexed text that has it, and not in the act's own articles. Two annexed texts of an act may
  have one name ("Convenzione"): the words of each are taken to stand in that one, by its place among
  the texts of the act.
- Where the tools stop at the status of the act (it is repealed or lapsed as a whole, or listed as
  repealed) the article is not judged, but it is placed by the first rule. The annexed texts are those
  of the stub Normattiva serves. An article that only an annex of the original text has is placed in
  none, and nor is one that such an annex has too where the act itself has three articles or fewer.

The column is empty where the tools placed the article in no text: a missing article; an act the
index holds no text of; and, for an act they stop at, an article no text of the act has (the text a
decree approves may not be held), one they do not choose a text for, one of an annex of the original
text, and one of an annex they could not split into articles or whose number they could not read. The
`unplaced` column says which of these it is (see "Dates"). Both columns are empty where the reference
names an act and no article. The key writes an article placed in no text as it writes the act's own:
the columns tell the two apart.

`#N` is written where the comma names the same provision more than once, and says which time the row
is, in the order of the words. Every reference the tools read as naming that provision counts,
whether or not it is a finding. One that is no finding (it is historical, or stands in a range that
holds, or was left unresolved after its act was read) is no row but keeps its place, so a `#2` can
stand without a `#1`, and the number of a row does not change when a later run judges the others
differently. A reference for which the tools read no act names no provision and is not counted.

Three things the key does not say. Where the commi of an article carry no number, it does not say
which comma: the count runs over the article, and a reference to the same provision in another comma
of that article takes part in it. The number of an annexed text is its place among the texts of the
act as the tools parsed them, on both sides of the arrow. Every text the source serves apart counts,
one without articles too, and the articles of an annex the source serves one by one count together as
one text. So the number is not the annex's own (Allegato U of l. 486/1895 is `~ann28`), and it is not
shown to be the number under which Normattiva serves that text. And `#N` says the order and nothing
else: where a text repeats its own words, or the parsed act holds an article twice, two
rows are equal in every other column and only `#N` tells them apart.

The `id` is the row's number in one run. The Lean files name each finding by it, and it moves
whenever the findings are generated again: quote a row by its key. The key changes when an amendment
renumbers the citing article or comma or names the same provision once more in the same comma, when
a text is annexed to the citing act before the one the words stand in, or to the cited act before
the one that holds the article, when the texts of the cited act change so that the tools place the
article otherwise (an article of that number comes or goes in one of them, or the index comes to
hold a text of the act), and when the tools read the
comma differently (another target, one reference more or one fewer). Where two mentions or more
share a key, one that comes or goes moves the numbers of the ones after it, and a numbered key can
stay a key and name another mention than it did: the `context` column tells which. In a shell the
key goes between single quotes: it holds `;` and `>`.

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
  repeated word with the same kernel definitions the codes use, and each repeated group of words
  with its own (`ItLaw/Checks/Text.lean`).
- **Dates of cited acts.** `StateGen/Dates/ShardNNN.lean` lists each wrong citation as two
  identities, the one its words give and the one the index holds under that number and year, with
  the definitions the codes use (`ItLaw/Checks/Identity.lean`). Theorem `oneActEach` proves that
  each pair has one number and one year (one numbering slot), and theorem `wrong` that
  `wrongDetails` gives, for every row, the details that differ: the date, and the type where it
  differs too. That the index holds one act under the number and year is the index's fact, recorded
  in the row (`hits` in [`results/state/cited-dates.csv`](../results/state/cited-dates.csv)), not
  something the kernel sees.
- **Acts that do not exist.** `StateGen/NoAct/ShardNNN.lean` lists each of these citations as the
  identity its words give, with the last number the index holds of that year and how many it lacks
  below it. Theorem `noAct` proves that `noSuchAct` gives, for every row, why no act has that number
  and year: the year, or the number. The last number and the count are the index's facts, recorded in
  the row (`highest`, `missing`).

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
recounts them. The groups of words written twice and the citations of an act that does not exist
are few enough to be read in full: their sample takes one row from every group. The two results that are read in full (an absent article, an absent comma) have no
sample: their fault tier holds only what the reading confirmed, so a sample of it would confirm
itself. The "Read in full" table above gives the outcome of the reading.

The three tiers added in December 2026 have samples of their own. A spent row is confirmed when the
citing provision is an entry of a budget act, or an authorisation or cover of spending, for years
gone by and holds no rule that lasts; it is uncertain when part of the comma may still apply. An
expired row is confirmed when the sentence that holds the reference has run its course by its own
words, as one of the five patterns says; it is uncertain when part of the sentence may still
apply, and a false positive when the date it names marks a class of cases, or its term the making
of something, rather than the end of the rule. Its sample was read in rounds: the false positives
and uncertain rows of a round, and those a review of the rules found, narrowed them (a power to
make a regulation or a decree, a date that marks a class of cases, the staff left under public
law), the narrowing took some rows out of the tier, confirmed ones with them, and the rows the new
draws brought in were read. Every row read
in an earlier round that a change took out of the sample stays in the verdicts file under
"read_before", with the verdict it got; the line under the table above counts them. The last round
found one more false positive, left in the tier's count: conventions to be made within sixty days,
in a sentence whose rule on the prices they apply lasts.

Once the rules were settled a held-out sample was drawn, with a seed of its own ("heldout-20261216-r2"),
in the same way as the samples (30 groups, one row in each) but only from the groups of the tier,
the dead provisions cited, that no row read before cites, whatever its tier: in a sample, in the 200
rows read against the text in force, among the 70 rows the rules were tuned on, among the sentences
for years gone by, or in an earlier held-out round. That leaves 592 of the tier's 1,339 groups (1,129 rows),
as the table above says. All 30 rows were confirmed: 21 terms gone by and 9
acts about one case, 8 of them the staff limits of a municipality rebuilt in 1945-1947. A later fix
(two nouns read as participles) moved two rows into the tier and left the draw as it was. So did the
rule for named years, whose sentences were all read before. The groups left out are in
the verdicts file under "held_out", so the draw can be made again. An earlier held-out round, drawn
by row before the last changes and overlapping the samples, found 29 of 30 confirmed and one
uncertain (a municipality rebuilt in 1954 keeps the power to revise its staff later, with no term);
it is kept under "read_before". Two kinds of rows are confirmed though one may argue: a term for
applying whose effect stands (buildings listed as protected on an application made within a year of
1998, lifts lawfully in service if their test was sent by 30 September 2002), and a class closed by
dates that are also the end of a temporary benefit. The sentence will not be applied again, but what
it did stands. A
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
tratto"), blank forms, deadlines restated by a *testo unico* that gathers earlier laws, and the lines
on which a *testo unico* prints the source of each provision ("(2) Art. 14, c. 3°, L. n. 853/1971").
The older ones give the source with the date in full, at the head of the article: "Articoli 47 e 49 R.
decreto 25 giugno 1926, n. 1149; art. 12 R. decreto 28 giugno 1933, n. 704." (R.D. 2312/1934, art. 22),
"Art. 5 R. decreto 18 aprile 1915, n. 572. (Notifica al delegato tecnico ...)" (D.L.Lgt. 1399/1917). Until
December 2026 these were counted as references of a rule, and a source repealed since as a fault. Such a
line is a source only when it holds nothing else, and it is neither one row of a list ("si applicano: art.
4 legge ...;") nor the rest of a sentence.
A note in brackets ends where its brackets close, or at a blank line: in "le funzioni ... (decreto-legge
25 gennaio 2010, n. 2), previste dagli articoli 148 e 201 del decreto legislativo 3 aprile 2006, n. 152"
the second act is cited by the rule. The bracket of a letter or of a number in a list ("lettera b)") closes
no note. Until December 2026 all that followed a note in its comma was taken for the note.
A code
named by an act older than the code means the code in force at the time: "codice di procedura
penale" in an act before 24 October 1989 is the 1930 code, and the codes that replaced those of
1865, 1889 and 1913 (penal code and penal procedure 1930, civil procedure 1940, civil code 1942) are
set aside as unresolved when an older act names them by the name alone. The day that counts is the
one the new code was approved: the bankruptcy law, of the same day as the civil code, names that one
(R.D. 148/1931 still means the penal code of 1889). Two kinds of text name the codes of today
whatever their date: the codes themselves, which are kept up to date, and words that a later act put
in. Four articles of the codes were not adapted to the code of criminal procedure of 1988 and still
mean that of 1930 (118, 227 and 297 of civil procedure, and 501-*bis* of the penal code). For the
words of a later act the day comes from Normattiva's lists of what each act amends, article by
article. An article put into an older act since the new code was approved (its number has a suffix,
and no earlier act amended it) names the new code. In the others Normattiva marks with "((...))"
what the last act to amend them put in, so the words in the mark name the new code when that act is
later than it. Without a mark, an article that the older code did not have (after 2147 of the civil
code of 1865, after 498 of the penal code of 1889, or with a suffix as "473-bis") is of the new one.
The same holds between the codes of criminal procedure of 1930 and 1988, from the day the second
came into force: words put into an older act before 24 October 1989 mean the first, those put in
later the second, and so does an article that the second alone has ("371-bis"), or a comma with a
number, which the commas of the first do not have. The other names of the code in that article go
with it. An article that only the first had ("304-bis") stays with it. D.P.R. 448 and 449/1988, made
with the code of 1988, and its three decrees of implementation (D.Lgs. 271, 272 and 273/1989) name
that code whatever their day. In 26 articles of fifteen older acts, four of them regional laws,
nothing but the meaning says that they were written anew for it, as in L. 742/1969, art. 2, on
evidence taken before the trial: the articles that cite the code of 1930 and were amended since 1988
were read one by one, and `refs.py` lists the 26. "Nuovo codice di procedura penale" is the one of
1988 since the law that delegated it (l. 108/1974). "Codice penale abrogato" and "codice civile del
1865" are the older code in an act of any date. Normattiva links the name of a code to one act
wherever it stands, "codice dei contratti pubblici" to D.Lgs. 163/2006, so the words around the name
decide: the act named right after it ("di cui al decreto legislativo 31 marzo 2023, n. 36",
"approvato con ..."), or the one whose title it is ("n. 50, recante il codice dei contratti
pubblici"). An act that carries the code out does not count ("norme di attuazione del codice di
procedura penale, di cui al decreto legislativo 28 luglio 1989, n. 271"), nor one whose title names
no code, and a slip in the date or the number leaves the code as it is. Where the words name none,
"codice dei contratti pubblici" in an act made since 19 April 2016, when a second code took the
name, is left unresolved, unless the title goes on as only that of 2006 does ("relativi a lavori,
servizi e forniture"). A few titles go on past a known name and are another act's ("testo unico
della finanza locale"). The name of the code and the act that says which one it is count as one
reference.

An act often gives another act a short name and then uses only that: "la legge 23 agosto 1988, n. 400, di
seguito denominata legge", or a list of definitions ("a) decreto: il decreto legislativo 5 febbraio 1997, n.
22"). From there on "l'articolo 17 della legge" is an article of the act that has the name, until the citing
act gives the name to another one (tools/state/shortnames.py). The words must be the name and no more:
"della legge di stabilità" and "della legge statale" are other acts. A name whose act is not certain is no
act: the reference stays unresolved, as before. A name between quotation marks belongs to the act the words
are written into, and counts only there. Where a link gives another act than the name, the name decides.
The act that speaks can have a name too: "del presente decreto, di seguito denominato «codice»" (d.lgs.
36/2023). "Del citato codice" is then another code.

A regulation often gives no such name, because its title has it: the "Regolamento di esecuzione della legge 26
febbraio 1987, n. 49" (d.P.R. 177/1988) says "l'articolo 8 della legge", and the rules "di attuazione, di
coordinamento e transitorie del codice di procedura penale" (d.lgs. 271/1989) say "del codice". The act that
the title says is carried out has the name of its kind, and "codice" or "testo unico" where its own title
calls it so. A testo unico is also "la legge" (r.d. 635/1940). A code calls itself "il codice" (the annexes
of d.lgs. 36/2023). The title gives no name when:

- it names two acts of that kind, unless one of them only converted or was changed by the other, or gave the
  power to make the regulation;
- the act only amends a regulation, or is a law or a decree-law, which has many subjects;
- the act is a legislative decree and the law is the one that delegated the Government.

A name that the act itself gives takes its place, and "la legge" stays unresolved where the same comma names
another law before it. Until December 2026 these references were left unresolved.

An act is also named again by its kind: "dell'articolo 13 della legge stessa", "del medesimo decreto
legislativo", "della citata legge n. 132". It is the last act of that kind named before in the article, but
not one that only amended the act before it ("come modificata dalla legge ..."), nor one that stands in the
title of another. With a number or a day ("della citata legge 10 agosto 1893", "del citato decreto n. 633 del
1972") it is the one act named before that has it. The reference stays unresolved where two acts fit the
words:

- "legge stessa" can be the citing act itself, when "presente legge" stands between the two places;
- another law or decree is named between them in the plural or with no number ("con decreto del Ministro");
- the last law named is the one that converted a decree;
- the words go on with what another act does or who made it ("del citato decreto del Ministro", "della citata
  legge di conversione").

Words between quotation marks look back only within the same quotation. Until December 2026 only "medesima
legge" and the like were read, before the noun and not after it, and the last act of that kind was taken
also in those cases.

Other acts are named by the day and the number alone, or in letters without dots: "testo unico 31 agosto
1933, n. 1592", "regolamento 5 febbraio 1891, n. 99", "decreto ministeriale 18 giugno 1992, n. 565", "RD 29
luglio 1927, n. 1443", "legge n. 833/78". They are read where the collection holds one act of that day and
number that can be called so (tools/state/spellings.py); a year in two figures is the last one that is not
after the citing act. Decrees of ministers are read only this way, by their day and number. Until December
2026 neither of these two forms was read. "Legge n. 8 novembre 2000, n. 328" is a slip for the law of that
day.

Some acts are known by name alone. To the codes and the testi unici read so far were added, in December 2026,
the codice della crisi, the ordinamento giudiziario, the codice postale, the testi unici on higher education,
on customs and on the State's lawyers, the statuto del contribuente, the legge notarile and the seven testi
unici of the tax reform (2024-2026). A name is the act that had it on the day the citing act was made: before
29 March 1973 the "codice postale" is r.d. 645/1936, before 31 August 1933 the testo unico on higher education
is r.d. 795/1910. A name that no known act had on that day is left unresolved.

Where a decree approves a text, the decree and the text both have an article 7. "Articolo 7 del testo unico",
"del codice", "dell'ordinamento" is the article of the text annexed; "articolo 7 del decreto legislativo" is
looked for in the decree first.

A link of Normattiva on the name of an act is read with the words it stands on. Where they name the
same act, the reference rests on both and its faults are judged. Where the words say nothing, or
another act, the link is not enough by itself and the fault is left unresolved. A link on the name of
the act a cited article belongs to is part of that reference, not a second one to the act. In "article
1 and of law X" the law is another thing cited: the article is left unresolved, and the law is read by
its own link. Some links give the year of the act and not the day: the act is the one of that kind,
year and number, where the collection holds only one. Those on a sum in lire or on an issue of the
Official Journal ("L. 32 - 2ª Categoria", "GU n. L 336 del 31.12.1993"), or that take the day of the
act for its number ("31/V/1974, n. 419"), are dropped.

An article cited by its number alone is left unresolved where it is missing or repealed and another act,
named in the same comma, has it, or one named before it in the article: it may be the other act's. An act
named only in a later comma does not count. It is judged as the act's own where the words say so
("ai precedenti articoli 1 e 2", "dal successivo art. 14"). The act that Normattiva names in its note on
a number, a comma or a sentence that is gone ("NUMERO ABROGATO DALLA L. ...") is not one the comma cites.

An article can stand beside its act with no "della" between the two: "art. 9, d.P.R. 249/1961", "Art. 44 R.
decreto 25 giugno 1926, n. 1149". The article is of the act that follows it. Where the act is written first
("legge 7 agosto 1990, n. 241, articolo 5", with its title in quotes or in brackets between the two or not)
the article is of the act before it, unless words of its own give it another ("articolo 5 della presente
legge"). In a list of acts and articles the first item says which of the two comes first: "(L. n. 241/1990,
art. 5, L. n. 689/1981, artt. 6 e 7)". A list that begins with an act cited whole and ends with an act does
not say it with its first item: its "e" and its commas do ("L.R. n. 67/1976, art. 33, L.R. n. 14/1981 e art.
21, L.R. n. 32/1984" puts the article first), and where they do not, the article is counted as not resolved.
With no comma before the act that follows, or in brackets, the article is of that one: "d.P.R. 380/2001
(articolo 8, comma 6, l.r. 28/2011)". An article at the head of a new line is another item, and is not joined
to the act of the line above.

Two articles can be joined, each with a preposition or a comma of its own, and the act stand after the last:
"dall'articolo 532, comma 3, e dall'articolo 536, comma 1, del regolamento regionale n. 1/2002". The words do
not say that the first is of that act too. It is counted so in two cases: where it can be of no other, because
the citing act has no such article and the act named has it, or its articles are not known; and where both are
told with the same preposition ("all'articolo 1, comma 4, ed all'articolo 5 della legge"), no word between them
points to another place ("precedente", "presente", "citato") and the act named has it. Everywhere else it is
left unresolved.

A comma can stand after its article ("articolo 106, comma 12") or before it ("la lettera b) del comma 12
dell'articolo 106"), with a number, a word, a sign or a Roman number ("il II comma dell'art. 47"). Both are
read (`tools/state/commilist.py`), and the comma told before an article is never given to the one before it
("l'articolo 4 e il comma 3 dell'articolo 5"). Of a list ("commi 1, 4-bis e 5") each comma is a reference of its
own, with its own key, and is judged: a list whose first comma holds may name one that is repealed. Where the
act or the whole article is gone the list stays one reference, so that one repeal is not counted many times.
After "articoli" a number that has commi of its own is the next article ("gli articoli 9, commi 28 e 29, e 6,
comma 7"), and so are the numbers from the first that is higher than the article, when the commi before it are
not ("gli articoli 40, commi 3-ter e 3-sexies, 40-bis, 43 e 49"). Not read are "l'ultimo comma", which does not say its number; the numbers after "comma 1, 2 e 3", which may be
articles; what comes after a range in a list ("commi 1, 2 e da 4 a 6"); and a comma before two articles ("il
comma 1 degli articoli 3 e 5"). There only the article is checked.

A range in the qualifiers of an article or in a list of articles is one item of the list ("articolo
71, commi da 1 a 5 del decreto ...", "articoli 1, 2 e dal 4 all'8"), and the act after it is read. Of a
range of articles each number is read by itself, with its two ends as they are written ("da 7 a
9-bis"); of more than 50 articles only the ends are read. Normattiva links the ends alone. Where the
act of a range is found by its links, each end is read as its own link says, and the articles between
them, or an end without a link, as the linked ends are. Where the two links do not say the same,
because they give two acts or the citing law itself has the article of one end, the articles between
them are left unresolved. Of a range of commi the row names the first. Neither is a fault while one
article, or one comma, between the ends is in force. After "articoli" and one article, the number that
a conjunction adds to a range of commi is the next article ("articoli 71, commi da 1 a 5, e 72"). A
list that a conjunction joins to running words ends before the conjunction ("e 36, comma 1, e la
relativa disciplina").

## Which faults are errors to fix

The samples above measure the reading: that the words name that provision and that the provision is
dead. They do not ask whether the reference matters. A second sample, drawn in December 2026, asks
that. It uses the grid [DVNS Law](https://github.com/dg996/dvns-law) published for checking its own
results: a reference is
**confirmed** when the citing words are in force, the cited provision is repealed or absent, no
clause points the reference elsewhere and the citing rule still has effect; otherwise it is
**superseded** (the citing words are no longer in force), **saved by a clause**, a **false
positive** (with the reason), **doubtful** or **not verifiable**.

- **Population and draw.** The 25,783 references of the fault tier at commit 2105361 (the rows are
  the same at cd18eb2). 200 rows, shared among the results in proportion to their size and rounded;
  within a result, the rows with the smallest SHA-256 of seed, result and id (seed 20261216). Up to
  the rounding every reference had the same chance of being drawn, so the shares of the sample
  estimate those of the whole tier; the 25 references to an article the act never had were too few
  for a row. The block below also gives the estimate weighted by each result's own size. To draw the
  sample again: `git show cd18eb2:results/state/findings.csv > findings-cd18eb2.csv`, then
  `python3 -I tools/state/sample.py --draw findings-cd18eb2.csv`, which fails if the draw is not the
  one read.
- **Since the draw.** The expired tier came after the draw and took 32 of the 200 rows out of the
  fault tier, none of them confirmed. (The rule for named years took six more on 1 January 2027, none
  of them confirmed either; the figures of this paragraph are those of December.) Its rules were written from these readings, so the rows they
  took out are not independent of the sample: they are 16.0% of it, against 11.8% of the tier it was
  drawn from (3,042 of 25,783 references are no longer there, or are read with another comma). One
  more row, a false positive, is no longer a finding: its reference had been misread, and the tools
  now read it right. The share among the 167 rows left would therefore flatter the result. The block
  below instead counts the confirmed rows still in the fault tier, scales them to the 25,783 the
  sample was drawn from, and sets the count against the tier as it is now; the front page uses that.
  A confirmed reference the tier took out of the population would make it a little high; the expired
  samples put such rows at a few in a hundred. The other way round, 2,037 of the references the tier
  holds now were not in it at the draw. 1,539 of them were reported apart, because Normattiva lists the
  act as repealed and its text did not seem to say so; the words of the repeal are read now
  ([#41](https://github.com/ls-lorenzo97/lean-italian-law/issues/41)). No row of the sample stands for
  them, so the count and the share leave out the errors among them.
  `python3 -I tools/state/sample.py --tiers` counts where the rows sit now.
- **Reading.** The 429 acts involved (citing, cited and repealing acts) were downloaded again from
  Normattiva, text in force on 16 December 2026, one request every two seconds, each by its
  Gazzetta date and *codice redazionale* (the URN resolver can serve another act with the same
  number and year). Each row was read in full by Claude (an AI, not a person), in this order: the
  citing words are still in force; the cited provision is repealed or absent today; no redirect
  clause in the repealing act or the citing act, beyond the clauses the tools already apply; the
  reference is read right and is not merely descriptive; the citing rule still has effect.
- **Files.** The verdicts, each with its reason (in Italian), are in
  [`data/state-sample.json`](../data/state-sample.json); `tools/state/sample.py` counts them into
  [`results/state/sample.json`](../results/state/sample.json). A reading names its row by the row's
  key. Where the tools no longer report the row, the reading says so (`gone`, with the reason); a
  key that names no row, in a reading that does not say so, stops the tools, since the row may be
  there under another key, and so does a reading that says so of a key that is a row. The record of
  each download (address,
  size, SHA-256) is in [`data/sources-state-sample.json`](../data/sources-state-sample.json); the
  texts themselves are not committed.

<!-- sample -->
Sample: 200 of the 25,783 references of the fault tier at commit 2105361, seed 20261216, read against Normattiva's text in force on 2026-12-16.

| Verdict | Rows | Share (95% interval) | Implied over the 25,783 |
|---|--:|--:|--:|
| **confirmed** | 93 | 46.5% (39.7%-53.4%) | 11,989 (10,241-13,772) |
| of which in a rule still applied | 39 | 19.5% (14.6%-25.5%) | 5,028 (3,766-6,586) |
| of which in a rule overtaken in practice | 54 | 27.0% (21.3%-33.5%) | 6,961 (5,498-8,649) |
| false positive | 104 | 52.0% (45.1%-58.8%) | 13,407 (11,629-15,166) |
| of which a spent rule | 89 | 44.5% (37.8%-51.4%) | 11,473 (9,741-13,259) |
| of which for another reason | 15 | 7.5% (4.6%-12.0%) | 1,934 (1,185-3,095) |
| doubtful | 3 | 1.5% (0.5%-4.3%) | 387 (132-1,113) |
| saved by a clause | 0 | 0.0% (0.0%-1.9%) | 0 (0-486) |
| superseded | 0 | 0.0% (0.0%-1.9%) | 0 (0-486) |
| not verifiable | 0 | 0.0% (0.0%-1.9%) | 0 (0-486) |

The rows are shared among the results in proportion to their size, rounded. Weighting each result by its own size instead gives 11,940 confirmed, 4,966 of them in a rule still applied (the 25 that cite an article the act never had drew no row and are left out).

Since the draw, rules that set more rows apart (the expired tier) have taken 38 of the 200 rows out of the fault tier: 31 false positive (spent), 3 false positive (enacting formula), 2 false positive (misread), 1 doubtful (spent?), 1 false positive (descriptive); none of them confirmed. 3 more rows are no longer among the findings, as the tools no longer report them: 2 confirmed (obsolete), 1 false positive (misread). Those rules were written from the readings of this sample, so the rows they took out are not independent of it (19.0% of the sample), and the share among the 159 rows left would flatter the result. The count is therefore estimated over the 25,783 the sample was drawn from, from the confirmed rows still in the fault tier, and set against the 28,510 references the tier holds now. Rows that entered the tier after the draw could not be drawn: they are in that total and not in the estimate, so the count and the share are on the low side.

| Fault tier now | Rows | Implied (95% interval) | Share of the 28,510 |
|---|--:|--:|--:|
| **confirmed** | 91 | 11,731 (9,990-13,516) | 41.1% (35.0%-47.4%) |
| of which in a rule still applied | 39 | 5,028 (3,766-6,586) | 17.6% (13.2%-23.1%) |

Weighting each result by its own size gives 11,683 confirmed, 4,966 of them in a rule still applied (the 25 that cite an article the act never had drew no row and are left out).

The checks the tools make (the citing words in force, the cited provision repealed or absent, no redirect clause, the reference read right and not an enacting formula or a description) hold in 187 of 200 rows (93.5%, 89.2%-96.2%).

| Why a false positive | Rows |
|---|--:|
| spent: one-off | 32 |
| spent: deadline | 24 |
| spent: closed class | 21 |
| spent: past years | 12 |
| enacting formula | 4 |
| descriptive | 6 |
| misread | 3 |
| delegation exercised | 2 |

| Result | Read | Confirmed |
|---|--:|--:|
| cites an act repealed in full | 150 | 64 |
| cites a repealed article | 41 | 22 |
| cites a repealed comma | 7 | 5 |
| cites a comma the article does not have | 2 | 2 |

| Citing act made | Read | Confirmed | Share (95% interval) |
|---|--:|--:|--:|
| until 1945 | 29 | 14 | 48.3% (31.4%-65.6%) |
| 1946-1969 | 71 | 22 | 31.0% (21.4%-42.5%) |
| 1970-1989 | 45 | 19 | 42.2% (29.0%-56.7%) |
| from 1990 | 55 | 38 | 69.1% (56.0%-79.7%) |
<!-- /sample -->

What the sample shows:

- **The checks the tools make hold in 187 of 200 rows.** In every row the citing words were still in
  force and the provision as the tools read it was repealed or absent, and no row was saved by a
  clause the tools miss. 13 rows the tools should have set aside. Three were misread: twice the law
  that converted a decree-law ("D.L. X, convertito dalla legge Y") was taken for the act cited, once
  "art. 29, 2° comma" was read as article 2 (article 29 is there; the tools have since been
  corrected, and that row is no longer a finding). Four are enacting formulas written
  inside an article ("In virtù dei poteri conferiti al Governo col R.D.L. ...", "Vista la legge ... è
  approvato il regolamento"), which the tools' rule for recitals does not catch. Six only describe,
  or name the old rule on purpose: "istituito con ...", the list of the acts that amended a provision,
  a decree named as a date ("successivamente al R.D. 736/1923"), a clause that removes a committee's
  opinion, one that keeps the old rules for 1995 and before.
- **Most false positives come from a judgement the tools do not make: whether the citing rule still
  has effect.**
  89 of the 200 rows sit in a rule that has spent it, and they follow four patterns the text shows. A
  *one-off* measure: an act whose subject is one case (the transfer of one company to ENEL in
  1963-1965, an expropriation, a declaration of public utility, the merger of two municipalities, a
  census). A *deadline* gone by: "entro sei mesi dall'entrata in vigore", "sino a tutto l'anno 1951",
  "comunque non oltre il 31 dicembre 2005". A *closed class* of past cases: "in servizio alla data
  del 1° maggio 1948", seamen who sailed "dal 10 giugno 1940 all'8 maggio 1945". *Past years* the
  spent tier misses: "esercizi 1912-13 ... 1923-24", unnumbered commi of the budget laws of 1979 and
  1984, staff agreements for past three-year periods. Two more cite the criteria of a delegation
  already exercised.
- **The expired tier takes out about a third of the spent rules, and no confirmed reference.** Of
  the 89 rows in a spent rule, 31 are now in the expired tier, with three enacting formulas of
  one-off acts, one descriptive reference, one doubtful row and two names of a decree-law misread. The
  58 left (20 closed classes, 16 deadlines, 15 one-off measures, 7 past years) are the ones the rules,
  as written, do not catch. Of the 93 confirmed rows, 91 are still in the fault tier (the table above
  gives the count and the share); two are no longer among the findings.
- **Many confirmed references are in rules overtaken in practice** (54 of 93): in force on paper, with
  no term in their words, but about bodies that no longer exist or procedures since replaced. They
  are broken references all the same, and weigh less than one in a rule applied every day.
- **Recent acts are confirmed most often.** 69% of the rows in acts made from 1990 on are confirmed,
  against 31% in acts of 1946-1969, whose one-off measures of the post-war years are mostly spent.

The limits: one reader, and no second reading; 200 rows, so each share is known to within about seven
points either way, and the smaller results hardly at all; redirect clauses looked for in the
repealing and the citing act only; and only state law. The regional fault tier has not been sampled
this way.

## Limits

- Only judged references are checked. Unresolved references, references inside deliberate clauses
  (set aside as "historical"), and references inside a range of which another article or comma is
  there ("articoli da 3 a 20", "commi da 1 a 5") are not faults here, so the counts are lower bounds.
- A reference in quotation marks is set aside too, because the quoted words are mostly another act's. Which
  words are quoted is read from the marks, and the sources lose some of them, print one kind for another and
  use them for "the same as above" in tables. A mark opens or closes a quotation by what stands before and
  after it. A quotation goes on to the mark that closes it, past those inside it, and ends before a comma whose
  number cannot be in the quoted text (`quotations` in tools/state/refs.py). Where a mark was lost, references of
  the act itself can still be set aside: up to the next mark that can close the quotation or, when none does,
  through the commi whose numbers can follow, if need be to the end of the article.
- The consolidated text is Normattiva's. An article Normattiva lost, or a repeal it recorded wrongly,
  is reported as it shows; that is what the "probable" tier and the absent-provision rows' read rate
  are for.
- Texts of 1950s-1960s acts were digitised from paper; an impossible date or a doubled word there may
  be a digitisation slip rather than an error in the Gazzetta. The text faults are faults of the text
  Normattiva publishes.
- A word written twice is reported as the text shows it. At least 13 of the 440 are not slips:
  "mano mano" is an idiom (4), and a table printed as text in columns side by side puts the last
  word of one column next to the same word in the next (legge 29 dicembre 1994, n. 747; legge 3
  febbraio 1997, n. 31; decreto ministeriale 5 giugno 1991, n. 353: 9 in all). The sample of 60 did
  not draw any of them.
- Of the 244 groups of words written twice, all of them read, 4 are not slips: three are the cells or columns
  of a table (decreto ministeriale 27 febbraio 1996, n. 209; legge 27 maggio 1999, n. 197; decreto legislativo 9
  aprile 2008, n. 81), and in decreto del Presidente della Repubblica 24 luglio 1981, n. 552, art. 2, the second
  group belongs to the next rank of a list. One more is uncertain (decreto legislativo 27 gennaio 1992, n. 111,
  art. 10: "in chimica in chimica e tecnologia farmaceutica" can be two degrees with the comma lost).
- Timing is dated by acts, not by the day each comma took its current words (see "Timing unknown").
  The citing act's date is the date it bears, not the day it was published or came into force: a
  repeal that took effect between the two is read as still in force. A decree that itself repeals the
  law it cites, from a day after its own date, is *broken later* by the same rule
  (`decreto.legislativo.del.capo.provvisorio.dello.stato:1947-05-12;601~art4->legge:1940-05-30;679~art2~com4`).
- Where no reading gives the day the cited provision ended, timing takes the repeal from the note of
  today's text, which names the last act that repealed the provision: a reference written after an
  earlier repeal is dated *broken later* and was born broken (#9). How often was counted on the
  readings of December 2026, drawn at random among the faults that name an article. Of the 221
  references with a reading of their own that the note alone calls *broken later*, 2 were born broken
  (0.9%, 95% interval 0.2%-3.2%); both are reported apart as *expired* now, and none of the 198 that are
  faults was (95% upper bound 1.9%). For 12,236 more faults that name an article the note alone says
  *broken later*: no reading gives a day for the provision. So it is for 7,594 that name a whole act, for
  which no reading is made.
- The words `tools/state/dates.py` searches start from the occurrence of the target's number nearest
  character 160 of the context, since the published file does not say where in the context the
  reference stands. Where the article begins less than 160 characters before the reference, the
  nearest occurrence can be another number of the same sentence: the "15" of "15 luglio 1906" in
  `decreto.luogotenenziale:1919-05-01;1100~art1->legge:1901-12-26;518~art15`, the art. 9 of the next
  act cited in
  `legge:1960-03-03;167~art1->decreto.legislativo.del.capo.provvisorio.dello.stato:1947-12-14;1598~art9`,
  the "3" of "3 dicembre 1948" in
  `legge:1990-05-02;102~art11~com6->decreto.legge:1948-10-06;1199~art3`. In all three the words still
  hold the number of the cited act. Their dates were not checked against the pages again. The rows are
  named by key: the number of a row in the file moves when a row before it goes or comes.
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
  there, so "judged fine" does not mean every cited comma was found. Comma 01 and comma 1 are two
  numbers. A comma 01-bis is not read: of a reference to it only the article is checked.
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
  `regio.decreto:1902-03-27;81~ann1~art30->regio.decreto:1902-01-30;29`,
  `regio.decreto:1905-09-28;358~art2->regio.decreto:1905-01-22;38`,
  `legge:1906-07-19;367~ann1~art37->regio.decreto:1902-01-26;22` and
  `regio.decreto:1907-06-30;667~ann1~art86->regio.decreto:1905-02-26;71`.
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
  3,622 rows cite an act of 1912 or earlier; the sample drew two and confirmed both.
- A row says which detail is wrong only in the sense of the kernel's check: the date, and the type
  where it differs too. The number may be the detail that is wrong instead (the row's hint, where
  the index gives one, says so), or the citation may be a slip of the digitisation of the
  Gazzetta. Either way the words name an act that does not exist.
- The act held under the number is taken as the collection's. In two rows it is an ordinanza or
  a decreto ministeriale (both of 1987), types the series rarely holds, so there the premise that
  it is the act under that number rests on Normattiva's record alone.
- Regional law is not covered yet, and neither is the date of an act a regional law cites, nor whether
  that act exists.
- An act that does not exist is told from one the index lacks by the last number of its year. The premise
  is that a year held without gaps is held to its end, and it was checked on Normattiva's website for every
  act reported. The website cannot show a decree that was never published: "decreto del Presidente della
  Repubblica 13 gennaio 1978, n. 3237", on the statute of an association, may be one, and its verdict is
  uncertain. A wrong number below the last of its year is a citation of another act, and usually shows as
  a wrong date.
- A group of words written twice is found only where nothing but spaces stands between the two, so the count
  is a lower bound.

## Reproduce

```
python3 -I tools/fetch.py && python3 -I tools/akn.py       # the Constitution, with the codes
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
python3 -I tools/state/dates.py --replay                   # the dates on Normattiva's article pages, checked with no request (data/state-dates.jsonl)
python3 -I tools/state/findings.py                         # again, with those readings (data/state-vigenza.json, data/state-dates.jsonl)
python3 -I tools/state/gen_lean.py
lake build StateGen                                        # not in `lake build`: about 106,000 kernel checks
lake env lean AuditState.lean > results/state/axioms.txt
python3 -I tools/state/report.py --write
```
