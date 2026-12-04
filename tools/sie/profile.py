"""profile.py — A/B/C 三档可叠加 tier 判定 + target.json 冻结（铁律4）.

run_profile(target, base_ref) -> dict  # A/B/C 可叠加
freeze_target(run_dir, prof) -> None   # 原子写 target.json
load_target(run_dir) -> dict           # resume 读 (不重跑)

A 档判定（三条件 AND）:
  1. has_tests         — 目标仓库下存在测试文件
  2. exit_code == 0    — 基线测试全绿
  3. mutation_killed   — 注入已知 bug 后测试变红（grader 有效）

B 档判定（fact 锚数量 >= anchor_set_min=24）:
  - 扫产物 JSON 提取结构化锚（claim/span/source_url 三件套）
  - visible 锚进 target.json 供评测计分
  - holdout 锚真值物理隔离落 _holdout/holdout.json（铁律5: proposer 不读 holdout）
  - target.json 只存 anchors_holdout_ref（路径指针 + 计数，不存真值）

C 档: A/B 均不满足。

A/B 可叠加: 如 "A+B", "A", "B", "C"。tier 只首次 PROFILE 冻结（铁律4）。
"""
from __future__ import annotations

import json
import os
import hashlib
import subprocess
from pathlib import Path

from . import runtime_data

TARGET_FILE = runtime_data.part("run-profile")

_DEFAULT_HOLDOUT_FRAC = 0.3


def _exec_signal(target: str, base_ref: str) -> dict | None:
    """Run exec probe sandbox and return exec_res dict, or None on failure.

    Extracted as a named function so tests can monkeypatch it cleanly.
    Returns the exec_probe result dict if the target is a valid git repo,
    None otherwise (graceful degradation — not all targets are repos).
    """
    try:
        from tools.sie.sandbox import make_worktree
        from tools.sie.probes.exec_probe import run_exec_probe

        # The probe worktree is keyed by the RESOLVED base ref, not by a fixed name.
        #
        # It used to be make_worktree(target, base_ref, "profile_probe"), and make_worktree is
        # idempotent by design: if the directory already holds a valid worktree it returns it
        # as-is, WITHOUT checking that it sits at the ref it was just asked for. So the first
        # profile on a machine created .sie/worktrees/profile_probe at whatever HEAD was that day,
        # and every profile afterwards silently graded THAT code no matter what base_ref said.
        #
        # Measured 2026-08-29: the cached probe worktree was pinned three commits behind, at a
        # revision whose suite fails 22 of 1083 tests, and it kept reporting exit_code 1. PROFILE
        # therefore froze the target at tier C with verifiability_score 0.0 across four separate
        # runs, which reads as "this target has no verifiable signal" when the truth was "we
        # measured code you fixed three commits ago". A fresh worktree at the same ref passes 1429.
        # Keying on the ref makes the cache correct instead of merely fast, and different refs no
        # longer collide.
        ref = _resolve_ref(target, base_ref)
        sandbox_root = make_worktree(target, ref, "profile_probe_%s" % ref[:12])
        # A probe killed mid-mutation (the machine ran out of memory, the user interrupted) leaves
        # the injected mutant in this cached worktree, and the next profile then measures a broken
        # baseline and freezes tier C. Start every probe from the exact ref.
        subprocess.run(["git", "-C", sandbox_root, "reset", "-q", "--hard", ref], check=True,
                       capture_output=True, timeout=120)
        subprocess.run(["git", "-C", sandbox_root, "clean", "-q", "-fd"], check=True,
                       capture_output=True, timeout=120)
        return {**run_exec_probe(sandbox_root), 'base_ref': ref, 'worktree': sandbox_root}
    except Exception as e:
        # Returning None here means "no exec signal", which the caller turns into a tier downgrade.
        # Swallowing the reason made an infrastructure failure indistinguishable from a target that
        # genuinely has no tests, so the reason now travels with the verdict.
        return {"has_tests": None, "exit_code": None, "mutation_killed": False,
                "unavailable_reason": "exec probe could not run: %s: %s" % (type(e).__name__, e)}


