"""Resolve self-evolve's storage by layout.json address.

Run records live in the PRIVATE companion's data/ tree; worktrees and scratch live in the
machine-local root. fleet_guards.runtime.layout resolves both, with no in-repository fallback. A
destination must be absolute and portable, outside this public tool tree and Git metadata, free of
links and inside one of those two roots; nothing else is checked per write. Commit-time fleet-guards
hooks keep the companion's history out of public remotes.
"""
from contextlib import contextmanager
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import uuid

ROOT = Path(__file__).resolve().parents[2]


class DataBoundaryError(RuntimeError):
    """Runtime output has no acceptable companion destination."""


def _safe_path(value):
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise DataBoundaryError('Runtime data requires an absolute companion path')
    for part in path.parts[1:]:
        stem = part.split('.', 1)[0].upper()
        if (part.lower() in {'..', '.git'} or ':' in part or part.endswith((' ', '.'))
                or stem in {'CON', 'PRN', 'AUX', 'NUL'} or re.fullmatch(r'(?:COM|LPT)[1-9]', stem)):
            raise DataBoundaryError('Runtime data path has an unsafe component')
    resolved = path.resolve()
    if any(part.lower() == '.git' for part in resolved.parts[1:]):
        raise DataBoundaryError('Runtime data cannot reside in Git metadata')
    return resolved


def _directory_metadata(value):
    """Bind existing directory identities while rejecting aliases and file ancestors."""
    path = Path(value).expanduser()
    identities = []
    for component in (*reversed(path.parents), path):
        try:
            info = component.lstat()
        except FileNotFoundError:
            identities.append((str(component), None))
            continue
        except OSError as exc:
            raise DataBoundaryError("Cannot inspect runtime directory identity") from exc
        if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & 1024):
            raise DataBoundaryError("Runtime directory path cannot contain an alias or file")
        identities.append((str(component), (info.st_dev, info.st_ino, info.st_mode)))
    return tuple(identities)


def _check_marker(repository):
    """Refuse an aliased .git marker, a multi-link or unparsable gitdir file, or missing administration."""
    marker = repository / ".git"
    try:
        info = marker.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
            raise DataBoundaryError("Runtime Git marker cannot be an alias")
        if stat.S_ISDIR(info.st_mode):
            _directory_metadata(marker)
            return
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise DataBoundaryError("Runtime Git marker must be a regular single-link file")
        match = re.fullmatch(r"gitdir: ([^\r\n]+)\r?\n?", marker.read_bytes().decode("utf-8"))
        if match is None:
            raise DataBoundaryError("Invalid runtime Git worktree marker")
        administration = Path(match.group(1))
        if not administration.is_absolute():
            administration = repository / administration
        _directory_metadata(administration)
        if not administration.is_dir():
            raise DataBoundaryError("Runtime Git administration is missing")
    except (OSError, UnicodeError) as exc:
        raise DataBoundaryError("Cannot inspect runtime Git marker") from exc


def layout():
    """The compiled layout.json of this tool, bound to its PRIVATE companion."""
    try:
        from fleet_guards.runtime import layout as load
    except ImportError as exc:
        raise DataBoundaryError('fleet_guards is not installed; install it: '
                                'pip install -e "$(git config --get fleet.guards)"') from exc
    try:
        return load(source_root=ROOT)
    except (ValueError, RuntimeError, OSError) as exc:
        raise DataBoundaryError(str(exc)[:480]) from exc


def _roots():
    """(layout, data root, local root); resolution runs afresh on every call."""
    lay = layout()
    try:
        companion = lay.companion_root(required=False)
    except (ValueError, RuntimeError, OSError) as exc:
        raise DataBoundaryError(str(exc)[:480]) from exc
    if companion is None:
        raise DataBoundaryError('Uninitialized: clone the PRIVATE self-evolve-config companion beside this '
                                'repository, or set SELF_EVOLVE_CONFIG to its root')
    data, local = _safe_path(Path(companion)/'data'), _safe_path(lay.local_root())
    for root in (data, local):
        if root.is_relative_to(ROOT) or ROOT.is_relative_to(root):
            raise DataBoundaryError('Runtime data requires a root outside this public tool')
    return lay, data, local


