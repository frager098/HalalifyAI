# Phase 10 portfolio evaluation

| Document | Purpose |
| --- | --- |
| [Evaluation protocol v1](EVALUATION_PROTOCOL_V1.md) | Frozen comparison rules, rebalance dates, and portfolio constraints |
| [Shariah screening policy v1](SHARIAH_SCREENING_POLICY_V1.md) | Approved screening source and historical availability rules |
| [Historical input audit v1](HISTORICAL_INPUT_AUDIT_V1.md) | Data coverage, execution evidence collection, and outstanding verification |
| [SEC SIC sector policy v1](SEC_SIC_SECTOR_POLICY_V1.md) | Historical sector classifications and student run instructions |

Run both data commands from the repository root. The scripts live in
`src/data_pipeline/`, with focused tests under `tests/`.

| Command | Local output |
| --- | --- |
| `python -m src.data_pipeline.collect_phase10_execution_evidence` | Raw provider pages under `data/raw/phase10_execution/` and review tables under `reports/generated/phase10_execution/` |
| `python -m src.data_pipeline.build_phase10_sic_sectors` | Sector panel and manifest under `data/interim/phase10_sectors/`, using SEC ZIPs under `data/raw/phase10_sec_sic/` |

Keep the timestamps of local runs for provenance. Git tracks the code,
tests, policies, and audit summary. The downloaded archives, raw snapshots,
and generated tables use the repository's existing ignore rules.
