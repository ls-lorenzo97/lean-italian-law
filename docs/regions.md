# Regional law: references to dead text

Normattiva publishes state law only: its open data have no regional laws. This page covers the
laws of the Regions, taken from the databases of their own Legislative Assemblies, and checked
the way docs/state.md checks state law.

**A fault, in one line:** a reference in the text in force of a live regional law whose words name
a regional law, a state act, an article or a comma that the source shows as repealed, and that no
clause around it makes deliberate (a repeal, an amendment, a saving clause, a quotation, a
transitional rule of the law that did the repealing).

**Born broken** means the cited text was already gone on the day the citing law was made, as
docs/state.md reads it: the repealing act is older than the citing law and the text in force on
that day shows the cited text gone (data/state-vigenza.json). A repeal often takes effect later than
the act that orders it, and that text has been read for state citing acts only, so a regional
reference to a text repealed before the citing law is reported as timing unknown. The state repeals that
Normattiva's text does not show, and whose day was read
([`data/state-put-off-repeals.json`](../data/state-put-off-repeals.json), docs/state.md), have that day, and it
is used here too. **Broken later**
means the cited text died after every act that wrote the citing words: the citing law, and each
later law that a note on the comma or its article names ("Comma sostituito con l.r. 1 dicembre
1998, n. 88"). Where the cited text is regional, these acts and the one that repealed it count from the
day on which they came into force (below); where it is a state act, all of them from their date. Words that
cite an act younger than all of these were put in by a law whose date no note gives in a form the tools
read, and when is not known. Anything else is reported as timing unknown.

## Sources

| Region | Source | What it holds | Licence |
|---|---|---|---|
| Toscana | Raccolta Normativa of the Regional Council: "Scarica i dati", one zip of Akoma Ntoso files per legislature, I to X (1970-2020), and the act pages (`articolo?urndoc=urn:nir:regione.toscana:legge:2021-01-12;3`) | the text in force of every law, a law repealed in full kept as its heading and the note "[Abrogata con ...]" | CC BY 3.0 |
| Emilia-Romagna | Demetra, the Legislative Assembly's database: one page per law (`articolo?urn=er:assemblealegislativa:legge:1980;1`) | the coordinated text in force, with the Assembly's notes; a law repealed in full kept as its heading and "(Legge abrogata da ...)" | the site reserves its rights; the laws are official acts, outside copyright (l. 633/1941, art. 5), and only references, short contexts and repeal notes are published here |
| Piemonte | Arianna, the Regional Council's database: the chronological index and each act's page at today's date | the text in force, laws and regulations; a repealed act has no text, only the note of its repeal | CC BY-NC-SA 3.0 IT, as the site declares |
| Lombardia | the catalogue "CRL - Leggi Regionali della Lombardia" on dati.lombardia.it (the texts site refuses automated requests); the texts from the Gazzetta Ufficiale, 3rd special series (Regions), 1987-2010 and from 2024 | number, date, title and status of each law; the original text of those that the Gazzetta printed, laws and regulations | CC0 1.0; official publication |
| Veneto | the Regional Bulletin (BUR), search by year and type, one page per act (the Council's site answers 403); for the laws of 1987-2004 that it lists without a text, the Gazzetta Ufficiale, 3rd special series (Regions) | the text as published, no status | the BUR's terms of use |
| Trentino-Alto Adige | the Region's open data API and the coordinated texts (PDF, Word export) | the text in force, laws | none stated |
| Marche | the Regional Council's database, archive of the texts in force, one page per act | the text in force, laws, regulations, statutory laws | none stated |
| Umbria | the Legislative Assembly's database, one NIR 2.2 file per act, with every version | the text in force, laws and regulations | none stated |
| Lazio | the Regional Council's database, one page per law (two for a long one) | the coordinated text, laws only | none stated for the texts |
| Abruzzo | the Gazzetta Ufficiale, 3rd special series (Regions), from 1988 (the Council's site closes the connection) | the original text, no status | official publication |
| Campania | the Region's database of laws and regulations | the text in force, laws and regulations; a repealed law has its title and the PDF of its old text only | none stated |
| Puglia | the Regional Council's Bussola Normativa | the text in force, laws and regulations | none stated |
| Basilicata | the Regional Council's database of regional laws | the coordinated text in force, or the original text, or the repealed text | none stated |
| Calabria | the Regional Council's open data catalogue and each law's coordinated text (PDF) | the coordinated text, laws; regulations from the Gazzetta Ufficiale | CC BY 4.0 |
| Liguria | the Legislative Assembly's Raccolta Normativa, one Akoma Ntoso 2.0 file per act | the text in force, laws, regulations, statutory laws; annexes in PDF only | free use citing the source, as the site states |
| Molise | the Gazzetta Ufficiale, 3rd special series (Regions), 1988 to February 2014 (the Council's site blocks every request) | the original text, no status | official publication |
| Sicilia | the Regional Assembly's folder of laws as published in the GURS, its database for 33 more; regulations from the Gazzetta Ufficiale (the coordinated database needs a login, the Region's sites close the connection) | the original text, no status | none stated |
| Sardegna | the Region's database of regional laws (JSON API, Akoma Ntoso); regulations from the Gazzetta Ufficiale | the text in force; "live" means only that the source does not show the law repealed | none stated (open data by d.lgs. 82/2005, art. 52) |
| Provincia di Trento | the Provincial Council's Codice provinciale, each act's last text (Word export) and its card | the text in force, laws and the decrees of the President; a repealed act keeps only its note | none stated |
| Valle d'Aosta | the Gazzetta Ufficiale, 3rd special series (Regions), from 1988, with a few older laws it reprinted (the Council's site closes the connection, the Bulletin is PDF only) | the original text, no status, laws, regulations and decrees of the President | official publication |
| Friuli Venezia Giulia | the Gazzetta Ufficiale, 3rd special series (Regions), from October 1987 (the Region's database closes the connection) | the original text, no status, laws, the statutory law, regulations and decrees of the President (61 decrees printed without their regulation) | official publication |
| Provincia di Bolzano | WeLex, the Province's database: the list of each year's acts, and one Akoma Ntoso 3.0 file for the last Italian version of each; the Gazzetta Ufficiale, 3rd special series (Regions), for the acts it lacks and the words of those it only sums up | the text in force of laws, regulations and decrees of the President, with the Province's notes; of an act repealed in full, its heading and the note; of some old acts, a summary or "testo non più attuale" | free to consult, no licence declared; the official text is that of the Bulletin |

The Tuscan zips were last rebuilt at the end of 2021: their newest note is dated 2021-12-28, while
the act pages carry notes to 2026. So every law the zips hold in force is read again from its act
page, and so is every law from 2021 on (found through the links of the other texts, then one day
at a time between its neighbours, since a page needs the exact date). The zips lack a few numbers
before 2020, mostly budget laws, for which the site has no page either.

WeLex took the place of the Province of Bolzano's LexBrowser, which did not answer. Its files say in
a note which act inserted, replaced or repealed an article or a comma, and the note on a whole act
stands in the line of its publication ("pubblicata nel B.U. ...; abrogata dall'art. 42 della ...").
It holds six acts twice, the second time under a wrong day: only the one that the other acts cite is
kept (WRONG_DAY in tools/regions/bolzano.py). Each note is read at the place its words name ("L'art.
43, comma 3, è stato abrogato ..."), as in l.p. 58/1988 the signs in the text point at the next
notes. An act that the file calls "testo non più attuale", or that it only sums up, keeps the status
"not given" and the words the Gazzetta Ufficiale has of it, if any: the source does not say that it
was repealed. An article whose words only amended another act is not printed ("Modifica l'art. 6
della L.P. 3 gennaio 1986, n. 1").

The Tuscan files leave out the spaces around a link ("alla<ref>legge</ref>sono"), put back on
reading. In many laws since 2016 an amendment keeps only its links and its quoted words, without
the words around them or the quotation marks ("comma 1 dell'articolo 5 della l.r. 60/1999" then
"all'articolo 3 bis del decreto legislativo n. 165 del 1999" then "all'articolo 6 del d. lgs.
74/2018"): such a paragraph gets its quotation marks back, so that the old and the new words are
read as quoted, as in any other amendment.

Demetra marks a comma or an article inserted later ("1 bis", "Art. 10 ter") by its printed number
only, without the anchor the others carry: each such number starts a comma or an article of its
own, instead of running into the one before it.

Trento and Toscana, and at times other Regions, write apart the second suffix of an article put in
between two others: "Art. 36 ter 1" stands between "36 ter" and "36 quater", "Art. 1 bis 1.10"
after "1 bis 1". Such a number is read as "36 ter.1", in the headings and in the words that cite an
article, which are written so in Friuli Venezia Giulia too. Left alone are the number of a comma
("comma 4 bis 1", "art. 5 bis, 1° comma"), a list that lost a comma ("artt. 40, 41 bis 49") and the
number of the first comma after a heading ("Art. 68-bis 1. Il servizio ..."). A point before the Latin
word of a cited number ("articoli 61.bis, 77") is read as a blank.

The sources of Sicilia, Calabria, Basilicata and Sardegna are plain pages and PDFs, where an article of the
law is only a line that begins with "Art. 5". Other lines begin so too. The converters give them back to the
article above them (Layout.own in tools/regions/southcommon.py):

- a line that breaks before a citation ("nei casi previsti dall'" / "art. 26, e negli altri casi"), and the
  row of a table ("Art. 3, comma 12 1.158.000,00", "Art. 5 - « Spese postali » L. 440.000");
- the articles that a comma writes into another law ("è inserito il seguente articolo:" / "Art. 20 bis"), up
  to the next article of the law. Where the page has lost the marks of the quotation, « and » are put in
  their place, and so they are in Sicilia around the commi and the articles that stand between single marks;
- the table of contents that Basilicata prints before article 1 is left out.

In Sicilia some articles were hidden. Since 2018 the page prints "Articolo oggetto di impugnativa v. paragrafo
Note", or the title above the article, on the line of its number: the number has its line again, and l.r.
9/2020 has 28 articles where 8 were read. The paragraph "N o t e" under an article holds what the
Commissario dello Stato challenged, which was never law, or the day of an appeal to the Constitutional Court:
it is left out, up to the next article.

Lazio gives two long laws over two pages each ("(artt. 1-90)" and "(artt. 91-209)"): the two pages
are one law, with the articles of both. When two pages share a key but differ in status or title,
the repealed one is kept (Lazio 1982/60: the same law, one page with the note of its repeal).

The key of an act has the day on which it was promulgated. A source at times gives another: the day of
the bulletin, that of the entry into force, or a slip in the day, the year or the number. The
converters put the act under its own day and number (tools/regions/region_keys.py), and keep the key of
the source beside it:

- data/region-keys.json lists 111 acts of 19 Regions and Provinces with the key of the source, the right
  one and why: the Gazzetta Ufficiale gives another day, the laws that cite the act give another, the day
  is out of the order of the numbers, or the act would be later than the Gazzetta that prints it. Three
  more have in their page the text of another act: l.r. Lazio 22/1982 of 26 February (that of 1 June with
  the same number), l.r. Calabria 20/1983 (21/1983) and r.r. Puglia 3/2014 (4/2014). They keep their
  title and have no text here;
- the site of Puglia often has the day of the bulletin. The act has the day that the official bulletin
  prints at its head, where the site has a link to it: 1,549 acts, nearly all since 2000. For 269 it is
  another day (tools/regions/puglia_burp_dates.json). For 37 the pages of the link do not have the act's
  heading, and the older acts have no link: they keep the day of the site. For 1,522 acts the head of these
  pages also gives the day of the issue, which is that of their publication (puglia_burp_issues.json);
- in Lombardia's catalogue the citation and the column of the day disagree for 14 laws: the citation is
  right;
- the index of the Gazzetta files 21 acts under a Region that did not make them, 14 of them laws of Liguria
  under Veneto. The right Region has them already;
- an act that a source gives twice, once under a wrong key, is one act: 29 copies are left out.

`python3 -I tools/regions/region_keys.py` lists what is still in doubt: 39 acts to which somebody else,
mostly the Gazzetta alone, gives another day, and four pairs with one number in one year. They stay as the
source has them. One of these is l.r. Molise 6/2008 of 18 July: its bulletin is of February 2009, so it is
a law of 2009, and no source gives its day.

Sardegna's database shows repealed text in square brackets, with the editors' note on an article
or a comma ("Legge abrogata dall'art. 4, comma 4, legge regionale 20 ottobre 2016, n. 24 ..."),
and gives nearly every law as in force with an "approximated" validity. The index step
(tools/regions/region_index.py) reads it again: a law with a note "Legge abrogata" is repealed (437
laws, most of them repealed by the simplification law 24/2016), and the commi between "[" and "]"
within an article are repealed text. A bracket closed inside a comma that goes on holds a sentence of it,
and the comma stands, with those after it (l.r. 31/1998, art. 28). An article in brackets whose notes
say only that another law wrote it anew is in force: the database kept the old words (l.r. 16/1991,
art. 3).

Most sites keep a repealed article in its place, without its text or with the text in square brackets,
and say in a note that it was repealed. The converters read the sign by which a site marks it. Where
there was only the note, the text was read as in force. The index step now reads the notes of every
Region alike (tools/regions/own_notes.py):

- an article or a comma is repealed when a note says so ("Articolo abrogato dall'art. 2, L.R. 14 agosto
  1976, n. 24", "Capo III e articoli da 38 a 41 abrogati ...") and the source shows it: nothing is left
  of the text but a heading, or what is left stands in square brackets. A note on the repeal of the law
  says it of an article without its text too. One on a rewording, on some words of a comma or on
  another act does not;
- a law is repealed when a note on the law says so ("Abrogata dall'art. 56 della L.R. 9 aprile 2009, n.
  6"), or when such a note stands on every article that keeps a text. One that leaves some of the law, or
  waits for an event, makes a repeal in doubt (see Tiers);
- Basilicata puts repealed text in square brackets, mostly without a note. There the brackets are enough,
  but not for a text that the Constitutional Court annulled;
- the words in square brackets inside a comma that stands were repealed or annulled too, in every Region:
  a reference in them is not read. The brackets of a remark ("[ndr dell'articolo 9]") and of the title
  of an act after its number ("legge 20 maggio 1970, n. 300 [Norme sulla tutela ...]") strike nothing,
  and neither does one half of a pair;
- the site of the Marche shows as dots a repealed comma, and one that amends another act. The second is
  told by its note ("Il comma 5 sostituisce il secondo comma dell'art. 1 ...") and is not repealed.

1,709 articles, 351 commi and 462 laws that the sources give as in force are repealed in this way. A text that
a source keeps in full is in force whatever its note says, unless the repeal was read in the act that
made it: some notes are wrong, and some tell of a repeal that was undone or has not come yet. The
readings are in data/region-repeal-reviews.json: 154 articles, 31 commi of others and 34 laws that
were repealed, and 5 laws that stand.

The converters of Lazio, Campania and Puglia read the repeal in the page itself, and there:

- a "[" that the source never closes marks the text that it opens, and no other, where a note on that text, on
  its article or on the act tells of the repeal. Without a note it marks nothing (in_brackets in
  tools/regions/cs_common.py);
- the site of Lazio tells of the repeal of a law in a note on its title, in lines under the title with no
  number ("Pubblicata sul BUR 20 agosto 1991, n. 23 ed / abrogata dall'art. 21 della legge regionale ..."), or in
  the note on its publication. The mark of a note is a number, or one with letters and points: "(1a)", "(1a.1)";
- the site of Puglia marks notes with numbers, and some with dots, "(•)": those with the same mark follow the
  order of the marks, where they are as many. The notes on the heading of a title mark nothing.

The Emilia-Romagna zips ("Scarica i dati") hold 357 laws in Akoma Ntoso out of about 2,800, so the
pages are the source. `data/sources-regions.json` lists, for each Region, the site, its terms, every
bulk file with its size and SHA-256, and for the pages their number, bytes and one SHA-256 over
their sorted hashes (the raw pages are not committed).

Each Region's source is converted to data/model/regions/<region>.jsonl.gz (the format below). Of
Lombardia the site holds only a catalogue (its texts site refuses automated requests), which gives the
status of each law: its text is the one that the Gazzetta Ufficiale's series for the Regions printed,
where it printed one (`gu_regioni.py texts`). So is the text of the laws of Veneto that its Bulletin
lists without one, up to October 2004. Two acts are taken as the same where the kind, the year and the
number agree; the day, the status and the title stay those of the Region's own source, and a law that only the
Gazzetta has comes in with no status. After a law the Gazzetta reprints, in small type, the articles that it
amended as they read from then on: what stands after the note on the approval or under "Nuovo testo" is not the
law's own and is left out.

A Region known only from a bulletin (Veneto from its own, Abruzzo, Molise and the Lazio
regulations from the Gazzetta Ufficiale's series for the Regions, which starts in 1988; Valle
d'Aosta and Friuli Venezia Giulia, whose own sites closed the connection, from the same series) is read
in its original text, with no status: see the tiers below. Molise's acts in that series stop in February 2014. The series prints budget laws as
"(Omissis)": such a law has no text to check (Valle d'Aosta 127, Friuli Venezia Giulia 121,
Lombardia 120, Veneto 85). The series files 92 acts of Trentino-Alto Adige under Bolzano: they are left to the
Region's own source.

What later laws of these Regions repealed is read in their own words (tools/regions/own_repeals.py): "Sono
abrogati: a) la legge regionale 9 settembre 1999, n. 40; b) il comma 3 dell'articolo 5 della legge regionale
13 aprile 2001, n. 11". A clause counts only when all of it is read: each act and each article it names is
found by the same reading as any reference, and what is left must be the words of a repeal and nothing else.
Commi that stand between two articles are of the one before, unless "dell'articolo" follows them ("l'articolo
6, i commi 4 e 6 dell'articolo 8"). "Gli articoli da 18 a 23" are six. Where the source's link holds the
article and the act together, the act is the one the words within it name. The repeals are in
[`results/regions/repeal-clauses.csv`](../results/regions/repeal-clauses.csv), each with the comma that wrote
it, and region_index.load() lays them over the index. So of such a law the tools know that it was repealed, or
which of its articles and commi were, and of everything else still nothing: it is not called in force. Words
in quotation marks repeal nothing, but for those of an article that the comma writes into another law ("è
sostituito dal seguente: «Art. 42. 1. Sono abrogati ...»"): what it repeals goes with the law that writes it.
A regulation repeals no law, a law repeals none of another Region and none that came after it, and a repeal is
dropped where a later law writes the article again or brings the law back. The words of an article or a comma
that was repealed are no longer read as citing text. A day that another sentence of the law gives to its
repeals ("Le abrogazioni di cui al comma 1, lettere da a) a o), decorrono dal 1° gennaio 2015") is not read:
in eight laws some repeals, all of them past, count from the day on which the law came into force and not from
that one.

Of the Province of Bolzano, whose database gives the status of 2,702 acts and none for 901, all the acts are
read, those in force too (MIXED): they repeal some of those without a status, and articles of a law known only
from the Gazzetta. Before WeLex was read no act of the Province had a status, and the clauses told of 491
repeals. WeLex marks 483 of them in the same place, two are of that law, and six are of commi that it still
prints, leaves out or calls replaced: these stand as the source gives them. The other way round, for ten acts
that WeLex shows in force, and for nine articles of l.p. 16/1985, Claude (an AI) read the clause of the later
act that repealed them (data/region-repeal-reviews.json).

Sicily received a number of state laws by laws of its own (public works: l. 109/1994, then d.lgs.
163/2006): a Sicilian reference to such a state act is to the text as received, which may outlive
its state repeal for a while. The checks read the state act as Normattiva gives it.

### What is not checked

- A law the source does not hold. The table "What each source holds" under Results counts, for each
  Region, the laws held, those with article text, the first and last year, the years in between with
  no law and the numbers missing below each year's highest (results/regions/coverage.csv,
  tools/regions/coverage.py). The widest gaps: Friuli-Venezia Giulia, Abruzzo, Veneto and Molise
  start in 1987 (their bulletins in the Gazzetta Ufficiale), Valle d'Aosta has nothing for
  1974-1986, Molise stops in 2013, and Lombardia's catalogue has no text: the Gazzetta Ufficiale
  printed the laws of 1987-2010 and of 2024 and after, and nothing is held of the others. The note
  under the first table of Results says how many of the acts indexed come with article text; the
  references of the laws in force that have it are the ones counted as faults.
- A law the source holds without article text (an old law kept as a scanned annex, a budget law
  kept as a PDF): a reference to one of its articles is "unknown", not a fault.
- A law known only in its original text (a bulletin's, a Tuscan page that gives the "Testo
  Originale" only, Basilicata's "Testo = Originale"), or whose status the source does not give: a
  reference to one of its articles is "unknown" (articles added since are not in it, repealed ones
  not marked); a reference to the law as a whole is read, and to a law whose status is not given
  it is "unknown" too. Its own words are read as citing text, but a fault in them is reported
  apart, as "status not given" or "original text": the law may be repealed, or a later law may
  have changed the citing words. What a later law's own clause repealed is known all the same (Sources, above). (Calabria's "come pubblicato (nessuna modifica indicata)", a law
  the source says was never amended, is read as the text in force.)
- A repeal that no clause read whole gives, in a Region whose source gives no status: a part of a comma ("le
  lettere b) e c)"), a division ("il titolo VII"), a list kept in an annex that the Gazzetta Ufficiale does not
  print, a repeal with a condition or with a day that the clause does not say, or "sono abrogate le disposizioni
  incompatibili". A repeal that a court annulled, or that a later law took back without bringing the text back in
  words, still counts.
- A law whose source runs the next article into a comma (an "Art. 12" heading inside the text
  of article 11, outside quotation marks): its articles are not all there, so a reference to an
  article it lacks is "unknown". An article the source gives as "(Omissis)" has no known commi.
- A law whose source has a quotation mark too few or too many. A number in an open quotation is of
  the quoted text; the converters take it as the law's own when it follows the last one read and
  the quotation is never closed, or when it does not go on from the quoted numbers and no later
  number outside is the same. Where the quotation is never closed and the comma replaces or adds a
  text ("è sostituito dal seguente: «Art. 5"), the commi after it are the quoted ones when they go
  on from the quoted numbers to the end of the article, or when the last of them ends with the
  mark that closes the quotation (own_numbers and still_quoted in tools/regions/common.py). Some
  quoted commi are still read as the law's: where the source has no opening mark, where the quoted
  text opens with words, and in an amendment inside a quoted article. Veneto's converter has a rule
  of its own, which was not changed. An "Art. 3" in a quotation that the source does not
  close is not taken for an article of the law where the commi after it go on from those before it, past the
  twentieth: l.r. Campania 4/2011, of one article, has 266 commi where 129 were read.
- A law whose source leaves out articles and does not say which were repealed (Toscana drops the
  chapters a later law repealed, "Legge parzialmente abrogata con ..."): a reference to an article it
  lacks is "unknown", not "article missing".

Known limits of the reading, found by the independent re-check and left as they are:

- The heading of an article is read as citing text when the source gives it as a comma, so it can
  count as a reference ("Proroga dei termini di impegnabilità dei fondi di cui ... all'articolo 10
  della legge regionale 22 aprile 1987, n. 24", Sardegna); the heading of an amendment is set aside.
  Lines between "Art. N" and comma 1 are read as the heading when they are all in brackets, or when
  they are short, with no list and none of the words of a rule in them (heading_lines in
  tools/regions/cs_common.py); in an article whose commi have no numbers only the brackets tell them apart.
- An exception, or an event that a repeal waits for, is read in the act that repeals
  (tools/regions/repeals_to_read.py lists the clauses with such words that nobody has read yet: none is
  left). For about 1,000 repealed laws and articles with published faults no saved text shows that
  clause, and only the source's note was read. An event that was looked for and not found leaves the
  repeal in doubt, though it may have come. That tool does not list a rule that keeps a law only until an
  event ("continua ad applicarsi fino a"): where nobody read one, the law is counted as repealed, though
  the event may not have come.
- A source that runs two commi together (a missing line break) gives the second one the number
  and the nature of the first.
- An article that the source keeps in full with a note on its repeal is read as in force, unless the act
  that repeals it was read and says so (data/region-repeal-reviews.json): some of these notes stand on
  the wrong article, some tell of a repeal that was undone or that waits for an event. For twelve
  articles and two commi that act could not be read, so they may be repealed: l.r. Lazio 10/1979 artt. 6-bis,
  9 and 12 c. 3, 21/1991 art. 32, 11/1994 art. 7, 14/1998 art. 22, 7/1999 art. 12, 10/2001 art. 269, 3/2004
  artt. 23 and 47 and 4/2006 art. 165 c. 5; l.r. Toscana 66/2011 artt. 59-61.
  Others wait for an event that nothing dates, and stand: l.r. Lazio 4/1984 art. 22, 9/1999 art. 3 and
  14/1999 art. 20, l.r. Campania 15/2005 art. 9 c. 2, l.r. Puglia 7/1997 art. 34 c. 2 and most of 18/1974
  (artt. 4-31, 33-40, 42-51 and 102). Chapter III of l.r. Liguria
  3/1987 stands, because the law that repeals it (35/2011, art. 1) goes on applying it to those in
  office until the ninth legislature.
- A text that the Constitutional Court annulled counts as repealed where the source strikes it and the
  converter reads that sign, mostly in Sardegna, Campania, Calabria, Puglia, Basilicata and Lazio; the fault
  then names the ruling. The step that reads the notes marks none, so a reference to any other annulled
  text is not a fault.
- The texts that come from the Gazzetta Ufficiale (Abruzzo, Molise, Friuli-Venezia Giulia, Valle d'Aosta, and
  of Bolzano the acts that WeLex does not print) are read with the converter of Lazio, Campania and Puglia,
  but their pages are not kept: what was corrected in it on 31 December (the brackets above, the numbers of
  the commi under Format) is not in their models yet.
- One half of a pair of square brackets strikes nothing (l.r. Sardegna 28/1995, art. 34), and in a text
  whose source gives no state, such as the regulations of Calabria, the words in brackets are read.
- The spent tier is a rule on words, checked by sample (below): a budget entry that hides a
  lasting rule can be in it, and a spent provision that names no year stays a fault.
- The expired tier holds sentences read one by one (below). A rule that has run its course in a way that
  none of the rules proposes stays a fault, such as one made "in via provvisoria", and so does a sentence that
  can be read in both ways.
- The tier of the laws named on purpose holds sentences read one by one too (below). What proposes them is the
  day of the repeal beside the date of the citing law, or some words. So a reference in a comma that was written
  again after the repeal, and that has none of those words, was not read: it stays a fault. So does one to a
  text of the State whose note gives only the day of a later act that confirmed the repeal ("ha confermato
  l'abrogazione"), where the law that cites it was made before that day. A repeal by an act of the State counts
  here from the date of that act, which can come before the day on which it took effect: a reading of a law made
  between the two goes by the second, and its note says so. The words that the rule looks for are not all those
  that say as much ("restano ferme" is not among them). A sentence ends at a full stop, a semicolon or a new
  line; where the source breaks a comma into short lines, the words of a reading can be one of those lines, and
  a change elsewhere in the comma does not ask for a new reading.

## Format

One law per line, the state format (tools/state/parse.py) plus what the regional sources say:
`key` "legge.regionale.<region>:<date>;<number>", `status` "live" or "repealed" (in full, as the
source says), `status_note` (the source's words), `pub` (the day of the bulletin that printed the act),
`in_force` (the day on which it came into force, where the source has a field for it: Umbria), `closing`
(what the formula after the last article says of that day: Puglia, Umbria), and for each article and
comma the source's editorial `notes`. A title or chapter that the source shows only as a heading with
"Titolo abrogato con ..." is kept as `gone`: the article numbers between the article before it and the
article after it are marked repealed with that note (tools/regions/region_index.py). How many more there
were, with a suffix or after the last article that the source shows, it does not say. A reference to one
of them stays unknown, for a later law may have put it there: l.r. Toscana 61/2020 put article 5 bis into a title
of l.r. 3/1994 repealed in 2016, and the page shows the heading alone. Trento prints every article that
stands, so there it is read as repealed (choose_part in tools/regions/region_refs.py).

Some pages print the same text twice, and each print would be read as a provision of its own
([#10](https://github.com/ls-lorenzo97/lean-italian-law/issues/10)). The converters keep the first print:

- an article with the number, the heading and the words of one before it in the same part, and a run
  of commi printed again right after itself (tools/copies.py, for every Region);
- Puglia, l.r. 40/2016 and 51/2021: after the annex the page prints the whole law again, in its first
  wording. The first print, which has the later changes, is the law;
- Sicilia: 209 files cut a long article in pieces ("ARTICOLO 53 SUBARTICOLO 1"), and each piece prints
  again the article's opening and closing words. The pieces are read as one article, each passage
  once. Where the file prints the whole article too, only the words it lacks are taken from them;
- Liguria, l.r. 14/2003, art. 4: the file holds the table of the comma twice in a row.

The files of Umbria hold every version of an article and of a comma, and mark each one that is no longer in
force "abrogato", also one that was only replaced. A version that another one of the same text followed is
left out (677 articles and 566 commi, on 244 acts). Of art. 12 of l.r. 11/1979, written anew in 1997 and in
2003 and repealed in 2018, the last one alone stays, and its note names the act that repealed it. The note
of the first version names the law that wrote it anew.

Two prints that differ by a word are two versions, and the page does not say which one is in force:
both stay. So does an article of an annex that equals one of the law, and an equal comma that is not
right after its copy, which can stand in another list of the same article.

Signs that came in another code than the text's are put right as the model is written (tools/signs.py): the "°"
of "legge 1° marzo 1986, n. 64" in 321 laws and regulations, all read from the Gazzetta Ufficiale, and the marks of
windows-1252 ("dell’art. 115") in 40, of which 31 of Umbria. In 11 laws of Basilicata of 1989-1995 the "°" comes as
"›" ("4› comma del precedente art. 17", l.r. 6/1990). Umbria's files are read in the encoding that each of
them declares: iso-8859-15, windows-1252 in 142 and UTF-8 in 12. 34 files that declare iso-8859-15 have some letters
in UTF-8 ("piÃ¹ elevata", l.r. 26/1979), and these are read as what they are.

In Lazio, Campania and Puglia the number of a comma may have lost its point, or stand among other signs: "5 La
commissione", "3.. Il direttore", "8.bis. Nel caso", "1[. Alle". It is a comma's where it comes right after the
last one, outside a quotation, begins a sentence, and the next number comes right after it. Where no number
follows, a line of a table or of a list is told by its few words (with_points in tools/regions/cs_common.py). A
number that the source prints twice or out of order stays as it is. Some sources print the number of a comma without
a point and apart from its text: "6", "2 ter", "(1)" in Trentino-Alto Adige, "[4]". It is read as the number (comma_desig in
tools/state/index.py); "1)" and "a." are points of a list and are not. In the pages of Puglia the heading of the next
title stands under the last article before it, and is left out; a division named "7 bis" is an article; and an
act with no article at all is one text.

Toscana also keeps a repealed article as its number and the word "Abrogato.", with the note of the
repeal on the article, on one of its commi, or nowhere. The article is marked repealed when each of
its commi says only that, whatever the note; the note kept is the one of the latest repeal. One
heading may stand for several articles ("Art. 37- Art. 61", "Articoli abrogati."): each of those
numbers is marked repealed.

Trento prints of a law in force only what stands. Of a chapter that was repealed the page keeps the number, the
word "omissis" and the note on the repeal, and not the articles: the numbers missing at such a place are marked
repealed with that note (left_out in tools/regions/trento.py), 38 places in 30 laws and decrees. Where two chapters
without articles stand together and only one was repealed, the page does not tell whose the missing numbers are, and
they stay unknown. Where two acts repealed what is missing at one place, the articles are repealed, the detail gives
the notes on both with "(oppure)" between them, no act is named, and a reference by either of the two is its own
repeal. Of 45 laws repealed but for some articles it prints these alone, and the note stands on the law ("Tranne che
per gli articoli 3 e 4 questa legge è stata abrogata dall'art. 29 ..."): any other number is repealed with it.
17 more laws print no article at all: what was kept of them only amends other laws, or was repealed later. They are
read by hand, in data/region-repeal-reviews.json.

In a law repealed in full a reference to an article gives the repeal of that article, from the notes on
it, also where the source does not mark the article itself as repealed (#54). The notes hold several
statements, on the law, on the article or on a part of it ("Legge abrogata dalla l.r. 13/99, art. 37
Comma abrogato dal terzo comma ..."): one on a rewording, on one comma, on an interpretation or on the
repeal of another law is left out, and one on the article counts before one on the law, which gives way
where the law's own note tells of two repeals. Where an article went twice, by its own repeal and then
with others, the first counts. Where nothing is left, the reference gives what the law's own note says
of its repeal. The converter of Basilicata keeps for this the first words of the page with "abrogat". In
31 laws they tell of one article or comma, or of another act: the note on the law counts there, or none.

## How a reference is read

The reading is the state one (tools/state/refs.py: the same historical, elliptical and quotation
rules), with these additions for regional texts (tools/regions/region_refs.py):

- the sources' own links: Tuscan `/it/legge/regione.toscana/2015-01-07/1/main#art7-com6` and
  `/it/decreto.legislativo/stato/...`, Demetra `articolo?urn=urn:nir:regione.emilia.romagna:legge:...&anc=art24`
  and Normattiva `N2Ls?urn:nir:stato:legge:...`;
- regional laws named in the words: "legge regionale 12 maggio 1994, n. 19", "l.r. n. 19 del 1994",
  "L.R. 19/1994", "medesima legge regionale"; a law of another Region when the words name it;
  a regulation, as said below. The date may be in figures, its year in two of them, and the number may come
  first, for the acts of the State too: "legge regionale 3.3.1978, n. 15", "L.R. 28/94", "legge
  n. 38 del 15 marzo 2010". A date that no law of that number has falls back on the year;
- an act that the words name by its number with no article ("il conseguimento della sanatoria edilizia di cui
  alla legge 28 febbraio 1985, n. 47") is a reference to the whole act, and so is each act of a list in the
  plural ("delle leggi regionali 31 gennaio 1975, n. 12, 24 marzo 1975, n. 18 e 13 marzo 1979, n. 7"). In
  state law such a reference is read from its link alone: Normattiva puts one on nearly every act, the Regions
  on few or none. The act an article belongs to is not counted a second time, nor the law that converted a
  decree-law, nor a short title in brackets after the law it is the title of;
- lists numbered "1)", "2)" under a lead-in ("le seguenti disposizioni della l.r. 51/2014: 1)
  articolo 8, comma 8;"), and a bare article number that another act has, in force or not, is set
  aside as elliptical where the article names that act in the same comma or before it. An act named
  only in a later comma does not count;
- the row of a budget table that names a law by its number alone, before the article ("17/2024,
  art. 24 – Disposizioni ..."), and the rows under it that open with an article and a dash ("Art. 28 -
  Contributi ..."; a row that has the article alone, "Art. 14", is not recognised): the law is regional where the column's title says so ("Legge regionale", "Legge reg.",
  "LR"); elsewhere the reference is set aside, because the kind of the act is not said;
- an act named inside the bracketed title of another act ("l.r. 3 maggio 2007, n. 27 (Misure di
  razionalizzazione ... Modifiche alla legge regionale 5 agosto 2003, n. 44)") is the title's, not
  a reference; so is the act that amended ("come modificata da ultimo dalla legge regionale 2
  aprile 2002, n. 13"), and each item of a list whose lead-in says the items are gone ("le funzioni
  dei seguenti organi già soppressi: ... c) la commissione di cui all'art. 8 della l. 475/1968");
- the links of the other regional sites: Arianna (Piemonte) and Liguria by URN, Lazio and Campania
  by the site's own id (each law's source carries it), Puglia by year and number
  (`azione.asp?K=1998LV28#art5`), and the URN forms Demetra writes for state acts
  (`urn:nir:legge:stato;1977-12-27;984`, `urn:nir:presidente.repubblica:decreto:...`).
- the links of Marche (`trova.php?info=legge:1995-02-20;15&art=3-com2`) and Umbria's links to an
  article of the act itself (`#art29-com2`); a link whose date is a day off (`urn:nir:stato:legge:1970-05-21;281`
  for the law of 16 May) falls back on the year and number when one act has them;
- Puglia's links to a law, a statutory law or a regulation (`azione.asp?K=1998LV28`, `...LS...`,
  `...RV...`), Sardegna's (`leggiregionali.regione.sardegna.it/legge/12/2010/articolo/25%20bis`),
  a regulation linked by URN, and the archive pages of Trento, named by the act ("Decreto del presidente
  della giunta provinciale 26 gennaio 1987, n. 1-41Legisl_1431.aspx"), some of them acts of the State. A
  regulation of the Regional Council is outside the corpus. Where Puglia links the
  words of a law to the regulation of that number and year ("art. 5, comma 6 della L.R. n. 9/2017"), or the
  other way round, the words are followed, and so they are where a source (Puglia, Campania, Lazio) links a regional
  law to another one ("legge regionale 11 febbraio 2002, n. 1" to l.r. 1/2022, 182 links) and the one that the words
  name is held with their day, or with their year where they give no day;
- the statute of the Region (`tools/state/statutes.py`). The five special ones are acts of the State. Of the
  others the tools hold the text for Basilicata, Calabria, Campania, Emilia-Romagna, Liguria, Marche, Puglia and
  Umbria, and the act without its articles for Lazio and Lombardia: a reference to an article of these two is
  counted and not judged. In a Region's own acts "Statuto regionale", "Statuto speciale" and "Statuto della
  Regione" are its own. "Statuto" alone is its own with a capital letter where the article speaks of no body's
  statute, or with a small one where the whole act speaks of none. Between 2004 and 2016 these Regions replaced
  the statutes of 1971: an act older than the one in force means the one before, and is left alone;
- a regulation, named as such ("regolamento regionale 6 settembre 2002, n. 1", "r.r. 1/2002", "regol. reg.
  4/2007") or by the decree of the President that gives it ("decreto del Presidente della Regione 29 dicembre
  2005, n. 0463/Pres.", "d.P.P. 22 giugno 2004, n. 6-16/Leg", "regolamento per la concessione di contributi ..., emanato con decreto
  del Presidente della Regione ..."). Not every decree gives a regulation: one of a day and a number that no
  regulation has is outside the corpus. The year and the number are enough where all the decrees of a year are
  in one series (Friuli Venezia Giulia, Trento, Bolzano), and for what the words call a regulation. "D.P.R."
  alone is a decree of the President of the Republic;
- an article beside its act with no "della" between the two, by the state rule (docs/state.md): "(L.R. 14
  maggio 1984, n. 21, art. 9)", "l.r. 5/1999, art. 7", "art. 13, L. n. 142/1990";
- the amending formulas of regional drafters, besides the state ones. The words they act on are the
  amended act's, and so are the references in them:
  - what is done to a piece of a law's text (an article, a comma, a letter, words, a table), or to
    words in quotation marks: "viene sostituito dal seguente", "vengono aggiunti, dopo il terzo comma,
    i seguenti commi", "è introdotto il seguente", "è premesso il seguente comma", "e' integrato con
    l'aggiunta", "viene integrato nei seguenti termini", "è integrato con le seguenti coppie di
    capitoli", "vanno aggiunte le seguenti parole", "si aggiunge la parola", "sono infine aggiunte",
    "sono eliminate le parole", "vengono eliminate le abrogazioni", "e' cosi' sostituito", "è così
    riformulato", "sono così aggiornati e modificati";
  - what is done at a place that the sentence opens with: "Nell'allegato A della legge ... viene
    aggiunto", "Alla legge regionale 18 luglio 2008, n. 24 sono introdotte le seguenti modifiche"; and
    whatever is done there to words of the law in quotation marks: "Al comma 2-bis dell'art. 28 della
    L.R. n. 2 del 1995, l'espressione “...” è eliminata", "la parola «di trasferimento» deve intendersi
    «di trasferta»";
  - the imperative of the old drafting manuals: "sopprimere le parole", "aggiungere il seguente",
    "aggiungere:", "inserire «", "sostituire il comma 8 con il seguente";
  - an act that takes the place of another, changes it or repeals it: "la presente legge abroga e
    sostituisce la legge", "le disposizioni della presente legge: a) sostituiscono le seguenti norme
    statali", "La presente legge modifica e integra gli articoli 10 e 11", "La presente legge abroga: a)";
  - the same words misprinted: "é inserito" (the accent the wrong way round), "e sostituito dal
    seguente" (the accent lost), "è sostituto dal seguente", "sono sostituire dalle seguenti";
  - a comma that ends a provision's effect: "la legge ... cessa di avere efficacia", "cessa di avere
    effetto il comma", "cessano di applicarsi", "cessa l'applicazione dell'articolo", "L'art. 38 della
    L.R. 9 gennaio 1995, n.2, cessa la sua efficacia", "non si applicano più in Piemonte le disposizioni
    di cui al R.D. 24 maggio 1925, n. 1102", "a decorrere dalla data di entrata in vigore della presente
    legge non si applicano nel territorio regionale le disposizioni della l. 16 giugno 1939, n. 1111"; and
    the exemptions a law grants, which end with it ("Cessano di avere applicazione le esenzioni e le
    agevolazioni tributarie di cui alla legge 22 maggio 1913, n. 468");
  - the heading of an amending article, where the source leaves out what the article does ("Modifica
    dell'art. 4 della legge regionale 1° agosto 1973, n. 17 ... .", Sardegna; Lazio too) or gives the
    heading as the first comma (Sicilia). The heading goes to the first full stop: what follows it in the
    comma is judged by its own words;
  - an authentic interpretation that says "si interpreta nel senso", which speaks of the law as it stood.
    Other ways of saying it ("va interpretato nel senso", "deve intendersi nel senso") are not
    recognised, and the references are judged.

  Such a comma is set aside whole, as one that repeals with the state's words ("sono abrogati", "è
  altresì abrogato") is. Where a comma gives a rule and then repeals with another adverb ("Si applica
  l'articolo 33 del decreto legislativo 12 aprile 2006, n. 163 ... È conseguentemente abrogato l'articolo
  2 della L.R. 3 luglio 2015, n. 18"), only the sentence that repeals is.

  These verbs amend nothing where they are said of other things, and those references are judged:
  people and offices ("il presidente viene sostituito dal vicepresidente", a committee "integrato con i
  seguenti componenti"), a list, a register or a form ("le domande vengono inserite in graduatoria", "va
  inserita la seguente annotazione", "si aggiungono i seguenti parametri della tabella A"), a budget
  ("nel bilancio ... sono introdotte le seguenti variazioni"), a licence, a contract, a time limit or a
  measure of the administration that ends ("tale dichiarazione cessa di avere efficacia"), an aim ("per
  eliminare: a) le trasformazioni") and a duty ("sono tenuti ad inserire la seguente clausola"). A tax, a
  prohibition or an aid scheme that ends is not read as the end of the provision that set it. Judged too
  are the references of a comma that changes an amount or a term of the provision it names ("il termine
  di trenta giorni di cui al quarto comma del medesimo articolo è elevato a sessanta giorni") or departs
  from it ("A modifica di quanto previsto dall'articolo 5 della legge regionale 5 aprile 1994, n. 7, la
  Regione può autorizzare ..."). The state's own formulas have no such limit: a comma with "è soppresso",
  "sono inseriti" or, in the plural, "cessano di avere efficacia" is set aside whatever is suppressed,
  inserted or ends; so is one with "viene soppresso";
- a title in lower case in brackets after an act's number ("d.m. 4 agosto 1988 n. 375 (norme di
  esecuzione della legge 11 giugno 1971 n. 426 ...)"), as a capitalised one;
- a correspondence table that a source runs into the last comma of a law (tens of thousands of
  characters, mostly article numbers): it is not read;
- a repeal note that names its repealer by number and year ("abrogata dal comma 1 dell'articolo 2
  della legge regionale 13 del 2005", Piemonte), in the note's own Region; one that says "soppresso" for
  "abrogato", names a regulation ("dal R.R. n.7/2018, art. 19") or writes the act with a slip ("legge
  regionale 1^ luglio 1996, n. 25", "l.r 65/79", "l.r. 3 maggio2018, n. 2", "L.R. n. 16 del 7-09-1992").
  Where the day or the number is wrong and fits no act ("l.r. 25 maggio 2008, n. 7", and that law of
  Puglia is of 21 May), the act is looked for among those of the Region with that day, or with that
  number and year: it is the only one that names the law in a comma that repeals it, or the article;
- a repeal note with other words between the repeal and the act ("abrogata, unitamente alle sue successive
  modifiche ed integrazioni, dall'art. 72 ...", Sardegna; "abrogata dalla data di entrata in vigore del
  d.p.g.r. 24 dicembre 2010, n. 61/R, in base alle disposizioni dell'art. 52 della l.r. 5 agosto 2009, n.
  51", Toscana): the act is the law, and the repeal counts from the day that the words give, or from the
  one on which its act came into force where that is later (the next point): 25 July 1991, which the notes
  of Sardegna give for the repeals of l.r. 23 July 1991, n. 26, is the day on which it was published. So it
  does from a day written after the act ("l.r. 30 novembre 2023, n. 19, dall'1 gennaio 2024", Marche) or in
  a sentence of its own ("L'abrogazione decorre dal 1° gennaio 1980", Sardegna), and from the day on which
  a later act came into force that put the clause into the one named ("abrogato dall'articolo 4-bis, l.r.
  27 dicembre 2023, n. 62, introdotto dall'art. 10, comma 1, lettera b), l.r. 18 marzo 2024, n. 14",
  Calabria); where the note does not tell of that act, a reading does (below). Where the day is only the
  date of an act that the words name, it is the one on which that act came into force ("dalla data di
  entrata in vigore del regolamento regionale del 23 aprile 2008, n. 6", Lazio: 8 May 2008), or its date
  where the model does not have that act under the number of the note ("n. 1 del 04 gennaio 2021",
  Calabria: it was published, and in force, on that day). Two articles of one act are one repeal
  ("dall'art. 28, secondo comma e dall'art. 35, primo comma, legge regionale 1° giugno 1979, n. 47 a
  decorrere dal 1° gennaio 1980", Sardegna). A repeal without a day of its own counts from the one on which
  its act came into force (the next point). So does a repeal that reaches back behind its act: until then
  the text was in force. So does one that waits for something whose day was not found ("A decorrere dalla
  data di costituzione del comitato sono abrogate ...", Lazio): at least 55 published rows, on 18 laws. And
  so does a repeal at once after which the old rules go on applying for a time (l.p. Trento 6 July 2023, n.
  6, art. 31). The model holds no text of 256 acts that repeal what 1,014 published rows cite: most are
  laws repealed since, which the sites of Toscana, Emilia-Romagna, Liguria, Piemonte, the Marche, Lazio,
  Campania and Trento no longer print. Claude (an AI) read 209 of them, with 890 of the rows, in the
  Gazzetta Ufficiale (3a serie speciale, which prints the laws of the Regions since 1988), in an archive of
  the Region or in the files of Umbria, which still hold these texts. Of the others, mostly from before
  1988 or of the Marche after 1999, and of the acts whose article the source does not print (about 620
  rows, 115 acts), the clause was read only where a reading says so: whether the rest put the repeal off is
  not known. Where only the clause puts a repeal off, to a day or until something happens, a reading gives
  the day of the texts that published rows cite (below). No repeal is older than the act it repeals. No
  article goes after its whole law, where the whole law is cited too, but for four that the repeal of the
  law left standing. A test looks at every published row. A repeal the note tells of besides ("ad
  esclusione dell'art. 13, abrogato dal comma 2 ...") is not taken for the law's own, and an earlier one of
  some articles counts for those alone ("Gli artt. 6, 7 ... e 15 erano già stati abrogati dall'art. 19,
  l.r. 5 settembre 1992, n. 46", on each article of l.r. Marche 25/1980); of two repeals of the whole law
  the first counts ("dalla legge regionale 4 settembre 1997, n. 36 ... e successivamente abrogata ... dalla
  legge regionale 2 aprile 2015, n. 11", Liguria). A note that is on one comma alone names no act for the
  law, and an act of another Region with the same day and number is not taken. Where a source marks a
  repeal and says nothing of it, the finding gives no reason: the text of the provision, which some sites
  keep struck through, is not one;
- the day on which a regional act came into force (tools/regions/in_force.py): it repeals nothing before,
  whatever a note says. It is some days after the act, and at times months: l.r. Sardegna 7 August 2007, n.
  5, came into force sixty days after its publication, on 10 October 2007 (135 published rows), l.r.
  Campania 27 February 2007, n. 3, 180 days after it (72), and l.r. Emilia-Romagna 21 December 2017, n. 24,
  in the next year (142). The act gives the day itself, as one of the calendar or as so many days after its
  publication ("il giorno successivo a quello della sua pubblicazione"), in an article or in the formula
  that the sources of Puglia and Umbria print after the last one. An act that says nothing came into force
  on the fifteenth day after its publication (art. 10 of the preliminary provisions of the Civil Code). One
  whose text, or whose words on this, the source does not hold counts from its publication: it was not in
  force before. The day of publication is in a field of the source, in a note ("Pubblicata nel B.U. Puglia
  6 marzo 1979, n. 15") or in the name of a file (Campania); one that is before the act, or more than 150
  days after it, is a slip and is not used. An act whose publication is not known counts as if it had been
  published on its date: these days are too early by as long as the publication took (42 published rows, 13
  acts). Where the act does not say the day, the one in Umbria's files counts. An act can also be in force
  and apply only from a later day: "questa legge si applica dal 1° gennaio 2016" (l.p. Trento 9 December
  2015, n. 18, 37 rows). Its repeals wait for that day. Claude (an AI) read the day, or the publication, of
  308 acts that no rule tells (data/region-in-force.json), each with the page or the clause that says it:
  171 have no text in the model (144 were read in the Gazzetta Ufficiale), and for 102 the source gives no
  day of publication (96 of Emilia-Romagna) or a wrong one. Nine of them apply only later: five from the
  entry into force of their regulation (l.p. Trento 4/2000, 9/2000, 7/2002 and 12/2004, l.r. Piemonte
  18/1984), one from the tenth legislature (l.r. Piemonte 4/2014), one with the budget for 1992 (l.r.
  Trentino-Alto Adige 10/1991), one with the later of two laws (l.r. Marche 20/1997) and one from the notice
  that the European Commission had nothing against it (l.p. Bolzano 4/1997). region_findings.py
  prints the acts whose words on their day no rule reads and nobody has read, where published references
  count from it: none is left. It finds such words by their form ("le disposizioni della presente legge si
  applicano a decorrere ..."), and does not see an act that says it in another way, or one of which only a
  part comes into force later. For the parts Claude read the closing articles of the acts that repeal:
  where the part that waits holds the repeal, a reading gives the day (the next point). 420 other acts of
  the index have words that no rule reads ("il primo giorno del mese successivo", "dalla XIII legislatura",
  "con effetto dal 1° gennaio"); they repeal nothing that a published reference cites, or a note or a
  reading gives the day. Of the published references to a regional text 10,591 count from the day on which
  the repealing act came into force (1,650 acts), 4,253 of them by the act's own words and 966 by a
  reading. A day can also be too late: the sites of Toscana and Trento leave out the formula that declares
  a law urgent, and such a law came into force before the fifteenth day;
- the act that repealed a text, and the day, where its note does not tell them: the note says "Abrogato"
  and no more, there is none, it names all the acts that repealed a law by parts ("abrogata dal combinato
  disposto dell'art. 62 della l.p. 28 marzo 2003, n. 4 e dell'art. 84 ... della l.p. 27 dicembre 2010, n.
  27", Trento) and not which of them took the article, or it names the act and not the day, which the
  clause gives ("A decorrere dal 1 luglio 2018 sono abrogate ...", Trento) or leaves to another act ("Con
  l'entrata in vigore del regolamento regionale previsto dalla presente legge sono abrogati: a) la L.R. n.
  49/1981", Puglia), or that another article of the act puts off ("Le disposizioni di cui ai Titoli II,
  III, IV, V, VI, VII, VIII e IX entrano in vigore dal 1° luglio 2015", l.r. Liguria 10 April 2015, n. 15).
  So it is where a law went as a whole and an act had repealed the article before: the source tells of the
  last repeal alone, on each article. L.r. Emilia-Romagna 25 November 2002, n. 31, went with l.r. 22
  October 2018, n. 14, but its first seven titles with l.r. 30 July 2013, n. 15 (22 published rows). L.r.
  Piemonte 13 April 1995, n. 60, went with l.r. 26 September 2016, n. 18, save one comma: its source names
  l.r. 17 December 2018, n. 19, which struck that exception out. Claude (an AI) looked for the act among
  those of the Region and read its clause: 650 readings on 550 laws and regulations, in
  data/region-repealing-acts.json. 488 have the comma that repeals the text, with its words: at every run
  region_findings.py looks for them in that comma, leaves out a reading whose words are not there, and says
  so. 116 have an act whose text the source does not hold or does not print (Trento and the Marche leave
  out what an amending article says), and why says how it is known. 46 have none: the Constitutional Court
  annulled the text (it is gone from the day after the judgment was published, art. 136 of the
  Constitution), an agreement with the staff ended it (Bolzano), several acts changed the article and the source does not say
  which one, or no clause was found. 256 of those with an act give another day than its date: the one in the clause or in a note,
  the one on which the part of the act that holds the clause came into force, or the day of what the repeal
  waits for, which Claude looked for in the sources and on the web. A regulation or a law that it waits for
  counts from the day on which it came into force: the one that its own words or a note give or, without
  them, the fifteenth day after its publication (art. 10 of the preliminary provisions of the Civil Code).
  A resolution counts from its publication where the clause names its entry into force, and from its date
  where the clause names its approval. Where the day itself was not found, one near it stands in, and why
  says so (64 published rows), such as the fifteenth day after the publication of a regulation that could
  not be read and may set another, the date of one whose publication was not found, the last day on which
  the event could happen, or the first day of its year. A reading holds for the texts it names, which were
  looked for among those that published rows cite. Another text of a law that went by parts, or with a note
  that names no act, has no act until someone reads it, and region_findings.py prints it. An earlier repeal
  is not looked for by any tool. In the acts dated between a law and the repeal that its source names,
  Claude searched the articles that speak of a repeal for the number of the law with its date or year, and
  read those that name one of its articles (560 articles that published rows cite) and those where the law
  alone follows the words of the repeal, and compared the notes that stand at single commi of laws that
  went later as a whole. 224 mentions of a law behind other words were not read. An act that abolishes a
  body without repealing the article that set it up is not counted as a repeal of the article, and the
  repeal of one letter of a comma is not counted either: the tool judges articles and commi. The earlier
  act counts for 128 articles and 6 laws as a whole (159 published rows when they were read; those of Bolzano
  are not in these numbers);
- the Provincia autonoma di Trento: "legge provinciale 3 novembre 2009, n. 13" and "l.p." in the
  words, the Council's links (by the act's id, or to an archive page named by its date and number),
  and repeal notes that name a decree of the President ("dall'art. 39 del d.p.p. 1 ottobre 2008, n.
  42-149/Leg"), a law by its name ("dall'art. 36 della legge provinciale sull'energia") or carry the
  slip "abrogato dell'art." for "dall'art."; a law by its short title, in the words and in the notes:
  "l'articolo 56 della legge provinciale di contabilità" is of l.p. 7/1979. 71 laws and decrees have
  one, which the site gives in a note ("questa legge può essere citata usando solo il titolo breve ...")
  or the law gives to itself; a year may follow, and with another year than the law's own the act is
  not known, nor is it by a title that the site no longer gives ("legge provinciale sull'handicap
  2003", l.p. 8/2003); a "legge regionale" that a Province's act names is a
  law of the Region Trentino-Alto Adige, not one of the Province's own; and a comma numbered after
  "4 bis" as "4 bis 1" is not comma 4 bis (its comma is left unread, the article is checked);
- an annex that the act's articles say it repeals ("Sono o restano abrogate le disposizioni
  provinciali indicate nell'allegato A della presente legge", "... incluse nell'allegato A", "non trovano più applicazione ... le
  leggi regionali indicate nell'allegato B"), and a table of the bodies it suppresses ("sono soppressi gli
  organi collegiali elencati nell'allegata tabella B"), not one of what stays: the laws of simplification
  list, row by row, what they repeal, often acts already gone, with each act's title; the rows are the
  list, not citing text. The only annex of an act needs no letter ("Le leggi riportate nell'allegato
  elenco sono espressamente abrogate"). Marche prints all the annexes of a law in one part: there an annex
  has the name its text opens with ("Allegato A Elenco delle disposizioni abrogate dalla presente legge");
- a link's comma gives way to the words: when the linked words, or the few just before them, name
  commas and none is the link's, only the article is checked ("Alla lettera c bis) del comma 2
  dell'articolo 21 octies", linked to comma 2 bis). Words that name no comma leave the link's
  comma standing.

The short name that an act gives to another ("la legge regionale 11 agosto 2014, n. 16, di seguito
denominata legge", "per «Codice» si intende ...") and the spellings without a kind or without dots
("testo unico 31 agosto 1933, n. 1592", "lr 28 aprile 1992, n. 6", "DPReg 20 gennaio 2012, n. 18",
"regolamento 24 aprile 2006, n. 2/R") are read as in state law ([state.md](state.md)): regional
regulations use them more than any other text, since most of them carry out one law. "Regolamento" with
a day and a number is one of the same Region, where it has one of that day.

A law named again ("dell'art. 98 della stessa legge", "della legge regionale medesima", "della l.r. n. 16")
is found by the same rules as in state law. "Legge" can be a law of the State or of the Region, "legge
regionale" only one of a Region. "Legge n. 7/2000" is the law of the Region where the act names that law elsewhere as a
regional one, never names the law of the State with its day, and either the words point back ("della predetta legge n. 52
del 1991") or the law of the State does not have the article and the comma, and the Region's has them or is one of those
of which the index has no list of articles (of_the_region in tools/regions/region_refs.py). About 570 citations have a stray "n." before the day ("legge regionale n. 8
agosto 2000, n. 15"), which is read as the day.

A source may cut one link in pieces that carry the same address ("della" and "l.r. 79/1989", the
name of an act and the full stop after it, a name broken where a line ends), and the Tuscan files
give about one link in sixteen twice. Pieces with the same address that overlap, touch or have only
blank space between them are one link, read once (tools/state/refs.py). Anything else between two
links to one act keeps them two: the items of a list, an act and its other name in brackets. Only
what stands between the pieces is looked at, so two links to one act with blank space alone between
them are read as one: a short name next to the full one, two links on two lines, two links that hold
their own semicolon or bracket. An article that takes its act from one piece of a link, or from
one copy, takes the whole link where the words under it name the same act. Where they do not, what is
left of the link is still read as a reference to the act.

A state act cited by a regional law is judged against Normattiva (docs/state.md), a regional law
against its Region's source.

A clause that redirects references names the old ones on purpose, in the regional wordings too
("i riferimenti ... devono intendersi riferiti a", "si intendono sostituiti da", "si intendono, in
applicazione dell'articolo 67 del d.lgs. 118/2011, riferiti al comma 4"): the references between
its subject and those words are not findings.

## Tiers

- **fault**: as above.
- **own repeal**: the citing law itself repealed what it names. A law that replaces another often
  keeps it alive for a while ("fino all'entrata in vigore del regolamento ... continua ad applicarsi
  la l.r. 52/2012"); the reference is deliberate. When the source's note does not name the repealer,
  a repeal clause of the citing law ("e' abrogata la l.r. 3/1999", in another comma) that names the
  same act counts as its own repeal too (a reference to the citing law itself in such a comma does
  not: a law does not repeal its own articles). Where a note names all the acts that repealed a law
  by parts, a reference in any of them to the law as a whole counts as its own repeal (l.p. Trento
  15/2007, art. 28, on l.p. 12/1987). So does a comma that the note on the repeal names as the
  transitional rule that goes with it, whichever law the comma stands in ("Articoli abrogati
  dall'art. 41 della l.p. 22 aprile 2014, n. 1; per una disposizione transitoria connessa
  all'abrogazione vedi l'art. 56, comma 3 septies ...": of l.p. Trento 16/2010).
- **unconfirmed**: an article or comma the source does not have. A regional source may drop a
  repealed provision instead of keeping a stub, so such a reference counts as a fault only once it
  has been read against the source and confirmed (data/region-reviews.json: each one, with the
  reason; a rejected one stays unconfirmed).
- **status not given** and **original text**: a fault in a law whose source does not say whether
  it is in force, or gives only its original text (see "What is not checked").
- **spent**: a fault in a provision whose time has passed, so nobody applies the dead reference
  any more. Two cases (tools/regions/spent.py). An entry of a budget law: the law's title names a
  budget, an adjustment, a provisional exercise, a statement of accounts or a finance law for
  years gone by, and the comma itself is about that budget (it names a fiscal year, a chapter, an
  appropriation, residuals, the reserve fund) and carries none of the words of a rule that stays
  ("a decorrere da", "annualmente", "ogni anno", "a regime"). Budget laws also carry rules that
  last (Lazio l.r. 29/2003, art. 45, on pharmacists): those stay faults. Or a spending comma of
  any law: it authorises a sum, a contribution or a commitment for fiscal years that are all gone
  by ("è autorizzata, per l'anno 1987, la spesa di lire 200 milioni"); "per il corrente esercizio finanziario" is
  the year of the law ("Sono definanziati per il corrente esercizio finanziario gli interventi ..."). A year inside the title of
  a law the comma cites is not the comma's year. These references are real and their proofs are
  the same; they are reported apart because repairing them would change nothing.
- **expired**: a fault in a sentence that has run its course, by its own words, by the title of its law or
  because the time that it set itself is over. The rules of state law (tools/state/apart.py,
  [state.md](state.md)) find the sentence that holds the reference: a law about one case, a term gone by, a
  class of past cases closed fifty years ago or more, a staff agreement for years gone by, and a rule for named
  years, the last of them over ("Per l'anno 1998 le scadenze di cui agli articoli 3 e 4 della l.r. 20 gennaio
  1997, n. 11 sono prorogate di sessanta giorni", l.r. Marche 12/1998, art. 22, comma 3), where nothing says
  that the rule goes on ("per l'anno 1999 e successivi"). The years of a title in brackets or quotation marks
  are those of the law cited, and do not count. tools/regions/expired.py adds the titles of the laws about one
  municipality ("Distacco della frazione di Seio dal Comune di Cavareno e sua aggregazione al Comune di
  Sarnonico") and about one decree ("Convalidazione del decreto del Presidente della Giunta regionale n. 51 del
  24 febbraio 1976"). In regional law these rules only propose, since a Region often sets a term for something
  that is to last: "entro sei mesi dall'entrata in vigore della presente legge le province istituiscono altresì
  il sottocomitato permanente tripartito per l'agricoltura" asks for a body that works after the term. So Claude
  (an AI) read each of the 1,216 sentences that they propose, and the reading decides: 954 have nothing left to
  do, 165 order something that holds after the term or name a class of cases, and 97 can be read in both ways.
  Only the first are reported apart. For a staff agreement (78 of the 954) the years in the title of the law
  decide, even where the sentence itself sets no end. That is a choice of this project. It follows d.lgs.
  165/2001, art. 69, comma 1, by which the rules of such agreements on the employment relationship ceased to
  have effect with the national contracts for 1998-2001. But that comma excepts some matters (offices, staff
  numbers, selection, responsibility: l. 421/1992, art. 2, comma 1, letter c), and it does not decide for
  Trento, which has 7 of the 78. One more rule, asked last, finds the sentences that set a time to themselves:
  until something comes ("fino all'entrata in vigore del regolamento"), until a day or a year gone by, for the
  meantime ("nelle more", "in attesa che", "in via transitoria") or for the first application of a law. Whether
  that time is over the words do not tell, so the reading looked for what shows it, mostly in the texts held
  here, and its note says it. A sentence is over when what it waited for came, or its day is gone; when it does
  no more than keep an old rule, body or procedure going, and the Region itself did away with that; when the
  matter was ordered anew; or when what it speaks of is past, such as a first appointment or the proceedings
  under way in 2003. Of the 696 sentences that this rule proposes, 526 are over. 56 are not: the time of most
  begins again with every case, like the safeguards of each plan from its adoption to its approval; in some only
  an aside is for a time, while the rule lasts; and in some the words that look like a time give an amount, a
  place or a condition. For 114 nothing was found that shows it, and they stay faults too. Among these are those
  that keep a law going which only the State repealed, those of a law that keep a rule going which only a
  regulation repealed, and those that wait for something that can no longer come, since the article that ordered
  it is repealed, though what they order until then can still be applied. So l.r. Sardegna 26/1985, art. 4, has
  its own rules for the forest corps "In attesa che si provveda alla nuova disciplina prevista dall'articolo 10
  della legge regionale 25 giugno 1984, n. 33": that article is gone, and l.r. 31/1998, art. 52, still sends to
  those rules. One article has both: "Fino all'entrata in vigore del regolamento di cui all'art. 2 si applica per
  quanto non in contrasto con la presente legge il regolamento regionale 8 giugno 1981, n.1" (l.r. Umbria
  28/2001, art. 49, comma 1) is over, since the regulation came (r.r. 7/2002), while the list that comma 4 waits
  for ("Fino all'approvazione dell'elenco di cui all'art. 33, comma 3") was not found. The readings are in
  data/region-expired-reviews.json, each with its sentence and, where the reference stays a fault, the reason. A
  reading holds for its place in the act and for the words it was made on: a new sentence stays a fault until
  someone reads it, and region_findings.py prints it.
- **named on purpose**: a fault in a sentence whose words show that their author knew that the law named was no
  longer law, or say what becomes of it, so that there is nothing to correct. Two rules propose a sentence
  (tools/regions/purpose.py): the text that it names was already repealed on the date of the citing law, or its
  words speak of a repeal, of a law that goes on applying, or of how a text is to be read. They only propose,
  since a law can also name a dead one as if it were alive: l.r. Campania 7/2006, art. 3, comma 1, lets
  beekeepers found organisations "riconosciute ai sensi del decreto legislativo 18 maggio 2001, n. 228, articolo
  27", ten months after that article was repealed. So Claude (an AI) read each of the 922 sentences that they
  propose, law by law, and the reading decides. Of the 985 laws in them, 311 are named for what was done under
  them, 35 as gone, 22 to keep them in force and 63 to explain them; 554 are named as if they were law, or can
  be read so, and those references stay faults. What was done under a law is a grant, a building, a contract, an
  enrolment, a declaration, an infringement, a term that it gave, a body set up under it ("per le opere
  realizzate ai sensi della l.r. 3/2002 e della l.r. 25/1987"). A register, a fund, a limit or a definition of
  the old law that the rule goes on using is a fault. So is a standing rule for those who hold a title of the
  old law, as if one could still be had: l.r. Marche 18/2022, art. 4, comma 2 bis, exempts from the test for
  picking mushrooms whoever has the card "rilasciato a norma dell'articolo 3 della l.r. 6 ottobre 1987, n. 34",
  a law repealed in 2003, while that card is given under l.r. 5/2013, art. 12, today. A law is named as gone in
  "alle soppresse autorità d'ambito territoriale ottimale di cui agli articoli 148 e 201", kept in "continuano
  ad applicarsi le norme dei regolamenti regionali", explained in "deve intendersi nel senso che". The first and
  the third count only where the law was gone on the date of the citing one, since before that day the same
  words name a law in force. So "Nelle more dell'entrata in vigore del regolamento regionale di cui al comma 3
  continua ad applicarsi il regolamento regionale 2 agosto 2017, n. 6" (l.r. Umbria 15/2023, art. 48, comma 4)
  does not name the old regulation on purpose. It is in the expired tier, since the new regulation came and
  repealed the old one. The readings are in data/region-purpose-reviews.json, each with its sentence and, where
  the words alone do not tell, a note. In 26 of the sentences the reading met a reference that the tools had
  misread (a law in the title of another act, an item of a list of repealed laws): the note says so, and the
  reference stays a fault until the tools read it rightly. A reading holds for its place in the act, for its
  words and for its law, and region_findings.py prints what nobody has read.
- **repeal in doubt**: the source marks the law named as repealed, or says so in a note, but that note,
  or the act that repeals, leaves a part standing, starts the repeal with an event that nothing dates,
  or keeps the law for some cases ("ad esclusione del Titolo VIII"; "a decorrere dalla data di
  costituzione del comitato"; "con effetto dalla conclusione della procedura di liquidazione"). The
  readings are in data/region-repeal-reviews.json, each with the words and the reason (54 repeals in
  part, 40 from an event, 53 articles, 4 laws kept for certain acts). Reported apart are a reference to
  the part left standing, to the law as a whole (also where the words beside it can only mean a part
  that is gone), and to a law whose repeal waits for the event; a reference to an article that the
  repeal does not keep stays a fault. An article that goes on applying to a group of people with no
  last day ("per i consiglieri in carica fino alla IX legislatura continua ad applicarsi quanto
  disposto dall'articolo 2") is in doubt too, and so is one that the Constitutional Court struck down only
  in part while the source puts all of it in brackets (l.r. Puglia 26/2006, art. 6), or of which it annulled
  the words that a later law had written, so that the older ones come back (l.p. Bolzano 8/2000, arts 5 and 7, and
  4/2006, art. 24, with judgments 315/2009 and 13/2012). Four laws are kept for some of the acts that cite them, and only the references in those are reported apart: l.r. Lazio 46/1977 on parks,
  whose provisions "espressamente richiamate" in the laws that set up each park l.r. 29/1997, art. 39, comma 8,
  keeps; l.r. Marche 34/1992, which l.r. 19/2023, art. 33, comma 29, keeps for l.r. 25/2017; l.r. Liguria 12/1994,
  whose art. 12 l.r. 33/2016, art. 8, comma 1, keeps for the mergers of communes begun by 31 December 2016, and so
  for l.r. 21/2017; and l.r. Piemonte 51/1997, of which l.r. 23/2008, art. 39, comma 2, saves the effects in the
  regional laws that send back to it, not in a regulation. A day that a note or a clause gives ("a decorrere dal
  1° ottobre 2002") is not in doubt: that repeal happened. Nor is a repeal whose event was found (the regulation
  was published, the director was appointed). A rule that keeps the old law, or some of its articles, only for a while
  ("continuano ad applicarsi fino a") leaves a doubt on what it names when it was read and its end was not
  found, or has not come: eight articles of l.r. Calabria 17/2000 go on until a regulation, article 65 of l.r.
  Sardegna 11/1983 until a reform of the accounts, five planning laws of Liguria and eight articles of l.r.
  Marche 34/1992 until the municipalities have their new plans. It leaves none when its end was found, or
  when it is for the cases already begun under the old law. Such rules were not looked for on their own:
  where nobody read one, the law is counted as repealed. A spent or expired provision that names a law whose
  repeal is in doubt is reported here. A reference to a state provision follows the notes read for state law
  (data/state-repeal-reviews.json, [state.md](state.md)): three regional references name article 6 of
  d.P.R. 601/1973, whose repeal applies from the first tax period of a relief scheme the note does not
  date.
- **probable**, **lapsed**, **cured**: as for state law. A regional redirect clause cures the
  references that stand where it says, and no others: in the law itself ("i rinvii alla l.r.
  20/2001 contenuti nella presente legge si intendono riferiti ..."), in the acts that it names
  ("Nella legge regionale 5/2009 ogni riferimento ..."; "contenuti nella legge regionale n. 12/2011
  e nel decreto del Presidente della Regione 31 gennaio 2012, n. 13", Sicilia l.r. 8/2016), or in
  the laws of its own Region, when it speaks of the laws ("contenuti nelle leggi e negli atti
  amministrativi della Regione") or names no place. The place follows the word that agrees with the
  references, or the references themselves ("I rinvii interni del decreto del Presidente della Giunta
  provinciale n. 12-10/Leg. del 1994 ...", Trento l.p. 7/2011), or comes before them ("Al comma 3
  dell'art. 70 della legge regionale 11 settembre 1991, n. 48, il riferimento ...", Friuli-Venezia
  Giulia l.r. 64/1991): in "i richiami alle disposizioni contenute nella legge ..." the word agrees
  with what the references name, and no place is told. A clause cures no regional reference when it
  speaks of those of state acts ("i rinvii effettuati dal d.p.r. 235/2001 alla legge 287/1991"; "I
  richiami contenuti nelle predette norme statali", Trento l.p. 5/1995) or only of "atti
  amministrativi" (Trento l.p. 7/1997), when the only act that it names is the place ("ogni
  riferimento al catasto delle cave contenuto nella l.r. 71/1997"), when the place is an act that the
  words do not tell or that is not in the index, and when it redirects no reference ("L'articolo 8,
  comma 47, della legge regionale n. 48 del 2018, deve intendersi riferito al progetto ...",
  Sardegna l.r. 20/2019).
  A state clause (the redirects tools/state/refs.py found) cures a regional reference when its
  words cover the laws in general: "Ogni richiamo in disposizioni legislative, regolamentari o
  amministrative vigenti al decreto legislativo 18 aprile 2016, n. 50 ... si intende riferito alle
  corrispondenti disposizioni del codice" (d.lgs. 36/2023, art. 226), "Quando leggi, regolamenti
  ... fanno riferimento a norme del d.lgs n.29 del 1993", "ovunque presenti", or a clause that
  names no place ("i riferimenti alla legge 18 maggio 1989, n. 183, devono intendersi riferiti
  ..."). It cures none when it names the act whose references it redirects ("Il rinvio operato
  dal primo comma ... dell'articolo 9 della legge 2 aprile 1968, n. 475, alle modalita' di gestione
  di cui alla legge 8 giugno 1990, n. 142", d.lgs. 201/2022, art. 34; "All'articolo 5 del decreto
  ..., i richiami agli articoli 9 e 10 del decreto legislativo ..."), when it covers one Province
  only ("nell'ambito della provincia autonoma di Bolzano"), or when it redirects no reference
  ("L'articolo 4 del decreto-legge ... si intende riferito anche ai beni immobili ..."). The clause
  read is the one of the record's window that names the act. A clause that covers less than the
  whole act cures only the references to that part: to one body or thing the act set up ("I
  riferimenti ... alla Commissione Centrale per le Cooperative ..., di cui al decreto legislativo
  del Capo provvisorio dello Stato ... n. 1577", d.P.R. 78/2007, art. 4: none of its articles),
  to the provisions an amendment replaced ("norme modificate o sostituite del Titolo III, Capo II
  ...", d.lgs. 182/2021, art. 3: not a repealed one), to the articles it lists ("i richiami agli
  articoli ((...)) 4 e 5-bis del decreto legislativo 8 agosto 1994, n. 490", d.lgs. 159/2011,
  art. 116) or to one comma ("al comma 7 dell'articolo 113 del decreto legislativo 18 agosto
  2000, n. 267", d.P.R. 168/2010, art. 12). The scope is a set of citing laws, so a law that
  cites that comma and another of the same article has both cured.
  These rules hold for a state clause nobody has read. A state clause that has been read
  (data/state-cures.json, docs/state.md) is judged by its reading, for regional references as for
  state ones: a reading that covers the laws in general covers a regional law, one that names the
  citing acts or the articles it covers holds only for those. The clauses of a repealing act for
  "the provisions this act repeals", which name no act, hold for every reference to a text that
  act repealed: "quando leggi, regolamenti, decreti, od altre norme o provvedimenti, fanno
  riferimento a disposizioni espressamente abrogate dal presente decreto, il riferimento si
  intende effettuato alle corrispondenti disposizioni" (d.lgs. 267/2000, art. 275) cures a regional
  law's reference to the l. 142/1990 that the testo unico repealed.
  A regional law that repeals many others often says the same of its own repeals: "I
  riferimenti alle disposizioni abrogate dal comma 1 si intendono fatti alle corrispondenti
  disposizioni del presente testo unico" (Umbria l.r. 11/2015, art. 410). Such a clause names no
  act, so the search for redirect clauses does not find it. Each one was looked for in the laws
  that repealed the targets of the faults and read (data/region-cures.json: 17 general clauses
  and 37 clauses for one act, with the words and the reason; the reading of a state clause met on
  the way, d.lgs. 190/2024, art. 15, on permits for renewable energy, is with the state ones in
  data/state-cures.json). It cures a reference to a text that
  law repealed, in a citing law older than the clause, when its words cover it: one that speaks
  of what one comma repealed holds only for the texts the source's note says that comma repealed
  (Trentino-Alto Adige l.r. 2/2018, art. 338, for art. 337, comma 1). A clause in a law that has
  since been repealed itself cures nothing (Lazio l.r. 25/2001, art. 64: its 291 references stay
  faults or spent), and a clause for one earlier repealing law covers only what that law
  repealed (Umbria l.r. 12/2015, art. 168). Twenty of the clauses for one act are among those that
  the search finds: they were read because the rules above do not tell which references their words
  mean. "I rinvii ... ai registri costituiti con la l.r. 9/2004 e con la l.r. 15/2012" (Marche
  l.r. 23/2025, art. 25) are those to the registers, so the six references to something else in
  the two laws were read by themselves, and they stay faults. Nine of the twenty send away no
  regional reference to the act that they name: "ogni riferimento alle Province ... relativamente
  all'esercizio delle funzioni di cui all'art. 3" (Basilicata l.r. 49/2015, art. 5) is not one to
  article 3. Seven of the twenty are of Bolzano. "Tutti i riferimenti alla legge provinciale 11 agosto
  1997, n. 13, ... contenute nella presente legge" (l.p. 12/2019, art. 73) sends away those that stand
  in the commerce code alone: no clause sends the other laws from the old planning law to the new one.
  A clause on one matter of an old law ("disposizioni in materia di espropriazioni", l.p. 10/1991,
  art. 31; "in materia di case di riposo e centri di degenza", l.p. 10/2016, art. 20) covers the
  articles on that matter, and not the rest of the law. One clause more, Lazio l.r. 6/2016, art. 13,
  is found for article 3 of l.r. 44/1992 alone; its reading covers the laws that name the committee
  of that article without the article. A clause can send the references to the same law, as it is after the change: Calabria l.r. 29/2017 repeals
  seven articles of l.r. 19/2001 and puts the matter of five of them into other articles, and its
  article 36 covers the references to those five. A reading can end in a doubt, and then the reference
  is not a published fault either: articles 123 to 138 of l.p. Trento 1/2008 stay in force and cite
  articles of the same law that are repealed, and the new law leaves it to a decision of the Giunta to
  say what corresponds to them (l.p. 15/2015, art. 69); l.p. 10/2019, art. 18, sends the references to
  l.p. 10/2001 on agritourism to its own provisions, and none of them is the permit of the old
  article 4. A clause for one act holds for the laws made after
  it too, unless its reading says otherwise (Toscana l.r. 69/2011 is one day younger than the clause
  of l.r. 68/2011, art. 116).

## Text checks

The text checks of docs/state.md (impossible dates, deadlines already passed when the law was
made, repeated words and groups of words), on the text in force of every live regional law
(tools/regions/region_texts.py), with these additions found in reading the samples:

- a date that says when something was done is not a deadline: "debiti sorti entro il", "mutui
  contratti entro il", "spese che devono essere state effettuate entro il", and a window, "opere
  realizzate dopo il 1 settembre 1967 ed entro il 29 gennaio 1977";
- a repeated word is not a slip in a subspecies or species name ("Tarentola mauritanica
  mauritanica", "della specie coturnix coturnix"), in a
  table the source ran into one line with single spaces (another repeated pair nearby, a cell on
  its own, a heading among amounts or among many numbers), in a scanned table read with errors
  (capitals inside words, stray signs, letters alone), or in "mano mano che";
- nor in a table that the source sets out row by row, its cells run together: a word (not a
  function word) repeated within 40 characters of a row's start or 15 of its end, in a text of
  nine lines or more ("SERVIZI IGIENICI / rivestimento rivestimento del pavimento ...",
  "appuntato forestale forestale Millerighe");
- a soft hyphen that a source left inside a word ("persone fisi-che che i dati") is taken out
  before the words are read.

A law whose status the source does not give (Veneto and Abruzzo, known from their bulletins) is
not checked for these: it may have been repealed. A live law known only in its original text is, unless the text
comes from the Gazzetta Ufficiale (Lombardia), which prints it for information and adds slips of its own: the
budget item 7.2.0.3.6 is there "7 febbraio 0 marzo 6".

## Results

<!-- numbers -->
| Region | Laws | In force | Repealed in full | Status not given | Texts checked | Faults | Citing provisions | Text faults |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| Abruzzo | 2,204 | 0 | 66 | 2,138 | 0 | 0 | 0 | 0 |
| Basilicata | 2,357 | 1,890 | 467 | 0 | 352 | 585 | 438 | 23 |
| Calabria | 2,237 | 1,280 | 665 | 292 | 1,277 | 752 | 603 | 13 |
| Campania | 2,026 | 1,220 | 806 | 0 | 1,195 | 1,023 | 769 | 24 |
| Emilia-Romagna | 1,969 | 886 | 1,083 | 0 | 696 | 904 | 734 | 11 |
| Friuli-Venezia Giulia | 3,916 | 0 | 511 | 3,405 | 0 | 0 | 0 | 0 |
| Lazio | 2,841 | 1,509 | 1,023 | 309 | 1,500 | 1,784 | 1,315 | 20 |
| Liguria | 2,207 | 1,221 | 974 | 12 | 1,145 | 990 | 767 | 7 |
| Lombardia | 2,762 | 2,441 | 237 | 84 | 0 | 0 | 0 | 0 |
| Marche | 2,326 | 1,325 | 1,001 | 0 | 1,325 | 1,117 | 907 | 11 |
| Molise | 852 | 0 | 41 | 811 | 0 | 0 | 0 | 0 |
| Piemonte | 2,982 | 1,281 | 1,700 | 1 | 1,281 | 1,375 | 994 | 24 |
| Provincia di Bolzano | 3,613 | 1,966 | 737 | 910 | 1,462 | 1,292 | 1,031 | 7 |
| Provincia di Trento | 2,731 | 1,415 | 1,316 | 0 | 752 | 1,610 | 1,125 | 15 |
| Puglia | 2,729 | 2,018 | 711 | 0 | 2,014 | 1,689 | 1,245 | 51 |
| Sardegna | 2,629 | 2,028 | 579 | 22 | 1,991 | 2,099 | 1,501 | 19 |
| Sicilia | 3,141 | 0 | 49 | 3,092 | 0 | 0 | 0 | 0 |
| Toscana | 3,838 | 1,549 | 2,282 | 7 | 1,314 | 930 | 731 | 46 |
| Trentino-Alto Adige | 1,231 | 797 | 66 | 368 | 769 | 181 | 154 | 3 |
| Umbria | 2,289 | 1,156 | 1,133 | 0 | 1,156 | 1,116 | 792 | 15 |
| Valle d'Aosta | 1,662 | 0 | 534 | 1,128 | 0 | 0 | 0 | 0 |
| Veneto | 1,661 | 0 | 162 | 1,499 | 0 | 0 | 0 | 0 |
| **all** | **54,203** | **23,982** | **16,143** | **14,078** | **18,229** | **17,447** | **13,106** | **289** |

Texts checked: laws in force whose source gives their article text. A law whose status the source does not give (an original text from a bulletin) is checked too, but its faults are reported apart ("status not given"), and a reference to one of its articles is not judged. 37,262 of the 54,203 acts indexed come with article text.

| Region | Laws held | With text | First year | Last year | Years in between with no law | Years of laws without text | Numbers missing |
|---|--:|--:|--:|--:|---|---|--:|
| Abruzzo | 2,167 | 2,062 | 1987 | 2026 | 2000-2003, 2017-2019 |  | 164 |
| Basilicata | 2,352 | 2,174 | 1971 | 2026 |  |  | 2 |
| Calabria | 1,945 | 1,940 | 1971 | 2026 |  |  | 0 |
| Campania | 1,857 | 1,038 | 1971 | 2026 |  |  | 5 |
| Emilia-Romagna | 1,969 | 696 | 1971 | 2026 |  | 1972-1973 | 72 |
| Friuli-Venezia Giulia | 1,211 | 1,089 | 1987 | 2026 |  |  | 53 |
| Lazio | 2,532 | 1,979 | 1971 | 2026 |  |  | 4 |
| Liguria | 2,050 | 1,131 | 1971 | 2026 |  |  | 218 |
| Lombardia | 2,563 | 855 | 1971 | 2026 |  | 1971-1986, 2011-2023 | 13 |
| Marche | 2,144 | 1,124 | 1971 | 2026 |  |  | 0 |
| Molise | 799 | 679 | 1987 | 2013 |  |  | 51 |
| Piemonte | 2,522 | 986 | 1971 | 2026 |  |  | 0 |
| Provincia di Bolzano | 1,707 | 720 | 1951 | 2026 |  | 1951-1954, 1956-1957, 1960-1962, 1964-1965, 1968-1969 | 3 |
| Provincia di Trento | 1,542 | 459 | 1951 | 2026 | 1953 | 1951-1952, 1954-1957, 1959, 1963-1969 | 0 |
| Puglia | 2,167 | 2,165 | 1972 | 2026 |  |  | 0 |
| Sardegna | 2,607 | 2,564 | 1949 | 2026 |  |  | 18 |
| Sicilia | 2,995 | 2,986 | 1947 | 2026 |  |  | 162 |
| Toscana | 3,838 | 1,295 | 1971 | 2026 |  | 1974, 1978 | 378 |
| Trentino-Alto Adige | 1,231 | 742 | 1949 | 2026 |  |  | 27 |
| Umbria | 1,998 | 1,206 | 1971 | 2026 |  |  | 47 |
| Valle d'Aosta | 1,580 | 1,450 | 1987 | 2025 |  |  | 157 |
| Veneto | 1,569 | 1,471 | 1987 | 2026 |  |  | 60 |

What each source holds, counted on its laws (regulations and decrees are numbered apart): the first and the last year with a law, the years in between with none, those whose laws are all without text, and the numbers missing below the highest one of each year that is there. A law that is not held is not read, and a reference to it is not judged.

| Fault | Target | Born broken | Broken later | Timing unknown | Total | Dead provisions |
|---|---|--:|--:|--:|--:|--:|
| cites an act repealed in full | regional law | 0 | 7,398 | 507 | 7,905 | 4,457 |
| cites an act repealed in full | state act | 6 | 3,559 | 780 | 4,345 | 1,651 |
| cites a repealed article | regional law | 0 | 2,372 | 223 | 2,595 | 1,679 |
| cites a repealed article | state act | 1 | 1,365 | 289 | 1,655 | 681 |
| cites an article the act never had | regional law | 0 | 0 | 34 | 34 | 30 |
| cites an article the act never had | state act | 0 | 0 | 11 | 11 | 11 |
| cites a repealed comma | regional law | 0 | 274 | 36 | 310 | 215 |
| cites a repealed comma | state act | 0 | 276 | 74 | 350 | 172 |
| cites a comma the article does not have | regional law | 0 | 0 | 175 | 175 | 160 |
| cites a comma the article does not have | state act | 0 | 0 | 67 | 67 | 55 |

Judged references: 460,533 (329,804 to an article or comma that is there, 82,221 to a live act as a whole).

137 of the faults cite a text that Normattiva still serves as in force, though the day a clause put its repeal off to has come: the clause and the day are in data/state-put-off-repeals.json, read by Claude (AI). 40 more cite an act that Normattiva lists as repealed and still serves as in force: the clause that ended it is in the same file.

Reported apart, not in the headline:

| Tier | Result | References | Citing provisions |
|---|---|--:|--:|
| own repeal: the citing law itself repealed what it names (a deliberate transitional or saving rule) | cites an act repealed in full | 2,022 | 1,637 |
| own repeal: the citing law itself repealed what it names (a deliberate transitional or saving rule) | cites a repealed article | 386 | 283 |
| own repeal: the citing law itself repealed what it names (a deliberate transitional or saving rule) | cites a repealed comma | 91 | 60 |
| status not given: the citing law's source (a bulletin's original text) does not say whether it is still in force | cites an act repealed in full | 5,980 | 4,655 |
| status not given: the citing law's source (a bulletin's original text) does not say whether it is still in force | cites a repealed article | 3,270 | 2,798 |
| status not given: the citing law's source (a bulletin's original text) does not say whether it is still in force | cites an article the act never had | 12 | 12 |
| status not given: the citing law's source (a bulletin's original text) does not say whether it is still in force | cites a repealed comma | 685 | 564 |
| status not given: the citing law's source (a bulletin's original text) does not say whether it is still in force | cites a comma the article does not have | 40 | 36 |
| original text: the citing law is in force, but its source gives only its original text, which a later law may have changed | cites an act repealed in full | 1,371 | 909 |
| original text: the citing law is in force, but its source gives only its original text, which a later law may have changed | cites a repealed article | 331 | 266 |
| original text: the citing law is in force, but its source gives only its original text, which a later law may have changed | cites an article the act never had | 3 | 3 |
| original text: the citing law is in force, but its source gives only its original text, which a later law may have changed | cites a repealed comma | 35 | 25 |
| original text: the citing law is in force, but its source gives only its original text, which a later law may have changed | cites a comma the article does not have | 8 | 6 |
| cured: a clause of the law redirects the reference | cites an act repealed in full | 4,492 | 3,628 |
| cured: a clause of the law redirects the reference | cites a repealed article | 1,007 | 806 |
| cured: a clause of the law redirects the reference | cites a repealed comma | 136 | 106 |
| cured: a clause of the law redirects the reference | cites a comma the article does not have | 6 | 6 |
| spent: the citing provision is a figure of a budget law for a year gone by, or a spending rule for named years gone by | cites an act repealed in full | 6,589 | 4,412 |
| spent: the citing provision is a figure of a budget law for a year gone by, or a spending rule for named years gone by | cites a repealed article | 892 | 808 |
| spent: the citing provision is a figure of a budget law for a year gone by, or a spending rule for named years gone by | cites an article the act never had | 17 | 16 |
| spent: the citing provision is a figure of a budget law for a year gone by, or a spending rule for named years gone by | cites a repealed comma | 102 | 74 |
| spent: the citing provision is a figure of a budget law for a year gone by, or a spending rule for named years gone by | cites a comma the article does not have | 32 | 30 |
| expired: the sentence that holds the reference has run its course, as a reading of it says: an act about one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement or a rule for years gone by, a rule for a time that is over (data/region-expired-reviews.json) | cites an act repealed in full | 1,183 | 964 |
| expired: the sentence that holds the reference has run its course, as a reading of it says: an act about one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement or a rule for years gone by, a rule for a time that is over (data/region-expired-reviews.json) | cites a repealed article | 522 | 442 |
| expired: the sentence that holds the reference has run its course, as a reading of it says: an act about one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement or a rule for years gone by, a rule for a time that is over (data/region-expired-reviews.json) | cites an article the act never had | 2 | 2 |
| expired: the sentence that holds the reference has run its course, as a reading of it says: an act about one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement or a rule for years gone by, a rule for a time that is over (data/region-expired-reviews.json) | cites a repealed comma | 57 | 47 |
| expired: the sentence that holds the reference has run its course, as a reading of it says: an act about one case, a term gone by, a class of past cases closed fifty years ago or more, a staff agreement or a rule for years gone by, a rule for a time that is over (data/region-expired-reviews.json) | cites a comma the article does not have | 9 | 9 |
| named on purpose: the sentence names the old law knowingly, as a reading of it says: for what was done under it, because it is gone, to keep it in force or to say how it is to be read (data/region-purpose-reviews.json) | cites an act repealed in full | 377 | 307 |
| named on purpose: the sentence names the old law knowingly, as a reading of it says: for what was done under it, because it is gone, to keep it in force or to say how it is to be read (data/region-purpose-reviews.json) | cites a repealed article | 86 | 70 |
| named on purpose: the sentence names the old law knowingly, as a reading of it says: for what was done under it, because it is gone, to keep it in force or to say how it is to be read (data/region-purpose-reviews.json) | cites a repealed comma | 7 | 7 |
| repeal in doubt: the source's note, or the act that repeals, shows the cited law repealed only in part, on a condition, or not for the citing law (data/region-repeal-reviews.json; for a state provision, data/state-repeal-reviews.json) | cites an act repealed in full | 614 | 518 |
| repeal in doubt: the source's note, or the act that repeals, shows the cited law repealed only in part, on a condition, or not for the citing law (data/region-repeal-reviews.json; for a state provision, data/state-repeal-reviews.json) | cites a repealed article | 90 | 77 |
| repeal in doubt: the source's note, or the act that repeals, shows the cited law repealed only in part, on a condition, or not for the citing law (data/region-repeal-reviews.json; for a state provision, data/state-repeal-reviews.json) | cites a repealed comma | 6 | 6 |
| lapsed: a decree-law that lapsed unconverted | cites a decree-law that lapsed unconverted | 108 | 99 |
| probable: Normattiva lists the state act as repealed but serves it as in force | cites an act Normattiva lists as repealed but still serves as in force | 295 | 253 |
| unconfirmed: the article or comma is absent, but a reading did not confirm the reference is wrong (data/region-reviews.json) | cites an article the act never had | 51 | 40 |
| unconfirmed: the article or comma is absent, but a reading did not confirm the reference is wrong (data/region-reviews.json) | cites a comma the article does not have | 147 | 127 |

| Text fault | Occurrences | Laws |
|---|--:|--:|
| impossible date | 20 | 19 |
| deadline already passed on the day the words were published | 23 | 20 |
| word written twice | 96 | 88 |
| group of words written twice | 150 | 134 |

| Sample | Population (distinct references / groups) | Read | Confirmed | Wilson 95% lower bound |
|---|--:|--:|--:|--:|
| cured:act-repealed | 4,380 / 1,265 | 20 | 18 | 0.699 |
| cured:article-repealed | 978 / 307 | 20 | 19 | 0.764 |
| expired:act-repealed | 1,167 / 842 | 40 | 40 | 0.912 |
| expired:article-repealed | 514 / 355 | 40 | 40 | 0.912 |
| expired:comma-repealed | 56 / 54 | 40 | 40 | 0.912 |
| fault:act-repealed | 11,889 / 6,108 | 40 | 38 | 0.835 |
| fault:article-repealed | 4,096 / 2,360 | 40 | 40 | 0.912 |
| fault:comma-repealed | 631 / 387 | 40 | 40 | 0.912 |
| lapsed:act-lapsed | 104 / 75 | 30 | 23 | 0.591 |
| named on purpose:act-repealed | 366 / 265 | 40 | 40 | 0.912 |
| named on purpose:article-repealed | 86 / 71 | 40 | 40 | 0.912 |
| named on purpose:comma-repealed | 7 / 6 | 6 | 6 | 0.610 |
| own repeal:act-repealed | 1,966 / 1,652 | 20 | 20 | 0.839 |
| own repeal:article-repealed | 380 / 335 | 20 | 20 | 0.839 |
| probable:act-repeal-listed | 292 / 60 | 20 | 20 | 0.839 |
| repeal in doubt:act-repealed | 597 / 181 | 20 | 20 | 0.839 |
| repeal in doubt:article-repealed | 88 / 60 | 20 | 20 | 0.839 |
| repeal in doubt:comma-repealed | 6 / 2 | 2 | 2 | 0.342 |
| spent:act-repealed | 6,384 / 1,796 | 40 | 38 | 0.835 |
| spent:article-repealed | 889 / 252 | 40 | 38 | 0.835 |
| spent:comma-repealed | 101 / 65 | 20 | 19 | 0.764 |
| text:date | 20 / 19 | 19 | 17 | 0.686 |
| text:deadline | 23 / 22 | 22 | 19 | 0.667 |
| text:repeat | 95 / 93 | 60 | 58 | 0.886 |
| text:repeat-group | 144 / 138 | 138 | 138 | 0.973 |
<!-- /numbers -->

Every row of [`results/regions/findings.csv`](../results/regions/findings.csv) carries the `key` of
its reference, built as for state law ([state.md](state.md), "The key"):
`CITING[~annP][~artA][~comC]->TARGET[[~annQ]~artD[~comE]][#N]`, and the `target_part` column says in
which text of the cited act the tools found the cited article. It is empty where they placed it in
none: mostly a regional act repealed as a whole whose source gives no text. The `id` is the row's number in one run
and moves when the findings are generated again: quote a row by its key.

## Samples

The faults of each category were sampled and read in full, as for state law: groups by the dead
provision cited, the seeded SHA-256 ranks of tools/state/verdicts.py, one row per group
(tools/regions/region_verdicts.py; results/regions/verdicts.json, with the Wilson 95% lower bound
of the confirmed share). A false positive found in the first reading was fixed in the reading
rules above before the counts were taken, and the sample drawn again. The independent re-check
read the rows its fixes brought into the samples and recorded them as found: a row not confirmed
is in the file with its reason, and the table shows it. A missing article or comma has no sample:
it counts as a fault only once it has been read and confirmed (data/region-reviews.json), so a
sample of that tier would confirm itself.

In five of the tiers reported apart, confirmed has a meaning of its own: cured, spent, expired, named on
purpose and repeal in doubt. A cured row is confirmed when the words of its saving clause cover the reference. A
spent row is confirmed when the citing provision is an entry of a budget law or a spending authorisation
for years gone by and holds no rule that lasts. An expired row, whose sentence was read before it
entered the tier, is read again in its whole clause, and confirmed when the sentence has nothing left to
do. So is a row of a law named on purpose, confirmed when the words do speak of what was done under the law, keep
it in force, say that it is gone or say how it is to be read. A repeal-in-doubt row is confirmed when the source's note does leave the repeal of the provision
cited open; that says the note is read rightly, not that the provision is in force. The rows that failed
are in the file with their reason (a rule of organisation inside a 1982 budget law, a provision that
lasts until a collective agreement is signed, two commi the source ran together).

## Proofs

Every finding has a kernel proof in the RegionGen library, generated by
tools/regions/region_gen_lean.py with the state generator (the same Lean checks: `dangling`,
`toRepealed`, `missingComma`, `toRepealedComma`, `toRepealedAct`, and the text checks). Every
judged reference is in the proofs, the fine ones with id 0, so each theorem also proves that no
other judged reference fails. `lake build RegionGen`, then `lake env lean AuditRegions.lean`:
every theorem depends on no axiom or on `propext` only (results/regions/axioms.txt).

## Reproduce

```
python3 -I tools/regions/toscana.py fetch && python3 -I tools/regions/toscana.py parse
python3 -I tools/regions/emilia_romagna.py fetch && python3 -I tools/regions/emilia_romagna.py parse
python3 -I tools/regions/region_index.py
python3 -I tools/regions/own_repeals.py
python3 -I tools/regions/region_refs.py
python3 -I tools/regions/region_findings.py
python3 -I tools/regions/region_texts.py
python3 -I tools/regions/region_gen_lean.py
python3 -I tools/regions/sources.py
lake build RegionGen && lake env lean AuditRegions.lean > results/regions/axioms.txt
python3 -I tools/regions/region_report.py --write
```

The state pipeline must have run first (data/model/state/index.pkl): a regional law cites state
acts.
