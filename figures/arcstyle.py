"""
arcstyle.py -- the shared style module for the ARC figures.

Import it from every figure script.  It fixes the family (Arial, and nothing
else), the type sizes, the hairline axes, and the Okabe-Ito tokens, and it
carries a lint that walks a finished Figure and hands back every string that
breaks the austerity rule.

    import arcstyle as A
    A.use()                       # rcParams: Arial, 7/8/10 pt, hairlines
    ...
    bad = A.lint(fig)             # must come back empty
    A.lint_report(fig)            # prints the same thing, human readable

Dependency-free apart from matplotlib and the standard library.

THE RULE THIS MODULE ENFORCES
    A figure carries geometry, a few labels, and nothing that argues.
    Sentences, findings, quoted statistics-as-rhetoric and explanatory blocks
    belong in the caption or the body prose.

TYPE
    7 pt   minimum, anywhere
    8 pt   labels, tick labels, legend entries, direct labels
    9 pt   a two-or-three-word noun label naming a panel
   10 pt   bold, lower case, the panel letter -- the largest type in the set

GEOMETRY
    5.5 in text width.  Body figures are placed at 0.80 of it, so a body
    figure prints 4.4 in wide.  Author it AT 4.4 in -- A.figsize(h) -- and the
    7 / 8 / 10 pt sizes are the printed sizes, with nothing lost to reduction.
    Appendix figures run the full 5.5 in: A.figsize(h, A.TEXT_WIDTH_IN).
    A.check_reduction(fig, scale) reports what survives if a figure is instead
    drawn wide and shrunk.
"""

from __future__ import annotations

import re

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.text import Text
from matplotlib.ticker import FuncFormatter

__all__ = [
    "use", "TEXT_WIDTH_IN", "BODY_SCALE", "PLACED_WIDTH_IN", "figsize",
    "check_reduction",
    "BLACK", "ORANGE", "SKY", "GREEN", "VERIFIED", "SUPPORTED", "YELLOW",
    "BLUE", "VERMILLION", "PURPLE", "INK", "MUTED", "FAINT", "RULE",
    "OKABE_ITO", "SERIES",
    "PT_MIN", "PT_LABEL", "PT_PANEL_NAME", "PT_LETTER",
    "panel_letter", "thin_bar", "thin_bars", "direct_label",
    "log_ticks", "log_formatter", "hairline", "despine",
    "lint", "lint_report", "LintHit",
]

# ---------------------------------------------------------------------------
# geometry
# ---------------------------------------------------------------------------

TEXT_WIDTH_IN = 5.5      # single-column text width of the paper
BODY_SCALE = 0.80        # body figures are placed at 0.80 of the text width

PT_MIN = 7.0
PT_LABEL = 8.0
PT_PANEL_NAME = 9.0
PT_LETTER = 10.0

# ---------------------------------------------------------------------------
# colour.  Okabe-Ito, and nothing else.
# Colour carries identity or magnitude.  It never carries emphasis.
# No mark is distinguished by hue alone: pair it with position, shape or a
# direct label.
# ---------------------------------------------------------------------------

BLACK       = "#000000"
ORANGE      = "#E69F00"
SKY         = "#56B4E9"
GREEN       = "#009E73"   # RESERVED -- see VERIFIED below
YELLOW      = "#F0E442"
BLUE        = "#0072B2"
VERMILLION  = "#D55E00"   # contradicted
PURPLE      = "#CC79A7"   # budget_exceeded, and nothing else

#: The reserved green.  Across the figure set this hue means one thing
#: and one thing only: a verified or supported outcome.  Never spend it on a
#: series that merely happens to need a fourth colour.
VERIFIED = GREEN
SUPPORTED = GREEN

INK   = "#1A1A1A"   # all type, all hairline axes
MUTED = "#6E6E6E"   # secondary type: tick labels, units, scale notes
FAINT = "#B4B4B4"   # leaders, whiskers, unfilled track
RULE  = "#D9D9D9"   # a grid line, when one is unavoidable

OKABE_ITO = (BLACK, ORANGE, SKY, GREEN, YELLOW, BLUE, VERMILLION, PURPLE)

#: Default series order for a categorical encoding.  Green is deliberately
#: absent: ask for VERIFIED by name when the series really is the verified one.
SERIES = (BLUE, ORANGE, SKY, VERMILLION, PURPLE, INK)


# ---------------------------------------------------------------------------
# rcParams
# ---------------------------------------------------------------------------

