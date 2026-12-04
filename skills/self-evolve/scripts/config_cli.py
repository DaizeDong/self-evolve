# generated: skill-config loader v2; regenerate, do not edit
"""Owner commands for this skill's configuration companion. CONFIG.md describes every field.

  where                      the configuration root, its source, the data directory and the state
  init [--set DOC PTR VAL]   initialize an empty companion named by --config-dir or <SKILL>_CONFIG
  set DOC[:KEY] PTR VALUE    change one value in the raw document (KEY selects a collection item)
  unset DOC[:KEY] PTR        remove one value; the default applies again
  show                       the effective view in this terminal; secrets are never resolved
  doctor                     stamp, stored validity, readiness under this environment
  migrate [--apply]          bring a legacy or older companion to this release's schema
  migrate --inventory-local  record this machine's untracked companion and machine-local files
  migrate --apply --local-only  move this machine's untracked files after pulling a migrated companion
  migrate --finish           delete this clone's migration workspace once every machine is done

Every verb takes --config-dir. `set` and `unset` validate the one document against the stored
schema and write it atomically; they never see env, flags or defaults. `migrate` prints its plan by
default; --apply writes in place and stages with git, never commits, and prints the undo command.
A clone omits ignored files, so every machine records them (path, size, sha256, never values) in
its own workspace <companion>/.git/skill-migrate/<transition>/local-map.json before it migrates or
pulls a migration; --apply does this itself, and --local-only moves them along the declared
data_moves and local_moves afterwards.
"""
import argparse
import copy
import datetime as dt
import fnmatch
import hashlib
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skill_config as sc  # noqa: E402

TRANSIENT = ("__pycache__/\n*.pyc\n.pytest_cache/\n.scratch/\n.staging/\nscratch/\ntmp/\n*.tmp\n*.log\n"
             "*.stackdump\n.DS_Store\nThumbs.db\n")
GITIGNORE = TRANSIENT + "secrets/*\n!secrets/README.md\n"


def gitignore(skill):
    """The companion .gitignore: transient files, plus, under layout.json, each secret with track local."""
    if not skill.layout:
        return GITIGNORE
    from fleet_guards.runtime import layout_module
    lay = layout_module().compile_value(sc._json(skill.repo / "layout.json"))
    return "# Generated from layout.json of %s; regenerate, do not edit.\n%s%s" % (
        skill.name, TRANSIENT, "".join(line + "\n" for line in lay.gitignore_lines()))


def local_secret_files(skill, root):
    """Existing files under the secrets that layout.json keeps machine-local (track local)."""
    from fleet_guards.runtime import layout_module
    lay = layout_module().compile_value(sc._json(skill.repo / "layout.json"))
    star = lambda t: re.sub(r"\{[a-z][a-z0-9_]*\}", "*", t)
    found = set()
    for n in lay.nodes.values():
        if n.place != "companion" or n.section != "secrets" or n.track != "local" or not n.template:
            continue
        pattern = star(n.dir) + "/**/*" if n.exclusive else star(n.template)
        found.update(p.relative_to(root).as_posix() for p in Path(root).glob(pattern) if p.is_file())
    return sorted(found)


def out(text=""):
    print(text)


def inside(root, rel):
    """The real path of root/rel; raise when it leaves the companion root."""
    target = Path(os.path.realpath(Path(root) / rel))
    if Path(os.path.realpath(root)) not in target.parents:
        raise sc.ConfigError("%s would be written outside the companion" % rel)
    return target


def write_json(root, rel, value):
    target = inside(root, rel)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, target)
    return target


def stamp_value(skill, version=None):
    return {"skill": skill.name, "schema_version": skill.version if version is None else version,
            "release": skill.release}


def doc_target(skill, spec):
    """(doc, key, relative path) for DOC or DOC:KEY."""
    doc, _, key = spec.partition(":")
    if doc not in skill.documents():
        raise sc.ConfigError("unknown document %s; declared: %s" % (doc, ", ".join(skill.documents())))
    pattern = skill.doc_pattern(doc)
    if skill.is_collection(doc):
        if not key or "/" in key or key.startswith("."):
            raise sc.ConfigError("%s is a collection; name the item as %s:<key>" % (doc, doc))
        return doc, key, pattern.replace("*", key, 1)
    if key:
        raise sc.ConfigError("%s is a single document; drop :%s" % (doc, key))
    return doc, None, pattern


