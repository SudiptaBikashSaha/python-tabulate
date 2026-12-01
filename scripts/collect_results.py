"""Collect CI/CT pipeline results for the planted-bug PRs and the baseline runs.

Reads the `ci-ct` workflow's runs and jobs through the GitHub API (via the `gh`
CLI, invoked with `subprocess`) and writes three CSVs under `results/`:

- `results/job_results.csv`: one row per job, across every bug PR run and
  every baseline run on `master`.
- `results/stage_matrix.csv`: one row per bug (read from every
  `results/bug_log_*.csv`), with a pass/FAIL verdict for each stage S1-S5.
- `results/baseline_runs.csv`: one row per baseline run on `master`, with
  per-stage seconds, total compute time, and wall-clock time.

Raw API responses (run + job JSON) are saved under `results/raw/` (gitignored).

Only the standard library and the `gh` CLI are used; no `requests` import.
Safe to re-run at any time: it always queries the latest attempt of the
latest run for each branch, and includes any bug whose log entry exists in
`results/bug_log_*.csv`, regardless of owner.
"""

import csv
from datetime import datetime, timezone
import glob
import json
from pathlib import Path
import re
import subprocess
import sys

WORKFLOW_NAME = "ci-ct"
RESULTS_DIR = Path("results")
RAW_DIR = RESULTS_DIR / "raw"
BASELINE_EVENTS = {"push", "workflow_dispatch"}
STAGE_RE = re.compile(r"^(S[1-5])\b")
S4_RE = re.compile(r"^S4 matrix \((py\d+\.\d+), (none|full)\)")
BUG_BRANCH_RE = re.compile(r"^bug-(\d+)-")


def _run_gh(args):
    """Run a `gh` CLI command and return its stdout as text."""
    result = subprocess.run(["gh", *args], capture_output=True, text=True, check=True)
    return result.stdout


def _decode_concatenated_json(text):
    """Decode zero or more whitespace-separated JSON documents from `text`.

    `gh api --paginate` prints one JSON document per page, back to back.
    """
    decoder = json.JSONDecoder()
    idx, n = 0, len(text)
    docs = []
    while idx < n:
        while idx < n and text[idx] in " \t\r\n":
            idx += 1
        if idx >= n:
            break
        obj, end = decoder.raw_decode(text, idx)
        docs.append(obj)
        idx = end
    return docs


def _gh_api_pages(path):
    """Call `gh api --paginate <path>` and return the list of decoded pages."""
    text = _run_gh(["api", "--paginate", path])
    return _decode_concatenated_json(text)


def _flatten(pages, key):
    """Flatten a list of API response pages into one list of items.

    Each page is either a bare list (e.g. the branches endpoint) or a dict
    exposing the items under `key` (e.g. {"workflow_runs": [...]})."""
    items = []
    for page in pages:
        if isinstance(page, list):
            items.extend(page)
        else:
            items.extend(page.get(key, []))
    return items


