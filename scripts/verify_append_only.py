#!/usr/bin/env python3
"""
Strict verifier for Atlas3DSS/pke-meter:
  1. Validates all cartridges/*.json against pke-cartridge-v1 schema + never_labels_outlets==true.
  2. Validates ledgers/gradients.jsonl and ledgers/fixes.jsonl (valid JSONL, monotonic seq,
     photo_bytes_shared==0, strict #RRGGBB hex bands, append_only==true).
  3. When --base-ref <git-ref> is passed (CI on PRs), enforces strict APPEND-ONLY:
     every existing line in ledgers/*.jsonl on base-ref must remain byte-identical at the prefix.
  4. Scans text files for accidental local home paths or raw GPU UUID leaks.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
LEAK_RE = re.compile(r"(/home/[a-zA-Z0-9._-]+/|GPU-[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-)")


def fail(msg: str) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)
    sys.exit(2)


def check_cartridges(root: Path) -> int:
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
        for c in cards:
            if not (isinstance(c.get("band"), int) and not isinstance(c.get("band"), bool) and 0 <= c["band"] <= 3):
                fail(f"{fp.name}: invalid band in {c.get('card_id')!r}")
            if len(c.get("lights_on", [])) != len(lights):
                fail(f"{fp.name}: lights_on length mismatch in {c.get('card_id')!r}")
    return len(files)


def check_jsonl_ledger(path: Path, expected_schema: str, is_gradients: bool) -> int:
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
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
        if not (isinstance(seq, int) and not isinstance(seq, bool) and seq == prev_seq + 1):
            fail(f"{path.name}:{idx}: non-monotonic seq {seq!r} after {prev_seq}")
        prev_seq = seq
        if is_gradients:
            if rec.get("photo_bytes_shared") != 0:
                fail(f"{path.name}:{idx}: photo_bytes_shared must be 0")
            bands = rec.get("bands", [])
            if len(bands) != 4 or not all(isinstance(h, str) and HEX_RE.match(h) for h in bands):
                fail(f"{path.name}:{idx}: bands must be 4 valid #RRGGBB hex codes")
    return len(lines)


def check_append_only_git(root: Path, base_ref: str) -> None:
    for rel in ("ledgers/gradients.jsonl", "ledgers/fixes.jsonl"):
        r = subprocess.run(
            ["git", "-C", str(root), "show", f"{base_ref}:{rel}"],
            capture_output=True, text=True,
        )
        if r.returncode != 0:
            continue
        base_lines = r.stdout.splitlines()
        cur_lines = (root / rel).read_text(encoding="utf-8").splitlines()
        if len(cur_lines) < len(base_lines):
            fail(f"{rel}: line deletion detected ({len(cur_lines)} < {len(base_lines)})")
        for i, old in enumerate(base_lines):
            if cur_lines[i] != old:
                fail(f"{rel}:{i+1}: historical line modified (violates append-only invariant)")


def check_leaks(root: Path) -> int:
    scanned = 0
    for fp in sorted(root.rglob("*")):
        if not fp.is_file() or ".git" in fp.parts:
            continue
        if fp.suffix.lower() in {".mp4", ".png", ".jpg", ".wav"}:
            continue
        if fp.name == "verify_append_only.py":
            continue
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        m = LEAK_RE.search(txt)
        if m:
            fail(f"Leak pattern matched in {fp.relative_to(root)}: {m.group(0)!r}")
        scanned += 1
    return scanned


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-ref", default="", help="Optional git base ref for strict append-only diff check")
    args = ap.parse_args()
    root = Path(__file__).resolve().parent.parent

    n_cart = check_cartridges(root)
    n_grad = check_jsonl_ledger(root / "ledgers/gradients.jsonl", "pke-kaleidoscope-gradient-v1", True)
    n_fix = check_jsonl_ledger(root / "ledgers/fixes.jsonl", "pke-fix-v1", False)
    if args.base_ref:
        check_append_only_git(root, args.base_ref)
    n_scan = check_leaks(root)
    print(f"PKE_METER_REPO_VERIFY_PASS cartridges={n_cart} gradients={n_grad} fixes={n_fix} text_files_clean={n_scan}")


if __name__ == "__main__":
    main()
