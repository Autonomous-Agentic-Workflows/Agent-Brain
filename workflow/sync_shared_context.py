#!/usr/bin/env python3
"""Merge fleet progress snapshots into the unified workflow progress store.

The central memory of record (``context/shared-context.json``) is the consolidated
brain from the Origin checkout and is never rewritten by this tool. This script
maintains a separate, additive fleet-progress view:

- ``workflow/manifest.json``   provider/repo/device registry
- ``workflow/snapshots/*.json`` one file per device or agent clone
- ``workflow/progress.json``   merged fleet view with an append-only history

Subcommands:
    validate      schema-check the manifest and every snapshot
    status        print current provider, repository, device, and task states
    add-snapshot  copy a local snapshot into workflow/snapshots/
    merge         fold pending snapshots into workflow/progress.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

HUB_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = HUB_ROOT / "workflow" / "manifest.json"
SNAPSHOTS_DIR = HUB_ROOT / "workflow" / "snapshots"
PROGRESS_PATH = HUB_ROOT / "workflow" / "progress.json"

VALID_TASK_STATES = ("queued", "in_progress", "done", "failed")
VALID_GUARD_LEVELS = ("standard", "sensitive", "critical")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")


def validate_snapshot(payload: Any, origin: str) -> List[str]:
    errors: List[str] = []
    if not isinstance(payload, dict):
        return [f"{origin}: snapshot root must be an object"]

    if not isinstance(payload.get("device"), str) or not payload["device"].strip():
        errors.append(f"{origin}: 'device' must be a non-empty string")
    if not isinstance(payload.get("updated_utc"), str):
        errors.append(f"{origin}: 'updated_utc' must be a string timestamp")

    tasks = payload.get("tasks", [])
    if not isinstance(tasks, list):
        errors.append(f"{origin}: 'tasks' must be a list")
        return errors

    for index, task in enumerate(tasks):
        label = f"{origin}:tasks[{index}]"
        if not isinstance(task, dict):
            errors.append(f"{label}: task must be an object")
            continue
        if not isinstance(task.get("id"), str) or not task["id"]:
            errors.append(f"{label}: 'id' must be a non-empty string")
        if task.get("state") not in VALID_TASK_STATES:
            errors.append(
                f"{label}: 'state' must be one of {', '.join(VALID_TASK_STATES)}"
            )
        progress = task.get("progress", {})
        if not isinstance(progress, dict) or "phase" not in progress:
            errors.append(f"{label}: 'progress' must be an object with a 'phase'")
            continue
        if progress["phase"] not in VALID_TASK_STATES:
            errors.append(f"{label}: progress phase must be a workflow state")
        if not isinstance(task.get("task", {}).get("summary", ""), str):
            errors.append(f"{label}: task.summary must be a string")
    return errors


def collect_snapshots(files: List[Path]) -> List[Path]:
    return [path for path in files if path.is_file()]


def cmd_validate(args: argparse.Namespace) -> int:
    failures: List[str] = []

    try:
        manifest = load_json(MANIFEST_PATH)
    except (OSError, json.JSONDecodeError) as error:
        print(f"manifest error: {error}")
        return 1

    for section in ("providers", "repositories", "devices", "agents", "production_gate"):
        if section not in manifest:
            failures.append(f"manifest: missing required section '{section}'")
    if failures:
        for line in failures:
            print(line)
        return 1

    snapshot_files = collect_snapshots(sorted(SNAPSHOTS_DIR.glob("*.json")))
    if not snapshot_files and args.strict:
        print("no snapshots found in workflow/snapshots/")
        return 1

    for path in snapshot_files:
        try:
            payload = load_json(path)
        except (OSError, json.JSONDecodeError) as error:
            failures.append(f"{path.name}: cannot read snapshot ({error})")
            continue
        failures.extend(validate_snapshot(payload, path.name))

    for line in failures:
        print(line)
    if failures:
        return 1
    print(
        f"OK: manifest valid, {len(snapshot_files)} snapshot(s) in "
        f"'workflow/snapshots/'"
    )
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    manifest = load_json(MANIFEST_PATH)

    print("providers")
    for name, spec in manifest.get("providers", {}).items():
        status = spec.get("status", "unknown")
        print(f"  {name}: {status}")

    print("repositories")
    for name, spec in manifest.get("repositories", {}).items():
        print(f"  {name}: {spec.get('role', 'unspecified role')}")

    print("devices")
    for name, spec in manifest.get("devices", {}).items():
        print(f"  {name}: {spec.get('role', 'unspecified role')}")

    if PROGRESS_PATH.exists():
        progress = load_json(PROGRESS_PATH)
        tasks: List[Dict[str, Any]] = progress.get("tasks", [])
        if tasks:
            print("fleet tasks")
            for task in tasks:
                print(
                    f"  {task.get('id')}: {task.get('state')} "
                    f"[{task.get('device') or task.get('source', 'unknown')}]"
                )
        history = progress.get("history", [])
        if history:
            last = history[-1]
            print(f"last merge: {last.get('at')}")
    else:
        print("fleet tasks: none recorded yet")
    return 0


def cmd_add_snapshot(args: argparse.Namespace) -> int:
    source = Path(args.source).resolve()
    if not source.is_file():
        print(f"snapshot source not found: {source}")
        return 1

    try:
        payload = load_json(source)
    except (OSError, json.JSONDecodeError) as error:
        print(f"cannot read snapshot: {error}")
        return 1

    errors = validate_snapshot(payload, source.name)
    if errors:
        for line in errors:
            print(line)
        return 1

    device = payload["device"].strip().replace(" ", "-").lower()
    SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    destination = SNAPSHOTS_DIR / f"{device}.json"
    if destination.exists() and not args.force:
        print(f"snapshot for '{device}' already exists: {destination}")
        print("re-run with --force to replace it")
        return 1
    shutil.copyfile(source, destination)
    print(f"staged {source.name} -> {destination}")
    return 0


def newer_state(left: str, right: str) -> int:
    """Rank progression so later phases win; 'failed' never downgrades 'done'."""
    order = {state: index for index, state in enumerate(VALID_TASK_STATES)}
    return order.get(left, 0) - order.get(right, 0)


def cmd_merge(args: argparse.Namespace) -> int:
    snapshot_files = collect_snapshots(sorted(SNAPSHOTS_DIR.glob("*.json")))
    if not snapshot_files:
        print("nothing to merge: workflow/snapshots/ is empty")
        return 0

    merged_path = PROGRESS_PATH
    if merged_path.exists():
        progress = load_json(merged_path)
    else:
        progress = {"schema_version": 1, "updated_utc": utc_now(), "tasks": [], "history": []}

    tasks_by_id: Dict[str, Dict[str, Any]] = {task["id"]: task for task in progress["tasks"]}

    merged_from: List[str] = []
    conflicts: List[str] = []
    for path in snapshot_files:
        payload = load_json(path)
        device = payload["device"]
        for task in payload.get("tasks", []):
            task_id = task["id"]
            incoming = dict(task)
            incoming["device"] = device
            incoming["source"] = path.name

            existing = tasks_by_id.get(task_id)
            if existing is None:
                tasks_by_id[task_id] = incoming
                merged_from.append(f"{task_id} (added from {path.name})")
                continue

            delta = newer_state(incoming["state"], existing["state"])
            if delta < 0:
                conflicts.append(
                    f"{task_id}: snapshot {path.name} state '{incoming['state']}' "
                    f"is behind recorded '{existing['state']}'"
                )
                continue
            if delta > 0 or incoming.get("updated_utc", "") >= existing.get(
                "updated_utc", ""
            ):
                tasks_by_id[task_id] = incoming
                merged_from.append(f"{task_id} (updated from {path.name})")

    progress["tasks"] = sorted(tasks_by_id.values(), key=lambda item: item["id"])
    progress["updated_utc"] = utc_now()

    history_entry = {
        "at": utc_now(),
        "merged": merged_from,
        "snapshots": [path.name for path in snapshot_files],
    }
    progress["history"].append(history_entry)
    write_json(merged_path, progress)

    for line in merged_from:
        print(f"merged: {line}")
    for line in conflicts:
        print(f"skipped stale: {line}")
    print(f"fleet progress written: {merged_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser(
        "validate", help="schema-check manifest and snapshots"
    )
    validate_parser.add_argument(
        "--strict", action="store_true", help="fail when no snapshots are staged yet"
    )
    validate_parser.set_defaults(handler=cmd_validate)

    status_parser = subparsers.add_parser(
        "status", help="show providers, repositories, devices, and task states"
    )
    status_parser.set_defaults(handler=cmd_status)

    add_parser = subparsers.add_parser(
        "add-snapshot", help="stage a local device snapshot for merge"
    )
    add_parser.add_argument("source", help="path to the snapshot JSON on this device")
    add_parser.add_argument(
        "--force", action="store_true", help="replace an existing snapshot for the device"
    )
    add_parser.set_defaults(handler=cmd_add_snapshot)

    merge_parser = subparsers.add_parser(
        "merge", help="fold staged snapshots into workflow/progress.json"
    )
    merge_parser.set_defaults(handler=cmd_merge)

    return parser


def main(argv: List[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