def _resolve_ref(target: str, base_ref: str) -> str:
    """The commit `base_ref` names right now, so a moving ref cannot alias a stale worktree."""
    import subprocess
    from tools.sie.sandbox import _git_path

    native = _git_path(target)
    # Git expands a short -C path back to its long spelling during discovery.
    location = (["-C", target] if native == target else
                ["--git-dir=" + os.path.join(native, ".git")])
    out = subprocess.run(["git", "-c", "core.longpaths=true", *location,
                          "rev-parse", base_ref or "HEAD"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    sha = (out.stdout or "").strip()
    if out.returncode != 0 or not sha:
        raise RuntimeError("cannot resolve base ref %r in %s: %s"
                           % (base_ref, target, (out.stderr or "").strip()[:200]))
    return sha


def run_profile(target: str, base_ref: str, run_dir: str | None = None,
                *, include_exec_probe: bool = True) -> dict:
    """Create profile dict with A/B/C tier (可叠加), visible/holdout anchor split.

    A 档: exec probe passes (has_tests + exit_code==0 + mutation_killed).
    B 档: fact anchors >= _ANCHOR_SET_MIN (from fact_probe).
    C 档: neither A nor B.
    Tiers are additive: "A+B", "A", "B", "C".

    Visible anchors are stored in target.json for scoring.
    Holdout anchors (truth values) are physically isolated to
    <holdout_dir>/_holdout/holdout.json — proposer must not read this (铁律5).
    target.json stores only anchors_holdout_ref (path pointer + count).

    If run_dir is provided, automatically freeze the profile to target.json (铁律4).

    Args:
        target: Path to target repo, research artifact directory, or artifact file.
        base_ref: Git base reference for exec probe.
        run_dir: Optional run directory; if given, auto-freezes target.json (铁律4).

    Returns:
        Profile dict with: tier, verifiability_score, anchors_visible,
        anchors_holdout_ref, probe_evidence, probes, base_ref.
    """
    from .probes import fact_probe as _fact_probe
    from . import anchors as _anchors

    profile_target = target
    profile_id = hashlib.sha256(str(base_ref).encode('utf-8')).hexdigest()[:16]
    artifact = Path(target).expanduser()
    if run_dir is None and artifact.is_file():
        artifact = artifact.resolve(strict=True)
        profile_target = str(artifact.parent)
        identity = json.dumps([str(artifact), str(base_ref)], ensure_ascii=False)
        profile_id = hashlib.sha256(identity.encode('utf-8')).hexdigest()

    # Prove the runtime destination before the exec probe can create a worktree.
    profile_run = (runtime_data.runtime_directory(run_dir) if run_dir is not None else
                   runtime_data.run_directory(profile_target, 'profile-'+profile_id))

    tiers: set[str] = set()

    # --- A 维: exec 探针 ---
    exec_res = _exec_signal(target, base_ref) if include_exec_probe else None
    if exec_res is not None:
        verifiable = (
            exec_res.get("has_tests")
            and exec_res.get("exit_code") == 0
            and exec_res.get("mutation_killed")
        )
        if verifiable:
            tiers.add("A")
    else:
        exec_res = {}  # no exec signal, treat as empty

    # --- B 维: fact 探针 + visible/holdout 拆分 (铁律5) ---
    fp = _fact_probe.probe(target, base_ref)
    anchors_visible: list[dict] = []
    holdout_ref: dict = {"path": "", "count": 0, "ref": "isolated"}
    holdout_sha256 = None

    if fp["tier_signal"] == "B":
        tiers.add("B")

        # Collect all anchors from artifacts
        all_anchors: list[dict] = []
        for path in _fact_probe._find_artifacts(target):
            try:
                all_anchors.extend(_anchors.extract_anchors(path))
            except Exception:
                pass

        # Deterministic split: seed from run_dir basename or base_ref
        seed = (os.path.basename(run_dir) if run_dir else "") or base_ref
        frac = _DEFAULT_HOLDOUT_FRAC
        visible, holdout = _anchors.split_visible_holdout(all_anchors, frac, seed=seed)
        anchors_visible = visible

        # 铁律5: holdout 真值物理隔离, 写独立目录, target.json 只存指针
        holdout_path = str(profile_run/'_holdout'/'holdout.json')
        runtime_data.write_json(holdout_path, holdout)

        holdout_ref = {
            "path": holdout_path,
            "count": len(holdout),
            "ref": "isolated",
        }
        holdout_sha256 = hashlib.sha256(json.dumps(
            holdout, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()

    # 铁律: holdout 真值绝不进 prof (只有 ref 指针)
    # C 档: neither A nor B
    tier_str = "+".join(sorted(tiers)) if tiers else "C"

    verifiability_score = 1.0 if "A" in tiers else 0.0

    prof: dict = {
        "tier": tier_str,
        "verifiability_score": verifiability_score,
        "anchors_visible": anchors_visible,
        "anchors_holdout_ref": holdout_ref,  # pointer only, no holdout truth values
        "anchors_holdout_sha256": holdout_sha256,
        "probe_evidence": {
            "fact": fp["evidence"],
            "anchor_count": fp["anchor_count"],
        },
        "probes": {"exec": exec_res},
        "base_ref": base_ref,
        # Legacy fields kept for backward compat with existing tests
        "visible": [],
        "holdout": [],
    }

    # 铁律4: if run_dir provided, auto-freeze (首次 PROFILE 后不重跑)
    if run_dir is not None:
        freeze_target(run_dir, prof)

    return prof


def freeze_target(run_dir: str, prof: dict) -> None:
    """铁律4: tier 在 run 首次 PROFILE 冻结，resume 不重跑。原子写。"""
    runtime_data.write_json(Path(run_dir)/TARGET_FILE, prof)


def load_target(run_dir: str) -> dict:
    """Load frozen target.json (for resume — no re-profiling)."""
    with open(os.path.join(run_dir, TARGET_FILE), "r", encoding="utf-8") as fh:
        return json.load(fh)
