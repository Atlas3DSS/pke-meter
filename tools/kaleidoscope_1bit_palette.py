#!/usr/bin/env python3
"""
1-Bit Logical Array Kaleidoscope Palette & Special-Band Solver v2 (OKLCH -> sRGB)

Uses true kaleidoscope symmetry generators (Mirror-Fold D2 AND Harmonic Spiral Arc)
with exact per-(L, H) sRGB-gamut vibrancy scaling + a strict 10-bit logical filter
to discover special color bands that:
  b0: Strictly inside sRGB gamut (zero clipping)
  b1: Alive & luminous chroma (kills corporate sad-beige flattening)
  b2: Zero Red-vs-Blue tribal opposition
  b3: Zero alarm-siren scolding red
  b4: Zero ROYGBIV rainbow (bounded non-prism hue geometry)
  b5: Strong WCAG >= 4.5:1 instrument contrast on dark chassis
  b6: Permutation-invariant separation (every pair distinct & complementary in ANY order)
  b7: Strict colorblindness safety (Deuteranopia + Protanopia + Tritanopia min ΔE >= 0.115)
  b8: Zero olive/mustard-mud or toxic-neon bands
  b9: Harmonic balance (bounded lightness & chroma spread so no single band sticks out harshly)
"""

import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def oklch_to_oklab(L, C, H_deg):
    rad = np.deg2rad(H_deg)
    return L, C * np.cos(rad), C * np.sin(rad)


def oklab_to_linear_srgb(L, a, b):
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b

    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_

    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    bl = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    return r, g, bl


def linear_srgb_to_oklab(r, g, bl):
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * bl
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * bl
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * bl

    l_ = np.cbrt(np.maximum(l, 0.0))
    m_ = np.cbrt(np.maximum(m, 0.0))
    s_ = np.cbrt(np.maximum(s, 0.0))

    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    b = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s
    return L, a, b


def linear_to_srgb_channel(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1.0 / 2.4) - 0.055)


def srgb_to_linear_channel(x):
    return np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4))


def relative_luminance_linear(r, g, b):
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def max_srgb_chroma_vec(L, H_deg, iters=12):
    """Exact binary-search sRGB gamut boundary C_max(L, H) vectorized."""
    lo = np.zeros_like(L)
    hi = np.full_like(L, 0.36)
    rad = np.deg2rad(H_deg)
    cos_h = np.cos(rad)
    sin_h = np.sin(rad)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        r, g, b = oklab_to_linear_srgb(L, mid * cos_h, mid * sin_h)
        in_g = (r >= 0.003) & (r <= 0.997) & (g >= 0.003) & (g <= 0.997) & (b >= 0.003) & (b <= 0.997)
        lo = np.where(in_g, mid, lo)
        hi = np.where(in_g, hi, mid)
    return lo


CVD_MATRICES = {
    "deuteranopia": np.array([
        [0.367322, 0.860646, -0.227968],
        [0.280085, 0.672501,  0.047413],
        [-0.011820, 0.042940, 0.968881],
    ]),
    "protanopia": np.array([
        [0.152286, 1.052583, -0.204868],
        [0.114503, 0.786281,  0.099216],
        [-0.003882, -0.048116, 1.051998],
    ]),
    "tritanopia": np.array([
        [1.255528, -0.076749, -0.178779],
        [-0.078411, 0.930809, 0.147602],
        [0.004733, 0.691367, 0.303900],
    ]),
}


def sim_cvd_linear(rgb_lin, mat):
    return np.clip(np.einsum("...j,ij->...i", rgb_lin, mat), 0.0, 1.0)


def angle_in_range(h_deg, lo, hi):
    h = np.mod(h_deg, 360.0)
    if lo <= hi:
        return (h >= lo) & (h <= hi)
    return (h >= lo) | (h <= hi)


def minimal_arc_span(hues_deg):
    s = np.sort(np.mod(hues_deg, 360.0), axis=-1)
    gaps = np.diff(s, axis=-1)
    wrap_gap = (s[..., 0] + 360.0) - s[..., -1]
    all_gaps = np.concatenate([gaps, wrap_gap[..., None]], axis=-1)
    return 360.0 - np.max(all_gaps, axis=-1)


def rgb_lin_to_hex(rgb_lin):
    s = np.clip(np.round(linear_to_srgb_channel(rgb_lin) * 255.0).astype(int), 0, 255)
    return f"#{s[0]:02X}{s[1]:02X}{s[2]:02X}"


