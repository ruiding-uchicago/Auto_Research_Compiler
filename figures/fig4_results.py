#!/usr/bin/env python3
"""
Figure 4 -- physics-refereed co-design scores for ARC and two commercial frontier
models on 25 briefs.

Panel a   Per-brief normalized co-design score, in two columns.  The 25 rows are
          partitioned into four bands (ARC ahead, all three at 100, a frontier model
          ahead, no objective ratio) and, inside each band, sorted by ARC's margin over
          the better of the two models.  The primary mark is the lead segment: the
          distance from the better model's score to ARC's score.  Dashed vertical rules
          mark the 25-brief means.
Panel b   The same three systems re-scored as literally answered, on the subset of
          briefs that can be graded that way.  Drawn only when an as-answered score
          table is supplied with --as-answered (same columns as scores.csv).

Every value is read from ../benchmark/scores.csv.  Writes fig4_results.pdf and
fig4_results.png to --out (default: $ARC_FIGURE_DIR, else the working directory).

    python fig4_results.py --out /path/to/output
"""

import argparse
import os

import matplotlib
matplotlib.use("Agg")

import arcstyle as A
A.use(constrained=False)

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

# ------------------------------------------------------------------ series identity
# Blue = ARC, in every figure of the set.  Green is NOT used here: #009E73 is the
# reserved VERIFIED / SUPPORTED hue across the figure set, and spending it on a
# baseline model would make a competitor read as a verified mark.  Identity is carried
# by marker shape (circle / square / diamond) as well as hue, never by hue alone.
C_ARC = A.BLUE          # ARC (ours)
C_GPT = A.VERMILLION    # gpt-5.6-sol
C_CLA = A.PURPLE        # claude-fable-5

FS_ROW   = 7.0          # 25 application rows -- the 7 pt floor, and only here
FS_TICK  = A.PT_LABEL
FS_AXIS  = A.PT_LABEL
FS_LEG   = A.PT_LABEL
FS_TAG   = 7.0
FS_BAND  = A.PT_LABEL
FS_VAL   = 7.0

_HERE = os.path.dirname(os.path.abspath(__file__))
_ap = argparse.ArgumentParser(description="Render Figure 4.")
_ap.add_argument("--scores", default=os.path.join(os.path.dirname(_HERE), "benchmark",
                                                  "scores.csv"))
_ap.add_argument("--as-answered", default=None,
                 help="optional as-answered score table; draws panel b when given")
_ap.add_argument("--out", default=os.environ.get("ARC_FIGURE_DIR", os.getcwd()),
                 help="output directory for fig4_results.pdf and .png")
ARGS = _ap.parse_args()
CSV_OBJ = ARGS.scores
CSV_ANS = ARGS.as_answered
DRAW_B = CSV_ANS is not None
os.makedirs(ARGS.out, exist_ok=True)
OUT = os.path.join(ARGS.out, "fig4_results")

# ------------------------------------------------------------------------------- data (a)
LABEL = {
    "pfas_gc5a_receptor_screen": "GC5A receptor screen",
    "orr_oh_screening_tier": "ORR screening tier",
    "ang_buffer_vessel": "ANG buffer vessel",
    "co_oxidation_catalyst": "CO oxidation",
    "sweat_chloride_sensor": "Sweat chloride sensor",
    "rgo_fet_channel_selection": "rGO FET channel",
    "pemwe_mea_membrane_ptl": "PEMWE membrane/PTL",
    "lspr_index_sensor": "LSPR index sensor",
    "electrochemical_sensor_codesign": "Electrochemical sensor",
    "pfos_bcd_rgfet_audit": "PFOS ChemFET",
    "mems_pressure_diaphragm": "MEMS diaphragm",
    "battery_cell_eis_codesign": "Battery + EIS",
    "hydrogen_electrode_catalyst": "Hydrogen electrode",
    "sic_companion_die": "SiC companion die",
    "li_metal_sei_coating": "Li-metal SEI",
    "cathodic_protection_setpoint": "Cathodic protection",
    "sky_window_shield": "Sky-window shield",
    "solar_cell_codesign": "Solar cell",
    "voltammetric_readout_protocol": "Voltammetric protocol",
    "photonic_metasurface_codesign": "Photonic metasurface",
    "pfas_water_treatment_codesign": "PFAS water treatment",
    "pem_membrane_hydration_floor": "PFSA hydration floor",
    "co2_ch4_separation": "CO$_2$/CH$_4$ separation",
    "chemiresistive_humidity_selectivity": "Chemiresistive sensor",
    "pem_mea_cathode_gdl": "PEMFC cathode GDL",
}

