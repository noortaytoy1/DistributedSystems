#!/usr/bin/env python3
"""Quick verdict on one Phase 2 stress step from the programs' own summaries (users-*.out), before any analysis.

    python3 analysis/phase2_stress_check.py runs/ph2stress/2500        -> one line per run and a verdict: clean or fallen
A step is clean when no report gave up, the slowest program's p99 stays under 1 s, and answers keep pace
with the users: at least 95% of 0.4442 reports a second per user, the rate of the 1,000-users cell (D455)."""
import glob
import json
import gzip
import os
import re
import sys

PER_USER = 1332.58 / 3000  # reports a second per user at ph2users-1000

def opener(p):
    return gzip.open(p, "rt") if p.endswith(".gz") else open(p)

def run_stats(d):
    thr = done = gave = retried = 0.0
    p50s, p99s = [], []
    for p in glob.glob(os.path.join(d, "users-*.out*")):
        with opener(p) as f:
            for line in f:
                m = re.match(r"client \d+: done (\d+), gave up (\d+), retried (\d+)", line)
                if m:
                    done += int(m[1]); gave += int(m[2]); retried += int(m[3])
                m = re.match(r"throughput ([\d.]+) req/s", line)
                if m:
                    thr += float(m[1])
                m = re.match(r"latency ms: mean [\d.]+, p50 ([\d.]+), p95 [\d.]+, p99 ([\d.]+)", line)
                if m:
                    p50s.append(float(m[1])); p99s.append(float(m[2]))
    p50s.sort()
    return dict(programs=len(p99s), rps=thr, done=int(done), gave_up=int(gave),
                retried_share=(retried / done if done else 0.0),
                p50_median=(p50s[len(p50s) // 2] if p50s else 0.0), p99_max=max(p99s, default=0.0))

def fell(s, expect, programs=30):
    """Why a run fell, or "" if it held: the step's rule (D455)."""
    if s["programs"] < programs:
        return f"{s['programs']} of {programs} programs reported"
    if s["gave_up"] > 0:
        return f"{s['gave_up']} gave up"
    if s["p99_max"] >= 1000:
        return f"a program's p99 was {s['p99_max']:.0f} ms"
    # STRESS_RULE=peak: the peak rule, raise until the answers stop rising, so a step that only falls behind the users'
    # pace (in a closed loop, latency slows every user) holds; its pace is still printed (D455). It is not Phase 1's
    # rule, which asked for 99% of the offered rate: the pace rule below is the one of that kind (D530).
    if s["rps"] < 0.95 * expect and os.environ.get("STRESS_RULE") != "peak":
        return f"answered {s['rps'] / expect:.1%} of what the users send"
    return ""

def run_shape(run, users_per_pc):
    """(reports a second the users send, programs expected) for one run: from its run.json when it names the users in all
    and the programs, so a run on fewer client PCs is judged by its own; else three client PCs of 10 programs."""
    try:
        with open(os.path.join(run, "run.json")) as f:
            meta = json.load(f)
    except (OSError, ValueError):
        meta = {}
    users = meta.get("users") or users_per_pc * 3
    return PER_USER * users, meta.get("client_programs_expected") or 30

def verdict(cell_dir):
    users = int(re.search(r"(\d+)$", os.path.basename(cell_dir.rstrip("/")))[1])
    runs = sorted(r for r in glob.glob(os.path.join(cell_dir, "run-*")) if os.path.exists(os.path.join(r, "run.json")))
    shapes = [run_shape(r, users) for r in runs]
    stats = [run_stats(r) for r in runs]
    fallen = (not stats) or any(fell(s, e, n) for s, (e, n) in zip(stats, shapes))
    for r, s, (expect, n) in zip(runs, stats, shapes):
        why = fell(s, expect, n)
        print(f"  {os.path.basename(r)}: {s['rps']:7.0f}/s of {expect:5.0f} expected, gave up {s['gave_up']}, "
              f"retried {100*s['retried_share']:.2f}%, p50 {s['p50_median']:.0f} ms, worst p99 {s['p99_max']:.0f} ms, programs {s['programs']}"
              + (f": {why}" if why else f", {s['rps'] / expect:.1%} of the users' pace"))
    print(f"{cell_dir}: {'FALLEN' if fallen else 'clean'}")
    return not fallen

if __name__ == "__main__":
    ok = all([verdict(d) for d in sys.argv[1:]])
    sys.exit(0 if ok else 1)
