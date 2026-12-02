"""The Phase 2 report's figures across experiments, from the analysis's summary (D458).

    python3 analysis/phase2_figures.py [--summary analysis/out/phase2/summary.csv] [--out docs/report/phase2/figures]

`phase2_stream.py` writes one row per cell and metric to summary.csv, with each cell's mean over its runs and the
half-width of its 95% interval. This script reads that file only, so it runs in seconds and needs no raw log. Each
figure compares cells of different experiments on one measure family; `analyze.py` and `phase2_stream.py` keep the
per-sweep figures. Bars show the mean over runs, whiskers the 95% interval, cut at 0. A cell whose figure the analysis
could not make (the peer-to-peer lines left out of a run too big to hold, D455) shows no bar rather than a 0.
"""

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import analyze

INK, MUTED, GRID = analyze.INK, analyze.MUTED, analyze.GRID
# Categorical hues in a fixed order: the analysis's four, then three more. A hue follows its series in every figure.
HUES = analyze.SERIES + ["#8a5cd1", "#d6457a", "#5b6b7a"]
# Ordered levels of one measure (p50, p95, p99): one hue, light to dark.
LEVELS = ["#9cc3ef", "#2a78d6", "#123f7a"]
# The cells whose peer-to-peer lines the analysis left out (D455, D456): their P2P and gossip figures are not measured.
P2P_LEFT_OUT = {("ph2fault", "1750"), ("ph2skew", "1000"), ("ph2random", "1000")}
P2P_METRICS = ("gossip_", "p2p_", "peer_updates_")

CELL_NAMES = {
    ("ph2users", "100"): "users 100",
    ("ph2users", "1000"): "users 1,000",
    ("ph2users", "5000"): "users 5,000",
    ("ph2offline", "0"): "offline 0%",
    ("ph2offline", "10"): "offline 10%",
    ("ph2offline", "30"): "offline 30%",
    ("ph2conflict", "0ms"): "conflict 0 ms",
    ("ph2conflict", "500ms"): "conflict 500 ms",
    ("ph2conflict", "2000ms"): "conflict 2 s",
    ("ph2fault", "100"): "failure, 100",
    ("ph2fault", "1000"): "failure, 1,000",
    ("ph2fault", "1750"): "failure, 1,750",
    ("ph2skew", "1000"): "slowed node",
    ("ph2random", "1000"): "elected faults",
}
SERIES_CELLS = [c for c in CELL_NAMES if c[0] in ("ph2users", "ph2offline", "ph2conflict")]
ALL_CELLS = list(CELL_NAMES)


RUNS = Path(__file__).resolve().parent.parent / "runs"


def measured_s(cell):
    """A cell's measured seconds a run, from its first run's record: 120 under the full profile, 300 for a hold."""
    record = RUNS / cell[0] / cell[1] / "run-1" / "run.json"
    try:
        return float(json.loads(record.read_text(encoding="utf-8"))["measured_s"])
    except (OSError, KeyError, ValueError):
        return 120.0


def read_summary(path):
    """{(experiment, cell): {metric: (mean, half, runs)}} from summary.csv."""
    summary = defaultdict(dict)
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            def number(text):
                try:
                    return float(text)
                except ValueError:
                    return math.nan
            summary[(row["experiment"], row["cell"])][row["metric"]] = (
                number(row["mean"]), number(row["ci95_half_width"]), int(row["runs"] or 0))
    return summary


def value(summary, cell, metric, scale=1.0):
    """(mean, half) of one cell's metric, scaled, or (nan, 0) if the cell lacks it or the analysis left it out."""
    if cell in P2P_LEFT_OUT and metric.startswith(P2P_METRICS):
        return math.nan, 0.0
    mean, half, _ = summary.get(cell, {}).get(metric, (math.nan, math.nan, 0))
    return mean * scale, (0.0 if math.isnan(half) else half * scale)


