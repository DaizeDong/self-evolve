# self-evolve

<!-- generated:languages -->
[English](README.md) | **简体中文**
<!-- /generated:languages -->

用 Claude Code 改进已有的技能或 Git 仓库，先评测改动，再决定是否接受。

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v1.5.2](https://img.shields.io/badge/Version-v1.5.2-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

如果仓库里已有 pytest 测试，或输出的事实可以独立核实，self-evolve 会先定好评测标准，再在单独的 Git 工作树里应用补丁。程序逐项比较改动前后的结果，记录判定理由。通过评测的版本会存档，供维护者检查和合并。

<p align="center">
  <a href="docs/diagrams/workflow-en.png"><img src="docs/diagrams/workflow-en.png" width="760" alt="冻结契约，选出父版本并诊断，在隔离环境里打补丁，比对成对证据，然后归档、拒绝、排队人审，或在轮次上限内继续。"></a>
</p>

完整流程见 [SKILL.md](skills/self-evolve/SKILL.md)。

## 同类项目

<!-- generated:comparison -->
| 项目 | 改什么 | 怎样评测改动 |
|---|---|---|
| **[self-evolve](skills/self-evolve/reference/evaluation.md)** | 在单独的 Git 工作树里修改技能或仓库 | 按测试或事实逐项比较。原来通过的测试一旦失败，就拒绝改动；测试结果全部不变，则交给人审。 |
| [skill-self-improver](https://github.com/andreahaku/skill-self-improver#what-happens) | 每次只改目标 SKILL.md 中的一处 | 用逐项的是非判断给输出评分，保留能提高通过率的改动。 |
| [skill-creator (Anthropic)](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md#running-and-evaluating-test-cases) | 根据示例提示和用户反馈修改技能 | 用相同的提示运行新旧版本，用户对照输出、断言通过率、耗时和 token 用量给出反馈。 |
| [SkillMaxxing](https://github.com/Bennyoooo/skillmaxxing#how-it-works) | 根据已完成的 Claude Code 会话创建或更新技能 | 从会话生成的技能要经用户确认。优化命令只采纳得分提高且没有指标退步的版本。 |

资料核对日期为 2026-12-06，项目链接指向各自的说明。

- 对合成样本运行 `python skills/self-evolve/scripts/validate_btarget.py --synthetic`，评测程序判为 B 类。24 条记录中，17 条可见，7 条留作评测。这次运行只检查了分组。 (2026-12-06, [证据](skills/self-evolve/scripts/validate_btarget.py))
<!-- /generated:comparison -->

## 安装

<!-- generated:install -->
```text
/plugin install self-evolve --marketplace DaizeDong/self-evolve
```

```bash
npx skills add DaizeDong/self-evolve
```
<!-- /generated:install -->

上述 Claude Code 命令需要 2.1.275 或更高版本。运行评测需要 Git、Python、fleet-guards 和私有伴生仓。若要用模型提出改动，还需安装并配置 llmcall。skills CLI 安装的是技能说明。要运行评测程序，请安装完整插件或克隆仓库。按下面的命令从源码安装时，`git config --get fleet.guards` 应返回本机 fleet-guards 仓库的路径。

```bash
git clone https://github.com/DaizeDong/self-evolve.git
cd self-evolve && git config core.hooksPath .githooks
python -m pip install -r requirements.txt -e "$(git config --get fleet.guards)"
```

真实运行只写入私有伴生仓 `self-evolve-config`，它放在本仓旁边，或用 `SELF_EVOLVE_CONFIG` 指定；没有伴生仓，写入直接失败。工作树和临时文件放在本机的可丢弃目录里。存哪些文件、放在哪里，只由 [layout.json](layout.json) 规定，[DATA.md](DATA.md) 画出整棵树并说明恢复的边界。运行默认值和超时设置放在伴生仓的 `config/settings.json` 里，每个字段的说明见 [CONFIG.md](CONFIG.md)。伴生仓怎么选、命令行怎么用，见 [runtime.md](skills/self-evolve/reference/runtime.md)。

## 局限

- 工作树能隔离 Git 改动。运行目标代码时，用的仍是当前账号的权限。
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
