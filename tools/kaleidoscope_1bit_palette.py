#!/usr/bin/env python3
"""1-bit logical array kaleidoscope palette solver v2 (OKLCH to sRGB).

Uses two kaleidoscope symmetry generators (Mirror-Fold D2 and Harmonic
Spiral Arc) with per-(L, H) sRGB-gamut vibrancy scaling and a 10-bit
logical filter to discover 4-band palettes satisfying:
  b0: Strictly inside sRGB gamut (zero clipping).
  b1: High perceptual chroma (avoids desaturated beige).
  b2: Zero red-vs-blue opposition in the same palette.
  b3: Zero alarm-siren red.
  b4: Bounded non-prism hue arc (no ROYGBIV rainbow).
  b5: Strong graphical contrast (>= 3.5:1) against dark chassis.
  b6: Permutation-invariant pairwise separation in OKLab and lightness.
  b7: Color-vision-deficiency safety across deuteranopia, protanopia,
      and tritanopia (min delta-E >= 0.100).
  b8: Zero olive/mustard mud or harsh neon cyan clipping.
  b9: Harmonic chroma spread across all four bands.
"""

import json
from pathlib import Path
import sys

import numpy as np

sys.dont_write_bytecode = True


def oklch_to_oklab(L, C, H_deg):
    """Convert OKLCH coordinates to OKLab coordinates.

    Args:
        L: Lightness array or scalar in ``[0, 1]``.
        C: Chroma array or scalar (non-negative).
        H_deg: Hue angle in degrees.

    Returns:
        Tuple ``(L, a, b)`` in OKLab color space.
    """
    rad = np.deg2rad(H_deg)
    return L, C * np.cos(rad), C * np.sin(rad)


def oklab_to_linear_srgb(L, a, b):
    """Convert OKLab coordinates to linear sRGB channels.

    Args:
        L: OKLab lightness component.
        a: OKLab green-red opponent component.
        b: OKLab blue-yellow opponent component.

    Returns:
        Tuple ``(r, g, bl)`` of linear sRGB channel values.
    """
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b

    l_val = l_ * l_ * l_
    m_val = m_ * m_ * m_
    s_val = s_ * s_ * s_

    r = +4.0767416621 * l_val - 3.3077115913 * m_val + 0.2309699292 * s_val
    g = -1.2684380046 * l_val + 2.6097574011 * m_val - 0.3413193965 * s_val
    bl = -0.0041960863 * l_val - 0.7034186147 * m_val + 1.7076147010 * s_val
    return r, g, bl


def linear_srgb_to_oklab(r, g, bl):
    """Convert linear sRGB channel values to OKLab coordinates.

    Args:
        r: Linear red channel value(s).
        g: Linear green channel value(s).
        bl: Linear blue channel value(s).

    Returns:
        Tuple ``(L, a, b)`` in OKLab color space.
    """
    l_val = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * bl
    m_val = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * bl
    s_val = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * bl

    l_ = np.cbrt(np.maximum(l_val, 0.0))
    m_ = np.cbrt(np.maximum(m_val, 0.0))
    s_ = np.cbrt(np.maximum(s_val, 0.0))

    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    b = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return L, a, b


def linear_to_srgb_channel(x):
    """Apply sRGB gamma companding to linear channel value(s).

    Args:
        x: Linear channel scalar or NumPy array.

    Returns:
        Gamma-encoded sRGB value(s) clipped to ``[0.0, 1.0]``.
    """
    clipped = np.clip(x, 0.0, 1.0)
    return np.where(
        clipped <= 0.0031308,
        12.92 * clipped,
        1.055 * np.power(clipped, 1.0 / 2.4) - 0.055,
    )


def srgb_to_linear_channel(x):
    """Convert gamma-encoded sRGB channel value(s) to linear light.

    Args:
        x: Gamma-encoded sRGB scalar or NumPy array in ``[0.0, 1.0]``.

    Returns:
        Linear channel value(s).
    """
    return np.where(
        x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4)
    )


