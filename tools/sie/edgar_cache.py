"""Prepare a distinct EDGAR cache in the local `edgar-cache` tree."""
from __future__ import annotations
import os
from pathlib import Path


def prepare_cache(cache_root: str | None = None) -> str:
    """Select a new cache folder; earlier cache folders are left in place.

    Set EDGAR_IDENTITY explicitly. Configure this function before starting
    parallel EDGAR operations because it sets EDGAR_LOCAL_DATA_DIR for the caller.
    """
    from tools.sie.runtime_data import scratch_root, make_directory, _new_scratch_directory
    if not os.environ.get('EDGAR_IDENTITY', '').strip():
        raise RuntimeError('Configure EDGAR_IDENTITY privately before using EDGAR')
    root = make_directory(cache_root) if cache_root is not None else scratch_root('edgar-cache')
    cache = str(_new_scratch_directory(root, 'run-'))
    os.environ['EDGAR_LOCAL_DATA_DIR'] = cache
    return cache