@lru_cache(maxsize=None)
def part(address):
    """A node's own path inside its parent folder, read from layout.json without disk access.

    Code that already holds a run or archive folder names its parts by address through this.
    """
    def find(nodes):
        for key, spec in (nodes or {}).items():
            if key == address:
                return spec['path']
            found = find(spec.get('nodes'))
            if found:
                return found
        return None
    value = json.loads((ROOT/'layout.json').read_text(encoding='utf-8'))
    sections = [*(value.get('companion') or {}).values(), value.get('local') or {}]
    for section in sections:
        found = isinstance(section, dict) and find(section.get('nodes'))
        if found:
            return found
    raise DataBoundaryError('unknown layout address %s' % address)


def _node(address, **params):
    """The path of a layout address; parameters are checked by the layout."""
    lay, _, _ = _roots()
    return Path(lay.path(address, **params))


def verify_directory(value, *, expected_repo=None):
    """Return (path, root) for a runtime directory using path checks only.

    The root is the companion data/ tree or the machine-local root that contains the path; when
    `expected_repo` is given the path must lie in that root. No Git process runs.
    """
    requested = Path(value).expanduser()
    path = _safe_path(requested)
    _directory_metadata(requested)
    existing = path
    while not existing.exists() and existing != existing.parent:
        existing = existing.parent
    if not existing.is_dir():
        raise DataBoundaryError('Runtime directory resolves to a file')
    _, data, local = _roots()
    root = next((r for r in (data, local) if path.is_relative_to(r)), None)
    if (root is None or path.is_relative_to(ROOT)
            or expected_repo is not None and root != Path(expected_repo)):
        raise DataBoundaryError('Runtime path is outside the companion data/ tree and the local root')
    return path, root


def private_root():
    """The companion data/ tree."""
    return _roots()[1]


def local_root():
    """The machine-local root for losable scratch and worktrees."""
    return _roots()[2]


def validate_run_id(run_id):
    """Validate one portable run path component before any caller writes."""
    if (not isinstance(run_id, str) or not run_id or run_id.strip() != run_id
            or any(ch in run_id for ch in '/\\:<>"|?*') or run_id in {'.', '..'}
            or any(ord(ch) < 32 or ord(ch) == 127 for ch in run_id)):
        raise ValueError('run_id must be one nonempty path component')
    stem = run_id.split('.', 1)[0].upper()
    if (run_id.endswith((' ', '.')) or stem in {'CON', 'PRN', 'AUX', 'NUL'}
            or re.fullmatch(r'(?:COM|LPT)[1-9]', stem)):
        raise ValueError('run_id contains a reserved path component')
    return run_id


MAX_RUNS = 32


def target_key(target):
    """The target's folder name: sha256 of its resolved path."""
    target_path = Path(target).expanduser().resolve(strict=True)
    if not target_path.is_dir():
        raise ValueError('target must be a directory')
    return target_path, hashlib.sha256(os.path.normcase(str(target_path)).encode('utf-8')).hexdigest()


def run_directory(target, run_id):
    """The run folder (address `runs`); a new run is refused at MAX_RUNS retained runs."""
    validate_run_id(run_id)
    _, key = target_key(target)
    lay, data, _ = _roots()
    requested = Path(lay.path('runs', target=key, run=run_id))
    if not requested.exists() and sum(1 for _ in lay.entries('runs')) >= MAX_RUNS:
        raise ValueError('Run capacity reached; retire completed runs with their dependency review first')
    return verify_directory(requested, expected_repo=data)[0]


def review_directory(run_id):
    """The review queue of a run that has no run folder (address `reviews`)."""
    validate_run_id(run_id)
    lay, data, _ = _roots()
    return verify_directory(lay.path('reviews', run=run_id), expected_repo=data)[0]