# short right-rail tags -- category names, not sentences
TAG = {
    "electrochemical_sensor_codesign": "abstention",
    "orr_oh_screening_tier": "abstention",
    "pfas_gc5a_receptor_screen": "negative control",
    "pem_membrane_hydration_floor": "no valid ratio",
    "pemwe_mea_membrane_ptl": "gpt uncertified",
}

obj = pd.read_csv(CSV_OBJ)
ans = pd.read_csv(CSV_ANS) if DRAW_B else None

mrow = obj[obj["application"] == "mean"].iloc[0]
M25 = {"arc": float(mrow["ours"]), "gpt": float(mrow["gpt-5.6-sol"]),
       "cla": float(mrow["claude-fable-5"])}

a = obj[obj["application"] != "mean"].copy().reset_index(drop=True)
assert len(a) == 25, len(a)
a["best_model"] = a[["claude-fable-5", "gpt-5.6-sol"]].max(axis=1)
a["lead"] = a["ours"] - a["best_model"]

DECISION = ["orr_oh_screening_tier", "pfas_gc5a_receptor_screen",
            "pem_membrane_hydration_floor"]           # no objective ratio to normalise

is_dec = a["application"].isin(DECISION)
b1 = a[(~is_dec) & (a["lead"] > 0)].sort_values("lead", ascending=False, kind="mergesort")
b2 = a[(~is_dec) & (a["lead"] == 0)].copy()
b2["low"] = b2[["claude-fable-5", "gpt-5.6-sol"]].min(axis=1)
b2 = b2.sort_values("low", ascending=True, kind="mergesort")
b3 = a[(~is_dec) & (a["lead"] < 0)].sort_values("lead", ascending=True, kind="mergesort")
b4 = a.set_index("application").loc[DECISION].reset_index()

# band names: noun phrases, no verb.  What each band means is the caption's job.
BANDS = [
    (b1, "ARC ahead", len(b1)),
    (b2, "both at 100", len(b2)),
    (b3, "a frontier model ahead", len(b3)),
    (b4, "no ratio", len(b4)),
]
assert sum(len(b) for b, _, _ in BANDS) == 25

# ------------------------------------------------------------------------------- data (b)
COLS = {"arc": "ours", "gpt": "gpt-5.6-sol", "cla": "claude-fable-5"}
PAIR = {}
if DRAW_B:
    o2 = obj[obj["application"] != "mean"].set_index("application")
    a2 = ans[ans["application"] != "mean"].set_index("application")
    sub = [k for k in a2.index if k in o2.index]
    PAIR = {k: (float(o2.loc[sub, c].mean()), float(a2.loc[sub, c].mean()),
                int((a2.loc[sub, c] == 0).sum()))
            for k, c in COLS.items()}

# ================================================================================ geometry
# The figure is authored at the 5.5 in text width and placed at \linewidth, so the
# scale is exactly 1.0 and 7 / 8 / 10 pt are the printed sizes.  Panel a's 25 rows run
# in two columns -- band 1 on the left, bands 2 to 4 on the right.  Both columns carry
# the same 0-100 scale, the same three mean rules and the same three series, so a row
# in one column is read exactly like a row in the other.
W = A.TEXT_WIDTH_IN                     # 5.5 in -- placed at \linewidth, scale 1.0

LM, RM = 0.02, 0.02
NG = (1.040, 1.095)                     # study-name gutter, per column
RAILW = (0.510, 0.750)                  # tag rail, per column
CGAP = 0.060                            # gutter between the two columns
TAG_GAP = 0.055                         # clear air between the 100 mark and its tag