def change(skill, root, spec, pointer, value=None, remove=False):
    doc, key, rel = doc_target(skill, spec)
    path = Path(root) / rel
    document = sc._json(path) if path.is_file() else {}
    parts = sc.parse_pointer(pointer)
    if not parts:
        raise sc.ConfigError("name a field pointer such as /group/field")
    node = skill.node_at(doc, parts)
    if node is None:
        raise sc.ConfigError("%s %s is not declared in config.schema.json" % (skill.doc_pattern(doc), pointer))
    if not remove and isinstance(value, str):
        if value == "null" and "null" in (node.get("type") if isinstance(node.get("type"), list) else []):
            value = None
        else:
            try:
                value = sc.parse_text(value, node)
            except ValueError as exc:
                raise sc.ConfigError("%s: %s" % (skill.mask(doc, parts), exc)) from None
    target = document
    for part in parts[:-1]:
        if remove and part not in target:
            return rel
        target = target.setdefault(part, {})
    if remove:
        target.pop(parts[-1], None)
    else:
        target[parts[-1]] = value
    view = {doc: {key: document} if key else document}
    problems = [p for p in skill.problems(view, stored=True)]
    if problems:
        raise sc.ConfigError("\n".join(problems))
    write_json(root, rel, document)
    return rel


def resolve(skill, args):
    return skill.resolve_root(args.config_dir)


def require_loadable(skill, root):
    sc.check_stamp(skill, root)


# --- verbs ----------------------------------------------------------------------------------------
def cmd_where(skill, args):
    root, source = resolve(skill, args)
    state, detail = skill.classify(root)
    try:
        if skill.layout:
            from fleet_guards.runtime import layout
            data = "layout.json, local root %s" % layout(source_root=str(skill.repo), companion=str(root)).local_root()
        else:
            from fleet_guards.runtime import companion_resolver
            data = companion_resolver(source_root=str(skill.repo)).resolve_data_dir(skill.name)
    except Exception as exc:  # noqa: BLE001  report, never hide
        data = "unresolved (%s)" % type(exc).__name__
    out("config root: %s (%s)" % (root, source))
    out("data:        %s" % data)
    out("state:       %s, %s" % (state, detail))
    return 0


def cmd_init(skill, args):
    root, source = resolve(skill, args)
    if source not in ("explicit", "env"):
        raise sc.ConfigError("init writes only to a root named by --config-dir or %s; found %s by %s"
                             % (skill.x["discovery"]["env"], root, source))
    state, detail = skill.classify(root)
    if state == "current":
        if not args.set:
            out("already initialized at schema %d; nothing to do" % skill.version)
    elif state != "empty":
        hint = "run migrate" if state in ("legacy", "behind") else "inspect it with doctor"
        raise sc.ConfigError("init refuses a %s companion (%s); %s" % (state, detail, hint))
    else:
        root = Path(root)
        (root / sc.MARKER).write_text(skill.name + "\n", encoding="utf-8", newline="\n")
        write_json(root, sc.STAMP, stamp_value(skill))
        if not (root / ".gitignore").exists():
            (root / ".gitignore").write_text(gitignore(skill), encoding="utf-8", newline="\n")
        if not skill.layout:
            (root / "data").mkdir(exist_ok=True)
            if not any((root / "data").iterdir()):
                (root / "data" / ".gitkeep").write_text("", encoding="utf-8")
        if skill.x.get("secrets") and not skill.layout:
            (root / "secrets").mkdir(exist_ok=True)
            (root / "secrets" / "README.md").write_text(secrets_readme(skill), encoding="utf-8", newline="\n")
        out("initialized %s at schema %d" % (root, skill.version))
    for spec, pointer, value in args.set or []:
        out("set %s" % skill.mask(doc_target(skill, spec)[0], sc.parse_pointer(pointer)))
        change(skill, root, spec, pointer, value)
    missing = missing_required(skill, root)
    for line in missing:
        out("still required: " + line)
    return 0


def secrets_readme(skill):
    lines = ["# Secrets", "", "Names and accepted sources for %s; the first present source wins. "
             "Values never appear here." % skill.name, ""]
    for name, spec in skill.x.get("secrets", {}).items():
        lines.append("- `%s`: %s. Sources: %s." % (name, spec["description"].rstrip("."),
                                                     ", ".join("`%s`" % s for s in spec["sources"])))
    for name, spec in skill.x.get("secrets", {}).items():
        for source in spec["sources"]:
            if sc.source_ref(source):
                lines.append("- `%s` is read from `%s`." % (source, skill.rows[sc.source_ref(source)[0]]["path_pattern"]))
    return "\n".join(lines) + "\n"


def missing_required(skill, root, environ=None):
    environ = os.environ if environ is None else environ
    raw = skill.read_documents(root)
    view, _ = skill.effective(raw, environ, {})
    lines = []
    for doc, parts, node in skill.required_without_default():
        value = view.get(doc)
        for part in parts:
            value = value.get(part) if isinstance(value, dict) else None
        if value is None:
            line = "%s set %s /%s <value>" % (skill.cli, doc, "/".join(parts))
            if node.get("x-env"):
                line += " (or env %s)" % node["x-env"]
            lines.append(line)
    return lines


