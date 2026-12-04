# self-evolve Design Philosophy

self-evolve optimizes for improvements that are real: a candidate counts as better only when a
comparison that still measures the intended behavior says so. An improving score is easy to
produce without a gain. A candidate can pick easier tasks, drop failed obligations or change its own
grader, and open-ended generation makes this harder still, because fluent judgment is available even
when independent truth is not.

## What It Will Not Trade Away

- The comparison is fixed before the candidate changes, and the candidate never grades itself.
- A missing measurement stays unavailable; it is never counted as a pass or relabeled into evidence.
- Real run evidence stays in a PRIVATE companion, with no fallback into the public tool.

## Boundaries

self-evolve improves an existing skill or repository through isolated proposals, paired evaluation
and code-decided acceptance ([SKILL.md](skills/self-evolve/SKILL.md)). It is not a test generator,
a merge or publish bot, or an operating-system sandbox. ACCEPT archives a candidate; installing,
merging, publishing and sending stay with whoever authorized them. Creating a new skill belongs to
the tool that scaffolds it, not to this loop.

## Principles

### Choose Observable Evidence per Target

The method stays the same across targets while the evidence changes: A pairs executed tests, B pairs
independently verified facts, C needs supplied regression and consistency measurements beside judge
evidence. These are evidence sources, not levels of capability. The loop has no C measurement
producer and refuses A+B, because it cannot yet enforce both components. Rejected alternative: a
single generic judge score for every target, which reports progress where nothing was observed.
The cost is real: some useful changes, such as edits to an already green A suite, go to review
instead of being accepted ([evaluation.md](skills/self-evolve/reference/evaluation.md)).

### Fix the Comparison Before Implementation

The goal, allowed edits, evaluation policy and holdout are frozen at PROFILE, and resume reuses
them. Parent obligations stay in the comparison even when the candidate removes them. Under
`--self`, decision code is materialized from the base revision and its digests are checked, so the
candidate cannot become its own grader. A changed goal needs a new run with a new contract.
Rejected alternative: adjusting the evaluator mid-run to fit what the candidate now does, which
turns the comparison into a description of the candidate.

A second freeze comes before review: implementation, documentation and authorized version updates
are finished, and review describes that exact candidate snapshot. Finishing docs later never
permits changing the frozen evaluator or holdout.

### Models Offer Hypotheses; Code Decides From Evidence

Reflection and proposals come from models through installed `llmcall`; deterministic code checks
inputs, compares measurements and decides to accept, reject or queue review. Review independence
counts only actually returned, known and different providers; requested aliases prove nothing.
Agreement between judges is not a measured gain, and a structurally valid reflection is not a fact
check. Rejected alternative: lowering a threshold or treating an unavailable measurement as passing
when a change looks plausible, which hides exactly the uncertainty the gate exists to show.
Statistical claims hold only under the assumptions in
[acceptor_math.md](skills/self-evolve/reference/acceptor_math.md); there is no run-wide error
bound across fresh proposals.

### Keep Decisions Recoverable

Failures, unavailable observations, rejection reasons, provider metadata, append-only events and
exact accepted snapshots are kept. A digest identifies content but cannot restore it, so accepted
candidates are stored as complete snapshots. Rejected alternative: compact digests or pruned logs
to save space, which leave a decision that can be read but not reproduced or rolled back. Snapshots
and events cost storage; retirement is a reviewed step that runs only when what remains still
supports recovery ([DATA.md](DATA.md)).

### Real Evidence Lives Privately, and Authority Stays Explicit

Run records go only to the PRIVATE companion's `data/` tree that `layout.json` defines, checked by
path before every write; without a resolved companion, writers fail. Worktrees and scratch are
machine-local and losable, because losing them costs time, never evidence. Keeping that companion off public remotes is the job of
the commit-time privacy hooks, not a runtime proof. Worktrees, prompt filtering and AST checks
protect specific boundaries and are not operating-system isolation. Rejected alternative: a
convenience fallback into the tool repository, which would put real evidence in a public tree the
first time configuration was missing. Settings follow the same rule: `config.schema.json` defines
them in advance, the companion holds the owner's choices, and a missing or outdated companion stops
a run instead of falling back to built-in values.