PLOT_IN = (W - LM - RM - NG[0] - NG[1] - RAILW[0] - RAILW[1] - CGAP) / 2.0
XMIN, XSPAN = -4.0, 104.0
UPI = XSPAN / PLOT_IN                   # score units per inch
AXW = (PLOT_IN + RAILW[0], PLOT_IN + RAILW[1])
AXL = (LM + NG[0], LM + NG[0] + AXW[0] + CGAP + NG[1])
XMAXC = (100.0 + RAILW[0] * UPI, 100.0 + RAILW[1] * UPI)
RAIL_X = 100.0 + TAG_GAP * UPI          # left edge of a column's tag rail
HEAD_X = (XMIN - NG[0] * UPI, XMIN - NG[1] * UPI)   # band heads open at the gutter

UNIT = 0.112                            # inches per row unit
BAND_GAP, ROW_GAP = 1.35, 1.0
COL_BANDS = [[BANDS[0]], [BANDS[1], BANDS[2], BANDS[3]]]


def _stack(bands):
    ys, keys, heads, seps = [], [], [], []
    cur = 0.0
    for frame, title, cnt in bands:
        cur -= BAND_GAP
        heads.append((cur - 0.30, title, cnt))
        seps.append(cur + 0.98)
        for k in frame["application"]:
            cur -= ROW_GAP
            ys.append(cur)
            keys.append(k)
    return ys, keys, heads, seps, cur


STACK = [_stack(b) for b in COL_BANDS]
assert sum(len(s[1]) for s in STACK) == 25
YTOP = 0.02
YBOT = min(s[4] for s in STACK) - 0.55
A_H = (YTOP - YBOT) * UNIT

GAIN = 0.08               # reclaimed from the struck panel names
H = 3.40 - GAIN if DRAW_B else A_H + 0.20 + 0.40
A_TOP = H - 0.20          # only the panel letter and the legend sit above panel a
A_BOT = A_TOP - A_H
B_HEAD = A_BOT - 0.33
B_TOP = A_BOT - (0.41 - GAIN)
B_H = 0.50
B_BOT = B_TOP - B_H

NGB, RAILB = 0.66, 0.62                 # panel b runs the full width, on its own scale
PLOT_B = W - LM - RM - NGB - RAILB
UPI_B = XSPAN / PLOT_B
AXL_B, AXW_B = LM + NGB, PLOT_B + RAILB
XMAX_B = 100.0 + RAILB * UPI_B
RAIL_XB = 100.0 + 0.210 * UPI_B

fig = plt.figure(figsize=(W, H))
axas = [fig.add_axes([AXL[c] / W, A_BOT / H, AXW[c] / W, A_H / H]) for c in (0, 1)]
axb = fig.add_axes([AXL_B / W, B_BOT / H, AXW_B / W, B_H / H]) if DRAW_B else None

MK = {"arc": dict(marker="o", ms=3.5, mfc=C_ARC, mec="white", mew=0.45, ls="none"),
      "gpt": dict(marker="s", ms=4.2, mfc="none", mec=C_GPT, mew=0.8, ls="none"),
      "cla": dict(marker="D", ms=5.4, mfc="none", mec=C_CLA, mew=0.8, ls="none")}

# ================================================================================= PANEL a
row = a.set_index("application")

