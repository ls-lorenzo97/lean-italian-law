<p align="center">
  <img src="assets/banner-en.svg" alt="Italian law in Lean, Il diritto italiano in Lean" width="880">
</p>

<p align="center"><b>English</b> · <a href="README.it.md">Italiano</a></p>

# Italian law in Lean

Italian law, written in Lean 4, so that a proof checker can check what the law says about itself and find where it fails.

The Constitution, the 48 acts of Normattiva's *Codici* collection, every state act on Normattiva since 1861 and the laws of the 20 Regions and the two autonomous Provinces are turned into structured data: acts, articles, commi and the references between them. Then the Lean kernel checks the references. Where a reference names an act, an article or a comma that is repealed or was never there, this is stated as a theorem and proved.

> **45,958 references in Italian law in force point to text that is repealed or absent:** 28,510 in state law and 17,448 in regional law. Each one is checked by the Lean kernel, in 191,009 theorems that use no axiom beyond `propext`.
>
> Not every one is an error to fix. A random sample of 200 of the state references was read one by one by Claude (an AI) against Normattiva's text in force on 16 December 2026. 93 were broken references in a rule that still has legal effect, 91 of them still in the count above: about 11,700 of the 28,510 (10,000-13,500), or 41.1% (95% interval 35.0%-47.4%). References found after the sample was drawn are in that total and not in the estimate, which is on the low side. About 5,000 of them are in rules still applied today, the others in rules overtaken in practice. Most of the rest sit in a rule that has spent its effect: a deadline gone by, a one-off measure, a closed set of past cases. The regional references have not been sampled. [How the sample was read](docs/state.md#which-faults-are-errors-to-fix).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/chart-years-en-dark.svg">
  <img src="assets/chart-years-en-light.svg" alt="References to repealed text, by the year the text was repealed">
</picture>

## At a glance

| | State law | Regional law | Total |
|---|--:|--:|--:|
| Acts indexed | 204,770 | 54,203 | 258,973 |
| Acts in force whose text is checked for faults | 80,701 | 18,229 | 98,930 |
| References judged | 591,869 | 460,533 | 1,052,402 |
| **References to repealed or absent text** | **28,510** | **17,448** | **45,958** |
| Impossible dates, past deadlines, words written twice | 805 | 289 | 1,094 |
| Citations of an act by a wrong date | 3,796 | not checked | 3,796 |
| Citations of an act that does not exist | 215 | not checked | 215 |
| Reported apart, not counted above | 18,646 | 31,060 | 49,706 |
| of which saved by a redirect clause | 8,860 | 5,641 | 14,501 |
| Lean theorems checked by the kernel | 105,757 | 79,273 | 185,030 |

