# Changelog

All notable changes to this project are documented here (Keep a Changelog style).

## [1.5.2] - 2026-12-07

### Fixed

- The A grader runs pytest with `-rfEx` and reads each failing task's message from the short summary, so an XFAIL reason survives when a long test id pushes it off the verbose line; `failed_tasks` previously showed only "XFAIL" for such tasks.

## [1.5.1] - 2026-12-07

### Changed

- `failed_tasks` also names visible tasks that are still failing in a rejected A candidate, not only the ones it broke, so an insufficient-evidence rejection says which tasks the next proposal should aim at. Each entry says whether the task regressed, failed or is still failing; regressions come first and the list holds at most 40.

## [1.5.0] - 2026-12-07

### Changed

- After an A candidate is not accepted, the round's history record carries `failed_tasks`: the visible pytest tasks it broke or failed, each with pytest's short message (the XFAIL reason or the `-rfE` summary line). The next proposer receives them by name ahead of the reflectors' findings instead of only "N task(s) regressed". Holdout material is never named.

## [1.4.0] - 2026-12-06

- Install self-evolve from its repository marketplace in Claude Code.
- Find the skill with English or Chinese requests to evaluate changes before accepting them.
- Compare three skill improvement workflows in either README and reproduce the synthetic profiling result.

## [1.3.2] - 2026-12-04

### Fixed

- Refreshed the vendored config loader and CLI from skill-smith v4.2.1: `config_cli.py migrate` accepts a `*` pattern in the last segment of a `data_moves` source, and the loader marks nodes under a pinned data node so a pinned config document passes the config check.

## [1.3.1] - 2026-12-04

### Fixed
- `SELF_EVOLVE_DATA_DIR` is refused with a rename instruction to `SELF_EVOLVE_CONFIG`, as schema 2 requires; the vendored `skill_config.py` no longer honours it.

### Added
- `config_cli.py migrate --inventory-local` records this machine's untracked companion and machine-local files (path, size, sha256, never values) in `.git/skill-migrate/`; `--apply` also writes `plan.json`, pre-images and a progress log there; `--apply --local-only` moves the recorded files after another machine pulls a migrated companion; `--finish` deletes the workspace.

## [1.3.0] - 2026-12-04

### Changed
- Storage follows `layout.json`, one described tree designed from the skill, read through `fleet_guards.runtime.layout`; it replaces `storage.contract.json`. Code reaches files by address, and `DATA.md` renders the tree.
- Worktrees, agent and grader scratch, the EDGAR cache, calibration copies and B-target repositories move to the losable machine-local root `%LOCALAPPDATA%/skill-local/self-evolve-<id8>/`; the companion keeps only run records, review queues, calibration verdicts, history and research.
- Review requests without a run folder go to `data/reviews/<run>/`. Run IDs are lowercase letters, digits, `-` and `_`.
- `config.schema.json` schema 2 joins `settings` to its layout node; `config_cli.py migrate --apply` upgrades a companion (no run folder moves).
- `SELF_EVOLVE_DATA_DIR` is retired; set `SELF_EVOLVE_CONFIG` to the companion root.

### Removed
- `tools/storage_retention.py`, the `retention.json` register and its schema and example: `protect` flags in the layout and skill-smith's retirement command replace them. The generated-scratch admission limit goes with it; the 32-run limit stays.

## [1.2.2] - 2026-12-02

### Added
- README_CN.md, a full Simplified Chinese README; both READMEs carry an English and Simplified Chinese language switcher, and `creator_language` is recorded in `.skill-profile.json`.

## [1.2.1] - 2026-12-02

### Fixed
- A secret file that is not valid UTF-8 (such as a random salt) is read losslessly instead of failing the configuration load.
- The undo command printed by `config_cli.py migrate --apply` removes moved directories recursively (`git rm -r`).

## [1.2.0] - 2026-12-02

### Added
- `config.schema.json` defines every setting the skill reads, with defaults, scopes and overrides; CONFIG.md is generated from it, the storage contract and `skills/self-evolve/config/migrations.json`.
- `skills/self-evolve/scripts/config_cli.py` (`where`, `init`, `set`, `unset`, `show`, `doctor`, `migrate`) manages the companion's `config/settings.json`; the vendored `skill_config.py` loader validates it and fills defaults.
- README badges for Claude Code skill, version, license and config schema.

