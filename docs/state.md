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
| cites an act repealed in full | 242 | 20,890 | 833 | 21,965 | 16,093 | 8,550 |
| cites a repealed article | 181 | 5,530 | 518 | 6,229 | 5,190 | 2,803 |
| cites an article the act never had | 0 | 0 | 27 | 27 | 26 | 24 |
| cites a repealed comma | 39 | 911 | 32 | 982 | 933 | 511 |
| cites a comma the article does not have | 0 | 0 | 173 | 173 | 166 | 123 |
| **all faults** | **462** | **27,331** | **1,583** | **29,376** | **21,943** | **12,011** |

The faults sit in 9,956 live acts. Judged references: 548,018 (414,864 to an article that is there, and to its comma where the article's commi are numbered without doubt, 91,763 to a live act as a whole).

593 of the faults cite a text whose repeal was enacted before the citing act. Read in the text in force on the citing act's date (data/state-vigenza.json), 462 were already out of force (born broken), 124 were still in force (the repeal took effect later: broken later) and 7 are left without a timing.

Reported apart, not in the headline:

| Tier | Result | References | Citing provisions |
|---|---|--:|--:|
| cured: the dead text is cited, but a clause of the law redirects the reference | cites an act repealed in full | 6,791 | 4,705 |
| cured: the dead text is cited, but a clause of the law redirects the reference | cites a repealed article | 1,164 | 935 |
| cured: the dead text is cited, but a clause of the law redirects the reference | cites a repealed comma | 70 | 69 |
| lapsed: mostly deliberate references within chains of reiterated decree-laws | cites a decree-law that lapsed unconverted | 161 | 133 |
| probable: Normattiva's own data disagree with themselves | cites an act Normattiva lists as repealed but still serves as in force | 3,755 | 2,848 |
| unconfirmed: the article or comma is absent from Normattiva's text, but a reading did not confirm the reference is wrong (data/state-reviews.json) | cites a comma the article does not have | 74 | 65 |

Of the 8,025 cured references, 6,008 are covered by the plain words of their redirect clause; for 2,017 the clause sets a condition, or can be read more narrowly, and that was not checked reference by reference (data/state-cures.json).

| Read in full | References read | Confirmed (faults) | Not confirmed |
|---|--:|--:|--:|
| cites an article the act never had | 27 | 27 | 0 |
| cites a comma the article does not have | 247 | 173 | 74 |

| Text fault | Occurrences | Acts |
|---|--:|--:|
| impossible date | 61 | 59 |
| deadline already passed on the day the words were published | 58 | 46 |
| word written twice | 406 | 332 |

| Sample | Population (distinct references / groups) | Read | Confirmed | Wilson 95% lower bound |
|---|--:|--:|--:|--:|
| fault:act-repealed | 21,311 / 8,550 | 40 | 38 | 0.835 |
| fault:article-repealed | 6,081 / 2,803 | 40 | 40 | 0.912 |
| fault:comma-repealed | 964 / 511 | 40 | 40 | 0.912 |
| text:date | 61 / 61 | 60 | 60 | 0.940 |
| text:deadline | 58 / 58 | 58 | 58 | 0.938 |
| text:repeat | 385 / 378 | 60 | 60 | 0.940 |
| cured:act-repealed | 6,595 / 1,707 | 20 | 15 | 0.531 |
| cured:article-repealed | 1,145 / 512 | 20 | 15 | 0.531 |
| lapsed:act-lapsed | 161 / 126 | 30 | 7 | 0.118 |
| probable:act-repeal-listed | 3,667 / 1,111 | 20 | 20 | 0.839 |

| Stage | Wall time |
|---|--:|
| parse (tools/state/parse.py --jobs 3, both modes) | 20 min 04 s |
| index (tools/state/index.py) | 0 min 39 s |
| references (tools/state/refs.py --jobs 4) | 2 min 11 s |
| text checks (tools/state/texts.py) | 1 min 12 s |
| findings (tools/state/findings.py) | 0 min 10 s |
| Lean generation (tools/state/gen_lean.py) | 0 min 12 s |
| kernel checks (lake build StateGen) | 21 min 16 s |
| axiom audit (lake env lean AuditState.lean) | 0 min 19 s |

Measured on a cloud container with 4 vCPU and 15 GB of memory. The parse time is the last full run (3 jobs); two later fixes to the reader re-read only the acts they touch, in 17 s. Downloading the exports is not timed: it depends on the Normattiva API. The largest single Lean process in the kernel checks peaked at 3.4 GB; Lake runs up to 4 at a time here.
<!-- /numbers -->

**Reported apart** are four tiers that are not counted as faults. *Cured*: the cited text is dead,
but the words of a redirect clause cover the reference ("i riferimenti al decreto legislativo n. 50
del 2016 si intendono riferiti alle corrispondenti disposizioni del codice"), so the law itself says
how to read the old words (see "Redirect clauses"). *Lapsed*: the cited act is a decree-law that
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
others. Seven clauses set a condition, or can be read more narrowly, and that was not checked
reference by reference. By far the largest is article 2115 of the military code, which redirects
only the references to provisions "riprodotti nel presente codice e nel regolamento" (1,832
references). Their references stay cured and are counted apart in the sentence under the tiers
table; in the samples they are read as uncertain, which counts as not confirmed. A clause that
redirects to "the corresponding provisions" counts as covering a reference even where no provision
corresponds.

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
- A comma is judged missing or repealed only where the cited article's commi are numbered from 1
  and no number is used twice. Elsewhere a reference to a comma counts as fine once its article is
  there, so "judged fine" does not mean every cited comma was found.
- An article numbered "01", put before article 1 by a later act, takes the designation of article
  1. Where one of the two is repealed and the other is not, the pair is read as live (decreto-legge
  23 giugno 1995, n. 244: its article 1 is repealed, its article 01 is not).
- What a redirect clause covers is a reading of its words, by Claude, not a ruling. The clauses that
  name no act were searched in the repealing acts dated 1958 or later; 257 faults have an older
  repealer that was not searched, and 89 have a stub note that names none. A clause in a third act,
  neither the repealer nor one that names the dead act, is not found. A clause that was itself
  repealed later is not applied (article 184 of the privacy code of 2003: 133 faults). Among the
  clauses that name a dead act without the extractor listing them, only those for acts with eight
  or more faulty references were read in full. On a new run, a clause the extractor lists and no
  one has read keeps its references cured, and a test names it.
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
  them are published faults (S000252, S000317, S000327, S000342), and in all four the text kept
  is the act the words name.
- 96 files of the exports were not read in the run these results come from. A download of 10
  December 2026 shows what they are. 25 of them hold their XML as base64 text (22 acts; decreto legislativo 25 settembre 2026, n. 186 and decreto-legge 16
  ottobre 2026, n. 185 are in no other file). The reader now decodes them, but the results on this
  page were not regenerated: those two acts enter at the next full run. The other 71 are members of
  the royal decrees collection cut at 1 MiB; the yearly exports hold all 71 acts whole, and the
  index reads the yearly export first.
- Regional law is not covered yet.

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
python3 -I tools/state/findings.py
python3 -I tools/state/vigenza.py                          # repeals dated before the citing act: the text in force on its date
python3 -I tools/state/findings.py                         # again, with those readings (data/state-vigenza.json)
python3 -I tools/state/gen_lean.py
lake build StateGen                                        # not in `lake build`: about 106,000 kernel checks
lake env lean AuditState.lean > results/state/axioms.txt
python3 -I tools/state/report.py --write
```
