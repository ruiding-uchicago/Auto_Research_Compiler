#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Figure 3 -- OmniPhysVerifier decides by executable contract.  Four panels:

  (a) A true-proportion composition strip over every local sweep record, then the
      ordered `decide_verdict` rule with its five exits on a shared logarithmic
      count axis.
  (b) The out_of_scope records by study, then the named checks carried by the
      refused records, ten named individually and the rest folded into one row,
      coloured by the verdict each check produced.
  (c) The coverage web.  Left arc: the registered engines, one equal cell each,
      grouped into presentation physics domains.  Right arc: the registered
      studies, one equal tile each, grouped into application families.  One
      thread per engine-study pair, bundled through the domain hub and the family
      hub, its width set by the coverage records that pair accounts for.
  (d) One number line: the refused 4:1 candidate with its own measured interval
      and the certified 2:1 design against the declared 1.6 vol % ceiling.

Every number is read through radialdata.py: panels (a) and (b) from
../sweeps/records.jsonl.gz, panels (c) and (d) from data/fig3_inputs.json.

The coverage threads are drawn on a four-step graduated width keyed by record
count (1, 2-9, 10-99, and the largest pair), because the counts span 1 to several
hundred and a proportional stroke would vanish at one end and blot at the other.

Authored at the full 5.5 in text width.  Writes fig3_verifier.pdf and
fig3_verifier.png to --out (default: $ARC_FIGURE_DIR, else the working directory).

    python fig3_verifier.py --out /path/to/output