def use(constrained: bool = True) -> None:
    """Set the rcParams for the whole figure set.  Call once, at the top."""
    mpl.rcParams.update({
        # --- family: Arial, explicitly, and no fallback that could win ------
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial"],
        "mathtext.fontset": "custom",
        "mathtext.rm": "Arial",
        "mathtext.it": "Arial:italic",
        "mathtext.bf": "Arial:bold",
        "mathtext.default": "regular",
        "text.usetex": False,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",

        # --- type sizes ----------------------------------------------------
        "font.size": PT_LABEL,
        "axes.titlesize": PT_PANEL_NAME,
        "axes.labelsize": PT_LABEL,
        "xtick.labelsize": PT_LABEL,
        "ytick.labelsize": PT_LABEL,
        "legend.fontsize": PT_LABEL,
        "figure.titlesize": PT_PANEL_NAME,
        "axes.titleweight": "normal",
        "axes.labelweight": "normal",
        "figure.titleweight": "normal",

        # --- hairline axes, minimal ink ------------------------------------
        "axes.linewidth": 0.5,
        "axes.edgecolor": INK,
        "axes.labelcolor": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.facecolor": "white",
        "axes.titlelocation": "left",
        "axes.titlepad": 3.0,
        "axes.labelpad": 2.5,
        "axes.axisbelow": True,

        "xtick.color": INK,
        "ytick.color": INK,
        "xtick.labelcolor": MUTED,
        "ytick.labelcolor": MUTED,
        "xtick.major.width": 0.5,
        "ytick.major.width": 0.5,
        "xtick.minor.width": 0.4,
        "ytick.minor.width": 0.4,
        "xtick.major.size": 2.4,
        "ytick.major.size": 2.4,
        "xtick.minor.size": 1.4,
        "ytick.minor.size": 1.4,
        "xtick.major.pad": 2.0,
        "ytick.major.pad": 2.0,
        "xtick.direction": "out",
        "ytick.direction": "out",

        # --- grid off by default; recessive when a script turns it on ------
        "axes.grid": False,
        "grid.color": RULE,
        "grid.linewidth": 0.4,
        "grid.alpha": 1.0,

        # --- lines and marks: thin, open, unfilled by preference ------------
        "lines.linewidth": 1.0,
        "lines.markersize": 3.2,
        "lines.markeredgewidth": 0.8,
        "lines.solid_capstyle": "butt",
        "patch.linewidth": 0.5,
        "patch.edgecolor": INK,
        "patch.force_edgecolor": False,
        "hatch.linewidth": 0.4,

        # --- legend: a key, not a panel -------------------------------------
        "legend.frameon": False,
        "legend.handlelength": 1.4,
        "legend.handletextpad": 0.5,
        "legend.columnspacing": 1.2,
        "legend.labelspacing": 0.35,
        "legend.borderpad": 0.0,
        "legend.borderaxespad": 0.4,

        # --- layout and output ---------------------------------------------
        "figure.dpi": 300,
        "savefig.dpi": 300,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
        "savefig.bbox": "standard",
        "savefig.pad_inches": 0.01,
        "figure.constrained_layout.use": bool(constrained),
        "figure.constrained_layout.h_pad": 0.03,
        "figure.constrained_layout.w_pad": 0.03,
        "figure.constrained_layout.hspace": 0.04,
        "figure.constrained_layout.wspace": 0.04,

        # no decoration
        "axes.unicode_minus": True,
        "legend.shadow": False,
        "legend.fancybox": False,
    })


#: Width a body figure is actually printed at, once it is placed at
#: BODY_SCALE of the 5.5 in text width.  Author body figures at THIS width and
#: the 7 / 8 / 10 pt sizes are literal -- no reduction, nothing to check.
#: Appendix figures run the full TEXT_WIDTH_IN.
PLACED_WIDTH_IN = TEXT_WIDTH_IN * BODY_SCALE      # 4.4 in


def figsize(height, width=PLACED_WIDTH_IN):
    """(width, height) in inches.  Default width is the placed width."""
    return (float(width), float(height))


