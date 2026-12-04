# self-evolve

<!-- generated:languages -->
**English** | [简体中文](README_CN.md)
<!-- /generated:languages -->

Improve an existing skill or repository through isolated proposals, reproducible evaluation and
evidence-based acceptance.

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v1.3.0](https://img.shields.io/badge/Version-v1.3.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

## What It Is

self-evolve is a Claude Code skill and a deterministic harness. It freezes an evaluation contract,
patches a candidate in a Git worktree, measures parent and candidate the same way, and lets code
accept, reject or queue review. Models propose; they never grade their own change. Evidence is
executed tests (A), independently verified facts (B) or supplied measurements (C).

<p align="center">
  <a href="docs/diagrams/workflow-en.png"><img src="docs/diagrams/workflow-en.png" width="760" alt="Freeze the contract, select and diagnose a parent, patch in isolation, compare paired evidence, then archive, reject, queue review or continue within round limits."></a>
</p>

It is not a test generator, a merge or publish bot, or an operating-system sandbox. ACCEPT archives
a candidate; merging it is a separate, authorized action. The workflow and its invariants are in
[SKILL.md](skills/self-evolve/SKILL.md).

## Install

<!-- generated:install -->
```text
/plugin install github:DaizeDong/self-evolve
```
<!-- /generated:install -->

For a source checkout, with the local fleet-guards checkout named by `git config fleet.guards`:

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

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v1.2.2](https://img.shields.io/badge/Version-v1.2.2-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

<!-- generated:install -->
```text
/plugin install github:DaizeDong/self-evolve
```
<!-- /generated:install -->

<!-- generated:docs -->
- [CONFIG.md](CONFIG.md)
- [DATA.md](DATA.md)
- [PHILOSOPHY.md](PHILOSOPHY.md)
- [ROADMAP.md](ROADMAP.md)
<!-- /generated:docs -->

<!-- generated:languages -->
**English** | [简体中文](README_CN.md)
<!-- /generated:languages -->