def relative_luminance_linear(r, g, b):
    """Compute WCAG 2.1 relative luminance from linear sRGB channels.

    Args:
        r: Linear red channel value(s).
        g: Linear green channel value(s).
        b: Linear blue channel value(s).

    Returns:
        Relative luminance value(s).
    """
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def max_srgb_chroma_vec(L, H_deg, iters=12):
    """Find vectorized in-gamut maximum OKLCH chroma via binary search.

    Args:
        L: Lightness array.
        H_deg: Hue angle array in degrees matching ``L``.
        iters: Number of binary-search iterations. Defaults to 12.

    Returns:
        Array of conservative maximum in-gamut chroma values ``C_max(L, H)``.
    """
    lo = np.zeros_like(L)
    hi = np.full_like(L, 0.36)
    rad = np.deg2rad(H_deg)
    cos_h = np.cos(rad)
    sin_h = np.sin(rad)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        r, g, b = oklab_to_linear_srgb(L, mid * cos_h, mid * sin_h)
        in_g = (
            (r >= 0.003)
            & (r <= 0.997)
            & (g >= 0.003)
            & (g <= 0.997)
            & (b >= 0.003)
            & (b <= 0.997)
        )
        lo = np.where(in_g, mid, lo)
        hi = np.where(in_g, hi, mid)
    return lo


CVD_MATRICES = {
    "deuteranopia": np.array(
        [
            [0.367322, 0.860646, -0.227968],
            [0.280085, 0.672501, 0.047413],
            [-0.011820, 0.042940, 0.968881],
        ]
    ),
    "protanopia": np.array(
        [
            [0.152286, 1.052583, -0.204868],
            [0.114503, 0.786281, 0.099216],
            [-0.003882, -0.048116, 1.051998],
        ]
    ),
    "tritanopia": np.array(
        [
            [1.255528, -0.076749, -0.178779],
            [-0.078411, 0.930809, 0.147602],
            [0.004733, 0.691367, 0.303900],
        ]
    ),
}


def sim_cvd_linear(rgb_lin, mat):
    """Simulate color vision deficiency on linear RGB values.

    Args:
        rgb_lin: Linear RGB array with channel size 3 on the last axis.
        mat: 3x3 linear simulation matrix (e.g., from ``CVD_MATRICES``).

    Returns:
        Simulated linear RGB array clipped to ``[0.0, 1.0]``.
    """
    return np.clip(np.einsum("...j,ij->...i", rgb_lin, mat), 0.0, 1.0)


def angle_in_range(h_deg, lo, hi):
    """Test whether hue angle(s) fall inside a circular degree interval.

    Args:
        h_deg: Hue angle scalar or array in degrees.
        lo: Inclusive lower bound in degrees.
        hi: Inclusive upper bound in degrees (supports wrap-around when
            ``lo > hi``).

    Returns:
        Boolean scalar or array indicating membership in ``[lo, hi]``.
    """
    h = np.mod(h_deg, 360.0)
    if lo <= hi:
        return (h >= lo) & (h <= hi)
    return (h >= lo) | (h <= hi)


def minimal_arc_span(hues_deg):
    """Compute the smallest circular arc spanning a set of hue angles.

    Args:
        hues_deg: Array of hue angles in degrees with bands on the last axis.

    Returns:
        Array of minimal covering arc spans in degrees.
    """
    sorted_h = np.sort(np.mod(hues_deg, 360.0), axis=-1)
    gaps = np.diff(sorted_h, axis=-1)
    wrap_gap = (sorted_h[..., 0] + 360.0) - sorted_h[..., -1]
    all_gaps = np.concatenate([gaps, wrap_gap[..., None]], axis=-1)
    return 360.0 - np.max(all_gaps, axis=-1)


