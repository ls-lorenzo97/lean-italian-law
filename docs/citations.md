# Who cites whom

`results/citations/` has every reference the tools read in the law in force and could judge, not only the ones that fail: one row for each citing comma, cited provision and outcome. It answers the question a legislator has before touching a rule: which provisions point to it, and would point to nothing if it went.

```sh
python3 -I tools/who_cites.py "legge 23 agosto 1988, n. 400" 17     # article 17
python3 -I tools/who_cites.py "d.lgs. 165/2001" 1 2                  # article 1, comma 2
python3 -I tools/who_cites.py "codice civile" 2043 --csv > rows.csv
```

The command needs Python and the repository, nothing else. An act is given by its name, by the name of a code or by its URN.

| | references | in force | already dead | named as it was | not judged |
|---|---|---|---|---|---|
| state law | 628,536 | 520,900 | 47,156 | 60,100 | 380 |
| regional law | 672,217 | 395,680 | 48,508 | 52,330 | 175,699 |

"Named as it was": the words name a dead text on purpose ("nel testo previgente", the act that repeals it). "Not judged": the source does not say what became of the act, or does not serve the cited text. The rows already dead are the ones `results/state/findings.csv` and `results/regions/findings.csv` report with their words and tiers.

What the words around the references in force are:

| | rule | amendment | quoted | recital | note | title | past | unsure |
|---|---|---|---|---|---|---|---|---|
| state law | 301,519 | 96,321 | 37,292 | 13,452 | 5,841 | 0 | 4,672 | 61,803 |
| regional law | 242,176 | 67,623 | 36,525 | 288 | 6,624 | 11,086 | 3,164 | 28,194 |

*Rule*: an ordinary provision, which a repeal without a redirect clause would leave pointing to nothing. *Quoted*: words between quotation marks, most of them written into another act, where they are counted again. *Recital*: "Visto l'articolo ...". *Amendment*: a comma that amends or repeals, or sends the references of one act to another; one such formula makes the whole comma an amendment. *Note*: a note, of the source or of the law, or a mention between brackets. *Title*: in the title of another act, told apart in regional law only. *Past*: a saving clause, the date of an act, words on what was in force. *Unsure*: a bare article number read as the act's own, where another act may be meant: one is named beside it, or the comma amends an act named elsewhere.

## The files

| file | rows |
|---|---|
| [`state.csv`](../results/citations/state.csv): state law, references to another act | 410,779 |
| [`state-own.csv`](../results/citations/state-own.csv): state law, references of an act to its own articles | 184,525 |
| [`regions.csv`](../results/citations/regions.csv): regional law, references to another act | 467,432 |
| [`regions-own.csv`](../results/citations/regions-own.csv): regional law, references of an act to its own articles | 176,692 |

Columns: `citing`, `article`, `comma` (where the reference stands), `cited`, `cited_article`, `cited_comma` (what it names; no article where the words name the whole act), `result` (as in [state.md](state.md)), `where` (above), `citing_act` (whether the act that cites is known to be in force, below), `times` (how many times the comma does so). `~ann1` after an act is the first text annexed to it. Articles and commi are written as in the key of a finding, so a row and a finding can be put side by side.

## The acts state law cites most

| act | citing acts | references |
|---|---|---|
| `regio.decreto:1933-08-31;1592` | 3,600 | 5,241 |
| `regio.decreto.legge:1935-06-20;1071` | 3,014 | 3,023 |
| `regio.decreto:1942-03-16;262` | 1,843 | 9,456 |
| `costituzione:1947-12-27` | 1,564 | 3,214 |
| `legge:1988-08-23;400` | 1,008 | 2,352 |
| `regio.decreto:1930-10-19;1398` | 921 | 6,656 |
| `legge:1962-12-06;1643` | 883 | 1,756 |
| `legge:1968-02-12;132` | 864 | 7,740 |
| `decreto.del.presidente.della.repubblica:1963-02-04;36` | 845 | 2,228 |
| `legge:1931-06-15;889` | 768 | 1,392 |

## The articles state law cites most

| act | article | citing acts | references |
|---|---|---|---|
| `legge:1988-08-23;400` | 17 | 834 | 1,902 |
| `legge:1962-12-06;1643` | 4 | 807 | 839 |
| `legge:1968-02-12;132` | 54 | 804 | 1,473 |
| `legge:1968-02-12;132` | 3 | 796 | 805 |
| `decreto.del.presidente.della.repubblica:1963-02-04;36` | 2 | 717 | 718 |
| `legge:1968-02-12;132` | 9 | 714 | 747 |
| `decreto.del.presidente.della.repubblica:1963-02-04;36` | 3 | 699 | 699 |
| `costituzione:1947-12-27` | 87 | 696 | 847 |
| `legge:1968-02-12;132` | 19 | 695 | 700 |
| `legge:1968-02-12;132` | 20 | 692 | 697 |

## The acts regional law cites most

| act | citing acts | references |
|---|---|---|
| `costituzione:1947-12-27` | 2,876 | 4,341 |
| `decreto.legislativo:2011-06-23;118` | 2,295 | 7,670 |
| `legge:2009-05-05;42` | 1,778 | 4,221 |
| `regio.decreto:1942-03-16;262` | 1,568 | 3,250 |
| `legge:1990-08-07;241` | 1,213 | 2,928 |
| `decreto.del.presidente.della.repubblica:2000-12-28;445` | 1,080 | 2,440 |
| `decreto.legislativo:2006-04-03;152` | 953 | 4,824 |
| `decreto.legislativo:2004-01-22;42` | 800 | 2,615 |
| `legge:1981-11-24;689` | 734 | 1,314 |
| `decreto.legislativo:2000-08-18;267` | 675 | 1,623 |

