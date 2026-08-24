#!/usr/bin/env python3
"""contextmap.py — CLI for the shared agent context map.

Canonical store: shared-context.json next to this script.
Subcommands: init | get | set | append | merge | validate

Locking: fcntl.flock on POSIX, msvcrt.locking on Windows.
Writes: temp file + os.replace (atomic).
Path resolution: always relative to this file — never hardcode C:\\ or /mnt/c.
"""
from __future__ import annotations

import copy
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MAP_PATH = BASE_DIR / "shared-context.json"
SCHEMA_PATH = BASE_DIR / "schema.json"

VERSION = 1


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class _FileLock:
    """Cross-platform exclusive lock on a sidecar .lock file."""

    def __init__(self, target: Path):
        self._lock_path = target.with_suffix(target.suffix + ".lock")
        self._fh = None

    def __enter__(self):
        self._lock_path.touch(exist_ok=True)
        self._fh = open(self._lock_path, "r+b")
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(self._fh.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(self._fh.fileno(), fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        try:
            if os.name == "nt":
                import msvcrt

                self._fh.seek(0)
                msvcrt.locking(self._fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self._fh.fileno(), fcntl.LOCK_UN)
        finally:
            self._fh.close()
        return False


def _empty_map() -> dict:
    return {
        "version": VERSION,
        "updated_at": _now(),
        "projects": {},
        "facts": {},
        "pending": [],
    }


def _load() -> dict:
    if not MAP_PATH.exists():
        return _empty_map()
    with open(MAP_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(data: dict) -> None:
    data["updated_at"] = _now()
    tmp = MAP_PATH.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, MAP_PATH)


def _resolve_path(data: dict, dotpath: str, create: bool = False):
    """Walk a dot path. Returns (parent_container, last_key)."""
    keys = dotpath.split(".")
    node = data
    for k in keys[:-1]:
        if isinstance(node, dict):
            if k not in node:
                if not create:
                    raise KeyError(f"path not found: {dotpath} (missing '{k}')")
                node[k] = {}
            node = node[k]
        else:
            raise KeyError(f"cannot descend into non-object at '{k}' in {dotpath}")
    return node, keys[-1]


def cmd_init() -> int:
    with _FileLock(MAP_PATH):
        if MAP_PATH.exists():
            print(f"exists: {MAP_PATH} (left unchanged)")
            return 0
        _save(_empty_map())
        print(f"initialized: {MAP_PATH}")
    return 0


def cmd_get(dotpath: str) -> int:
    data = _load()
    node, key = _resolve_path(data, dotpath)
    val = node[key] if isinstance(node, dict) else node
    print(json.dumps(val, indent=2, ensure_ascii=False))
    return 0


def cmd_set(dotpath: str, raw: str) -> int:
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        value = raw  # treat as plain string
    with _FileLock(MAP_PATH):
        data = _load()
        node, key = _resolve_path(data, dotpath, create=True)
        node[key] = value
        _touch_project(data, dotpath)
        _save(data)
    print(f"set {dotpath}")
    return 0


def cmd_append(dotpath: str, item: str) -> int:
    with _FileLock(MAP_PATH):
        data = _load()
        node, key = _resolve_path(data, dotpath, create=True)
        lst = node.get(key)
        if lst is None:
            lst = []
            node[key] = lst
        if not isinstance(lst, list):
            print(f"error: {dotpath} is not a list", file=sys.stderr)
            return 1
        if item not in lst:
            lst.append(item)
        _touch_project(data, dotpath)
        _save(data)
    print(f"appended to {dotpath} ({len(lst)} items)")
    return 0


def _deep_merge(dst: dict, src: dict) -> dict:
    for k, v in src.items():
        if k in dst and isinstance(dst[k], dict) and isinstance(v, dict):
            _deep_merge(dst[k], v)
        elif k in dst and isinstance(dst[k], list) and isinstance(v, list):
            for item in v:
                if item not in dst[k]:
                    dst[k].append(item)
        else:
            dst[k] = copy.deepcopy(v)
    return dst


def cmd_merge(file_path: str) -> int:
    with open(file_path, "r", encoding="utf-8") as f:
        incoming = json.load(f)
    with _FileLock(MAP_PATH):
        data = _load()
        # per-project conflict rule: newest updated_at wins
        for slug, proj in incoming.get("projects", {}).items():
            existing = data["projects"].get(slug)
            if existing is None or proj.get("updated_at", "") >= existing.get("updated_at", ""):
                data["projects"][slug] = proj
        for k in ("facts",):
            _deep_merge(data[k], incoming.get(k, {}))
        _deep_merge(data, {k: v for k, v in incoming.items() if k in ("pending",)})
        _save(data)
    print(f"merged {file_path} -> {MAP_PATH}")
    return 0


def cmd_validate() -> int:
    data = _load()
    try:
        import jsonschema
    except ImportError:
        # minimal structural check without the dependency
        for req in ("version", "updated_at", "projects", "facts", "pending"):
            assert req in data, f"missing {req}"
        print("valid (structural check only — install jsonschema for full validation)")
        return 0
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema = json.load(f)
    jsonschema.validate(data, schema)
    print("valid (jsonschema)")
    return 0


def _touch_project(data: dict, dotpath: str) -> None:
    parts = dotpath.split(".")
    if len(parts) >= 2 and parts[0] == "projects" and parts[1] in data["projects"]:
        data["projects"][parts[1]]["updated_at"] = _now()


USAGE = __doc__ + """
commands:
  init
  get <dotpath>
  set <dotpath> <json-or-string>
  append <dotpath> '<item>'
  merge <file.json>
  validate
"""

CMDS = {
    "init": lambda a: cmd_init(),
    "get": lambda a: cmd_get(a[0]),
    "set": lambda a: cmd_set(a[0], a[1]),
    "append": lambda a: cmd_append(a[0], a[1]),
    "merge": lambda a: cmd_merge(a[0]),
    "validate": lambda a: cmd_validate(),
}

ARITY = {"init": 0, "get": 1, "set": 2, "append": 2, "merge": 1, "validate": 0}


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in CMDS:
        print(USAGE, file=sys.stderr)
        return 2
    cmd, args = argv[1], argv[2:]
    if len(args) < ARITY[cmd]:
        print(f"error: {cmd} needs {ARITY[cmd]} arg(s)\n{USAGE}", file=sys.stderr)
        return 2
    try:
        return CMDS[cmd](args)
    except (KeyError, FileNotFoundError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