def cmd_set(skill, args):
    root, _ = resolve(skill, args)
    require_loadable(skill, root)
    change(skill, root, args.doc, args.pointer, args.value)
    out("wrote %s" % skill.mask(doc_target(skill, args.doc)[0], sc.parse_pointer(args.pointer)))
    return 0


def cmd_unset(skill, args):
    root, _ = resolve(skill, args)
    require_loadable(skill, root)
    change(skill, root, args.doc, args.pointer, remove=True)
    out("removed %s" % skill.mask(doc_target(skill, args.doc)[0], sc.parse_pointer(args.pointer)))
    return 0


def cmd_show(skill, args):
    root, source = resolve(skill, args)
    require_loadable(skill, root)
    raw = skill.read_documents(root)
    problems = skill.problems(raw, stored=True)
    view, more = skill.effective(raw, os.environ, {}) if not problems else (raw, [])
    out("# effective view of %s (%s)" % (root, source))
    out(json.dumps(view, indent=2, ensure_ascii=False))
    for p in problems + more:
        out("problem: " + p)
    return 1 if problems or more else 0


def cmd_doctor(skill, args):
    root, source = resolve(skill, args)
    out("config root: %s (%s)" % (root, source))
    try:
        if skill.layout:
            from fleet_guards.runtime import layout
            lay = layout(source_root=str(skill.repo), companion=str(root))
            out("layout:      %d nodes; local root %s" % (len(lay.nodes), lay.local_root()))
        else:
            from fleet_guards.runtime import companion_resolver
            out("data dir:    %s" % companion_resolver(source_root=str(skill.repo)).resolve_data_dir(skill.name))
    except Exception as exc:  # noqa: BLE001
        out("%s unresolved (%s: %s)" % ("layout:" if skill.layout else "data dir:", type(exc).__name__, exc))
    state, detail = skill.classify(root)
    out("stamp:       %s, %s" % (state, detail))
    try:
        sc.check_stamp(skill, root)
    except sc.ConfigProblem as exc:
        out("not ready: %s" % exc)
        return 1
    raw = skill.read_documents(root)
    stored = skill.problems(raw, stored=True)
    out("stored:      %s" % ("valid" if not stored else "%d problem(s)" % len(stored)))
    for p in stored:
        out("  " + p)
    ready = not stored
    if not stored:
        _, effective = skill.effective(raw, os.environ, {})
        out("effective:   %s" % ("valid under this environment" if not effective else "%d problem(s)" % len(effective)))
        for p in effective:
            out("  " + p)
        ready = not effective
    for aid, spec in skill.x.get("assets", {}).items():
        rel = skill.rows[sc.ref_of(spec)]["path_pattern"]
        present = (Path(root) / rel).is_file()
        out("asset %s: %s%s" % (aid, "present" if present else "absent", " (required)" if spec["required"] else ""))
        ready = ready and (present or not spec["required"])
    for name, spec in skill.x.get("secrets", {}).items():
        found = [s for s in spec["sources"] if sc.read_secret_source(skill, root, s, os.environ)]
        out("secret %s: %s" % (name, "provided by %s" % found[0] if found else "no source present: %s" % ", ".join(spec["sources"])))
    out("READY" if ready else "NOT READY")
    return 0 if ready else 1


# --- migrate --------------------------------------------------------------------------------------
def git(root, *args, check=True):
    p = subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True)
    if check and p.returncode:
        raise sc.ConfigError("git %s failed: %s" % (args[0], (p.stderr or p.stdout).strip()))
    return p


def leaves(value, prefix=()):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from leaves(v, prefix + (k,))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from leaves(v, prefix + (i,))
    else:
        yield prefix, value


def static_names(skill, chain):
    """Names a report may print: schema property names and the segments of declared retire entries."""
    names = set()

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("properties"), dict):
                names.update(node["properties"])
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(skill.schema)
    for t in chain:
        for entry in t.get("retire", []):
            names.update(s for s in entry.rpartition("#")[2].split("/") if s)
    return names


def masked(parts, names):
    """A pointer with collection indexes and every key that is not a static name shown as `*`."""
    return "/" + "/".join(str(p) if isinstance(p, str) and p in names else "*" for p in parts)


def shown_path(skill, rel):
    """A companion path as the report prints it: a path under a `*` storage row or migration source
    becomes that pattern, so a collection key never reaches the report."""
    patterns = [r["path_pattern"] for r in skill.rows.values()] +         [s for t in skill.migrations for s in t.get("sources", [])]
    for pattern in patterns:
        if "*" in pattern and sc.pattern_regex(pattern).match(rel):
            return pattern
    return rel


