# Reproduce

Every file under `Gen/`, `Cited/`, `GenChecks/`, `StateGen/`, `RegionGen/`, `results/` and `docs/` is generated from
the official sources by the tools below. Downloads record the URL, the date and the SHA-256 of every file in
`data/sources*.json`; the raw files themselves are not committed (`data/raw/`, `data/model/`).

## The codes and the laws they cite

```sh
python3 -I tools/fetch.py           # download sources, record hashes in data/sources.json
python3 -I tools/akn.py             # parse into data/model/
python3 -I tools/cite.py            # extract citations
python3 -I tools/generate.py        # write Gen/** and results/**
python3 -I tools/gen_checks.py      # write GenChecks/** and results/checks/**
python3 -I tools/cited.py           # list the other laws the acts cite
python3 -I tools/fetch_cited.py     # download those laws
python3 -I tools/fetch_held.py      # the acts under the numbers of citations with wrong details
python3 -I tools/akn_cited.py       # parse them
python3 -I tools/generate_cited.py  # write Cited/** and results/cited*
lake build                          # the kernel checks the codes and the laws they cite
lake env lean Audit.lean            # axiom audit
lake env lean AuditChecks.lean      # axiom audit of the further checks
lake env lean AuditCited.lean       # axiom audit of the cited laws
python3 -I tools/codes_doc.py       # docs/codes.md
```

## Every state act

```sh
python3 -I tools/fetch_state.py --years 1861-2026            # yearly exports, text in force
python3 -I tools/fetch_state.py --mode O3 --years 1943-2026  # acts repealed in full, original text
python3 -I tools/fetch_collections.py                        # Normattiva's ready-made collections (the old years)
python3 -I tools/state/parse.py --jobs 4                     # parse into data/model/state/
python3 -I tools/state/parse.py --mode O3 --jobs 4           # the same for the acts repealed in full
python3 -I tools/state/index.py                              # one index of every act, article and comma
python3 -I tools/state/refs.py --jobs 4                      # read and judge every reference
python3 -I tools/state/texts.py --jobs 4                     # dates, deadlines, words written twice
python3 -I tools/state/citedates.py --jobs 4                 # the date of every act cited by type, date and number
python3 -I tools/state/findings.py                           # classify the findings
python3 -I tools/state/vigenza.py                            # repeals dated before the citing act: the text in force on its date
python3 -I tools/state/dates.py --replay                     # the dates on Normattiva's article pages, checked with no request (data/state-dates.jsonl)
python3 -I tools/state/findings.py                           # again, with those readings (data/state-vigenza.json, data/state-dates.jsonl)
python3 -I tools/state/gen_lean.py                           # write StateGen/** and results/state/**
lake build StateGen                                          # every state act
lake env lean AuditState.lean > results/state/axioms.txt     # axiom audit
python3 -I tools/state/sample.py                             # the sample read against the text in force (data/state-sample.json)
python3 -I tools/state/report.py --write                     # the numbers in docs/state.md
```

## Every regional act

```sh
python3 -I tools/regions/<region>.py fetch && ... convert    # each Region's source (docs/regions.md, Sources)
python3 -I tools/regions/gu_regioni.py texts lombardia veneto  # the texts that these two sources lack, from the Gazzetta Ufficiale
python3 -I tools/regions/region_index.py                     # one index of every regional act
python3 -I tools/regions/own_repeals.py                      # what the later laws of the Regions with no status repealed
python3 -I tools/regions/region_refs.py                      # read and judge every regional reference
python3 -I tools/regions/region_findings.py                  # classify them
python3 -I tools/regions/repeals_to_read.py                  # the clauses on their repeals that nobody has read yet
python3 -I tools/regions/region_texts.py                     # dates, deadlines, words written twice
python3 -I tools/regions/region_gen_lean.py                  # write RegionGen/** and results/regions/**
lake build RegionGen
lake env lean AuditRegions.lean > results/regions/axioms.txt
python3 -I tools/regions/region_report.py --write            # the numbers in docs/regions.md
```

## Who cites whom

```sh
python3 -I tools/citations.py             # results/citations/ and docs/citations.md, from the references of both
python3 -I tools/citations.py --draw 100  # the rows of the sample to read (data/citations-sample.json)
python3 -I tools/recall.py --draw 270     # the pieces of the texts to read (data/citations-recall.json)
```

## The front page and the tests

```sh
python3 -I tools/readme.py          # README.md, README.it.md, REPRODUCE.md and the pictures in assets/
python3 -I tools/social_preview.py  # assets/social-preview.png from the banner (needs Chrome or Chromium)
python3 -m pytest -q tests
```

Build times are in `results/build-log.txt` and `results/state/build-times.json`.
