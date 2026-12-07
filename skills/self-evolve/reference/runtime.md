# Runtime

## Configuration

The target must have Git history and usable evaluation evidence. Storage follows
[layout.json](../../../layout.json), resolved by `fleet_guards.runtime.layout`:
run records in the companion's `data/` tree, worktrees and scratch in the
machine-local root `%LOCALAPPDATA%/skill-local/self-evolve-<id8>/`. The companion
is found in this order:

1. `SELF_EVOLVE_CONFIG`, the absolute companion repository root.
2. The `self-evolve-config` sibling of this repository, proven by its origin name or `.companion` marker.

There is no home-directory candidate and no fallback into this repository. An
invalid explicit selection fails; it never falls through to another store.
`SELF_EVOLVE_DATA_DIR` is retired: set `SELF_EVOLVE_CONFIG` to the companion root
instead. To switch companions, set `SELF_EVOLVE_CONFIG` and read
`private_data.path` from `doctor` before `init`; the local root follows the
companion, so two companions never share scratch. Settings (run defaults,
evaluation timeouts, calibration) live in the companion's `config/settings.json`;
every field, default and override is in [CONFIG.md](../../../CONFIG.md), and
`skills/self-evolve/scripts/config_cli.py` initializes, inspects and migrates
them. Missing data does not authorize an unversioned directory or a new
companion repository.

Source-only Git worktrees live in the local `worktrees` tree at
`<target-key>/<run-id>/`. They keep native detached Git worktree and resume
semantics, are never a destination for run records, and are losable: a missing
worktree is recreated at the base revision. Storage and recovery limits are in
[DATA.md](../../../DATA.md).

Before writing, the runtime checks paths only: no receipt, no remote lookup and
no Git process. The destination must be absolute and portable, outside this tool
tree and Git metadata, free of symbolic links, junctions and hard-linked files,
and inside the companion `data/` tree or the local root. A failed check stops the
write before parent creation. Keeping the companion off public remotes is the job
of the commit-time fleet-guards hooks.

Keep `fleet_guards` installed (`pip install -e "$(git config --get fleet.guards)"`); its resolver discovers the companion.
Set `EDGAR_IDENTITY` privately when factual verification is needed; the skill
places the EDGAR cache in the local `edgar-cache` tree.

## CLI

