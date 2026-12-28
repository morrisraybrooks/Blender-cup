"""anatomy.py - the numbers that are NOT in stage10.html.

Kept out of dims.py on purpose. That file declares itself a plain
transcription of the JS, so the JS can be re-transcribed over it if the
page ever changes; none of the numbers here exist in the JS, and
putting them there would quietly make that impossible.

Everything in this module is a deliberate divergence from the page.
compare_to_page.py knows which parts are affected and expects them to
differ; a part that diverges without being on that list is still a
failure.
"""

import numpy as np

# ---------------------------------------------------------- the hood

# The prepuce is the first third of each labium minus - not a separate
# mesh. vulva.py says why: modelled separately it was two closed tubes
# in the same place, and the surface over the glans came out crumpled
# and holed. So retraction cannot slide a hood; it has to move the
# tissue that IS the hood.
HEAD_FRAC = 1.0 / 3.0

# How far back the deepest retraction takes the free margin, as a
# fraction of the head's own length. Pinned by measurement in
# check_hood.py: the smallest value at which the hood clears the
# ENGORGED glans completely.
R_MAX = 0.85

# The head is never compressed below this fraction of its length.
#
# A retracted hood BUNCHES; it does not disappear. At R_MAX = 1.0 and
# r = 1 every station in the head mapped to exactly HEAD_FRAC - the
# whole prepuce on one parameter value, which is a ring of zero-area
# faces, and check_retract.py refused it on the first run.
#
# This floor lives in the function rather than in R_MAX so that no
# future tuning of R_MAX can reintroduce the degeneracy.
SQUEEZE_MIN = 0.12

# The rungs that get baked as shape keys, and the two engorgement
# states they are baked at.
RETRACTIONS = (0.0, 0.25, 0.5, 0.75, 1.0)
ENGORGEMENTS = (0.0, 1.0)


def key_name(engorge, retract):
    """The shape key for one grid point. The basis is (0, 0) and has
    no key, so this returns None for it."""
    if engorge == 0.0 and retract == 0.0:
        return None
    if retract == 0.0:
        return 'engorged'
    stem = 'hood %g' % retract
    return ('engorged ' + stem) if engorge else stem


def retract_t(t, r):
    """Where the tissue at material coordinate `t` now sits.

    The head of the path - everything before HEAD_FRAC - is compressed
    TOWARD HEAD_FRAC, which is the junction where the prepuce becomes
    the labium proper. Everything past that point is returned exactly
    as it came in.

    That is the whole safeguard against the failure this was most
    likely to have: moving the start of a sweep drags the entire
    labium with it. Here the posterior cannot move, because nothing
    computes a new value for it.

    `r` is clamped, because it arrives from a slider or a driver and a
    stale scene property can be anything, and the compression is
    floored, because a hood that compresses to nothing is a ring of
    zero-area faces rather than a retracted hood.
    """
    t = np.asarray(t, dtype=np.float64)
    r = float(np.clip(r, 0.0, 1.0))
    squeeze = max(1.0 - r * R_MAX, SQUEEZE_MIN)
    head = HEAD_FRAC - (HEAD_FRAC - t) * squeeze
    return np.where(t < HEAD_FRAC, head, t)


# --------------------------------------------------------- the glans

# The page's glans is semi-axes (4.0, 4.0, 4.8): LONGER than it is
# wide, which makes a bullet. The glans clitoridis is the opposite -
# broader than long, blunt, and slightly flattened front to back.
#
# Axis order is the glans's own frame: (transverse, front-to-back,
# along the shaft).
GLANS_SEMI = (4.8, 3.6, 4.0)

# Unchanged from the page: how much it swells.
GLANS_SWELL = (1.85, 1.85, 2.05)

# The distal end is blunt, not pointed. Vertices past GLANS_TIP along
# the shaft axis, as a fraction of the semi-axis, are drawn in toward
# it by GLANS_TIP_IN at the very end, easing in smoothly.
GLANS_TIP = 0.45
GLANS_TIP_IN = 0.18
