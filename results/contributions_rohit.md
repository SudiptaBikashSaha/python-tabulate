# Rohit's contributions (draft for Appendix A)

Evidence: commit hashes and PR numbers below; all work is on the `analysis`
branch (last commit `616e5ba`) and the ten `bug-NN-*` branches, pushed to
https://github.com/SudiptaBikashSaha/python-tabulate.

## Task 0: Setup
- Cloned the fork, authenticated `gh` as `rohitt313`, and ran
  `gh repo set-default SudiptaBikashSaha/python-tabulate` so every PR targets
  the fork (not upstream `astanin/python-tabulate`).
- Set up a local venv with `requirements/ci.txt` to run `ruff`/`pytest`
  pre-checks before every push.

## Task 1: Planted bugs 01-10 (C1 logic, C2 format regression, C6 static)
Ten branches, ten PRs, none merged. For each: pre-checked locally
(`ruff check`, `ruff format --check`, `pytest`), confirmed/recorded against
the table, committed, pushed, and opened a PR against `master` marked
"Do not merge."

| Bug | Category | Commit | PR |
|---|---|---|---|
| 01 afterpoint-off-by-one | C1 | `d442bcc` | #1 |
| 02 expand-iterable-short | C1 | `ab310a9` | #2 |
| 03 padboth-right-align | C1 | `c371416` | #3 |
| 04 bool-int-rank-swap | C1 | `7c3c201` | #4 |
| 05 pipe-center-width | C2 | `7995b4a` | #5 |
| 06 grid-right-colon | C2 | `81b5ac3` | #14 |
| 07 jira-header-separator | C2 | `e8b0b73` | #15 |
| 08 unused-import | C6 | `450dbc5` | #16 |
| 09 undefined-name-untested | C6 | `3be4054` | #17 |
| 10 format-violation | C6 | `e8b7e8f` | #18 |

All ten PRs' actual CI results matched their predicted pass/fail *pattern*
exactly (e.g., bugs 01-04/06-07 fail S2-S5 and pass S1; bugs 08-10 fail only
S1; bug 05 passes everything). Four bugs had a slightly different failing
test *count* than pre-checked on a clean `master` (01: 78 vs. 97; 04: 64 vs.
65; 06: 4 vs. 5), and bug 08 additionally triggered ruff F811 (not just
F401) because of a pre-existing local `import json` inside
`_read_jsonl_file()` in `tabulate/cli.py` that the planted top-level import
redefines. All differences are recorded in `results/bug_log_rohit.csv`.

## Task 2: Results-collection script
- `scripts/collect_results.py` (commit `a918bbf` on `analysis`): queries the
  `ci-ct` workflow via the GitHub API (through `gh api`, stdlib only, no
  `requests`), for both the ten bug-branch PR runs and the baseline runs on
  `master`. Writes `results/job_results.csv`, `results/stage_matrix.csv`, and
  `results/baseline_runs.csv`, plus raw JSON under `results/raw/`
  (gitignored). Verified against the live PR checks before committing.

## Task 3: Charts
- `scripts/make_charts.py` (commit `616e5ba` on `analysis`): produces the
  detection matrix, stage-cost, and cumulative-detection-vs-time figures
  (300 dpi, black/white-readable) in `results/figures/`. Pinned
  `matplotlib==3.11.2` in `requirements/analysis.txt`. Kept the matplotlib
  import inside `main()` so `pytest --doctest-modules` still collects
  `scripts/` cleanly (verified: 332 passed, 0 failed, after adding the
  script).

## Task 4: Reference verification
- Read the abstract, introduction, and conclusion (plus supporting sections)
  of Hilton et al. (2016) and Luo et al. (2014). Confirmed both report
  sentences are supported by the source papers, with the specific
  page/section citations and one wording nuance (on [6], re: the paper
  studies regression testing generally, not CI specifically) written up in
  `results/reference_notes_rohit.md`.

## Branches / PRs for the group's final submission
- Bug branches: `bug-01-afterpoint-off-by-one` through
  `bug-10-format-violation` (PRs #1-#5, #14-#18 above); none merged, left
  open as evidence.
- `analysis` branch, last commit `616e5ba`; pushed, not merged into `master`,
  no PR opened (per the "joint work later" instruction).
