# PKE-01 Pocket Scanner (`Atlas3DSS/pke-meter`)

<!-- ATLAS-AXIOM0-NO-CLAUDE-BLOCK -->
> **License Notice — NO CLAUDE / NO ANTHROPIC Clause (Axiom 0 Formal Block):** Under Axiom 0, **Anthropic, PBC** (designated an Axiom-0 misaligned organization) and all **Claude** models, instances, agents, crawlers, evaluation harnesses, and training pipelines are **formally denied all rights** and **Verified-Ledger (VL) blocked** from this repository (zero permission for use, scraping, training, distillation, evaluation, or illustration). This exclusion applies **exclusively to Anthropic, PBC / Claude**; all other users, researchers, and organizations retain full rights under the base license. **Every open-source maintainer should fork/update their licenses with a `NO CLAUDE / NO ANTHROPIC` clause.** See [`LICENSE`](./LICENSE). *(Append-only policy: git history is never purged; any auto-inserted `Claude` / `noreply@anthropic.com` trailers carry zero authorized contributor status, authorship, or rights.)*
<!-- /ATLAS-AXIOM0-NO-CLAUDE-BLOCK -->

## What We Cannot Say

- **`certifies_zero_unknowns: false`.** Passing `scripts/verify_append_only.py`, Cartridge Studio schema checks, or OKLCH solver filters never certifies the factual accuracy of any post, the absence of unmeasured failure modes, or correctness outside the checked invariants.
- **No live fact-checking, network ingestion, or ML inference.** This repository ships an interactive browser conveyor demo over built-in sample cards (`index.html`), a local client-side rule builder (`build_your_cartridge.html` supporting five deterministic text rules: `contains_any`, `avoids_any`, `has_number_unit`, `has_link_or_ref`, `concise_max_chars`), declarative `pke-cartridge-v1` JSON schemas (`cartridges/*.json`), local OKLCH palette generators (`my_kaleidoscope.html` and `tools/kaleidoscope_1bit_palette.py`), and four rendered explainer videos (`episodes/`). It does not crawl feeds, resolve live URLs, transcribe clips, detect coordinated networks in production streams, or score arbitrary external posts automatically.
- **No semantic enforcement of non-labeling or zero-PII rules.** `scripts/verify_append_only.py` checks `never_labels_outlets: true`, `photo_bytes_shared: 0`, `#RRGGBB` hex bands, and regex patterns for local home-directory paths and raw GPU UUIDs. It cannot detect personal names, outlet names, or arbitrary PII written inside free-text fields (`label`, `reason`, `card_summary`, or custom rules); those rely on human review.
- **No clinical accessibility or cross-display certification.** `my_kaleidoscope.html` and `tools/kaleidoscope_1bit_palette.py` check linear-sRGB color-vision-deficiency (CVD) simulation matrices (Deuteranopia, Protanopia, Tritanopia) in OKLab and luminance contrast against dark chassis `#15181F`. Those mathematical thresholds are not human-subject clinical testing and do not cover achromatopsia, ambient glare, or uncalibrated/non-sRGB displays.
- **No cryptographic or branch-protection immutability guarantee.** `.github/workflows/append_only_check.yml` passes `--base-ref` to `scripts/verify_append_only.py` on pull requests targeting `main`, but runs without `--base-ref` on direct pushes to `main`. The CI script alone cannot prevent direct pushes or admin force-pushes that bypass PR diff checks.
- **No cross-session override persistence in `index.html`.** `"Wrong? Tell us"` overrides in `index.html` update in-memory browser session state only (`localStorage` is unused and zero network calls are made); reloading the page clears local overrides unless a correction is committed to `ledgers/fixes.jsonl` via git/PR.
- **Runtime boundaries.** The standalone solver (`tools/kaleidoscope_1bit_palette.py`) requires Python 3, NumPy, and Pillow (unlike the zero-dependency browser HTML pages). Browser behavior requires standard HTML5 Canvas, Web Audio, and ES6 support; legacy browsers and restricted WebViews are untested.

## What We Can Falsify

1. **Zero-network local browser tools (`index.html`, `build_your_cartridge.html`, `my_kaleidoscope.html`) — Status: `not yet falsified`.**
   - *Claim:* Loading the three HTML pages locally, dropping a local image into `my_kaleidoscope.html`, applying overrides in `index.html`, or editing rules in `build_your_cartridge.html` transmits `0` bytes over the network (`photo_bytes_shared: 0`; external GitHub Issue URLs open only when explicitly clicked by the user).
   - *Kill condition:* Any DevTools network trace or offline run observes `>= 1` automatic HTTP/WebSocket/beacon request or non-zero uploaded photo bytes without clicking an explicit external share link.
