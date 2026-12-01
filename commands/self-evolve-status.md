# /self-evolve-status

Show a run's state without changing it. It needs the run ID and the same target path.

```text
/self-evolve-status <run_id> --target <target>
```

```bash
python <repo>/tools/sie_cli.py status --target <target> --run-id <run_id>
```

`<repo>` is the plugin root. The JSON holds phase, round, tier, counters, the archive Pareto front
and pending actions. `status: uninitialized` with exit zero means no run or no private data root;
read its reason. Reading state does not re-evaluate the candidate.