def whiskers(means, halves):
    """Asymmetric whiskers cut at 0, so an interval wider than its mean never draws below the axis."""
    low = [min(h, m) if not math.isnan(m) else 0 for m, h in zip(means, halves)]
    return [low, [h if not math.isnan(m) else 0 for m, h in zip(means, halves)]]


def legend_above(ax, title, entries, columns=3):
    """The legend in rows between the title and the plot, so it never covers a mark."""
    rows = math.ceil(entries / columns)
    ax.legend(frameon=False, fontsize=7.5, ncol=columns, loc="lower left", bbox_to_anchor=(0, 1.0),
              borderaxespad=0.3, handlelength=1.2, columnspacing=1.0)
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=6 + 12 * rows)


def grouped(ax, labels, series, title, ylabel, log=False, legend=True):
    """Bars per label, one per series of (name, means, halves, colour)."""
    n = len(series)
    width = 0.8 / n
    for i, (name, means, halves, colour) in enumerate(series):
        xs = [j + (i - (n - 1) / 2) * width for j in range(len(labels))]
        shown = [0 if math.isnan(m) else m for m in means]
        ax.bar(xs, shown, width=width * 0.92, color=colour, label=name, edgecolor="white", linewidth=0.6,
               yerr=whiskers(means, halves), error_kw={"elinewidth": 0.8, "capsize": 1.5, "ecolor": MUTED})
    ax.set_xticks(range(len(labels)), labels, rotation=30, ha="right")
    if log:
        ax.set_yscale("log")
        ax.minorticks_off()
    else:
        ax.set_ylim(bottom=0)
    analyze.style(ax, title, "", ylabel)
    if legend and n > 1:
        legend_above(ax, title, n, columns=2 if n == 4 else 3)


def stacked(ax, labels, parts, title, xlabel, notes=None, horizontal=True):
    """One bar per label, split into parts of (name, values, colour), with a white gap between segments."""
    left = [0.0] * len(labels)
    for name, values, colour in parts:
        values = [0 if math.isnan(v) else v for v in values]
        if horizontal:
            ax.barh(range(len(labels)), values, left=left, color=colour, label=name, edgecolor="white", linewidth=1)
        else:
            ax.bar(range(len(labels)), values, bottom=left, color=colour, label=name, edgecolor="white",
                   linewidth=1)
        left = [a + b for a, b in zip(left, values)]
    if horizontal:
        ax.set_yticks(range(len(labels)), labels)
        ax.invert_yaxis()
        ax.grid(axis="x", color=GRID, linewidth=0.8)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.set_axisbelow(True)
        ax.tick_params(colors=MUTED, labelsize=8, length=0)
        ax.set_title(title, loc="left", fontsize=11, color=INK)
        ax.set_xlabel(xlabel, color=MUTED, fontsize=9)
        if notes:
            for i, (total, note) in enumerate(zip(left, notes)):
                ax.text(total * 1.01, i, note, va="center", fontsize=7.5, color=INK)
    else:
        ax.set_xticks(range(len(labels)), labels, rotation=30, ha="right")
        analyze.style(ax, title, "", xlabel)
    return left


def figure_operations(plt, summary, out):
    """What the cloud answers: each cell's operations a second, split by kind, as shares, with the total."""
    kinds = [kind for kind, _ in analyze.CLOUD_OPERATIONS]
    cells = [c for c in ALL_CELLS if "cloud_ops_per_s" in summary.get(c, {})]
    totals = [value(summary, c, "cloud_ops_per_s")[0] for c in cells]
    parts = []
    for kind, colour in zip(kinds, HUES):
        shares = [value(summary, c, f"cloud_ops_{kind}_per_s")[0] / t * 100 for c, t in zip(cells, totals)]
        parts.append((kind, shares, colour))
    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    stacked(ax, [CELL_NAMES[c] for c in cells], parts, "Operations the cloud answered, by kind",
            "% of the cell's operations", notes=[f"{t:,.0f}/s" for t in totals])
    ax.set_xlim(0, 118)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.legend(frameon=False, fontsize=7.5, ncol=4, loc="upper center", bbox_to_anchor=(0.45, -0.1))
    fig.tight_layout()
    fig.savefig(out / "ph2_operations_mix.png", dpi=170)
    plt.close(fig)