for c, axa in enumerate(axas):
    ys, keys, heads, seps, _end = STACK[c]

    for xg in (0, 20, 40, 60, 80, 100):
        axa.axvline(xg, color=A.RULE, lw=0.4, zorder=0.4)
    for mv, cc in ((M25["cla"], C_CLA), (M25["gpt"], C_GPT), (M25["arc"], C_ARC)):
        axa.axvline(mv, color=cc, lw=0.7, ls=(0, (2.4, 2.0)), alpha=0.65, zorder=0.6)

    for y, k in zip(ys, keys):
        r = row.loc[k]
        v = {"arc": float(r["ours"]), "gpt": float(r["gpt-5.6-sol"]),
             "cla": float(r["claude-fable-5"])}
        lo, hi = min(v.values()), max(v.values())
        bm = max(v["gpt"], v["cla"])
        axa.plot([XMIN + 1.2, lo], [y, y], color=A.RULE, lw=0.4, ls=(0, (1, 1.8)),
                 zorder=1)
        if hi > lo:
            axa.plot([lo, hi], [y, y], color=A.FAINT, lw=0.7, solid_capstyle="butt",
                     zorder=2)
        if abs(v["arc"] - bm) > 1e-9:                   # the lead segment
            seg = C_ARC if v["arc"] > bm else A.MUTED
            ls = (0, (2.4, 1.5)) if k in DECISION else "-"
            axa.plot([bm, v["arc"]], [y, y], color=seg, lw=1.8, ls=ls,
                     solid_capstyle="butt", dash_capstyle="butt", zorder=3)

    for tag in ("cla", "gpt", "arc"):
        xs = [float(row.loc[k][COLS[tag]]) for k in keys]
        axa.plot(xs, ys, zorder=4 + list(MK).index(tag), **MK[tag])

    for y, k in zip(ys, keys):
        if k in TAG:
            r = row.loc[k]
            hi = max(float(r["ours"]), float(r["gpt-5.6-sol"]),
                     float(r["claude-fable-5"]))
            axa.plot([hi + 1.0, RAIL_X - 1.0], [y, y], color=A.RULE, lw=0.4,
                     ls=(0, (1, 1.8)), zorder=1, clip_on=False)
            axa.text(RAIL_X, y, TAG[k], fontsize=FS_TAG, color=A.MUTED, va="center",
                     ha="left", zorder=8, clip_on=False)

    for i, ((hy, title, cnt), sy) in enumerate(zip(heads, seps)):
        if i:                               # no rule above a column's first band
            axa.plot([HEAD_X[c], XMAXC[c]], [sy, sy], color=A.RULE, lw=0.5, zorder=1.5,
                     solid_capstyle="butt", clip_on=False)
        axa.text(HEAD_X[c], hy, title, fontsize=FS_BAND, color=A.INK,
                 va="baseline", ha="left", zorder=8, clip_on=False)
        axa.text(XMAXC[c], hy, "%d studies" % cnt if cnt > 1 else "1 study",
                 fontsize=FS_TAG, color=A.MUTED, va="baseline", ha="right", zorder=8,
                 clip_on=False)

    axa.set_xlim(XMIN, XMAXC[c])
    axa.set_ylim(YBOT, YTOP)
    axa.set_yticks(ys)
    axa.set_yticklabels([LABEL[k] for k in keys], fontsize=FS_ROW, color=A.INK)
    axa.tick_params(axis="y", length=0, pad=2, labelcolor=A.INK)
    axa.set_xticks([0, 50, 100])
    axa.tick_params(axis="x", labelsize=FS_TICK, pad=1.5, length=2.0)
    A.hairline(axa, left=True, bottom=True)
    axa.spines["left"].set_color(A.RULE)
    axa.spines["left"].set_bounds(_end - 0.20, YTOP - 0.02)
    axa.spines["bottom"].set_bounds(0, 100)

