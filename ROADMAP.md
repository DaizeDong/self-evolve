# Roadmap

Committed public work. Each item closes in the release that ships it; the current limits are in
[README.md](README.md#limits).

- **R1** C path: implement regression replay, consistency measurement and scenario generation, and require real coverage before claiming a subjective improvement. Done when: a real C run produces its own regression and consistency measurements and the loop decides from them.
- **R2** A+B: enforce both evidence components before allowing A+B execution. Done when: an A+B target runs and its decision requires both the paired tests and the verified facts.
- **R3** `--mode gated`: define and implement per-step review. Done when: a gated run stops at each step for review and resumes from the recorded answer.
- **R4** Green suites: add an improvement signal for changes that leave an already green A suite unchanged. Done when: such a change gets a measured decision instead of a review request.
- **R5** B facts: broaden independently verified fact sources beyond SEC EDGAR. Done when: a real B run verifies anchors from a second source.
- **R6** Measure live provider diversity and operating-system isolation in supported deployments. Done when: `doctor` reports both from a real deployment.