On top of these, the 48 codes are read in depth, article by article and comma by comma, with the 676 other laws they cite: 5,979 more theorems ([The codes, in depth](#the-codes-in-depth)). In all, 191,009 theorems.

## Some of the findings

| Where | What the text says | What is wrong |
|---|---|---|
| Codice delle assicurazioni private, art. 344-decies | "l'aggiustamento per la volatilità di cui all'articolo 37-septies" | The code has no art. 37-septies: the volatility adjustment is art. 36-septies. |
| Disp. att. c.p.c., art. 128 | "a norma dell'art. 1633 secondo comma del Codice" | The Codice di procedura civile has no art. 1633; the rule meant is art. 163, second paragraph. |
| Codice civile, art. 2409-octiesdecies | "provvede senza indugio a norma dell'articolo 2386" | D.Lgs. 47/2026 rewrote this article citing art. 2386, which the same decree repealed. |
| Disp. att. c.c., art. 111-septies | "nel termine previsto all'articolo 223-duodecies del codice" | The Codice civile has no art. 223-duodecies; the disp. att. c.c. do: the reference names the wrong act. |
| Codice civile, art. 2625 (and artt. 2629-bis, 2635, 2638) | "diffusi tra il pubblico in misura rilevante ai sensi dell'articolo 116 del testo unico di cui al decreto legislativo 24 febbraio 1998, n. 58" | TUF art. 116 was repealed by L. 21/2024 with no clause redirecting references; four articles of the Civil Code still point to it. |
| Norme in materia ambientale (D.Lgs. 152/2006) | two articles numbered 298-bis | One number for two different articles, in Parte V and in Parte VI. |
| Codice di procedura penale, art. 347 | "anche anche" | A word written twice in the text in force. |

Each row is a kernel theorem and was read against Normattiva's text; the full lists are in [`docs/codes.md`](docs/codes.md).

## Where the references to dead text come from

Most references broke after they were written: 25,350 of the 28,510 in state law named a text that was in force when the citing act was made and was repealed later, and no one updated the reference. Only 524 were broken on the day they were written. The year 2008 alone, with the great simplification repeals, left 9,484 references behind in state and regional law. The repealing acts that left the most:

| Repealing act | References still pointing to what it repealed |
|---|--:|
| D.L. 22 dicembre 2008, n. 200 | 4,953 |
| D.L. 25 giugno 2008, n. 112 | 4,150 |
| D.Lgs. 13 dicembre 2010, n. 212 | 3,196 |
| L. 7 aprile 2025, n. 56 | 1,452 |
| D.Lgs. 3 aprile 2006, n. 152 | 1,345 |
| D.Lgs. 18 aprile 2016, n. 50 | 1,002 |
| D.L. 22 giugno 2012, n. 83 | 547 |
| D.P.R. 13 dicembre 2010, n. 248 | 508 |

## State law

Every act in Normattiva's open data: 204,770 acts from 1861 to 2026, 80,701 of them in force, downloaded on 9 and 10 December 2026. References are read only in the commi in force of live acts, and judged only when their words name one act and one provision.

These texts are older than the new tax codes. Since 1 January 2027 eight of them stand in the place of the income tax code (D.P.R. 917/1986), of most of the VAT decree (D.P.R. 633/1972) and of other tax acts, and say that references to what they repeal are to be read as references to their own articles. Until the texts are downloaded again, the old acts are judged here as they were in December 2026 ([docs/state.md](docs/state.md)).

| Kind | Already dead when written | Broke later | Timing unknown | Total |
|---|--:|--:|--:|--:|
| cites an act repealed in full | 275 | 18,618 | 1,708 | 20,601 |
| cites a repealed article | 189 | 5,597 | 628 | 6,414 |
| cites an article the act never had | 0 | 0 | 24 | 24 |
| cites a repealed comma | 60 | 1,135 | 62 | 1,257 |
| cites a comma the article does not have | 0 | 0 | 214 | 214 |
| **all** | **524** | **25,350** | **2,636** | **28,510** |

Also found: 60 impossible dates ("31 febbraio"), 62 deadlines already past on the day they were published, 439 words and 244 groups of words written twice ("su un su un"), 3,796 citations that name an act by a date it does not have ("legge 9 agosto 1990, n. 241": act 241 of 1990 is the law of 7 August), and 215 of an act that does not exist ("legge 26 giugno 1990, n. 1651": the acts of 1990 end at number 461). Reported apart, not counted above: 8,860 references whose dead text a redirect clause of the law points elsewhere, 3,728 that sit in a budget entry or a spending rule for years gone by, 4,383 in a rule that has run its course by its own words (an act about one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement for past years, a rule for named years gone by), 52 to a provision whose repeal the source itself leaves open, references to decree-laws that lapsed unconverted, and acts Normattiva lists as repealed but still serves as in force. Method, tiers, samples and timings: [`docs/state.md`](docs/state.md).

## Regional law

Normattiva publishes no regional law, so each Region's laws come from its own Assembly's database, or from the Gazzetta Ufficiale's series for the Regions where that site refused automated requests, downloaded in December 2026. Of the 54,203 laws, regulations and decrees indexed, 37,262 come with their article text, and the 18,229 laws in force whose source gives their article text are the ones checked for faults; the rest are read as the targets of references, or reported apart. A regional reference to a state act is judged against Normattiva.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/chart-regions-en-dark.svg">
  <img src="assets/chart-regions-en-light.svg" alt="References to repealed or absent text, by Region">
</picture>

| Region | Acts indexed | Laws checked | References to dead text | Text faults | Reported apart |
|---|--:|--:|--:|--:|--:|
| Abruzzo | 2,204 | 0 | 0 | 0 | 1,128 |
| Basilicata | 2,357 | 352 | 585 | 23 | 1,411 |
| Calabria | 2,237 | 1,277 | 753 | 13 | 962 |
| Campania | 2,026 | 1,195 | 1,023 | 24 | 681 |
| Emilia-Romagna | 1,969 | 696 | 904 | 11 | 863 |
| Friuli-Venezia Giulia | 3,916 | 0 | 0 | 0 | 3,878 |
| Lazio | 2,841 | 1,500 | 1,784 | 20 | 2,019 |
| Liguria | 2,207 | 1,145 | 990 | 7 | 957 |
| Lombardia | 2,762 | 0 | 0 | 0 | 1,087 |
| Marche | 2,326 | 1,325 | 1,117 | 11 | 3,335 |
| Molise | 852 | 0 | 0 | 0 | 621 |
| Piemonte | 2,982 | 1,281 | 1,375 | 24 | 590 |
| Provincia di Bolzano | 3,613 | 1,462 | 1,293 | 7 | 666 |
| Provincia di Trento | 2,731 | 752 | 1,609 | 15 | 811 |
| Puglia | 2,729 | 2,014 | 1,689 | 51 | 1,137 |
| Sardegna | 2,629 | 1,991 | 2,099 | 19 | 2,472 |
| Sicilia | 3,141 | 0 | 0 | 0 | 3,400 |
| Toscana | 3,838 | 1,314 | 930 | 46 | 542 |
| Trentino-Alto Adige | 1,231 | 769 | 181 | 3 | 398 |
| Umbria | 2,289 | 1,156 | 1,116 | 15 | 1,821 |
| Valle d'Aosta | 1,662 | 0 | 0 | 0 | 1,082 |
| Veneto | 1,661 | 0 | 0 | 0 | 1,199 |
| **all** | **54,203** | **18,229** | **17,448** | **289** | **31,060** |

For Abruzzo, Friuli-Venezia Giulia, Molise, Sicilia, Valle d'Aosta, Veneto the source gives only the original text of each law, with no word on whether it is still in force: their laws are read and what they cite is kept, but reported apart as "status not given", never in the headline. Lombardia's catalogue says which laws are in force and has no text: their text is the original one that the Gazzetta Ufficiale printed, which a later law may have changed, so what it cites is reported apart too. A law of any of these Regions still counts as the target of other laws' references where its status is known.

Where the source gives no status, what the Region's later laws repealed is read in their own words ([`results/regions/repeal-clauses.csv`](results/regions/repeal-clauses.csv)): 1,364 whole acts, 3,435 articles and 3,198 commi. A reference to one of them is judged.

Gaps in the sources (`results/regions/coverage.csv`): Abruzzo from 1987, no laws in 2000-2003 and 2017-2019; Friuli-Venezia Giulia from 1987; Lombardia no text for the laws of 1971-1986 and 2011-2023; Molise 1987-2013; Provincia di Bolzano no text for the laws of 1951-1954 and 1956-1957 and 1960-1962 and 1964-1965 and 1968-1969; Provincia di Trento no text for the laws of 1951-1952 and 1954-1957 and 1959 and 1963-1969; Valle d'Aosta from 1987; Veneto from 1987.

The 31,060 references reported apart, by reason:

| Reason | References |
|---|--:|
| own repeal: the citing law itself repealed what it names, as a transitional or saving rule | 2,499 |
| status not given: the citing law's source does not say whether it is still in force | 9,987 |
| original text: the citing law is in force, but its source gives only its original text | 1,748 |
| cured: a clause of the law redirects the reference | 5,641 |
| spent: a figure of a budget law for a year gone by, or a spending rule for years gone by | 7,632 |
| expired: a rule that has run its course, such as a term gone by, a law about one municipality or a rule for a time that is over, read one by one | 1,772 |
| named on purpose: a sentence that names the old law knowingly, for what was done under it, because it is gone, to keep it in force or to explain it, read one by one | 470 |
| repeal in doubt: the source's note, or the act that repeals, shows the cited law repealed only in part, on a condition, or not for the citing law | 710 |
| lapsed: the cited decree-law lapsed unconverted | 108 |
| probable: Normattiva lists the state act as repealed but serves it as in force | 295 |
| unconfirmed: the article or comma is absent, but a reading did not confirm the reference is wrong | 198 |
| **all** | **31,060** |

Sources, licences, method and samples: [`docs/regions.md`](docs/regions.md).

## Who cites a provision

Before a rule is changed or repealed one asks what points to it. `results/citations/` has the references that were read and judged, not only those that fail: 628,536 in state law and 672,217 in regional law (228,906 of them in laws whose source does not say whether they are in force). A command says which provisions cite an act, an article or a comma, with nothing to download:

```sh
python3 -I tools/who_cites.py "legge 23 agosto 1988, n. 400" 17
```

The article that most acts of state law cite is article 17 of L. 23 agosto 1988, n. 400: 834 acts.

The tools miss some citations. In pieces of the texts drawn at random and read by an AI, the tables have 80 of 94 citations of an article in state law and 70 of 82 in regional law; of the citations of a whole act, with no article, 12 of 18 and 21 of 24 (the law that converted a decree-law is left out on purpose). So a provision with no row is not proved to be cited by nobody. Files, counts, causes and the sample read against the texts: [`docs/citations.md`](docs/citations.md).

## The codes, in depth

The Constitution and the 48 acts of the *Codici* collection, 18,816 articles, from the Codice civile and the Codice penale to the codes of procedure and the codes of the last thirty years, downloaded on 9 December 2026.

| Check | Checked | Faults |
|---|--:|--:|
| References to an article that does not exist | 21,789 article references | 3 |
| References to a repealed article | (same) | 445 |
| References to a comma that does not exist or is repealed | 12,840 comma references | 42 |
| Citations of the 676 other laws the codes cite, to a repealed article | 2,586 citations | 142 |
| Citations that give a cited act the wrong type or date | | 14 |
| Impossible dates | 120,862 dates | 0 |
| Deadlines already past when the act was made | 1,184 deadlines | 10 |
| Words written twice | 957 candidates | 39 |

The kernel also checks each act's numbering (two articles 298-bis in the environment code, an art. 2212-septiesdecies without its sexiesdecies in the military code), and a first rules slice encodes the shares of an estate the Codice civile reserves to the family (artt. 537-544). Every table, every fault and every reading: [`docs/codes.md`](docs/codes.md).

## How it works

1. **Structure.** A reader turns each act's official text (Akoma Ntoso XML from Normattiva and the Regions, or the published text) into a Lean value: its articles in order, each with its designation (`2645-ter`, `648-ter.1`, `314/2`), its commi and whether it is repealed.
2. **References.** Every reference is read from the words ("articolo 52, secondo comma, del codice penale", "artt. 1120, 1121 e 1136", "articoli da 2 a 5"), resolved to one act and one provision, and written as Lean data with the position where the target should be. A reference that cannot be pinned down is set aside, never guessed.
3. **Proof.** For each group of acts a theorem states the exact list of references that fail, and `decide +kernel` proves it: the kernel looks every target up and confirms that the listed ones are repealed or absent and that every other judged reference is sound. No `sorry`, no `native_decide`, core Lean only; the axiom audit finds nothing beyond `propext`.
4. **Reading.** A reference that names dead text on purpose (in a repealing or amending clause, a quotation, a transitional rule, or one saved by a redirect clause) is not a fault. Each kind of finding was sampled at random and read against the text to measure how often the reading is right.

## How much to trust it

A theorem proves a statement about the text as it was read: that the cited provision is repealed or absent in the source. Whether the reading is right was measured on random samples, read against the text by Claude, the AI model that built this project, not by a person. Have a lawyer check a sample before relying on any single result.

| Finding | State law: confirmed | Regional law: confirmed |
|---|--:|--:|
| cites an act repealed in full | 37 of 40 | 38 of 40 |
| cites a repealed article | 40 of 40 | 40 of 40 |
| cites a repealed comma | 39 of 40 | 40 of 40 |
| impossible date | 60 of 60 | 17 of 19 |
| deadline already past on the day it was published | 61 of 61 | 19 of 22 |
| word written twice | 60 of 60 | 58 of 60 |
| group of words written twice | 224 of 229 | 138 of 138 |
| cites an act by a date that is not the act's | 59 of 60 | not checked |
| cites an act that does not exist | 176 of 194 | not checked |

References to an article or a comma that is absent are not sampled but read one by one: in state law, 32 references to an absent article and 399 to an absent comma were read, and only the confirmed ones count. In the codes, 117 of 120 citations drawn at random were read right, and every fault reported was re-read and confirmed. Samples and their seeds: `results/*/verdicts.json`.

These samples measure the reading: that the words name that provision and that it is dead. Whether the reference is an error anyone should fix is a separate question, answered by a second sample of 200 state references read against the text in force: about 41.1% (35.0%-47.4%) of those counted are, and most of the others sit in a rule that has spent its effect ([`docs/state.md`](docs/state.md#which-faults-are-errors-to-fix)).

## Results files

| File | Holds | Rows |
|---|---|--:|
| [`results/state/findings.csv`](results/state/findings.csv) | every judged state finding: faults and the tiers reported apart, with the citing words | 47,156 |
| [`results/state/text-faults.csv`](results/state/text-faults.csv) | dates, deadlines, repeated words and groups of words in state law | 805 |
| [`results/state/cited-dates.csv`](results/state/cited-dates.csv) | state law's citations of an act by a wrong date or of an act that does not exist, and those set aside | 9,122 |
| [`results/state/acts.csv`](results/state/acts.csv) | every act a state finding names, with its status and title | 17,605 |
| [`results/regions/findings.csv`](results/regions/findings.csv) | every judged regional finding | 48,508 |
| [`results/regions/text-faults.csv`](results/regions/text-faults.csv) | dates, deadlines, repeated words and groups of words in regional law | 289 |
| [`results/regions/acts.csv`](results/regions/acts.csv) | every act a regional finding names, with its status and title | 16,019 |
| [`results/regions/repeal-clauses.csv`](results/regions/repeal-clauses.csv) | what later regional laws repealed, where the source gives no status | 7,997 |
| [`results/citations/state.csv`](results/citations/state.csv) | who cites whom: every judged reference of a state act to another act | 410,779 |
| [`results/citations/state-own.csv`](results/citations/state-own.csv) | the same for the references of a state act to its own articles | 184,525 |
| [`results/citations/regions.csv`](results/citations/regions.csv) | every judged reference of a regional act to another act | 467,432 |
| [`results/citations/regions-own.csv`](results/citations/regions-own.csv) | the same for the references of a regional act to its own articles | 176,692 |
| [`results/faults.csv`](results/faults.csv) | the codes: references to absent or repealed articles | 448 |
| [`results/checks/comma-faults.csv`](results/checks/comma-faults.csv) | the codes: references to absent or repealed commi | 42 |
| [`results/cited-faults.csv`](results/cited-faults.csv) | the codes' citations of other laws that fail | 170 |

The hand-read samples are in `results/*/verdicts.json`, the axiom audits in `results/*/axioms.txt`. The sample read against the text in force is in `data/state-sample.json`, one reading per row with its reason, and counted in `results/state/sample.json`. Each row names its acts by their URN (`decreto.legge:2008-06-25;112`), the standard identifier of Italian legal acts.

## Build

```sh
lake build                 # the codes, the laws they cite, the further checks
lake build StateGen        # every state act
lake build RegionGen       # every regional act
python3 -m pytest -q tests
```

Lean 4.36.0, core only, no dependencies. The state build takes about 21 minutes on 4 cores; no single Lean process needs more than 3.5 GB. How to rebuild every generated file from the official sources: [REPRODUCE.md](REPRODUCE.md).

## Limits

- The text is the free consolidated text of Normattiva and of the Regions' databases, which is not the authentic text: only the Gazzetta Ufficiale and the regional bulletins are.
- "Repealed" means the source shows the provision as repealed. A reference may still work through a transitional rule; references saved by a redirect clause are read and reported apart.
- Only references whose words name one act and one provision are judged. Relative references ("articolo precedente") and letters of a comma ("lettera c)") are not checked, and the tools miss some of the others: they have 183 of 218 citations in pieces drawn at random and read by an AI. The references found are a floor, not a census.
- A comma reference is judged only where the article's commi can be counted without doubt.
- Seven Regions and Provinces are read in the original text of their laws, because their sources give no other or their sites refuse automated requests: their findings are reported apart.
- The regional sources have gaps, listed under Regional law: a law a source does not hold is not read, and a reference to it is not judged.
- The "spent" tier and, in state law, the "expired" tier are rules on words, checked by sample: a budget entry or a term that hides a lasting rule can be in them, and so can a sentence whose term has passed but whose effect stands (a building listed on an application made by a date). A rule for named years gone by ("per l'anno 1993") only proposes a sentence, and a reading of it by Claude (an AI) decides (`data/state-expired-reviews.json`). In regional law all the rules of the "expired" tier only propose, and a reading decides (`data/region-expired-reviews.json`).
- A reference to dead text is not always an error to fix. The "spent" tier takes out budget entries and spending rules for past years, the "expired" tier the rules that have run their course: an act about one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement for past years, a rule for named years gone by and, in regional law, a rule for a time that is over ("until the new regulation"). A rule that has run its course but that these patterns do not catch is still counted in the headline, and so is a sentence read as one that can go both ways. The sample in [docs/state.md](docs/state.md#which-faults-are-errors-to-fix) tells how many there are in state law; regional law has no such sample.
- A law can name an old one on purpose, for what was done under it, because it is gone, to keep it in force or to explain it. In regional law a reading of the sentence by Claude (an AI) takes such a reference out of the headline (`data/region-purpose-reviews.json`), where the day of the repeal or the words propose the sentence. In state law nobody has read them yet: they are counted in the headline.

## Sources and licence

**State law.** Fonte: Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca dello Stato, licenza CC BY 4.0. Testo non autentico e gratuito. **Regional law.** Each Region's source, with its terms, is listed in [`docs/regions.md`](docs/regions.md#sources) and in `data/sources-regions.json`, with the hash of every file read. The laws themselves are official acts, outside copyright (l. 633/1941, art. 5).

**Method.** This is the Italian counterpart of Lexifina's [lean-us-law](https://github.com/lexifina/lean-us-law) (US federal and state law) and Richardson Dackam's [lean-canadian-law](https://github.com/richardsondx/lean-canadian-law) (Canadian federal law). The code and the data here are independent work, written from scratch for Italian sources.

**How to cite.** If you use the code, the data or the findings, in an article, a paper, a product or another repository, please cite:

> Lorenzo Schiavone, *Italian law in Lean*, 2026, https://github.com/ls-lorenzo97/lean-italian-law

```bibtex
@software{schiavone_italian_law_in_lean,
  author = {Schiavone, Lorenzo},
  title  = {Italian law in Lean},
  year   = {2026},
  url    = {https://github.com/ls-lorenzo97/lean-italian-law}
}
```

The "Cite this repository" button on GitHub gives the same citation, from [`CITATION.cff`](CITATION.cff). The numbers change as the sources are read again: with a number, give the commit or the day you read it. A text taken from a source also needs the source's own credit, above.

**Licence of the code:** [MIT](LICENSE), © 2026 Lorenzo Schiavone: every copy of the code, or of a substantial part of it, must keep this notice and the licence text.

**Licence of the findings and reports** (everything in `results/` and `docs/`): [CC BY 4.0](LICENSE-DATA), © 2026 Lorenzo Schiavone: you may republish and adapt them, for any purpose, if you credit Lorenzo Schiavone with the citation above, link to the licence and say what you changed.

Neither licence covers the texts and data taken from the sources, even where a finding quotes them: they keep the sources' terms, above.