def check_reduction(fig, scale: float = 1.0, min_pt: float = PT_MIN):
    """Effective point size of every text artist after the figure is placed at
    `scale` of the width it was drawn at.

    Author at PLACED_WIDTH_IN and leave scale at 1.0.  If a figure is drawn at
    TEXT_WIDTH_IN but placed at BODY_SCALE, pass scale=BODY_SCALE -- every
    in-figure size then has to be 1/0.8 larger for the printed size to hold.

    Returns the distinct (text, authored pt, effective pt) that fall under
    `min_pt`, smallest first.
    """
    out = {}
    for t, _role in _walk(fig):
        eff = t.get_fontsize() * scale
        if eff < min_pt - 1e-9:
            out[(t.get_text(), round(t.get_fontsize(), 2))] = round(eff, 2)
    rows = [(s, pt, eff) for (s, pt), eff in out.items()]
    return sorted(rows, key=lambda r: (r[2], r[0]))


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def panel_letter(target, letter, name=None, x=0.0, y=1.0, gap=8.0, **kw):
    """The panel letter: lower case, bold, 10 pt, top left.  The largest type
    anywhere in the set.  `target` is an Axes (axes fraction) or a Figure
    (figure fraction).

    Pass `name` to set the panel's noun label beside the letter -- two or three
    words, no verb, 9 pt, regular weight.  Doing it here rather than through
    set_title keeps the two from colliding, which is what happens when a
    left-located title and a letter both sit at x = 0.  `gap` is in points, so
    it holds however wide or narrow the axes is.

    Returns the letter's Text, or (letter, name) when `name` is given.
    """
    from matplotlib.transforms import ScaledTranslation

    fig = target if not hasattr(target, "figure") else target.figure
    opts = dict(fontsize=PT_LETTER, fontweight="bold", color=INK,
                ha="left", va="bottom", clip_on=False)
    opts.update(kw)
    base = target.transAxes if hasattr(target, "transAxes") else fig.transFigure
    t_letter = target.text(x, y, str(letter).strip().lower(),
                           transform=base, **opts)
    if name is None:
        return t_letter
    nopts = dict(opts)
    nopts.update(fontsize=PT_PANEL_NAME, fontweight="normal")
    shifted = base + ScaledTranslation(gap / 72.0, 0.0, fig.dpi_scale_trans)
    t_name = target.text(x, y, str(name), transform=shifted, **nopts)
    return t_letter, t_name


def thin_bar(ax, y, value, base=0.0, height=0.34, color=BLUE,
             outline=False, **kw):
    """One thin horizontal bar.  Prefer an outline to a filled block when the
    bar is a container rather than a magnitude."""
    if outline:
        kw.setdefault("facecolor", "none")
        kw.setdefault("edgecolor", color)
        kw.setdefault("linewidth", 0.6)
    else:
        kw.setdefault("color", color)
        kw.setdefault("linewidth", 0.0)
    return ax.barh(y, value, left=base, height=height, **kw)


def thin_bars(ax, ys, values, base=0.0, height=0.34, color=BLUE,
              outline=False, **kw):
    """thin_bar over a sequence of rows."""
    if outline:
        kw.setdefault("facecolor", "none")
        kw.setdefault("edgecolor", color)
        kw.setdefault("linewidth", 0.6)
    else:
        kw.setdefault("color", color)
        kw.setdefault("linewidth", 0.0)
    return ax.barh(ys, values, left=base, height=height, **kw)


def direct_label(ax, x, y, s, color=INK, side="right", pad=0.0,
                 size=PT_LABEL, **kw):
    """A short label set directly on the mark, in place of a legend entry.
    `s` should be a series name, a category name or a value -- never a clause.
    """
    ha = {"right": "left", "left": "right",
          "above": "center", "below": "center"}[side]
    va = {"right": "center", "left": "center",
          "above": "bottom", "below": "top"}[side]
    dx = pad if side == "right" else (-pad if side == "left" else 0.0)
    dy = pad if side == "above" else (-pad if side == "below" else 0.0)
    opts = dict(fontsize=size, color=color, ha=ha, va=va, clip_on=False)
    opts.update(kw)
    return ax.text(x + dx, y + dy, s, **opts)


def log_formatter(style="pow", decimals=0):
    """Tick formatter for a log axis.

    style="pow"    10^3            -- the default; use with a scale note
    style="plain"  1,000
    """
    def _f(v, _pos=None):
        if v <= 0:
            return ""
        import math
        e = math.log10(v)
        er = round(e)
        if abs(e - er) > 1e-6:
            return ""
        if style == "plain":
            return format(int(round(v)), ",") if v >= 1 else ("%%.%df" % decimals) % v
        if er == 0:
            return "1"
        return r"10$^{%d}$" % er
    return FuncFormatter(_f)


