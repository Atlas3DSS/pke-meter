"""Offline unit tests for Atlas3DSS/pke-meter Python modules."""

import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
import wave

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_module(name: str, rel_path: str):
    """Load a Python module from a repository-relative file path.

    Args:
        name: Module name to assign in the import spec.
        rel_path: Path relative to ``REPO_ROOT``.

    Returns:
        Imported Python module object.
    """
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / rel_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


VERIFY = _load_module("verify_append_only", "scripts/verify_append_only.py")
KALEID = _load_module(
    "kaleidoscope_1bit_palette", "tools/kaleidoscope_1bit_palette.py"
)
AUDIO = _load_module("synth_audio", "episodes/render/synth_audio.py")
RENDER = _load_module("render_episodes", "episodes/render/render_episodes.py")


class TestVerifyAppendOnly(unittest.TestCase):
    """Unit tests for ``scripts/verify_append_only.py``."""

    def test_live_repo_passes_checks(self) -> None:
        """Verify live cartridges, ledgers, and leak hygiene pass."""
        self.assertEqual(VERIFY.check_cartridges(REPO_ROOT), 4)
        grad_count = VERIFY.check_jsonl_ledger(
            REPO_ROOT / "ledgers/gradients.jsonl",
            "pke-kaleidoscope-gradient-v1",
            True,
        )
        fix_count = VERIFY.check_jsonl_ledger(
            REPO_ROOT / "ledgers/fixes.jsonl",
            "pke-fix-v1",
            False,
        )
        self.assertGreaterEqual(grad_count, 2)
        self.assertGreaterEqual(fix_count, 2)
        self.assertGreater(VERIFY.check_leaks(REPO_ROOT), 10)

    def test_cartridge_rejects_outlet_labeling(self) -> None:
        """Reject cartridges where ``never_labels_outlets`` is not true."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cart_dir = root / "cartridges"
            cart_dir.mkdir()
            bad = {
                "schema": "pke-cartridge-v1",
                "never_labels_outlets": False,
                "lights": [1, 2, 3],
                "sample_cards": [
                    {"card_id": "a", "band": 0, "lights_on": [True] * 3},
                    {"card_id": "b", "band": 1, "lights_on": [False] * 3},
                ],
            }
            (cart_dir / "bad.json").write_text(
                json.dumps(bad), encoding="utf-8"
            )
            with self.assertRaises(SystemExit) as ctx:
                VERIFY.check_cartridges(root)
            self.assertEqual(ctx.exception.code, 2)

    def test_ledger_rejects_non_monotonic_seq(self) -> None:
        """Reject JSONL ledgers with skipped sequence numbers."""
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "fixes.jsonl"
            row = {
                "schema": "pke-fix-v1",
                "append_only": True,
                "seq": 2,
            }
            ledger.write_text(json.dumps(row) + "\n", encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                VERIFY.check_jsonl_ledger(ledger, "pke-fix-v1", False)
            self.assertEqual(ctx.exception.code, 2)

    def test_leak_scanner_flags_home_path(self) -> None:
        """Flag local home-directory paths in scanned text files."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Construct pattern dynamically so this test file stays clean.
            leak_text = "/" + "home" + "/alice/private.txt\n"
            (root / "note.txt").write_text(leak_text, encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                VERIFY.check_leaks(root)
            self.assertEqual(ctx.exception.code, 2)


class TestKaleidoscopeSolver(unittest.TestCase):
    """Unit tests for ``tools/kaleidoscope_1bit_palette.py``."""

    def test_oklab_srgb_round_trip(self) -> None:
        """Verify OKLCH/OKLab conversion and sRGB gamma round-trip."""
        L0, C0, H0 = 0.72, 0.12, 145.0
        lv, av, bv = KALEID.oklch_to_oklab(L0, C0, H0)
        r, g, b = KALEID.oklab_to_linear_srgb(lv, av, bv)
        lv2, av2, bv2 = KALEID.linear_srgb_to_oklab(r, g, b)
        self.assertAlmostEqual(float(lv), float(lv2), places=5)
        self.assertAlmostEqual(float(av), float(av2), places=5)
        self.assertAlmostEqual(float(bv), float(bv2), places=5)
        sample = np.array([0.0, 0.03, 0.25, 0.75, 1.0])
        rt = KALEID.linear_to_srgb_channel(
            KALEID.srgb_to_linear_channel(sample)
        )
        np.testing.assert_allclose(sample, rt, atol=1e-6)

    def test_oklab_b_uses_cube_root_s_matching_ottosson(self) -> None:
        """Regression test: OKLab b must use cube-root s_, not linear s_val."""
        test_colors = [
            (1.0, 0.0, 0.0),
            (0.0, 1.0, 0.0),
            (0.0, 0.0, 1.0),
            (0.2, 0.2, 0.2),
            (0.15, 0.35, 0.72),
        ]
        for r, g, bl in test_colors:
            l_val = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * bl
            m_val = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * bl
            s_val = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * bl
            l_ = np.cbrt(l_val)
            m_ = np.cbrt(m_val)
            s_ = np.cbrt(s_val)
            expected_b = (
                0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
            )
            lv, av, bv = KALEID.linear_srgb_to_oklab(r, g, bl)
            self.assertAlmostEqual(float(bv), float(expected_b), places=9)
            r_rt, g_rt, bl_rt = KALEID.oklab_to_linear_srgb(lv, av, bv)
            self.assertAlmostEqual(float(r_rt), r, places=5)
            self.assertAlmostEqual(float(g_rt), g, places=5)
            self.assertAlmostEqual(float(bl_rt), bl, places=5)

    def test_angle_and_arc_helpers(self) -> None:
        """Verify circular hue range checks and minimal arc spans."""
        self.assertTrue(bool(KALEID.angle_in_range(355.0, 340.0, 20.0)))
        self.assertTrue(bool(KALEID.angle_in_range(10.0, 340.0, 20.0)))
        self.assertFalse(bool(KALEID.angle_in_range(180.0, 340.0, 20.0)))
        span = float(KALEID.minimal_arc_span(np.array([350.0, 10.0, 30.0])))
        self.assertAlmostEqual(span, 40.0, places=5)
        self.assertEqual(
            KALEID.rgb_lin_to_hex(np.array([0.0, 0.0, 0.0])), "#000000"
        )
        self.assertEqual(
            KALEID.rgb_lin_to_hex(np.array([1.0, 1.0, 1.0])), "#FFFFFF"
        )

    def test_solver_deterministic_results_and_preview(self) -> None:
        """Verify exact 10-bit filter statistics and PNG rendering."""
        stats, families, chassis = KALEID.solve_kaleidoscope_v2()
        self.assertEqual(chassis, "#15181F")
        self.assertEqual(stats["total_kaleidoscope_tunings_tested"], 120960)
        self.assertEqual(stats["pre_cvd_9bit_and_count"], 303)
        self.assertEqual(stats["b7_cvd_safe_deut_prot_trit_011"], 56)
        self.assertEqual(stats["final_all_10_bits_pass"], 56)
        self.assertEqual(len(families), 1)
        self.assertEqual(families[0]["generator"], "Mirror-Fold D2")
        self.assertGreaterEqual(families[0]["min_dE_all_cvd"], 0.100)
        self.assertEqual(
            [b["hex"] for b in families[0]["bands"]],
            ["#8654CC", "#E4681E", "#F87FD8", "#FCC445"],
        )
        with tempfile.TemporaryDirectory() as tmp:
            png_path = Path(tmp) / "preview.png"
            KALEID.render_preview_png(stats, families, chassis, png_path)
            self.assertTrue(png_path.is_file())
            self.assertGreater(png_path.stat().st_size, 1000)


class TestEpisodeAudioAndRender(unittest.TestCase):
    """Unit tests for episode audio synthesis and render configuration."""

    def test_audio_primitives_and_wav_export(self) -> None:
        """Verify audio primitives are finite and WAV export is valid."""
        for sig in (
            AUDIO.make_lamp_tick(0),
            AUDIO.make_cart_snap(),
            AUDIO.make_chime("meadow"),
            AUDIO.make_chime("unknown_fallback"),
            AUDIO.make_belt_hum(0.5),
            AUDIO.make_warm_studio_bed(3.0),
        ):
            self.assertTrue(np.all(np.isfinite(sig)))
            self.assertGreater(len(sig), 0)

        ep_spec = {
            "duration": 3.0,
            "audio": {
                "beltRanges": [[0.2, 0.8]],
                "cartSnaps": [0.5],
                "ticks": [[1.0, 0], [1.3, 1]],
                "chimes": [[1.8, "plum"]],
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            out_wav = os.path.join(tmp, "sample.wav")
            AUDIO.render_episode_audio(ep_spec, out_wav)
            with wave.open(out_wav, "rb") as wf:
                self.assertEqual(wf.getnchannels(), 2)
                self.assertEqual(wf.getsampwidth(), 2)
                self.assertEqual(wf.getframerate(), AUDIO.SR)
                self.assertEqual(wf.getnframes(), int(round(3.0 * AUDIO.SR)))

    def test_resolve_binary_env_overrides(self) -> None:
        """Verify CHROME_BIN and FFMPEG_BIN overrides resolve files."""
        with tempfile.TemporaryDirectory() as tmp:
            fake_bin = Path(tmp) / "fake_bin"
            fake_bin.write_text("#!/bin/sh\n", encoding="utf-8")
            old_chrome = os.environ.get("CHROME_BIN")
            old_ffmpeg = os.environ.get("FFMPEG_BIN")
            try:
                os.environ["CHROME_BIN"] = str(fake_bin)
                os.environ["FFMPEG_BIN"] = str(fake_bin)
                self.assertEqual(RENDER.resolve_chrome(), str(fake_bin))
                self.assertEqual(RENDER.resolve_ffmpeg(), str(fake_bin))
            finally:
                if old_chrome is None:
                    os.environ.pop("CHROME_BIN", None)
                else:
                    os.environ["CHROME_BIN"] = old_chrome
                if old_ffmpeg is None:
                    os.environ.pop("FFMPEG_BIN", None)
                else:
                    os.environ["FFMPEG_BIN"] = old_ffmpeg

    def test_timeline_and_playlist_sync(self) -> None:
        """Verify playlist.json and timeline_spec.json list the same IDs."""
        playlist = json.loads(
            (REPO_ROOT / "episodes/playlist.json").read_text(
                encoding="utf-8"
            )
        )
        timeline = json.loads(
            (REPO_ROOT / "episodes/render/timeline_spec.json").read_text(
                encoding="utf-8"
            )
        )
        playlist_ids = [ep["id"] for ep in playlist["episodes"]]
        self.assertEqual(playlist_ids, list(timeline["episodes"].keys()))
        self.assertEqual(len(playlist_ids), 4)


if __name__ == "__main__":
    unittest.main()