def figure_latency(plt, summary, out):
    """Every operation's latency at the three loads: p50, p95 and p99 on one log scale."""
    ops = [("report", "", "p{}_ms"), ("discovery", "client", "discover_client_p{}_ms"),
           ("discovery", "node", "discover_node_p{}_ms"), ("registration", "", "presence_register_p{}_ms"),
           ("renewal", "", "presence_renew_p{}_ms"), ("offer", "", "offer_p{}_ms"), ("claim", "", "claim_p{}_ms"),
           ("commit", "", "commit_p{}_ms"), ("P2P round trip", "", "p2p_latency_p{}_ms"),
           ("presence on all", "", "presence_convergence_p{}_ms")]
    labels = [f"{name}, {where}" if where else name for name, where, _ in ops]
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 4.3), sharey=True)
    for ax, per_pc in zip(axes, ("100", "1000", "5000")):
        cell = ("ph2users", per_pc)
        series = []
        for level, colour in zip((50, 95, 99), LEVELS):
            pairs = [value(summary, cell, pattern.format(level)) for _, _, pattern in ops]
            series.append((f"p{level}", [m for m, _ in pairs], [h for _, h in pairs], colour))
        grouped(ax, labels, series, f"{int(per_pc):,} users per client PC", "ms, log scale" if per_pc == "100" else "",
                log=True)
        ax.tick_params(axis="x", labelsize=7)
    fig.tight_layout()
    fig.savefig(out / "ph2_latency_by_operation.png", dpi=170)
    plt.close(fig)


def figure_gossip(plt, summary, out):
    """How far a zone update travels: the hops it took, how much of the zone it reached, and what that cost."""
    cells = [c for c in SERIES_CELLS + [("ph2fault", "100"), ("ph2fault", "1000")]]
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 4.1))
    ax = axes[0]
    for (cell, colour) in zip([("ph2users", "100"), ("ph2users", "1000"), ("ph2users", "5000"),
                               ("ph2offline", "30")], HUES):
        shares = [value(summary, cell, f"gossip_hops_{h}_share", 100)[0] for h in range(8)]
        ax.plot(range(8), shares, marker="o", markersize=4, linewidth=1.8, color=colour, label=CELL_NAMES[cell])
    ax.set_xticks(range(8))
    ax.set_ylim(bottom=0)
    analyze.style(ax, "Hops a new copy took", "hops from the origin", "% of new copies")
    legend_above(ax, "Hops a new copy took", 4, columns=2)
    labels = [CELL_NAMES[c] for c in cells]
    pairs = [value(summary, c, "gossip_coverage_share", 100) for c in cells]
    full = [value(summary, c, "gossip_full_coverage_share", 100) for c in cells]
    grouped(axes[1], labels, [("zone reached", [m for m, _ in pairs], [h for _, h in pairs], HUES[0]),
                              ("whole zone reached", [m for m, _ in full], [h for _, h in full], HUES[1])],
            "Share of the zone's programs reached", "%")
    dup = [value(summary, c, "gossip_duplicates_per_new") for c in cells]
    sends = [value(summary, c, "gossip_sends_per_update", 0.1) for c in cells]
    grouped(axes[2], labels, [("duplicates per new copy", [m for m, _ in dup], [h for _, h in dup], HUES[2]),
                              ("sends per update ÷ 10", [m for m, _ in sends], [h for _, h in sends], HUES[3])],
            "What a zone update costs", "copies")
    fig.tight_layout()
    fig.savefig(out / "ph2_gossip.png", dpi=170)
    plt.close(fig)


MESSAGE_KINDS = (("bids (election)", "msgs_bid_per_req"), ("log rounds", "msgs_raft_append_per_req"),
                 ("peer heartbeats", "msgs_peer_heartbeat_per_req"), ("client replies", "msgs_client_reply_per_req"),
                 ("reads", "msgs_read_index_per_req"), ("fault election", "msgs_fault_bid_per_req"),
                 ("other", None))