def log_ticks(ax, axis="x", style="pow", minor=True):
    """Put decade ticks on a log axis, formatted, with recessive minor ticks.
    The axis label should carry the scale note, e.g. 'records, log scale'."""
    a = ax.xaxis if axis == "x" else ax.yaxis
    a.set_major_formatter(log_formatter(style))
    if minor:
        a.set_minor_formatter(FuncFormatter(lambda v, p: ""))
    return ax


def hairline(ax, left=True, bottom=True, top=False, right=False):
    """Hairline axes: keep only the spines that carry a scale."""
    for name, keep in (("left", left), ("bottom", bottom),
                       ("top", top), ("right", right)):
        sp = ax.spines[name]
        sp.set_visible(bool(keep))
        if keep:
            sp.set_linewidth(0.5)
            sp.set_color(INK)
    if not left:
        ax.tick_params(left=False)
    if not bottom:
        ax.tick_params(bottom=False)
    return ax


despine = hairline


# ---------------------------------------------------------------------------
# the lint
# ---------------------------------------------------------------------------

class LintHit(tuple):
    """(rule, role, text) -- printable, comparable, and unpackable."""
    __slots__ = ()

    def __new__(cls, rule, role, text):
        return super().__new__(cls, (rule, role, text))

    rule = property(lambda self: self[0])
    role = property(lambda self: self[1])
    text = property(lambda self: self[2])

    def __repr__(self):
        return "%-12s %-9s %r" % (self[0], self[1], self[2])


# Finite verb forms and copulas.  A figure label is a noun phrase; the moment a
# finite verb appears the label has become a claim.  Participles used as
# adjectives ("named checks", "swept records", "compiled corpus") are NOT here,
# on purpose -- the four-word rule catches the sentences they sit in.
#
# Words that are nouns far more often than verbs in THIS corpus are left out on
# purpose -- checks, names, counts, means, sets, answers, runs, flags, spans of
# hours.  The four-word rule catches the sentences they would otherwise sit in.
# The one deliberate exception is "spans", kept because it is the only thing
# that catches "<identifier> spans 30 decades"; allow-list figA2's column head
# "Spans opened" rather than dropping it.
_FINITE = {
    "is", "are", "was", "were", "be", "am", "been", "being",
    "do", "does", "did", "doesn", "don", "didn",
    "has", "have", "had", "hasn", "haven",
    "can", "cannot", "could", "will", "would", "shall", "should",
    "may", "might", "must", "isn", "aren", "wasn", "weren", "won",
    # third-person singular, the shape a finding takes
    "holds", "carries", "reaches", "computes", "follows", "spans",
    "lies", "sits", "turns", "removes", "becomes", "exceeds", "closes",
    "predicts", "damages", "admits", "hides", "shows", "gives", "makes",
    "takes", "keeps", "rises", "moves", "crosses", "produces",
    "declares", "drops", "adds", "uses", "needs", "appears",
    "occurs", "concentrates", "dominates", "reproduces", "resolves",
    "accounts", "explains", "argues", "proves", "confirms", "reveals",
    "yields", "leaves", "stays", "sends", "puts", "wins", "beats",
    "lands", "falls", "rests", "escapes", "asserts", "requires", "forbids",
    "lives", "comes", "goes", "gets", "remains", "seems", "tends", "fires",
    "survives", "belongs", "depends",
    # bare plural verbs that open a claim
    "hold", "carry", "reach", "follow", "lie", "sit", "damage", "dominate",
    "concentrate", "exceed", "escape", "cross", "live", "come", "go", "get",
    "remain", "seem", "tend", "survive", "belong", "depend",
}

#: "x = words" and "x is proportional to words" are assertions.  "q = 0.1 MPa"
#: and "n = 1" are not: a value on the right-hand side is a label, not a claim.
_EQUATES = re.compile(r"[=\u221d\u2248]\s*[A-Za-z]")
_SENTENCE_PUNCT = re.compile(r"\.\s")
_TRAILING_STOP = re.compile(r"[.!?]\s*$")
_MATH = re.compile(r"\$[^$]*\$")
_WORD = re.compile(r"[A-Za-z][A-Za-z'’_\-]*")


def _clean(s):
    """Strip mathtext, newlines and middots so the rules see prose only."""
    s = _MATH.sub(" ", s)
    s = s.replace("\n", " ").replace("·", " ").replace("—", " ")
    s = s.replace("–", " ").replace("×", " ")
    return " ".join(s.split())


