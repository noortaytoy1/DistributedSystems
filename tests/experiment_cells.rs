//! Every experiment cell must be a valid config, and the profiles must hold the agreed cells (D63).
#![allow(clippy::unwrap_used)]

use std::collections::BTreeSet;
use std::path::Path;

use rescuemesh::config::Config;

const BASE: &str = r#"
[[cluster.nodes]]
id = 1
peer_addr = "10.0.0.11:7001"
client_addr = "10.0.0.11:8001"

[metrics]
dir = "runs/current"

[storage]
dir = "data/raft"
"#;

fn cells() -> BTreeSet<String> {
    std::fs::read_dir(Path::new(env!("CARGO_MANIFEST_DIR")).join("experiments"))
        .unwrap()
        .map(|entry| entry.unwrap().file_name().into_string().unwrap())
        .filter_map(|name| name.strip_suffix(".toml").map(str::to_string))
        .collect()
}

fn cell_text(cell: &str) -> String {
    let path = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("experiments")
        .join(format!("{cell}.toml"));
    std::fs::read_to_string(path).unwrap()
}

#[test]
fn every_cell_is_a_valid_config_with_a_run_line() {
    let cells = cells();
    assert_eq!(
        cells.len(),
        95,
        "44 cells in the full profile (34 from Phase 1, 10 from Phase 2), the 29 of the Phase 2 stress sweeps, 4 extra Phase 2 cells and the 18 of the parameter sweeps"
    );
    for cell in &cells {
        let text = cell_text(cell);
        assert!(text.starts_with("# run:"), "{cell} has no run line");
        // The runner adds the nodes, metrics and storage, exactly as here.
        Config::from_toml(&format!("{BASE}{text}"))
            .unwrap_or_else(|e| panic!("{cell} is not a valid config: {e}"));
    }
}

/// The code's default is on, and a leader change in a run would make it differ from the runs it is
/// compared with. Only the cell that tests it may turn it on (D218).
#[test]
fn a_busy_leader_stays_leader_in_every_cell_but_the_one_that_tests_it() {
    for cell in cells() {
        let config = Config::from_toml(&format!("{BASE}{}", cell_text(&cell))).unwrap();
        let ratio = config.policy.leader_overload_ratio;
        if cell == "e8-step-aside" {
            assert!(ratio > 0, "{cell} tests it, so it must be on");
        } else {
            assert_eq!(ratio, 0, "{cell} must keep the leader where it is");
        }
    }
}

/// The configs people run by hand have it on, with the defaults D218 argues for.
#[test]
fn a_busy_leader_steps_aside_in_the_configs_people_run_by_hand() {
    for file in ["config/local.toml", "config/lab.example.toml"] {
        let path = Path::new(env!("CARGO_MANIFEST_DIR")).join(file);
        let config = Config::from_toml(&std::fs::read_to_string(path).unwrap()).unwrap();
        assert_eq!(config.policy.leader_overload_ratio, 3, "{file}");
        assert_eq!(config.policy.leader_overload_for_ms, 5_000, "{file}");
        assert_eq!(config.policy.leader_overload_cooldown_ms, 60_000, "{file}");
    }
}

/// The sweep below this load keeps D129's pool, so a figure must say where the pool changes.
#[test]
fn the_top_e1_cells_have_responders_for_their_load() {
    let responders = |cell: &str| {
        Config::from_toml(&format!("{BASE}{}", cell_text(cell)))
            .unwrap()
            .campus
            .responders
    };
    for users in [1000, 3000] {
        for policy in ["bidding", "leader"] {
            assert_eq!(responders(&format!("e1-{users}-{policy}")), 3000);
        }
    }
    for users in [30, 100, 300] {
        for policy in ["bidding", "leader"] {
            assert_eq!(responders(&format!("e1-{users}-{policy}")), 300);
        }
    }
}

#[test]
fn the_quick_profile_is_fifteen_cells_of_the_full_one() {
    let list = std::fs::read_to_string(
        Path::new(env!("CARGO_MANIFEST_DIR")).join("experiments/quick.list"),
    )
    .unwrap();
    let quick: BTreeSet<String> = list.lines().map(str::to_string).collect();
    assert_eq!(quick.len(), 15);
    assert!(quick.is_subset(&cells()), "{quick:?}");
    // First, so a bug in the fault election costs one cell's time and not the whole list's (D162).
    assert_eq!(list.lines().next(), Some("ft8-random-faults"));
}

