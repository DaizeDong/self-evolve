"""cli.py — sie command-line interface.

Subcommands:
  init      Create run directory and print run metadata.
  run       Execute run_loop and print summary JSON.
  status    Print current state + archive pareto + pending actions.
  replay    Replay events.jsonl and print reconstructed RunState.
  rollback  Rollback archive to a given version id (vid).
  storage   Inventory retained run data; optionally write its manifest.

Reserved for later milestones (not implemented here):
  review / land / diff
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid

from tools.sie.statemachine import run_loop, _run_dir
from tools.sie.events import replay
from tools.sie.state import load_state
from tools.sie import archive, gate_human
from tools.sie.runtime_data import part


def doctor(target):
    """Inspect local prerequisites without creating run state or calling a model."""
    from pathlib import Path
    from tools.sie.runtime_data import DataBoundaryError, private_root
    path = Path(target).expanduser().resolve()
    exists = path.is_dir()
    private = {'available': False}
    try:
        private = {'available': True, 'path': str(private_root())}
    except (DataBoundaryError, OSError, ValueError) as exc:
        private['reason'] = str(exc)
    return {
        'target': str(path), 'target_exists': exists,
        'evidence_providers': {'A': 'executable tests', 'B': 'independent factual anchors',
                               'C': 'supplied regression and consistency evidence'},
        'patchable_scope': {'python': 'mutable files passing import and AST gates',
                            'artifacts': 'validated JSON artifacts',
                            'immutable_decision_paths': 'protected'},
        'required_inputs': ['target directory', 'base Git revision', 'run ID',
                            'PRIVATE companion', 'nonempty evaluation evidence'],
        'live_call_policy': {'interface': 'llmcall.call', 'routing': 'installed defaults',
                             'agents': 'disposable private cwd', 'judges': 'default judge mode',
                             'actual_provider_independence': 'checked after each call',
                             'live_readiness': 'not tested'},
        'scenario_eval': {'status': 'not_implemented', 'coverage': 0},
        'private_data': private,
    }


def _main(argv: list[str] | None = None) -> int:
    """Entry point. Returns exit code (0 = success, non-zero = error)."""
    argv = list(sys.argv[1:] if argv is None else argv)

    ap = argparse.ArgumentParser(prog="sie", description="Self-Improving Engine CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_doctor = sub.add_parser('doctor', help='Read-only local capability report')
    p_doctor.add_argument('--target', required=True)

    # init
    p_init = sub.add_parser("init", help="Initialise a run directory")
    p_init.add_argument("--target", required=True, help="Target repo path")
    p_init.add_argument("--run-id", default=None, help="Run ID (auto-generated if omitted)")

    # run
    p_run = sub.add_parser("run", help="Execute run_loop")
    p_run.add_argument("--target", required=True)
    p_run.add_argument("--run-id", required=True)
    p_run.add_argument("--base-ref", default="HEAD")
    p_run.add_argument("--max-rounds", type=int, default=argparse.SUPPRESS,
                       help="rounds this invocation adds (settings /run/max_rounds)")
    p_run.add_argument("--mode", default=argparse.SUPPRESS, choices=["auto", "gated"],
                       help="settings /run/mode")
    p_run.add_argument("--self", dest="self_mode", action="store_true",
                       help="自举：把 self-evolve 自身当 target，开 IMMUTABLE 锁+supervisor 隔离(默认关)")
    p_run.add_argument("--enforce-immutable", dest="enforce_immutable",
                       action="store_true",
                       help="显式开 IMMUTABLE 哈希锁(非自举也可强制)")
    p_run.add_argument("--proposer", default=argparse.SUPPRESS,
                       choices=["builtin", "llm", "llm-artifact"],
                       help="builtin: deterministic proposals; llm: code proposals via llmcall; "
                            "llm-artifact: JSON artifact proposals via llmcall (settings /run/proposer)")
    p_run.add_argument("--reflect-mode", dest="reflect_mode", default=argparse.SUPPRESS,
                       choices=["serial", "parallel"],
                       help="serial: deterministic reflection; parallel: agents via llmcall "
                            "(settings /run/reflect_mode)")
    p_run.add_argument("--live", action="store_true",
                       help="Use the llm proposer and parallel reflection with installed llmcall routing")
    p_run.add_argument("--single", action="store_true",
                       help="Request one reflector and skip proposal cross-checks")

    # status
    p_st = sub.add_parser("status", help="Print run status")
    p_st.add_argument("--target", required=True)
    p_st.add_argument("--run-id", required=True)

    # replay
    p_rp = sub.add_parser("replay", help="Replay events.jsonl and print RunState")
    p_rp.add_argument("--target", required=True)
    p_rp.add_argument("--run-id", required=True)

    # rollback
    p_rb = sub.add_parser("rollback", help="Rollback archive to a version")
    p_rb.add_argument("--target", required=True)
    p_rb.add_argument("--run-id", required=True)
    p_rb.add_argument("--vid", required=True, help="Version ID to restore")

    p_storage = sub.add_parser("storage", help="Inspect the run's data retention inventory")
    p_storage.add_argument("--target", required=True)
    p_storage.add_argument("--run-id", required=True)
    p_storage.add_argument("--write-manifest", action="store_true",
                           help="Save one structured inventory in the verified private run directory")

    args = ap.parse_args(argv)

    if args.cmd == 'doctor':
        report = doctor(args.target)
        print(json.dumps(report, ensure_ascii=False))
        return 0 if report['target_exists'] else 1

    if args.cmd == "storage":
        from tools.sie.storage import inventory
        report = inventory(args.target, args.run_id, write=args.write_manifest)
        print(json.dumps(report, ensure_ascii=False))
        return 1 if report.get("unknown_count", 0) else 0

    # ------------------------------------------------------------------
    if args.cmd == "init":
        from tools.sie.runtime_data import make_directory
        rid = args.run_id or uuid.uuid4().hex[:12]
        rd = _run_dir(args.target, rid)
        make_directory(rd)
        print(json.dumps({"run_id": rid, "run_dir": rd}, ensure_ascii=False))
        return 0

    # ------------------------------------------------------------------
    if args.cmd == "run":
        from tools.sie import settings
        try:
            settings.load(vars(args))
        except settings.ConfigProblem as exc:
            print(json.dumps({'status': 'failed', 'configuration': str(exc)}), file=sys.stderr)
            return 75
        args.max_rounds = settings.get("/run/max_rounds")
        args.mode = settings.get("/run/mode")
        args.proposer = settings.get("/run/proposer")
        args.reflect_mode = settings.get("/run/reflect_mode")
        enforce = args.self_mode or args.enforce_immutable
        # M4.6: 自举模式调 selfboot_init 建独立 worktree + frozen + Supervisor
        _supervisor = None
        _candidate_worktree = None
        if args.self_mode:
            from tools.sie import selfboot as _selfboot
            import os as _os
            _runs_root = _os.path.dirname(_run_dir(args.target, args.run_id))
            _boot = _selfboot.selfboot_init(
                args.target,
                args.base_ref,
                args.run_id,
                _runs_root,
            )
            _supervisor = _boot["supervisor"]
            _candidate_worktree = _boot["candidate_worktree"]
        _proposer = "llm" if args.live else args.proposer
        _reflect_mode = "parallel" if args.live else args.reflect_mode
        from tools.sie import agents as _agents
        _model_checks = _proposer == "llm" or _reflect_mode == "parallel"
        _dual, _warn = _agents.preflight_dual(
            dual_requested=_model_checks and not args.single)
        if _warn:
            print(_warn, file=sys.stderr)
        elif _dual:
            print("Cross-checks requested for model stages; actual provider independence "
                  "is verified from returned results.", file=sys.stderr)
        summary = run_loop(
            args.target,
            args.base_ref,
            args.run_id,
            max_rounds=args.max_rounds,
            mode=args.mode,
            enforce_immutable=enforce,
            supervisor=_supervisor,
            candidate_worktree=_candidate_worktree,
            proposer=_proposer,
            reflect_mode=_reflect_mode,
            dual=_dual,
        )
        print(json.dumps(summary, ensure_ascii=False))
        return 0

    # ------------------------------------------------------------------
    if args.cmd == "status":
        from tools.sie.runtime_data import DataBoundaryError
        try:
            rd = _run_dir(args.target, args.run_id)
        except DataBoundaryError as exc:
            print(json.dumps({'status': 'uninitialized', 'reason': str(exc)}))
            return 0
        if not os.path.isdir(rd) or not os.path.isfile(os.path.join(rd, part('run-state'))):
            print(json.dumps({'status': 'uninitialized', 'run_id': args.run_id}))
            return 0
        st = load_state(rd)
        arch = os.path.join(rd, "archive")
        out = {
            "phase": st.phase,
            "round": st.round,
            "tier": st.tier,
            "no_progress": st.no_progress,
            "static_reject": st.static_reject,
            "forced_review": st.forced_review,
            "pareto": archive.pareto_front(arch) if os.path.isdir(arch) else [],
            "pending": gate_human.pending(rd),
        }
        print(json.dumps(out, ensure_ascii=False))
        return 0

    # ------------------------------------------------------------------
    if args.cmd == "replay":
        from tools.sie.runtime_data import DataBoundaryError
        try:
            rd = _run_dir(args.target, args.run_id)
        except DataBoundaryError as exc:
            print(json.dumps({'status': 'uninitialized', 'reason': str(exc)}))
            return 0
        if not os.path.isfile(os.path.join(rd, part('run-events'))):
            print(json.dumps({'status': 'uninitialized', 'run_id': args.run_id}))
            return 0
        st = replay(rd)
        print(json.dumps(st.__dict__, ensure_ascii=False))
        return 0

    # ------------------------------------------------------------------
    if args.cmd == "rollback":
        rd = _run_dir(args.target, args.run_id)
        archive.rollback(os.path.join(rd, "archive"), args.vid)
        print(json.dumps({"rolled_back_to": args.vid}, ensure_ascii=False))
        return 0

    return 1


def main(argv: list[str] | None = None) -> int:
    from tools.sie.runtime_data import DataBoundaryError
    try:
        return _main(argv)
    except (DataBoundaryError, OSError, ValueError) as exc:
        print(json.dumps({'status': 'failed', 'error': str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
