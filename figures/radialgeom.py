#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
radialgeom.py -- the circular-layout primitives of Figure 3, panel (c).

Plain geometry only: annular sectors, ticks on an arc, bundled ribbons, and a
label gutter with non-crossing elbow leaders.  No text is generated here; the
figure script owns every string.

Angles are DEGREES in the mathematical convention (0 = +x, counter-clockwise).
All lengths are inches in the figure's own data coordinates, which the
figure sets up as a 1:1 axes over the whole figure.
"""

from __future__ import annotations

import numpy as np
from matplotlib.lines import Line2D
from matplotlib.path import Path
from matplotlib.patches import PathPatch


# ---------------------------------------------------------------------------
# points on a circle
# ---------------------------------------------------------------------------
def pt(cx, cy, r, a_deg):
    t = np.radians(a_deg)
    return (cx + r * np.cos(t), cy + r * np.sin(t))


def _arc_pts(cx, cy, r, a0, a1, step=1.6):
    n = max(2, int(abs(a1 - a0) / step) + 2)
    a = np.linspace(a0, a1, n)
    t = np.radians(a)
    return np.column_stack([cx + r * np.cos(t), cy + r * np.sin(t)])


# ---------------------------------------------------------------------------
# an annular sector
# ---------------------------------------------------------------------------
def sector(ax, cx, cy, r0, r1, a0, a1, facecolor="none", edgecolor=None,
           lw=0.5, z=3, alpha=1.0):
    """The annular wedge r0..r1 between a0 and a1."""
    outer = _arc_pts(cx, cy, r1, a0, a1)
    inner = _arc_pts(cx, cy, r0, a1, a0)
    v = np.vstack([outer, inner])
    codes = [Path.MOVETO] + [Path.LINETO] * (len(v) - 1) + [Path.CLOSEPOLY]
    v = np.vstack([v, v[:1]])
    p = PathPatch(Path(v, codes), facecolor=facecolor,
                  edgecolor=("none" if edgecolor is None else edgecolor),
                  linewidth=lw, zorder=z, alpha=alpha, joinstyle="miter")
    ax.add_patch(p)
    return p


def tick(ax, cx, cy, r0, r1, a, color="#1A1A1A", lw=0.5, z=5):
    """A radial hairline: one member of a sector."""
    x0, y0 = pt(cx, cy, r0, a)
    x1, y1 = pt(cx, cy, r1, a)
    ax.add_line(Line2D([x0, x1], [y0, y1], color=color, linewidth=lw,
                       zorder=z, solid_capstyle="butt"))


def arc_line(ax, cx, cy, r, a0, a1, color="#1A1A1A", lw=0.5, z=4, alpha=1.0):
    v = _arc_pts(cx, cy, r, a0, a1)
    ax.add_line(Line2D(v[:, 0], v[:, 1], color=color, linewidth=lw, zorder=z,
                       alpha=alpha, solid_capstyle="butt"))


# ---------------------------------------------------------------------------
# ribbons
# ---------------------------------------------------------------------------
def rgba(hexcolor, a):
    """(r, g, b, a) from a hex string -- so a translucent fill can carry an
    OPAQUE edge, which `alpha=` on the patch cannot do."""
    import matplotlib.colors as mc
    r, g, b = mc.to_rgb(hexcolor)
    return (r, g, b, float(a))


def ribbon(ax, cx, cy, r, a0, a1, b0, b1, k=0.34, facecolor="#B4B4B4",
           edgecolor="none", lw=0.0, alpha=None, z=2):
    """A filled ribbon joining the angular interval [a0, a1] to [b0, b1] on the
    circle of radius r.  The two flanks are cubic Beziers whose control points
    sit on the same radii at k*r, so every ribbon bows toward the centre by the
    same rule and parallel links bundle instead of crossing."""
    A0, A1 = pt(cx, cy, r, a0), pt(cx, cy, r, a1)
    B0, B1 = pt(cx, cy, r, b0), pt(cx, cy, r, b1)
    cA0, cA1 = pt(cx, cy, r * k, a0), pt(cx, cy, r * k, a1)
    cB0, cB1 = pt(cx, cy, r * k, b0), pt(cx, cy, r * k, b1)

    arcA = _arc_pts(cx, cy, r, a0, a1)
    arcB = _arc_pts(cx, cy, r, b0, b1)

    verts = [tuple(arcA[0])]
    codes = [Path.MOVETO]
    for v in arcA[1:]:
        verts.append(tuple(v)); codes.append(Path.LINETO)
    verts += [cA1, cB0, B0]
    codes += [Path.CURVE4] * 3
    for v in arcB[1:]:
        verts.append(tuple(v)); codes.append(Path.LINETO)
    verts += [cB1, cA0, A0]
    codes += [Path.CURVE4] * 3
    verts.append(A0); codes.append(Path.CLOSEPOLY)

    p = PathPatch(Path(verts, codes), facecolor=facecolor, edgecolor=edgecolor,
                  linewidth=lw, alpha=alpha, zorder=z, joinstyle="round")
    ax.add_patch(p)
    return p


def thread(ax, cx, cy, r, a, b, k=0.34, color="#6E6E6E", lw=0.45, alpha=0.6,
           z=2):
    """A single hairline link -- the degenerate ribbon, for a web whose links
    are relations rather than magnitudes."""
    A, B = pt(cx, cy, r, a), pt(cx, cy, r, b)
    cA, cB = pt(cx, cy, r * k, a), pt(cx, cy, r * k, b)
    p = PathPatch(Path([A, cA, cB, B],
                       [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4]),
                  facecolor="none", edgecolor=color, linewidth=lw,
                  alpha=alpha, zorder=z, capstyle="round")
    ax.add_patch(p)
    return p


# ---------------------------------------------------------------------------
# the label gutter
# ---------------------------------------------------------------------------
def spread(targets, min_gap, lo, hi):
    """Push a monotone decreasing sequence of target y positions apart so no two
    are closer than `min_gap`, keeping the whole run inside [lo, hi] and keeping
    the original order.  Returns the adjusted positions.

    A label gutter is only readable if the order of the labels is the order of
    the nodes they belong to; this keeps that invariant, so the leaders drawn by
    `leader` never cross one another.
    """
    ys = list(map(float, targets))
    n = len(ys)
    if n == 0:
        return ys
    need = (n - 1) * min_gap
    if hi - lo < need - 1e-9:
        raise ValueError("gutter too short: %d labels need %.3f in, have %.3f"
                         % (n, need, hi - lo))
    # forward pass: enforce the gap going down
    for i in range(1, n):
        ys[i] = min(ys[i], ys[i - 1] - min_gap)
    # if the run has been pushed below the floor, lift it back and re-enforce
    shift = lo - ys[-1]
    if shift > 0:
        ys = [y + shift for y in ys]
        for i in range(n - 2, -1, -1):
            ys[i] = max(ys[i], ys[i + 1] + min_gap)
    if ys[0] > hi:
        drop = ys[0] - hi
        ys = [y - drop for y in ys]
        for i in range(1, n):
            ys[i] = min(ys[i], ys[i - 1] - min_gap)
    return ys


def leader(ax, cx, cy, r, a, x_elbow, x_end, y_end, color="#B4B4B4", lw=0.4,
           z=3, stub=0.045):
    """The hairline that ties a sector on the arc to its label in the gutter:
    a short radial stub, one diagonal, one horizontal run into the label."""
    x0, y0 = pt(cx, cy, r, a)
    x1, y1 = pt(cx, cy, r + stub, a)
    ax.add_line(Line2D([x0, x1, x_elbow, x_end], [y0, y1, y_end, y_end],
                       color=color, linewidth=lw, zorder=z,
                       solid_capstyle="butt"))


def bundle(ax, cx, cy, r, a_src, a_dst, hub_src, hub_dst, hub_r,
           color="#6E6E6E", lw=0.45, alpha=0.6, z=2):
    """One hairline link, routed through the two group hubs it belongs to.

    The control points sit at the SOURCE GROUP's mid-angle and the DESTINATION
    GROUP's mid-angle, both at radius `hub_r`, so every link between the same
    pair of groups shares them and the links of one group pair converge into a
    spindle: separate at the ends, where they are counted against the member
    cells they leave, pinched in the middle, where the bundle's thickness is the
    number of links it carries.  Hierarchical edge bundling, reduced to the one
    cubic that two levels of hierarchy need.
    """
    P0 = pt(cx, cy, r, a_src)
    P3 = pt(cx, cy, r, a_dst)
    C1 = pt(cx, cy, hub_r, hub_src)
    C2 = pt(cx, cy, hub_r, hub_dst)
    p = PathPatch(Path([P0, C1, C2, P3],
                       [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4]),
                  facecolor="none", edgecolor=color, linewidth=lw, alpha=alpha,
                  zorder=z, capstyle="round")
    ax.add_patch(p)
    return p
