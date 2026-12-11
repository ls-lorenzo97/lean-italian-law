<p align="center">
  <img src="assets/banner-en.svg" alt="Italian law in Lean, Il diritto italiano in Lean" width="880">
</p>

<p align="center"><b>English</b> · <a href="README.it.md">Italiano</a></p>

# Italian law in Lean

Italian law, written in Lean 4, so that a proof checker can check what the law says about itself and find where it fails.

The Constitution, the 48 acts of Normattiva's *Codici* collection, every state act on Normattiva since 1861 and the laws of the 20 Regions and the two autonomous Provinces are turned into structured data: acts, articles, commi and the references between them. Then the Lean kernel checks the references. Where a reference names an act, an article or a comma that is repealed or was never there, the failure is stated as a theorem and proved.

> **46,358 references in Italian law in force point to text that is repealed or absent:** 29,376 in state law and 16,982 in regional law. Each one is checked by the Lean kernel, in 179,989 theorems that use no axiom beyond `propext`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/chart-years-en-dark.svg">
  <img src="assets/chart-years-en-light.svg" alt="References to repealed text, by the year the text was repealed">
</picture>

## At a glance

| | State law | Regional law | Total |
|---|--:|--:|--:|
| Acts collected | 204,770 | 52,156 | 256,926 |
| Acts in force whose text was read | 80,720 | 17,231 | 97,951 |
| References judged | 548,018 | 345,676 | 893,694 |
| **References to repealed or absent text** | **29,376** | **16,982** | **46,358** |
| Impossible dates, past deadlines, words written twice | 525 | 139 | 664 |
| Saved by a redirect clause (reported apart) | 8,025 | 2,611 | 10,636 |
| Lean theorems checked by the kernel | 105,783 | 68,233 | 174,016 |

