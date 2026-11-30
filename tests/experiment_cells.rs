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
        44,
        "the full profile has 44 cells: 34 from Phase 1 and 10 from Phase 2"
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
            phase2.contains(&cell.as_str()),
            "{cell}: the lifecycle runs in the Phase 2 cells only"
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
