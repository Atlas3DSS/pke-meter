#!/usr/bin/env python3
"""Strict repository verifier for Atlas3DSS/pke-meter.

Validates:
1. All ``cartridges/*.json`` files against the ``pke-cartridge-v1`` schema
   and the ``never_labels_outlets == True`` invariant.
2. ``ledgers/gradients.jsonl`` and ``ledgers/fixes.jsonl`` for valid JSONL,
   monotonic sequence numbers, ``photo_bytes_shared == 0``, strict
   ``#RRGGBB`` hex bands, and ``append_only == True``.
3. Strict append-only history against a git base ref when ``--base-ref`` is
   supplied (such as during pull-request CI checks).
4. Repository text files for accidental local home paths or GPU UUID leaks.
"""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
LEAK_RE = re.compile(
    r"(/home/[a-zA-Z0-9._-]+/|GPU-[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-)"
)


def fail(msg: str) -> None:
    """Print an error message to stderr and terminate with exit status 2.

    Args:
        msg: Human-readable failure description.

    Raises:
        SystemExit: Always exits with status code 2.
    """
    print(f"FAIL: {msg}", file=sys.stderr)
    sys.exit(2)


def check_cartridges(root: Path) -> int:
    """Validate all JSON cartridge files in ``cartridges/``.

    Args:
        root: Repository root directory containing ``cartridges/``.

    Returns:
        Number of validated cartridge JSON files.

    Raises:
        SystemExit: Exits with status 2 if no cartridges exist or any
            cartridge violates ``pke-cartridge-v1`` invariants.
    """
    files = sorted((root / "cartridges").glob("*.json"))
    if not files:
        fail("No cartridge JSON files found in cartridges/")
    for fp in files:
        data = json.loads(fp.read_text(encoding="utf-8"))
        if data.get("schema") != "pke-cartridge-v1":
            fail(f"{fp.name}: bad schema {data.get('schema')!r}")
        if data.get("never_labels_outlets") is not True:
            fail(f"{fp.name}: never_labels_outlets must be true")
        lights = data.get("lights", [])
        if not (3 <= len(lights) <= 5):
            fail(f"{fp.name}: lights length {len(lights)} not in 3..5")
        cards = data.get("sample_cards", [])
        if len(cards) < 2:
            fail(f"{fp.name}: need at least 2 sample_cards")
        for card in cards:
            band = card.get("band")
            valid_band = (
                isinstance(band, int)
                and not isinstance(band, bool)
                and 0 <= band <= 3
            )
            if not valid_band:
                fail(
                    f"{fp.name}: invalid band in {card.get('card_id')!r}"
                )
            if len(card.get("lights_on", [])) != len(lights):
                fail(
                    f"{fp.name}: lights_on length mismatch in "
                    f"{card.get('card_id')!r}"
                )
    return len(files)


def check_jsonl_ledger(
    path: Path, expected_schema: str, is_gradients: bool
) -> int:
    """Validate an append-only JSONL ledger file.

    Args:
        path: Path to the JSONL ledger file.
        expected_schema: Required value of each record's ``schema`` field.
        is_gradients: Whether to enforce gradient-specific invariants
            (``photo_bytes_shared == 0`` and 4 ``#RRGGBB`` hex bands).

    Returns:
        Count of validated non-empty JSONL records.

    Raises:
        SystemExit: Exits with status 2 if the ledger is empty or any record
            violates schema, sequence, or format checks.
    """
    lines = [
        ln
        for ln in path.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    if not lines:
        fail(f"{path.name}: empty ledger")
    prev_seq = 0
    for idx, ln in enumerate(lines, 1):
        rec = json.loads(ln)
        if rec.get("schema") != expected_schema:
            fail(f"{path.name}:{idx}: wrong schema {rec.get('schema')!r}")
        if rec.get("append_only") is not True:
            fail(f"{path.name}:{idx}: append_only must be true")
        seq = rec.get("seq")
        valid_seq = (
            isinstance(seq, int)
            and not isinstance(seq, bool)
            and seq == prev_seq + 1
        )
        if not valid_seq:
            fail(
                f"{path.name}:{idx}: non-monotonic seq {seq!r} "
                f"after {prev_seq}"
            )
        prev_seq = seq
        if is_gradients:
            if rec.get("photo_bytes_shared") != 0:
                fail(f"{path.name}:{idx}: photo_bytes_shared must be 0")
            bands = rec.get("bands", [])
            valid_bands = len(bands) == 4 and all(
                isinstance(h, str) and HEX_RE.match(h) for h in bands
            )
            if not valid_bands:
                fail(
                    f"{path.name}:{idx}: bands must be 4 valid "
                    "#RRGGBB hex codes"
                )
    return len(lines)


def check_append_only_git(root: Path, base_ref: str) -> None:
    """Enforce prefix immutability for ledger files relative to a git ref.

    Args:
        root: Repository root directory.
        base_ref: Git reference (branch, tag, or commit) to compare against.

    Raises:
        SystemExit: Exits with status 2 if any historical line was deleted
            or modified relative to ``base_ref``.
    """
    for rel in ("ledgers/gradients.jsonl", "ledgers/fixes.jsonl"):
        result = subprocess.run(
            ["git", "-C", str(root), "show", f"{base_ref}:{rel}"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            continue
        base_lines = result.stdout.splitlines()
        cur_lines = (root / rel).read_text(encoding="utf-8").splitlines()
        if len(cur_lines) < len(base_lines):
            fail(
                f"{rel}: line deletion detected "
                f"({len(cur_lines)} < {len(base_lines)})"
            )
        for i, old in enumerate(base_lines):
            if cur_lines[i] != old:
                fail(
                    f"{rel}:{i + 1}: historical line modified "
                    "(violates append-only invariant)"
                )


def check_leaks(root: Path) -> int:
    """Scan repository text files for home-path or GPU UUID leak patterns.

    Args:
        root: Repository root directory to scan recursively.

    Returns:
        Number of non-media text files scanned without matches.

    Raises:
        SystemExit: Exits with status 2 if any file matches ``LEAK_RE``.
    """
    scanned = 0
    for fp in sorted(root.rglob("*")):
        if not fp.is_file() or ".git" in fp.parts:
            continue
        if fp.suffix.lower() in {".mp4", ".png", ".jpg", ".wav"}:
            continue
        if fp.name == "verify_append_only.py":
            continue
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        match = LEAK_RE.search(txt)
        if match:
            fail(
                f"Leak pattern matched in {fp.relative_to(root)}: "
                f"{match.group(0)!r}"
            )
        scanned += 1
    return scanned


def main() -> None:
    """Parse CLI arguments and run all repository verification checks.

    Raises:
        SystemExit: Exits with status 2 if any verification gate fails.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Verify cartridges, append-only ledgers, and leak hygiene."
        )
    )
    parser.add_argument(
        "--base-ref",
        default="",
        help="Optional git base ref for strict append-only diff check",
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent

    n_cart = check_cartridges(root)
    n_grad = check_jsonl_ledger(
        root / "ledgers/gradients.jsonl",
        "pke-kaleidoscope-gradient-v1",
        True,
    )
    n_fix = check_jsonl_ledger(
        root / "ledgers/fixes.jsonl", "pke-fix-v1", False
    )
    if args.base_ref:
        check_append_only_git(root, args.base_ref)
    n_scan = check_leaks(root)
    print(
        f"PKE_METER_REPO_VERIFY_PASS cartridges={n_cart} "
        f"gradients={n_grad} fixes={n_fix} text_files_clean={n_scan}"
    )


if __name__ == "__main__":
    main()
