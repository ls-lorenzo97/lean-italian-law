<p align="center">
  <img src="assets/banner-it.svg" alt="Il diritto italiano in Lean, Italian law in Lean" width="880">
</p>

<p align="center"><a href="README.md">English</a> · <b>Italiano</b></p>

# Il diritto italiano in Lean

Il diritto italiano, scritto in Lean 4, perché un verificatore di dimostrazioni possa controllare ciò che la legge dice di se stessa e trovare dove sbaglia.

La Costituzione, i 48 atti della raccolta *Codici* di Normattiva, ogni atto statale presente su Normattiva dal 1861 e le leggi delle 20 Regioni e delle due Province autonome diventano dati strutturati: atti, articoli, commi e i rinvii tra di essi. Poi il kernel di Lean controlla i rinvii. Quando un rinvio indica un atto, un articolo o un comma abrogato o mai esistito, il fatto è enunciato come teorema e dimostrato.

> **45.958 rinvii nel diritto italiano in vigore puntano a un testo abrogato o inesistente:** 28.510 nelle leggi dello Stato e 17.448 nelle leggi regionali. Ciascuno è verificato dal kernel di Lean, in 191.009 teoremi che non usano assiomi oltre a `propext`.
>
> Non tutti sono errori da correggere. Un campione casuale di 200 rinvii statali è stato letto uno per uno da Claude (un'IA) sul testo vigente di Normattiva il 16 dicembre 2026. 93 erano rinvii rotti in una norma che ha ancora effetti giuridici, 91 dei quali ancora nel conteggio qui sopra: circa 11.700 dei 28.510 (10.000-13.500), cioè il 41,1% (intervallo al 95%: 35,0%-47,4%). I rinvii trovati dopo l'estrazione del campione sono in quel totale e non nella stima, che quindi è per difetto. Di questi, circa 5.000 stanno in norme applicate ancora oggi, gli altri in norme superate nei fatti. La maggior parte degli altri rinvii sta in una norma che ha esaurito i suoi effetti: un termine scaduto, un provvedimento una tantum, un insieme chiuso di casi passati. I rinvii regionali non sono stati campionati. [Come è stato letto il campione](docs/state.md#which-faults-are-errors-to-fix) (in inglese).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/chart-years-it-dark.svg">
  <img src="assets/chart-years-it-light.svg" alt="Rinvii a testo abrogato, per anno dell'abrogazione">
</picture>

## In sintesi

| | Leggi dello Stato | Leggi regionali | Totale |
|---|--:|--:|--:|
| Atti indicizzati | 204.770 | 54.203 | 258.973 |
| Atti in vigore il cui testo è controllato | 80.701 | 18.229 | 98.930 |
| Rinvii giudicati | 591.869 | 460.533 | 1.052.402 |
| **Rinvii a testo abrogato o inesistente** | **28.510** | **17.448** | **45.958** |
| Date impossibili, termini già scaduti, parole ripetute | 805 | 289 | 1.094 |
| Citazioni di un atto con la data sbagliata | 3.796 | non controllate | 3.796 |
| Citazioni di un atto che non esiste | 215 | non controllate | 215 |
| Riportati a parte, non contati sopra | 18.646 | 31.060 | 49.706 |
| di cui salvati da una clausola di rinvio | 8.860 | 5.641 | 14.501 |
| Teoremi di Lean verificati dal kernel | 105.757 | 79.273 | 185.030 |

In più, i 48 codici sono letti a fondo, articolo per articolo e comma per comma, insieme alle 676 altre leggi che citano: altri 5.979 teoremi ([I codici, a fondo](#i-codici-a-fondo)). In tutto, 191.009 teoremi.

## Alcuni risultati

| Dove | Cosa dice il testo | Cosa non va |
|---|---|---|
| Codice delle assicurazioni private, art. 344-decies | "l'aggiustamento per la volatilità di cui all'articolo 37-septies" | Il codice non ha un art. 37-septies: l'aggiustamento per la volatilità è all'art. 36-septies. |
| Disp. att. c.p.c., art. 128 | "a norma dell'art. 1633 secondo comma del Codice" | Il Codice di procedura civile non ha un art. 1633; la norma voluta è l'art. 163, secondo comma. |
| Codice civile, art. 2409-octiesdecies | "provvede senza indugio a norma dell'articolo 2386" | Il D.Lgs. 47/2026 ha riscritto l'articolo citando l'art. 2386, che lo stesso decreto ha abrogato. |
| Disp. att. c.c., art. 111-septies | "nel termine previsto all'articolo 223-duodecies del codice" | Il Codice civile non ha un art. 223-duodecies, le disp. att. c.c. sì: il rinvio indica l'atto sbagliato. |
| Codice civile, art. 2625 (e artt. 2629-bis, 2635, 2638) | "diffusi tra il pubblico in misura rilevante ai sensi dell'articolo 116 del testo unico di cui al decreto legislativo 24 febbraio 1998, n. 58" | L'art. 116 del TUF è stato abrogato dalla L. 21/2024 senza clausola di rinvio; quattro articoli del Codice civile vi rinviano ancora. |
| Norme in materia ambientale (D.Lgs. 152/2006) | due articoli numerati 298-bis | Lo stesso numero per due articoli diversi, nella Parte V e nella Parte VI. |
| Codice di procedura penale, art. 347 | "anche anche" | Una parola scritta due volte nel testo vigente. |

Ogni riga è un teorema verificato dal kernel ed è stata riletta sul testo di Normattiva; gli elenchi completi sono in [`docs/codes.md`](docs/codes.md) (in inglese).

## Da dove vengono i rinvii a testo non più vigente

Quasi tutti i rinvii si sono rotti dopo essere stati scritti: 25.350 dei 28.510 nelle leggi dello Stato indicavano un testo che era in vigore quando l'atto è stato emanato ed è stato abrogato in seguito, senza che nessuno aggiornasse il rinvio. Solo 524 erano rotti già il giorno in cui sono stati scritti. Il solo 2008, l'anno delle grandi abrogazioni di semplificazione, ne ha lasciati 9.484 tra leggi dello Stato e regionali. Gli atti abroganti che ne hanno lasciati di più:

| Atto abrogante | Rinvii che puntano ancora a ciò che ha abrogato |
|---|--:|
| D.L. 22 dicembre 2008, n. 200 | 4.953 |
| D.L. 25 giugno 2008, n. 112 | 4.150 |
| D.Lgs. 13 dicembre 2010, n. 212 | 3.196 |
| L. 7 aprile 2025, n. 56 | 1.452 |
| D.Lgs. 3 aprile 2006, n. 152 | 1.345 |
| D.Lgs. 18 aprile 2016, n. 50 | 1.002 |
| D.L. 22 giugno 2012, n. 83 | 547 |
| D.P.R. 13 dicembre 2010, n. 248 | 508 |

## Le leggi dello Stato

Ogni atto degli open data di Normattiva: 204.770 atti dal 1861 al 2026, 80.701 dei quali in vigore, scaricati il 9 e 10 dicembre 2026. I rinvii sono letti solo nei commi in vigore degli atti vigenti, e giudicati solo quando le parole indicano un atto e una disposizione precisi.

Questi testi sono anteriori ai nuovi testi unici fiscali. Dal 1° gennaio 2027 otto testi unici prendono il posto del testo unico delle imposte sui redditi (D.P.R. 917/1986), di gran parte del decreto IVA (D.P.R. 633/1972) e di altri atti tributari, e dicono che i rinvii a ciò che abrogano si intendono fatti ai loro articoli. Finché i testi non saranno scaricati di nuovo, gli atti vecchi sono giudicati qui come erano nel dicembre 2026 ([docs/state.md](docs/state.md)).

| Tipo | Già morto quando scritto | Rotto in seguito | Data incerta | Totale |
|---|--:|--:|--:|--:|
| rinvia a un atto abrogato per intero | 275 | 18.618 | 1.708 | 20.601 |
| rinvia a un articolo abrogato | 189 | 5.597 | 628 | 6.414 |
| rinvia a un articolo che l'atto non ha mai avuto | 0 | 0 | 24 | 24 |
| rinvia a un comma abrogato | 60 | 1.135 | 62 | 1.257 |
| rinvia a un comma che l'articolo non ha | 0 | 0 | 214 | 214 |
| **totale** | **524** | **25.350** | **2.636** | **28.510** |

Trovati anche: 60 date impossibili ("31 febbraio"), 62 termini già scaduti il giorno della pubblicazione, 439 parole e 244 gruppi di parole scritti due volte ("su un su un"), 3.796 citazioni che indicano un atto con una data che non è la sua ("legge 9 agosto 1990, n. 241": l'atto 241 del 1990 è la legge del 7 agosto) e 215 di un atto che non esiste ("legge 26 giugno 1990, n. 1651": gli atti del 1990 finiscono al numero 461). Riportati a parte, non contati sopra: 8.860 rinvii il cui testo morto è reindirizzato da una clausola di rinvio della legge, 3.728 che stanno in una voce di bilancio o in una norma di spesa per anni ormai passati, 4.383 in una norma giunta al termine per le sue stesse parole (un atto su un solo caso, un termine scaduto, una classe di casi passati chiusa da cinquant'anni o più, un accordo sindacale per anni passati, una norma per anni indicati e ormai passati), 52 a una disposizione la cui abrogazione la fonte stessa lascia aperta, i rinvii a decreti-legge decaduti e gli atti che Normattiva indica come abrogati ma serve ancora come vigenti. Metodo, livelli, campioni e tempi: [`docs/state.md`](docs/state.md) (in inglese).

## Le leggi regionali

Normattiva non pubblica leggi regionali: le leggi di ogni Regione vengono dalla banca dati della sua Assemblea, o dalla serie della Gazzetta Ufficiale per le Regioni il cui sito rifiuta le richieste automatiche, scaricate nel dicembre 2026. Dei 54.203 atti indicizzati (leggi, regolamenti e decreti), 37.262 hanno il testo degli articoli, e le 18.229 leggi in vigore di cui la fonte dà il testo degli articoli sono quelle controllate per gli errori; gli altri atti sono letti come destinazione dei rinvii, o riportati a parte. Un rinvio regionale a un atto dello Stato è giudicato su Normattiva.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/chart-regions-it-dark.svg">
  <img src="assets/chart-regions-it-light.svg" alt="Rinvii a testo abrogato o inesistente, per Regione">
</picture>

| Regione | Atti indicizzati | Leggi controllate | Rinvii a testo morto | Errori nel testo | Riportati a parte |
|---|--:|--:|--:|--:|--:|
| Abruzzo | 2.204 | 0 | 0 | 0 | 1.128 |
| Basilicata | 2.357 | 352 | 585 | 23 | 1.411 |
| Calabria | 2.237 | 1.277 | 753 | 13 | 962 |
| Campania | 2.026 | 1.195 | 1.023 | 24 | 681 |
| Emilia-Romagna | 1.969 | 696 | 904 | 11 | 863 |
| Friuli-Venezia Giulia | 3.916 | 0 | 0 | 0 | 3.878 |
| Lazio | 2.841 | 1.500 | 1.784 | 20 | 2.019 |
| Liguria | 2.207 | 1.145 | 990 | 7 | 957 |
| Lombardia | 2.762 | 0 | 0 | 0 | 1.087 |
| Marche | 2.326 | 1.325 | 1.117 | 11 | 3.335 |
| Molise | 852 | 0 | 0 | 0 | 621 |
| Piemonte | 2.982 | 1.281 | 1.375 | 24 | 590 |
| Provincia di Bolzano | 3.613 | 1.462 | 1.293 | 7 | 666 |
| Provincia di Trento | 2.731 | 752 | 1.609 | 15 | 811 |
| Puglia | 2.729 | 2.014 | 1.689 | 51 | 1.137 |
| Sardegna | 2.629 | 1.991 | 2.099 | 19 | 2.472 |
| Sicilia | 3.141 | 0 | 0 | 0 | 3.400 |
| Toscana | 3.838 | 1.314 | 930 | 46 | 542 |
| Trentino-Alto Adige | 1.231 | 769 | 181 | 3 | 398 |
| Umbria | 2.289 | 1.156 | 1.116 | 15 | 1.821 |
| Valle d'Aosta | 1.662 | 0 | 0 | 0 | 1.082 |
| Veneto | 1.661 | 0 | 0 | 0 | 1.199 |
| **totale** | **54.203** | **18.229** | **17.448** | **289** | **31.060** |

Per Abruzzo, Friuli-Venezia Giulia, Molise, Sicilia, Valle d'Aosta, Veneto la fonte dà solo il testo originario di ogni legge, senza dire se è ancora in vigore: le loro leggi sono lette e ciò che citano è conservato, ma riportato a parte come "stato non indicato", mai nel totale. Il catalogo della Lombardia dice quali leggi sono in vigore e non ne ha il testo: il testo è quello originario stampato dalla Gazzetta Ufficiale, che una legge successiva può aver cambiato, e anche ciò che cita è riportato a parte. Una legge di una di queste Regioni conta comunque come destinazione dei rinvii di altre leggi quando se ne conosce lo stato.

Dove la fonte non dà lo stato, ciò che le leggi successive della Regione hanno abrogato è letto nelle loro parole ([`results/regions/repeal-clauses.csv`](results/regions/repeal-clauses.csv)): 1.364 atti interi, 3.435 articoli e 3.198 commi. Un rinvio a uno di questi è giudicato.

Lacune delle fonti (`results/regions/coverage.csv`): Abruzzo dal 1987, nessuna legge negli anni 2000-2003 e 2017-2019; Friuli-Venezia Giulia dal 1987; Lombardia nessun testo per le leggi degli anni 1971-1986 e 2011-2023; Molise 1987-2013; Provincia di Bolzano nessun testo per le leggi degli anni 1951-1954 e 1956-1957 e 1960-1962 e 1964-1965 e 1968-1969; Provincia di Trento nessun testo per le leggi degli anni 1951-1952 e 1954-1957 e 1959 e 1963-1969; Valle d'Aosta dal 1987; Veneto dal 1987.

I 31.060 rinvii riportati a parte, per motivo:

| Motivo | Rinvii |
|---|--:|
| abrogazione propria: la legge che cita ha abrogato essa stessa ciò che nomina, come norma transitoria o di salvezza | 2.499 |
| stato non indicato: la fonte della legge che cita non dice se è ancora in vigore | 9.987 |
| testo originario: la legge che cita è in vigore, ma la fonte ne dà solo il testo originario | 1.748 |
| sanati: una clausola della legge reindirizza il rinvio | 5.641 |
| esauriti: una cifra di una legge di bilancio per un anno passato, o una norma di spesa per anni passati | 7.632 |
| scaduti: una norma che non ha più nulla da regolare, come un termine scaduto, una legge su un solo Comune o una norma temporanea il cui tempo è passato, letta una per una | 1.772 |
| citati di proposito: una frase che nomina la legge vecchia sapendo che è vecchia, per ciò che si è fatto in base a essa, perché non c'è più, per tenerla in vigore o per spiegarla, letta una per una | 470 |
| abrogazione incerta: la nota della fonte, o l'atto che abroga, mostra la legge citata abrogata solo in parte, sotto condizione, o non per la legge che cita | 710 |
| decaduti: il decreto-legge citato è decaduto senza conversione | 108 |
| probabili: Normattiva indica l'atto statale come abrogato ma lo serve come vigente | 295 |
| non confermati: l'articolo o il comma manca, ma la lettura non ha confermato che il rinvio sia sbagliato | 198 |
| **totale** | **31.060** |

Fonti, licenze, metodo e campioni: [`docs/regions.md`](docs/regions.md) (in inglese).

## Chi cita una disposizione

Prima di cambiare o abrogare una norma ci si chiede che cosa vi rinvia. `results/citations/` contiene i rinvii letti e giudicati, non solo quelli che falliscono: 628.536 nelle leggi dello Stato e 672.217 in quelle regionali (228.906 in leggi di cui la fonte non dice se sono in vigore). Un comando dice quali disposizioni citano un atto, un articolo o un comma, senza scaricare nulla:

```sh
python3 -I tools/who_cites.py "legge 23 agosto 1988, n. 400" 17
```

L'articolo citato da più atti dello Stato è l'art. 17, L. 23 agosto 1988, n. 400: 834 atti.

Alcune citazioni sfuggono agli strumenti. In brani estratti a caso e letti da un'IA, le tabelle hanno 80 su 94 citazioni di un articolo nelle leggi dello Stato e 70 su 82 in quelle regionali; delle citazioni di un atto intero, senza articolo, 12 su 18 e 21 su 24 (la legge di conversione di un decreto-legge è lasciata fuori di proposito). Una disposizione senza righe può quindi essere citata lo stesso. File, conteggi, cause e campione riletto sui testi: [`docs/citations.md`](docs/citations.md) (in inglese).

## I codici, a fondo

La Costituzione e i 48 atti della raccolta *Codici*, 18.816 articoli, dal Codice civile e dal Codice penale ai codici di procedura e ai codici degli ultimi trent'anni, scaricati il 9 dicembre 2026.

| Controllo | Controllati | Errori |
|---|--:|--:|
| Rinvii a un articolo che non esiste | 21.789 rinvii ad articoli | 3 |
| Rinvii a un articolo abrogato | (gli stessi) | 445 |
| Rinvii a un comma che non esiste o è abrogato | 12.840 rinvii a commi | 42 |
| Citazioni delle 676 altre leggi citate dai codici, a un articolo abrogato | 2.586 citazioni | 142 |
| Citazioni che danno all'atto citato il tipo o la data sbagliati | | 14 |
| Date impossibili | 120.862 date | 0 |
| Termini già scaduti quando l'atto è stato emanato | 1.184 termini | 10 |
| Parole scritte due volte | 957 candidati | 39 |

Il kernel verifica anche la numerazione di ogni atto (due articoli 298-bis nel codice dell'ambiente, un art. 2212-septiesdecies senza il suo sexiesdecies nel codice dell'ordinamento militare), e un primo nucleo di regole codifica le quote di eredità che il Codice civile riserva ai familiari (artt. 537-544). Ogni tabella, ogni errore e ogni lettura: [`docs/codes.md`](docs/codes.md) (in inglese).

## Come funziona

1. **Struttura.** Un lettore trasforma il testo ufficiale di ogni atto (XML Akoma Ntoso di Normattiva e delle Regioni, o il testo pubblicato) in un valore Lean: i suoi articoli in ordine, ciascuno con la sua designazione (`2645-ter`, `648-ter.1`, `314/2`), i suoi commi e se è abrogato.
2. **Rinvii.** Ogni rinvio è letto dalle parole ("articolo 52, secondo comma, del codice penale", "artt. 1120, 1121 e 1136", "articoli da 2 a 5"), ricondotto a un atto e a una disposizione precisi e scritto come dato Lean, con la posizione in cui dovrebbe trovarsi la destinazione. Un rinvio che non si può determinare con certezza è messo da parte, mai indovinato.
3. **Dimostrazione.** Per ogni gruppo di atti un teorema enuncia l'elenco esatto dei rinvii che falliscono, e `decide +kernel` lo dimostra: il kernel cerca ogni destinazione e conferma che quelle elencate sono abrogate o inesistenti e che ogni altro rinvio giudicato è corretto. Niente `sorry`, niente `native_decide`, solo il nucleo di Lean; la verifica degli assiomi non trova nulla oltre a `propext`.
4. **Lettura.** Un rinvio che nomina di proposito un testo morto (in una clausola che abroga o modifica, in una citazione, in una norma transitoria, o salvato da una clausola di rinvio) non è un errore. Ogni tipo di risultato è stato campionato a caso e riletto sul testo, per misurare quanto spesso la lettura è giusta.

## Quanto fidarsi

Un teorema dimostra un enunciato sul testo così come è stato letto: che la disposizione citata è abrogata o assente nella fonte. Quanto la lettura sia giusta è stato misurato su campioni casuali, riletti sul testo da Claude, il modello di IA che ha costruito il progetto, non da una persona. Prima di fare affidamento su un singolo risultato, fatene controllare un campione da un giurista.

| Risultato | Leggi dello Stato: confermati | Leggi regionali: confermati |
|---|--:|--:|
| rinvia a un atto abrogato per intero | 37 su 40 | 38 su 40 |
| rinvia a un articolo abrogato | 40 su 40 | 40 su 40 |
| rinvia a un comma abrogato | 39 su 40 | 40 su 40 |
| data impossibile | 60 su 60 | 17 su 19 |
| termine già scaduto il giorno della pubblicazione | 61 su 61 | 19 su 22 |
| parola scritta due volte | 60 su 60 | 58 su 60 |
| gruppo di parole scritto due volte | 224 su 229 | 138 su 138 |
| cita un atto con una data che non è la sua | 59 su 60 | non controllate |
| cita un atto che non esiste | 176 su 194 | non controllate |

I rinvii a un articolo o a un comma assente non sono campionati ma letti uno per uno: nelle leggi dello Stato sono stati letti 32 rinvii a un articolo assente e 399 a un comma assente, e contano solo quelli confermati. Nei codici, 117 citazioni su 120 estratte a caso sono risultate lette correttamente, e ogni errore riportato è stato riletto e confermato. Campioni e semi: `results/*/verdicts.json`.

Questi campioni misurano la lettura: che le parole indichino quella disposizione e che sia morta. Se il rinvio sia un errore da correggere è un'altra domanda, a cui risponde un secondo campione di 200 rinvii statali letti sul testo vigente: lo è circa il 41,1% di quelli contati (35,0%-47,4%), e la maggior parte degli altri sta in una norma che ha esaurito i suoi effetti ([`docs/state.md`](docs/state.md#which-faults-are-errors-to-fix), in inglese).

## I file dei risultati

| File | Contiene | Righe |
|---|---|--:|
| [`results/state/findings.csv`](results/state/findings.csv) | ogni risultato statale giudicato: errori e livelli riportati a parte, con le parole che citano | 47.156 |
| [`results/state/text-faults.csv`](results/state/text-faults.csv) | date, termini, parole e gruppi di parole ripetuti nelle leggi dello Stato | 805 |
| [`results/state/cited-dates.csv`](results/state/cited-dates.csv) | le citazioni di un atto con la data sbagliata o di un atto che non esiste nelle leggi dello Stato, e quelle messe da parte | 9.122 |
| [`results/state/acts.csv`](results/state/acts.csv) | ogni atto indicato da un risultato statale, con il suo stato e il titolo | 17.605 |
| [`results/regions/findings.csv`](results/regions/findings.csv) | ogni risultato regionale giudicato | 48.508 |
| [`results/regions/text-faults.csv`](results/regions/text-faults.csv) | date, termini, parole e gruppi di parole ripetuti nelle leggi regionali | 289 |
| [`results/regions/acts.csv`](results/regions/acts.csv) | ogni atto indicato da un risultato regionale, con il suo stato e il titolo | 16.019 |
| [`results/regions/repeal-clauses.csv`](results/regions/repeal-clauses.csv) | ciò che le leggi regionali successive hanno abrogato, dove la fonte non dà lo stato | 7.997 |
| [`results/citations/state.csv`](results/citations/state.csv) | chi cita chi: ogni rinvio giudicato di un atto dello Stato a un altro atto | 410.779 |
| [`results/citations/state-own.csv`](results/citations/state-own.csv) | lo stesso per i rinvii di un atto dello Stato ai propri articoli | 184.525 |
| [`results/citations/regions.csv`](results/citations/regions.csv) | ogni rinvio giudicato di un atto regionale a un altro atto | 467.432 |
| [`results/citations/regions-own.csv`](results/citations/regions-own.csv) | lo stesso per i rinvii di un atto regionale ai propri articoli | 176.692 |
| [`results/faults.csv`](results/faults.csv) | i codici: rinvii ad articoli inesistenti o abrogati | 448 |
| [`results/checks/comma-faults.csv`](results/checks/comma-faults.csv) | i codici: rinvii a commi inesistenti o abrogati | 42 |
| [`results/cited-faults.csv`](results/cited-faults.csv) | le citazioni di altre leggi nei codici che falliscono | 170 |

I campioni riletti sono in `results/*/verdicts.json`, le verifiche degli assiomi in `results/*/axioms.txt`. Il campione letto sul testo vigente è in `data/state-sample.json`, una lettura per riga con il suo motivo, e contato in `results/state/sample.json`. Ogni riga indica gli atti con il loro URN (`decreto.legge:2008-06-25;112`), l'identificativo standard degli atti normativi italiani.

## Compilazione

```sh
lake build                 # i codici, le leggi che citano, gli altri controlli
lake build StateGen        # ogni atto dello Stato
lake build RegionGen       # ogni atto regionale
python3 -m pytest -q tests
```

Lean 4.36.0, solo il nucleo, nessuna dipendenza. La compilazione delle leggi dello Stato richiede circa 21 minuti su 4 core; nessun processo Lean supera i 3,5 GB. Come rigenerare ogni file dalle fonti ufficiali: [REPRODUCE.md](REPRODUCE.md) (in inglese).

## Limiti

- Il testo è quello consolidato e gratuito di Normattiva e delle banche dati regionali, che non è il testo ufficiale: lo sono solo la Gazzetta Ufficiale e i bollettini regionali.
- "Abrogato" significa che la fonte indica la disposizione come abrogata. Un rinvio può ancora funzionare grazie a una norma transitoria; i rinvii salvati da una clausola di rinvio sono letti e riportati a parte.
- Sono giudicati solo i rinvii le cui parole indicano un atto e una disposizione precisi. I rinvii relativi ("articolo precedente") e le lettere di un comma ("lettera c)") non sono controllati, e altri sfuggono agli strumenti: in brani estratti a caso e letti da un'IA trovano 183 citazioni su 218. I rinvii trovati sono un minimo, non un censimento.
- Un rinvio a un comma è giudicato solo dove i commi dell'articolo si possono contare senza dubbi.
- Sette tra Regioni e Province sono lette nel testo originario delle leggi, perché la fonte non ne dà altri o il sito rifiuta le richieste automatiche: i loro risultati sono riportati a parte.
- Le fonti regionali hanno lacune, elencate sotto Le leggi regionali: una legge che la fonte non ha non è letta, e un rinvio a essa non è giudicato.
- Il livello "esauriti" e, nelle leggi dello Stato, il livello "scaduti" sono regole sulle parole, verificate a campione: possono contenere una voce di bilancio o un termine che nasconde una norma durevole, e una frase il cui termine è passato ma il cui effetto resta (un immobile vincolato su domanda presentata entro una data). Una norma per anni indicati e ormai passati ("per l'anno 1993") è soltanto proposta, e decide la lettura fatta da Claude (un'IA) (`data/state-expired-reviews.json`). Nelle leggi regionali tutte le regole del livello "scaduti" propongono soltanto, e decide la lettura (`data/region-expired-reviews.json`).
- Un rinvio a testo non più vigente non è sempre un errore da correggere. Il livello "esauriti" toglie le voci di bilancio e le norme di spesa per anni passati, il livello "scaduti" le norme che non hanno più nulla da regolare: un atto su un solo caso, un termine scaduto, una classe di casi passati chiusa da cinquant'anni o più, un accordo sindacale per anni passati, una norma per anni indicati e ormai passati e, nelle leggi regionali, una norma temporanea il cui tempo è passato ("fino al nuovo regolamento"). Una norma che non ha più nulla da regolare ma che queste regole non riconoscono è ancora contata nel numero in apertura, e così una frase che, letta, si può intendere in due modi. Il campione in [docs/state.md](docs/state.md#which-faults-are-errors-to-fix) dice quante sono nelle leggi dello Stato; per le leggi regionali un campione simile non c'è.
- Una legge può nominarne di proposito una vecchia: per ciò che si è fatto in base a essa, perché non c'è più, per tenerla in vigore o per spiegarla. Nelle leggi regionali la lettura della frase fatta da Claude (un'IA) toglie questi rinvii dal numero in apertura (`data/region-purpose-reviews.json`), dove la propongono il giorno dell'abrogazione o le parole. Nelle leggi dello Stato nessuno li ha ancora letti: sono contati nel numero in apertura.

## Fonti e licenza

**Leggi dello Stato.** Fonte: Normattiva (https://www.normattiva.it), Istituto Poligrafico e Zecca dello Stato, licenza CC BY 4.0. Testo non autentico e gratuito. **Leggi regionali.** La fonte di ogni Regione, con le sue condizioni, è elencata in [`docs/regions.md`](docs/regions.md#sources) e in `data/sources-regions.json`, con l'impronta di ogni file letto. Le leggi sono atti ufficiali, esclusi dal diritto d'autore (l. 633/1941, art. 5).

**Metodo.** È la controparte italiana di [lean-us-law](https://github.com/lexifina/lean-us-law) di Lexifina (diritto federale e statale degli Stati Uniti) e di [lean-canadian-law](https://github.com/richardsondx/lean-canadian-law) di Richardson Dackam (diritto federale canadese). Il codice e i dati sono un lavoro indipendente, scritto da zero per le fonti italiane.

**Come citare.** Chi usa il codice, i dati o i risultati, in un articolo, in uno studio, in un prodotto o in un altro repository, è pregato di citare:

> Lorenzo Schiavone, *Italian law in Lean*, 2026, https://github.com/ls-lorenzo97/lean-italian-law

```bibtex
@software{schiavone_italian_law_in_lean,
  author = {Schiavone, Lorenzo},
  title  = {Italian law in Lean},
  year   = {2026},
  url    = {https://github.com/ls-lorenzo97/lean-italian-law}
}
```

Il pulsante "Cite this repository" di GitHub dà la stessa citazione, presa da [`CITATION.cff`](CITATION.cff). I numeri cambiano quando le fonti sono rilette: accanto a un numero va indicato il commit o il giorno in cui è stato letto. Per un testo preso da una fonte serve anche la citazione della fonte, indicata sopra.

**Licenza del codice:** [MIT](LICENSE), © 2026 Lorenzo Schiavone: ogni copia del codice, o di una sua parte sostanziale, deve conservare questa nota e il testo della licenza.

**Licenza dei risultati e dei rapporti** (tutto ciò che è in `results/` e in `docs/`): [CC BY 4.0](LICENSE-DATA), © 2026 Lorenzo Schiavone: si possono ripubblicare e adattare, per qualsiasi scopo, a condizione di citare Lorenzo Schiavone come indicato sopra, mettere il link alla licenza e dire che cosa è stato cambiato.

Nessuna delle due licenze riguarda i testi e i dati presi dalle fonti, anche dove un risultato li riporta: restano sotto i termini delle fonti, indicati sopra.