"""

import os
import sys
import argparse

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

_ap = argparse.ArgumentParser(description="Render Figure 3.")
_ap.add_argument("--out", default=os.environ.get("ARC_FIGURE_DIR", os.getcwd()),
                 help="output directory for fig3_verifier.pdf and .png")
ARGS = _ap.parse_args()

import numpy as np
import matplotlib

matplotlib.use("Agg")

import arcstyle as A                                   # noqa: E402
import arcsheet as S                                   # noqa: E402  (calls A.use)
import radialdata as D                                 # noqa: E402
import radialgeom as G                                 # noqa: E402

import matplotlib.pyplot as plt                        # noqa: E402
from matplotlib.lines import Line2D                    # noqa: E402

INK, MUTED, FAINT, RULE = A.INK, A.MUTED, A.FAINT, A.RULE
ST = S.ST                                # the five-value verdict palette
FS_LABEL, FS_SMALL = A.PT_LABEL, A.PT_MIN

W = A.TEXT_WIDTH_IN                      # 5.5 in
LM, RM = S.LM, S.RM                      # 0.09 / 5.41
TX0, TX1 = S.TX0, S.TX1                  # the shared log count track
lx = S.lx

# ---------------------------------------------------------------------------
# arcsheet's block pitches, tightened so the ring has room.
# Every one of them is a LAYOUT constant; none of them is a datum.
# ---------------------------------------------------------------------------
S.CENSUS_ROW = {"out_of_scope": 0.135, "budget_exceeded": 0.135,
                "inconclusive": 0.280, "contradicted": 0.135,
                "supported": 0.135}
S.CENSUS_AXIS = 0.145
S.CHECK_PITCH = 0.105
S.CHECK_AXIS = 0.145

# ---------------------------------------------------------------------------
# vertical layout -- blocks top-down, so the page height is derived
# ---------------------------------------------------------------------------
B = [
    ("top",      0.020),
    ("a_row1",   0.130),   # letter a | the true-proportion strip
    ("a_row2",   0.112),   # the strip's two labels | "rules applied 1 -> 7"
    ("a_rows",   sum(S.CENSUS_ROW.values())),
    ("a_axis",   S.CENSUS_AXIS),
    ("gap1",     0.028),
    ("b_row1",   0.108),   # letter b | the two small studies
    ("b_strip",  0.130),   # 834 out_of_scope by study
    ("b_rows",   11 * S.CHECK_PITCH),
    ("b_axis",   S.CHECK_AXIS),   # ticks + the three-value check key
    ("gap2",     0.028),
    ("ring",     None),    # filled below
    ("gap3",     0.026),
    ("d_body",   0.550),
    ("bottom",   0.022),
]
H_TARGET = 4.85                       # the page budget for figure 3, in inches
_fixed = sum(h for n, h in B if h is not None)
RING = round(H_TARGET - _fixed, 4)
B = [(n, RING if h is None else h) for n, h in B]
H = sum(h for _, h in B)
assert abs(H - H_TARGET) < 1e-9

Y = {}
_cur = H
for _n, _h in B:
    Y[_n] = _cur
    _cur -= _h
    Y[_n + "_bot"] = _cur

sh = S.Sheet(H)
ax = sh.ax


def letter_at(x, y_centre, ch):
    """The panel letter, centred on a row rather than given a row of its own."""
    return sh.letter(x, y_centre - 0.056, ch)


# ===========================================================================
# PANEL a -- the verdict census
# ===========================================================================
a1c = (Y["a_row1"] + Y["a_row1_bot"]) / 2.0
letter_at(LM, a1c, "a")

SX0, SX1 = 0.28, RM              # the strip, inset so the letter shares its row
SW = SX1 - SX0
sy1, sy0 = a1c + 0.050, a1c - 0.050

SEGS = [
    ("supported",      D.VERDICTS["supported"],    ST["supported"]),
    ("out_of_scope",   D.VERDICTS["out_of_scope"], ST["out_of_scope"]),
    ("inconclusive",   D.VERDICTS["inconclusive"], ST["inconclusive"]),
    ("contradicted",   D.VERDICTS["contradicted"], ST["contradicted"]),
    ("screened",       D.PRESCREEN,                FAINT),
    ("not_dispatched", D.NOT_DISPATCHED,           FAINT),
]
cx = SX0
edges = {}
for _name, _n, _col in SEGS:
    w = SW * _n / D.TOTAL
    sh.rect(cx, sy0, w, sy1 - sy0, _col, z=3)
    edges[_name] = (cx, cx + w)
    cx += w
sh.rect(SX0, sy0, SW, sy1 - sy0, "none", ec=INK, lw=0.5, z=5)
# the hairline that splits off the records which never reached decide_verdict
sh.vline(sy0, sy1, edges["screened"][0], color="#ffffff", lw=0.5, z=6)
sh.txt(SX0 + 0.055, a1c, "supported %s" % format(D.VERDICTS["supported"], ","),
       color="#ffffff", z=7, tag="a-supported")

a2y = Y["a_rows"] + 0.060
UNREACHED_LABEL = "screened %s  ·  not_dispatched %s" % (
    format(D.PRESCREEN, ","), format(D.NOT_DISPATCHED, ","))
sh.txt(RM, a2y, UNREACHED_LABEL, size=FS_SMALL, ha="right", tag="a-unreached")

# the five exits, on the shared log count axis (arcsheet block, verbatim)
S._census_rows(sh, Y["a_rows"])

# ===========================================================================
# PANEL b -- where the refusals come from
# ===========================================================================
b1c = (Y["b_row1"] + Y["b_row1_bot"]) / 2.0
letter_at(LM, b1c, "b")
SMALL_OOS_LABEL = "  ·  ".join("%s %d" % kv for kv in D.OOS_BY_STUDY[2:])
sh.txt(RM, b1c, SMALL_OOS_LABEL, size=FS_SMALL, ha="right", tag="b-oos-small")

by1, by0 = Y["b_strip"], Y["b_strip_bot"]
cx = LM
oos_edges = []
for i, (_study, _n) in enumerate(D.OOS_BY_STUDY):
    w = (RM - LM) * _n / D.VERDICTS["out_of_scope"]
    sh.rect(cx, by0, w, by1 - by0, ST["out_of_scope"], z=3)
    if i:
        sh.vline(by0, by1, cx, color="#ffffff", lw=0.5, z=4)
    oos_edges.append((cx, cx + w))
    cx += w
sh.rect(LM, by0, RM - LM, by1 - by0, "none", ec=INK, lw=0.5, z=5)
for i, (_study, _n) in enumerate(D.OOS_BY_STUDY[:2]):
    x0, x1 = oos_edges[i]
    sh.txt((x0 + x1) / 2.0, (by0 + by1) / 2.0, "%s %d" % (_study, _n),
           size=FS_SMALL, color="#ffffff", ha="center", z=7,
           tag="b-oos-" + _study)
# the segments too narrow to carry their own name, tied to the line above
_tiny = (oos_edges[2][0] + oos_edges[-1][1]) / 2.0
sh.vline(by1, b1c - 0.050, _tiny, color=FAINT, lw=0.5, z=2)

# the named checks (arcsheet block, verbatim), then the three-value key
_y, _rows = S.check_rows(sh, Y["b_rows"], n_rows=11)
S.check_key(sh, Y["b_axis"] - 0.095, side="left", x0=LM)

# ===========================================================================
# PANEL c -- the coverage ring
# ===========================================================================
BAND_TOP, BAND_BOT = Y["ring"], Y["ring_bot"]
CX = 2.75
CY = (BAND_TOP + BAND_BOT) / 2.0
# The two arcs stop 10 deg short of the top and of the bottom, so the widest
# circle the band can hold is the one whose 80 deg point sits on the band edge.
ARC_END = 80.0
R = (RING - 0.010) / (2.0 * np.sin(np.radians(ARC_END)))
R_CELL = 0.100
R_IN = R - R_CELL

headc = BAND_TOP - 0.062
letter_at(LM, headc, "c")
sh.txt(LM + 0.19, headc, "%d engines  ·  %d physics domains" % (D.N_ENGINE, D.N_DOMAIN), size=FS_SMALL,
       tag="c-head-left")
sh.txt(RM, headc, "%d studies  ·  %d application families" % (D.N_STUDY, D.N_FAMILY), size=FS_SMALL,
       ha="right", tag="c-head-right")

# ---- the two arcs, broken by a 20 deg gap top and bottom ------------------
A_TOP, A_BOT = 180.0 - ARC_END, 180.0 + ARC_END              # left arc: engines, by domain
S_TOP, S_BOT = ARC_END, -ARC_END               # right arc: studies, by family
DOM_GAP, FAM_GAP, STU_GAP = 2.2, 3.6, 0.9

_span = (A_BOT - A_TOP) - DOM_GAP * (D.N_DOMAIN - 1)
per_engine = _span / D.N_ENGINE
eng_cell, dom_span = {}, {}
a = A_TOP
for dname, ids in D.DOMAINS:
    a0 = a
    for eid in ids:
        eng_cell[eid] = (a, a + per_engine)
        a += per_engine
    dom_span[dname] = (a0, a)
    a += DOM_GAP

_span = ((S_TOP - S_BOT) - FAM_GAP * (D.N_FAMILY - 1)
         - STU_GAP * (D.N_STUDY - D.N_FAMILY))
per_study = _span / D.N_STUDY
stu_cell, fam_span = {}, {}
a = S_TOP
for fname, ids in D.FAMILIES:
    a0 = a
    for j, sid in enumerate(ids):
        if j:
            a -= STU_GAP
        stu_cell[sid] = (a - per_study, a)
        a -= per_study
    fam_span[fname] = (a, a0)
    a -= FAM_GAP

dom_mid = {d: sum(dom_span[d]) / 2.0 for d, _ in D.DOMAINS}
fam_mid = {f: sum(fam_span[f]) / 2.0 for f, _ in D.FAMILIES}
eng_mid = {e: sum(eng_cell[e]) / 2.0 for e in D.ENGINE_ORDER}
stu_mid = {s: sum(stu_cell[s]) / 2.0 for s in D.STUDY_ORDER}

# ---- one thread per engine-study pair, WIDTH = its coverage records ------
# Four graduated steps; the key below carries the bands and one sample each.
WEIGHT_STEPS = [(1, 1, 0.30), (2, 9, 0.65), (10, 99, 1.20), (100, 10 ** 9, 2.40)]


def step_of(n):
    for lo, hi, lw in WEIGHT_STEPS:
        if lo <= n <= hi:
            return lw
    raise ValueError(n)


HUB_R = 0.26 * R_IN
INSET = 0.16                             # of a cell, kept clear at each end


def anchors(cell, k):
    a0, a1 = cell
    w = a1 - a0
    lo, hi = a0 + w * INSET, a1 - w * INSET
    if k == 1:
        return [(lo + hi) / 2.0]
    return [lo + (hi - lo) * i / (k - 1) for i in range(k)]


eng_targets = {e: [] for e in D.ENGINE_ORDER}
stu_sources = {s: [] for s in D.STUDY_ORDER}
for (e, s) in D.PAIR:
    eng_targets[e].append(s)
    stu_sources[s].append(e)

eng_anchor, stu_anchor = {}, {}
for e, ss in eng_targets.items():
    ss.sort(key=lambda s: -stu_mid[s])
    for s, ang in zip(ss, anchors(eng_cell[e], len(ss))):
        eng_anchor[(e, s)] = ang
for s, es in stu_sources.items():
    es.sort(key=lambda e: -eng_mid[e])
    for e, ang in zip(es, anchors(stu_cell[s], len(es))):
        stu_anchor[(e, s)] = ang

for (e, s) in sorted(D.PAIR, key=lambda p: D.PAIR[p]):     # light first
    G.bundle(ax, CX, CY, R_IN, eng_anchor[(e, s)], stu_anchor[(e, s)],
             dom_mid[D.DOMAIN_OF[e]], fam_mid[D.FAMILY_OF[s]], HUB_R,
             color=MUTED, lw=step_of(D.PAIR[(e, s)]), alpha=0.70, z=2)

# ---- left arc: CONTINUOUS domain bars, one division per engine -----------
for dname, ids in D.DOMAINS:
    a0, a1 = dom_span[dname]
    G.sector(ax, CX, CY, R_IN, R, a0, a1, facecolor="#DEDEDE", edgecolor=INK,
             lw=0.5, z=4)
    for eid in ids[:-1]:
        G.tick(ax, CX, CY, R_IN + 0.005, R - 0.005, eng_cell[eid][1],
               color="#FFFFFF", lw=0.5, z=5)

# ---- right arc: SEPARATE study tiles, clustered by family ----------------
for fname, ids in D.FAMILIES:
    for sid in ids:
        b0, b1 = stu_cell[sid]
        G.sector(ax, CX, CY, R_IN, R, b0, b1,
                 facecolor="#DEDEDE" if D.RECORDS_PER_STUDY[sid] else "#FFFFFF",
                 edgecolor=INK, lw=0.5, z=4)

# ---- the label gutters ----------------------------------------------------
FAM_LABEL = {"Fuel cells, electrolysers and membranes":
             "Fuel cells, electrolysers\nand membranes"}

LX_END = CX - R - 0.13
LX_ELBOW = CX - R - 0.080
RX_START = CX + R + 0.13
RX_ELBOW = CX + R + 0.080
GUT_LO, GUT_HI = BAND_BOT + 0.185, BAND_TOP - 0.155

def fit(targets, gap):
    """Hold every target inside the window its own rank can occupy before the
    run is spread.  radialgeom.spread pushes a run down and then lifts it back
    only once; feeding it targets that are already feasible keeps the last
    label of a gutter from being pushed out of the band."""
    n = len(targets)
    ys = [min(max(y, GUT_LO + (n - 1 - i) * gap), GUT_HI - i * gap)
          for i, y in enumerate(targets)]
    return G.spread(ys, gap, GUT_LO, GUT_HI)


dom_y = fit([CY + G.pt(0, 0, R, dom_mid[d])[1] for d, _ in D.DOMAINS], 0.120)
for (dname, _), yl in zip(D.DOMAINS, dom_y):
    G.leader(ax, CX, CY, R, dom_mid[dname], LX_ELBOW, LX_END + 0.03, yl,
             color=FAINT, lw=0.4)
    sh.txt(LX_END, yl, dname, size=FS_SMALL, ha="right", tag="dom " + dname[:16])

FAM_LO = BAND_BOT + 0.120     # the thread-width key sits in the LEFT gutter
                              # only, so the right gutter may run lower


def fit_var(targets, gaps, lo=FAM_LO, hi=GUT_HI):
    """fit() with a separate minimum gap between each adjacent pair, so a
    two-line label claims the extra height its second line needs.  Same
    two-pass push-down / lift-back as radialgeom.spread, order preserved."""
    ys = list(map(float, targets))
    n = len(ys)
    need = sum(gaps)
    if hi - lo < need - 1e-9:
        raise ValueError("gutter too short: need %.3f in, have %.3f"
                         % (need, hi - lo))
    ys[0] = min(ys[0], hi)
    for i in range(1, n):
        ys[i] = min(ys[i], ys[i - 1] - gaps[i - 1])
    shift = lo - ys[-1]
    if shift > 0:
        ys[-1] += shift
        for i in range(n - 2, -1, -1):
            ys[i] = max(ys[i], ys[i + 1] + gaps[i])
    return ys


_fam_lines = [FAM_LABEL.get(f, f).count("\n") + 1 for f, _ in D.FAMILIES]
_half = [0.060 * (1.0 if k == 1 else 1.0 + 1.28 * (k - 1)) for k in _fam_lines]
fam_y = fit_var([CY + G.pt(0, 0, R, fam_mid[f])[1] for f, _ in D.FAMILIES],
                [_half[i] + _half[i + 1] for i in range(len(_half) - 1)])
for (fname, _), yl in zip(D.FAMILIES, fam_y):
    G.leader(ax, CX, CY, R, fam_mid[fname], RX_ELBOW, RX_START - 0.03, yl,
             color=FAINT, lw=0.4)
    sh.txt(RX_START, yl, FAM_LABEL.get(fname, fname), size=FS_SMALL,
           linespacing=1.28, tag="fam " + fname[:16])

# ---- the thread-width key, in the gutter slot below the last label --------
KEY_Y = BAND_BOT + 0.040
kx = LM
kt = sh.txt(kx, KEY_Y, "records", size=FS_SMALL, color=MUTED, tag="c-key-name")
kx += sh.width_of(kt) + 0.075
for _lo, _hi, _lw in WEIGHT_STEPS:
    ax.add_line(Line2D([kx, kx + 0.115], [KEY_Y, KEY_Y], color=MUTED,
                       linewidth=_lw, alpha=0.70, zorder=4,
                       solid_capstyle="butt"))
    if _lo == _hi:
        lab = "%d" % _lo
    elif _hi > 10 ** 6:
        lab = "%d" % max(D.PAIR.values())
    else:
        lab = "%d–%d" % (_lo, _hi)
    t = sh.txt(kx + 0.143, KEY_Y, lab, size=FS_SMALL, color=MUTED,
               tag="c-key-%d" % _lo)
    kx += 0.143 + sh.width_of(t) + 0.080

# ===========================================================================
# PANEL d -- the interval-discipline case
# ===========================================================================
dt = Y["d_body"]
PX0, PX1 = 1.90, RM - 0.10
V0, V1 = 0.94, 1.69
_sc = (PX1 - PX0) / (V1 - V0)


def vx(v):
    return PX0 + (v - V0) * _sc


axis_y = dt - 0.410
sh.hline(PX0, PX1, axis_y, color=INK, lw=0.5, z=4)
for tv in (1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6):
    major = tv in (1.0, 1.2, 1.4, 1.6)
    sh.vline(axis_y - (0.030 if major else 0.018), axis_y, vx(tv), color=INK,
             lw=0.5, z=4)
    if major:
        sh.txt(vx(tv), axis_y - 0.090, "%.1f" % tv, size=FS_SMALL, color=MUTED,
               ha="center", tag="d-t%.1f" % tv)
sh.txt(PX0 - 0.07, axis_y - 0.090, "anode H$_2$, vol %", size=FS_SMALL,
       color=MUTED, ha="right", tag="d-axlab")

letter_at(LM, dt - 0.055, "d")
sh.vline(axis_y, dt - 0.090, vx(D.H2_CEILING), color=INK, lw=0.7, z=5,
         ls=(0, (2.2, 1.6)))
sh.txt(vx(D.H2_CEILING) - 0.05, dt - 0.055, "%s vol %%" % D.H2_CEILING, ha="right",
       tag="d-ceiling")

yA = dt - 0.180
half = D.H2_HALFWIDTH_PCT / 100.0 * D.H2_CEILING
lo, hi = vx(D.H2_4TO1 - half), vx(D.H2_4TO1 + half)
sh.hline(lo, hi, yA, color=ST["contradicted"], lw=0.8, z=5)
for e in (lo, hi):
    sh.vline(yA - 0.035, yA + 0.035, e, color=ST["contradicted"], lw=0.8, z=5)
sh.dot(vx(D.H2_4TO1), yA, ST["contradicted"], size=4.4, filled=False)
sh.txt(LM + 0.19, yA, "4 : 1 turndown", tag="d-4to1")
sh.txt(LM + 0.97, yA, "refused", tag="d-refused")
sh.txt(LM + 1.45, yA, "central %s" % D.H2_4TO1, size=FS_SMALL, color=MUTED, tag="d-4v")

yB = dt - 0.310
sh.dot(vx(D.H2_2TO1), yB, ST["supported"], size=4.4, filled=True)
sh.txt(LM + 0.19, yB, "2 : 1 turndown", tag="d-2to1")
sh.txt(LM + 0.97, yB, "certified", tag="d-cert")
sh.txt(LM + 1.45, yB, "%s vol %%" % D.H2_2TO1, size=FS_SMALL, color=MUTED, tag="d-2v")

# ===========================================================================
# Quality checks: the austerity lint, the reduction check, the layout audit
# ===========================================================================
# `allow` carries only verbatim identifiers, the rule's own clauses as category
# names, the labels whose unit genuinely contains `%`, and the one application
# family whose own name in the study writeup runs to five words.
ALLOW = ([name for name, _ in D.CHECK_ROWS] + [D.CHECK_TAIL[0]]
         + S.CENSUS_ALLOW + S.INTERVAL_ALLOW
         + [SMALL_OOS_LABEL, UNREACHED_LABEL,
            "Fuel cells, electrolysers and membranes",
            "Fuel cells, electrolysers\nand membranes"])

hits = A.lint_report(sh.fig, "fig3_verifier", allow=ALLOW)
assert not hits, "austerity lint is not clean"
small = A.check_reduction(sh.fig)
assert not small, "type under the 7 pt floor: %r" % (small,)

sh.fig.canvas.draw()
dpi = sh.fig.dpi
rend = sh.fig.canvas.get_renderer()
rects = []
for t, tag in sh.TEXTS:
    bb = t.get_window_extent(renderer=rend)
    rects.append((tag, bb.x0 / dpi, bb.x1 / dpi, bb.y0 / dpi, bb.y1 / dpi))

over = [(tag, round(x0, 3), round(x1, 3), round(y0, 3), round(y1, 3))
        for tag, x0, x1, y0, y1 in rects
        if x0 < 0.02 or x1 > W - 0.02 or y0 < 0.01 or y1 > H - 0.01]

PAD = 0.012
coll = []
for i in range(len(rects)):
    ti, ax0, ax1, ay0, ay1 = rects[i]
    ay0, ay1 = ay0 + PAD, ay1 - PAD
    for j in range(i + 1, len(rects)):
        tj, bx0, bx1, by0, by1 = rects[j]
        by0, by1 = by0 + PAD, by1 - PAD
        if ax0 < bx1 - 0.004 and bx0 < ax1 - 0.004 and ay0 < by1 and by0 < ay1:
            coll.append((ti, tj))

print("figure %.3f x %.3f in   ring band %.3f in, ring %.3f in across"
      % (W, H, RING, 2 * R))
if over:
    print("OFF-PAGE:")
    for b in over:
        print("   ", b)
if coll:
    print("TEXT COLLISIONS:")
    for c in coll:
        print("   ", c)
if not over and not coll:
    print("layout audit: %d text runs, none off-page, none overlapping"
          % len(rects))

os.makedirs(ARGS.out, exist_ok=True)
pdf_path = os.path.join(ARGS.out, "fig3_verifier.pdf")
png_path = os.path.join(ARGS.out, "fig3_verifier.png")
sh.fig.savefig(pdf_path, format="pdf")
sh.fig.savefig(png_path, format="png", dpi=300)
plt.close(sh.fig)
print("wrote fig3_verifier.pdf and fig3_verifier.png")

_bands = {}
for _n in D.PAIR.values():
    _bands[step_of(_n)] = _bands.get(step_of(_n), 0) + 1
print("panel c: %d engines / %d domains, %d studies / %d families, "
      "%d threads carrying %d records, width bands %s"
      % (D.N_ENGINE, D.N_DOMAIN, D.N_STUDY, D.N_FAMILY, D.N_PAIR, D.N_RECORD,
         sorted(_bands.items())))
print("unfilled study cells: %s" % ", ".join(D.NO_COVERAGE))
