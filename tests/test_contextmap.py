"""Tests for contextmap.py — file locking, CRUD, merge, schema."""
import importlib.util
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

import pytest

CTX_DIR = Path(__file__).resolve().parent.parent / "context"


def _load_module(map_path: Path, schema_path: Path):
    """Load contextmap.py fresh, pointed at a temp map file."""
    spec = importlib.util.spec_from_file_location("contextmap_test", CTX_DIR / "contextmap.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.MAP_PATH = map_path
    mod.SCHEMA_PATH = schema_path
    return mod


@pytest.fixture()
def cm(tmp_path):
    return _load_module(tmp_path / "shared-context.json", CTX_DIR / "schema.json")


def test_init_creates_valid_map(cm):
    assert cm.cmd_init() == 0
    data = json.loads(cm.MAP_PATH.read_text())
    assert data["version"] == 1
    assert data["projects"] == {}
    assert cm.cmd_validate() == 0


def test_init_idempotent(cm):
    cm.cmd_init()
    cm.cmd_set("facts.marker", '"x"')
    assert cm.cmd_init() == 0  # must not clobber
    assert json.loads(cm.MAP_PATH.read_text())["facts"]["marker"] == "x"


def test_get_nested(cm, capsys):
    cm.cmd_init()
    cm.cmd_set("projects.alpha.status", '"active"')
    capsys.readouterr()  # drain 'set ...' output
    cm.cmd_get("projects.alpha.status")
    assert json.loads(capsys.readouterr().out) == "active"


def test_set_creates_path(cm):
    cm.cmd_init()
    cm.cmd_set("projects.beta.links.gcp", '"master-recovery-hub-2026"')
    data = json.loads(cm.MAP_PATH.read_text())
    assert data["projects"]["beta"]["links"]["gcp"] == "master-recovery-hub-2026"


def test_append_dedupes(cm):
    cm.cmd_init()
    cm.cmd_append("projects.alpha.completed", "shipped v1")
    cm.cmd_append("projects.alpha.completed", "shipped v1")
    data = json.loads(cm.MAP_PATH.read_text())
    assert data["projects"]["alpha"]["completed"] == ["shipped v1"]


def test_merge_newest_wins(cm, tmp_path):
    cm.cmd_init()
    old = {"projects": {"p": {"updated_at": "2020-01-01T00:00:00Z", "summary": "old"}}}
    new = {"projects": {"p": {"updated_at": "2026-01-01T00:00:00Z", "summary": "new"}}}
    (tmp_path / "old.json").write_text(json.dumps(old))
    (tmp_path / "new.json").write_text(json.dumps(new))
    cm.cmd_merge(str(tmp_path / "new.json"))
    cm.cmd_merge(str(tmp_path / "old.json"))  # older must NOT overwrite
    assert json.loads(cm.MAP_PATH.read_text())["projects"]["p"]["summary"] == "new"


def test_concurrent_writers_no_corruption(cm):
    cm.cmd_init()
    errors = []

    def worker(i):
        try:
            for j in range(5):
                cm.cmd_append("pending", f"item-{i}-{j}")
        except Exception as e:  # pragma: no cover
            errors.append(e)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    data = json.loads(cm.MAP_PATH.read_text())  # valid JSON = no torn writes
    assert len(data["pending"]) == 40
    assert len(set(data["pending"])) == 40  # all unique, no lost appends


def test_append_touch_project_updated_at(cm):
    cm.cmd_init()
    cm.cmd_merge_seed = None
    cm.cmd_set("projects.p.status", '"active"')
    before = json.loads(cm.MAP_PATH.read_text())["projects"]["p"]["updated_at"]
    cm.cmd_append("projects.p.next", "do thing")
    after = json.loads(cm.MAP_PATH.read_text())["projects"]["p"]["updated_at"]
    assert after >= before


def test_secret_scan_seed_map():
    """The shipped map must contain no raw seeds/WIF-keys/private keys.

    Word-boundary match so 'WIF' (Workload Identity Federation prose) and
    similar substrings don't false-positive.
    """
    import re

    real = CTX_DIR / "shared-context.json"
    if not real.exists():
        pytest.skip("seed map not written yet")
    text = real.read_text()
    # actual secret material patterns, not prose words
    patterns = [
        r"\bxprv[1-9A-HJ-NP-Za-km-z]",   # extended privkey
        r"\bxpub[1-9A-HJ-NP-Za-km-z]",   # extended pubkey
        r"\b[5KL][1-9A-HJ-NP-Za-km-z]{50,51}\b",  # WIF private key
        r'"private_key"\s*:',
        r'"seed_phrase"\s*:',
        r'"mnemonic"\s*:',
        r"\b(?:[a-z]+ ){11,23}[a-z]+\b",  # 12-24 word mnemonic (heuristic)
    ]
    for pat in patterns:
        m = re.search(pat, text)
        assert not m, f"secret-like material matching {pat!r}: {m.group(0)!r}"
