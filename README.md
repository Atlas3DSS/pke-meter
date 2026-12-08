# PKE-01 Pocket Scanner (`Atlas3DSS/pke-meter`)

An open, zero-dependency, item-level scanner for everyday feeds, recipes, quotes, clips, and threads — built for Atlas Omni and packaged cleanly under MIT so any developer, browser extension, RSS reader, or local app can embed, fork, and improve it.

We built this because we got tired of not being able to tell anymore either, and nobody wants a bossy black box telling them what to think.

## Four Ground Rules
1. **Checks the single item only — never labels people or outlets.** Outlet badges flatten real information and trigger tribal reflexes. Every card gets checked fresh on its own lights.
2. **No black box — every light stays visible.** Instead of a hidden score, the scanner shows each simple check-light that lit up so you make the call.
3. **Your colors, your dial — zero uploads.** Pick your favorite color or drop any photo into [my_kaleidoscope.html](my_kaleidoscope.html) and the local OKLCH kaleidoscope builds 4 colorblind-safe, non-tribal scanner bands on your own device (`0` photo bytes leave your browser).
4. **Always assume the scanner can be wrong (`Wrong? Tell us`).** Every output starts tentative until backed by inspectable receipts. Corrections flip your local screen immediately and optionally append to the open append-only ledger (`ledgers/fixes.jsonl`).

## Quick Start (Zero Install)
- **Live Conveyor Demo:** Open [`index.html`](index.html) directly in any browser (zero build step, zero CDN dependencies).
- **Build Your Own Meter (Cartridge Studio):** Open [`build_your_cartridge.html`](build_your_cartridge.html) — pick 3–5 plain-English check-lights for anything you care about, test live counterfactual edits locally, and download a valid `pke-cartridge-v1` JSON.
- **Personal Kaleidoscope Tool:** Open [`my_kaleidoscope.html`](my_kaleidoscope.html) — point at a color or drop a photo to generate your own 4-band gradient.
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
PKE-01 works for any category you care about — not just fact-checking. Build and test one visually in [`build_your_cartridge.html`](build_your_cartridge.html) or drop a JSON file in [`cartridges/`](cartridges/) following [`cartridges/SCHEMA.md`](cartridges/SCHEMA.md):
- `cartridges/quote_source.json` — Quote & Source
- `cartridges/recipe_howto.json` — Recipe & How-To
- `cartridges/crowd_vs_wave.json` — Crowd vs. Copy-Paste Wave
- `cartridges/calm_vs_bait.json` — Calm vs. Ragebait

## Append-Only Community Ledgers
- [`ledgers/gradients.jsonl`](ledgers/gradients.jsonl) — Opt-in personal kaleidoscope gradients (`photo_bytes_shared: 0`, zero PII).
- [`ledgers/fixes.jsonl`](ledgers/fixes.jsonl) — Open `"Wrong? Tell us"` correction receipts so anyone can audit false alarms and help tune cartridges.

Both ledgers are strictly **append-only** and verified by `python3 -I scripts/verify_append_only.py` in CI (`.github/workflows/append_only_check.yml`): prior lines may never be edited or deleted.

## License
MIT — see [LICENSE](LICENSE).

---

*Open frontier questions & prior-art calls: [nulspec.com/questions](https://nulspec.com/questions/) · Minimal Viable Corpus v1.1 (`btih:6bb952396faccd6d30d9b3e5b76d51b30582cc0b`) — pointers to earlier work or concrete counterexamples are welcome.*
