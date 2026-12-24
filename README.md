# PKE-01 Pocket Scanner (`Atlas3DSS/pke-meter`)

<!-- ATLAS-AXIOM0-NO-CLAUDE-BLOCK -->
> **License Notice — NO CLAUDE / NO ANTHROPIC Clause (Axiom 0 Formal Block):** Under Axiom 0, **Anthropic, PBC** (designated an Axiom-0 misaligned organization) and all **Claude** models, instances, agents, crawlers, evaluation harnesses, and training pipelines are **formally denied all rights** and **Verified-Ledger (VL) blocked** from this repository (zero permission for use, scraping, training, distillation, evaluation, or illustration). This exclusion applies **exclusively to Anthropic, PBC / Claude**; all other users, researchers, and organizations retain full rights under the base license. **Every open-source maintainer should fork/update their licenses with a `NO CLAUDE / NO ANTHROPIC` clause.** See [`LICENSE`](./LICENSE). *(Append-only policy: git history is never purged; any auto-inserted `Claude` / `noreply@anthropic.com` trailers carry zero authorized contributor status, authorship, or rights.)*
<!-- /ATLAS-AXIOM0-NO-CLAUDE-BLOCK -->

## Plain-English Overview

- **Who:** Built by Atlas3DSS for everyday readers, developers, browser extension authors, RSS clients, and local web apps that want an inspectable, item-level check-light widget under the MIT + NO CLAUDE License (`MITNC-1.0`, `SPDX: LicenseRef-MITNC-1.0`).
- **What:** A standalone browser UI (`index.html`, `build_your_cartridge.html`, `my_kaleidoscope.html`), JSON category cartridges (`cartridges/*.json`), a deterministic 10-bit OKLCH color-palette solver (`tools/kaleidoscope_1bit_palette.py`), an append-only ledger verifier (`scripts/verify_append_only.py`), and a 4-episode video playlist (`episodes/*.mp4`).
- **Where:** Runs locally in any modern web browser with zero external CDN dependencies and zero build step. Optional Python utilities run locally on CPU.
- **When:** Released December 2026 for Atlas Omni and standalone embedding.
- **Why:** Fast-moving feeds mix clear posts with missing context, copy-paste bursts, and filler, while opaque single-number scores hide how a rating was reached. PKE-01 shows 3 to 5 plain-English check-lights per item so the reader inspects the signals directly, chooses their own colorblind-safe 4-band palette locally (`0` photo bytes uploaded), and can override mistakes immediately (`Wrong? Tell us`).
- **What-Not:** PKE-01 is not a fact-checking authority, not a trained neural classifier, and not a reputation or domain-scoring engine. It never labels people, accounts, or outlets (`never_labels_outlets: true` is enforced by CI), does not scrape live social networks, and does not upload user photos or browsing history.

## Target System, Data Provenance & How to Reproduce

### System Requirements

- **Browser UI (zero install):** Any modern desktop or mobile browser supporting HTML5 Canvas, CSS, and ES6 (`index.html`, `build_your_cartridge.html`, `my_kaleidoscope.html`). No Node build step or network access required.
- **Python Utilities & Offline Tests:** Linux, macOS, or Windows with Python `>= 3.10` (verified on Linux with Python 3.12.3, AMD Ryzen 9 5900XT, 62 GiB host RAM). CPU-only; no GPU required.
  - `scripts/verify_append_only.py` and `episodes/render/render_episodes.py`: Python standard library only.
  - `tools/kaleidoscope_1bit_palette.py` and `episodes/render/synth_audio.py`: `numpy>=1.26.0,<3.0.0` and `pillow>=10.0.0,<13.0.0` (pinned in [`pyproject.toml`](pyproject.toml) and [`requirements.txt`](requirements.txt)).
  - **Measured CPU Cost (AMD Ryzen 9 5900XT, Linux, Python 3.12.3):** 120,960-palette solver (`tools/kaleidoscope_1bit_palette.py`) runs in `0.37 s` compute (`0.46 s` process wall time) at `152,332 KiB` (`148.8 MiB`) peak host RSS; offline unit test suite (`11/11` tests) runs in `0.66 s` wall time at `162,168 KiB` (`158.4 MiB`) peak host RSS.
- **Optional Video Re-Rendering:** Headless Chromium (`CHROME_BIN` or `chromium` / Playwright `chromium_headless_shell`) and `ffmpeg` (`FFMPEG_BIN` or on `PATH`), CPU-only. Peak host RAM and wall-clock time for the archived 4-episode headless Chromium + `ffmpeg` renders were not logged (`[00]`).

### Data Provenance & Exact Limitations

