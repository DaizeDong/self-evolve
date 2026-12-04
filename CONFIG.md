# Configuration

Everything self-evolve reads from its private companion. The schema is [config.schema.json](config.schema.json); the blocks below are generated from it, the layout and the migrations, and the prose around them covers workflows.

To upgrade a companion after a release, run `python skills/self-evolve/scripts/config_cli.py migrate`, read the plan, then rerun it with `--apply` and commit in the companion.

## First Setup

<!-- generated:config-setup -->
Discovery: `--config-dir`, then `SELF_EVOLVE_CONFIG`, then `SELF_EVOLVE_DATA_DIR` when it ends in `data`, then a proven sibling `self-evolve-config`.

```bash
python skills/self-evolve/scripts/config_cli.py init --config-dir <private-clone>
python skills/self-evolve/scripts/config_cli.py doctor
```
<!-- /generated:config-setup -->

## Documents

<!-- generated:config-documents -->
| Document | Path | Shape | Activity |
|---|---|---|---|
| `settings` | `config/settings.json` | single | always active |
<!-- /generated:config-documents -->

## Fields

<!-- generated:config-fields -->
### `settings`

| Pointer | Type | Default | Scope | Override | Description |
|---|---|---|---|---|---|
| `/run` | group | always active | | | Defaults for `sie_cli.py run`; each flag overrides its field for one invocation. |
| `/run/max_rounds` | integer | `3` | shared | `--max-rounds` | Rounds one `run` invocation adds; a resumed run continues from its next round. |
| `/run/mode` | string: `"auto"`, `"gated"` | `"auto"` | shared | `--mode` | Decision mode; gated changes the pure-C review fallback and does not add per-step review. |
| `/run/proposer` | string: `"builtin"`, `"llm"`, `"llm-artifact"` | `"builtin"` | shared | `--proposer` | Where proposals come from: supplied fixes (builtin), model code changes (llm) or model JSON artifacts (llm-artifact). `--live` selects llm for one invocation. |
| `/run/reflect_mode` | string: `"serial"`, `"parallel"` | `"serial"` | shared | `--reflect-mode` | Deterministic serial reflection, or model-backed parallel reflection. `--live` selects parallel for one invocation. |
| `/evaluation` | group | always active | | | Time limits of the measurements; a timeout is recorded as an unavailable observation, never as a verdict. |
| `/evaluation/grader_timeout_s` | number | `600` | per-machine | `SIE_GRADER_TIMEOUT` | Seconds the candidate pytest grader may run. |
| `/evaluation/exec_probe_timeout_s` | number | `600` | per-machine | `SIE_EXEC_PROBE_TIMEOUT` | Seconds each execution-probe pytest run may take while profiling a target. |
| `/calibration` | group | always active | | | The known-answer positive control run by `python -m tools.sie.calibrate`. |
| `/calibration/rounds` | integer | `20` | shared | `--rounds` | Loop rounds the calibration run may spend on the seeded tree. |
| `/calibration/loop_timeout_s` | number | `36000` | per-machine | `--loop-timeout` | Seconds the calibration loop subprocess may run before it is stopped. |
| `/calibration/ref` | string | `"0215204"` | shared | `SIE_CALIBRATION_REF` | Commit of the calibration target every defect specification is written against. |

- `/calibration/ref`: The bundled defect specifications in tools/sie/calibration_defects/ patch files at this commit; change it only together with them.
<!-- /generated:config-fields -->

## Assets

<!-- generated:config-assets -->
No assets are declared.
<!-- /generated:config-assets -->

## Secrets

<!-- generated:config-secrets -->
No secrets are declared.
<!-- /generated:config-secrets -->

## Environment

<!-- generated:config-env -->
| Variable | Type | Description |
|---|---|---|
| `SIE_SOURCE_DIRS` | string | Comma-separated directories, relative to the target, that the live proposer is offered and the execution probe mutates; unset offers the whole target. Set per target by the caller. |
| `SIE_GOAL_FILE` | string | Absolute path of a text file stating what to improve; read by the model stages only, never by the grader. Set per run by the caller. |
| `EDGAR_IDENTITY` | string | The SEC EDGAR identity (name and contact) required before B-signal fact checks call EDGAR; no default, set privately by the caller. |
| `EDGAR_LOCAL_DATA_DIR` | string | Set by the skill to a fresh EDGAR cache folder in the machine-local edgar-cache tree before each EDGAR use; a value supplied by the caller is replaced. |
<!-- /generated:config-env -->

## Versions

<!-- generated:config-versions -->
- Schema 1 (identity): Adopt config.schema.json; run defaults, grader and probe timeouts and the calibration control move from built-in values into settings with their former values as defaults, and SIE_GRADER_TIMEOUT, SIE_EXEC_PROBE_TIMEOUT and SIE_CALIBRATION_REF become field overrides.
- Schema 2 (layout): Adopt layout.json: the companion follows one described tree; run folders keep their paths, worktrees and scratch move to the machine-local root, the retention register gives way to protect flags, and the research review files it had already retired are removed.
<!-- /generated:config-versions -->

