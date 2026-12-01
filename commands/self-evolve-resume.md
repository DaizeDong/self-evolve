# /self-evolve-resume

Resume a run with the same target, run ID and original options; the frozen contract and events
carry over and PROFILE does not rerun.

```text
/self-evolve-resume <run_id> --target <target>
```

```bash
python <repo>/tools/sie_cli.py run --target <target> --run-id <run_id> --base-ref <original-ref>
```

`<repo>` is the plugin root. `replay` prints the state rebuilt from events without writing it.
Paused, failed and queued-review reasons still need handling; see the skill's
`reference/runtime.md`, section Resume and Recovery.
