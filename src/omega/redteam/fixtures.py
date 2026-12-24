"""Deterministic local security fixtures for the Omega evidence substrate."""
from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from omega.core.canonical import canonical_dumps
from omega.core.hashing import sha256_hex
from omega.phoenix.benchmark import GENESIS, verify_ledger
from omega.phoenix.receipts import (
    verify_artifact_receipt,
    verify_file_digest,
    verify_phoenix_sha256_manifest,
)


@dataclass(frozen=True)
class FaultFixture:
    id: str
    description: str
    test_result: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


def _record(sequence: int, previous_hash: str, event: str) -> dict[str, object]:
    body: dict[str, object] = {
        "sequence": sequence,
        "event": event,
        "previous_hash": previous_hash,
    }
    return {**body, "hash": sha256_hex(canonical_dumps(body))}


def _receipt(path: str, digest: str, *, status: str = "TESTED_PENDING_REVIEW",
             reproduced: bool = False) -> dict[str, object]:
    return {
        "repo": "omega-10",
        "claim": "local red-team fixture",
        "artifact": path,
        "artifact_sha256": digest,
        "commit": "a" * 40,
        "status": status,
        "independently_reproduced": reproduced,
    }


def _run_fixture(name: str, root: Path) -> tuple[bool, str]:
    root.mkdir(parents=True, exist_ok=False)

    if name == "empty-ledger":
        return verify_ledger([]), "empty ledger accepted"
    if name == "genesis-ledger":
        return verify_ledger([_record(1, GENESIS, "genesis")]), "genesis chain accepted"
    if name == "two-event-chain":
        first = _record(1, GENESIS, "first")
        second = _record(2, str(first["hash"]), "second")
        return verify_ledger([first, second]), "two-event chain accepted"
    if name == "reject-content-tamper":
        record = _record(1, GENESIS, "original")
        record["event"] = "tampered"
        return not verify_ledger([record]), "content mutation rejected"
    if name == "reject-sequence-gap":
        return not verify_ledger([_record(2, GENESIS, "gap")]), "sequence gap rejected"
    if name == "reject-parent-fork":
        first = _record(1, GENESIS, "first")
        second = _record(2, "f" * 64, "fork")
        return not verify_ledger([first, second]), "forked previous hash rejected"
    if name == "reject-hash-tamper":
        record = _record(1, GENESIS, "first")
        record["hash"] = "0" * 64
        return not verify_ledger([record]), "digest mutation rejected"
    if name == "canonical-key-order":
        left = canonical_dumps({"b": 2, "a": 1})
        right = canonical_dumps({"a": 1, "b": 2})
        return left == right, "mapping order canonicalized"
    if name == "tuple-normalization":
        return canonical_dumps({"items": (1, 2)}) == '{"items":[1,2]}', "tuple normalized"
    if name == "sha256-bytes":
        return sha256_hex(b"omega") == hashlib.sha256(b"omega").hexdigest(), "byte digest matches"
    if name == "sha256-string":
        return sha256_hex("omega") == hashlib.sha256(b"omega").hexdigest(), "string digest matches"

    artifact = root / "artifact.txt"
    artifact.write_text("evidence\n", encoding="utf-8")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()

    if name == "artifact-digest-match":
        result = verify_file_digest(root, "artifact.txt", digest)
        return result.valid, result.reason
    if name == "artifact-digest-mismatch":
        result = verify_file_digest(root, "artifact.txt", "0" * 64)
        return not result.valid and result.actual_sha256 == digest, result.reason
    if name == "reject-path-traversal":
        result = verify_file_digest(root, "../outside.txt", digest)
        return not result.valid, result.reason
    if name == "reject-absolute-path":
        result = verify_file_digest(root, str(artifact.resolve()), digest)
        return not result.valid, result.reason
    if name == "reject-symlink":
        link = root / "linked.txt"
        link.symlink_to(artifact)
        result = verify_file_digest(root, "linked.txt", digest)
        return not result.valid, result.reason
    if name == "reject-invalid-digest":
        result = verify_file_digest(root, "artifact.txt", "not-a-digest")
        return not result.valid, result.reason
    if name == "receipt-requires-reproduction":
        receipt = _receipt("artifact.txt", digest, status="VERIFIED", reproduced=False)
        result = verify_artifact_receipt(receipt, root)
        return not result.valid and "independent reproduction" in result.reason, result.reason
    if name == "receipt-verified-with-reproduction":
        receipt = _receipt("artifact.txt", digest, status="VERIFIED", reproduced=True)
        result = verify_artifact_receipt(receipt, root)
        return result.valid, result.reason
    if name == "manifest-verifies":
        manifest = root / "manifest.sha256"
        manifest.write_text(f"{digest}  artifact.txt\n", encoding="utf-8")
        result = verify_phoenix_sha256_manifest(manifest, root)
        return result.valid and result.checked_files == 1, str(result.failures)
    if name == "manifest-rejects-tamper":
        manifest = root / "manifest.sha256"
        manifest.write_text(f"{digest}  artifact.txt\n", encoding="utf-8")
        artifact.write_text("tampered\n", encoding="utf-8")
        result = verify_phoenix_sha256_manifest(manifest, root)
        return not result.valid and bool(result.failures), str(result.failures)

    raise ValueError(f"unknown fixture: {name}")


FIXTURE_FUNCS: dict[str, Callable[[Path], tuple[bool, str]]] = {
    name: (lambda root, fixture_name=name: _run_fixture(fixture_name, root))
    for name in (
        "empty-ledger",
        "genesis-ledger",
        "two-event-chain",
        "reject-content-tamper",
        "reject-sequence-gap",
        "reject-parent-fork",
        "reject-hash-tamper",
        "canonical-key-order",
        "tuple-normalization",
        "sha256-bytes",
        "sha256-string",
        "artifact-digest-match",
        "artifact-digest-mismatch",
        "reject-path-traversal",
        "reject-absolute-path",
        "reject-symlink",
        "reject-invalid-digest",
        "receipt-requires-reproduction",
        "receipt-verified-with-reproduction",
        "manifest-verifies",
        "manifest-rejects-tamper",
    )
}


def run_fixture(name: str, workspace: str | Path) -> FaultFixture:
    if name not in FIXTURE_FUNCS:
        raise ValueError(f"unknown fixture: {name}")
    root = Path(workspace)
    try:
        passed, detail = FIXTURE_FUNCS[name](root)
    except (OSError, ValueError, TypeError) as exc:
        passed, detail = False, f"{type(exc).__name__}: {exc}"
    return FaultFixture(
        id=name,
        description=f"Verify {name.replace('-', ' ')}",
        test_result="PASS" if passed else "FAIL",
        detail=detail,
    )


def run_all_fixtures(workspace: str | Path) -> list[FaultFixture]:
    base = Path(workspace)
    base.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    run_root = base / f"redteam-{run_id}"
    run_root.mkdir(exist_ok=False)
    results = [
        run_fixture(name, run_root / name)
        for name in FIXTURE_FUNCS
    ]
    return results