def expand_sources(root, chain):
    """{companion path: declared source}; a source with `*` names every matching tracked-tree file."""
    found = {}
    for pattern in sorted({s for t in chain for s in t.get("sources", [])}):
        if "*" not in pattern:
            found[pattern] = pattern
            continue
        regex = sc.pattern_regex(pattern)
        for p in Path(root).rglob("*"):
            rel = p.relative_to(root).as_posix()
            if p.is_file() and ".git" not in p.relative_to(root).parts and regex.match(rel):
                found[rel] = pattern
    return found


def shown_paths(skill, rels):
    counts = {}
    for rel in rels:
        key = shown_path(skill, rel)
        counts[key] = counts.get(key, 0) + 1
    return ["%s (%d files)" % (k, n) if "*" in k else k for k, n in sorted(counts.items())]


def read_tree(root, paths):
    tree = {}
    for rel in paths:
        path = Path(root) / rel
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            try:
                tree[rel] = json.loads(text) if rel.endswith(".json") else text
            except ValueError:
                raise sc.ConfigError("%s is not valid JSON; fix it in the companion and rerun" % rel) from None
    return tree


def expand_move(root, rule):
    """The concrete moves of one data_moves rule. A `from` whose last segment holds `*`
    (`exports/*.json.gz`) names every tracked file in that folder whose name matches, and its `to`
    ends with `/`: each file keeps its name there. The rule never lists a file, so a migration names
    no real key; the expanded moves go only to this clone's plan.json."""
    if "*" not in rule["from"]:
        return [rule]
    folder, _, name = rule["from"].rpartition("/")
    if "*" in folder or not rule["to"].endswith("/"):
        raise sc.ConfigError("data move %s: only the last segment may hold *, and the target must end with /" % rule["from"])
    listed = subprocess.run(["git", "ls-files", "-z", "--", folder or "."], cwd=str(root), capture_output=True,
                            encoding="utf-8")
    if listed.returncode:
        raise sc.ConfigError("git ls-files failed: %s" % listed.stderr.strip())
    return [{"from": rel, "to": rule["to"] + rel.rpartition("/")[2]} for rel in sorted(listed.stdout.split("\0"))
            if rel and rel.rpartition("/")[0] == folder and fnmatch.fnmatchcase(rel.rpartition("/")[2], name)]