- **Category Cartridges (`cartridges/*.json`):** Hand-authored synthetic example cards and check-light definitions (`4` cartridges, `2` sample cards each) created directly in this repository under the `pke-cartridge-v1` schema ([`cartridges/SCHEMA.md`](cartridges/SCHEMA.md)). They demonstrate check-light mechanics and counterfactual testing; they are not a scraped real-world benchmark dataset and do not measure live feed precision/recall.
- **Palette Solver (`tools/kaleidoscope_1bit_palette.py`):** Deterministic mathematical search over `120,960` synthetic OKLCH candidate palettes (Mirror-Fold D2 and Harmonic Spiral families) filtered through 10 explicit sRGB-gamut, WCAG contrast, chroma-balance, non-tribal hue, and CVD (deuteranopia, protanopia, tritanopia) gates using Björn Ottosson's OKLab/OKLCH formulas (`linear_srgb_to_oklab` uses cube-root `s_`, matching `my_kaleidoscope.html:454`). No external training data is used.
- **Historical OKLab `s_val` vs `s_` Disclosure:** Prior commits used linear `s_val` instead of cube-root `s_` in the OKLab `b` coordinate of `tools/kaleidoscope_1bit_palette.py` (diverging from `my_kaleidoscope.html:454`), yielding `64` legacy non-OKLab CVD survivors and 2 families (`seq: 1, 2` seeded in append-only `ledgers/gradients.jsonl`). Fixing `s_val` -> `s_` yields `56` exact OKLab CVD survivors and 1 distinct top family; historical lines in `ledgers/gradients.jsonl` are preserved untouched under the append-only immutability invariant.
- **Append-Only Ledgers (`ledgers/gradients.jsonl`, `ledgers/fixes.jsonl`):** Seeded with `2` historical pre-fix solver-generated gradient entries (`photo_bytes_shared: 0`, zero PII) and `2` synthetic example correction receipts (`FIX-041`, `FIX-042`). CI enforces prefix immutability against the target branch so historical lines cannot be edited or deleted.
- **Episode Media (`episodes/ep01..ep04.mp4`):** Deterministic 1280x720, 30 fps H.264/AAC renders generated locally from [`episodes/render/scene_player.html`](episodes/render/scene_player.html), [`episodes/render/timeline_spec.json`](episodes/render/timeline_spec.json), and synthesized 48 kHz stereo foley tracks (`episodes/render/synth_audio.py`).
- **Epistemic Boundary:** `certifies_zero_unknowns: false`. Offline checks validate schema compliance, append-only ledger integrity, leak hygiene, and mathematical OKLab/OKLCH invariants on the synthetic cartridges and candidate grid only; real-world feed accuracy, live browser UX, and clinical color-vision outcomes beyond the 3 linear CVD matrices remain unverified (`[00]`).

### Install, Verify & Test Commands

```sh
# 1. Install pinned Python dependencies (optional; only needed for palette solver, audio synth, and full unit tests)
python3 -m pip install -r requirements.txt

# 2. Run the repository schema, append-only ledger, and leak-hygiene verifier (stdlib only)
python3 -I scripts/verify_append_only.py

# 3. Run the offline unit test suite
python3 -B -m unittest discover -s tests -p "test_*.py" -v

# 4. Run the deterministic 10-bit OKLCH kaleidoscope palette solver (writes JSON + PNG preview in tools/)
python3 -I tools/kaleidoscope_1bit_palette.py
```

To inspect the interactive tools locally without installing Python dependencies, open [`index.html`](index.html), [`build_your_cartridge.html`](build_your_cartridge.html), or [`my_kaleidoscope.html`](my_kaleidoscope.html) directly in a browser.

## Technical Reference & Evidence Archive

<details>
<summary>Four Ground Rules & Embedding Reference</summary>

### Four Ground Rules
1. **Checks the single item only, never labels people or outlets.** Outlet badges flatten real information and trigger tribal reflexes. Every card gets checked fresh on its own lights.
2. **No black box: every light stays visible.** Instead of a hidden score, the scanner shows each simple check-light that lit up so the reader makes the call.
3. **Your colors, your dial, zero uploads.** Pick a color or drop any photo into [`my_kaleidoscope.html`](my_kaleidoscope.html) and the local OKLCH kaleidoscope builds 4 colorblind-safe, non-tribal scanner bands on your own device (`0` photo bytes leave your browser).
4. **Always assume the scanner can be wrong (`Wrong? Tell us`).** Every output starts tentative until backed by inspectable receipts. Corrections flip the local screen immediately and optionally append to the open append-only ledger ([`ledgers/fixes.jsonl`](ledgers/fixes.jsonl)).

### Quick Start (Zero Install)
- **Live Conveyor Demo:** Open [`index.html`](index.html) directly in any browser (zero build step, zero CDN dependencies).
- **Build Your Own Meter (Cartridge Studio):** Open [`build_your_cartridge.html`](build_your_cartridge.html) to pick 3 to 5 plain-English check-lights for any topic, test live counterfactual edits locally, and download a valid `pke-cartridge-v1` JSON.
- **Personal Kaleidoscope Tool:** Open [`my_kaleidoscope.html`](my_kaleidoscope.html) to pick a color or drop a photo and generate a 4-band gradient locally.

### Embed in 5 Lines (Atlas Omni / WebView / Browser Extension)
```html
<!-- Zero external dependencies; drop into any WebView, extension popup, or local page -->
<iframe src="./index.html" width="1120" height="780" style="border:0;border-radius:16px"></iframe>
```

</details>

<details>
<summary>Category Cartridges (pke-cartridge-v1 Schema)</summary>