def _detect_repo():
    """Read the `owner/repo` slug from the `origin` git remote."""
    url = subprocess.run(
        ["git", "config", "--get", "remote.origin.url"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    match = re.search(r"github\.com[:/]([^/]+)/([^/.]+?)(?:\.git)?$", url)
    if not match:
        raise RuntimeError(f"Could not parse owner/repo from remote URL: {url}")
    return match.group(1), match.group(2)


def _find_workflow_id(owner, repo):
    pages = _gh_api_pages(f"repos/{owner}/{repo}/actions/workflows")
    workflows = _flatten(pages, "workflows")
    for wf in workflows:
        if wf["name"] == WORKFLOW_NAME:
            return wf["id"]
    raise RuntimeError(f"Workflow named {WORKFLOW_NAME!r} not found")


def _parse_ts(value):
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def _duration_s(start, end):
    start_dt, end_dt = _parse_ts(start), _parse_ts(end)
    if start_dt is None or end_dt is None:
        return None
    return (end_dt - start_dt).total_seconds()


def _latest_run(owner, repo, workflow_id, branch, allowed_events):
    """Return the most recent completed run for `branch`, or None."""
    pages = _gh_api_pages(
        f"repos/{owner}/{repo}/actions/workflows/{workflow_id}/runs?branch={branch}&per_page=100"
    )
    runs = _flatten(pages, "workflow_runs")
    runs = [r for r in runs if r["event"] in allowed_events and r["head_branch"] == branch]
    runs.sort(key=lambda r: r["created_at"], reverse=True)
    return runs[0] if runs else None


def _jobs_for_run(owner, repo, run_id):
    """Return the jobs for the latest attempt of `run_id` (the API default)."""
    pages = _gh_api_pages(f"repos/{owner}/{repo}/actions/runs/{run_id}/jobs?per_page=100")
    return _flatten(pages, "jobs")


def _save_raw(run, jobs):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out = RAW_DIR / f"run_{run['id']}.json"
    out.write_text(json.dumps({"run": run, "jobs": jobs}, indent=2))


def _job_rows(source, bug_id, branch, pr_number, run, jobs):
    rows = []
    for job in jobs:
        name = job["name"]
        stage_match = STAGE_RE.match(name)
        stage = stage_match.group(1) if stage_match else ""
        s4_match = S4_RE.match(name)
        python, extras = (s4_match.group(1), s4_match.group(2)) if s4_match else ("", "")
        rows.append(
            {
                "source": source,
                "bug_id": bug_id,
                "branch": branch,
                "pr_number": pr_number,
                "run_id": run["id"],
                "head_sha": run["head_sha"],
                "job_name": name,
                "stage": stage,
                "python": python,
                "extras": extras,
                "conclusion": job["conclusion"] or "",
                "duration_s": _duration_s(job.get("started_at"), job.get("completed_at")),
            }
        )
    return rows


def _stage_seconds(job_rows_for_run):
    """Sum duration_s per stage (S4 sums its 5 matrix jobs)."""
    totals = {}
    for row in job_rows_for_run:
        if not row["stage"] or row["duration_s"] is None:
            continue
        totals[row["stage"]] = totals.get(row["stage"], 0) + row["duration_s"]
    return totals


def _stage_verdict(job_rows_for_run, stage):
    stage_jobs = [r for r in job_rows_for_run if r["stage"] == stage]
    if not stage_jobs:
        return "NA"
    return "FAIL" if any(r["conclusion"] != "success" for r in stage_jobs) else "pass"


def _load_bug_logs():
    """Merge every `results/bug_log_*.csv` into {bug_id: row_dict}."""
    bugs = {}
    for path in sorted(glob.glob(str(RESULTS_DIR / "bug_log_*.csv"))):
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                bugs[row["bug_id"]] = row
    return bugs


def _write_csv(path, fieldnames, rows):
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _collect_bug_runs(owner, repo, workflow_id, bug_logs):
    """Fetch the latest PR run for every bug branch found in the bug logs."""
    job_rows, run_by_bug = [], {}
    for bug_id, entry in sorted(bug_logs.items()):
        branch = entry["branch"]
        run = _latest_run(owner, repo, workflow_id, branch, {"pull_request"})
        if run is None:
            print(f"warning: no pull_request run found yet for {branch}", file=sys.stderr)
            continue
        jobs = _jobs_for_run(owner, repo, run["id"])
        _save_raw(run, jobs)
        pr_number = ""
        if run.get("pull_requests"):
            pr_number = run["pull_requests"][0]["number"]
        rows = _job_rows("bug", bug_id, branch, pr_number, run, jobs)
        job_rows.extend(rows)
        run_by_bug[bug_id] = (run, rows)
    return job_rows, run_by_bug


def _collect_baseline_runs(owner, repo, workflow_id):
    runs = []
    seen_ids = set()
    for event in BASELINE_EVENTS:
        pages = _gh_api_pages(
            f"repos/{owner}/{repo}/actions/workflows/{workflow_id}/runs"
            f"?branch=master&event={event}&per_page=100"
        )
        for run in _flatten(pages, "workflow_runs"):
            if run["head_branch"] == "master" and run["id"] not in seen_ids:
                seen_ids.add(run["id"])
                runs.append(run)
    runs.sort(key=lambda r: r["created_at"])

    job_rows, run_rows = [], []
    for run in runs:
        jobs = _jobs_for_run(owner, repo, run["id"])
        _save_raw(run, jobs)
        rows = _job_rows("baseline", "", "master", "", run, jobs)
        job_rows.extend(rows)

        stage_seconds = _stage_seconds(rows)
        total_compute = sum(stage_seconds.values())
        wall_clock = _duration_s(run.get("run_started_at"), run.get("updated_at"))
        run_rows.append(
            {
                "run_id": run["id"],
                "head_sha": run["head_sha"],
                "event": run["event"],
                "created_at": run["created_at"],
                "S1_s": stage_seconds.get("S1", ""),
                "S2_s": stage_seconds.get("S2", ""),
                "S3_s": stage_seconds.get("S3", ""),
                "S4_s": stage_seconds.get("S4", ""),
                "S5_s": stage_seconds.get("S5", ""),
                "total_compute_s": total_compute,
                "wall_clock_s": wall_clock,
                "conclusion": run["conclusion"] or "",
            }
        )
    return job_rows, run_rows


def _build_stage_matrix(bug_logs, run_by_bug):
    rows = []
    for bug_id, entry in sorted(bug_logs.items()):
        run_rows = run_by_bug.get(bug_id)
        if run_rows is None:
            rows.append(
                {
                    "bug_id": bug_id,
                    "category": entry["category"],
                    "expected_stage": entry["expected_stage"],
                    "S1": "NA",
                    "S2": "NA",
                    "S3": "NA",
                    "S4": "NA",
                    "S5": "NA",
                    "caught_by_any": "NA",
                    "caught_by_S2_only_baseline": "NA",
                    "total_compute_s": "",
                    "wall_clock_s": "",
                }
            )
            continue
        _run, job_rows = run_rows
        stages = {s: _stage_verdict(job_rows, s) for s in ("S1", "S2", "S3", "S4", "S5")}
        stage_seconds = _stage_seconds(job_rows)
        total_compute = sum(stage_seconds.values())
        wall_clock = _duration_s(_run.get("run_started_at"), _run.get("updated_at"))
        rows.append(
            {
                "bug_id": bug_id,
                "category": entry["category"],
                "expected_stage": entry["expected_stage"],
                **stages,
                "caught_by_any": "yes" if "FAIL" in stages.values() else "no",
                "caught_by_S2_only_baseline": "yes" if stages["S2"] == "FAIL" else "no",
                "total_compute_s": total_compute,
                "wall_clock_s": wall_clock,
            }
        )
    return rows


def main():
    owner, repo = _detect_repo()
    workflow_id = _find_workflow_id(owner, repo)

    bug_logs = _load_bug_logs()
    bug_job_rows, run_by_bug = _collect_bug_runs(owner, repo, workflow_id, bug_logs)
    baseline_job_rows, baseline_run_rows = _collect_baseline_runs(owner, repo, workflow_id)

    job_results_fields = [
        "source",
        "bug_id",
        "branch",
        "pr_number",
        "run_id",
        "head_sha",
        "job_name",
        "stage",
        "python",
        "extras",
        "conclusion",
        "duration_s",
    ]
    _write_csv(
        RESULTS_DIR / "job_results.csv",
        job_results_fields,
        bug_job_rows + baseline_job_rows,
    )

    stage_matrix_fields = [
        "bug_id",
        "category",
        "expected_stage",
        "S1",
        "S2",
        "S3",
        "S4",
        "S5",
        "caught_by_any",
        "caught_by_S2_only_baseline",
        "total_compute_s",
        "wall_clock_s",
    ]
    _write_csv(
        RESULTS_DIR / "stage_matrix.csv",
        stage_matrix_fields,
        _build_stage_matrix(bug_logs, run_by_bug),
    )

    baseline_fields = [
        "run_id",
        "head_sha",
        "event",
        "created_at",
        "S1_s",
        "S2_s",
        "S3_s",
        "S4_s",
        "S5_s",
        "total_compute_s",
        "wall_clock_s",
        "conclusion",
    ]
    _write_csv(RESULTS_DIR / "baseline_runs.csv", baseline_fields, baseline_run_rows)

    flaky = sum(1 for r in baseline_run_rows if r["conclusion"] != "success")
    total = len(baseline_run_rows)
    rate = f"{flaky}/{total}" if total else "0/0"
    print(f"Wrote {len(bug_job_rows) + len(baseline_job_rows)} job rows.")
    print(f"Wrote {len(bug_logs)} stage_matrix rows.")
    print(f"Wrote {total} baseline_runs rows (flaky-test rate: {rate}).")


if __name__ == "__main__":
    main()
