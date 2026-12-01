"""Generate the CI/CT study charts from the CSVs produced by collect_results.py.

Reads `results/stage_matrix.csv` and `results/baseline_runs.csv` and writes
three 300-dpi, black-and-white-readable PNGs to `results/figures/`:

1. `detection_matrix.png` - bugs (grouped by category) x stages S1-S5, filled
   cells mark "caught" (stage FAIL).
2. `stage_cost.png` - median seconds per stage from the baseline runs, with
   the min-max range shown as error bars.
3. `cumulative_detection_vs_time.png` - cumulative median compute time
   (x axis, stages added in order S1..S5) vs. the number of distinct bugs
   caught so far (y axis). Answers RQ1/RQ2 in one picture.

Third-party imports (matplotlib) are deferred to `main()` so that importing
this module - which `pytest --doctest-modules` does for every .py file in the
repo - has no side effects and does not require matplotlib to be installed.
"""

import csv
from pathlib import Path
import statistics

RESULTS_DIR = Path("results")
FIGURES_DIR = RESULTS_DIR / "figures"
STAGES = ["S1", "S2", "S3", "S4", "S5"]


def _read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def _load_stage_matrix():
    return _read_csv(RESULTS_DIR / "stage_matrix.csv")


def _load_baseline_runs():
    return _read_csv(RESULTS_DIR / "baseline_runs.csv")


def _stage_costs(baseline_rows):
    """Return {stage: {"median", "min", "max"}} seconds, from baseline runs."""
    costs = {}
    for stage in STAGES:
        values = []
        for row in baseline_rows:
            raw = row.get(f"{stage}_s", "")
            if raw not in ("", None):
                values.append(float(raw))
        if values:
            costs[stage] = {
                "median": statistics.median(values),
                "min": min(values),
                "max": max(values),
            }
        else:
            costs[stage] = {"median": 0.0, "min": 0.0, "max": 0.0}
    return costs


def _sorted_bugs(stage_rows):
    """Sort bugs by category then bug_id, for consistent grouped display."""
    return sorted(stage_rows, key=lambda r: (r["category"], r["bug_id"]))


def _plot_detection_matrix(stage_rows, out_path, plt):
    bugs = _sorted_bugs(stage_rows)
    n_bugs, n_stages = len(bugs), len(STAGES)

    fig, ax = plt.subplots(figsize=(6, max(3, 0.4 * n_bugs + 1)))
    for row_idx, bug in enumerate(bugs):
        for col_idx, stage in enumerate(STAGES):
            verdict = bug.get(stage, "NA")
            if verdict == "FAIL":
                ax.add_patch(
                    plt.Rectangle((col_idx, row_idx), 1, 1, facecolor="black", edgecolor="black")
                )
            elif verdict == "NA":
                ax.add_patch(
                    plt.Rectangle(
                        (col_idx, row_idx),
                        1,
                        1,
                        facecolor="white",
                        edgecolor="black",
                        hatch="////",
                    )
                )
            else:
                ax.add_patch(
                    plt.Rectangle((col_idx, row_idx), 1, 1, facecolor="white", edgecolor="black")
                )

    # Category separator lines and y-axis labels.
    labels = [f"{bug['bug_id']} ({bug['category']})" for bug in bugs]
    prev_category = None
    for row_idx, bug in enumerate(bugs):
        if prev_category is not None and bug["category"] != prev_category:
            ax.axhline(row_idx, color="black", linewidth=3)
        prev_category = bug["category"]

    ax.set_xlim(0, n_stages)
    ax.set_ylim(0, n_bugs)
    ax.invert_yaxis()
    ax.set_xticks([i + 0.5 for i in range(n_stages)])
    ax.set_xticklabels(STAGES)
    ax.set_yticks([i + 0.5 for i in range(n_bugs)])
    ax.set_yticklabels(labels, fontsize=7)
    ax.set_xlabel("Stage")
    ax.set_title(
        "Detection matrix: which stage catches which planted bug\n"
        "(black = caught, hatched = stage did not run)"
    )
    ax.set_aspect("auto")
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def _plot_stage_cost(costs, out_path, plt):
    medians = [costs[s]["median"] for s in STAGES]
    lower_err = [costs[s]["median"] - costs[s]["min"] for s in STAGES]
    upper_err = [costs[s]["max"] - costs[s]["median"] for s in STAGES]

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(STAGES, medians, color="white", edgecolor="black", hatch="///")
    ax.errorbar(
        STAGES,
        medians,
        yerr=[lower_err, upper_err],
        fmt="none",
        ecolor="black",
        capsize=5,
    )
    ax.set_ylabel("Seconds (median, baseline runs)")
    ax.set_title("Stage cost: median run time with min-max range")
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def _plot_cumulative(stage_rows, costs, out_path, plt):
    cumulative_time = []
    cumulative_caught = []
    running_time = 0.0
    caught_bug_ids = set()
    for stage in STAGES:
        running_time += costs[stage]["median"]
        for bug in stage_rows:
            if bug.get(stage) == "FAIL":
                caught_bug_ids.add(bug["bug_id"])
        cumulative_time.append(running_time)
        cumulative_caught.append(len(caught_bug_ids))

    total_bugs = len(stage_rows)
    fig, ax = plt.subplots(figsize=(6, 4))
    # start at the origin so the y axis is not truncated
    ax.plot([0.0, *cumulative_time], [0, *cumulative_caught], marker="o", color="black")
    for stage, x, y in zip(STAGES, cumulative_time, cumulative_caught):
        ax.annotate(stage, (x, y), textcoords="offset points", xytext=(5, -12))
    ax.axhline(total_bugs, color="black", linestyle="--", linewidth=0.8)
    ax.annotate(
        f"{total_bugs} planted bugs",
        (0, total_bugs),
        textcoords="offset points",
        xytext=(5, 4),
        fontsize=8,
    )
    ax.set_xlim(left=0)
    ax.set_ylim(0, total_bugs + 1)
    ax.yaxis.get_major_locator().set_params(integer=True)
    ax.set_xlabel("Cumulative median compute time (s)")
    ax.set_ylabel("Distinct bugs caught so far")
    ax.set_title("Cumulative detection vs. cumulative time (S1 -> S5)")
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def main():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    stage_rows = _load_stage_matrix()
    baseline_rows = _load_baseline_runs()
    costs = _stage_costs(baseline_rows)

    _plot_detection_matrix(stage_rows, FIGURES_DIR / "detection_matrix.png", plt)
    _plot_stage_cost(costs, FIGURES_DIR / "stage_cost.png", plt)
    _plot_cumulative(stage_rows, costs, FIGURES_DIR / "cumulative_detection_vs_time.png", plt)

    print(f"Wrote 3 figures to {FIGURES_DIR}/")


if __name__ == "__main__":
    main()