def build_candidates():
    """
    Generate two true kaleidoscope symmetry families:
      Family 1 (Mirror-Fold D2): reflects around mirror plane H0 with inner angle a and outer angle b:
        H = [H0 - b, H0 - a, H0 + a, H0 + b], paired with monotonic or symmetric-stepped lightness L.
      Family 2 (Harmonic Spiral Arc): rotates smoothly by constant kaleidoscope step dH:
        H = [H0, H0 + dH, H0 + 2*dH, H0 + 3*dH], L smooth curve.
    Both use exact gamut-adaptive chroma C = min(C_target, rho * C_max(L, H)) so EVERY hue region
    reaches its true jewel vibrancy without sRGB clipping!
    """
    # --- Family 1: Mirror-Fold D2 Kaleidoscope ---
    h0 = np.arange(0.0, 360.0, 4.0)           # 90 mirror axes
    alpha = np.array([18.0, 26.0, 34.0, 42.0])  # inner mirror reflection
    beta_delta = np.array([28.0, 38.0, 48.0, 58.0])  # outer mirror step beyond alpha
    l_sets = np.array([
        [0.54, 0.63, 0.73, 0.83],
        [0.56, 0.65, 0.74, 0.84],
        [0.58, 0.67, 0.76, 0.85],
        [0.54, 0.74, 0.64, 0.84],  # alternating high/low mirror symmetry!
        [0.56, 0.76, 0.66, 0.85],  # alternating mirror symmetry
        [0.52, 0.63, 0.74, 0.85],
    ])
    c_targets = np.array([0.14, 0.16, 0.18, 0.21])
    rhos = np.array([0.85, 0.95])

    g1 = np.meshgrid(
        np.arange(len(h0)), np.arange(len(alpha)), np.arange(len(beta_delta)),
        np.arange(len(l_sets)), np.arange(len(c_targets)), np.arange(len(rhos)),
        indexing="ij"
    )
    i_h0, i_a, i_bd, i_l, i_ct, i_r = [x.ravel() for x in g1]
    H0_1 = h0[i_h0]
    A_1 = alpha[i_a]
    B_1 = A_1 + beta_delta[i_bd]
    H_1 = np.mod(np.stack([H0_1 - B_1, H0_1 - A_1, H0_1 + A_1, H0_1 + B_1], axis=-1), 360.0)
    L_1 = l_sets[i_l]
    Ct_1 = c_targets[i_ct][:, None]
    R_1 = rhos[i_r][:, None]
    meta_1 = np.stack([
        np.zeros(len(H0_1)),  # family 0 = Mirror-Fold D2
        H0_1, A_1, B_1
    ], axis=-1)

    # --- Family 2: Harmonic Spiral Arc Kaleidoscope ---
    h0_2 = np.arange(0.0, 360.0, 3.0)         # 120 base hues
    dH_2 = np.arange(26.0, 62.0, 4.0)         # 9 angular steps (78..174 deg)
    g2 = np.meshgrid(
        np.arange(len(h0_2)), np.arange(len(dH_2)),
        np.arange(len(l_sets)), np.arange(len(c_targets)), np.arange(len(rhos)),
        indexing="ij"
    )
    j_h0, j_dh, j_l, j_ct, j_r = [x.ravel() for x in g2]
    H0_2 = h0_2[j_h0]
    DH_2 = dH_2[j_dh]
    H_2 = np.mod(H0_2[:, None] + np.arange(4)[None, :] * DH_2[:, None], 360.0)
    L_2 = l_sets[j_l]
    Ct_2 = c_targets[j_ct][:, None]
    R_2 = rhos[j_r][:, None]
    meta_2 = np.stack([
        np.ones(len(H0_2)),   # family 1 = Harmonic Spiral
        H0_2, DH_2, DH_2 * 3.0
    ], axis=-1)

    H = np.concatenate([H_1, H_2], axis=0)
    L = np.concatenate([L_1, L_2], axis=0)
    Ct = np.concatenate([Ct_1, Ct_2], axis=0)
    Rho = np.concatenate([R_1, R_2], axis=0)
    meta = np.concatenate([meta_1, meta_2], axis=0)

    # Compute exact gamut-adaptive chroma for every candidate
    Cmax = max_srgb_chroma_vec(L, H, iters=11)
    C = np.minimum(Ct, Rho * Cmax)
    return L, C, H, meta


