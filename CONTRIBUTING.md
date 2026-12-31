# Contributing

Corrections and additions are welcome: a finding that is wrong, a reference the tools misread, a source they could read better, a new check.

## Reporting a wrong finding

Open an issue and quote the row by its `key`, with the commit you read it at. The key is the reference itself (the citing act, article and comma, and what they cite), so it names the same row after the findings are generated again; the `id` is the row's number in one run and moves ([docs/state.md](docs/state.md), "The key"). Say what the source shows, with its address and the day you read it.

## Proposing a change

Open an issue first when the change is more than a small fix, so that its shape is agreed before the work: [#1](https://github.com/ls-lorenzo97/lean-italian-law/issues/1) is an example. A pull request holds one topic and says what changed, why, and how it was checked.

- **Generated files are not edited by hand.** Every file under `Gen/`, `Cited/`, `GenChecks/`, `StateGen/`, `RegionGen/`, `results/` and `docs/` is written by the tools in `tools/`, and so are `README.md`, `README.it.md`, `REPRODUCE.md` and `CITATION.cff` ([REPRODUCE.md](REPRODUCE.md) lists the tools). Change the tool. The raw data is not in the repository: say in the pull request whether you could run the tool again, and what is left to generate if you could not.
- **Downloads stay out of version control.** They go under `data/raw/` and `data/model/`, which git ignores. What is committed is the record of each download in `data/sources*.json` (address, date, SHA-256) and, for readings taken from a source, one file of readings such as `data/state-vigenza.json`. [`tools/state/vigenza.py`](tools/state/vigenza.py) is the model for a tool that reads Normattiva.
- **The tools use only the Python standard library** (Python 3.10 or later; the checks run 3.12) and are run with `python3 -I`.
- **A change to a tool comes with a test** in `tests/`. Where the tool reads a source, the test reads a small saved input, not the network.
- **A module under `ItLaw/` is imported from `ItLaw.lean`**, directly or through another module. The checks build the hand-written Lean from that file, and `Audit.lean` and `AuditChecks.lean` import it: a module it does not reach is not compiled there, and an audit that names one of its theorems does not compile.
- **No two paths may differ only in case.** They are one file on macOS and Windows ([#2](https://github.com/ls-lorenzo97/lean-italian-law/issues/2)).

## Checks

```sh
python3 -m pytest -q tests          # needs pytest
lake build                          # Lean 4.36.0 (lean-toolchain): ItLaw, Gen, Cited, GenChecks
lake env lean AuditCited.lean       # prints results/cited-axioms.txt
```

`Audit.lean` and `AuditChecks.lean` print `results/axioms.txt` and `results/checks/axioms.txt` in the same way. Every pull request runs all of this on Linux and on macOS ([`.github/workflows/checks.yml`](.github/workflows/checks.yml)), and both runs must pass before it is merged.

## How the work was checked

Say which commands you ran and what they showed, and what you did not check. Work done by a program is welcome: say so, and say whether a person read the outcomes.

## Licence

The code is under the [MIT licence](LICENSE), the findings and reports (`results/` and `docs/`) are under [CC BY 4.0](LICENSE-DATA), and a contribution is offered under the same terms. Texts and data taken from the sources keep the sources' terms: see "Sources and licence" in the [README](README.md).