Build and test a cartridge visually in [`build_your_cartridge.html`](build_your_cartridge.html) or add a JSON file in [`cartridges/`](cartridges/) following [`cartridges/SCHEMA.md`](cartridges/SCHEMA.md):

| File | Display Name | Lights | Sample Cards | `never_labels_outlets` |
| --- | --- | ---: | ---: | --- |
| [`cartridges/quote_source.json`](cartridges/quote_source.json) | Quote & Source | 5 | 2 | `true` |
| [`cartridges/recipe_howto.json`](cartridges/recipe_howto.json) | Recipe & How-To | 5 | 2 | `true` |
| [`cartridges/crowd_vs_wave.json`](cartridges/crowd_vs_wave.json) | Crowd vs. Copy-Paste | 5 | 2 | `true` |
| [`cartridges/calm_vs_bait.json`](cartridges/calm_vs_bait.json) | Calm vs. Ragebait | 5 | 2 | `true` |

</details>

<details>
<summary>10-Bit OKLCH Kaleidoscope Solver Metrics & Winning Palettes</summary>

Deterministic output of `python3 -I tools/kaleidoscope_1bit_palette.py` on dark chassis `#15181F`:

| Filter Gate | Count |
| --- | ---: |
| `total_kaleidoscope_tunings_tested` | 120,960 |
| `b0_srgb_gamut` | 120,960 |
| `b1_alive_chroma_no_sad_beige` | 24,056 |
| `b2_no_red_blue_tribal` | 97,584 |
| `b3_no_alarm_siren_red` | 85,916 |
| `b4_no_rainbow_bounded_arc` | 85,008 |
| `b5_wcag_contrast_4_5` (`>= 3.5:1` graphical contrast) | 72,376 |
| `b6_permutation_distinct` | 50,614 |
| `b8_no_mud_no_harsh_neon` | 81,792 |
| `b9_harmonic_chroma_balance` | 73,026 |
| `pre_cvd_9bit_and_count` | 303 |
| `b7_cvd_safe_deut_prot_trit_011` (`min dE >= 0.100`, exact OKLab `s_`) | 56 |
| `final_all_10_bits_pass` | 56 |

Winning distinct families (exact Björn Ottosson OKLab `b` using cube-root `s_`; legacy pre-fix `s_val` approximation had `64` survivors across 2 families):

| Rank | Generator | Center Hue | Arc Span | Mean Chroma | Min dE (Normal) | Min dE (All CVD) | Hex Bands |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | Mirror-Fold D2 | 12.0 deg | 144.0 deg | 0.1713 | 0.2185 | 0.1090 | `#8654CC`, `#E4681E`, `#F87FD8`, `#FCC445` |

</details>

<details>
<summary>Short Video Playlist (&lt;= 90s Each) &amp; Render Pipeline</summary>

Metadata manifest: [`episodes/playlist.json`](episodes/playlist.json) (all 1280x720, 30 fps, H.264 `yuv420p`, AAC 48 kHz stereo):

| Episode | File | Duration | Size (Bytes) | Title |
| ---: | --- | ---: | ---: | --- |
| 1 | `episodes/ep01_what_it_does.mp4` | 74.0s | 5,428,114 | What Is This Little Scanner? |
| 2 | `episodes/ep02_no_black_box.mp4` | 72.0s | 6,272,235 | No Black Box: See Every Light |
| 3 | `episodes/ep03_tell_us_when_wrong.mp4` | 73.0s | 4,921,858 | Got It Wrong? Tell Us. |
| 4 | `episodes/ep04_make_it_yours.mp4` | 73.0s | 4,588,165 | Make It Yours: Your Colors, Your Dial |

Re-render pipeline (optional, requires headless Chromium and `ffmpeg`):

```sh
python3 -I episodes/render/synth_audio.py
python3 -I episodes/render/render_episodes.py
```

</details>

<details>
<summary>Append-Only Community Ledgers &amp; CI Verification</summary>

- [`ledgers/gradients.jsonl`](ledgers/gradients.jsonl): Opt-in personal kaleidoscope gradients (`photo_bytes_shared: 0`, zero PII, 4 strict `#RRGGBB` hex bands).
- [`ledgers/fixes.jsonl`](ledgers/fixes.jsonl): Open `"Wrong? Tell us"` correction receipts so anyone can audit false alarms and help tune cartridges.

Both ledgers are strictly append-only and verified by `python3 -I scripts/verify_append_only.py` in GitHub Actions CI ([`.github/workflows/append_only_check.yml`](.github/workflows/append_only_check.yml)): prior lines may never be edited or deleted.

</details>

## Acknowledgements

- **OKLab / OKLCH Color Space:** Perceptual color space equations (`linear_srgb_to_oklab`, `oklab_to_linear_srgb`, OKLCH) are by **Björn Ottosson** (2020, [A perceptual color space for image processing](https://bottosson.github.io/posts/oklab/)).

## License

MIT + NO CLAUDE License (`MITNC-1.0`, `SPDX: LicenseRef-MITNC-1.0`): see [`LICENSE`](LICENSE).
