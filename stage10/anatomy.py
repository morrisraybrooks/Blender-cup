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
# fraction of the head's own length.
#
# Pinned by measurement in check_hood.py, and the measurement corrected
# what it was supposed to find. The plan said "the smallest value at
# which the hood clears the ENGORGED glans completely", and no value
# does: coverage bottoms out near 1% and stays there however far the
# hood goes back, because those last vertices face the POSTERIOR
# labium, which does not move and should not. Measured 2026-12-28,
# coverage of the engorged glans at r = 0, 0.25, 0.5, 0.75, 1:
#
#   R_MAX 0.85, floor 0.12 -> 39 31 10  3  1 %
#   R_MAX 0.90, floor 0.10 -> 39 29  9  3  1 %
#   R_MAX 1.00, floor 0.06 -> 39 27  7  2  1 %
#   R_MAX 1.00, floor 0.03 -> 39 27  7  2  1 %
#
# 1.00 with a 0.06 floor is the deepest retraction that is still a
# surface; 0.03 buys nothing.
R_MAX = 1.00

# The head is never compressed below this fraction of its length.
#
# A retracted hood BUNCHES; it does not disappear. At R_MAX = 1.00 and
# r = 1 every station in the head mapped to exactly HEAD_FRAC - the
# whole prepuce on one parameter value, which is a ring of zero-area
# faces, and check_retract.py refused it on the first run.
#
# This floor lives in the function rather than in R_MAX so that no
# future tuning of R_MAX can reintroduce the degeneracy.
SQUEEZE_MIN = 0.06

# How far back the hood already sits when nothing is pulling on it.
#
# The page's resting prepuce overshoots the glans by 13.3 mm - more
# than the glans is long - so at rest it read as a hood sticking out
# rather than a hood covering. Morris said so on sight, and the
# measurement agreed.
#
# This is a baseline compression folded into r = 0, not a change to
# the path: the slider still runs 0 to 1, and 1 is still the same full
# retraction. Measured at rest, overhang past the glans tip against
# the fraction of the glans still covered:
#
#   r 0.00 -> +13.3 mm, 23.6% covered   (the page)
#   r 0.25 ->  +4.7 mm, 21.4% covered
#   r 0.30 ->  +2.8 mm, 20.4% covered   <- chosen
#   r 0.35 ->  +0.9 mm, 19.3% covered
#   r 0.40 ->  -1.0 mm, 18.2% covered   (glans no longer under it)
#
# Taking 10.5 mm off the overshoot costs 3 points of coverage: the
# hood still covers the glans, it just stops overshooting it.
#
# This is the second deliberate divergence from the page, after the
# glans. compare_to_page.py lists the minora for it.
REST_TRIM = 0.30

def midline_path(points, start_t, head_frac=None):
    """Bend the head of a labium back onto the midline.

    The two labia minora ARE the prepuce: it is the place they join in
    front of the glans. In this model they are two separate sweeps,
    and the page got the join only by accident - its path starts at
    x = 0 exactly, so both mirrored tubes began on the centreline and
    overlapped there.

    That accident is also why the page's hood overshot the glans by
    13.3 mm: the join sat at the far end of 13 mm of tissue nobody
    wanted. Trim the overshoot and the join goes with it, leaving a
    corridor straight down the middle - which is what Morris saw.

    So the join is made explicit instead of inherited. The head's
    control points are shifted toward x = 0 by however far off centre
    the curve is at `start_t`, easing out to nothing by the end of the
    head. The free margin lands on the midline at whatever length the
    hood has been cut to.
    """
    import numpy as _np
    from jsmath import CatmullRom as _CR

    head_frac = HEAD_FRAC if head_frac is None else head_frac
    pts = [_np.asarray(q, dtype=_np.float64).copy() for q in points]
    off = float(_CR(pts).get_point_at(float(_np.clip(start_t, 0.0, 1.0)))[0])
    n = len(pts)
    for i, q in enumerate(pts):
        t_i = i / (n - 1.0)
        if t_i < head_frac:
            q[0] -= off * (1.0 - t_i / head_frac)
    return pts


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
    # r = 0 is the hood at REST, which is already drawn back a little:
    # see REST_TRIM. The slider still reads 0 to 1 and 1 is still the
    # same full retraction; only where 0 sits has moved.
    r = REST_TRIM + r * (1.0 - REST_TRIM)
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
#
# The transverse axis is MEASURED, not chosen. At 4.8 the engorged
# glans came within 0.12 mm of the bore wall - nothing through it, but
# touching, and this cup is being built. 4.35 puts the clearance back
# at 0.99 mm, which is the shaft's figure and so the floor for the
# whole intake; going lower buys nothing. Measured 2026-12-28:
#
#   semi 4.80 -> 0.12 mm clearance, 127 samples seated
#   semi 4.35 -> 0.99 mm clearance,  65 samples seated
#   semi 4.20 -> 0.99 mm clearance,  41 samples seated
GLANS_SEMI = (4.35, 3.5, 3.95)

# Unchanged from the page: how much it swells.
GLANS_SWELL = (1.85, 1.85, 2.05)

# A neck where the glans meets the body.
#
# The plan called this a distal taper - "blunt, not pointed" - and that
# was the wrong end. An ellipsoid is already rounded distally, and
# drawing its far end in would make it MORE pointed, not less; the
# bluntness comes from shortening the along-shaft semi-axis, which
# GLANS_SEMI already does. What the reference actually shows is the
# other end: a full rounded head standing slightly proud of a narrower
# neck.
#
# So the draw-in is applied proximally. Vertices below -GLANS_NECK of
# the unit sphere's shaft axis are drawn in toward it, up to
# GLANS_NECK_IN at the very base, easing in quadratically so there is
# no crease where it starts.
GLANS_NECK = 0.35
GLANS_NECK_IN = 0.22