On top of these, the 48 codes are read in depth, article by article and comma by comma, with the 713 other laws they cite: 5,973 more theorems ([The codes, in depth](#the-codes-in-depth)). In all, 179,989 theorems.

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

## Where the broken references come from

Most references broke after they were written: 27,331 of the 29,376 in state law named a text that was in force when the citing act was made and was repealed later, and no one updated the reference. Only 462 were broken on the day they were written. The year 2008 alone, with the great simplification repeals, left 10,862 references behind. The repealing acts that left the most:

| Repealing act | References still pointing to what it repealed |
|---|--:|
| D.L. 25 giugno 2008, n. 112 | 5,729 |
| D.L. 22 dicembre 2008, n. 200 | 4,762 |
| D.Lgs. 13 dicembre 2010, n. 212 | 2,995 |
| L. 7 aprile 2025, n. 56 | 1,735 |
| D.Lgs. 3 aprile 2006, n. 152 | 974 |
| D.P.R. 8 giugno 2001, n. 327 | 927 |
| L. 31 dicembre 2009, n. 196 | 771 |
| l.r. Marche 5 settembre 1992, n. 46 | 564 |

## State law

Every act in Normattiva's open data: 204,770 acts from 1861 to 2026, 80,720 of them in force, downloaded on 9 and 10 December 2026. References are read only in the commi in force of live acts, and judged only when their words name one act and one provision.

| Fault | Already dead when written | Broke later | Timing unknown | Total |
|---|--:|--:|--:|--:|
| cites an act repealed in full | 242 | 20,890 | 833 | 21,965 |
| cites a repealed article | 181 | 5,530 | 518 | 6,229 |
| cites an article the act never had | 0 | 0 | 27 | 27 |
| cites a repealed comma | 39 | 911 | 32 | 982 |
| cites a comma the article does not have | 0 | 0 | 173 | 173 |
| **all** | **462** | **27,331** | **1,583** | **29,376** |

Also found: 61 impossible dates ("31 febbraio"), 58 deadlines already past on the day they were published, 406 words written twice. Reported apart, not counted above: 8,025 references whose dead text a redirect clause of the law points elsewhere, references to decree-laws that lapsed unconverted, and acts Normattiva lists as repealed but still serves as in force. Method, tiers, samples and timings: [`docs/state.md`](docs/state.md).

## Regional law

Normattiva publishes no regional law, so each Region's laws come from its own Assembly's database, or from the Gazzetta Ufficiale's series for the Regions where that site refused automated requests: 52,156 laws, regulations and decrees, downloaded in December 2026. A regional reference to a state act is judged against Normattiva.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/chart-regions-en-dark.svg">
  <img src="assets/chart-regions-en-light.svg" alt="References to repealed or absent text, by Region">
</picture>

| Region | Acts | Text in force read | References to dead text | Text faults | Reported apart |
|---|--:|--:|--:|--:|--:|
| Abruzzo | 2,205 | 0 | 0 | 0 | 381 |
| Basilicata | 2,360 | 351 | 313 | 3 | 266 |
| Calabria | 2,248 | 1,279 | 499 | 6 | 60 |
| Campania | 2,026 | 1,195 | 552 | 14 | 0 |
| Emilia-Romagna | 1,969 | 696 | 1,058 | 3 | 0 |
| Friuli-Venezia Giulia | 3,916 | 0 | 0 | 0 | 717 |
| Lazio | 2,841 | 1,570 | 1,784 | 15 | 170 |
| Liguria | 2,211 | 1,257 | 1,382 | 3 | 0 |
| Lombardia | 2,772 | 0 | 0 | 0 | 0 |
| Marche | 2,326 | 1,327 | 2,764 | 9 | 0 |
| Molise | 853 | 0 | 0 | 0 | 239 |
| Piemonte | 2,982 | 1,282 | 1,075 | 8 | 0 |
| Provincia di Bolzano | 1,519 | 0 | 0 | 0 | 84 |
| Provincia di Trento | 2,731 | 752 | 504 | 7 | 0 |
| Puglia | 2,729 | 2,023 | 1,403 | 29 | 0 |
| Sardegna | 2,629 | 2,011 | 2,335 | 9 | 31 |
| Sicilia | 3,141 | 0 | 0 | 0 | 1,214 |
| Toscana | 3,838 | 1,318 | 715 | 15 | 6 |
| Trentino-Alto Adige | 1,231 | 769 | 384 | 3 | 0 |
| Umbria | 2,289 | 1,401 | 2,214 | 15 | 0 |
| Valle d'Aosta | 1,664 | 0 | 0 | 0 | 253 |
| Veneto | 1,676 | 0 | 0 | 0 | 104 |
| **all** | **52,156** | **17,231** | **16,982** | **139** | **3,525** |

For Abruzzo, Friuli-Venezia Giulia, Lombardia, Molise, Provincia di Bolzano, Sicilia, Valle d'Aosta, Veneto the source gives only the original text of each law, with no word on whether it is still in force, or (Lombardia) only a catalogue of titles: their laws are read and their findings kept, but reported apart, never in the headline. A law of theirs is still judged as the target of other laws' references where its status is known. Sources, licences, method and samples: [`docs/regions.md`](docs/regions.md).

## The codes, in depth

The Constitution and the 48 acts of the *Codici* collection, 18,816 articles, from the Codice civile and the Codice penale to the codes of procedure and the codes of the last thirty years, downloaded on 9 December 2026.

| Check | Checked | Faults |
|---|--:|--:|
| References to an article that does not exist | 21,469 article references | 3 |
| References to a repealed article | (same) | 441 |
| References to a comma that does not exist or is repealed | 12,776 comma references | 42 |
| Citations of the 676 other laws the codes cite, to a repealed article | 2,536 citations | 141 |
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
| cites an act repealed in full | 38 of 40 | 40 of 40 |
| cites a repealed article | 40 of 40 | 40 of 40 |
| cites a repealed comma | 40 of 40 | 40 of 40 |
| impossible date | 60 of 60 | 17 of 19 |
| deadline already past on the day it was published | 58 of 58 | 19 of 22 |
| word written twice | 60 of 60 | 58 of 60 |

References to an article or a comma that is absent are not sampled but read one by one: in state law, 27 references to an absent article and 247 to an absent comma were read, and only the confirmed ones count. In the codes, 117 of 120 citations drawn at random were read right, and every fault reported was re-read and confirmed. Samples and their seeds: `results/*/verdicts.json`.

## Results files

| File | Holds | Rows |
|---|---|--:|
| [`results/state/findings.csv`](results/state/findings.csv) | every judged state finding: faults and the tiers reported apart, with the citing words | 41,391 |
| [`results/state/text-faults.csv`](results/state/text-faults.csv) | dates, deadlines and repeated words in state law | 525 |
| [`results/state/acts.csv`](results/state/acts.csv) | every act a state finding names, with its status and title | 16,730 |
| [`results/regions/findings.csv`](results/regions/findings.csv) | every judged regional finding | 25,937 |
| [`results/regions/text-faults.csv`](results/regions/text-faults.csv) | dates, deadlines and repeated words in regional law | 139 |
| [`results/regions/acts.csv`](results/regions/acts.csv) | every act a regional finding names, with its status and title | 10,277 |
| [`results/faults.csv`](results/faults.csv) | the codes: references to absent or repealed articles | 444 |
| [`results/checks/comma-faults.csv`](results/checks/comma-faults.csv) | the codes: references to absent or repealed commi | 42 |
| [`results/cited-faults.csv`](results/cited-faults.csv) | the codes' citations of other laws that fail | 168 |

The hand-read samples are in `results/*/verdicts.json`, the axiom audits in `results/*/axioms.txt`. Each row names its acts by their URN (`decreto.legge:2008-06-25;112`), the standard identifier of Italian legal acts.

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
- Only references whose words name one act and one provision are judged. Relative references ("articolo precedente") and letters of a comma ("lettera c)") are not checked, and the recall of the reader is not measured: the faults found are a floor, not a census.
- A comma reference is judged only where the article's commi can be counted without doubt.
- Seven Regions and Provinces publish only original texts, and Lombardia's texts site refused automated requests: their findings are reported apart.

## Sources and licence

**State law.** Fonte: Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca dello Stato, licenza CC BY 4.0. Testo non autentico e gratuito. **Regional law.** Each Region's source, with its terms, is listed in [`docs/regions.md`](docs/regions.md#sources) and in `data/sources-regions.json`, with the hash of every file read. The laws themselves are official acts, outside copyright (l. 633/1941, art. 5).

**Method.** This is the Italian counterpart of Lexifina's [lean-us-law](https://github.com/lexifina/lean-us-law) (US federal law) and Richardson Dackam's [lean-canadian-law](https://github.com/richardsondx/lean-canadian-law) (Canadian federal law). The code and the data here are independent work, written from scratch for Italian sources.

**Code licence:** not chosen yet.