def plan(skill, root, args):
    state, detail = skill.classify(root)
    if state in ("current", "empty"):
        return state, None
    if state not in ("legacy", "behind"):
        raise sc.ConfigError("migrate refuses a %s companion (%s)" % (state, detail))
    start = 0 if state == "legacy" else skill.stamp(root)["schema_version"]
    chain = [t for t in skill.migrations if t["from"] >= start]
    if not chain or chain[-1]["to"] != skill.version:
        raise sc.ConfigError("migrations.json has no path from schema %d to %d" % (start, skill.version))
    doc_paths = [skill.doc_pattern(d) for d in skill.documents() if not skill.is_collection(d)]
    for doc in skill.documents():
        if skill.is_collection(doc):
            regex = sc.pattern_regex(skill.doc_pattern(doc))
            doc_paths += [p.relative_to(root).as_posix() for p in Path(root).rglob("*")
                          if p.is_file() and regex.match(p.relative_to(root).as_posix())]
    source_of = expand_sources(root, chain)
    sources = sorted(source_of)
    tree = read_tree(root, sorted(set(doc_paths) | set(sources)))
    original = copy.deepcopy(tree)
    conflicts, moves, env_set, deletes = [], [], [], []
    for t in chain:
        if t["kind"] == "transform" and t.get("module"):
            path = skill.repo / skill.skill_dir / "config" / "migrations" / t["module"]
            spec = importlib.util.spec_from_file_location("_migration_%d" % t["to"], path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            tree = module.migrate(tree, {"from": t["from"], "to": t["to"], "prefer": list(args.prefer or []),
                                         "skill": skill.name})
        for change_ in t.get("default_changes", []):
            doc, _, pointer = change_["pointer"].partition("/")
            rel = skill.doc_pattern(doc)
            if change_["existing"] == "keep":
                target = tree.setdefault(rel, {})
                parts = pointer.split("/")
                for part in parts[:-1]:
                    target = target.setdefault(part, {})
                target.setdefault(parts[-1], change_["old"])
        for name in t.get("legacy_env", []):
            if name in os.environ:
                env_set.append(name)
                values = {json.dumps(v) for f in tree.values() for _, v in leaves(f)}
                if json.dumps(os.environ[name]) not in values:
                    conflicts.append("legacy env %s is set and no file holds its value; move it into the "
                                     "companion or unset it, then rerun" % name)
        for move in (m for rule in t.get("data_moves", []) for m in expand_move(root, rule)):
            src, dst = (Path(root) / move["from"]).exists(), (Path(root) / move["to"]).exists()
            if src and dst:
                conflicts.append("data move target %s already exists beside its source; nothing is merged" % move["to"])
            elif src:
                moves.append(move)
        for rel in t.get("data_deletes", []):
            if (Path(root) / rel).is_file():
                deletes.append(rel)
    writes = {p: v for p, v in tree.items() if p not in original or original[p] != v}
    removes = sorted(p for p in original if p not in tree)
    for rel in [*writes, *removes] + [m[k].rpartition("/")[0] if "*" in m["from"] else m[k]
                                      for t in chain for m in t.get("data_moves", []) for k in ("from", "to")]:
        inside(root, rel)
    retired = {r for t in chain for r in t.get("retire", [])}
    result_values = {json.dumps(v) for f in tree.values() for _, v in leaves(f)}
    unmatched, names = [], static_names(skill, chain)
    for rel in sources:
        if rel in original and rel in removes and not isinstance(original[rel], str):
            for parts, value in leaves(original[rel]):
                shown = masked(parts, names)
                if shown in retired or "%s#%s" % (source_of[rel], shown) in retired:
                    continue
                if json.dumps(value) not in result_values:
                    unmatched.append("%s %s" % (source_of[rel], shown))
    view = {}
    for doc in skill.documents():
        pattern = skill.doc_pattern(doc)
        if skill.is_collection(doc):
            regex = sc.pattern_regex(pattern)
            items = {regex.match(p).group(1): v for p, v in tree.items() if regex.match(p)}
            if items:
                view[doc] = items
        elif pattern in tree:
            view[doc] = tree[pattern]
    stored = skill.problems(view, stored=True)
    return state, {"chain": chain, "start": start, "writes": writes, "removes": removes + sorted(set(deletes)), "moves": moves,
                   "unmatched": unmatched, "conflicts": conflicts, "env_set": env_set, "stored": stored,
                   "reads": sorted(original)}


# --- migration workspace and local files ----------------------------------------------------------
LOCAL = "local:"


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def machine():
    return os.environ.get("CLAUDE_MACHINE_ID") or socket.gethostname().lower()


def compiled_layout(skill, root):
    from fleet_guards.runtime import layout_module
    return layout_module().load(skill.repo, companion=Path(root))


def workspace_root(root):
    return Path(git(root, "rev-parse", "--absolute-git-dir").stdout.strip()) / "skill-migrate"


def workspace(root, start, end):
    return workspace_root(root) / ("v%d-v%d" % (start, end))


REINSTALLED = {"__pycache__", "node_modules", ".pytest_cache"}


def untracked_files(root):
    """Untracked companion files, ignored or not: what a clone of the remote does not carry. Bytecode
    and installed packages are rebuilt, not moved."""
    listed = git(root, "ls-files", "-z", "--others").stdout.split("\0")
    return sorted(r for r in listed if r and not REINSTALLED & set(r.split("/")) and not r.endswith(".pyc"))


def inventory(skill, root):
    """Every untracked companion file and every file under the machine-local root, with size and sha256."""
    rows = []
    for rel in untracked_files(root):
        path = Path(root) / rel
        if path.is_file():
            rows.append({"area": "companion", "path": rel, "size": path.stat().st_size, "sha256": sha256_file(path)})
    if skill.layout:
        local = compiled_layout(skill, root).local_root()
        if local.is_dir():
            for path in sorted(local.rglob("*")):
                if path.is_file():
                    rows.append({"area": "local", "path": path.relative_to(local).as_posix(),
                                 "size": path.stat().st_size, "sha256": sha256_file(path)})
    return rows


def record_local(skill, root, start, phase):
    """Write this machine's local-map.json for the transition start -> current version once; return its path."""
    ws = workspace(root, start, skill.version)
    target = ws / "local-map.json"
    if target.exists():
        return target, False
    ws.mkdir(parents=True, exist_ok=True)
    stamp = skill.stamp(root)
    value = {"skill": skill.name, "machine": machine(), "recorded": now(), "phase": phase,
             "from_version": start, "to_version": skill.version,
             "stamp": stamp if isinstance(stamp, dict) else None, "files": inventory(skill, root)}
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, target)
    return target, True


