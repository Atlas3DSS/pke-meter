#!/usr/bin/env python3
"""Synthesize stereo 48 kHz studio foley WAV tracks for PKE-01 episodes.

Reads event timestamps from ``timeline_spec.json`` and generates deterministic
PCM stereo WAV files for each episode in the playlist.
"""

import json
import math
import os
import wave

import numpy as np

SR = 48000
ROOT = os.path.dirname(os.path.abspath(__file__))


def add_stereo(buf, start_s, sig, pan=0.0):
    """Mix a mono audio signal into a stereo buffer at a given timestamp.

    Args:
        buf: Two-channel ``(N, 2)`` float64 destination buffer modified in
            place.
        start_s: Insertion offset in seconds.
        sig: One-dimensional mono audio signal array.
        pan: Constant-power stereo pan in ``[-1.0, 1.0]``. Defaults to 0.0.
    """
    i0 = int(round(start_s * SR))
    if i0 >= len(buf) or i0 + len(sig) <= 0:
        return
    src_start = max(0, -i0)
    dst_start = max(0, i0)
    n = min(len(sig) - src_start, len(buf) - dst_start)
    if n <= 0:
        return
    l_gain = math.sqrt(0.5 * (1.0 - pan))
    r_gain = math.sqrt(0.5 * (1.0 + pan))
    seg = sig[src_start:src_start + n]
    buf[dst_start:dst_start + n, 0] += seg * l_gain
    buf[dst_start:dst_start + n, 1] += seg * r_gain


def make_lamp_tick(step_idx):
    """Synthesize an analog relay click paired with a marimba harmonic ping.

    Args:
        step_idx: Zero-based check-light step index selecting a pentatonic
            pitch from C5, D5, E5, G5, A5.

    Returns:
        One-dimensional float64 mono audio waveform array.
    """
    freqs = [523.25, 587.33, 659.25, 783.99, 880.00]
    f0 = freqs[step_idx % len(freqs)]
    dur = 0.14
    t = np.arange(int(SR * dur), dtype=np.float64) / SR
    click_env = np.exp(-t * 210.0)
    click = (
        np.sin(2 * np.pi * 1650.0 * t * np.exp(-t * 25.0)) * click_env * 0.16
    )
    tone_env = (1.0 - np.exp(-t * 500.0)) * np.exp(-t * 24.0)
    tone = (
        np.sin(2 * np.pi * f0 * t)
        + 0.22 * np.sin(2 * np.pi * f0 * 2.0 * t) * np.exp(-t * 40.0)
    ) * tone_env * 0.22
    return click + tone


def make_cart_snap():
    """Synthesize a tactile mechanical double-thock cartridge snap.

    Returns:
        One-dimensional float64 mono audio waveform array.
    """
    dur = 0.18
    t = np.arange(int(SR * dur), dtype=np.float64) / SR
    e1 = np.exp(-t * 90.0)
    s1 = (
        np.sin(2 * np.pi * (240.0 + 180.0 * np.exp(-t * 80.0)) * t)
        * e1
        * 0.28
    )
    t2 = np.maximum(0.0, t - 0.055)
    m2 = (t >= 0.055).astype(np.float64)
    e2 = np.exp(-t2 * 130.0) * m2
    s2 = (
        np.sin(2 * np.pi * (420.0 + 260.0 * np.exp(-t2 * 90.0)) * t2)
        * e2
        * 0.24
    )
    return s1 + s2


def make_chime(band):
    """Synthesize an arpeggiated electric-piano chime for a scanner band.

    Args:
        band: Band name key (``"meadow"``, ``"plum"``, ``"rose"``, or
            ``"ochre"``). Unknown names fall back to ``"meadow"``.

    Returns:
        One-dimensional float64 mono audio waveform array.
    """
    chords = {
        "meadow": [523.25, 659.25, 783.99],
        "plum": [440.00, 523.25, 659.25],
        "rose": [493.88, 587.33, 739.99],
        "ochre": [392.00, 493.88, 587.33],
    }
    freqs = chords.get(band, chords["meadow"])
    dur = 1.05
    out = np.zeros(int(SR * dur), dtype=np.float64)
    for idx, freq in enumerate(freqs):
        delay = idx * 0.055
        n_rem = len(out) - int(delay * SR)
        if n_rem <= 0:
            continue
        t = np.arange(n_rem, dtype=np.float64) / SR
        env = (1.0 - np.exp(-t * 140.0)) * np.exp(-t * 4.2)
        wave_f = (
            np.sin(2 * np.pi * freq * t)
            + 0.18 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 7.5)
            + 0.06 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 14.0)
        )
        out[int(delay * SR):] += wave_f * env * 0.14
    return out