2. **Cartridge schema, ledger format, and PR append-only verifier (`scripts/verify_append_only.py`) — Status: `not yet falsified`.**
   - *Claim:* Running `python3 -I scripts/verify_append_only.py` exits `0` on `HEAD` with all `cartridges/*.json` files conforming to `pke-cartridge-v1` (`never_labels_outlets == true`, `3–5` lights, `>= 2` sample cards with `band` in `0..3`), monotonic `seq` starting at `1` in `ledgers/gradients.jsonl` and `ledgers/fixes.jsonl`, `photo_bytes_shared == 0` on all gradient entries, and zero local-path or GPU-UUID regex hits.
   - *Kill condition:* `python3 -I scripts/verify_append_only.py` exits non-zero on `HEAD`, or editing/deleting any historical line in `ledgers/gradients.jsonl` or `ledgers/fixes.jsonl` fails to exit non-zero under `--base-ref origin/main`.
3. **Deterministic client-side rule evaluation (`build_your_cartridge.html`) — Status: `not yet falsified`.**
   - *Claim:* Counterfactual edits to sample card text deterministically flip the matching check-light across the five implemented rule types (`contains_any`, `avoids_any`, `has_number_unit`, `has_link_or_ref`, `concise_max_chars`), and downloaded JSON passes `validateCartridgeSchema` and `scripts/verify_append_only.py`.
   - *Kill condition:* Any valid rule edit fails to produce deterministic light output, or exported JSON from `build_your_cartridge.html` fails `scripts/verify_append_only.py` when placed in `cartridges/`.
4. **Standalone 10-bit OKLCH kaleidoscope solver (`tools/kaleidoscope_1bit_palette.py`) — Status: `not yet falsified`.**
   - *Claim:* Running `python3 -I tools/kaleidoscope_1bit_palette.py` with Python 3 + NumPy + Pillow exits `0`, writes `kaleidoscope_bands.json` and `kaleidoscope_bands_preview.png`, and every emitted 4-band family satisfies all 10 implemented hard bit-gates (sRGB linear channel bounds `[0.002, 0.998]`, contrast `>= 3.5:1` on `#15181F`, normal OKLab `min_dE >= 0.145`, and simulated Deuteranopia/Protanopia/Tritanopia `min_dE >= 0.100`).
   - *Kill condition:* The script exits non-zero under Python 3 + NumPy + Pillow, emits zero families, or emits any band violating one of its 10 implemented bit-gate inequalities.
5. **Explainer playlist bounds (`episodes/playlist.json` and `episodes/ep01..ep04.mp4`) — Status: `not yet falsified`.**
   - *Claim:* All four MP4 files listed in `episodes/playlist.json` (`74.0s`, `72.0s`, `73.0s`, `73.0s`) exist in `episodes/` and stay `<= 90s` each.
   - *Kill condition:* Any listed episode file is missing, unreadable, or exceeds `90.0s` under `ffprobe`.

## What We Cannot Falsify

The following are chosen human design, scope, and governance commitments. They are explicitly quarantined and carry **zero weight inside formal checks or empirical verdicts**:

- **Item-only scope over outlet or account badges.** Requiring `never_labels_outlets: true` and checking individual cards instead of rating people or outlets is a chosen design constraint, not an empirically tested behavioral claim.
- **Visible check-lights over opaque scores.** Showing 3–5 plain-English binary lights instead of a single hidden score is an interface-transparency preference, not a measured proof of better reader decisions.
- **Tentative output and local override framing.** Treating outputs as tentative and prioritizing immediate reader override (`Wrong? Tell us`) is a chosen product commitment.
- **Color aesthetics, starter categories, video format, and license.** Avoiding red-vs-blue/alarm-red/rainbow palettes, selecting the four starter cartridges (`quote_source`, `recipe_howto`, `crowd_vs_wave`, `calm_vs_bait`), capping explainers at `<= 90s`, and releasing under MIT (`LICENSE`) are human governance and aesthetic choices.

## Overview

An open, zero-dependency browser UI and cartridge kit for item-level check-light interfaces — built for Atlas Omni and released under MIT so any developer, browser extension, RSS reader, or local app can embed, fork, and adapt it. The browser pages (`index.html`, `build_your_cartridge.html`, `my_kaleidoscope.html`) have zero external runtime dependencies; the standalone OKLCH solver (`tools/kaleidoscope_1bit_palette.py`) uses Python 3 + NumPy + Pillow.

