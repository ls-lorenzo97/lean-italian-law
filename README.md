# Italian law in Lean

The Italian Constitution and the whole of Normattiva's *Codici* collection as Lean 4 values: 48 acts, from the Codice civile and the Codice penale to the codes of procedure, the codes of the last thirty years and their implementing rules. Every article reference the extractor finds inside and between them is checked by the Lean kernel.

Beyond the codes, the same checks run over every state act on Normattiva (204,770 acts since 1861) and every regional act (52,156, all 20 Regions and both autonomous Provinces): 46,358 references in the text in force name an act, article or comma that is repealed or absent, each stated and proved as a kernel theorem with no axiom beyond `propext` (see [All state law](#all-state-law) and [Regional law](#regional-law)).

This follows the method of Lexifina's formalization of US federal law and Richardson Dackam's formalization of Canadian federal law: official structured text becomes Lean data, and lists of faults are stated as theorems the kernel must prove. The code and data here are written from scratch for Italian sources.

## What is formalized

| Act | Enacted by | Text as of | Articles | Shown as repealed |
|---|---|---|---:|---:|
| Costituzione (articles 1-139) |  | 2026-12-09 | 139 | 5 |
| Costituzione, disposizioni transitorie e finali |  | 2026-12-09 | 18 | 0 |
| Disposizioni sulla legge in generale (preleggi) | R.D. 16 marzo 1942, n. 262 | 2026-11-20 | 31 | 15 |
| Codice civile | R.D. 16 marzo 1942, n. 262 | 2026-11-20 | 3,250 | 206 |
| Codice penale | R.D. 19 ottobre 1930, n. 1398 | 2026-11-11 | 1,001 | 104 |
| Codice di procedura civile | R.D. 28 ottobre 1940, n. 1443 | 2026-03-05 | 1,056 | 128 |
| Codice penale militare di pace | R.D. 20 febbraio 1941, n. 303 | 2026-11-11 | 438 | 20 |
| Codice penale militare di guerra | R.D. 20 febbraio 1941, n. 303 | 2026-11-11 | 302 | 12 |
| Disposizioni di coordinamento, transitorie e di attuazione dei codici penali militari | R.D. 9 settembre 1941, n. 1023 | 2025-12-12 | 58 | 1 |
| Disposizioni di attuazione del codice di procedura civile | R.D. 18 dicembre 1941, n. 1368 | 2026-02-10 | 307 | 34 |
| Disposizioni per l'attuazione del codice civile e disposizioni transitorie | R.D. 30 marzo 1942, n. 318 | 2026-04-29 | 314 | 34 |
| Codice della navigazione | R.D. 30 marzo 1942, n. 327 | 2026-05-13 | 1,356 | 93 |
| Regolamento per l'esecuzione del codice della navigazione (navigazione marittima) | D.P.R. 15 febbraio 1952, n. 328 | 2026-05-26 | 557 | 96 |
| Codice postale e delle telecomunicazioni | D.P.R. 29 marzo 1973, n. 156 | 2026-02-10 | 414 | 260 |
| Codice di procedura penale | D.P.R. 22 settembre 1988, n. 447 | 2026-12-02 | 907 | 37 |
| Norme di attuazione, di coordinamento e transitorie del codice di procedura penale | D.Lgs. 28 luglio 1989, n. 271 | 2026-12-02 | 324 | 29 |
| Regolamento per l'esecuzione del codice di procedura penale | D.M. 30 settembre 1989, n. 334 | 2025-12-12 | 36 | 3 |
| Nuovo codice della strada | D.Lgs. 30 aprile 1992, n. 285 | 2026-05-16 | 266 | 3 |
| Regolamento di esecuzione e di attuazione del nuovo codice della strada | D.P.R. 16 dicembre 1992, n. 495 | 2026-10-30 | 409 | 4 |
| Disposizioni sul processo tributario | D.Lgs. 31 dicembre 1992, n. 546 | 2026-05-12 | 94 | 4 |
| Codice in materia di protezione dei dati personali | D.Lgs. 30 giugno 2003, n. 196 | 2026-11-24 | 222 | 115 |
| Codice delle comunicazioni elettroniche | D.Lgs. 1 agosto 2003, n. 259 | 2026-09-23 | 267 | 17 |
| Codice dei beni culturali e del paesaggio | D.Lgs. 22 gennaio 2004, n. 42 | 2026-11-25 | 194 | 7 |
| Codice della proprietà industriale | D.Lgs. 10 febbraio 2005, n. 30 | 2026-10-30 | 291 | 2 |
| Codice dell'amministrazione digitale | D.Lgs. 7 marzo 2005, n. 82 | 2026-11-11 | 123 | 33 |
| Codice della nautica da diporto | D.Lgs. 18 luglio 2005, n. 171 | 2026-09-23 | 97 | 14 |
| Codice del consumo | D.Lgs. 6 settembre 2005, n. 206 | 2026-12-06 | 254 | 49 |
| Codice delle assicurazioni private | D.Lgs. 7 settembre 2005, n. 209 | 2026-10-30 | 613 | 52 |
| Norme in materia ambientale | D.Lgs. 3 aprile 2006, n. 152 | 2026-11-12 | 454 | 32 |
| Codice delle pari opportunità tra uomo e donna | D.Lgs. 11 aprile 2006, n. 198 | 2026-06-11 | 74 | 18 |
| Codice dei contratti pubblici (2006) | D.Lgs. 12 aprile 2006, n. 163 | 2025-12-12 | 274 | 274 |
| Regolamento di attuazione del codice della proprietà industriale | D.M. 13 gennaio 2010, n. 33 | 2025-12-12 | 83 | 0 |
| Codice dell'ordinamento militare | D.Lgs. 15 marzo 2010, n. 66 | 2026-10-30 | 2,543 | 208 |
| Codice del processo amministrativo | D.Lgs. 2 luglio 2010, n. 104 | 2026-09-23 | 139 | 0 |
| Codice del processo amministrativo, allegato 2: norme di attuazione | D.Lgs. 2 luglio 2010, n. 104 | 2026-09-23 | 19 | 0 |
| Codice del processo amministrativo, allegato 3: norme transitorie | D.Lgs. 2 luglio 2010, n. 104 | 2026-09-23 | 3 | 0 |
| Codice del processo amministrativo, allegato 4: norme di coordinamento e abrogazioni | D.Lgs. 2 luglio 2010, n. 104 | 2026-09-23 | 4 | 0 |
| Regolamento di esecuzione del codice dei contratti pubblici (2010) | D.P.R. 5 ottobre 2010, n. 207 | 2025-12-12 | 359 | 255 |
| Codice della normativa statale in tema di ordinamento e mercato del turismo | D.Lgs. 23 maggio 2011, n. 79 | 2025-12-12 | 77 | 0 |
| Codice delle leggi antimafia e delle misure di prevenzione | D.Lgs. 6 settembre 2011, n. 159 | 2026-12-02 | 141 | 0 |
| Codice dei contratti pubblici (2016) | D.Lgs. 18 aprile 2016, n. 50 | 2025-12-12 | 222 | 222 |
| Codice di giustizia contabile | D.Lgs. 26 agosto 2016, n. 174 | 2025-12-12 | 221 | 0 |
| Codice di giustizia contabile, allegato 2: norme di attuazione | D.Lgs. 26 agosto 2016, n. 174 | 2025-12-12 | 26 | 0 |
| Codice di giustizia contabile, allegato 3: norme transitorie e abrogazioni | D.Lgs. 26 agosto 2016, n. 174 | 2025-12-12 | 4 | 0 |
| Codice del Terzo settore | D.Lgs. 3 luglio 2017, n. 117 | 2026-09-23 | 106 | 0 |
| Codice della protezione civile | D.Lgs. 2 gennaio 2018, n. 1 | 2026-12-08 | 53 | 0 |
| Codice della crisi d'impresa e dell'insolvenza | D.Lgs. 12 gennaio 2019, n. 14 | 2026-12-02 | 415 | 7 |
| Codice dei contratti pubblici (2023) | D.Lgs. 31 marzo 2023, n. 36 | 2026-12-02 | 233 | 1 |
| Codice degli incentivi | D.Lgs. 27 novembre 2025, n. 184 | 2026-09-23 | 28 | 0 |
| **Total** | | | **18,816** | **2,394** |

Downloaded from Normattiva on 2026-12-09: the *Codici* collection as one download of consolidated text in AKN format (40 files; some hold more than one act, such as the two military penal codes or the annexes of the administrative and accounting procedure codes), and the Constitution article by article as in force that day. "Text as of" is the date Normattiva gives each consolidated text. Designations keep their full form: `2645-ter`, `648-ter.1`, `314/2`, `2212-septiesdecies`, `XIII`.

## How the checking works

1. **Structure.** Each act is a Lean list of articles in source order: designation (number, latin suffix rank, dot sub-number, slash index) and a repealed flag.
2. **References.** Each citation carries the cited designation and the position where the generator says it sits. The kernel looks up that position and compares. A citation that fails is reported as dangling only if the kernel also finds the designation nowhere in the target act, so a wrong position cannot fake a fault. Each shard states its exact fault lists as theorems proved by `decide +kernel`.
3. **Numbering.** For every act the kernel proves the designations strictly increase (no duplicates, no out-of-order articles) and that every `ter` has its `bis`, every `.2` its `.1`, or lists the exceptions as a theorem.

Citations in the old codes are mostly plain text, so they are **extracted by pattern** ("articolo 52, secondo comma, del codice penale", "artt. 1120, 1121 e 1136", "articoli da 2 a 5") and **resolved by proof**. The tagged AKN references are used where present and agree with the words. A citation is only attached to an act when the words in between are comma, letter or number qualifiers; anything less certain is set aside as unresolved rather than guessed.

The newer codes need a few more rules, each with tests: "del codice" in implementing rules means their parent code, and a bare number they lack is looked up there; citations inside a provision that amends or repeals another act, inside quotation marks, or in a bracketed source note are set aside; text written before a code was enacted does not cite it; a lettered list after "del codice:" belongs to that code.

No `sorry`, no `native_decide`, core Lean only (`v4.36.0`). Axiom audit of all 418 theorems: only `propext`.

## Results

- **21,469** article references inside and between these 48 acts were checked.
- **3** point to an article that does not exist (below).
- **441** point to an article Normattiva shows as repealed or replaced. All are in [`results/faults.csv`](results/faults.csv).
- Not counted: **235** citations name a provision as it was, on purpose (69 of them a repealed article), and are set aside as *historical*: 101 in an amending comma, 45 in a source note after the rubric, 42 in a repealing comma, 17 citing an article the citing act itself repealed, 12 naming a past measure taken under the repealed article, 8 in a source note in the heading, 6 among the old references of a redirect clause, 3 keeping repealed rules on purpose for pending matters, 1 in quoted words. They are listed with their reason in [`results/historical.csv`](results/historical.csv); the ones read one by one are in [`results/historical-readings.json`](results/historical-readings.json).
- Numbering: 2 order breaks and 1 suffix gap across all acts (2,302 articles carry a suffix or sub-number; of the 1,326 that need a predecessor, all but 1 have one).
- Source anomaly: c.c. art. 1159-bis is headed "Art. 1159." in its own text on Normattiva.
- Source anomaly: c. nav. art. 116-bis is headed "Art. 116." in its own text on Normattiva.
- Source anomaly: Normattiva's file names c.p.m.g. art. 22 "art. 33"; the article's own heading was followed.
- Source anomaly: Normattiva's file names c.p.m.g. art. 232 "art. 231"; the article's own heading was followed.

### References to articles that do not exist

| Citing | Cites | What was found |
|---|---|---|
| disp. att. c.p.c. art. 128 | c.p.c. art. 1633 | Disp. att. c.p.c. art. 128, first paragraph: 'a norma dell'art. 1633 secondo comma del Codice'. The c.p.c. has no art. 1633. The decree it describes (days and hours of first-appearance hearings) is the one of c.p.c. art. 163, second paragraph, so this reads as a transcription error for '163'. The paragraph also looks superseded by the next one, which Normattiva prints after it. |
| disp. att. c.c. art. 111-septies | c.c. art. 223-duodecies | Disp. att. c.c. art. 111-septies (inserted by D.Lgs. 6/2003): 'nel termine previsto all'articolo 223-duodecies del codice'. In the same article 'del codice' means the Codice civile (artt. 2513, 2135, 2522). The Codice civile has no art. 223-duodecies; the disp. att. c.c. do (art. 223-duodecies). The reference names the wrong act. |
| c.a.p. art. 344-decies | c.a.p. art. 37-septies | Codice delle assicurazioni private art. 344-decies, comma 5: 'l'aggiustamento per la volatilita' di cui all'articolo 37-septies'. The code has no art. 37-septies; the volatility adjustment is art. 36-septies ('Aggiustamento per la volatilita' della pertinente struttura per scadenza dei tassi di interesse privi di rischio'). |

### Numbering faults

- Codice della nautica da diporto: order break: art. 39-bis stands before art. 1. Normattiva's AKN file places art. 39-bis (Anagrafe nazionale delle patenti nautiche) first in the body. A placement error of the file, not of the law.
- Norme in materia ambientale: order break: two articles numbered 298-bis. D.Lgs. 152/2006 has two articles 298-bis: 'Disposizioni particolari per installazioni e stabilimenti che producono biossido di titanio' (Parte V) and 'Principi generali' (Parte VI). A real duplicate number in the law.
- Codice dell'ordinamento militare: gap: art. 2212-septiesdecies without art. 2212-sexiesdecies. The Codice dell'ordinamento militare goes from 2212-quindecies to 2212-septiesdecies in Normattiva's file, and the word 'sexiesdecies' appears nowhere in it as an article. Whether the official text has an art. 2212-sexiesdecies was not checked.

### References to repealed articles

**Left behind by the repeals of 2026.** 20 references still point to articles repealed in 2026.

*D.Lgs. 7 maggio 2026, n. 91* (6 references). Whether that act redirects old references with a general clause has not been checked; if it does, these still work through it.

| Citing | Cites | Text |
|---|---|---|
| c.p.o. art. 17 | c.p.o. art. 18 | ...limiti delle disponibilita' del Fondo di cui all'articolo 18, i criteri e le modalita'... |
| c.p.o. art. 37 | c.p.o. art. 18 | ...provvedimento da versarsi al Fondo di cui all'articolo 18 e la revoca dei benefici di cui... |
| c.p.o. art. 43 | c.p.o. art. 8 | ...possono essere promosse dal Comitato di cui all'articolo 8 e dalle consigliere e dai... |
| c.p.o. art. 45 | c.p.o. art. 8 | ...accertamento provvede il Comitato di cui all'articolo 8. 3. La quota del Fondo di... |
| c.p.o. art. 47 | c.p.o. art. 8 | ...e su indicazione del Comitato di cui all'articolo 8, determina, con apposito decreto,... |
| c.p.o. art. 48 | c.p.o. art. 10 | ...rispettiva attivita', il Comitato di cui all'articolo 10, e la consigliera o il... |

*L. 21 aprile 2026, n. 75* (2 references). That act has no general clause redirecting old references, so none of them is saved by one (read by Claude in Normattiva's text; see [`results/redirect-check.json`](results/redirect-check.json)).

| Citing | Cites | Text |
|---|---|---|
| c.p. art. 517-ter | c.p. art. 517-bis | ...di cui agli articoli 474-bis, 474-ter, secondo comma, e 517-bis, secondo comma. I delitti... |
| D.Lgs. 36/2023 art. 98 | c.p. art. 516 (via range) | ...contro l'industria e il commercio di cui agli articoli da 513 a 517 del codice penale; 4)... |

*D.Lgs. 27 marzo 2026, n. 47* (12 references). That act has no general clause redirecting old references, so none of them is saved by one (read by Claude in a copy of the Gazzetta Ufficiale text; see [`results/redirect-check.json`](results/redirect-check.json)). The decree wrote one of them itself: it rewrote art. 2409-octiesdecies c.c. citing art. 2386, which it repealed in the same article.

| Citing | Cites | Text |
|---|---|---|
| c.c. art. 2409-octiesdecies | c.c. art. 2386 | ...possibile, provvede senza indugio a norma dell'articolo 2386 scegliendo persona provvista... |
| c.c. art. 2477 | c.c. art. 2409 | ...imprese. Si applicano le disposizioni dell'articolo 2409 anche se la societa' e' priva di... |
| c.c. art. 2544 | c.c. art. 2409-octies | ...il sistema di amministrazione di cui all'articolo 2409-octies, i possessori di strumenti... |
| c.c. art. 2544 | c.c. art. 2409-sexiesdecies | ...il sistema di amministrazione di cui all'articolo 2409-sexiesdecies. agli amministratori... |
| c.c. art. 2545-quindecies | c.c. art. 2409 | ...fatti previsti dall'articolo 2409 possono essere denunciati al tribunale dai soci che... |
| disp. att. c.c. art. 92 | c.c. art. 2409 | ...decreto, previsto dall'articolo 2409 del codice, che nomina l'amministratore giudiziario... |
| disp. att. c.c. art. 103 | c.c. art. 2409 | ...provvedimenti del tribunale previsti dall'articolo 2409 del codice sono disposti con... |
| c.a.p. art. 238 | c.c. art. 2409 | ...o di riassicurazione non si applica l'articolo 2409 del codice civile. Se vi e' fondato... |
| c.a.p. art. 305 | c.c. art. 2409 | ...l'adozione dei provvedimenti previsti dall'articolo 2409 del codice civile ovvero allo... |
| c.t.s. art. 29 | c.c. art. 2409 | ...pubblico ministero possono agire ai sensi dell'articolo 2409 del codice civile, in quanto... |
| c.t.s. art. 29 | c.c. art. 2408 | ...l'organo di controllo deve agire ai sensi dell'articolo 2408, secondo comma, del codice... |
| c.c.i.i. art. 291 | c.c. art. 2409 | ...liquidazione giudiziale, la denuncia di cui all'articolo 2409 del codice... |

All 441 references to repealed articles, by act (pairs with fewer than 3 are summed in the last row; every row is in [`results/faults.csv`](results/faults.csv)):

| Citing act | Cites a repealed article of | References |
|---|---|---:|
| Regolamento di esecuzione del codice dei contratti pubblici (2010) | Codice dei contratti pubblici (2006) | 146 |
| Regolamento di esecuzione del codice dei contratti pubblici (2010) | itself | 47 |
| Codice penale | itself | 27 |
| Codice dell'ordinamento militare | itself | 18 |
| Codice civile | itself | 17 |
| Regolamento per l'esecuzione del codice della navigazione (navigazione marittima) | itself | 16 |
| Norme in materia ambientale | itself | 15 |
| Disposizioni di attuazione del codice di procedura civile | Codice di procedura civile | 12 |
| Codice del consumo | itself | 9 |
| Codice penale militare di pace | itself | 8 |
| Disposizioni per l'attuazione del codice civile e disposizioni transitorie | Codice civile | 8 |
| Disposizioni di attuazione del codice di procedura civile | itself | 7 |
| Codice della navigazione | itself | 7 |
| Regolamento per l'esecuzione del codice della navigazione (navigazione marittima) | Codice della navigazione | 7 |
| Codice postale e delle telecomunicazioni | itself | 6 |
| Codice delle pari opportunità tra uomo e donna | itself | 6 |
| Norme di attuazione, di coordinamento e transitorie del codice di procedura penale | Codice di procedura penale | 5 |
| Codice delle assicurazioni private | itself | 5 |
| Codice dell'ordinamento militare | Codice dei contratti pubblici (2006) | 5 |
| Codice della navigazione | Codice di procedura civile | 4 |
| Norme in materia ambientale | Codice dei contratti pubblici (2006) | 4 |
| Codice delle leggi antimafia e delle misure di prevenzione | Codice dei contratti pubblici (2006) | 4 |
| Codice di procedura civile | itself | 3 |
| Codice penale militare di pace | Codice penale | 3 |
| Codice in materia di protezione dei dati personali | itself | 3 |
| Codice dell'amministrazione digitale | Codice in materia di protezione dei dati personali | 3 |
| Codice dell'ordinamento militare | Regolamento per l'esecuzione del codice della navigazione (navigazione marittima) | 3 |
| *34 other pairs* | | 43 |

The largest group: Regolamento di esecuzione del codice dei contratti pubblici (2010) (D.P.R. 5 ottobre 2010, n. 207) still cites Codice dei contratti pubblici (2006) (D.Lgs. 12 aprile 2006, n. 163), which Normattiva shows as repealed in full by D.Lgs. 18 aprile 2016, n. 50; 146 references. Transitional rules may keep some of them meaningful; that was not checked.

"Repealed" here means Normattiva shows the article as repealed, replaced, or no longer provided after its book or title was rewritten. A repealing act may redirect old references with a general clause; only D.Lgs. 47/2026 has been checked for one. A citation of a range ("articoli da 513 a 517") counts for every article in it and is marked in `results/faults.csv`.

### Further checks: commi, dates, deadlines, repeated words

The same method, one level down and in the text itself. Each candidate goes to the kernel as data (the comma it names, the date as written, the two words and what separates them, as Unicode code points), and the definitions in [`ItLaw/Checks`](ItLaw/Checks) decide which are faults. They run over every act of the corpus, and the date and repeated-word checks also over the 713 texts it cites (see [Citations of other laws](#citations-of-other-laws)). Every list below is a theorem proved by `decide +kernel` ([`GenChecks`](GenChecks), axiom audit in `AuditChecks.lean`: only `propext`).

| Check | Checked | Faults |
|---|---:|---:|
| Reference to a comma that does not exist | 12,776 comma references | 13 |
| Reference to a repealed comma | (same) | 29 |
| Impossible date (31 aprile, 29 febbraio 1900) | 120,862 dates | 0 |
| Deadline already past when the act was made | 1,184 deadlines | 10 |
| Same word twice in a row | 957 candidates | 39 |

| id | Citing | Cites | Problem |
|---:|---|---|---|
| 16 | c.c. art. 92 | art. 90 comma 4 | comma does not exist (the article has 1) |
| 49 | c.c. art. 317-bis | art. 336 comma 2 | comma repealed (the article has 4) |
| 365 | c.c. art. 2477 | its own comma 2 | comma repealed (the article has 7) |
| 366 | c.c. art. 2477 | its own comma 2 | comma repealed (the article has 7) |
| 408 | c.c. art. 2501-sexies | art. 2409-bis comma 1 | comma repealed (the article has 2) |
| 451 | c.c. art. 2543 | art. 2477 comma 2 | comma repealed (the article has 7) |
| 1161 | cpc art. 524 | art. 525 comma 1 | comma repealed (the article has 3) |
| 1269 | cpc art. 645 | art. 163-bis comma 2 | comma repealed (the article has 3) |
| 1297 | cpc art. 814 | art. 825 comma 4 | comma does not exist (the article has 3) |
| 1417 | dacpc art. 15 | art. 13 comma 3 | comma repealed (the article has 4) |
| 1540 | dacc art. 126 | art. 293 comma 2 | comma repealed (the article has 3) |
| 1662 | cnav art. 604 | art. 430 comma 2 | comma does not exist (the article has 1) |
| 1732 | cnav art. 1017 | art. 1012 comma 2 | comma repealed (the article has 3) |
| 1835 | regnav art. 310 | art. 143 comma 2 | comma does not exist (the article has 1) |
| 2111 | cpp art. 157-ter | art. 581 comma 1-ter | comma repealed (the article has 4) |
| 2620 | cpp art. 381 | art. 319 comma 4 | comma does not exist (the article has 1) |
| 2924 | cpp art. 465 | art. 429 comma 4 | comma repealed (the article has 6) |
| 3616 | cds art. 9 | its own comma 8-bis | comma repealed (the article has 15) |
| 4044 | cds art. 110 | art. 95 comma 4 | comma repealed (the article has 8) |
| 4934 | regcds art. 5 | art. 37 comma 3 | comma repealed (the article has 4) |
| 5160 | regcds art. 76 | art. 38 comma 11 | comma repealed (the article has 15) |
| 5748 | privacy art. 2-octies | its own comma 2 | comma repealed (the article has 6) |
| 7041 | cpi art. 197 | its own comma 1 | comma repealed (the article has 6) |
| 9089 | cap art. 244 | art. 242 comma 7 | comma does not exist (the article has 7) |
| 9519 | tua art. 7 | its own comma 4 | comma repealed (the article has 11) |
| 9748 | tua art. 29-quater | its own comma 7 | comma repealed (the article has 17) |
| 9762 | tua art. 29-quater | art. 29-sexies comma 13 | comma does not exist (the article has 32) |
| 10199 | tua art. 112 | art. 137 comma 15 | comma does not exist (the article has 14) |
| 10700 | tua art. 231 | its own comma 8 | comma repealed (the article has 15) |
| 10726 | tua art. 234 | its own comma 2 | comma repealed (the article has 14) |
| 10915 | tua art. 256 | art. 231 comma 8 | comma repealed (the article has 15) |
| 10988 | tua art. 261-bis | art. 237-undecies comma 6 | comma does not exist (the article has 3) |
| 11030 | tua art. 269 | art. 281 comma 1 | comma repealed (the article has 12) |
| 11152 | tua art. 279 | art. 281 comma 1 | comma repealed (the article has 12) |
| 11305 | tua art. 298 | art. 290 comma 3 | comma repealed (the article has 4) |
| 11485 | regcpi art. 16 | art. 197 comma 1 | comma repealed (the article has 6) |
| 11787 | com art. 210 | art. 181 comma 3 | comma does not exist (the article has 2) |
| 12321 | com art. 973 | art. 683 comma 4-bis | comma does not exist (the article has 13) |
| 14995 | protciv art. 32 | art. 2 comma 2 | comma does not exist (the article has 1) |
| 15540 | cci art. 217 | its own comma 5 | comma does not exist (the article has 2) |
| 15941 | contratti23 art. 67 | its own comma 2 | comma repealed (the article has 8) |
| 16178 | contratti23 art. 140 | its own comma 6 | comma repealed (the article has 14) |

- Repeated word: dacpc art. 18: "anni anni".
- Repeated word: regnav art. 328: "di di".
- Repeated word: cpp art. 347: "anche anche".
- Repeated word: cds art. 107: "del del".
- Repeated word: cds art. 237: "le le".
- Repeated word: privacy art. 104: "per per".
- Repeated word: consumo art. 135-octies: "di di".
- Repeated word: com art. 812: "genio genio".
- Repeated word: D.P.R. 1409/1963 art. 53: "la la".
- Repeated word: D.P.R. 382/1980 art. 53: "entro entro".
- Repeated word: D.P.R. 412/1993 art. 5: "gli gli".
- Repeated word: D.P.R. 115/2002 art. 302: "del del".
- Repeated word: D.L. 159/2007 art. 8: "da da".
- Repeated word: D.L. 112/2008 art. 70: "del del".
- Repeated word: D.L. 185/2008 art. 4: "risorse risorse".
- Repeated word: D.L. 13/2023 art. 15: "individua individua".
- Repeated word: D.Lgs. 507/1993 art. 72: "entro entro".
- Repeated word: D.Lgs. 446/1997 art. 5-bis: "con con".
- Repeated word: D.Lgs. 58/1998 art. 190-bis: "di di".
- Repeated word: D.Lgs. 267/2000 art. 204: "dal dal".
- Repeated word: D.Lgs. 160/2006 art. 19: "per per".
- Repeated word: D.Lgs. 118/2011 art. 14: "per per".
- Repeated word: D.Lgs. 36/2021 art. 22: "come come".
- Repeated word: D.Lgs. 36/2021 art. 29: "di di".
- Repeated word: D.Lgs. 208/2021 art. 31: "persone persone".
- Repeated word: D.Lgs. 208/2021 art. 45: "di di".
- Repeated word: D.Lgs. 208/2021 art. 45: "per per".
- Repeated word: L. 436/1961, Trattato art. 6: "ai ai".
- Repeated word: L. 1860/1962 art. 31: "da da".
- Repeated word: L. 153/1969 art. 29: "data data".
- Repeated word: L. 185/1990 art. 9: "di di".
- Repeated word: L. 223/1990 art. 33: "nazionale nazionale".
- Repeated word: L. 104/1992 art. 41: "Il Il".
- Repeated word: L. 496/1995, Convenzione art. VIII: "con con".
- Repeated word: L. 144/1999 art. 55: "il il".
- Repeated word: L. 296/2006 art. 1: "il il".
- Repeated word: L. 191/2009 art. 2: "ai ai".
- Repeated word: R.D. 773/1931 art. 181: "fatto fatto".
- Repeated word: R.D. 267/1942 art. 125: "del del".
- Deadline past at publication: D.Lgs. 517/1993 art. 13: 30 agosto 1993.
- Deadline past at publication: D.Lgs. 162/2011 art. 32: 30 giugno 2011.
- Deadline past at publication: D.Lgs. 101/2020 art. 105: 22 luglio 2020.
- Deadline past at publication: L. 662/1996 art. 2: 31 luglio 1996.
- Deadline past at publication: L. 662/1996 art. 2: 5 settembre 1996.
- Deadline past at publication: L. 662/1996 art. 2: 20 dicembre 1996.
- Deadline past at publication: L. 662/1996 art. 2: 15 gennaio 1996.
- Deadline past at publication: L. 144/1999 art. 39: 28 febbraio 1999.
- Deadline past at publication: L. 266/1999 art. 19: 30 aprile 1999.
- Deadline past at publication: L. 166/2002 art. 13: 31 dicembre 2001.

How the comma count is read: from the AKN `<paragraph>` numbers, or from the labels "1.", "1-bis." at line starts when Normattiva gives an article as one block, otherwise from blank lines plus single line breaks after a full stop. A count in doubt is not judged: numbers that skip (1, 3), labels written wrongly ("2 Le parti", "2-bis) Le utenze"), list items printed as blocks, a capital after a list item, or a sentence break inside an amended passage, where Normattiva sometimes joins two commi (1618 articles here, 3689 references set aside). Repeal stubs ("COMMA ABROGATO DAL ...") keep their place, so a reference to one is detected. A bare "secondo comma" is read as the citing article's own only when no other article is named earlier in the sentence; provisions that rewrite or repeal other acts are skipped, and so is a citation written before the cited act existed (the c.p.m.p. of 1941 citing the c.p.p. means the 1930 code).

A deadline is past at publication when it falls before the act's own date; any passage of an act, original or inserted later, was published on or after that date, so the test is sound but misses deadlines inserted by a later amendment after they had passed. In a provision that amends another act, the quoted words it replaces are left out and the new text is read; a cited act's tables are read cell by cell. Editorial notes are not the act and are not read ([`docs/checks.md`](docs/checks.md)).

Normattiva prints an amendment as soon as it is published, with a note giving its start. On the day of the download, 221 articles carry a note with a later start ([`results/checks/not-yet-in-force.csv`](results/checks/not-yet-in-force.csv)): their printed text is not yet all in force. No fault above is read in one or points into one (`tests/test_checks_verdicts.py`). References that will break when such amendments start are discussed in [`docs/checks.md`](docs/checks.md).

Every fault above was re-read against the text: **91 of 91 confirmed** (by Claude, not by a person; [`results/checks/verdicts.json`](results/checks/verdicts.json), checked by `tests/test_checks_verdicts.py`).

### How much to trust the extraction

Every check below was done by Claude, the AI model that built this project, not by a person. Have a lawyer spot-check a sample before relying on any result.

- Acts added from the *Codici* collection, citations: a random sample of 120 internal and cross-code citations (seed 20261210) was read against the text: **117 of 120 correct** (95% lower bound 92.9%). The causes of the 3 wrong ones were fixed after the draw, as was the one wrong citation of an earlier pilot of 60.
- References to repealed articles: 40 of the 430 now reported, from every act, were drawn at random (seed 20261211) and read: **40 of 40 confirmed** (95% lower bound 91.2%). Before the draw all 457 rows then reported were read in their clause; 27 left the count, each with a verdict: 25 name the article on purpose (historical) and 2 were wrong links, now fixed. Earlier draws on the added acts: 40 of 40 confirmed (seed 20261210); the first, before the last fixes, found 21 false from 3 causes (a table of contents read as citations, provisions that repeal other acts, a source note), all fixed with tests. All 3 references to missing articles and all 3 numbering faults were read too. See [`results/codes-verdicts.json`](results/codes-verdicts.json).
- First release (Constitution, preleggi, c.c., c.p.), citations: a random sample of 120 extracted internal and cross-code citations (seed 20261209) was read against the text: **120 of 120 correct** (95% lower bound 96.9%). All 120 are still checked the same way, and each of the 36 citations the review fixes added was read too. See [`results/cite-sample-verdicts.json`](results/cite-sample-verdicts.json).
- First release, faults: all 44 reported faults were re-read: **44 of 44 confirmed**, and all are still reported. See [`results/faults-sample-verdicts.json`](results/faults-sample-verdicts.json).
- Lists that go on after a comma list ("articoli 22, commi 3 e 4, e 22-bis"): reading them added 965 citations (751 checked), lost none and changed no target. A random sample of 100 of the newly checked ones (seed 20261209) was read: **100 of 100 correct** (95% lower bound 96.3%); every one added in the first release's acts was read too. All 11 references to repealed articles it added were read: **11 confirmed**. See [`results/list-fix-verdicts.json`](results/list-fix-verdicts.json).
- Faults were read against the same Normattiva text the pipeline parsed, so these checks confirm the citations and the parsing, not the repeals themselves.
- Set aside, not checked: 4,522 citations of other acts and 3,309 unresolved ones (another act is named but not recognised, the wording is vague, or the citation sits in a provision that amends another act), listed in [`results/outside-corpus.csv`](results/outside-corpus.csv).

## Citations of other laws

These are the citations that all 48 acts make of laws outside the *Codici* collection; their citations of acts in the collection are checked with the codes above.

The codes also cite articles of 676 other state acts: laws, decree-laws, legislative decrees, presidential and royal decrees. Each act is identified from the words of the citation (type, date and number, or the decree a *testo unico* was enacted by), downloaded from Normattiva's open-data API as consolidated AKN text, and parsed into the same article model. When a decree only approves an annexed text (the TULPS, the legge fallimentare), its citations mean the annexed text. The cited acts form a second Lean corpus, `Cited.corpus`, checked by the same kernel functions, with the fault lists stated as theorems proved by `decide +kernel` ([`Cited/Refs.lean`](Cited/Refs.lean)).

- **2,536** citations of these acts were checked, against 33,172 articles.
- **0** name an article that does not exist in the cited act.
- **141** name an article Normattiva shows as repealed.
- **27** name the decree for an article of the text it annexes: imprecise wording, not a broken reference. The kernel proves both halves: absent from the decree's own articles, present in the annex.
- Not checked here: 745 citations name an act of the *Codici* collection that the main extractor set aside (they are in [`results/outside-corpus.csv`](results/outside-corpus.csv)), 846 citations name an act that is not a state law or decree (EU acts, treaties, regional laws, ministerial decrees) or an article that the cited act's file does not set out as an article (an article of a treaty the law ratifies, or of a decree-law that a law of one article converts), 2,671 name no act the resolver can identify, and 989 name a provision that is gone on purpose: they are in a comma that repeals or amends it, in quoted words, in a clause redirecting old references or in a source note, or the citing code itself repealed the article (a transitional reference to the regime it replaced). Each is listed with its reason in [`results/cited-set-aside.csv`](results/cited-set-aside.csv). 12 acts could not be downloaded from Normattiva under the cited type and date (D.Lgs. 1199/1971, D.Lgs. 198/2006, D.Lgs. 68/2001, D.P.R. 115/2020, D.P.R. 171/2007, D.P.R. 360/1998, ...); their citations are in the same file, and what is wrong in them is proved below.

14 acts that the codes cite are named by a type or a date that the act Normattiva holds under the same number and year does not have: the citation's details are wrong. Each held act was downloaded like the cited acts, and the kernel compares its identity, read from its URN, with the one the citation's words give ([`Cited/Details.lean`](Cited/Details.lean), theorem `wrong`). The comparison rests on one assumption: the official collection numbers acts in a single series per year (laws, decree-laws, legislative decrees and regulations alike), so number and year name one act. It holds for each of these: Normattiva's search on the number and year finds exactly one act (theorem `oneActEach`, from the answers recorded in [`data/sources-held.json`](data/sources-held.json)).

- D.Lgs. 546/1992 art. 1: D.P.R. 545/1992 dated 1992-12-31; the act under that number and year is the DECRETO LEGISLATIVO 31 dicembre 1992, n. 545: wrong type.
- c.o.m. art. 2262-bis: D.P.R. 360/1998 dated 1998-05-10; the act under that number and year is the DECRETO LEGISLATIVO 28 settembre 1998, n. 360: wrong type and date. Read by Claude, not proved: the code most likely means the D.P.R. 10 maggio 1996, n. 360, which adopts a pay agreement for the years 1996-1997: a wrong year.
- c.o.m. art. 1506: D.P.R. 171/2007 dated 2007-09-13; the act under that number and year is the DECRETO DEL PRESIDENTE DELLA REPUBBLICA 11 settembre 2007, n. 171: wrong date.
- c.o.m. art. 1481: D.P.R. 115/2020 dated 2020-05-30; the act under that number and year is the LEGGE 14 agosto 2020, n. 115: wrong type and date. Read by Claude, not proved: the code most likely means the D.P.R. 30 maggio 2002, n. 115, the testo unico on court costs that the article names in words: a wrong year.
- c.o.m. art. 324: D.Lgs. 1199/1971; the act under that number and year is the DECRETO DEL PRESIDENTE DELLA REPUBBLICA 24 novembre 1971, n. 1199: wrong type.
- c.o.m. art. 2257: D.Lgs. 68/2001 dated 2001-03-09; the act under that number and year is the DECRETO LEGISLATIVO 19 marzo 2001, n. 68: wrong date.
- c.p.a. art. 119: D.Lgs. 198/2006 dated 2006-07-25; the act under that number and year is the DECRETO LEGISLATIVO 11 aprile 2006, n. 198: wrong date.
- c.p.a. art. 134: L. 161/1962 dated 1962-11-21; the act under that number and year is the LEGGE 21 aprile 1962, n. 161: wrong date.
- c.o.m. art. 2262-bis: L. 78/1983 dated 1983-03-28; the act under that number and year is the LEGGE 23 marzo 1983, n. 78: wrong date.
- c.t.s. art. 53: L. 241/1990 dated 1990-08-09; the act under that number and year is the LEGGE 7 agosto 1990, n. 241: wrong date.
- c.o.m. art. 2195-ter: L. 244/2012 dated 2012-12-24; the act under that number and year is the LEGGE 31 dicembre 2012, n. 244: wrong date.
- c.p.c. art. 473-ter: L. 142/2015 dated 2015-08-18; the act under that number and year is the DECRETO LEGISLATIVO 18 agosto 2015, n. 142: wrong type.
- c.c.e. art. 44: L. 214/2023 dated 2023-12-31; the act under that number and year is the LEGGE 30 dicembre 2023, n. 214: wrong date.
- c.p.i. art. 233: R.D. 929/1942 dated 1942-06-29; the act under that number and year is the REGIO DECRETO 21 giugno 1942, n. 929: wrong date.

The 55 findings below carry a note from the reading; all 168 are in [`results/cited-faults.csv`](results/cited-faults.csv).

| id | Citing | Cites | Kind | What was found |
|---:|---|---|---|---|
| C3 | c.c. art. 768-octies | D.Lgs. 5/2003 art. 38 | repealed | Repealed by D.Lgs. 28/2010, whose art. 23 says references to articles 38 to 40 mean the new decree: the reference works through that clause, but the code's text was not updated. |
| C12 | c.c. art. 2625 | D.Lgs. 58/1998 art. 116 | repealed | TUF art. 116 was repealed by L. 21/2024 with no clause redirecting references; the notion it defined moved to c.c. art. 2325-ter, and this article of the Civil Code still points to the repealed one. |
| C13 | c.c. art. 2629-bis | D.Lgs. 58/1998 art. 116 | repealed | TUF art. 116 was repealed by L. 21/2024 with no clause redirecting references; the notion it defined moved to c.c. art. 2325-ter, and this article of the Civil Code still points to the repealed one. |
| C14 | c.c. art. 2635 | D.Lgs. 58/1998 art. 116 | repealed | TUF art. 116 was repealed by L. 21/2024 with no clause redirecting references; the notion it defined moved to c.c. art. 2325-ter, and this article of the Civil Code still points to the repealed one. |
| C15 | c.c. art. 2638 | D.Lgs. 58/1998 art. 116 | repealed | TUF art. 116 was repealed by L. 21/2024 with no clause redirecting references; the notion it defined moved to c.c. art. 2325-ter, and this article of the Civil Code still points to the repealed one. |
| C28 | c.p. art. 240-ter | D.Lgs. 141/2024 art. 84 | in the annex | Articles 84 and 86 are in Allegato 1 (national provisions complementing the Union Customs Code), not among the decree's own articles: imprecise wording in a 2024 amendment. |
| C30 | c.p. art. 240-ter | D.Lgs. 141/2024 art. 86 | in the annex | Articles 84 and 86 are in Allegato 1 (national provisions complementing the Union Customs Code), not among the decree's own articles: imprecise wording in a 2024 amendment. |
| C34 | c.p. art. 240-quater | D.Lgs. 141/2024 art. 84 | in the annex | Articles 84 and 86 are in Allegato 1 (national provisions complementing the Union Customs Code), not among the decree's own articles: imprecise wording in a 2024 amendment. |
| C36 | c.p. art. 240-quater | D.Lgs. 141/2024 art. 86 | in the annex | Articles 84 and 86 are in Allegato 1 (national provisions complementing the Union Customs Code), not among the decree's own articles: imprecise wording in a 2024 amendment. |
| C114 | disp. att. c.c. art. 87 | L. 563/1926 art. 14 | repealed | An obsolete corporative institution: the article still refers to the 1926 law on collective labour relations. |
| C136 | c. nav. art. 1316 | L. 3119/1928 art. 5 | repealed | Transitional: the article governs cases pending when the Navigation Code came into force (1942). |
| C137 | c. nav. art. 1316 | L. 3119/1928 art. 6 | repealed | Transitional: the article governs cases pending when the Navigation Code came into force (1942). |
| C147 | c. post. art. 93 | D.P.R. 43/1973 art. 345 | repealed | The customs consolidated text was repealed by D.Lgs. 141/2024, whose art. 7 redirects references: the reference works through that clause, but the code's text was not updated. |
| C156 | c.p.p. art. 33-bis | D.P.R. 43/1973 art. 291-quater | repealed | The customs consolidated text was repealed by D.Lgs. 141/2024, whose art. 7 redirects references: the reference works through that clause, but the code's text was not updated. |
| C208 | c.p.p. art. 550 | D.P.R. 43/1973 art. 291-bis | repealed | The customs consolidated text was repealed by D.Lgs. 141/2024, whose art. 7 redirects references: the reference works through that clause, but the code's text was not updated. |
| C361 | c.d.s. art. 169 | D.P.R. 320/1954 art. 38 | in the annex | The Regolamento di polizia veterinaria was repealed by D.Lgs. 136/2022. Normattiva's file names each annexed article instead of numbering it, which hid these repeal stubs until the parser was fixed. |
| C362 | c.d.s. art. 169 | D.P.R. 320/1954, Regolamento di polizia veterinaria art. 38 | repealed | The Regolamento di polizia veterinaria was repealed by D.Lgs. 136/2022. Normattiva's file names each annexed article instead of numbering it, which hid these repeal stubs until the parser was fixed. |
| C392 | c.d.s. art. 214-ter | L. 575/1965 art. 2-undecies | repealed | Repealed by the Codice antimafia (D.Lgs. 159/2011), whose art. 116 redirects references: the reference works through that clause, but the code's text was not updated. |
| C393 | c.d.s. art. 214-ter | D.P.R. 43/1973 art. 301-bis | repealed | The customs consolidated text was repealed by D.Lgs. 141/2024, whose art. 7 redirects references: the reference works through that clause, but the code's text was not updated. |
| C426 | reg. c.d.s. art. 364 | L. 579/1970 art. 2 | repealed | Transitional: the article keeps in force the ministerial decrees adopted under the repealed law. |
| C427 | reg. c.d.s. art. 364 | L. 579/1970 art. 4 | repealed | Transitional: the article keeps in force the ministerial decrees adopted under the repealed law. |
| C654 | c.b.c. art. 128 | L. 2006/1939 art. 22 | repealed | On purpose: the article keeps in force the declarations notified under the old heritage and archive laws, so it has to name them. |
| C655 | c.b.c. art. 128 | L. 1089/1939 art. 2 | repealed | On purpose: the article keeps in force the declarations notified under the old heritage and archive laws, so it has to name them. |
| C656 | c.b.c. art. 128 | L. 1089/1939 art. 3 | repealed | On purpose: the article keeps in force the declarations notified under the old heritage and archive laws, so it has to name them. |
| C657 | c.b.c. art. 128 | L. 1089/1939 art. 5 | repealed | On purpose: the article keeps in force the declarations notified under the old heritage and archive laws, so it has to name them. |
| C658 | c.b.c. art. 128 | L. 1089/1939 art. 21 | repealed | On purpose: the article keeps in force the declarations notified under the old heritage and archive laws, so it has to name them. |
| C659 | c.b.c. art. 128 | D.P.R. 1409/1963 art. 36 | repealed | On purpose: the article keeps in force the declarations notified under the old heritage and archive laws, so it has to name them. |
| C695 | c.p.i. art. 203 | D.Lgs. 115/1992 art. 6 | repealed | Repealed by D.Lgs. 206/2007, whose art. 60 redirects references: the reference works through that clause, but the code's text was not updated. |
| C964 | c.a.p. art. 110 | L. 575/1965 art. 10 | repealed | Repealed by the Codice antimafia (D.Lgs. 159/2011), whose art. 116 redirects references: the reference works through that clause, but the code's text was not updated. |
| C965 | c.a.p. art. 112 | L. 575/1965 art. 10 | repealed | Repealed by the Codice antimafia (D.Lgs. 159/2011), whose art. 116 redirects references: the reference works through that clause, but the code's text was not updated. |
| C974 | c.a.p. art. 158 | L. 575/1965 art. 10 | repealed | Repealed by the Codice antimafia (D.Lgs. 159/2011), whose art. 116 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1025 | D.Lgs. 152/2006 art. 8-bis | D.P.R. 90/2007 art. 10 | repealed | Repealed by D.Lgs. 28 settembre 2026, n. 197: a repeal of September 2026 that the code has not caught up with. |
| C1095 | D.Lgs. 152/2006 art. 67 | L. 225/1992 art. 5 | repealed | Repealed by the Codice della protezione civile (D.Lgs. 1/2018), whose art. 47 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1096 | D.Lgs. 152/2006 art. 67 | L. 225/1992 art. 5 | repealed | Repealed by the Codice della protezione civile (D.Lgs. 1/2018), whose art. 47 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1097 | D.Lgs. 152/2006 art. 67 | L. 225/1992 art. 5 | repealed | Repealed by the Codice della protezione civile (D.Lgs. 1/2018), whose art. 47 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1100 | D.Lgs. 152/2006 art. 72 | L. 468/1978 art. 11 | repealed | Art. 11 of L. 468/1978 governed the legge finanziaria; L. 196/2009 art. 52 redirects references to the legge finanziaria, so the reference works only in part. |
| C1158 | D.Lgs. 152/2006 art. 158-bis | L. 225/1992 art. 3 | repealed | Repealed by the Codice della protezione civile (D.Lgs. 1/2018), whose art. 47 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1162 | D.Lgs. 152/2006 art. 165 | D.Lgs. 31/2001 art. 19 | repealed | Repealed by D.Lgs. 18/2023, whose art. 25 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1192 | D.Lgs. 152/2006 art. 191 | L. 225/1992 art. 5 | repealed | Repealed by the Codice della protezione civile (D.Lgs. 1/2018), whose art. 47 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1199 | D.Lgs. 152/2006 art. 195 | L. 468/1978 art. 11 | repealed | Art. 11 of L. 468/1978 governed the legge finanziaria; L. 196/2009 art. 52 redirects references to the legge finanziaria, so the reference works only in part. |
| C1333 | c.o.m. art. 1 | L. 59/1997 art. 20 | repealed | Repealed by L. 10 novembre 2025, n. 167: the code's first article has not caught up with it. |
| C1380 | c.o.m. art. 92 | L. 225/1992 art. 11 | repealed | Repealed by the Codice della protezione civile (D.Lgs. 1/2018), whose art. 47 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1407 | c.o.m. art. 137 | L. 225/1992 art. 11 | repealed | Repealed by the Codice della protezione civile (D.Lgs. 1/2018), whose art. 47 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1415 | c.o.m. art. 163 | D.L. 345/1991 art. 1 | repealed | Repealed by the Codice antimafia (D.Lgs. 159/2011), whose art. 116 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1614 | c.o.m. art. 981 | D.L. 345/1991 art. 3 | repealed | Repealed by the Codice antimafia (D.Lgs. 159/2011), whose art. 116 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1815 | c.o.m. art. 2003 | L. 121/1985 art. 4 | in the annex | The article is in the treaty that the law ratifies and annexes, not in the law. |
| C1825 | c.o.m. art. 2003 | L. 436/1961 art. 5 | in the annex | The article is in the treaty that the law ratifies and annexes, not in the law. |
| C1961 | c.p.a. art. 119 | L. 225/1992 art. 5 | repealed | Repealed by the Codice della protezione civile (D.Lgs. 1/2018), whose art. 47 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1979 | c.p.a. art. 133 | L. 225/1992 art. 5 | repealed | Repealed by the Codice della protezione civile (D.Lgs. 1/2018), whose art. 47 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1980 | c.p.a. art. 133 | L. 225/1992 art. 5 | repealed | Repealed by the Codice della protezione civile (D.Lgs. 1/2018), whose art. 47 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1988 | c.p.a. art. 135 | L. 225/1992 art. 5 | repealed | Repealed by the Codice della protezione civile (D.Lgs. 1/2018), whose art. 47 redirects references: the reference works through that clause, but the code's text was not updated. |
| C1989 | c.p.a. art. 135 | L. 225/1992 art. 5 | repealed | Repealed by the Codice della protezione civile (D.Lgs. 1/2018), whose art. 47 redirects references: the reference works through that clause, but the code's text was not updated. |
| C2008 | D.P.R. 207/2010 art. 64 | L. 1423/1956 art. 3 | repealed | Repealed by the Codice antimafia (D.Lgs. 159/2011), whose art. 116 redirects references: the reference works through that clause, but the code's text was not updated. |
| C2009 | D.P.R. 207/2010 art. 64 | L. 575/1965 art. 10 | repealed | Repealed by the Codice antimafia (D.Lgs. 159/2011), whose art. 116 redirects references: the reference works through that clause, but the code's text was not updated. |
| C2459 | D.Lgs. 36/2023 art. 94 | D.P.R. 43/1973 art. 291-quater | repealed | The customs consolidated text was repealed by D.Lgs. 141/2024, whose art. 7 redirects references: the reference works through that clause, but the code's text was not updated. |

- D.Lgs. 4 marzo 2010, n. 28 has a general clause redirecting references to what it repealed (art. 23, comma 1).
- L. 5 marzo 2024, n. 21 has no general clause redirecting references (art. 4).
- D.Lgs. 2 gennaio 2018, n. 1 has a general clause redirecting references to what it repealed (art. 47, comma 1).
- D.Lgs. 26 settembre 2024, n. 141 has a general clause redirecting references to what it repealed (art. 7).
- D.Lgs. 6 settembre 2011, n. 159 has a general clause redirecting references to what it repealed (art. 116, commi 1 to 3).
- D.Lgs. 9 novembre 2007, n. 206 has a general clause redirecting references to what it repealed (art. 60).
- D.Lgs. 23 febbraio 2023, n. 18 has a general clause redirecting references to what it repealed (art. 25).
- L. 31 dicembre 2009, n. 196 has a general clause redirecting references to what it repealed (art. 52, for references to the legge finanziaria only).

These repealing acts were read by Claude in Normattiva's text; see [`results/cited-redirect-check.json`](results/cited-redirect-check.json).

Normattiva's own link disagrees with the words in 27 citations; the words were followed (the first 10 below, all in [`results/cited-counts.json`](results/cited-counts.json)):

- c.p. art. 416: the text cites art. 22 of L. 91/1999, the link points to `decreto.legislativo:1998-07-25;286`.
- c.p.c. art. 473-ter: the text cites art. 31 of D.Lgs. 286/1998, the link points to `legge:1935-05-27;835`.
- c.p.c. art. 473-ter: the text cites art. 33 of D.Lgs. 286/1998, the link points to `legge:1935-05-27;835`.
- c.p.c. art. 473-ter: the text cites art. 18 of D.Lgs. 142/2015, the link points to `decreto.legislativo:1998-07-25;286`.
- c.p.c. art. 473-ter: the text cites art. 19 of D.Lgs. 142/2015, the link points to `decreto.legislativo:1998-07-25;286`.
- c.p.c. art. 473-ter: the text cites art. 19-bis of D.Lgs. 142/2015, the link points to `decreto.legislativo:1998-07-25;286`.
- disp. att. c.c. art. 38: the text cites art. 9 of L. 898/1970, the link points to `codice.procedura.civile:1940-10-28;1443`.
- c.p.p. art. 51: the text cites art. 12 of D.Lgs. 286/1998, the link points to `legge:2019-11-18;133`.
- c.p.p. art. 275: the text cites art. 4-bis of L. 354/1975, the link points to `regio.decreto:1930-10-19;1398`.
- disp. att. c.p.p. art. 133: the text cites art. 3 of L. 1383/1941, the link points to `regio.decreto:1930-10-19;1398`.

Numbering of the cited acts, proved the same way as for the codes: 3 order breaks and 0 suffix gaps (D.P.R. 3/1957: 1; D.Lgs. 490/1999: 93; D.Lgs. 267/2000: 1). 7 article designations do not fit the four-part model (D.P.R. 633/1972 Art. 70-unvicies, D.P.R. 633/1972 Art. 70-duovicies, D.L. 5/2009 Art. 8-quiqnuies.1, D.Lgs. 58/1998 Art. 60-bis.4-bis, D.Lgs. 58/1998 Art. 79-bis-decies, D.Lgs. 58/1998 Art. 190.1-bis, L. 633/1941 Art. 171-octies-1) and are left out; no citation names them.

Checked by Claude, not by a person: a random sample of 100 checked citations (seed 20261209) was read against the citing text and the cited article: **100 of 100 correct** (right act, right article; 95% lower bound 96.3%). All 168 findings were re-read against the downloaded text: **168 of 168 confirmed**. See [`results/cited-verdicts.json`](results/cited-verdicts.json).

The 25 most cited of the 713 acts; all are in [`results/cited-acts.csv`](results/cited-acts.csv).

| Act | Part | Articles | Repealed | Citations | Consolidated to |
|---|---|---:|---:|---:|---|
| L. 241/1990 |  | 51 | 1 | 118 | 2026-04-21 |
| D.Lgs. 165/2001 |  | 106 | 7 | 99 | 2026-10-07 |
| L. 689/1981 |  | 159 | 9 | 96 | 2026-05-29 |
| L. 400/1988 |  | 43 | 6 | 79 | 2021-04-30 |
| D.Lgs. 281/1997 |  | 10 | 0 | 55 | 2013-01-19 |
| D.P.R. 445/2000 |  | 92 | 28 | 35 | 2026-02-19 |
| D.P.R. 917/1986 |  | 236 | 13 | 32 | 2026-09-26 |
| D.Lgs. 267/2000 |  | 295 | 15 | 31 | 2026-10-07 |
| L. 121/1981 |  | 118 | 12 | 31 | 2022-06-15 |
| L. 78/1983 |  | 24 | 4 | 31 | 2025-05-03 |
| D.P.R. 1092/1973 |  | 276 | 24 | 29 | 2022-01-01 |
| D.P.R. 309/1990 |  | 145 | 10 | 29 | 2026-10-31 |
| R.D. 267/1942 | Disciplina del fallimento e delle procedure concorsuali | 301 | 27 | 28 | 2023-01-01 |
| D.Lgs. 286/1998 |  | 79 | 1 | 26 | 2026-11-28 |
| L. 244/2007 |  | 3 | 0 | 25 | 2026-08-26 |
| D.P.R. 380/2001 |  | 151 | 1 | 24 | 2026-03-01 |
| L. 354/1975 |  | 137 | 7 | 24 | 2026-07-30 |
| D.Lgs. 81/2008 |  | 321 | 6 | 21 | 2026-12-02 |
| D.Lgs. 151/2001 |  | 95 | 4 | 19 | 2026-01-01 |
| D.P.R. 633/1972 |  | 170 | 20 | 18 | 2026-08-12 |
| L. 36/2001 |  | 17 | 0 | 18 | 2023-12-31 |
| L. 244/2012 |  | 5 | 0 | 18 | 2021-01-01 |
| D.L. 179/2012 |  | 85 | 9 | 16 | 2026-06-28 |
| D.Lgs. 69/2001 |  | 75 | 10 | 16 | 2026-04-25 |
| L. 124/2007 |  | 47 | 0 | 16 | 2025-04-12 |

## A rules slice: forced heirship

[`ItLaw/Rules/Legittima.lean`](ItLaw/Rules/Legittima.lean) encodes the shares the Codice civile reserves to spouse, children and ascendants (artt. 537-544), in twelfths of the estate. Every row quotes its article, and `tools/check_quotes.py` checks each quote is Normattiva's exact text.

| Survivors | Children | Spouse | Ascendants | Free to dispose | Art. |
|---|---:|---:|---:|---:|---|
| one child | 6/12 | 0/12 | 0/12 | 6/12 | 537 |
| two or more children | 8/12 | 0/12 | 0/12 | 4/12 | 537 |
| ascendants | 0/12 | 0/12 | 4/12 | 8/12 | 538 |
| spouse | 0/12 | 6/12 | 0/12 | 6/12 | 540 |
| spouse, one child | 4/12 | 4/12 | 0/12 | 4/12 | 542 |
| spouse, two or more children | 6/12 | 3/12 | 0/12 | 3/12 | 542 |
| spouse, ascendants | 0/12 | 6/12 | 3/12 | 3/12 | 544 |

Proved for every family: the reserved shares never exceed the estate, and the testator can always freely dispose of at least a quarter, which is reached with a spouse and two or more children, or with a spouse and ascendants. Not modelled: rights of habitation (art. 540, second paragraph), the separated spouse (art. 548), representation (art. 536, third paragraph).

## All state law

The same checks run over every state act on Normattiva (204,770 acts, 80,720 of them live). 29,376 references in live acts name an act, article or comma that is repealed or absent: 462 named a text that was already out of force on the citing act's date, 27,331 broke later, and the rest cannot be dated. Each one is a kernel theorem. Scope, method, samples and full tables: [`docs/state.md`](docs/state.md).

## Regional law

Normattiva has no regional laws, so the laws of all 20 Regions and of the two autonomous Provinces were taken from their Assemblies' own databases, or from the Gazzetta Ufficiale's series for the Regions where a site refused automated requests: 52,156 acts, laws, regulations and decrees (Lombardia's as a catalogue only, since its texts site refuses automated requests: its laws are checked as targets, not read). They are read with the state reader and judged against their Region's source or, for a state act, against Normattiva. 16,982 references in the text in force of live regional acts name an act, article or comma that is repealed or absent (14,347 broke after the citing words were written), and 139 dates, deadlines and repeated words are wrong. Each one is a kernel theorem. Reported apart: 2,611 references that a redirect clause saves, and 3,525 in laws whose source gives only their original text or no status. Sources, method, samples and full tables: [`docs/regions.md`](docs/regions.md).

## Limits

- "Repealed" means Normattiva shows the article as repealed. Some references may still work through a general redirect clause in the repealing act ("ogni richiamo a ... si intende riferito a ...") or through transitional rules; for the codes above only D.Lgs. 47/2026 has been checked for one (it has none). The state and regional runs read the redirect clauses (docs/state.md, docs/regions.md).
- The acts added from the *Codici* collection were judged on random samples, not read in full.
- Recall of the citation extractor is not measured. Relative references ("articolo precedente", "medesimo articolo") are not handled.
- Comma-level references are checked where the comma count can be read with confidence (see Further checks); letter-level references ("lettera c)") are not checked yet.
- The text is Normattiva's free consolidated text, which is not the authentic text (only the Gazzetta Ufficiale is).

## Reproduce

```sh
python3 -I tools/fetch.py      # download sources, record hashes in data/sources.json
python3 -I tools/akn.py        # parse into data/model/
python3 -I tools/cite.py       # extract citations
python3 -I tools/generate.py   # write Gen/** and results/**
python3 -I tools/gen_checks.py # write GenChecks/** and results/checks/**
python3 -I tools/cited.py      # list the other laws the acts cite
python3 -I tools/fetch_cited.py    # download those laws
python3 -I tools/fetch_held.py     # the acts under the numbers of citations with wrong details
python3 -I tools/akn_cited.py      # parse them
python3 -I tools/generate_cited.py # write Cited/** and results/cited*
lake build                     # the kernel checks the codes and the laws they cite
lake env lean Audit.lean       # axiom audit
lake env lean AuditChecks.lean  # axiom audit of the further checks
lake env lean AuditCited.lean  # axiom audit of the cited laws
python3 -I tools/fetch_state.py --years 1861-2026           # every state act: yearly exports, text in force
python3 -I tools/fetch_state.py --mode O3 --years 1943-2026 # acts repealed in full, original text
python3 -I tools/fetch_collections.py                       # Normattiva's ready-made collections (the old years)
python3 -I tools/state/parse.py --jobs 4                    # parse into data/model/state/
python3 -I tools/state/parse.py --mode O3 --jobs 4          # the same for the acts repealed in full
python3 -I tools/state/index.py                             # one index of every act, article and comma
python3 -I tools/state/refs.py --jobs 4                     # read and judge every reference
python3 -I tools/state/texts.py --jobs 4                    # dates, deadlines, words written twice
python3 -I tools/state/findings.py                          # classify the findings
python3 -I tools/state/vigenza.py                           # repeals dated before the citing act: read the text in force on its date
python3 -I tools/state/findings.py                          # again, with those readings (data/state-vigenza.json)
python3 -I tools/state/gen_lean.py                          # write StateGen/** and results/state/**
lake build StateGen                                         # every state act, built on its own (docs/state.md)
lake env lean AuditState.lean > results/state/axioms.txt    # axiom audit of the state acts
python3 -I tools/state/report.py --write                    # the numbers in docs/state.md
python3 -I tools/regions/<region>.py fetch && ... convert   # each Region's source (docs/regions.md, Sources)
python3 -I tools/regions/region_index.py                    # one index of every regional act
python3 -I tools/regions/region_refs.py                     # read and judge every regional reference
python3 -I tools/regions/region_findings.py                 # classify them
python3 -I tools/regions/region_texts.py                    # dates, deadlines, words written twice
python3 -I tools/regions/region_gen_lean.py                 # write RegionGen/** and results/regions/**
lake build RegionGen && lake env lean AuditRegions.lean > results/regions/axioms.txt
python3 -I tools/regions/region_report.py --write           # the numbers in docs/regions.md
python3 -m pytest -q tests
```

Build times are in [`results/build-log.txt`](results/build-log.txt).

## Sources and licence

Fonte: Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca dello Stato, licenza CC BY 4.0. Testo non autentico e gratuito.

Code licence: not chosen yet.