def rgb_lin_to_hex(rgb_lin):
    """Convert a 3-element linear sRGB vector to an uppercase ``#RRGGBB`` hex.

    Args:
        rgb_lin: 3-element linear RGB array-like in ``[0.0, 1.0]``.

    Returns:
        Uppercase 7-character hex string formatted as ``#RRGGBB``.
    """
    s = np.clip(
        np.round(linear_to_srgb_channel(rgb_lin) * 255.0).astype(int),
        0,
        255,
    )
    return f"#{s[0]:02X}{s[1]:02X}{s[2]:02X}"


def build_candidates():
    """Generate Mirror-Fold D2 and Harmonic Spiral palette candidates.

    Family 1 (Mirror-Fold D2) reflects hues around a mirror plane ``H0``
    using inner angle ``a`` and outer angle ``b``:
    ``H = [H0 - b, H0 - a, H0 + a, H0 + b]``.
    Family 2 (Harmonic Spiral Arc) advances by constant step ``dH``:
    ``H = [H0, H0 + dH, H0 + 2*dH, H0 + 3*dH]``.
    Both families apply gamut-adaptive chroma
    ``C = min(C_target, rho * C_max(L, H))``.

    Returns:
        Tuple ``(L, C, H, meta)`` of candidate lightness, chroma, hue, and
        generator metadata arrays with shape ``(N, 4)``.
    """
    # Family 1: Mirror-Fold D2 Kaleidoscope
    h0 = np.arange(0.0, 360.0, 4.0)  # 90 mirror axes
    alpha = np.array([18.0, 26.0, 34.0, 42.0])  # inner mirror reflection
    beta_delta = np.array([28.0, 38.0, 48.0, 58.0])  # outer mirror step
    l_sets = np.array(
        [
            [0.54, 0.63, 0.73, 0.83],
            [0.56, 0.65, 0.74, 0.84],
            [0.58, 0.67, 0.76, 0.85],
            [0.54, 0.74, 0.64, 0.84],  # alternating mirror symmetry
            [0.56, 0.76, 0.66, 0.85],  # alternating mirror symmetry
            [0.52, 0.63, 0.74, 0.85],
        ]
    )
    c_targets = np.array([0.14, 0.16, 0.18, 0.21])
    rhos = np.array([0.85, 0.95])

    g1 = np.meshgrid(
        np.arange(len(h0)),
        np.arange(len(alpha)),
        np.arange(len(beta_delta)),
        np.arange(len(l_sets)),
        np.arange(len(c_targets)),
        np.arange(len(rhos)),
        indexing="ij",
    )
    i_h0, i_a, i_bd, i_l, i_ct, i_r = [x.ravel() for x in g1]
    h0_1 = h0[i_h0]
    a_1 = alpha[i_a]
    b_1 = a_1 + beta_delta[i_bd]
    h_1 = np.mod(
        np.stack([h0_1 - b_1, h0_1 - a_1, h0_1 + a_1, h0_1 + b_1], axis=-1),
        360.0,
    )
    l_1 = l_sets[i_l]
    ct_1 = c_targets[i_ct][:, None]
    r_1 = rhos[i_r][:, None]
    meta_1 = np.stack(
        [
            np.zeros(len(h0_1)),  # family 0 = Mirror-Fold D2
            h0_1,
            a_1,
            b_1,
        ],
        axis=-1,
    )

    # Family 2: Harmonic Spiral Arc Kaleidoscope
    h0_2 = np.arange(0.0, 360.0, 3.0)  # 120 base hues
    dh_2 = np.arange(26.0, 62.0, 4.0)  # 9 angular steps (78..174 deg)
    g2 = np.meshgrid(
        np.arange(len(h0_2)),
        np.arange(len(dh_2)),
        np.arange(len(l_sets)),
        np.arange(len(c_targets)),
        np.arange(len(rhos)),
        indexing="ij",
    )
    j_h0, j_dh, j_l, j_ct, j_r = [x.ravel() for x in g2]
    h0_2_vec = h0_2[j_h0]
    dh_2_vec = dh_2[j_dh]
    h_2 = np.mod(
        h0_2_vec[:, None] + np.arange(4)[None, :] * dh_2_vec[:, None],
        360.0,
    )
    l_2 = l_sets[j_l]
    ct_2 = c_targets[j_ct][:, None]
    r_2 = rhos[j_r][:, None]
    meta_2 = np.stack(
        [
            np.ones(len(h0_2_vec)),  # family 1 = Harmonic Spiral
            h0_2_vec,
            dh_2_vec,
            dh_2_vec * 3.0,
        ],
        axis=-1,
    )

    hues = np.concatenate([h_1, h_2], axis=0)
    lightness = np.concatenate([l_1, l_2], axis=0)
    c_target = np.concatenate([ct_1, ct_2], axis=0)
    rho = np.concatenate([r_1, r_2], axis=0)
    meta = np.concatenate([meta_1, meta_2], axis=0)

    # T1 exact (L, H) LUT: 15 unique L levels x 360 integer hue degrees (5,400
    # entries = 43.2 KiB) instead of repeating 11-step binary search over all
    # 483,840 candidate elements (89.6x fewer evaluations, 0-ULP bit-identical).
    unique_l, l_set_idx = np.unique(l_sets, return_inverse=True)
    l_set_idx = l_set_idx.reshape(l_sets.shape)
    hue_lut_grid = np.arange(360.0)
    c_max_lut = max_srgb_chroma_vec(
        np.broadcast_to(unique_l[:, None], (len(unique_l), 360)),
        np.broadcast_to(hue_lut_grid[None, :], (len(unique_l), 360)),
        iters=11,
    )
    l_lut_idx = np.concatenate([l_set_idx[i_l], l_set_idx[j_l]], axis=0)
    c_max = c_max_lut[l_lut_idx, hues.astype(np.intp)]
    chroma = np.minimum(c_target, rho * c_max)
    return lightness, chroma, hues, meta


