# Runtime Data

Real runtime DATA belongs in a PRIVATE Git companion, `self-evolve-config`. The public tool holds
code, documentation and synthetic fixtures only. [layout.json](layout.json) is the one definition of
what the skill keeps and where: code asks for an address (`runs`, `worktrees`, `grader-work` and so
on) and the tree decides the path, through `fleet_guards.runtime.layout`. There is no fallback into
the tool repository; without a resolved companion, writers fail.
[Runtime configuration](skills/self-evolve/reference/runtime.md#configuration) covers selection and
switching; owner settings (`config/settings.json`) are in [CONFIG.md](CONFIG.md), and the skill never
writes them.

## What the Skill Keeps

Two roots, chosen by one question: is the file the only copy of a decision or its evidence?

- **Companion `data/`** (versioned, private): everything needed to resume a run, replay its
  decisions, restore an accepted candidate, or show why something was accepted or rejected.
- **Machine-local root** (`%LOCALAPPDATA%/skill-local/self-evolve-<id8>/`, losable): source
  worktrees, agent and grader scratch, the EDGAR cache, calibration copies and B-target repositories.
  Losing it costs time, never evidence. `<id8>` comes from the companion path, so a rehearsal clone
  never shares local files with production.

A run is a unit: `data/targets/<target>/runs/<run>/`, where `<target>` is the sha256 of the target's
resolved path. Its parts:

| Part | Role |
| --- | --- |
| `events.jsonl` | Append-only state transitions, rounds and holdout progress; replay rebuilds the state from it |
| `target.json`, `_holdout/` | Evaluation contract and held-out evidence frozen at PROFILE |
| `base-snapshot/` | Exact business files of the base revision until an accepted parent exists |
| `_frozen/` | Self mode: decision code from the base revision |
| `archive/lineage.json`, `archive/versions/<vid>/snapshot/` | Accepted versions, their scores and complete snapshots |
| `archive/retired.jsonl`, `archive/current/` | Versions dropped from the parent pool; output of the last rollback |
| `pending_actions.jsonl` | Human review requests and their resolutions |
| `reflections.jsonl`, `reflector-outcomes.jsonl`, `proposals.jsonl`, `outbound_seq.jsonl` | Model-stage evidence: diagnoses, actual providers, proposals, outbound call sequence |
| `state.json`, `storage-manifest.json` | Derived: state projection for `status`; names-and-sizes inventory |

Review requests raised without a run folder go to `data/reviews/<run>/pending_actions.jsonl`.
Calibration verdicts worth keeping go to `data/calibration-reports/<name>.json` (pass it as
`--out`). `data/history/` holds runs from before this layout, a catalog following
[schemas/history-catalog.schema.json](schemas/history-catalog.schema.json) and their original event
chains. `data/research/` holds the research behind the skill's design. The full tree with every
description is generated below.

## Writing

Every write goes through `tools/sie/runtime_data.py`: the destination must be absolute, free of links
and unsafe components, outside this tool tree and inside the companion `data/` tree or the local
root. Nothing else is checked per write. JSON documents are replaced through a sibling `.tmp` file;
ledgers are appended with fsync. Model-stage writers omit a successful raw response only when its
JSON exactly matches the retained findings or proposals (`result_storage: "parsed"`); failed,
unmatched or extra-field responses keep their raw text. Existing ledgers are never rewritten.

New runs are refused once 32 run folders exist; existing runs continue. Retire completed runs first.

## Recovery Boundaries

Accepted changes are stored as complete snapshots: a digest identifies content but cannot restore
it. `events.jsonl` reconstructs the run state, round history and holdout cadence. Resume also needs
the frozen profile, the archive scores and the source snapshot; a baseline needs the profile's probe
worktree, B holdouts their referenced file, and self mode its frozen oracle and exact base revision.
Probe and candidate worktrees are local and losable, so a run whose worktree is gone resumes from a
fresh worktree at the base revision and cannot compute a base-ref baseline.

Keep `state.json` for `status`; `replay` only prints its reconstruction. A missing `target.json`
triggers profiling again and a missing `base-snapshot/` can snapshot the current candidate, so
neither is a safe cleanup. Archive acceptance writes snapshot, lineage and event separately; an
interrupted write needs reconciliation. `rollback` materializes `archive/current/` and never changes
the selected parent.

Snapshots omit `.git`, `.sie`, `__pycache__` and the cache directories `.pytest_cache`,
`.mypy_cache`, `.ruff_cache`, `.tox`, `.nox`, `.venv` and `node_modules`; snapshot, comparison and
restoration use the same exclusions. Comparison requires every business entry of the source,
including empty directories. Ordinary `data/`, `build/`, `dist/` and reports in a target are
business files.

## Inventory and Retirement

`python tools/sie_cli.py storage --target <target> --run-id <id>` inventories one run and its
worktrees by names, types and sizes only, never opening payloads; `--write-manifest` saves
`storage-manifest.json` (schema [schemas/storage-manifest.schema.json](schemas/storage-manifest.schema.json)).
`status` is `uninitialized`, `review_required` (unknown files or unsupported entries) or
`inventoried`; `cleanup_allowed` and `recovery_verified` are always false.

Retirement uses skill-smith's `storage_contract.py` (plan, review, approve the plan's SHA256, apply)
over this layout. Select a run only after it is complete and nothing resumes, rolls back to or cites
it; age is never inactivity evidence. `history/` and `research/` carry `protect` and are never
selected. Retired bytes stay recoverable from the companion's Git history.

