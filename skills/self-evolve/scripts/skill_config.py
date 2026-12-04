# generated: skill-config loader v2; regenerate, do not edit
"""Read-only configuration loader for this skill. CONFIG.md describes every field.

    cfg = load_config(__file__, cli=vars(args))   # parser built with argument_default=argparse.SUPPRESS
    cfg.get("settings", "/scoring/min_score"); cfg.collection("products"); cfg.path("settings", "/output_dir")
    cfg.secret("chat_bot"); cfg.asset("reply_template")

The schema is config.schema.json at the repository root; files live in the private companion found
through fleet_guards.runtime, at the paths layout.json gives their nodes (storage.contract.json rows in
a repository that has not migrated). Order: resolve and classify the root, parse the present documents,
check them against the stored schema (the schema without `required`), merge declared env and CLI
overrides, materialize always-active groups and fill defaults, validate the effective view, run the
declared cross-field checks, freeze. There is no fallback to repository files, examples or the home
directory. Diagnostics never carry a value: they name the document, the pointer with dynamic
segments as `*`, the keyword and the expected and actual type.

Requires jsonschema>=4.17 and the fleet_guards package.
"""
import copy
import importlib.util
import json
import math
import os
import re
import types
from pathlib import Path

LOADER_VERSION = 2
STAMP = ".skill-config.json"
MARKER = ".companion"
EXIT_SCHEDULED = 75


UNREADABLE_STAMP = {"skill": None}  # identity-compared sentinel: the stamp file exists but is not a JSON object


class ConfigProblem(Exception):
    """Base of every loader failure."""


class ConfigError(ConfigProblem):
    """The configuration is invalid; the message names the fix."""


class Uninitialized(ConfigProblem):
    """No companion was found. Only read-only callers may catch this to exit 0."""


class ConfigVersionError(ConfigProblem):
    """The companion stamp does not match this release; the message names the command."""