def figure_messages(plt, summary, out):
    """Node messages a report costs, by kind, and how often an election round runs."""
    cells = [c for c in ALL_CELLS if not math.isnan(value(summary, c, "msgs_all_per_req")[0])]
    parts = []
    for (name, metric), colour in zip(MESSAGE_KINDS, HUES):
        if metric is None:
            named = [sum(value(summary, c, m)[0] for _, m in MESSAGE_KINDS if m) for c in cells]
            values = [max(0.0, value(summary, c, "msgs_all_per_req")[0] - n) for c, n in zip(cells, named)]
        else:
            values = [value(summary, c, metric)[0] for c in cells]
        parts.append((name, values, colour))
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw={"width_ratios": [1.5, 1]})
    totals = [value(summary, c, "msgs_all_per_req")[0] for c in cells]
    stacked(axes[0], [CELL_NAMES[c] for c in cells], parts, "Node messages per report, by kind", "messages",
            notes=[f"{t:.2f}" for t in totals])
    axes[0].legend(frameon=False, fontsize=7.5, ncol=4, loc="upper center", bbox_to_anchor=(0.45, -0.12))
    rounds = [value(summary, c, "bid_rounds", 1 / measured_s(c)) for c in cells]
    windows = [value(summary, c, "bid_window_mean_ms") for c in cells]
    grouped(axes[1], [CELL_NAMES[c] for c in cells],
            [("election rounds a second", [m for m, _ in rounds], [h for _, h in rounds], HUES[0])],
            "Election rounds a second", "rounds/s")
    del windows  # 20.9 ms in every cell whose bids were kept: said in the caption
    fig.tight_layout()
    fig.savefig(out / "ph2_messages.png", dpi=170)
    plt.close(fig)


def figure_load_share(plt, summary, out):
    """Which node planned the work in each cell, with Jain's fairness index."""
    cells = [c for c in ALL_CELLS if not math.isnan(value(summary, c, "share_node_1")[0])]
    parts = [(f"node {n}", [value(summary, c, f"share_node_{n}", 100)[0] for c in cells], HUES[n - 1])
             for n in (1, 2, 3)]
    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    stacked(ax, [CELL_NAMES[c] for c in cells], parts, "Share of reports each node planned", "% of reports",
            notes=[f"Jain {value(summary, c, 'fairness_jain')[0]:.2f}" for c in cells])
    ax.set_xlim(0, 122)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.legend(frameon=False, fontsize=7.5, ncol=3, loc="upper center", bbox_to_anchor=(0.45, -0.1))
    fig.tight_layout()
    fig.savefig(out / "ph2_load_share.png", dpi=170)
    plt.close(fig)


def figure_failover(plt, summary, out):
    """A server failure at three loads, and the elected faults: detection, recovery, and the clients' view."""
    cells = [("ph2fault", "100"), ("ph2fault", "1000"), ("ph2fault", "1750"), ("ph2random", "1000")]
    labels = [CELL_NAMES[c] for c in cells]
    fig, axes = plt.subplots(1, 3, figsize=(11, 4.2))
    det = [value(summary, c, "detection_mean_ms") for c in cells]
    rec = [value(summary, c, "recovery_mean_ms") for c in cells]
    grouped(axes[0], labels, [("detected", [m for m, _ in det], [h for _, h in det], HUES[0]),
                              ("recovered", [m for m, _ in rec], [h for _, h in rec], HUES[1])],
            "Failure detected and recovered", "ms")
    phases = (("before", HUES[0]), ("during", HUES[1]), ("after", HUES[2]))
    for ax, (metric, title, unit) in zip(axes[1:], (("p99_ms", "Report latency p99 by phase", "ms"),
                                                  ("rps", "Reports answered by phase", "a second"))):
        series = []
        for phase, colour in phases:
            pairs = [value(summary, c, f"{phase}_{metric}") for c in cells]
            series.append((phase, [m for m, _ in pairs], [h for _, h in pairs], colour))
        grouped(ax, labels, series, title, unit)
    fig.tight_layout()
    fig.savefig(out / "ph2_failover.png", dpi=170)
    plt.close(fig)