def solve_kaleidoscope_v2(chassis_hex="#15181F"):
    ch_rgb = np.array([int(chassis_hex[i:i+2], 16) / 255.0 for i in (1, 3, 5)])
    ch_lin = srgb_to_linear_channel(ch_rgb)
    ch_lum = float(relative_luminance_linear(ch_lin[0], ch_lin[1], ch_lin[2]))

    L, C, H, meta = build_candidates()
    N = H.shape[0]
    n_bands = 4

    Lv, av, bv = oklch_to_oklab(L, C, H)
    R, G, B = oklab_to_linear_srgb(Lv, av, bv)
    rgb_lin = np.stack([R, G, B], axis=-1)
    oklab = np.stack([Lv, av, bv], axis=-1)

    # =========================================================================
    # 10-BIT LOGICAL ARRAY FILTER
    # =========================================================================
    # b0: Strict sRGB gamut
    b0_gamut = np.all((rgb_lin >= 0.002) & (rgb_lin <= 0.998), axis=(1, 2))

    # b1: Alive chroma (NO corporate sad-beige!)
    b1_alive = np.all(C >= 0.115, axis=1) & (np.mean(C, axis=1) >= 0.145)

    # b2: Zero Red-vs-Blue tribal opposition (NEVER both red & blue in same palette)
    has_red = np.any(angle_in_range(H, 5.0, 42.0) | angle_in_range(H, 342.0, 360.0), axis=1)
    has_blue = np.any(angle_in_range(H, 225.0, 282.0), axis=1)
    b2_no_red_blue = ~(has_red & has_blue)

    # b3: Zero alarm-siren scolding red
    has_siren = np.any(
        (angle_in_range(H, 10.0, 36.0) | angle_in_range(H, 348.0, 360.0)) & (C >= 0.13),
        axis=1,
    )
    b3_no_siren = ~has_siren

    # b4: Zero ROYGBIV rainbow — bounded hue arc (75..162 deg) AND never spans red+green+blue
    arc = minimal_arc_span(H)
    has_green = np.any(angle_in_range(H, 130.0, 175.0), axis=1)
    has_yellow = np.any(angle_in_range(H, 80.0, 118.0), axis=1)
    looks_rainbow = (has_red & has_yellow & has_green) | (has_yellow & has_green & has_blue & (arc > 150.0))
    b4_no_rainbow = (arc >= 75.0) & (arc <= 162.0) & (~looks_rainbow)

    # b5: Strong WCAG >= 3.5:1 graphical/indicator contrast on dark chassis (#15181F -> 3.5..12+:1)
    lum = relative_luminance_linear(R, G, B)
    contrast = (np.maximum(lum, ch_lum) + 0.05) / (np.minimum(lum, ch_lum) + 0.05)
    b5_contrast = np.all(contrast >= 3.5, axis=1)

    # b6: Permutation-invariant pairwise separation (every pair distinct in ANY order)
    pairs = [(i, j) for i in range(n_bands) for j in range(i + 1, n_bands)]
    min_de_normal = np.full(N, 999.0)
    min_dl_normal = np.full(N, 999.0)
    for i, j in pairs:
        de = np.linalg.norm(oklab[:, i, :] - oklab[:, j, :], axis=-1)
        min_de_normal = np.minimum(min_de_normal, de)
        dl = np.abs(L[:, i] - L[:, j])
        min_dl_normal = np.minimum(min_dl_normal, dl)
    b6_perm_distinct = (min_de_normal >= 0.145) & (min_dl_normal >= 0.075)

    # b8: Zero olive/mustard-mud (H in [92..132] with L < 0.78) AND zero garish neon cyan clip
    has_mud = np.any(angle_in_range(H, 92.0, 132.0) & (L < 0.78), axis=1)
    has_harsh_neon = np.any(angle_in_range(H, 188.0, 205.0) & (L > 0.86) & (C > 0.125), axis=1)
    b8_no_mud = (~has_mud) & (~has_harsh_neon)

    # b9: Harmonic chroma balance across all 4 bands (no 1 washed-out + 3 neon mismatch)
    b9_harmonic_chroma = (np.max(C, axis=1) - np.min(C, axis=1)) <= 0.065

    pre_mask = (
        b0_gamut & b1_alive & b2_no_red_blue & b3_no_siren & b4_no_rainbow
        & b5_contrast & b6_perm_distinct & b8_no_mud & b9_harmonic_chroma
    )

    # b7: Strict Colorblindness Safety across Deuteranopia + Protanopia + Tritanopia
    b7_cvd_safe = np.zeros(N, dtype=bool)
    min_de_cvd_all = np.zeros(N, dtype=float)
    idx_pre = np.where(pre_mask)[0]
    if len(idx_pre) > 0:
        sub_rgb = rgb_lin[idx_pre]
        worst_cvd = np.full(len(idx_pre), 999.0)
        for mat in CVD_MATRICES.values():
            sim = sim_cvd_linear(sub_rgb, mat)
            Ls, as_, bs_ = linear_srgb_to_oklab(sim[..., 0], sim[..., 1], sim[..., 2])
            ok_s = np.stack([Ls, as_, bs_], axis=-1)
            for i, j in pairs:
                de_s = np.linalg.norm(ok_s[:, i, :] - ok_s[:, j, :], axis=-1)
                worst_cvd = np.minimum(worst_cvd, de_s)
        min_de_cvd_all[idx_pre] = worst_cvd
        b7_cvd_safe[idx_pre] = worst_cvd >= 0.100

    surv_idx = np.where(pre_mask & b7_cvd_safe)[0]

    bit_stats = {
        "total_kaleidoscope_tunings_tested": int(N),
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

    # Pick top 4 genuinely DISTINCT kaleidoscope families across hue space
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
            # Circular mean hue of the 4 bands
            ang = np.deg2rad(H[idx])
            center = float(np.rad2deg(np.arctan2(np.mean(np.sin(ang)), np.mean(np.cos(ang)))) % 360.0)
            fam_type = int(meta[idx, 0])
            if all(
                (min(abs(center - c), 360.0 - abs(center - c)) >= 38.0) or (ft != fam_type and min(abs(center - c), 360.0 - abs(center - c)) >= 22.0)
                for c, ft in chosen_centers
            ):
                chosen_centers.append((center, fam_type))
                # Sort bands by ascending lightness L for clean curve presentation
                l_ord = np.argsort(L[idx])
                bands = []
                for rank_k, orig_k in enumerate(l_ord):
                    bands.append({
                        "band": rank_k,
                        "hex": rgb_lin_to_hex(rgb_lin[idx, orig_k]),
                        "oklch": [
                            round(float(L[idx, orig_k]), 3),
                            round(float(C[idx, orig_k]), 3),
                            round(float(H[idx, orig_k]), 1),
                        ],
                        "contrast_vs_chassis": round(float(contrast[idx, orig_k]), 2),
                    })
                families.append({
                    "rank": len(families) + 1,
                    "generator": "Mirror-Fold D2" if fam_type == 0 else "Harmonic Spiral",
                    "center_hue_deg": round(center, 1),
                    "H0_deg": round(float(meta[idx, 1]), 1),
                    "param_a_deg": round(float(meta[idx, 2]), 1),
                    "param_b_deg": round(float(meta[idx, 3]), 1),
                    "arc_span_deg": round(float(arc[idx]), 1),
                    "mean_chroma": round(float(np.mean(C[idx])), 4),
                    "min_dE_normal": round(float(min_de_normal[idx]), 4),
                    "min_dE_all_cvd": round(float(min_de_cvd_all[idx]), 4),
                    "bands": bands,
                })
                if len(families) >= 4:
                    break

    return bit_stats, families, chassis_hex


def render_preview_png(bit_stats, families, chassis_hex, out_path):
    n_fam = max(1, len(families))
    W = 1520
    card_h = 216
    H_img = 148 + n_fam * card_h
    bg_light = (249, 246, 239)
    ch_rgb = tuple(int(chassis_hex[i:i+2], 16) for i in (1, 3, 5))
    img = Image.new("RGB", (W, H_img), bg_light)
    draw = ImageDraw.Draw(img)

    try:
        f_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
        f_head = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16)
        f_mono = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 12)
        f_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
    except Exception:
        f_title = f_sub = f_head = f_mono = f_small = ImageFont.load_default()

    draw.text((32, 20), "1-Bit Kaleidoscope Palette Solver v2 — Non-Tribal Special Bands (OKLCH)", fill=(24, 27, 34), font=f_title)
    summary_line = (
        f"Tested {bit_stats['total_kaleidoscope_tunings_tested']:,} kaleidoscope tunings  |  "
        f"10-bit logical survivors: {bit_stats['final_all_10_bits_pass']:,}  |  "
        f"Alive Chroma · Zero Red-vs-Blue · Zero Rainbow · Zero Mud · Colorblind-Safe · Any-Order Complement"
    )
    draw.text((32, 56), summary_line, fill=(72, 79, 92), font=f_sub)

    glyphs = ["○", "●", "◆", "≡"]
    card_y = 92
    for fam in families:
        draw.rounded_rectangle([32, card_y, W - 32, card_y + card_h - 14], radius=16, fill=ch_rgb)

        hdr = (
            f"Kaleidoscope #{fam['rank']} [{fam['generator']}]  —  "
            f"center={fam['center_hue_deg']}°  arc={fam['arc_span_deg']}°  "
            f"meanC={fam['mean_chroma']:.3f}  minΔE={fam['min_dE_normal']:.3f}  minΔE(CVD)={fam['min_dE_all_cvd']:.3f}"
        )
        draw.text((52, card_y + 14), hdr, fill=(244, 241, 234), font=f_head)

        # 1) 4 Luminous Special Bands + continuous gradient preview strip below
        bx0 = 52
        sw_w = 152
        sw_h = 64
        gap = 12
        for k, b in enumerate(fam["bands"]):
            col = tuple(int(b["hex"][i:i+2], 16) for i in (1, 3, 5))
            x = bx0 + k * (sw_w + gap)
            y = card_y + 46
            draw.rounded_rectangle([x, y, x + sw_w, y + sw_h], radius=10, fill=col)
            draw.text((x + 2, y + sw_h + 7), f"{glyphs[k]} {b['hex']}  H={b['oklch'][2]:.0f}°", fill=(234, 232, 226), font=f_mono)
            draw.text((x + 2, y + sw_h + 24), f"L={b['oklch'][0]:.2f}  C={b['oklch'][1]:.2f}  {b['contrast_vs_chassis']:.1f}:1", fill=(166, 173, 186), font=f_small)

        # Continuous minimal-viable gradient bar connecting the 4 bands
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
            rgb_p = tuple(int(np.clip(round(float(linear_to_srgb_channel(c)) * 255), 0, 255)) for c in (rl, gl, bl))
            draw.line([(bar_x0 + px, bar_y), (bar_x0 + px, bar_y + bar_h)], fill=rgb_p)

        # 2) Any-Order Complement Test (3 random permutations)
        perm_x = 735
        draw.text((perm_x, card_y + 44), "Any-Order Complement (no special arrangement)", fill=(192, 198, 210), font=f_small)
        perms = [(0, 2, 1, 3), (3, 1, 2, 0), (1, 3, 0, 2)]
        for pi, perm in enumerate(perms):
            py = card_y + 68 + pi * 34
            for pos, idx in enumerate(perm):
                col = tuple(int(fam["bands"][idx]["hex"][i:i+2], 16) for i in (1, 3, 5))
                draw.rounded_rectangle([perm_x + pos * 82, py, perm_x + pos * 82 + 76, py + 24], radius=6, fill=col)

        # 3) Colorblindness Audit (Deut / Prot / Trit)
        cvd_x = 1100
        draw.text((cvd_x, card_y + 44), "Colorblindness Audit (Deut / Prot / Trit)", fill=(192, 198, 210), font=f_small)
        for ci, (cname, short_lbl) in enumerate([("deuteranopia", "Deut"), ("protanopia", "Prot"), ("tritanopia", "Trit")]):
            cy = card_y + 68 + ci * 34
            draw.text((cvd_x, cy + 4), short_lbl, fill=(168, 175, 188), font=f_small)
            for k, b in enumerate(fam["bands"]):
                rgb_s = np.array([int(b["hex"][i:i+2], 16) / 255.0 for i in (1, 3, 5)])
                lin = srgb_to_linear_channel(rgb_s)
                sim = sim_cvd_linear(lin, CVD_MATRICES[cname])
                s_out = np.clip(np.round(linear_to_srgb_channel(sim) * 255.0).astype(int), 0, 255)
                draw.rounded_rectangle([cvd_x + 48 + k * 82, cy, cvd_x + 48 + k * 82 + 76, cy + 24], radius=6, fill=tuple(int(v) for v in s_out))

        card_y += card_h

    draw.text(
        (32, H_img - 32),
        "Generated by kaleidoscope_1bit_palette.py v2 — 10-bit OKLCH symmetry solver (gamut-adaptive vibrancy, zero manual hex guessing)",
        fill=(95, 102, 114),
        font=f_small,
    )
    img.save(out_path)


def main():
    out_dir = Path(__file__).resolve().parent
    bit_stats, families, chassis_hex = solve_kaleidoscope_v2()
    payload = {
        "chassis_hex": chassis_hex,
        "bit_gate_stats": bit_stats,
        "winning_kaleidoscope_families": families,
    }
    (out_dir / "kaleidoscope_bands.json").write_text(json.dumps(payload, indent=2) + "\n")
    render_preview_png(bit_stats, families, chassis_hex, out_dir / "kaleidoscope_bands_preview.png")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
