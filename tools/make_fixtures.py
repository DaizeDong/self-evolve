"""Generate the synthetic public fixtures and the synthetic B-target artifact.

`--out DIR` writes every FIXTURE declared in .dataclass.json; fleet-guards data_boundary compares
the tracked copies with this output. `synthetic_artifact()` feeds the B-target scripts' --synthetic
mode. Every value is generated; none is a real record, issuer or source.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import stat
import sys

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO not in sys.path:
    sys.path.insert(0, _REPO)


def synthetic_artifact(anchor_count=24):
    """Build generated example anchors, with no real issuer or factual source."""
    if not isinstance(anchor_count, int) or isinstance(anchor_count, bool) or anchor_count < 1:
        raise ValueError("anchor_count must be a positive integer")
    return {
        "_fixture": "Synthetic generated data; not a financial report or verified evidence.",
        "title": "Synthetic anchor artifact",
        "sections": [{
            "title": "Generated measurements",
            "anchors": [{
                "claim": f"Synthetic issuer {index:02d} has generated measurement {100 + index}.",
                "span": f"Synthetic measurement {index:02d}: {100 + index}.",
                "source_url": f"https://source{index:02d}.example.com/synthetic-report",
                "metric": "synthetic_measurement",
                "cik": f"synthetic-issuer-{index:02d}",
                "period": "2000-FY",
                "expected": float(100 + index),
            } for index in range(anchor_count)],
        }],
    }


def disk_fixture_payloads():
    """The complete declared set of public FIXTURE files, by basename."""
    return {
        "retention.json.example": {"schema_version": 1, "source_commit": "a" * 40,
                                   "protected_paths": [], "retirements": []},
    }


def _fixture_output_path(value):
    """Reject linked directories and files before writing generated fixtures."""
    path = Path(os.path.abspath(value))
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
            raise ValueError("fixture output cannot traverse a linked path")
        if stat.S_ISREG(info.st_mode) and info.st_nlink != 1:
            raise ValueError("fixture output cannot overwrite a hard link")
    return path


def write_disk_fixtures(out):
    """Write fixture basenames under OUT, as required by the data-boundary gate."""
    destination = _fixture_output_path(out)
    destination.mkdir(parents=True, exist_ok=True)
    for filename, payload in disk_fixture_payloads().items():
        path = _fixture_output_path(destination / filename)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8", newline="\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True,
                        help="write the declared fixture basenames to this directory")
    write_disk_fixtures(parser.parse_args(argv).out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