def figure_offline(plt, summary, out):
    """Outages: the reports waiting on disk, what happened to the updates held for an absent peer, and the delay."""
    cells = [("ph2offline", "0"), ("ph2offline", "10"), ("ph2offline", "30")]
    labels = [CELL_NAMES[c] for c in cells]
    fig, axes = plt.subplots(1, 3, figsize=(11, 4.2))
    outbox = [("queued", "outbox_queued"), ("answered", "outbox_answered"), ("expired", "outbox_expired")]
    series = []
    for (name, metric), colour in zip(outbox, HUES):
        pairs = [value(summary, c, metric) for c in cells]
        series.append((name, [m for m, _ in pairs], [h for _, h in pairs], colour))
    grouped(axes[0], labels, series, "Reports made offline", "per run")
    fates = [("delivered later", "peer_updates_forwarded"), ("too old", "peer_updates_dropped_age"),
             ("over the limit", "peer_updates_dropped_limit"), ("obsolete", "peer_updates_dropped_obsolete"),
             ("refused", "peer_updates_dropped_refused")]
    parts = [(name, [value(summary, c, metric, 1e-3)[0] for c in cells], colour)
             for (name, metric), colour in zip(fates, HUES)]
    stacked(axes[1], labels, parts, "Updates held for an absent peer", "thousands per run", horizontal=False)
    legend_above(axes[1], "Updates held for an absent peer", len(parts))
    series = []
    for level, colour in zip((50, 95, 99), LEVELS):
        pairs = [value(summary, c, f"reconcile_p{level}_ms", 1e-3) for c in cells]
        series.append((f"p{level}", [m for m, _ in pairs], [h for _, h in pairs], colour))
    grouped(axes[2], labels, series, "Reconciliation delay", "s")
    fig.tight_layout()
    fig.savefig(out / "ph2_offline.png", dpi=170)
    plt.close(fig)


def figure_claims(plt, summary, out):
    """Claims: what each claim got, how long it took, and how the reconciliation entries ended."""
    cells = [("ph2conflict", "0ms"), ("ph2conflict", "500ms"), ("ph2conflict", "2000ms"), ("ph2offline", "10"),
             ("ph2offline", "30")]
    labels = [CELL_NAMES[c] for c in cells]
    fig, axes = plt.subplots(1, 3, figsize=(11, 4.2))
    outcomes = [("granted", "claim_claimed"), ("refused", "claim_refused"), ("to reconciliation", "claim_reconciling")]
    totals = [sum(value(summary, c, m)[0] for _, m in outcomes) for c in cells]
    parts = [(name, [value(summary, c, m)[0] / t * 1000 if t else math.nan for c, t in zip(cells, totals)], colour)
             for (name, m), colour in zip(outcomes, HUES)]
    stacked(axes[0], labels, parts, "What a claim got", "per 1,000 claims", horizontal=False)
    legend_above(axes[0], "What a claim got", len(parts))
    series = []
    for level, colour in zip((50, 95, 99), LEVELS):
        pairs = [value(summary, c, f"claim_p{level}_ms") for c in cells]
        series.append((f"p{level}", [m for m, _ in pairs], [h for _, h in pairs], colour))
    grouped(axes[1], labels, series, "Claim latency at the proposing node", "ms")
    ends = [("settled by a release", "reconciliation_by_release"), ("resolved by the owner", "reconciliation_by_owner"),
            ("still open at the end", "claims_reconciling_at_end")]
    series = []
    for (name, metric), colour in zip(ends, HUES):
        pairs = [value(summary, c, metric) for c in cells]
        series.append((name, [m for m, _ in pairs], [h for _, h in pairs], colour))
    grouped(axes[2], labels, series, "Reconciliation entries", "per run")
    fig.tight_layout()
    fig.savefig(out / "ph2_claims.png", dpi=170)
    plt.close(fig)