/// The Phase 2 cells: the lifecycle on, users per client PC, the three sweeps and the server failure
/// (D434, D446, D452). Phase 1's cells keep the lifecycle off, so they repeat unchanged.
#[test]
fn the_phase2_list_holds_the_three_sweeps_and_only_they_run_the_lifecycle() {
    let text = std::fs::read_to_string(
        Path::new(env!("CARGO_MANIFEST_DIR")).join("experiments/phase2.list"),
    )
    .unwrap();
    let phase2: Vec<&str> = text.lines().collect();
    assert_eq!(phase2.len(), 10);
    let stress = stress_cells();
    let extra = list("experiments/phase2-extra.list");
    let sweeps = list("experiments/phase2-sweeps.list");
    let config = |cell: &str| Config::from_toml(&format!("{BASE}{}", cell_text(cell))).unwrap();
    let run_value = |cell: &str, key: &str| -> Option<u64> {
        let text = cell_text(cell);
        let line = text.lines().next().unwrap().strip_prefix("# run:").unwrap();
        line.split_whitespace().find_map(|kv| {
            kv.strip_prefix(&format!("{key}="))
                .map(|v| v.parse().unwrap())
        })
    };
    for cell in cells() {
        let w = config(&cell).workload;
        assert_eq!(
            w.lifecycle,
            phase2.contains(&cell.as_str())
                || stress.contains(&cell)
                || extra.contains(&cell)
                || sweeps.contains(&cell),
            "{cell}: the lifecycle runs in the Phase 2 cells, the stress steps, the extra cells and the sweeps only"
        );
    }
    for cell in &phase2 {
        assert!(
            run_value(cell, "users").is_none(),
            "{cell} names users per PC"
        );
        assert!(
            run_value(cell, "think_ms").unwrap() > 0,
            "{cell}: the lifecycle needs a think time"
        );
    }
    for per_pc in [100, 1000, 5000] {
        assert_eq!(
            run_value(&format!("ph2users-{per_pc}"), "users_per_pc"),
            Some(per_pc)
        );
    }
    for share in [0, 10, 30] {
        let cell = format!("ph2offline-{share}");
        assert_eq!(run_value(&cell, "users_per_pc"), Some(1000));
        let w = config(&cell).workload;
        assert_eq!(u64::from(w.offline_chance_per_min_percent), share);
        assert_eq!(w.claim_delay_ms, 0);
    }
    for delay in [0, 500, 2000] {
        let cell = format!("ph2conflict-{delay}ms");
        assert_eq!(run_value(&cell, "users_per_pc"), Some(1000));
        let w = config(&cell).workload;
        assert_eq!(w.claim_delay_ms, delay);
        assert_eq!(w.offline_chance_per_min_percent, 0);
    }
    // The server failure: the users cell at 1,000 per PC, with one node silenced mid-run (D452).
    let fault = "ph2fault-1000";
    assert_eq!(run_value(fault, "users_per_pc"), Some(1000));
    assert_eq!(run_value(fault, "silence_ms"), Some(20000));
    assert!(
        cell_text(fault)
            .starts_with("# run: users_per_pc=1000 think_ms=1000 pattern=random victim=leader ")
    );
    assert_eq!(
        cell_text(fault).lines().skip(3).collect::<Vec<_>>(),
        cell_text("ph2users-1000")
            .lines()
            .skip(2)
            .collect::<Vec<_>>(),
        "the same cell as ph2users-1000 but for the fault"
    );
}

fn list(file: &str) -> Vec<String> {
    std::fs::read_to_string(Path::new(env!("CARGO_MANIFEST_DIR")).join(file))
        .unwrap()
        .lines()
        .map(str::to_string)
        .collect()
}

fn stress_cells() -> Vec<String> {
    list("experiments/phase2-stress.list")
}

/// A cell's lines after its first `skip` (the run line and its comment), without the lines of one `[section]`.
fn body_without(cell: &str, skip: usize, section: &str) -> Vec<String> {
    let mut inside = false;
    let mut out = Vec::new();
    for line in cell_text(cell).lines().skip(skip) {
        if line.starts_with('[') {
            inside = line == section;
        }
        if !inside {
            out.push(line.to_string());
        }
    }
    out
}