### Changed
- `run` defaults (`--max-rounds`, `--mode`, `--proposer`, `--reflect-mode`), the grader and execution-probe timeouts and the calibration rounds, loop timeout and pinned commit come from `settings`; the former built-in values are the defaults, and `SIE_GRADER_TIMEOUT`, `SIE_EXEC_PROBE_TIMEOUT` and `SIE_CALIBRATION_REF` override their fields.
- An unparsable or non-positive `SIE_EXEC_PROBE_TIMEOUT` now stops the command with a configuration error instead of silently using 600 seconds; `run` exits 75 on any configuration error and writes nothing.
- The companion needs a schema stamp: run `config_cli.py migrate --apply --previous-release v1.1.0` once and commit in the companion.
- `profile.json` is renamed `.skill-profile.json`; `config.contract.json` is removed.

## [1.1.0] - 2026-12-02

### Added
- PHILOSOPHY.md states what the loop optimizes for, what it will not trade away and each principle with its reason and rejected alternative; SKILL.md links it from the invariants.
- ROADMAP.md lists committed work on the C path, A+B enforcement, gated review, green-suite signals, B fact sources and deployment measurements.
- The acceptance step runs skill-smith's doc pass on the staged candidate and includes PHILOSOPHY.md in the doc update.

### Changed
- The runtime storage reference is DATA.md at the repository root again.

## [1.0.0] - 2026-12-01

Changes since `3910dc5`; earlier history is in git.

### Added
- B-tier artifact proposals (`--proposer llm-artifact`) with real EDGAR anchor verification, and B-target setup and validation scripts with an explicit `--synthetic` mode.
- Live reflection, proposal and review through installed `llmcall`, with actual provider, attempts and errors retained; independence counts only distinct returned providers.
- `doctor` prerequisite diagnosis, the `storage` metadata inventory and `tools.storage_retention` for reviewed retirement in the PRIVATE companion.
- Loop calibration against seeded defects with known repairs.

### Changed
- The skill lives at `skills/self-evolve/` with references for runtime, evaluation, storage and acceptor math; its instructions are English.
- Runtime records go only to the PRIVATE companion's `data/` layout, selected by `SELF_EVOLVE_DATA_DIR` or `SELF_EVOLVE_CONFIG`, checked by path before every write, with no in-repo fallback and no runtime visibility proof.
- Candidate and probe worktrees are source-only, detached and live under `.worktrees/self-evolve/` beside the companion.
- Reviewers see a proposal's diff; the live proposer and exec probe also handle non-Python files.

### Removed
- The `SELF_EVOLVE_CONFIG_DIR` alias, the disabled JavaScript launchers, the bundled test suite and its generators.

### Fixed
- Parent and candidate comparison keeps task and fact identities, needs a usable parent baseline and blocks unavailable or altered holdout evidence.
- Decisions and holdout progress survive resume; a failed restoration stops iteration.
- Frozen selfboot grades and archives the same candidate; timeouts and empty test collections are not passing observations; subprocess output is read as UTF-8.

## [0.1.0] - 2026-06-24
### Added
- Initial release. Methodology skill + deterministic harness for self-iterating any skill / repo / project behind an un-gameable acceptance gate.
- Five milestones (M1a, M1b, M2, M3, M4): deterministic state-machine harness, PACE e-process acceptor, B-tier external anchors, C-tier heterogeneous judges, and `--self` self-bootstrap isolation. 52 tasks / 521 tests passing.
- Six self-deception paths closed; `--live` real-agent closed loop (proposer / reflector / dual judges).

### Changed
- docs: unify repo structure (Skill Repo Spec v1).

### Fixed
- Acceptor e-value is the running maximum `sup_t W_t` over the wealth path, not the final value `W_n`. An early draft of the spec described taking `W_n`, which loses power whenever wealth crosses the threshold and then falls back before the run ends.
- ONS betting tightens the λ clip to ±(2 − 1e-6) rather than flooring the wealth factor at `1e-10`. Flooring the factor let the gradient `payoff / factor` explode to ±5e7 at λ=±2 with payoff=∓0.5, which broke the martingale identity (the wealth multiplier and the gradient stopped agreeing) and drove wealth permanently to zero. Clipping λ instead keeps the factor strictly positive, so the martingale property and Ville's inequality hold.