def figure_presence(plt, summary, out):
    """The directory as the users grow: write and read latency, convergence, and its size."""
    cells = [("ph2users", "100"), ("ph2users", "1000"), ("ph2users", "5000")]
    labels = [CELL_NAMES[c] for c in cells]
    fig, axes = plt.subplots(1, 3, figsize=(11, 4.2))
    for ax, (title, metrics) in zip(axes[:2], (
            ("Directory writes, p50 and p99", (("register", "presence_register_p{}_ms"),
                                               ("renew", "presence_renew_p{}_ms"))),
            ("Reads and convergence, p50 and p99", (("discovery at the client", "discover_client_p{}_ms"),
                                                    ("on all three nodes", "presence_convergence_p{}_ms"))))):
        series = []
        for (name, pattern), colours in zip(metrics, ((HUES[0], "#123f7a"), (HUES[1], "#8a3412"))):
            for level, colour in zip((50, 99), colours):
                pairs = [value(summary, c, pattern.format(level)) for c in cells]
                series.append((f"{name}, p{level}", [m for m, _ in pairs], [h for _, h in pairs], colour))
        grouped(ax, labels, series, title, "ms")
    records = [value(summary, c, "directory_records_max", 1e-3) for c in cells]
    expired = [value(summary, c, "directory_expired", 1e-3) for c in cells]
    grouped(axes[2], labels, [("records at most", [m for m, _ in records], [h for _, h in records], HUES[2]),
                              ("expired in a run", [m for m, _ in expired], [h for _, h in expired], HUES[3])],
            "Directory size", "thousands")
    fig.tight_layout()
    fig.savefig(out / "ph2_presence.png", dpi=170)
    plt.close(fig)


# The node and client PCs' resources along the users cells and the stress sweeps, by users per client PC.
RESOURCE_PANELS = (("Node CPU", "cores, mean", "cpu_cores_mean", 1), ("Node memory", "MB, peak", "rss_mb_max", 1),
                   ("Node network", "MB/s, mean", "net_bytes_per_s_mean", 1e-6), ("Planner queue", "jobs, peak",
                                                                                    "queued_max", 1),
                   ("Client PC CPU", "% busy, p95", "client_pc_cpu_busy_p95", 100))


def figure_resources(plt, summary, out):
    fig, axes = plt.subplots(1, len(RESOURCE_PANELS), figsize=(13, 3.3))
    for ax, (title, unit, metric, scale) in zip(axes, RESOURCE_PANELS):
        for (experiments, label), colour in zip(analyze.STRESS_SWEEPS, HUES):
            points = analyze.sweep_series(summary, experiments, metric)
            if not points:
                continue
            x, y, err = zip(*points)
            y = [v * scale for v in y]
            ax.plot(x, y, marker="o", markersize=3.5, linewidth=1.6, color=colour, label=label)
        ax.set_xscale("log")
        ax.set_ylim(bottom=0)
        analyze.style(ax, title, "users per client PC", unit)
    handles, names = axes[0].get_legend_handles_labels()
    fig.legend(handles, names, frameon=False, fontsize=8, ncol=4, loc="lower center")
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(out / "ph2_resources.png", dpi=170)
    plt.close(fig)


FIGURES = (figure_operations, figure_latency, figure_gossip, figure_messages, figure_load_share, figure_failover,
           figure_offline, figure_claims, figure_presence, figure_resources)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--summary", type=Path, default=Path("analysis/out/phase2/summary.csv"))
    parser.add_argument("--out", type=Path, default=Path("docs/report/phase2/figures"))
    args = parser.parse_args()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    summary = read_summary(args.summary)
    args.out.mkdir(parents=True, exist_ok=True)
    for draw in FIGURES:
        draw(plt, summary, args.out)
        print(f"drew {draw.__name__[len('figure_'):]}")


if __name__ == "__main__":
    main()
