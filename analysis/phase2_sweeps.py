"""The Phase 2 parameter sweeps (D457): one figure and one table per sweep, read against the value the design chose.

    python3 analysis/phase2_sweeps.py [--summary analysis/out/phase2-sweeps/summary.csv]
                                      [--out docs/report/phase2/figures] [--tables FILE]

Each sweep changes one setting of `ph2users-1000` or `ph2offline-30` and keeps the rest. Its baseline, the cell with
the chosen value, ran in the same session on the same six PCs: `ph2fanout-3` for the four sweeps from `ph2users-1000`,
`ph2outage-20000` for the two from `ph2offline-30`. This reads `phase2_stream.py`'s summary only. Each panel shows one
measure's mean over the runs with its 95% interval, cut at 0; the chosen value is drawn as a ring and named.
`--tables` writes each sweep's table as LaTeX rows for the report.
"""

import argparse
import math
from pathlib import Path

import analyze
from phase2_figures import read_summary, value, whiskers

INK, MUTED, GRID = analyze.INK, analyze.MUTED, analyze.GRID
HUE = analyze.SERIES[0]


class Sweep:
    """One setting tried at several values: `points` are (value, (experiment, cell)), `panels` are
    (title, unit, metric, scale), `chosen` is the design's value."""

    def __init__(self, key, title, setting, unit, chosen, points, panels, log_x=False):
        self.key, self.title, self.setting, self.unit = key, title, setting, unit
        self.chosen, self.points, self.panels, self.log_x = chosen, points, panels, log_x


FROM_USERS = ("ph2fanout", "3")  # ph2users-1000's settings, run in the sweeps' session
FROM_OFFLINE = ("ph2outage", "20000")  # ph2offline-30's settings, run in the sweeps' session

SWEEPS = (
    Sweep("fanout", "Gossip fan-out", "fan-out", "peers sent each copy", 3,
          [(1, ("ph2fanout", "1")), (2, ("ph2fanout", "2")), (3, FROM_USERS), (5, ("ph2fanout", "5"))],
          [("Zone reached", "% of the zone's other programs", "gossip_coverage_share", 100),
           ("Sends per update", "copies sent", "gossip_sends_per_update", 1),
           ("Duplicates", "per new delivery", "gossip_duplicates_per_new", 1),
           ("Age at delivery", "ms, median", "gossip_age_p50_ms", 1)]),
    Sweep("hops", "Gossip hop limit", "hop limit", "hops a copy may travel", 7,
          [(1, ("ph2hops", "1")), (3, ("ph2hops", "3")), (7, FROM_USERS), (12, ("ph2hops", "12"))],
          [("Zone reached", "% of the zone's other programs", "gossip_coverage_share", 100),
           ("Hops travelled", "mean", "gossip_hops_mean", 1),
           ("Sends per update", "copies sent", "gossip_sends_per_update", 1),
           ("Duplicates", "per new delivery", "gossip_duplicates_per_new", 1)]),
    Sweep("lease", "Presence lease", "lease", "s", 10,
          [(5, ("ph2lease", "5000")), (10, FROM_USERS), (20, ("ph2lease", "20000")), (40, ("ph2lease", "40000"))],
          [("Renewals", "a second, at the cloud", "cloud_ops_renewals_per_s", 1),
           ("All operations", "a second, at the cloud", "cloud_ops_per_s", 1),
           ("Renewal latency", "ms, p99", "presence_renew_p99_ms", 1),
           ("Report latency", "ms, p99", "p99_ms", 1)], log_x=True),
    Sweep("procs", "Programs per client PC", "programs", "per client PC, same 1,000 users", 10,
          [(5, ("ph2procs", "5")), (10, FROM_USERS), (20, ("ph2procs", "20")), (40, ("ph2procs", "40"))],
          [("Report latency", "ms, p99", "p99_ms", 1),
           ("Peer latency", "ms, median", "p2p_latency_p50_ms", 1),
           ("Client PC CPU", "% busy, p95", "client_pc_cpu_busy_p95", 100),
           ("Zone reached", "% of the zone's other programs", "gossip_coverage_share", 100)], log_x=True),
    Sweep("outage", "Outage length", "outage", "s, at a 30% chance a minute", 20,
          [(5, ("ph2outage", "5000")), (20, FROM_OFFLINE), (45, ("ph2outage", "45000"))],
          [("Reconciliation", "s, median", "reconcile_p50_ms", 0.001),
           ("Reports queued offline", "a run", "outbox_queued", 1),
           ("Updates held for peers", "thousands a run", "peer_updates_held", 0.001),
           ("Claims to reconcile", "a run", "claim_conflicts_reconciliation_opened", 1)]),
    Sweep("tries", "Tries per peer message", "tries", "sends of one message", 3,
          [(1, ("ph2tries", "1")), (3, FROM_OFFLINE), (5, ("ph2tries", "5"))],
          [("Acknowledged", "% of peer messages", "p2p_ack_share", 100),
           ("Sends", "a second, all programs", "p2p_tries_per_s", 1),
           ("Failed", "peer messages a run", "p2p_failed", 1),
           ("Updates held for peers", "thousands a run", "peer_updates_held", 0.001)]),
)


