#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
arcsheet.py -- the inch-scaled drawing sheet Figure 3 is laid out on, and the two
rectangular blocks it reuses.

  _census_rows(...)  the ordered decide_verdict rule and its five exits on a shared
                     logarithmic count axis
  check_rows(...)    the named checks carried by the refused records, ranked on the
                     same axis
  check_key(...)      the three-value key shared by both blocks

Nothing here invents a value; every number arrives from radialdata.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import arcstyle as A                                          # noqa: E402

A.use(constrained=False)

import matplotlib.pyplot as plt                               # noqa: E402
from matplotlib.lines import Line2D                           # noqa: E402
from matplotlib.patches import Rectangle, FancyArrowPatch     # noqa: E402

import radialdata as D                                        # noqa: E402

INK, MUTED, FAINT, RULE = A.INK, A.MUTED, A.FAINT, A.RULE

#: the five-value verdict palette
ST = {
    "supported":       A.VERIFIED,
    "out_of_scope":    A.BLUE,
    "inconclusive":    A.MUTED,
    "contradicted":    A.VERMILLION,
    "budget_exceeded": A.PURPLE,
}

FS_LETTER = A.PT_LETTER
FS_LABEL = A.PT_LABEL
FS_SMALL = A.PT_MIN

W = A.TEXT_WIDTH_IN            # 5.5 in, authored at the width it is placed at
LM = 0.09
RM = W - 0.09

#: the one shared logarithmic count axis, so a dot in the check block is
#: directly comparable with a dot in the census block
TX0, TX1 = 3.30, 4.92
VMIN, VMAX = 1.0, 20000.0
_LM0, _LM1 = np.log10(VMIN), np.log10(VMAX)


def lx(v):
    v = max(float(v), VMIN)
    return TX0 + (np.log10(v) - _LM0) / (_LM1 - _LM0) * (TX1 - TX0)


class Sheet:
    """A 1:1 inch canvas over the whole figure, with the audit hooks."""

    def __init__(self, height):
        self.W, self.H = W, float(height)
        self.fig = plt.figure(figsize=(self.W, self.H))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, self.W)
        self.ax.set_ylim(0, self.H)
        self.ax.axis("off")
        self.TEXTS = []

    # -- primitives ---------------------------------------------------------
    def txt(self, x, y, s, size=FS_LABEL, color=INK, weight="normal",
            ha="left", va="center", z=6, tag="", check=True, **kw):
        t = self.ax.text(x, y, s, fontsize=size, color=color,
                         fontweight=weight, ha=ha, va=va, zorder=z, **kw)
        if check:
            self.TEXTS.append((t, tag or s[:36]))
        return t

    def hline(self, x0, x1, y, color=RULE, lw=0.5, z=2, ls="solid"):
        self.ax.add_line(Line2D([x0, x1], [y, y], color=color, linewidth=lw,
                                zorder=z, linestyle=ls, solid_capstyle="butt"))

    def vline(self, y0, y1, x, color=RULE, lw=0.5, z=2, ls="solid"):
        self.ax.add_line(Line2D([x, x], [y0, y1], color=color, linewidth=lw,
                                zorder=z, linestyle=ls, solid_capstyle="butt"))

    def rect(self, x, y, w, h, fc, ec="none", lw=0.0, z=3):
        self.ax.add_patch(Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec,
                                    linewidth=lw, zorder=z))

    def dot(self, x, y, color, size=4.8, z=8, filled=True):
        self.ax.plot([x], [y], marker="o", markersize=size,
                     markerfacecolor=color if filled else "#ffffff",
                     markeredgecolor=color, markeredgewidth=0.8, zorder=z,
                     linestyle="none")

    def letter(self, x, y_baseline, ch):
        """The panel letter, and NOTHING beside it."""
        t = A.panel_letter(self.ax, ch, None, x=x / self.W,
                           y=y_baseline / self.H)
        self.TEXTS.append((t, "letter " + ch))
        return t

    def width_of(self, t):
        self.fig.canvas.draw()
        r = self.fig.canvas.get_renderer()
        return t.get_window_extent(renderer=r).width / self.fig.dpi

    # -- the shared count axis ---------------------------------------------
    def count_axis(self, y_axis, label="records"):
        self.hline(TX0, TX1, y_axis, color=INK, lw=0.5, z=4)
        for d in (0, 1, 2, 3, 4):
            v = 10 ** d
            x = lx(v)
            self.vline(y_axis - 0.030, y_axis, x, color=INK, lw=0.5, z=4)
            if d % 2:
                continue
            self.txt(x, y_axis - 0.095, format(v, ","), size=FS_SMALL,
                     color=MUTED, ha="center", tag="tick%d" % d)
        self.txt(TX0 - 0.09, y_axis - 0.095, label, size=FS_SMALL, color=MUTED,
                 ha="right", tag="axlabel")

    def gridlines(self, y_bot, y_top):
        for d in (1, 2, 3, 4):
            self.vline(y_bot, y_top, lx(10 ** d), color=RULE, lw=0.4, z=1)


# ===========================================================================
# BLOCK 1 -- the verdict census
# ===========================================================================
CENSUS_ROW = {"out_of_scope": 0.175, "budget_exceeded": 0.175,
              "inconclusive": 0.300, "contradicted": 0.175,
              "supported": 0.175}
CENSUS_AXIS = 0.155