def progress(ws, **row):
    ws.mkdir(parents=True, exist_ok=True)
    with open(ws / "progress.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(dict(row, at=now(), machine=machine()), ensure_ascii=False) + "\n")


def moved(rule, key):
    """key after one move rule, or None. Rules are prefixes; a `*` segment matches one segment and
    fills the next `*` of the target; a segment holding `*` within a name (`*.json.gz`) matches by
    pattern, and a target ending with `/` keeps the matched name."""
    src, dst = rule["from"].rstrip("/").split("/"), rule["to"].rstrip("/").split("/")
    parts = key.split("/")
    if len(parts) < len(src) or any(s != k and not ("*" in s and fnmatch.fnmatchcase(k, s)) for s, k in zip(src, parts)):
        return None
    if rule["to"].endswith("/"):
        return "/".join(dst + parts[len(src) - 1:])
    caught = iter(k for s, k in zip(src, parts) if s == "*")
    return "/".join([next(caught) if d == "*" else d for d in dst] + parts[len(src):])


def local_destination(chain, key):
    """Where a recorded file belongs after the chain, through data_moves and local_moves; a
    local_moves target starting with local: lands under the machine-local root."""
    for t in chain:
        for rule in t.get("data_moves", []) + t.get("local_moves", []):
            target = moved(rule, key)
            if target is not None:
                key = target
                break
    return key


def absolute(skill, root, key):
    if key.startswith(LOCAL):
        local = compiled_layout(skill, root).local_root()
        target = Path(os.path.realpath(local / key[len(LOCAL):]))
        if Path(os.path.realpath(local)) not in target.parents:
            raise sc.ConfigError("%s would be written outside the machine-local root" % key)
        return target
    return inside(root, key)


def move_local(skill, root, mapping):
    """Move each recorded untracked file to its node; return the problems left for the owner."""
    ws = mapping.parent
    value = json.loads(mapping.read_text(encoding="utf-8"))
    chain = [t for t in skill.migrations if t["from"] >= value["from_version"]]
    lay = compiled_layout(skill, root) if skill.layout else None
    problems, moved = [], 0
    for row in value["files"]:
        key = row["path"] if row["area"] == "companion" else LOCAL + row["path"]
        dest_key = local_destination(chain, key)
        src, dst = absolute(skill, root, key), absolute(skill, root, dest_key)
        here = src.is_file() and sha256_file(src)
        there = dst.is_file() and sha256_file(dst)
        if dest_key != key:
            if here and here != row["sha256"]:
                problems.append("%s changed since it was recorded (%s, now %s); move it by hand" % (key, row["sha256"][:12], here[:12]))
                continue
            if there and there != row["sha256"]:
                problems.append("%s exists with other bytes (%s) than %s (%s)" % (dest_key, there[:12], key, row["sha256"][:12]))
                continue
            if there and here:
                src.unlink()  # interrupted: the destination is expected and the source still matches
            elif here:
                dst.parent.mkdir(parents=True, exist_ok=True)
                os.replace(src, dst)
            elif not there:
                problems.append("%s vanished and %s is absent; restore it from another copy" % (key, dest_key))
                continue
            if here:
                moved += 1
                progress(ws, op="move", source=key, destination=dest_key, sha256=row["sha256"])
        if lay is not None and not dest_key.startswith(LOCAL) and lay.owner(dst) is None:
            problems.append("no layout node owns %s; move it to its node by hand or delete it" % dest_key)
    out("local files: %d recorded, %d moved" % (len(value["files"]), moved))
    if skill.layout:
        staged = set(git(root, "diff", "--cached", "--name-only").stdout.split())
        problems += ["local secret %s is not ignored or is staged" % r for r in local_secret_files(skill, root)
                     if r in staged or git(root, "check-ignore", "-q", "--", r, check=False).returncode]
    return problems


def cmd_inventory_local(skill, root):
    state, detail = skill.classify(root)
    if state not in ("legacy", "behind", "current"):
        raise sc.ConfigError("inventory refuses a %s companion (%s)" % (state, detail))
    start = {"legacy": 0, "behind": (skill.stamp(root) or {}).get("schema_version", 0)}.get(state)
    phase = "before"
    if state == "current":
        last = [t for t in skill.migrations if t["to"] == skill.version]
        start, phase = (last[0]["from"] if last else skill.version), "after"
    target, written = record_local(skill, root, start, phase)
    value = json.loads(target.read_text(encoding="utf-8"))
    if not written:
        out("already recorded %s (%s); delete it to record again" % (target, value["recorded"]))
        return 0
    out("recorded %d untracked and machine-local files (%s the migration) in %s"
        % (len(value["files"]), phase, target))
    for row in value["files"]:
        out("  %-9s %s (%d bytes)" % (row["area"], shown_path(skill, row["path"]), row["size"]))
    return 0


def cmd_local_only(skill, root):
    state, detail = skill.classify(root)
    if state != "current":
        raise sc.ConfigError("--local-only runs after pulling the migrated companion; this one is %s (%s)" % (state, detail))
    ws_root = workspace_root(root)
    maps = sorted(p for p in ws_root.glob("*/local-map.json")) if ws_root.is_dir() else []
    maps = [p for p in maps if json.loads(p.read_text(encoding="utf-8")).get("phase") == "before"
            and json.loads(p.read_text(encoding="utf-8")).get("to_version") == skill.version]
    if not maps:
        raise sc.ConfigError("no local-map.json recorded before the migration in %s; run migrate --inventory-local "
                             "before pulling the migration commit, or move the untracked files by hand" % ws_root)
    problems = []
    for mapping in maps:
        problems += move_local(skill, root, mapping)
    for line in problems:
        out("PROBLEM: " + line)
    if not problems:
        progress(maps[-1].parent, op="local-only", result="done")
    return 1 if problems else 0


def cmd_finish(skill, root):
    ws_root = workspace_root(root)
    if not ws_root.is_dir():
        out("no migration workspace in %s" % ws_root)
        return 0
    shutil.rmtree(ws_root)
    out("deleted %s" % ws_root)
    return 0


def cmd_migrate(skill, args):
    root, source = resolve(skill, args)
    root = Path(root)
    if args.inventory_local:
        return cmd_inventory_local(skill, root)
    if args.finish:
        return cmd_finish(skill, root)
    if args.local_only:
        if not args.apply:
            raise sc.ConfigError("--local-only moves files; pass it with --apply")
        return cmd_local_only(skill, root)
    state, p = plan(skill, root, args)
    if p is None:
        out("companion is %s; nothing to migrate" % state)
        return 0
    out("companion %s (%s) is %s" % (root, source, state))
    out("transitions: " + ", ".join("%d->%d %s" % (t["from"], t["to"], t["kind"]) for t in p["chain"]))
    for rel in shown_paths(skill, p["writes"]):
        out("  write  %s" % rel)
    out("  write  %s (stamp, schema %d)" % (sc.STAMP, skill.version))
    if skill.layout:
        out("  write  .gitignore (from layout.json, before anything moves)")
        if not (root / sc.MARKER).exists():
            out("  write  %s" % sc.MARKER)
    for rel in shown_paths(skill, p["removes"]):
        out("  remove %s" % rel)
    for m in p["moves"]:
        out("  move   %s -> %s" % (m["from"], m["to"]))
    for line in p["unmatched"]:
        out("  no counterpart in the result: %s" % line)
    for name in p["env_set"]:
        out("  legacy env set: %s" % name)
    out("stored schema: %s" % ("valid" if not p["stored"] else "; ".join(p["stored"])))
    for c in p["conflicts"]:
        out("CONFLICT: " + c)
    if p["conflicts"] or p["stored"]:
        return 1
    if not args.apply:
        out("dry run; rerun with --apply to write in place")
        return 0
    previous = (skill.stamp(root) or {}).get("release") if state == "behind" else args.previous_release
    if state == "legacy" and not previous:
        raise sc.ConfigError("a legacy companion needs --previous-release <the installed release before this one>")
    if git(root, "rev-parse", "--is-inside-work-tree", check=False).returncode:
        raise sc.ConfigError("%s is not a git working tree; migrate stages its changes with git" % root)
    existing = sorted(set(p["reads"]) | {m["from"] for m in p["moves"]}
                      | {r for r in p["writes"] if (root / r).exists()} | ({sc.STAMP} if (root / sc.STAMP).exists() else set()))
    refused = [r for r in existing if git(root, "ls-files", "--error-unmatch", "--", r, check=False).returncode]
    dirty = git(root, "status", "--porcelain", "--", *existing).stdout.strip() if existing else ""
    if refused or dirty:
        for r in shown_paths(skill, refused):
            out("REFUSED: %s is untracked or ignored; commit or delete it, then rerun" % r)
        if dirty:
            out("REFUSED: uncommitted changes in the planned paths; commit them, then rerun")
        return 1
    mapping, _ = record_local(skill, root, p["start"], "before")
    ws = mapping.parent
    preimages = ws / "preimages"
    for rel in sorted(set(p["removes"]) | {r for r in p["writes"] if (root / r).is_file()}):
        if (root / rel).is_file() and not (preimages / rel).exists():
            (preimages / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / rel, preimages / rel)
    (ws / "plan.json").write_text(json.dumps({
        "recorded": now(), "from_version": p["start"], "to_version": skill.version, "release": skill.release,
        "moves": p["moves"], "removes": [{"path": r, "sha256": sha256_file(root / r)} for r in p["removes"]],
        "writes": sorted(p["writes"])}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    out("workspace %s: local-map.json, plan.json, preimages/" % ws)
    new = []
    for rel, value in p["writes"].items():
        if not (root / rel).exists():
            new.append(rel)
        if isinstance(value, str):
            target = inside(root, rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(value, encoding="utf-8", newline="\n")
        else:
            write_json(root, rel, value)
    if not (root / sc.STAMP).exists():
        new.append(sc.STAMP)
    write_json(root, sc.STAMP, stamp_value(skill))
    if skill.layout:
        # Ignore rules first: the target layout's .gitignore is written before anything moves.
        (root / ".gitignore").write_text(gitignore(skill), encoding="utf-8", newline="\n")
        if not (root / sc.MARKER).exists():
            (root / sc.MARKER).write_text(skill.name + "\n", encoding="utf-8", newline="\n")
            new.append(sc.MARKER)
        p["writes"].update({".gitignore": None, sc.MARKER: None})
    for m in p["moves"]:
        inside(root, m["from"])
        inside(root, m["to"]).parent.mkdir(parents=True, exist_ok=True)
        git(root, "mv", m["from"], m["to"])
        new.append(m["to"])
    if p["removes"]:
        git(root, "rm", "-q", "--", *p["removes"])
    git(root, "add", "--", *sorted(set(p["writes"]) | {sc.STAMP}))
    progress(ws, op="apply", moves=len(p["moves"]), removes=len(p["removes"]), writes=len(p["writes"]))
    local_problems = move_local(skill, root, mapping)
    for line in local_problems:
        out("PROBLEM: " + line)
    if skill.layout:
        leaked = git(root, "ls-files", "-ci", "--exclude-standard").stdout.split()
        if leaked:
            raise sc.ConfigError("tracked files match the new ignore rules (%d); untrack them or fix layout.json: %s"
                                 % (len(leaked), ", ".join(shown_paths(skill, leaked[:5]))))
        staged = set(git(root, "diff", "--cached", "--name-only").stdout.split())
        exposed = [r for r in local_secret_files(skill, root)
                   if r in staged or git(root, "check-ignore", "-q", "--", r, check=False).returncode]
        if exposed:
            raise sc.ConfigError("local secrets are not ignored or are staged (%d); fix layout.json or unstage: %s"
                                 % (len(exposed), ", ".join(shown_paths(skill, exposed[:5]))))
        out("regenerate the companion README before the commit: companion_readme.py <main-repo> %s" % root)
    restore = sorted(set(existing) | set(p["removes"]))
    out("staged; review with git diff --cached, then commit:")
    out("")
    out("  Migrate config to schema %d" % skill.version)
    out("")
    out("  Skill-Release: %s" % skill.release)
    out("  Previous-Release: %s" % previous)
    out("")
    out("undo before the commit:")
    if restore:
        out("  git restore --source=HEAD --staged --worktree -- %s" % " ".join(restore))
    if new:
        out("  git rm -r -q --cached --ignore-unmatch -- %s" % " ".join(new))
        out("  then delete: %s" % " ".join(new))
    out("  local files moved are listed in %s; move each back by hand" % (ws / "progress.jsonl"))
    return 1 if local_problems else 0


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config-dir", help="the companion root; taken on trust")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="verb", required=True)
    sub.add_parser("where", parents=[common])
    p = sub.add_parser("init", parents=[common])
    p.add_argument("--set", nargs=3, action="append", metavar=("DOC", "POINTER", "VALUE"))
    p = sub.add_parser("set", parents=[common])
    p.add_argument("doc")
    p.add_argument("pointer")
    p.add_argument("value")
    p = sub.add_parser("unset", parents=[common])
    p.add_argument("doc")
    p.add_argument("pointer")
    sub.add_parser("show", parents=[common])
    sub.add_parser("doctor", parents=[common])
    p = sub.add_parser("migrate", parents=[common])
    p.add_argument("--apply", action="store_true")
    p.add_argument("--prefer", action="append", help="source path that wins for a fact with two homes")
    p.add_argument("--previous-release", help="installed release before this one (legacy companions)")
    p.add_argument("--inventory-local", action="store_true",
                   help="record this machine's untracked and machine-local files (path, size, sha256)")
    p.add_argument("--local-only", action="store_true",
                   help="with --apply, after pulling a migrated companion: move this machine's recorded files")
    p.add_argument("--finish", action="store_true",
                   help="delete this clone's migration workspace once every machine has finished")
    args = ap.parse_args(argv)
    skill = sc.Skill(__file__)
    verbs = {"where": cmd_where, "init": cmd_init, "set": cmd_set, "unset": cmd_unset, "show": cmd_show,
             "doctor": cmd_doctor, "migrate": cmd_migrate}
    try:
        return verbs[args.verb](skill, args)
    except sc.ConfigProblem as exc:
        print("%s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