def _words(s):
    return _WORD.findall(_clean(s))


def _walk(fig):
    """Yield (Text artist, role) for every text artist on the figure.

    role in {title, xlabel, ylabel, xtick, ytick, legend, panel, text}
    """
    seen = set()
    roles = {}

    for ax in fig.axes:
        for t in (ax.title, getattr(ax, "_left_title", None),
                  getattr(ax, "_right_title", None)):
            if t is not None:
                roles[id(t)] = "title"
        roles[id(ax.xaxis.label)] = "xlabel"
        roles[id(ax.yaxis.label)] = "ylabel"
        for t in ax.get_xticklabels(which="both"):
            roles[id(t)] = "xtick"
        for t in ax.get_yticklabels(which="both"):
            roles[id(t)] = "ytick"
        for t in (ax.xaxis.get_offset_text(), ax.yaxis.get_offset_text()):
            roles[id(t)] = "xtick"
        leg = ax.get_legend()
        if leg is not None:
            for t in leg.get_texts():
                roles[id(t)] = "legend"
            if leg.get_title() is not None:
                roles[id(leg.get_title())] = "legend"

    for leg in getattr(fig, "legends", []):
        for t in leg.get_texts():
            roles[id(t)] = "legend"
        if leg.get_title() is not None:
            roles[id(leg.get_title())] = "legend"

    for t in fig.findobj(Text, include_self=False):
        if id(t) in seen:
            continue
        seen.add(id(t))
        s = t.get_text()
        if s is None or not str(s).strip():
            continue
        if not t.get_visible():
            continue
        role = roles.get(id(t), "text")
        if role == "text" and len(_clean(s)) == 1 and _clean(s).islower():
            role = "panel"
        yield t, role


def lint(fig, allow=(), max_words=4):
    """Walk a finished Figure, collect every text artist, and return the
    strings that break the austerity rule.

    Flags
      VERB     a verb-bearing clause -- the label has become a claim
      EQUATES  "=" or "proportional to" with words on the right: an assertion
      STOP     a full stop followed by a space, or a terminal full stop
      WORDS    more than `max_words` words
      PERCENT  a percent sign outside an axis tick label

    Returns a list of LintHit (rule, role, text).  A clean figure returns [].
    `allow` is an iterable of exact strings to exempt; use it only for an axis
    label that genuinely needs its unit spelt out, and record each exemption
    in the figure's own header comment.
    """
    allow = set(allow)
    hits = []
    for t, role in _walk(fig):
        s = str(t.get_text())
        if s in allow or s.strip() in allow:
            continue
        if role in ("xtick", "ytick"):
            # a tick label is a value; only the sentence rules apply
            if _SENTENCE_PUNCT.search(s):
                hits.append(LintHit("STOP", role, s))
            continue
        if role == "panel":
            continue

        clean = _clean(s)
        words = _words(s)
        lower = set()
        for w in words:
            w = w.lower()
            lower.add(w.strip("’'"))
            # "doesn't" -> "doesn", "study's" -> "study"
            lower.add(w.replace("’", "'").split("'")[0])

        if _SENTENCE_PUNCT.search(s) or _TRAILING_STOP.search(clean):
            hits.append(LintHit("STOP", role, s))
        if lower & _FINITE:
            hits.append(LintHit("VERB", role, s))
        if _EQUATES.search(clean):
            hits.append(LintHit("EQUATES", role, s))
        if len(words) > max_words:
            hits.append(LintHit("WORDS", role, s))
        if "%" in s or "percent" in lower:
            hits.append(LintHit("PERCENT", role, s))

    # stable, de-duplicated, worst rule first
    order = {"VERB": 0, "EQUATES": 1, "STOP": 2, "WORDS": 3, "PERCENT": 4}
    out, seen = [], set()
    for h in sorted(hits, key=lambda h: (order[h[0]], h[1], h[2])):
        if h in seen:
            continue
        seen.add(h)
        out.append(h)
    return out


def lint_report(fig, name="figure", allow=(), max_words=4, verbose=True):
    """Print the lint result.  Returns the list, so a script can assert on it."""
    hits = lint(fig, allow=allow, max_words=max_words)
    if verbose:
        n = sum(1 for _ in _walk(fig))
        if not hits:
            print("[austerity] %s: clean -- %d text artists" % (name, n))
        else:
            print("[austerity] %s: %d offending strings of %d text artists"
                  % (name, len(hits), n))
            for h in hits:
                print("   ", repr(h))
    return hits