/// The spec's measurements the series left without Phase 2 on (D456): each extra cell is its base cell with one change.
#[test]
fn each_extra_cell_is_its_base_cell_with_one_change() {
    let extra = list("experiments/phase2-extra.list");
    assert_eq!(
        extra,
        [
            "ph2fault-100",
            "ph2fault-1750",
            "ph2skew-1000",
            "ph2random-1000"
        ]
    );
    let config = |cell: &str| Config::from_toml(&format!("{BASE}{}", cell_text(cell))).unwrap();
    // A server failure at two more loads: ph2fault-1000 with only its users changed.
    for per_pc in [100, 1750] {
        let cell = format!("ph2fault-{per_pc}");
        assert_eq!(
            cell_text(&cell).lines().next().unwrap(),
            format!(
                "# run: users_per_pc={per_pc} think_ms=1000 pattern=random victim=leader silence_ms=20000"
            )
        );
        assert_eq!(
            body_without(&cell, 3, ""),
            body_without("ph2fault-1000", 3, ""),
            "{cell}"
        );
    }
    // Load imbalance: ph2users-1000 with node 1's planning 5 times as slow, as Phase 1's skew cells.
    assert_eq!(
        cell_text("ph2skew-1000").lines().next().unwrap(),
        "# run: users_per_pc=1000 think_ms=1000 pattern=random skew_work=5000"
    );
    assert!(
        cell_text("e2e6-skew-expected-wait")
            .starts_with("# run: users=300 think_ms=1000 skew_work=5000")
    );
    assert_eq!(
        body_without("ph2skew-1000", 3, ""),
        body_without("ph2users-1000", 2, "")
    );
    // The periodic elected faults: ph2users-1000 with ft8-random-faults' fault election.
    assert_eq!(
        body_without("ph2random-1000", 3, "[faults]"),
        body_without("ph2users-1000", 2, "[faults]")
    );
    let (faults, ft8) = (
        config("ph2random-1000").faults,
        config("ft8-random-faults").faults,
    );
    assert!(faults.enabled);
    assert_eq!(
        (faults.interval_min_ms, faults.interval_max_ms),
        (ft8.interval_min_ms, ft8.interval_max_ms)
    );
    assert_eq!(
        (faults.silence_min_ms, faults.silence_max_ms),
        (ft8.silence_min_ms, ft8.silence_max_ms)
    );
    assert_eq!(faults.silence_max_ms, 20_000, "the spec's up to 20 s");
}

/// A cell's lines as `body_without` gives them, without the blank lines at the end.
fn trimmed(mut lines: Vec<String>) -> Vec<String> {
    while lines.last().is_some_and(|l| l.is_empty()) {
        lines.pop();
    }
    lines
}

/// The parameter sweeps (D457): each cell is `ph2users-1000` or `ph2offline-30` with one setting changed, so a sweep
/// differs from its base cell by that setting alone. Each sweep's baseline, run in the same session on the same six
/// PCs, is the cell with the series' value: `ph2fanout-3` for the gossip, lease and programs sweeps, `ph2outage-20000`
/// for retries.
#[test]
fn each_sweep_cell_is_its_base_cell_with_one_setting_changed() {
    let sweeps = list("experiments/phase2-sweeps.list");
    let config = |cell: &str| Config::from_toml(&format!("{BASE}{}", cell_text(cell))).unwrap();
    let run_line = "# run: users_per_pc=1000 think_ms=1000 pattern=random";
    let mut seen = 0;
    for (prefix, base, section) in [
        ("ph2fanout-", "ph2users-1000", "[gossip]"),
        ("ph2hops-", "ph2users-1000", "[gossip]"),
        ("ph2lease-", "ph2users-1000", "[presence]"),
        ("ph2procs-", "ph2users-1000", ""),
        ("ph2outage-", "ph2offline-30", "[workload]"),
        ("ph2tries-", "ph2offline-30", "[p2p]"),
    ] {
        for cell in sweeps.iter().filter(|c| c.starts_with(prefix)) {
            seen += 1;
            let value: u64 = cell.strip_prefix(prefix).unwrap().parse().unwrap();
            let first = cell_text(cell).lines().next().unwrap().to_string();
            if prefix == "ph2procs-" {
                assert_eq!(first, format!("{run_line} programs={value}"));
            } else {
                assert_eq!(first, run_line, "{cell}");
            }
            assert_eq!(
                trimmed(body_without(cell, 2, section)),
                trimmed(body_without(base, 2, section)),
                "{cell}: only {section} differs from {base}"
            );
            let (c, b) = (config(cell), config(base));
            let gossip = (
                u64::try_from(c.gossip.fanout).unwrap(),
                u64::from(c.gossip.hop_cap),
            );
            let others = (
                c.presence.lease_ms,
                u64::from(c.p2p.tries),
                c.workload.offline_for_ms,
            );
            let (base_gossip, base_others) = (
                (
                    u64::try_from(b.gossip.fanout).unwrap(),
                    u64::from(b.gossip.hop_cap),
                ),
                (
                    b.presence.lease_ms,
                    u64::from(b.p2p.tries),
                    b.workload.offline_for_ms,
                ),
            );
            match prefix {
                "ph2fanout-" => assert_eq!(gossip, (value, base_gossip.1)),
                "ph2hops-" => assert_eq!(gossip, (base_gossip.0, value)),
                _ => assert_eq!(gossip, base_gossip, "{cell}"),
            }
            match prefix {
                "ph2lease-" => assert_eq!(others, (value, base_others.1, base_others.2)),
                "ph2tries-" => assert_eq!(others, (base_others.0, value, base_others.2)),
                "ph2outage-" => assert_eq!(others, (base_others.0, base_others.1, value)),
                _ => assert_eq!(others, base_others, "{cell}"),
            }
            assert_eq!(
                c.workload.offline_chance_per_min_percent,
                b.workload.offline_chance_per_min_percent
            );
        }
    }
    assert_eq!(seen, sweeps.len(), "every listed cell belongs to a sweep");
    for baseline in ["ph2fanout-3", "ph2outage-20000"] {
        assert!(sweeps.contains(&baseline.to_string()), "{baseline}");
    }
}