def make_belt_hum(dur_s):
    """Synthesize a gentle conveyor motor hum with cosine fades.

    Args:
        dur_s: Duration of the conveyor motion segment in seconds.

    Returns:
        One-dimensional float64 mono audio waveform array.
    """
    n = max(1, int(SR * dur_s))
    t = np.arange(n, dtype=np.float64) / SR
    fade = min(0.18, dur_s * 0.25)
    env = np.ones(n, dtype=np.float64)
    fn = max(1, int(fade * SR))
    ramp = 0.5 - 0.5 * np.cos(np.pi * np.arange(fn) / fn)
    env[:fn] *= ramp
    env[-fn:] *= ramp[::-1]
    mod = 0.85 + 0.15 * np.sin(2 * np.pi * 4.2 * t)
    hum = (
        (
            0.55 * np.sin(2 * np.pi * 92.0 * t)
            + 0.30 * np.sin(2 * np.pi * 138.0 * t)
            + 0.15 * np.sin(2 * np.pi * 184.0 * t)
        )
        * mod
        * env
        * 0.045
    )
    return hum


def make_warm_studio_bed(dur_s):
    """Synthesize a low-level room tone drone spanning the full episode.

    Args:
        dur_s: Total episode duration in seconds.

    Returns:
        One-dimensional float64 mono audio waveform array.
    """
    n = int(SR * dur_s)
    t = np.arange(n, dtype=np.float64) / SR
    breathe = 0.72 + 0.28 * np.sin(2 * np.pi * 0.09 * t)
    pad = (
        (
            0.55 * np.sin(2 * np.pi * 130.81 * t)
            + 0.35 * np.sin(2 * np.pi * 196.00 * t)
            + 0.18 * np.sin(2 * np.pi * 261.63 * t)
        )
        * breathe
        * 0.016
    )
    fade_n = int(1.2 * SR)
    ramp = 0.5 - 0.5 * np.cos(np.pi * np.arange(fade_n) / fade_n)
    pad[:fade_n] *= ramp
    pad[-fade_n:] *= ramp[::-1]
    return pad


def render_episode_audio(ep_spec, out_wav):
    """Render and write a 16-bit stereo 48 kHz WAV file for one episode.

    Args:
        ep_spec: Episode specification dictionary containing ``duration``
            and ``audio`` cue lists.
        out_wav: Destination filesystem path for the output WAV file.
    """
    dur = float(ep_spec["duration"])
    n = int(round(dur * SR))
    buf = np.zeros((n, 2), dtype=np.float64)

    bed = make_warm_studio_bed(dur)
    buf[:, 0] += bed
    buf[:, 1] += bed

    aud = ep_spec["audio"]
    add_stereo(buf, 0.35, make_chime("plum") * 0.65, pan=0.0)

    for start_t, end_t in aud.get("beltRanges", []):
        if end_t > start_t:
            add_stereo(buf, start_t, make_belt_hum(end_t - start_t), pan=-0.18)

    for ts in aud.get("cartSnaps", []):
        add_stereo(buf, ts, make_cart_snap(), pan=-0.12)

    for ts, step_idx in aud.get("ticks", []):
        pan = -0.22 + (step_idx * 0.09)
        add_stereo(buf, ts, make_lamp_tick(step_idx), pan=pan)

    for ts, band in aud.get("chimes", []):
        add_stereo(buf, ts, make_chime(band), pan=0.20)

    peak = np.max(np.abs(buf))
    if peak > 0.0:
        buf = np.tanh(buf * 1.1) / math.tanh(1.1)
        buf = buf * (0.62 / max(0.62, np.max(np.abs(buf))))

    fo = int(0.6 * SR)
    buf[-fo:, 0] *= np.linspace(1.0, 0.0, fo)
    buf[-fo:, 1] *= np.linspace(1.0, 0.0, fo)

    pcm = np.clip(buf * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Wrote {out_wav} ({dur:.1f}s, peak={np.max(np.abs(buf)):.3f})")


def main():
    """Load ``timeline_spec.json`` and synthesize WAV tracks for episodes."""
    spec_path = os.path.join(ROOT, "timeline_spec.json")
    with open(spec_path, "r", encoding="utf-8") as handle:
        spec = json.load(handle)
    for ep_id, ep in spec["episodes"].items():
        out_wav = os.path.join(ROOT, f"{ep_id}_audio.wav")
        render_episode_audio(ep, out_wav)


if __name__ == "__main__":
    main()
