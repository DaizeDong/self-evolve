# self-evolve

<!-- generated:languages -->
[English](README.md) | **简体中文**
<!-- /generated:languages -->

改进已有的 skill 或代码仓库：改动在隔离环境里提出，评测可以复现，收不收由证据决定。

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v1.3.2](https://img.shields.io/badge/Version-v1.3.2-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

## 这是什么

self-evolve 是一个 Claude Code skill，外加一套确定性的执行框架。它先冻结评测契约，在 Git worktree 里给候选版本打补丁，用同一种方法测父版本和候选版本，最后由代码判定接受、拒绝还是排队等人审。模型只负责提方案，从不给自己的改动打分。证据分三类：实际跑过的测试（A）、经过独立核实的事实（B）、外部提供的测量数据（C）。

<p align="center">
  <a href="docs/diagrams/workflow-en.png"><img src="docs/diagrams/workflow-en.png" width="760" alt="冻结契约，选出父版本并诊断，在隔离环境里打补丁，比对成对证据，然后归档、拒绝、排队人审，或在轮次上限内继续。"></a>
</p>

它不生成测试，不替你合并或发布，也不是操作系统级沙箱。ACCEPT 只是把候选版本归档，要合并得另走一次有授权的操作。完整流程和不变量见 [SKILL.md](skills/self-evolve/SKILL.md)。

## 安装

<!-- generated:install -->
```text
/plugin install github:DaizeDong/self-evolve
```
<!-- /generated:install -->

要从源码检出使用，先用 `git config fleet.guards` 指向本机的 fleet-guards 检出，再执行：

```bash
git clone https://github.com/DaizeDong/self-evolve.git
cd self-evolve && git config core.hooksPath .githooks
python -m pip install -r requirements.txt -e "$(git config --get fleet.guards)"
```

真实运行只写入私有伴生仓 `self-evolve-config`，它放在本仓旁边，或用 `SELF_EVOLVE_CONFIG` 指定；没有伴生仓，写入直接失败。工作树和临时文件放在本机的可丢弃目录里。存哪些文件、放在哪里，只由 [layout.json](layout.json) 规定，[DATA.md](DATA.md) 画出整棵树并说明恢复的边界。运行默认值和超时设置放在伴生仓的 `config/settings.json` 里，每个字段的说明见 [CONFIG.md](CONFIG.md)。伴生仓怎么选、命令行怎么用，见 [runtime.md](skills/self-evolve/reference/runtime.md)。

## 局限

- A 类证据下，如果成对的测试结果一项都没变，就会请人来审。所以对一套本来就全绿的测试做改动，它测不出差别。
- B 类证据需要独立核实。内置的事实来源只有 SEC EDGAR，合成锚点只能用来测流程本身。
- C 类证据没有产出回归或一致性测量的组件，循环也不接受 A+B 组合。
- `--mode gated` 没有逐步审核；`--self` 只支持 A 类。
- 统计上的保证只在 [acceptor_math.md](skills/self-evolve/reference/acceptor_math.md) 列出的假设下成立，整轮运行没有总的误差上界。

针对这些局限的后续计划见 [ROADMAP.md](ROADMAP.md)（英文）。

## 文档

<!-- generated:docs -->
- [CONFIG.md](CONFIG.md)（英文）
- [DATA.md](DATA.md)（英文）
- [PHILOSOPHY.md](PHILOSOPHY.md)（英文）
- [ROADMAP.md](ROADMAP.md)（英文）
<!-- /generated:docs -->

## 致谢与引用

本仓库用 [skill-smith](https://github.com/DaizeDong/skill-smith)（MIT）构建，self-evolve 使用自己的 [LICENSE](LICENSE)。引用 self-evolve 请用 [CITATION.cff](CITATION.cff)（GitHub 上的 "Cite this repository"）。

## 许可

MIT 许可，见 [LICENSE](LICENSE)。版本记录见 [CHANGELOG.md](CHANGELOG.md)。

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

<!-- generated:languages -->
[English](README.md) | **简体中文**
<!-- /generated:languages -->

<!-- generated:docs -->
- [CONFIG.md](CONFIG.md)（英文）
- [DATA.md](DATA.md)（英文）
- [PHILOSOPHY.md](PHILOSOPHY.md)（英文）
- [ROADMAP.md](ROADMAP.md)（英文）
<!-- /generated:docs -->