/// The stress sweeps' steps (D455): `ph2users-1000` with only the users per client PC raised, so a step differs from the
/// users cells by its load alone, and each sweep's 5-minute holds. `ph2pool` also takes Phase 1's stress pool
/// (`scripts/phase1/base-cell.toml`); `ph2tuned` that pool, its responders and its timers; `ph2light` all of those and its
/// planning work, none. The rest stays the Phase 2 cells'.
#[test]
fn each_stress_step_is_the_1000_users_cell_with_only_its_users_raised() {
    let stress = stress_cells();
    assert_eq!(stress.len(), 29);
    let config = |text: &str| Config::from_toml(&format!("{BASE}{text}")).unwrap();
    let users = config(&cell_text("ph2users-1000"));
    let phase1 = config(
        &std::fs::read_to_string(
            Path::new(env!("CARGO_MANIFEST_DIR")).join("scripts/phase1/base-cell.toml"),
        )
        .unwrap(),
    );
    // What a sweep may change: the pool, the responders, the planning work and the timers.
    let changed = [
        "threads =",
        "queue_capacity =",
        "responders =",
        "plan_work =",
    ];
    let body = |cell: &str| {
        body_without(cell, 2, "[timers]")
            .into_iter()
            .filter(|line| !changed.iter().any(|key| line.starts_with(key)))
            .collect::<Vec<_>>()
            .join("\n")
            .trim_end()
            .to_string()
    };
    for cell in &stress {
        let (sweep, step) = cell.split_once('-').unwrap();
        let per_pc: u64 = step.trim_start_matches("hold").parse().unwrap();
        assert!(per_pc > 1000, "{cell}: above the users cell it raises");
        assert_eq!(
            cell_text(cell).lines().next().unwrap(),
            format!("# run: users_per_pc={per_pc} think_ms=1000 pattern=random"),
            "{cell}"
        );
        assert_eq!(
            body(cell),
            body("ph2users-1000"),
            "{cell}: the same cell as ph2users-1000 but for its users and its sweep's settings"
        );
        let c = config(&cell_text(cell));
        let (pool, rest) = match sweep {
            "ph2stress" => (&users, &users),
            "ph2pool" => (&phase1, &users),
            "ph2tuned" | "ph2light" => (&phase1, &phase1),
            _ => panic!("{cell}: a stress cell is ph2stress, ph2pool, ph2tuned or ph2light"),
        };
        assert_eq!(c.workers.threads, pool.workers.threads, "{cell}");
        assert_eq!(
            c.workers.queue_capacity, pool.workers.queue_capacity,
            "{cell}"
        );
        assert_eq!(c.campus.responders, rest.campus.responders, "{cell}");
        let t = (&c.timers, &rest.timers);
        assert_eq!(t.0.raft_heartbeat_ms, t.1.raft_heartbeat_ms, "{cell}");
        assert_eq!(t.0.bid_window_ms, t.1.bid_window_ms, "{cell}");
        assert_eq!(
            t.0.election_timeout_min_ms, t.1.election_timeout_min_ms,
            "{cell}"
        );
        assert_eq!(
            t.0.election_timeout_max_ms, t.1.election_timeout_max_ms,
            "{cell}"
        );
        assert_eq!(
            t.0.takeover_missed_heartbeats, t.1.takeover_missed_heartbeats,
            "{cell}"
        );
        let planning = if sweep == "ph2light" { &phase1 } else { &users };
        assert_eq!(c.workers.plan_work, planning.workers.plan_work, "{cell}");
    }
    assert_eq!(phase1.workers.plan_work, 0, "ph2light has no planning work");
    assert_eq!(
        phase1.timers.takeover_missed_heartbeats, 20,
        "Phase 1's stress cells waited 1 s"
    );
    for hold in [
        "ph2stress-hold1750",
        "ph2pool-hold4500",
        "ph2pool-hold4000",
        "ph2tuned-hold7000",
        "ph2tuned-hold10500",
    ] {
        assert!(stress.contains(&hold.to_string()), "{hold}");
    }
}
