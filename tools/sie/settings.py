"""The effective self-evolve settings, read through the vendored loader (CONFIG.md lists every field).

Entry points that parse flags call `load(vars(args))` once; deeper readers call `get(pointer)`, which
loads the companion's settings on first use with environment overrides only. There is no fallback to
built-in values: a missing or outdated companion raises the loader's error with the command to run.
"""
from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "self-evolve" / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import skill_config  # noqa: E402

ConfigProblem = skill_config.ConfigProblem
_loaded = None


def load(cli=None):
    """Load once with the flags actually passed (argparse SUPPRESS defaults) and keep the result."""
    global _loaded
    _loaded = skill_config.load_config(str(_SCRIPTS / "skill_config.py"), cli=cli)
    return _loaded


def get(pointer):
    """One value of the settings document, such as get('/run/max_rounds')."""
    cfg = _loaded if _loaded is not None else load()
    return cfg.get("settings", pointer)