# ================================================================================= PANEL b
if DRAW_B:
    ORDER_B = ["arc", "cla", "gpt"]
    NAME_B = {"arc": "ARC, verified", "gpt": "gpt-5.6-sol", "cla": "claude-fable-5"}
    COL_B = {"arc": C_ARC, "gpt": C_GPT, "cla": C_CLA}
    yb = [2.0, 1.0, 0.0]

    for xg in (20, 40, 60, 80, 100):
        axb.axvline(xg, color=A.RULE, lw=0.4, zorder=0.4)

    for y, k in zip(yb, ORDER_B):
        o_, n_, z_ = PAIR[k]
        axb.annotate("", xy=(n_, y), xytext=(o_, y),
                     arrowprops=dict(arrowstyle="-|>", color=COL_B[k], lw=1.2,
                                     shrinkA=3.2, shrinkB=0.0,
                                     mutation_scale=5.5), zorder=3)
        axb.plot([o_], [y], zorder=4, **MK[k])
        axb.text(o_ + 1.8, y, "%.1f" % o_, fontsize=FS_VAL, color=A.INK,
                 va="center", ha="left")
        axb.text(n_ - 1.6, y, "%.1f" % n_, fontsize=FS_VAL, color=A.INK,
                 va="center", ha="right")
        axb.text(RAIL_XB, y, "−%.1f pts" % (o_ - n_), fontsize=FS_TAG,
                 color=A.MUTED, va="center", ha="left", clip_on=False)

    axb.set_xlim(XMIN, XMAX_B)
    axb.set_ylim(-0.70, 2.70)
    axb.set_yticks(yb)
    axb.set_yticklabels([NAME_B[k] for k in ORDER_B], fontsize=FS_ROW, color=A.INK)
    axb.tick_params(axis="y", length=0, pad=2, labelcolor=A.INK)
    axb.set_xticks([0, 20, 40, 60, 80, 100])
    axb.tick_params(axis="x", labelsize=FS_TICK, pad=1.5)
    A.hairline(axb, left=True, bottom=True)
    axb.spines["left"].set_color(A.RULE)
    axb.spines["left"].set_bounds(-0.55, 2.55)
    axb.spines["bottom"].set_bounds(0, 100)
    axb.set_xlabel("normalized co-design score", fontsize=FS_AXIS, color=A.INK)
    axb.xaxis.set_label_coords((PLOT_B / 2.0) / AXW_B, (0.155 - B_BOT) / B_H)
else:
    for _ax in axas:
        _ax.set_xlabel("normalized co-design score", fontsize=FS_AXIS, color=A.INK,
                       labelpad=2.0)

# ================================================================================== chrome
handles = [
    Line2D([], [], color=C_ARC, lw=0.7, ls=(0, (2.4, 2.0)), label="ARC, verified",
           **{k: v for k, v in MK["arc"].items() if k != "ls"}),
    Line2D([], [], color=C_GPT, lw=0.7, ls=(0, (2.4, 2.0)), label="gpt-5.6-sol",
           **{k: v for k, v in MK["gpt"].items() if k != "ls"}),
    Line2D([], [], color=C_CLA, lw=0.7, ls=(0, (2.4, 2.0)), label="claude-fable-5",
           **{k: v for k, v in MK["cla"].items() if k != "ls"}),
    Line2D([], [], color=A.MUTED, lw=0.7, ls=(0, (2.4, 2.0)), label="mean"),
]
fig.legend(handles=handles, loc="lower left",
           bbox_to_anchor=(1.19 / W, (A_TOP + 0.055) / H), ncol=4, frameon=False,
           fontsize=FS_LEG, handlelength=1.5, handletextpad=0.35, columnspacing=0.75,
           borderpad=0.0, labelcolor=A.INK)

A.panel_letter(fig, "a", x=0.045 / W, y=(A_TOP + 0.055) / H)
if DRAW_B:
    A.panel_letter(fig, "b", x=0.045 / W, y=(B_HEAD + 0.01) / H)

fig.savefig(OUT + ".pdf", format="pdf")
fig.savefig(OUT + ".png", format="png", dpi=300)

hits = A.lint_report(fig, "fig4_results")
assert not hits, hits
small = A.check_reduction(fig)
assert not small, small

print("canvas %.2f x %.2f in   panel a %.3f in over %d + %d rows"
      % (W, H, A_H, len(STACK[0][1]), len(STACK[1][1])))
print("plot width per column %.3f in   row pitch %.2f pt" % (PLOT_IN, UNIT * 72.0))
print("means (25):", M25)
print("bands:", [(t, c) for _, t, c in BANDS])
if DRAW_B:
    print("panel b pairs (objective-only -> as-answered on the same subset, n zeroed):",
          PAIR)
print("wrote fig4_results.pdf and fig4_results.png")