def worktree_directory(target, run_id):
    """Locate a source-only worktree in the local `worktrees` tree, outside every DATA copy."""
    validate_run_id(run_id)
    target_path, key = target_key(target)
    lay, data, local = _roots()
    workspace = Path(lay.path('worktrees', sub=key+'/'+run_id))
    _directory_metadata(workspace)
    workspace = _safe_path(workspace)
    if (workspace.is_relative_to(ROOT) or workspace.is_relative_to(target_path)
            or workspace.is_relative_to(data) or target_path.is_relative_to(workspace)):
        raise DataBoundaryError('Source worktree must be separate from target, source and companion')
    return workspace


def worktrees_root():
    return _node('worktrees')


def _file_in_parent(value, parent):
    """Check one file against its already checked parent."""
    requested = Path(value).expanduser()
    path = _safe_path(requested)
    if path.parent != parent:
        raise DataBoundaryError('Runtime report must be a file in the PRIVATE companion')
    for component in (*reversed(requested.parents), requested):
        try:
            info = component.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 1024:
            raise DataBoundaryError('Runtime report path cannot contain an alias')
        if component == requested:
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise DataBoundaryError('Runtime report must be a regular single-link file')
        elif not stat.S_ISDIR(info.st_mode):
            raise DataBoundaryError('Runtime report ancestor must be a directory')
    return path


def _authorize_artifact(value, *, root):
    """Refuse a destination outside the given root before the first mutation."""
    requested = Path(value).expanduser().absolute()
    if not requested.is_relative_to(root):
        raise DataBoundaryError('Runtime artifact writes must stay in the companion data/ tree or the local root')
    return requested


def private_file_path(value):
    """Check one runtime file against a single resolution."""
    parent, root = verify_directory(_safe_path(value).parent)
    return _authorize_artifact(_file_in_parent(value, parent), root=root)


def runtime_directory(value):
    """Check a runtime directory in the companion data/ tree or the local root."""
    return verify_directory(value)[0]


def make_directory(value):
    path, root = verify_directory(value)
    _authorize_artifact(path, root=root)
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_json(value, payload, *, append=False):
    """Write unchanged JSON payloads after checking the destination and its temporary once.

    The temporary is a sibling in the already admitted parent, so it needs only the file checks.
    """
    path = private_file_path(value)
    parent = path.parent
    temporary = _file_in_parent(str(path)+'.tmp', parent) if not append else path
    parent.mkdir(parents=True, exist_ok=True)
    if append:
        record = (json.dumps(payload, ensure_ascii=False)+'\n').encode('utf-8')
        with path.open('a+b') as stream:
            stream.seek(0, 2)
            if stream.tell():
                stream.seek(-1, 2)
                if stream.read(1) != b'\n':
                    stream.write(b'\n')
            stream.write(record)
            stream.flush()
            os.fsync(stream.fileno())
    else:
        with temporary.open('w', encoding='utf-8') as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)


def scratch_root(address):
    """Create and return a local scratch tree: agent-work, grader-work, edgar-cache or calibration."""
    if address not in ('agent-work', 'grader-work', 'edgar-cache', 'calibration'):
        raise ValueError('unknown scratch area %s' % address)
    return make_directory(_node(address))


def temporary_directory(prefix):
    """Allocate grader scratch in the local root, never in system temp."""
    validate_run_id(prefix)
    path = _new_scratch_directory(scratch_root('grader-work'), prefix)
    return str(verify_directory(path)[0])


def _new_scratch_directory(root, prefix):
    """Check the concrete scratch name before exclusive directory creation."""
    validate_run_id(prefix)
    path, _ = verify_directory(Path(root)/(prefix+uuid.uuid4().hex))
    path.mkdir(mode=0o700)
    return path


@contextmanager
def agent_scratch():
    """Own one disposable working directory without changing process cwd."""
    path = _new_scratch_directory(scratch_root('agent-work'), 'call-')
    try:
        yield path
    finally:
        _directory_metadata(path)
        if path.exists():
            shutil.rmtree(path)
