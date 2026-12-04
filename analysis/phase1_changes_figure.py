"""The Phase 2 report's map of the Phase 1 architecture: which parts Phase 2 left as they were, which it extended, and
what it added inside them (D459).

    python3 analysis/phase1_changes_figure.py [--out docs/report/phase2/figures/ph2_phase1_changes.png]

The parts and their status come from comparing every Phase 1 source file at the Phase 1 build with the final Phase 2
build: a part is unchanged when its files are byte-identical, extended when they gained cases, fields or calls, and new
when it did not exist in Phase 1. The lists are written out here, so the figure needs no repository history to draw.
"""

import argparse
from pathlib import Path

import analyze

INK, MUTED, GRID = analyze.INK, analyze.MUTED, analyze.GRID
STATUS = {
    "unchanged": ("#f2f1ee", "#a8a6a0", "Unchanged: the same code as in Phase 1"),
    "extended": ("#dbe8f8", analyze.SERIES[0], "Extended: new cases, fields or calls; the Phase 1 behaviour kept"),
    "new": ("#d6f1e6", analyze.SERIES[2], "New in Phase 2, held by a Phase 1 part"),
}

# (title, detail, status) per box, top to bottom, in two columns.
NODE = [
    ("Shared log: rotating rounds, and Raft", "the same protocols; the new commands ride\nin the same batches", "extended"),
    ("State machine", "8 new commands; 3 state machines on one log;\nreplicated time from the proposer's clock", "extended"),
    ("Presence directory", "users, zones, roles, leases, peer addresses", "new"),
    ("Claims state", "offers, claims, fencing tokens, reconciliation", "new"),
    ("Phase 2 rows of the responder table", "volunteers and offer units, from ID 2^31", "new"),
    ("Client port", "8 more calls; the fault gate covers them", "extended"),
    ("Who proposes a presence or claims write", "hash of the user or resource over the view", "new"),
    ("Incident service and planner", "free list adds Phase 2 rows; a person\ncounts once; a lone node plans with them", "extended"),
    ("Bidding election and load score", "", "unchanged"),
    ("Worker pool and planning work", "", "unchanged"),
    ("Failure detection, takeover, group view", "", "unchanged"),
    ("Fault election, rejoin, catch-up, release", "", "unchanged"),
    ("Node-to-node messages and transport", "", "unchanged"),
]
CLIENT = [
    ("Client middleware: one submit call", "submit or queue; fails at once offline;\npublishes each committed answer to its zone", "extended"),
    ("Offline switch and report outbox", "a gate on every socket; reports kept on disk\nunder their IDs and resent on return", "new"),
    ("Presence agent", "join, renew at a third of the lease, discover;\nthe report path's retries and budget", "new"),
    ("Peer endpoint and peer link", "listens on a UDP port; 3 tries of 500 ms", "new"),
    ("Zone gossip", "fan-out 3, hop limit 7, duplicates dropped", "new"),
    ("Held updates and claims outbox", "store and forward for absent peers;\nclaims made offline, resent as speculative", "new"),
    ("Datagram end and remote calls", "the same adapter, now with an offline gate", "extended"),
    ("Retry schedule, first answer wins, 3 unicasts", "", "unchanged"),
]


def boxes(ax, x, width, top, items, gap=0.13):
    """Draw one column of boxes from `top` down; returns the bottom."""
    from matplotlib.patches import FancyBboxPatch
    y = top
    for title, detail, status in items:
        lines = detail.count("\n") + 1 if detail else 0
        height = 0.44 + 0.25 * lines if detail else 0.36
        fill, edge, _ = STATUS[status]
        ax.add_patch(FancyBboxPatch((x, y - height), width, height, boxstyle="round,pad=0,rounding_size=0.1",
                                    facecolor=fill, edgecolor=edge, linewidth=1.4 if status != "unchanged" else 0.9))
        if detail:
            ax.text(x + 0.16, y - 0.22, title, fontsize=8.6, color=INK, weight="bold", va="center")
            ax.text(x + 0.16, y - 0.38, detail, fontsize=7.4, color=MUTED, va="top", linespacing=1.3)
        else:
            ax.text(x + 0.16, y - height / 2, title, fontsize=8.4, color=MUTED, va="center")
        y -= height + gap
    return y


def draw(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    fig, ax = plt.subplots(figsize=(11.5, 8.2))
    top = 10.0
    ax.text(0.1, top + 0.22, "Each cloud node", fontsize=11, color=INK, weight="bold")
    ax.text(6.1, top + 0.22, "Each program on a client PC", fontsize=11, color=INK, weight="bold")
    bottom = min(boxes(ax, 0.1, 5.6, top, NODE), boxes(ax, 6.1, 5.3, top, CLIENT))
    ax.set_xlim(0, 11.5)
    ax.set_ylim(bottom, top + 0.95)
    ax.axis("off")
    handles = [Patch(facecolor=fill, edgecolor=edge, label=label) for fill, edge, label in STATUS.values()]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 1.0), ncol=3, frameon=False, fontsize=8,
              handlelength=1.4, columnspacing=1.2, borderaxespad=0)
    fig.tight_layout(pad=0.4)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=170)
    plt.close(fig)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=Path("docs/report/phase2/figures/ph2_phase1_changes.png"))
    args = parser.parse_args()
    print(f"drew {draw(args.out)}")


if __name__ == "__main__":
    main()
