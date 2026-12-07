# self-evolve

<!-- generated:languages -->
**English** | [简体中文](README_CN.md)
<!-- /generated:languages -->

A Claude Code skill for maintainers who want to improve an existing skill or Git repository and evaluate changes before accepting them.

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v1.5.0](https://img.shields.io/badge/Version-v1.5.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

Use self-evolve when your repository has pytest tests or produces facts you can verify independently. It fixes the evaluation criteria before applying a patch in a separate Git worktree. The evaluator compares the two versions item by item, records its decision and saves accepted snapshots for you to inspect and merge.

<p align="center">
  <a href="docs/diagrams/workflow-en.png"><img src="docs/diagrams/workflow-en.png" width="760" alt="Freeze the contract, select and diagnose a parent, patch in isolation, compare paired evidence, then archive, reject, queue review or continue within round limits."></a>
</p>

See the full [evaluation workflow](skills/self-evolve/SKILL.md).

## Alternatives

<!-- generated:comparison -->
| Project | What Changes | How Revisions Are Evaluated |
|---|---|---|
| **[self-evolve](skills/self-evolve/reference/evaluation.md)** | Patches a skill or repository in a separate Git worktree | Pairs results by test or fact. A previously passing test that fails causes rejection. Unchanged test results go to human review. |
| [skill-self-improver](https://github.com/andreahaku/skill-self-improver#what-happens) | Makes one change at a time to the target SKILL.md | Scores outputs against yes/no assertions and keeps edits that raise the pass rate. |
| [skill-creator (Anthropic)](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md#running-and-evaluating-test-cases) | Revises a skill using sample prompts and user feedback | Runs the old and revised skill on the same prompts. Users review the outputs alongside assertion pass rates, runtime and token counts. |
| [SkillMaxxing](https://github.com/Bennyoooo/skillmaxxing#how-it-works) | Creates or updates skills from completed Claude Code sessions | Session-derived skills await user approval. The optimize command promotes a candidate only when its score improves without a regression. |

Project documentation checked on 2026-12-06.

- The synthetic profiler classified 24 fact records as tier B, with 17 visible and 7 held out. This run measured the split only. Reproduce with `python skills/self-evolve/scripts/validate_btarget.py --synthetic`. (2026-12-06, [evidence](skills/self-evolve/scripts/validate_btarget.py))
<!-- /generated:comparison -->

## Install

<!-- generated:install -->
```text
/plugin install self-evolve --marketplace DaizeDong/self-evolve
```

```bash
npx skills add DaizeDong/self-evolve
```
<!-- /generated:install -->

The Claude Code command requires version 2.1.275 or later. Running evaluations requires Git, Python, fleet-guards and a private companion repository. Model proposals also require a configured llmcall installation. The skills CLI installs the skill instructions. To run the evaluator, use the full plugin or a source checkout. For the source install below, `git config --get fleet.guards` must return the path to your fleet-guards checkout.

```bash
git clone https://github.com/DaizeDong/self-evolve.git
cd self-evolve && git config core.hooksPath .githooks
python -m pip install -r requirements.txt -e "$(git config --get fleet.guards)"
```

Real runs write only to the PRIVATE companion `self-evolve-config`, cloned beside this repository
or selected by `SELF_EVOLVE_CONFIG`; without one, writers fail. Worktrees and scratch go to a
losable machine-local folder. [layout.json](layout.json) defines every stored file, and
[DATA.md](DATA.md) shows the tree with recovery limits. Run defaults and timeouts live in the
companion's `config/settings.json`, described field by field in [CONFIG.md](CONFIG.md). Selection
and CLI: [runtime.md](skills/self-evolve/reference/runtime.md).

## Limits

- The worktree isolates Git changes. Running target code still uses the permissions of your account.
- A requests human review when no paired test result changes, so changes to an already green
  suite are not measured.
- B needs independent verification; the only built-in fact source is SEC EDGAR, and synthetic
  anchors test mechanics only.
- C has no regression or consistency measurement producer, and the loop refuses A+B.
- `--mode gated` has no per-step review; `--self` supports A only.
- Statistical guarantees hold only under the assumptions in
  [acceptor_math.md](skills/self-evolve/reference/acceptor_math.md); there is no run-wide error bound.

Planned work on these limits is in [ROADMAP.md](ROADMAP.md).

## Documentation

<!-- generated:docs -->
- [CONFIG.md](CONFIG.md)
- [DATA.md](DATA.md)
- [PHILOSOPHY.md](PHILOSOPHY.md)
- [ROADMAP.md](ROADMAP.md)
<!-- /generated:docs -->

## Acknowledgements and Citation

Built with [skill-smith](https://github.com/DaizeDong/skill-smith) (MIT); self-evolve keeps its own [LICENSE](LICENSE). To cite self-evolve, use [CITATION.cff](CITATION.cff) ("Cite this repository" on GitHub).

## License

MIT, see [LICENSE](LICENSE). Releases are in [CHANGELOG.md](CHANGELOG.md).