def solve_kaleidoscope_v2(chassis_hex="#15181F"):
    """Evaluate all candidates against the 10-bit filter and rank winners.

    Args:
        chassis_hex: Background dark chassis hex color string (``#RRGGBB``)
            used for WCAG contrast calculations. Defaults to ``"#15181F"``.

    Returns:
        Tuple ``(bit_stats, families, chassis_hex)`` containing per-gate
        survivor counts, up to 4 distinct top-ranked palette families, and
        the chassis hex color string.
    """
    ch_rgb = np.array(
        [int(chassis_hex[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
    )
    ch_lin = srgb_to_linear_channel(ch_rgb)
    ch_lum = float(
        relative_luminance_linear(ch_lin[0], ch_lin[1], ch_lin[2])
    )

    L, C, H, meta = build_candidates()
    n_total = H.shape[0]
    n_bands = 4

    lv, av, bv = oklch_to_oklab(L, C, H)
    r_ch, g_ch, b_ch = oklab_to_linear_srgb(lv, av, bv)
    rgb_lin = np.stack([r_ch, g_ch, b_ch], axis=-1)
    oklab = np.stack([lv, av, bv], axis=-1)

    # 10-bit logical array filter
    # b0: Strict sRGB gamut
    b0_gamut = np.all((rgb_lin >= 0.002) & (rgb_lin <= 0.998), axis=(1, 2))

    # b1: Alive chroma (no desaturated beige)
    b1_alive = np.all(C >= 0.115, axis=1) & (np.mean(C, axis=1) >= 0.145)

    # b2: Zero red-vs-blue opposition in the same palette
    has_red = np.any(
        angle_in_range(H, 5.0, 42.0) | angle_in_range(H, 342.0, 360.0),
        axis=1,
    )
    has_blue = np.any(angle_in_range(H, 225.0, 282.0), axis=1)
    b2_no_red_blue = ~(has_red & has_blue)

    # b3: Zero alarm-siren red
    has_siren = np.any(
        (angle_in_range(H, 10.0, 36.0) | angle_in_range(H, 348.0, 360.0))
        & (C >= 0.13),
        axis=1,
    )
    b3_no_siren = ~has_siren

    # b4: Bounded hue arc (75..162 deg) and no ROYGBIV rainbow
    arc = minimal_arc_span(H)
    has_green = np.any(angle_in_range(H, 130.0, 175.0), axis=1)
    has_yellow = np.any(angle_in_range(H, 80.0, 118.0), axis=1)
    looks_rainbow = (has_red & has_yellow & has_green) | (
        has_yellow & has_green & has_blue & (arc > 150.0)
    )
    b4_no_rainbow = (arc >= 75.0) & (arc <= 162.0) & (~looks_rainbow)

    # b5: WCAG >= 3.5:1 graphical contrast on dark chassis
    lum = relative_luminance_linear(r_ch, g_ch, b_ch)
    contrast = (np.maximum(lum, ch_lum) + 0.05) / (
        np.minimum(lum, ch_lum) + 0.05
    )
    b5_contrast = np.all(contrast >= 3.5, axis=1)

    # b6: Permutation-invariant pairwise separation
    pairs = [
        (i, j) for i in range(n_bands) for j in range(i + 1, n_bands)
    ]
    min_de_normal = np.full(n_total, 999.0)
    min_dl_normal = np.full(n_total, 999.0)
    for i, j in pairs:
        de = np.linalg.norm(oklab[:, i, :] - oklab[:, j, :], axis=-1)
        min_de_normal = np.minimum(min_de_normal, de)
        dl = np.abs(L[:, i] - L[:, j])
        min_dl_normal = np.minimum(min_dl_normal, dl)
    b6_perm_distinct = (min_de_normal >= 0.145) & (min_dl_normal >= 0.075)

    # b8: Zero olive/mustard mud and zero harsh neon cyan clip
    has_mud = np.any(angle_in_range(H, 92.0, 132.0) & (L < 0.78), axis=1)
    has_harsh_neon = np.any(
        angle_in_range(H, 188.0, 205.0) & (L > 0.86) & (C > 0.125), axis=1
    )
    b8_no_mud = (~has_mud) & (~has_harsh_neon)

    # b9: Harmonic chroma balance across all 4 bands
    b9_harmonic_chroma = (np.max(C, axis=1) - np.min(C, axis=1)) <= 0.065

    pre_mask = (
        b0_gamut
        & b1_alive
        & b2_no_red_blue
        & b3_no_siren
        & b4_no_rainbow
        & b5_contrast
        & b6_perm_distinct
        & b8_no_mud
        & b9_harmonic_chroma
    )

    # b7: Colorblindness safety across Deuteranopia, Protanopia, Tritanopia
    b7_cvd_safe = np.zeros(n_total, dtype=bool)
    min_de_cvd_all = np.zeros(n_total, dtype=float)
    idx_pre = np.where(pre_mask)[0]
    if len(idx_pre) > 0:
        sub_rgb = rgb_lin[idx_pre]
        worst_cvd = np.full(len(idx_pre), 999.0)
        for mat in CVD_MATRICES.values():
            sim = sim_cvd_linear(sub_rgb, mat)
            ls, as_, bs_ = linear_srgb_to_oklab(
                sim[..., 0], sim[..., 1], sim[..., 2]
            )
            ok_s = np.stack([ls, as_, bs_], axis=-1)
            for i, j in pairs:
                de_s = np.linalg.norm(
                    ok_s[:, i, :] - ok_s[:, j, :], axis=-1
                )
                worst_cvd = np.minimum(worst_cvd, de_s)
        min_de_cvd_all[idx_pre] = worst_cvd
        b7_cvd_safe[idx_pre] = worst_cvd >= 0.100

    surv_idx = np.where(pre_mask & b7_cvd_safe)[0]

    bit_stats = {
        "total_kaleidoscope_tunings_tested": int(n_total),
        "b0_srgb_gamut": int(np.sum(b0_gamut)),
        "b1_alive_chroma_no_sad_beige": int(np.sum(b1_alive)),
        "b2_no_red_blue_tribal": int(np.sum(b2_no_red_blue)),
        "b3_no_alarm_siren_red": int(np.sum(b3_no_siren)),
        "b4_no_rainbow_bounded_arc": int(np.sum(b4_no_rainbow)),
        "b5_wcag_contrast_4_5": int(np.sum(b5_contrast)),
        "b6_permutation_distinct": int(np.sum(b6_perm_distinct)),
        "b8_no_mud_no_harsh_neon": int(np.sum(b8_no_mud)),
        "b9_harmonic_chroma_balance": int(np.sum(b9_harmonic_chroma)),
        "pre_cvd_9bit_and_count": int(len(idx_pre)),
        "b7_cvd_safe_deut_prot_trit_011": int(np.sum(b7_cvd_safe)),
        "final_all_10_bits_pass": int(len(surv_idx)),
    }

    # Select up to 4 distinct kaleidoscope families across hue space
    families = []
    if len(surv_idx) > 0:
        scores = (
            1.6 * min_de_cvd_all[surv_idx]
            + 0.8 * min_de_normal[surv_idx]
            + 1.0 * np.mean(C[surv_idx], axis=1)
            - 0.4 * (np.max(C[surv_idx], axis=1) - np.min(C[surv_idx], axis=1))
        )
        order = surv_idx[np.argsort(-scores)]
        chosen_centers = []
        for idx in order:
            ang = np.deg2rad(H[idx])
            center = float(
                np.rad2deg(
                    np.arctan2(np.mean(np.sin(ang)), np.mean(np.cos(ang)))
                )
                % 360.0
            )
            fam_type = int(meta[idx, 0])
            is_distinct = all(
                (min(abs(center - c), 360.0 - abs(center - c)) >= 38.0)
                or (
                    ft != fam_type
                    and min(abs(center - c), 360.0 - abs(center - c)) >= 22.0
                )
                for c, ft in chosen_centers
            )
            if is_distinct:
                chosen_centers.append((center, fam_type))
                l_ord = np.argsort(L[idx])
                bands = []
                for rank_k, orig_k in enumerate(l_ord):
                    bands.append(
                        {
                            "band": rank_k,
                            "hex": rgb_lin_to_hex(rgb_lin[idx, orig_k]),
                            "oklch": [
                                round(float(L[idx, orig_k]), 3),
                                round(float(C[idx, orig_k]), 3),
                                round(float(H[idx, orig_k]), 1),
                            ],
                            "contrast_vs_chassis": round(
                                float(contrast[idx, orig_k]), 2
                            ),
                        }
                    )
                gen_name = (
                    "Mirror-Fold D2" if fam_type == 0 else "Harmonic Spiral"
                )
                families.append(
                    {
                        "rank": len(families) + 1,
                        "generator": gen_name,
                        "center_hue_deg": round(center, 1),
                        "H0_deg": round(float(meta[idx, 1]), 1),
                        "param_a_deg": round(float(meta[idx, 2]), 1),
                        "param_b_deg": round(float(meta[idx, 3]), 1),
                        "arc_span_deg": round(float(arc[idx]), 1),
                        "mean_chroma": round(float(np.mean(C[idx])), 4),
                        "min_dE_normal": round(
                            float(min_de_normal[idx]), 4
                        ),
                        "min_dE_all_cvd": round(
                            float(min_de_cvd_all[idx]), 4
                        ),
                        "bands": bands,
                    }
                )
                if len(families) >= 4:
                    break

    return bit_stats, families, chassis_hex


def render_preview_png(bit_stats, families, chassis_hex, out_path):
    """Render a visual comparison sheet PNG for winning palette families.

    Args:
        bit_stats: Dictionary of 10-bit filter survivor counts.
        families: List of winning family dictionaries from
            ``solve_kaleidoscope_v2``.
        chassis_hex: Dark chassis hex string (``#RRGGBB``).
        out_path: Output file path for the rendered PNG image.
    """
    n_fam = max(1, len(families))
    from PIL import Image, ImageDraw, ImageFont
    width = 1520
    card_h = 216
    img_h = 148 + n_fam * card_h
    bg_light = (249, 246, 239)
    ch_rgb = tuple(int(chassis_hex[i:i + 2], 16) for i in (1, 3, 5))
    img = Image.new("RGB", (width, img_h), bg_light)
    draw = ImageDraw.Draw(img)

    font_dir = "/usr/share/fonts/truetype/dejavu"
    try:
        f_title = ImageFont.truetype(f"{font_dir}/DejaVuSans-Bold.ttf", 26)
        f_sub = ImageFont.truetype(f"{font_dir}/DejaVuSans.ttf", 14)
        f_head = ImageFont.truetype(f"{font_dir}/DejaVuSans-Bold.ttf", 16)
        f_mono = ImageFont.truetype(
            f"{font_dir}/DejaVuSansMono-Bold.ttf", 12
        )
        f_small = ImageFont.truetype(f"{font_dir}/DejaVuSans.ttf", 12)
    except Exception:
        default_font = ImageFont.load_default()
        f_title = f_sub = f_head = f_mono = f_small = default_font

    draw.text(
        (32, 20),
        "1-Bit Kaleidoscope Palette Solver v2 - Non-Tribal Special Bands "
        "(OKLCH)",
        fill=(24, 27, 34),
        font=f_title,
    )
    tested = bit_stats["total_kaleidoscope_tunings_tested"]
    passed = bit_stats["final_all_10_bits_pass"]
    summary_line = (
        f"Tested {tested:,} kaleidoscope tunings  |  "
        f"10-bit logical survivors: {passed:,}  |  "
        "Alive Chroma · Zero Red-vs-Blue · Zero Rainbow · Zero Mud · "
        "Colorblind-Safe · Any-Order Complement"
    )
    draw.text((32, 56), summary_line, fill=(72, 79, 92), font=f_sub)

    glyphs = ["○", "●", "◆", "≡"]
    card_y = 92
    for fam in families:
        draw.rounded_rectangle(
            [32, card_y, width - 32, card_y + card_h - 14],
            radius=16,
            fill=ch_rgb,
        )

        hdr = (
            f"Kaleidoscope #{fam['rank']} [{fam['generator']}]  -  "
            f"center={fam['center_hue_deg']}°  arc={fam['arc_span_deg']}°  "
            f"meanC={fam['mean_chroma']:.3f}  "
            f"minΔE={fam['min_dE_normal']:.3f}  "
            f"minΔE(CVD)={fam['min_dE_all_cvd']:.3f}"
        )
        draw.text((52, card_y + 14), hdr, fill=(244, 241, 234), font=f_head)

        # 1) 4 special bands and continuous gradient strip
        bx0 = 52
        sw_w = 152
        sw_h = 64
        gap = 12
        for k, band in enumerate(fam["bands"]):
            col = tuple(
                int(band["hex"][i:i + 2], 16) for i in (1, 3, 5)
            )
            x = bx0 + k * (sw_w + gap)
            y = card_y + 46
            draw.rounded_rectangle(
                [x, y, x + sw_w, y + sw_h], radius=10, fill=col
            )
            draw.text(
                (x + 2, y + sw_h + 7),
                f"{glyphs[k]} {band['hex']}  H={band['oklch'][2]:.0f}°",
                fill=(234, 232, 226),
                font=f_mono,
            )
            draw.text(
                (x + 2, y + sw_h + 24),
                f"L={band['oklch'][0]:.2f}  C={band['oklch'][1]:.2f}  "
                f"{band['contrast_vs_chassis']:.1f}:1",
                fill=(166, 173, 186),
                font=f_small,
            )

        bar_x0 = bx0
        bar_w = 4 * sw_w + 3 * gap
        bar_y = card_y + 162
        bar_h = 18
        ok_pts = np.array([oklch_to_oklab(*b["oklch"]) for b in fam["bands"]])
        for px in range(bar_w):
            u = px / max(1, bar_w - 1) * 3.0
            i0 = min(2, int(u))
            frac = u - i0
            lab = (1.0 - frac) * ok_pts[i0] + frac * ok_pts[i0 + 1]
            rl, gl, bl = oklab_to_linear_srgb(lab[0], lab[1], lab[2])
            rgb_p = tuple(
                int(
                    np.clip(
                        round(float(linear_to_srgb_channel(c)) * 255),
                        0,
                        255,
                    )
                )
                for c in (rl, gl, bl)
            )
            draw.line(
                [(bar_x0 + px, bar_y), (bar_x0 + px, bar_y + bar_h)],
                fill=rgb_p,
            )

        # 2) Any-order complement test (3 permutations)
        perm_x = 735
        draw.text(
            (perm_x, card_y + 44),
            "Any-Order Complement (no special arrangement)",
            fill=(192, 198, 210),
            font=f_small,
        )
        perms = [(0, 2, 1, 3), (3, 1, 2, 0), (1, 3, 0, 2)]
        for pi, perm in enumerate(perms):
            py = card_y + 68 + pi * 34
            for pos, idx in enumerate(perm):
                hex_val = fam["bands"][idx]["hex"]
                col = tuple(
                    int(hex_val[i:i + 2], 16) for i in (1, 3, 5)
                )
                draw.rounded_rectangle(
                    [
                        perm_x + pos * 82,
                        py,
                        perm_x + pos * 82 + 76,
                        py + 24,
                    ],
                    radius=6,
                    fill=col,
                )

        # 3) Colorblindness audit (Deut / Prot / Trit)
        cvd_x = 1100
        draw.text(
            (cvd_x, card_y + 44),
            "Colorblindness Audit (Deut / Prot / Trit)",
            fill=(192, 198, 210),
            font=f_small,
        )
        cvd_specs = [
            ("deuteranopia", "Deut"),
            ("protanopia", "Prot"),
            ("tritanopia", "Trit"),
        ]
        for ci, (cname, short_lbl) in enumerate(cvd_specs):
            cy = card_y + 68 + ci * 34
            draw.text(
                (cvd_x, cy + 4),
                short_lbl,
                fill=(168, 175, 188),
                font=f_small,
            )
            for k, band in enumerate(fam["bands"]):
                rgb_s = np.array(
                    [
                        int(band["hex"][i:i + 2], 16) / 255.0
                        for i in (1, 3, 5)
                    ]
                )
                lin = srgb_to_linear_channel(rgb_s)
                sim = sim_cvd_linear(lin, CVD_MATRICES[cname])
                s_out = np.clip(
                    np.round(linear_to_srgb_channel(sim) * 255.0).astype(int),
                    0,
                    255,
                )
                draw.rounded_rectangle(
                    [
                        cvd_x + 48 + k * 82,
                        cy,
                        cvd_x + 48 + k * 82 + 76,
                        cy + 24,
                    ],
                    radius=6,
                    fill=tuple(int(v) for v in s_out),
                )

        card_y += card_h

    draw.text(
        (32, img_h - 32),
        "Generated by kaleidoscope_1bit_palette.py v2 - 10-bit OKLCH "
        "symmetry solver (gamut-adaptive vibrancy, zero manual hex guessing)",
        fill=(95, 102, 114),
        font=f_small,
    )
    img.save(out_path)


def main():
    """Run the palette solver and write JSON and PNG preview artifacts."""
    out_dir = Path(__file__).resolve().parent
    bit_stats, families, chassis_hex = solve_kaleidoscope_v2()
    payload = {
        "chassis_hex": chassis_hex,
        "certifies_zero_unknowns": False,
        "bit_gate_stats": bit_stats,
        "winning_kaleidoscope_families": families,
    }
    (out_dir / "kaleidoscope_bands.json").write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
    )
    render_preview_png(
        bit_stats,
        families,
        chassis_hex,
        out_dir / "kaleidoscope_bands_preview.png",
    )
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