def series(summary, sweep, metric, scale):
    """[(x, mean, half)] of one measure along a sweep, the points the summary has."""
    out = []
    for x, cell in sweep.points:
        mean, half = value(summary, cell, metric, scale)
        out.append((x, mean, half))
    return out


def draw(plt, summary, sweep, out):
    fig, axes = plt.subplots(1, len(sweep.panels), figsize=(3.1 * len(sweep.panels), 3.2))
    for ax, (title, unit, metric, scale) in zip(axes, sweep.panels):
        points = [p for p in series(summary, sweep, metric, scale) if not math.isnan(p[1])]
        if points:
            xs, means, halves = zip(*points)
            ax.errorbar(xs, means, yerr=whiskers(means, halves), color=HUE, linewidth=2, marker="o",
                        markersize=6, elinewidth=1, capsize=2.5, ecolor=MUTED)
            for x, mean, _ in points:
                if x == sweep.chosen:
                    ax.plot([x], [mean], marker="o", markersize=12, markerfacecolor="none", markeredgewidth=1.6,
                            color=INK, linestyle="none")
                    ax.annotate("chosen", (x, mean), textcoords="offset points", xytext=(0, 9), ha="center",
                                fontsize=7.5, color=MUTED)
        if sweep.log_x:
            ax.set_xscale("log", base=2)
        ax.set_xticks([x for x, _ in sweep.points], [f"{x:g}" for x, _ in sweep.points])
        ax.minorticks_off()
        ax.set_ylim(bottom=0)
        ax.margins(x=0.12, y=0.18)
        analyze.style(ax, title, f"{sweep.setting} ({sweep.unit})", unit)
    fig.tight_layout()
    path = out / f"ph2_sweep_{sweep.key}.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    return path


def number(mean, half):
    """A table cell: mean with its interval at a precision that fits the value, or a dash if it is missing."""
    if math.isnan(mean):
        return "--"
    digits = 0 if abs(mean) >= 100 else (1 if abs(mean) >= 10 else 2)
    text = f"{mean:,.{digits}f}"
    if half and not math.isnan(half):
        text += f" $\\pm$ {half:,.{digits}f}"
    return text


def table_rows(summary, sweep):
    """LaTeX rows of one sweep's table: one row per value, one column per panel, the chosen value in bold."""
    rows = []
    for x, cell in sweep.points:
        cells = []
        for _, _, metric, scale in sweep.panels:
            mean, half = value(summary, cell, metric, scale)
            cells.append(number(mean, half))
        label = f"\\textbf{{{x:g}}}" if x == sweep.chosen else f"{x:g}"
        runs = max(summary.get(cell, {}).get(metric, (0, 0, 0))[2] for _, _, metric, _ in sweep.panels)
        rows.append(" & ".join([label, *cells, str(runs)]) + " \\\\")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--summary", type=Path, default=Path("analysis/out/phase2-sweeps/summary.csv"))
    parser.add_argument("--out", type=Path, default=Path("docs/report/phase2/figures"))
    parser.add_argument("--tables", type=Path)
    args = parser.parse_args()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    summary = read_summary(args.summary)
    args.out.mkdir(parents=True, exist_ok=True)
    lines = []
    for sweep in SWEEPS:
        print(f"drew {draw(plt, summary, sweep, args.out)}")
        header = " & ".join([sweep.setting.capitalize(), *[f"{t} ({u})" for t, u, _, _ in sweep.panels], "Runs"])
        lines += [f"% {sweep.title}", header + " \\\\", *table_rows(summary, sweep), ""]
    if args.tables:
        args.tables.write_text("\n".join(lines), encoding="utf-8")
        print(f"wrote {args.tables}")


if __name__ == "__main__":
    main()