def _census_rows(sh, rows_top):
    V = D.VERDICTS
    y_axis = rows_top - sum(CENSUS_ROW.values())
    sh.gridlines(y_axis, rows_top)

    VX = LM + 0.10
    CX = 1.70
    cur = rows_top
    centres = {}
    for verdict, conds in D.EXITS:
        h = CENSUS_ROW[verdict]
        yc = cur - h / 2.0
        centres[verdict] = yc
        n = V[verdict]
        sh.txt(VX, yc, verdict, tag="a-v-" + verdict)
        k = len(conds)
        for i, (num, cond) in enumerate(conds):
            ly = yc + (k - 1 - 2 * i) * 0.098 / 2.0 * (1 if k > 1 else 0)
            sh.txt(CX, ly, num, size=FS_SMALL, color=MUTED, ha="right",
                   tag="a-n%s%s" % (verdict, num))
            sh.txt(CX + 0.07, ly, cond, tag="a-c%s%d" % (verdict, i))
        sh.hline(TX0, TX1, yc, color=RULE, lw=1.6, z=2)
        if n > 0:
            sh.hline(TX0, lx(n), yc, color=ST[verdict], lw=1.6, z=5)
            sh.dot(lx(n), yc, ST[verdict])
        else:
            sh.dot(TX0, yc, ST[verdict], size=4.6, filled=False)
        sh.txt(RM, yc, format(n, ","), ha="right", tag="a-cnt-" + verdict)
        cur -= h

    ty = centres["inconclusive"]
    sh.vline(ty - 0.098, ty + 0.098, CX - 0.10, color=MUTED, lw=0.5, z=5)
    sh.hline(CX - 0.10, CX - 0.05, ty, color=MUTED, lw=0.5, z=5)

    arr_x = LM + 0.005
    sh.ax.add_patch(FancyArrowPatch(
        (arr_x, rows_top - 0.055), (arr_x, centres["supported"] - 0.02),
        arrowstyle="-|>", mutation_scale=4.5, linewidth=0.6, color=MUTED,
        shrinkA=0, shrinkB=0, zorder=5))
    sh.txt(CX + 0.07, rows_top + 0.036, "rules applied 1 → 7", size=FS_SMALL,
           color=MUTED, tag="a-order")

    sh.count_axis(y_axis)
    return y_axis - CENSUS_AXIS


CENSUS_ALLOW = ["envelope check failed", "clock exhausted", "no usable result",
                "numerical check failed", "no check passed at all",
                "physical check failed", "otherwise"]


# ===========================================================================
# BLOCK 2 -- the named checks
# ===========================================================================
CHECK_PITCH = 0.1075
CHECK_AXIS = 0.155


def check_rows_h(n_rows):
    return n_rows * CHECK_PITCH + CHECK_AXIS


def check_rows(sh, y_top, n_rows=11):
    """The named checks carried by the refused records, ranked on the
    shared log axis.  `n_rows` rows are drawn; the rest, if any, fold into the
    tail row, whose count is recomputed so the block still closes."""
    rows = list(D.CHECK_ROWS) + [D.CHECK_TAIL]
    if n_rows < len(rows):
        keep = rows[:n_rows - 1]
        rest = rows[n_rows - 1:]
        tail = {}
        n_named = 0
        for name, dist in rest:
            n_named += int(name.split()[0]) if name == D.CHECK_TAIL[0] else 1
            for k, v in dist.items():
                tail[k] = tail.get(k, 0) + v
        rows = keep + [("%d further named checks" % n_named, tail)]
    rows_top = y_top
    y_axis = rows_top - len(rows) * CHECK_PITCH
    sh.gridlines(y_axis, rows_top)
    name_x = TX0 - 0.09
    for i, (name, dist) in enumerate(rows):
        yc = rows_top - (i + 0.5) * CHECK_PITCH
        is_tail = (i == len(rows) - 1) and name.endswith("named checks")
        sh.txt(name_x, yc, name, size=FS_SMALL,
               color=MUTED if is_tail else INK, ha="right", tag="g%d" % i)
        sh.hline(TX0, TX1, yc, color=RULE, lw=1.6, z=2)
        order = sorted(dist.items(), key=lambda kv: -kv[1])
        sh.hline(TX0, lx(order[0][1]), yc, color=ST[order[0][0]], lw=1.6, z=5)
        for verdict, n in order:
            sh.dot(lx(n), yc, ST[verdict], size=4.2)
        sh.txt(RM, yc, " + ".join(str(n) for _, n in order),
               color=MUTED if is_tail else INK, ha="right", tag="gc%d" % i)
    sh.count_axis(y_axis)
    return y_axis - CHECK_AXIS, [name for name, _ in rows]


def check_key(sh, y, verdicts=("contradicted", "inconclusive", "out_of_scope"),
             side="right", x0=None):
    """The three-value key the check block shares with the census block: the dot
    carries the hue, the name is set in ink."""
    if side == "right":
        x = RM if x0 is None else x0
        for verdict in verdicts:
            t = sh.txt(x, y, verdict, size=FS_SMALL, ha="right",
                       tag="key-" + verdict)
            w = sh.width_of(t)
            sh.dot(x - w - 0.045, y, ST[verdict], size=4.2)
            x -= w + 0.14
        return
    x = LM if x0 is None else x0
    for verdict in reversed(verdicts):
        sh.dot(x + 0.030, y, ST[verdict], size=4.2)
        t = sh.txt(x + 0.030 + 0.052, y, verdict, size=FS_SMALL,
                   tag="key-" + verdict)
        x += 0.030 + 0.052 + sh.width_of(t) + 0.145


INTERVAL_ALLOW = ["anode H$_2$, vol %", "1.6 vol %", "1.003 vol %"]