## The articles regional law cites most

| act | article | citing acts | references |
|---|---|---|---|
| `legge:2009-05-05;42` | 2 | 1,725 | 2,066 |
| `legge:2009-05-05;42` | 1 | 1,723 | 2,060 |
| `costituzione:1947-12-27` | 127 | 1,448 | 1,470 |
| `costituzione:1947-12-27` | 117 | 701 | 859 |
| `decreto.legislativo:2011-06-23;118` | 73 | 642 | 1,934 |
| `legge.costituzionale:1948-02-26;4` | 31 | 568 | 569 |
| `decreto.del.presidente.della.repubblica:2000-12-28;445` | 47 | 559 | 942 |
| `legge:2002-07-06;137` | 10 | 527 | 607 |
| `decreto.legislativo:2011-06-23;118` | 38 | 397 | 468 |
| `legge.costituzionale:1948-02-26;3` | 33 | 349 | 350 |

## How many citations the tables miss

90 pieces of state law and 92 of regional law, of 400 characters each, were drawn at random (seed 20261231) among those that have a number and a word such as "articolo" or "legge", whatever the tools had found there. Claude (an AI) read them on 31 December 2026 and 1 January 2027 and wrote down every article and every whole act that the words name by its number; then each was looked for in the tables. It is found when its comma has a row with that act and that article. The pieces where the two differed were read again in the whole article, and 5 readings were corrected. No lawyer has read them.

| | named | in the tables | share (95% interval) |
|---|---|---|---|
| state law, an article | 94 | 80 | 85% (77% to 93%) |
| state law, a whole act | 18 | 12 | 67% (45% to 88%) |
| regional law, an article | 82 | 70 | 85% (78% to 93%) |
| regional law, a whole act | 24 | 21 | 88% (74% to 100%) |

8 of the citations found were missed when the pieces were read: a rule written since, for the form they showed, reads them.

178 other pieces of regional law, drawn in the same way, had been read before. They showed what the tools did not read, and the tools were changed to read it: so they are not in the measure. In them the tables now have 158 of the 185 articles and 50 of the 54 whole acts.

Why the others are not in the tables, in all the pieces:

- The law that converted a decree-law, named after the decree ("decreto-legge ..., convertito dalla legge ..."). The tools leave it out on purpose: the decree is what is cited: 6 in state law, 3 in regional law.
- A whole act named in words only, in a form the tools do not read ("legge statale sulle aree protette 6 dicembre 1991, n. 394") or that is not in their copy (most decrees of ministers): 3 in regional law.
- An article named in the words that the comma writes into another act, or in a list of amendments to it. The number is of that act, and the tools do not say which it is: 10 in state law, 22 in regional law.
- A reference the tools read and set aside: the words around it did not tell them its act ("l'articolo 2 della legge"), or what its link or its number names is not in their copy: 2 in state law, 11 in regional law.
- An article of another act taken for one of the citing act: 4 in regional law.
- An article of the citing act left out of the tables, because the comma amends another act, or is taken to: 2 in state law, 3 in regional law.
- Cited by a comma that a later law of the Region repealed, as tools/regions/own_repeals.py found after the piece was read: the tables have the references of the law in force, and these do not count as missed: 14 in regional law.

Not written down: a comma named without its article, titles and headings, acts of the European Union and treaties (but for the articles a treaty cites of itself), ordinances, decrees without a number, and an article whose act the text does not let the reader tell. The readings, piece by piece, are in [`data/citations-recall.json`](../data/citations-recall.json).

## What the tables do not say

- They hold what the tools read, and the tools miss some citations (above): a provision with no row is not proved to be cited by nobody.
- State acts are read as citing acts only when in force. 228,906 references are in regional acts whose source does not say whether they are in force, and 31,508 in acts of which it has only the original text: `citing_act` tells them apart, and some of those acts may be repealed. References the tools could not tie to an act, or whose words and link disagree, are left out. So are 24,807 in state law and 51,656 in regional law that the counts of the proofs take for references of an act to its own articles and are not: the number is in words the act writes into another one ("il divieto dell'articolo 89", which l. 151/1975 writes into the Codice civile), in a comma that amends or repeals another act ("alla legge 5 febbraio 1992, n. 175, ...: a) all'articolo 1"), or is the heading of the article. No finding is among them.
- A row says that a provision is named, not what a repeal would do in law: a redirect clause can save the reference, and a general repeal can end the citing rule too.
- The regional texts have the gaps [regions.md](regions.md) lists.

## The sample

Drawn at random among the references in force (seed 20261227) and read by Claude (an AI), on 27 and 31 December 2026, against the text of the citing comma as the source prints it. A row is right when the comma names that act, article and comma. No lawyer has read them.

- State law: 100 rows read, 98 right, 2 wrong.
  - Wrong: `legge:2015-09-29;162~ann2~art7~com1->legge:2015-09-29;162~ann2~art13`: the comma names articles 13 and 14 of the Universal Declaration of Human Rights, not of the convention that speaks.
  - Wrong: `regio.decreto:1890-08-06;3881~ann1~art89->regio.decreto:1890-08-06;3881~ann1~art6`: "legge 14 luglio 1887, n. 4715, ad eccezione di quella (art. 6)": article 6 of that law, not of the regulation that speaks. The row is marked `unsure`.
- Regional law: 100 rows read, 100 right.