## Layout

<!-- generated:layout -->
Generated from `layout.json`. Code asks for an address; the tree decides the path.

- `config/`: owner-written settings, never written by the skill
  - `settings.json` `settings`: Owner choices for run defaults, evaluation timeouts and calibration; overrides only, never copies of defaults (validated by `config.schema.json` document `settings`).
- `data/`: everything else the skill keeps
  - `targets/{target}/` `targets`: One folder per improved repository, named by the sha256 of its resolved path.
    - `runs/{run}/` `runs`: One folder per run: its frozen comparison, decision history, evidence ledgers and accepted snapshots.
      - `events.jsonl` `run-events`: Append-only state transitions, rounds and holdout progress; replay and resume rebuild the run from it.
      - `target.json` `run-profile`: Evaluation contract frozen at PROFILE: goal, allowed scope, policy, probes and holdout reference.
      - `_holdout/` `run-holdout`: Held-out evidence frozen at PROFILE and read only at holdout rounds.
      - `base-snapshot/` `run-base`: Exact business files of the base revision, kept until an accepted parent exists.
      - `_frozen/` `run-frozen`: Self mode only: decision code materialized from the base revision, so the candidate never grades itself.
      - `archive/` `run-archive`: Accepted candidates and their scores.
        - `lineage.json` `run-lineage`: Every accepted version with its parent, scores and task dimensions.
        - `versions/{vid}/` `run-versions`: One folder per accepted version.
          - `snapshot/` `version-snapshot`: Complete business files of the accepted version; the only way to restore it.
        - `retired.jsonl` `run-retired`: Versions dropped from the active parent pool, with the reason.
        - `current/` `run-rollback`: Output of the last rollback request; it never changes the selected parent (rebuild: `python tools/sie_cli.py rollback --target <target> --run-id {run} --vid <vid>`).
      - `pending_actions.jsonl` `run-reviews`: Human review requests raised by the gates and their resolutions.
      - `reflections.jsonl` `run-reflections`: Diagnoses from REFLECT with their checked citations.
      - `reflector-outcomes.jsonl` `run-reflector-outcomes`: Each reflector call: actual provider, attempts, errors and kept or raw result.
      - `proposals.jsonl` `run-proposals`: Each proposer call and the proposals it returned, including failures.
      - `outbound_seq.jsonl` `run-outbound`: Sequence of outbound model calls, read back by the sequence-anomaly check.
      - `state.json` `run-state`: Current state projection read by status; derived from the events.
      - `storage-manifest.json` `run-inventory`: Names-and-sizes inventory of the run and its worktrees; never proof of inactivity (rebuild: `python tools/sie_cli.py storage --target <target> --run-id {run} --write-manifest`).
  - `reviews/{run}/` `reviews`: Human review requests raised for a run that has no run folder.
    - `pending_actions.jsonl` `review-requests`: The requests and their resolutions, as in a run's review queue.
  - `calibration-reports/{report}.json` `calibration-reports`: Positive-control verdicts: seeded defects, repairs and attribution, kept as evidence of the loop's repair rate.
  - `history/` `history`: Runs from before the current layout: a catalog and their original event chains, kept for attribution and Git recovery (written by the importer; protected).
  - `research/` `research`: Research behind the skill's design: reports, citation indexes and cited sources, one dated folder per topic (protected).
- local, `%LOCALAPPDATA%/skill-local/self-evolve-<id8>/`: losable caches, logs and scratch
  - `worktrees/` `worktrees`: Source-only Git worktrees per target and run: candidates, self-mode candidates and profile probes; recreated from the base revision.
  - `agent-work/` `agent-work`: One disposable folder per model-agent call, removed when the call ends.
  - `grader-work/` `grader-work`: Grader and hidden-oracle scratch, outside every candidate tree.
  - `edgar-cache/` `edgar-cache`: Cached SEC EDGAR responses for B-signal fact checks; refetchable.
  - `calibration/` `calibration`: Seeded target copies and loop runs of a calibration; recreated by the next calibration.
  - `btargets/` `btargets`: B-signal target repositories built for validation from a selected artifact (rebuild: `python skills/self-evolve/scripts/setup_btarget_repo.py --synthetic`).

Skeleton: `.companion`, `.skill-config.json`, `README.md`, `.gitignore`.
<!-- /generated:layout -->