Use `python -m tools.sie.cli` from the repository root, or
`python <repo>/tools/sie_cli.py` from any cwd, where `<repo>` is the plugin or checkout
root (two levels above this skill's SKILL.md).

| Command | Required arguments | Behavior |
| --- | --- | --- |
| `doctor` | `--target` | Prints local prerequisites and capability gaps without model calls or runtime writes |
| `init` | `--target` | Creates a private run directory; optional `--run-id`, otherwise generates a 12-character hex ID |
| `run` | `--target --run-id` | Starts or resumes the loop and prints its summary |
| `status` | `--target --run-id` | Reads state, archive Pareto records, and pending actions |
| `replay` | `--target --run-id` | Prints state reconstructed from the event log |
| `rollback` | `--target --run-id --vid` | Restores the selected snapshot into archive `current/` |
| `storage` | `--target --run-id` | Inventories names and sizes; `--write-manifest` saves one bounded report in an existing private run |

A run ID must be a single nonempty path component. Doctor exits zero when the
target directory exists, even if private storage is unavailable. Read
`private_data.available` and its reason. Status and replay can return
`uninitialized` with exit zero; this does not prove a run exists.
Storage exits 1 when unknown entries need review and 2 on an I/O or boundary
failure. A missing run is read-only `uninitialized`; an explicit manifest write
to that missing run fails.

Run options: `--max-rounds`, `--mode`, `--proposer` and `--reflect-mode`
override the `settings /run` fields in [CONFIG.md](../../../CONFIG.md) for one
invocation. The remaining options are per-invocation switches:

| Option | Default | Meaning |
| --- | --- | --- |
| `--base-ref` | `HEAD` | Git revision used for the baseline |
| `--live` | off | Overrides proposer to `llm` and reflection to `parallel` |
| `--single` | off | Requests one reflector and skips proposal cross-checks |
| `--self` | off | Creates the frozen selfboot path and enables immutable enforcement |
| `--enforce-immutable` | off | Enables immutable patch restrictions without requiring selfboot |

`--mode` participates in the pure-C review fallback; other evidence and review
gates still apply. No `review`, `land`, or `diff` CLI command is implemented.
Use the returned verdict and evidence, not process success alone, to report results.

## Proposals and Model Calls

The builtin proposer converts supplied `file_rel` and `fix_content` into
proposals; it does not discover new repairs. Serial reflection preserves prior
records or inventories source files when history is empty. When an A candidate is
not accepted, its history record carries `failed_tasks`: the visible pytest tasks that
regressed, failed or are still failing in it (regressions first, at most 40), each with
pytest's short message, and the next proposer receives them by name ahead of the
reflectors' findings. These tasks run in the candidate
worktree the proposer already reads; holdout material is never named.

The `llm` proposer requests code changes; `llm-artifact` requests a structured
JSON artifact. The former can fall back to supplied builtin fixes while retaining
backend failures. Artifact proposals do not fall back to the code generator.

All model calls use installed `llmcall`: agent work calls
`llmcall.call(prompt, mode="agent")`, and text decisions use default judge mode.
Routing, model, effort, timeout, and fallback remain at installed defaults.
Legacy compatibility arguments do not override that policy.

Each agent call uses a disposable cwd in the local `agent-work` tree and leaves the
parent cwd unchanged. Results retain actual provider, normalized family, attempts,
policy metadata, and errors. Only successful known, different actual families
establish heterogeneous review. Requested aliases and preflight checks cannot
prove independence; insufficient independence remains an explicit failure.

Malformed results, missing artifacts, and backend failures remain visible even
when a fallback yields no proposals. Failure to preserve this evidence stops the caller.

## Resume and Recovery

The loop derives state from append-only events and freezes the target profile on
its first run. Resume reuses that profile, recorded reflections, accepted versions,
and the next round number. Keep the original target, base revision, and mode options.

`replay` reconstructs and prints state without rewriting `state.json`.
`status` reads the saved snapshot. Run resumes from the event log, so deleting a
state file is unnecessary.

A usable selected-parent baseline is required before acceptance. Missing grading
or unknown parents produce `BASELINE_UNAVAILABLE`. Rejection restores the selected
parent, including removed and added files. A failed restoration records
`RESTORE_FAILED` and stops further iteration.

Holdout cadence advances only after a durable measured decision. Interruption
between measurement and decision keeps the check due on resume. Static rejection,
unavailable measurements, and evaluated decisions have distinct counter semantics.
Review queues and circuit breakers preserve reasons; they do not lower acceptance
thresholds.

Accepted versions use persistent IDs. The archive writes a business-tree snapshot,
adds a lineage record, then records ACCEPT. These writes are not one transaction:
an orphan snapshot after a crash is not proof of acceptance. Existing accepted
snapshots cannot be overwritten. Scores and per-task records are stored separately.

Rollback writes a recovery copy at archive `current/`. It does not change the
target branch or replace the candidate worktree.

## Selfboot and Isolation

`--self` materializes decision code from the base revision, checks its digests,
and gives the frozen grader and acceptor to a Supervisor. The same canonical
candidate tree is patched, graded, and archived. Baseline and candidate use the
same frozen per-task grader. The immutable set is defined by
`tools/sie/immutable.py:IMMUTABLE_RELPATHS`.

Selfboot supports A evaluation. B or C under the supervisor is refused. Reopening
a frozen run requires its existing files to match the committed base; mismatches
are not overwritten.

Path containment and Python AST checks reject recognized dangerous operations.
They do not prove protection against arbitrary indirection, filesystem races,
native code, or same-account access to frozen files. Worktrees, prompt truth
filtering, and disposable cwd are not operating-system isolation.

Pytest grading and execution probing have finite positive timeouts, the
`settings /evaluation` fields in [CONFIG.md](../../../CONFIG.md). Timeouts remain
unavailable observations. Terminating the direct pytest child
does not establish containment of arbitrary descendant processes.

## Implementation Map

| Concern | Source |
| --- | --- |
| Commands and loop | `tools/sie/cli.py`, `statemachine.py` |
| Runtime destinations | `runtime_data.py` |
| Calls and proposals | `agents.py`, `llm_adapter.py`, `reflect.py`, `propose.py` |
| Patch checks | `patch.py`, `immutable.py` |
| Persistence and recovery | `events.py`, `state.py`, `archive.py`, `business_tree.py` |
| Frozen evaluation | `selfboot.py`, `supervisor.py` |

Evaluation requirements are in [evaluation.md](evaluation.md).