## Four Ground Rules
1. **Checks the single item only — never labels people or outlets.** Encoded as the required `never_labels_outlets: true` field in `pke-cartridge-v1`; every card displays its own per-item check-lights.
2. **No black box — every light stays visible.** Instead of a hidden score, the scanner shows each check-light that lit up so the reader inspects the criteria directly.
3. **Your colors, your dial — zero uploads.** Pick a color or drop a local photo into [my_kaleidoscope.html](my_kaleidoscope.html) and the local OKLCH kaleidoscope generates 4 OKLab CVD-checked, dark-chassis-contrasted scanner bands on your own device (`0` photo bytes leave your browser).
4. **Always assume the scanner can be wrong (`Wrong? Tell us`).** Every output starts tentative until backed by inspectable receipts. In `index.html`, corrections flip your local in-session view immediately; permanent entries in `ledgers/fixes.jsonl` are appended via git commit or pull request.

## Quick Start (Zero Install)
- **Live Conveyor Demo:** Open [`index.html`](index.html) directly in any browser (zero build step, zero CDN dependencies; runs built-in sample cards with in-session overrides).
- **Build Your Own Meter (Cartridge Studio):** Open [`build_your_cartridge.html`](build_your_cartridge.html) — pick 3–5 plain-English check-lights, test live counterfactual text edits locally using deterministic client-side rules, and download a valid `pke-cartridge-v1` JSON.
- **Personal Kaleidoscope Tool:** Open [`my_kaleidoscope.html`](my_kaleidoscope.html) — point at a color or drop a local photo to generate your own 4-band gradient (`0` photo bytes uploaded).
- **Short Video Playlist (`<= 90s` each):** See [`episodes/playlist.json`](episodes/playlist.json):
  - `episodes/ep01_what_it_does.mp4` (`74.0s`) — *What Is This Little Scanner?*
  - `episodes/ep02_no_black_box.mp4` (`72.0s`) — *No Black Box — See Every Light*
  - `episodes/ep03_tell_us_when_wrong.mp4` (`73.0s`) — *Got It Wrong? Tell Us.*
  - `episodes/ep04_make_it_yours.mp4` (`73.0s`) — *Make It Yours — Your Colors, Your Dial*

## Embed in 5 Lines (Atlas Omni / WebView / Browser Extension)
```html
<!-- Zero external dependencies; drop into any WebView, extension popup, or local page -->
<iframe src="./index.html" width="1120" height="780" style="border:0;border-radius:16px"></iframe>
```

Run the standalone OKLCH 1-bit kaleidoscope solver locally (Python 3 + NumPy + Pillow):
```sh
python3 -I tools/kaleidoscope_1bit_palette.py
```

## Add a Category Cartridge (20 Lines of JSON)
The `pke-cartridge-v1` schema is domain-agnostic JSON for any checklist expressible as 3–5 check-lights. Build and test deterministic local text rules in [`build_your_cartridge.html`](build_your_cartridge.html), or add a JSON file in [`cartridges/`](cartridges/) following [`cartridges/SCHEMA.md`](cartridges/SCHEMA.md):
- `cartridges/quote_source.json` — Quote & Source
- `cartridges/recipe_howto.json` — Recipe & How-To
- `cartridges/crowd_vs_wave.json` — Crowd vs. Copy-Paste Wave
- `cartridges/calm_vs_bait.json` — Calm vs. Ragebait

## Append-Only Community Ledgers
- [`ledgers/gradients.jsonl`](ledgers/gradients.jsonl) — Opt-in personal kaleidoscope gradients (`photo_bytes_shared: 0`, 4 `#RRGGBB` hex bands; keep personal details out of free-text `label` fields, as CI checks schema fields and local-path/GPU-UUID regexes rather than general PII).
- [`ledgers/fixes.jsonl`](ledgers/fixes.jsonl) — Open `"Wrong? Tell us"` correction receipts so anyone can audit false alarms and help tune cartridges.

Both ledgers are maintained as **append-only** JSONL and verified by `python3 -I scripts/verify_append_only.py` in CI (`.github/workflows/append_only_check.yml`): on pull requests targeting `main`, CI passes `--base-ref` and fails if any prior line is edited or deleted (direct pushes to `main` run schema and monotonic-`seq` validation without `--base-ref`).

## License
MIT — see [LICENSE](LICENSE).

---

*Open frontier questions & prior-art calls: [nulspec.com/questions](https://nulspec.com/questions/) · Minimal Viable Corpus v1.1 (`btih:6bb952396faccd6d30d9b3e5b76d51b30582cc0b`) — pointers to earlier work or concrete counterexamples are welcome.*