<!-- generated:config-setup -->
Discovery: `--config-dir`, then `SELF_EVOLVE_CONFIG`, then `SELF_EVOLVE_DATA_DIR` when it ends in `data`, then a proven sibling `self-evolve-config`.

```bash
python skills/self-evolve/scripts/config_cli.py init --config-dir <private-clone>
python skills/self-evolve/scripts/config_cli.py doctor
```
<!-- /generated:config-setup -->

<!-- generated:config-documents -->
| Document | Path | Shape | Activity |
|---|---|---|---|
| `settings` | `config/settings.json` | single | always active |
<!-- /generated:config-documents -->

<!-- generated:config-fields -->
### `settings`

| Pointer | Type | Default | Scope | Override | Description |
|---|---|---|---|---|---|
| `/run` | group | always active | | | Defaults for `sie_cli.py run`; each flag overrides its field for one invocation. |
| `/run/max_rounds` | integer | `3` | shared | `--max-rounds` | Rounds one `run` invocation adds; a resumed run continues from its next round. |
| `/run/mode` | string: `"auto"`, `"gated"` | `"auto"` | shared | `--mode` | Decision mode; gated changes the pure-C review fallback and does not add per-step review. |
| `/run/proposer` | string: `"builtin"`, `"llm"`, `"llm-artifact"` | `"builtin"` | shared | `--proposer` | Where proposals come from: supplied fixes (builtin), model code changes (llm) or model JSON artifacts (llm-artifact). `--live` selects llm for one invocation. |
| `/run/reflect_mode` | string: `"serial"`, `"parallel"` | `"serial"` | shared | `--reflect-mode` | Deterministic serial reflection, or model-backed parallel reflection. `--live` selects parallel for one invocation. |
| `/evaluation` | group | always active | | | Time limits of the measurements; a timeout is recorded as an unavailable observation, never as a verdict. |
| `/evaluation/grader_timeout_s` | number | `600` | per-machine | `SIE_GRADER_TIMEOUT` | Seconds the candidate pytest grader may run. |
| `/evaluation/exec_probe_timeout_s` | number | `600` | per-machine | `SIE_EXEC_PROBE_TIMEOUT` | Seconds each execution-probe pytest run may take while profiling a target. |
| `/calibration` | group | always active | | | The known-answer positive control run by `python -m tools.sie.calibrate`. |
| `/calibration/rounds` | integer | `20` | shared | `--rounds` | Loop rounds the calibration run may spend on the seeded tree. |
| `/calibration/loop_timeout_s` | number | `36000` | per-machine | `--loop-timeout` | Seconds the calibration loop subprocess may run before it is stopped. |
| `/calibration/ref` | string | `"0215204"` | shared | `SIE_CALIBRATION_REF` | Commit of the calibration target every defect specification is written against. |

- `/calibration/ref`: The bundled defect specifications in tools/sie/calibration_defects/ patch files at this commit; change it only together with them.
<!-- /generated:config-fields -->

<!-- generated:config-assets -->
No assets are declared.
<!-- /generated:config-assets -->

<!-- generated:config-secrets -->
No secrets are declared.
<!-- /generated:config-secrets -->

<!-- generated:config-env -->
| Variable | Type | Description |
|---|---|---|
| `SIE_SOURCE_DIRS` | string | Comma-separated directories, relative to the target, that the live proposer is offered and the execution probe mutates; unset offers the whole target. Set per target by the caller. |
| `SIE_GOAL_FILE` | string | Absolute path of a text file stating what to improve; read by the model stages only, never by the grader. Set per run by the caller. |
| `EDGAR_IDENTITY` | string | The SEC EDGAR identity (name and contact) required before B-signal fact checks call EDGAR; no default, set privately by the caller. |
| `EDGAR_LOCAL_DATA_DIR` | string | Set by the skill to a fresh EDGAR cache folder in the machine-local edgar-cache tree before each EDGAR use; a value supplied by the caller is replaced. |
<!-- /generated:config-env -->

<!-- generated:config-versions -->
- Schema 1 (identity): Adopt config.schema.json; run defaults, grader and probe timeouts and the calibration control move from built-in values into settings with their former values as defaults, and SIE_GRADER_TIMEOUT, SIE_EXEC_PROBE_TIMEOUT and SIE_CALIBRATION_REF become field overrides.
- Schema 2 (layout): Adopt layout.json: the companion follows one described tree; run folders keep their paths, worktrees and scratch move to the machine-local root, the retention register gives way to protect flags, and the research review files it had already retired are removed.
<!-- /generated:config-versions -->