def _json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _type_name(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "object"


def pattern_regex(pattern):
    """A storage-contract path pattern as a regex; each `*` captures one segment part."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**", i):
            out += ".*"
            i += 2
        elif pattern[i] == "*":
            out += "([^/]+)"
            i += 1
        elif pattern[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(pattern[i])
            i += 1
    return re.compile(out + r"\Z")


def parse_pointer(pointer):
    if pointer in ("", "/"):
        return []
    if not pointer.startswith("/"):
        raise ConfigError("pointer must start with /")
    return [p.replace("~1", "/").replace("~0", "~") for p in pointer[1:].split("/")]


def freeze(value):
    if isinstance(value, dict):
        return types.MappingProxyType({k: freeze(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(freeze(v) for v in value)
    return value


def thaw(value):
    if isinstance(value, (dict, types.MappingProxyType)):
        return {k: thaw(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [thaw(v) for v in value]
    return value


def strip_required(node):
    """The stored schema: the same schema with every `required` removed."""
    if isinstance(node, dict):
        return {k: strip_required(v) for k, v in node.items() if k != "required"}
    if isinstance(node, list):
        return [strip_required(v) for v in node]
    return node


def field_types(node):
    t = node.get("type")
    types_ = t if isinstance(t, list) else [t] if t else []
    return [x for x in types_ if x != "null"] or ["string"]


def parse_text(text, node):
    """Parse an env or command-line string by the field's type; raise ValueError naming the type."""
    want = field_types(node)[0]
    if want == "string":
        return text
    if want == "integer" and re.fullmatch(r"-?[0-9]+", text.strip()):
        return int(text)
    if want == "number":
        try:
            value = float(text) if not re.fullmatch(r"-?[0-9]+", text.strip()) else int(text)
        except ValueError:
            value = None
        if value is not None and math.isfinite(value):
            return value
    if want == "boolean" and text.strip().lower() in ("true", "false", "1", "0"):
        return text.strip().lower() in ("true", "1")
    if want in ("array", "object"):
        try:
            value = json.loads(text)
        except ValueError:
            value = None
        if _type_name(value) == want:
            return value
    raise ValueError("expected %s, got string" % want)


def _validator(schema):
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:
        raise ConfigError("jsonschema is not installed; run: python -m pip install 'jsonschema>=4.17'") from exc
    return Draft202012Validator(schema)


def _violation(err):
    """A masked one-line reason for a jsonschema error: it names types and bounds, never values."""
    if err.validator == "type":
        want = err.validator_value if isinstance(err.validator_value, str) else " or ".join(err.validator_value)
        return "expected %s, got %s" % (want, _type_name(err.instance))
    if err.validator == "additionalProperties":
        return "unknown key"
    if err.validator in ("enum", "const"):
        return "not an allowed value (%s)" % _type_name(err.instance)
    shown = err.validator_value if err.validator in (
        "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "minLength", "maxLength",
        "minItems", "maxItems", "pattern") else None
    return "violates %s%s (%s)" % (err.validator, " %s" % shown if shown is not None else "", _type_name(err.instance))


def layout_rows(repo):
    """{address: row} for the companion nodes of layout.json; a parameter or a tree reads as `*`/`**`."""
    try:
        from fleet_guards.runtime import layout_module
    except ImportError as exc:
        raise ConfigError("the fleet_guards package is not importable; install it, then rerun") from exc
    lay = layout_module().compile_value(_json(repo / "layout.json"))
    rows = {}
    for address, node in lay.nodes.items():
        if node.place != "companion" or not node.template:
            continue
        pattern = re.sub(r"\{[a-z][a-z0-9_]*\}", "*", node.template) + ("/**" if node.shape == "tree" else "")
        pinned, up = False, node
        while up is not None and not pinned:
            pinned, up = up.pinned, up.parent
        rows[address] = {"artifact_id": address, "path_pattern": pattern, "purpose": node.description,
                         "section": node.section, "shape": node.shape, "pinned": pinned}
    return rows


def ref_of(spec):
    """The node address (layout v2) or artifact id (v1) a descriptor entry names."""
    return spec.get("node") or spec.get("artifact")


def source_ref(source):
    """(address or artifact id, key) of a `node:` or `artifact:` secret source; None for env."""
    kind, _, rest = source.partition(":")
    if kind not in ("node", "artifact"):
        return None
    address, _, key = rest.partition("#")
    return address, key


class Skill:
    """The skill's declarations: config.schema.json, its layout (or storage rows) and migrations.json."""

    def __init__(self, start):
        here = Path(os.path.realpath(start))
        here = here if here.is_dir() else here.parent
        repo = next((p for p in (here, *here.parents) if (p / "config.schema.json").is_file()), None)
        if repo is None:
            raise ConfigError("config.schema.json not found above %s" % here)
        self.repo = repo
        self.schema = _json(repo / "config.schema.json")
        self.x = self.schema["x-config"]
        self.name = self.x["skill"]
        self.version = self.x["schema_version"]
        self.layout = (repo / "layout.json").is_file()
        if self.layout:
            self.rows = layout_rows(repo)
        else:
            contract = _json(repo / "storage.contract.json")
            self.rows = {a["artifact_id"]: a for a in contract.get("artifacts", [])}
        cli_rel = self.x.get("commands", {}).get("cli") or "skills/%s/scripts/config_cli.py" % self.name
        self.skill_dir = Path(cli_rel).parent.parent  # skills/<dir>; a multi-skill plugin names its entry dir
        migrations = repo / self.skill_dir / "config" / "migrations.json"
        self.migrations = _json(migrations)["transitions"] if migrations.is_file() else []
        try:
            self.release = "v" + _json(repo / ".claude-plugin" / "plugin.json")["version"]
        except (OSError, ValueError, KeyError):
            self.release = None
        self.stored = strip_required(self.schema)
        self.cli = "python %s" % Path(cli_rel).as_posix()

    # --- schema navigation --------------------------------------------------------------------
    def resolve(self, node):
        while isinstance(node, dict) and "$ref" in node:
            ref = node["$ref"]
            if not ref.startswith("#/"):
                raise ConfigError("only local $ref is allowed: %s" % ref)
            target = self.schema
            for part in parse_pointer(ref[1:]):
                target = target[part]
            siblings = {k: v for k, v in node.items() if k != "$ref"}
            node = dict(target, **siblings) if siblings else target
        return node

    def documents(self):
        return self.x.get("documents", {})

    @staticmethod
    def ref_of(spec):
        return ref_of(spec)

    @staticmethod
    def source_ref(source):
        return source_ref(source)

    def doc_pattern(self, doc):
        return self.rows[ref_of(self.documents()[doc])]["path_pattern"]

    def is_collection(self, doc):
        return "*" in self.doc_pattern(doc)

    def doc_schema(self, doc):
        node = self.resolve(self.schema["properties"][doc])
        return self.resolve(node["additionalProperties"]) if self.is_collection(doc) else node

    def node_at(self, doc, parts):
        """The schema node under a document for pointer parts, or None."""
        node = self.doc_schema(doc)
        for part in parts:
            node = self.resolve(node)
            props = node.get("properties", {})
            if part in props:
                node = props[part]
            elif isinstance(node.get("additionalProperties"), dict):
                node = node["additionalProperties"]
            elif "items" in node:
                node = node["items"]
            else:
                return None
        return self.resolve(node)

    def mask(self, doc, parts):
        """The display location `<path> /a/*/b` with dynamic segments as `*`."""
        node, shown = self.doc_schema(doc), []
        for part in parts:
            node = self.resolve(node) if node else {}
            props = node.get("properties", {}) if isinstance(node, dict) else {}
            if isinstance(part, str) and part in props:
                shown.append(part)
                node = props[part]
            elif isinstance(node, dict) and isinstance(node.get("additionalProperties"), dict):
                shown.append("*")
                node = node["additionalProperties"]
            elif isinstance(node, dict) and "items" in node:
                shown.append("*")
                node = node["items"]
            else:
                shown.append("*")
                node = {}
        return "%s /%s" % (self.doc_pattern(doc), "/".join(shown)) if shown else self.doc_pattern(doc)

    def walk_leaves(self, doc=None, node=None, parts=(), under_dynamic=False):
        """Yield (doc, parts, node, under_dynamic) for every leaf of every single document."""
        docs = [doc] if doc else list(self.documents())
        for d in docs:
            dyn = under_dynamic or self.is_collection(d)
            start = node if node is not None else self.doc_schema(d)
            stack = [(tuple(parts), self.resolve(start), dyn)]
            while stack:
                path, n, dynamic = stack.pop(0)
                if n.get("type") == "object" and "properties" in n:
                    for k, sub in n["properties"].items():
                        stack.append((path + (k,), self.resolve(sub), dynamic))
                    if isinstance(n.get("additionalProperties"), dict):
                        stack.append((path + ("*",), self.resolve(n["additionalProperties"]), True))
                elif n.get("type") == "object" and isinstance(n.get("additionalProperties"), dict):
                    stack.append((path + ("*",), self.resolve(n["additionalProperties"]), True))
                elif n.get("type") == "array" and isinstance(n.get("items"), dict) and \
                        self.resolve(n["items"]).get("type") == "object":
                    yield d, path, n, dynamic
                    stack.append((path + ("*",), self.resolve(n["items"]), True))
                else:
                    yield d, path, n, dynamic

    def overrides(self):
        """[(doc, parts, node, kind, name)] for every x-env and x-cli override."""
        out = []
        for doc, parts, node, _dyn in self.walk_leaves():
            for kind in ("x-env", "x-cli"):
                if node.get(kind):
                    out.append((doc, parts, node, kind, node[kind]))
        return out

    def required_without_default(self):
        """[(doc, parts, node)] for each required leaf with no default in an always-active group."""
        out = []
        for doc in self.documents():
            if self.is_collection(doc):
                continue
            stack = [((), self.doc_schema(doc))]
            while stack:
                path, n = stack.pop(0)
                for k in n.get("required", []):
                    sub = self.resolve(n.get("properties", {}).get(k, {}))
                    if sub.get("type") == "object" and "properties" in sub:
                        continue
                    out.append((doc, path + (k,), sub))
                for k, sub in n.get("properties", {}).items():
                    sub = self.resolve(sub)
                    if sub.get("type") == "object" and "properties" in sub and not sub.get("x-optional"):
                        stack.append((path + (k,), sub))
        return out

    # --- companion files ------------------------------------------------------------------------
    def resolve_root(self, explicit=None):
        """(root, source) or raise Uninitialized."""
        try:
            from fleet_guards.runtime import companion_resolver
        except ImportError as exc:
            raise ConfigError("the fleet_guards package is not importable; install it, then rerun") from exc
        prefix = self.name.upper().replace("-", "_")
        if self.layout and not explicit and os.environ.get(prefix + "_DATA_DIR"):
            raise ConfigError("%s_DATA_DIR is retired for skills with layout.json; rename it to %s_CONFIG and "
                              "point it at the companion root" % (prefix, prefix))
        try:
            found = companion_resolver(source_root=str(self.repo)).resolve_config_root(self.name, explicit=explicit)
        except (RuntimeError, ValueError, OSError) as exc:
            raise ConfigError(str(exc)) from None
        if found is None:
            raise Uninitialized(
                "%s has no configuration companion. Create an empty private repository, clone it, then run: "
                "%s init --config-dir <clone>" % (self.name, self.cli))
        return found

    def stamp(self, root):
        path = Path(root) / STAMP
        if not path.is_file():
            return None
        try:
            value = _json(path)
        except (OSError, ValueError):
            return UNREADABLE_STAMP
        return value if isinstance(value, dict) else UNREADABLE_STAMP

    def legacy_markers(self):
        return [m for t in self.migrations for m in t.get("legacy_markers", [])]

    def declared_patterns(self):
        return [pattern_regex(r["path_pattern"]) for r in self.rows.values()]

    def classify(self, root):
        """(state, detail): wrong-skill, current, behind, ahead, legacy, empty or unrecognized."""
        root = Path(root)
        stamp = self.stamp(root)
        if stamp is UNREADABLE_STAMP:
            return "unrecognized", "the stamp is not a JSON object"
        if stamp is not None:
            if stamp.get("skill") != self.name:
                return "wrong-skill", "the stamp names another skill"
            v = stamp.get("schema_version")
            if type(v) is not int:
                return "unrecognized", "the stamp has no integer schema_version"
            if v == self.version:
                return "current", "schema %d" % v
            return ("behind" if v < self.version else "ahead"), "stamp schema %d, release schema %d" % (v, self.version)
        files = [p.relative_to(root).as_posix() for p in root.rglob("*")
                 if p.is_file() and ".git" not in p.relative_to(root).parts]
        markers = [pattern_regex(m) for m in self.legacy_markers()]
        if any(m.match(f) for m in markers for f in files):
            return "legacy", "legacy files present"
        allowed_top = {".git", "README.md", ".gitignore", ".gitattributes", MARKER, "secrets", "automation", "data",
                       "notes"}
        stray = sorted({f.split("/")[0] for f in files} - allowed_top)
        declared = self.declared_patterns()
        data_hits = [f for f in files if f.startswith("data/") and f != "data/.gitkeep"
                     and any(r.match(f) for r in declared)]
        if not stray and not data_hits:
            return "empty", "nothing but baseline files"
        return "unrecognized", "unexpected entries: %s" % ", ".join(stray or ["declared data without a stamp"])

    def read_documents(self, root):
        """{doc: value} for present documents; a collection is {key: value}."""
        root, out = Path(root), {}
        for doc in self.documents():
            pattern = self.doc_pattern(doc)
            if "*" not in pattern:
                path = root / pattern
                if path.is_file():
                    out[doc] = self._parse(path, pattern)
                continue
            regex, base = pattern_regex(pattern), root / pattern.split("*")[0].rsplit("/", 1)[0]
            items = {}
            if base.is_dir():
                for path in sorted(base.rglob("*")):
                    m = regex.match(path.relative_to(root).as_posix())
                    if m and path.is_file():
                        items[m.group(1)] = self._parse(path, pattern)
            if items:
                out[doc] = items
        return out

    @staticmethod
    def _parse(path, shown):
        try:
            return _json(path)
        except ValueError as exc:
            raise ConfigError("%s: not valid JSON (line %s)" % (shown, getattr(exc, "lineno", "?"))) from None

    # --- validation -------------------------------------------------------------------------------
    def problems(self, view, stored):
        """Masked diagnostics for a {doc: value} view."""
        validator = _validator(self.stored if stored else self.schema)
        out = []
        for err in sorted(validator.iter_errors(view), key=lambda e: [str(p) for p in e.absolute_path]):
            out.extend(self.describe(err))
        return out

    def describe(self, err):
        path = list(err.absolute_path)
        if not path:
            if err.validator == "required":
                return ["%s: required document" % self.doc_pattern(d)
                        for d in err.validator_value if d not in (err.instance or {})]
            return ["configuration: violates %s" % err.validator]
        doc, rest = path[0], path[1:]
        if doc not in self.documents():
            return ["unknown document"]
        if self.is_collection(doc):
            rest = rest[1:]
        where = self.mask(doc, rest)
        if err.validator == "required":
            out = []
            for name in err.validator_value:
                if isinstance(err.instance, dict) and name in err.instance:
                    continue
                node = self.node_at(doc, rest + [name]) or {}
                scope = node.get("x-scope", "group")
                line = "%s: required (%s, no default)" % (self.mask(doc, rest + [name]), scope)
                if not self.is_collection(doc) and node.get("type") != "object":
                    ptr = "/" + "/".join(str(p) for p in rest + [name])
                    line += "; run %s set %s %s <value>" % (self.cli, doc, ptr)
                    if node.get("x-env"):
                        line += " or set %s" % node["x-env"]
                out.append(line)
            return out
        return ["%s: %s" % (where, _violation(err))]

    # --- the effective view ---------------------------------------------------------------------
    def apply_overrides(self, view, environ, cli):
        problems = []
        for doc, parts, node, kind, name in self.overrides():
            if kind == "x-env":
                if name not in environ:
                    continue
                raw, label = environ[name], "env %s" % name
            else:
                dest = name.lstrip("-").replace("-", "_")
                if dest not in cli:
                    continue
                raw, label = cli[dest], "flag %s" % name
            try:
                value = parse_text(raw, node) if isinstance(raw, str) else raw
            except ValueError as exc:
                problems.append("%s: %s" % (label, exc))
                continue
            leaf = dict(strip_required(node), **{k: self.schema[k] for k in ("$defs", "definitions")
                                                 if k in self.schema})
            errors = list(_validator(leaf).iter_errors(value))
            if errors:
                problems += ["%s: %s" % (label, _violation(e)) for e in errors]
                continue
            target = view.setdefault(doc, {})
            for part in parts[:-1]:
                target = target.setdefault(part, {})
            target[parts[-1]] = value
        return problems

    def fill(self, node, inst):
        node = self.resolve(node)
        if isinstance(inst, dict):
            props = node.get("properties", {})
            for key, sub in props.items():
                sub = self.resolve(sub)
                if sub.get("type") == "object" and "properties" in sub:
                    if key not in inst and not sub.get("x-optional"):
                        inst[key] = {}
                    if key in inst:
                        self.fill(sub, inst[key])
                elif key not in inst and "default" in sub:
                    inst[key] = copy.deepcopy(sub["default"])
            extra = node.get("additionalProperties")
            if isinstance(extra, dict):
                for key, value in inst.items():
                    if key not in props:
                        self.fill(extra, value)
        elif isinstance(inst, list) and isinstance(node.get("items"), dict):
            for value in inst:
                self.fill(node["items"], value)

    def effective(self, raw, environ, cli):
        """(view, problems) after overrides, materialization, defaults and effective validation."""
        view = copy.deepcopy(raw)
        problems = self.apply_overrides(view, environ, cli)
        for doc in self.documents():
            node = self.resolve(self.schema["properties"][doc])
            if doc not in view and not node.get("x-optional"):
                view[doc] = {}
            if doc in view:
                self.fill(node, view[doc])
        problems += self.problems(view, stored=False)
        if not problems:
            problems += self.run_checks(view)
        return view, problems

    def run_checks(self, view):
        out = []
        for spec in self.x.get("checks", []):
            path, func = spec.rsplit(":", 1)
            loader = importlib.util.spec_from_file_location("_skill_check_" + re.sub(r"\W", "_", path),
                                                            self.repo / path)
            module = importlib.util.module_from_spec(loader)
            loader.loader.exec_module(module)
            out += [str(m) for m in getattr(module, func)(freeze(copy.deepcopy(view))) or []]
        return out


class Config:
    """The frozen effective view of one companion."""

    def __init__(self, skill, root, source, view, environ):
        self.skill, self.root, self.source, self.view = skill, Path(root), source, freeze(view)
        self._environ = environ

    def get(self, doc, pointer=""):
        value = self.view.get(doc)
        for part in parse_pointer(pointer):
            if isinstance(value, tuple):
                part = int(part)
                value = value[part] if part < len(value) else None
            else:
                value = value.get(part) if value is not None else None
        return value

    def collection(self, doc):
        if not self.skill.is_collection(doc):
            raise ConfigError("%s is not a collection" % doc)
        return self.view.get(doc, types.MappingProxyType({}))

    def path(self, doc, pointer):
        value = self.get(doc, pointer)
        if value is None:
            return None
        node = self.skill.node_at(doc, parse_pointer(pointer)) or {}
        kind = node.get("x-path")
        if kind == "home":
            return Path(os.path.expanduser(value))
        if kind == "external":
            path = Path(os.path.expanduser(value))
            if not path.is_absolute():
                raise ConfigError("%s: an external path must be absolute" % self.skill.mask(doc, parse_pointer(pointer)))
            return path
        target = Path(os.path.realpath(self.root / value))
        if not (target == self.root or self.root in target.parents):
            raise ConfigError("%s: a companion path must stay inside the companion" % self.skill.mask(doc, parse_pointer(pointer)))
        return target

    def asset(self, asset_id):
        spec = self.skill.x.get("assets", {})[asset_id]
        rel = self.skill.rows[ref_of(spec)]["path_pattern"]
        path = self.root / rel
        if spec["required"] and not path.is_file():
            raise ConfigError("asset %s is required: write %s" % (asset_id, rel))
        return path

    def env(self, name):
        if name not in self.skill.x.get("env", {}):
            raise ConfigError("%s is not a declared runtime variable" % name)
        return self._environ.get(name)

    def secret(self, name):
        spec = self.skill.x.get("secrets", {}).get(name)
        if spec is None:
            raise ConfigError("%s is not a declared secret" % name)
        for source in spec["sources"]:
            value = read_secret_source(self.skill, self.root, source, self._environ)
            if value:
                return value
        raise ConfigError("secret %s is not set; provide one of: %s" % (name, ", ".join(spec["sources"])))


def read_secret_source(skill, root, source, environ):
    """The value of one secret source, or None. Callers never print it."""
    kind, _, ref = source.partition(":")
    if kind == "env":
        return environ.get(ref) or None
    artifact, key = source_ref(source)
    path = Path(root) / skill.rows[artifact]["path_pattern"]
    if not path.is_file():
        return None
    # surrogateescape keeps a binary secret (a random salt) lossless: .encode("utf-8", "surrogateescape")
    text = path.read_bytes().decode("utf-8", "surrogateescape")
    if not key:
        return text.strip() or None
    if path.suffix == ".json":
        try:
            value = json.loads(text).get(key)
        except (ValueError, AttributeError):
            return None
        return value if isinstance(value, str) and value else None
    for line in text.splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() == key:
            return value.strip().strip('"').strip("'") or None
    return None


def check_stamp(skill, root):
    state, detail = skill.classify(root)
    if state == "current":
        return
    if state == "behind":
        version = skill.stamp(root)["schema_version"]
        steps = [t for t in skill.migrations if t["from"] >= version]
        if all(t["kind"] == "identity" for t in steps):
            return
    command = "%s migrate" % skill.cli if state in ("behind", "legacy") else "%s doctor" % skill.cli
    if state == "empty":
        raise Uninitialized("%s is not initialized (%s); run %s init --config-dir %s"
                            % (root, detail, skill.cli, root))
    raise ConfigVersionError("companion %s is %s (%s); run %s" % (root, state, detail, command))


def load_config(start, cli=None, *, config_dir=None, environ=None):
    """The frozen effective configuration, or raise ConfigError, Uninitialized or ConfigVersionError."""
    cli = dict(cli or {})
    environ = os.environ if environ is None else environ
    skill = Skill(start)
    root, source = skill.resolve_root(config_dir or cli.pop("config_dir", None))
    check_stamp(skill, root)
    raw = skill.read_documents(root)
    problems = skill.problems(raw, stored=True)
    if problems:
        raise ConfigError("\n".join(problems))
    view, problems = skill.effective(raw, environ, cli)
    if problems:
        raise ConfigError("\n".join(problems))
    return Config(skill, root, source, view, environ)
