"""state.py - the one place that puts the model into a state.

Before this existed, every script set shape keys by name. With one key
per object that was fine. With nine on the minora it stopped being
fine, and it stopped being fine QUIETLY: compare_to_page set every key
on every object to 1.0, which used to mean "fully engorged" and now
means nine additive displacements stacked on top of each other - the
labium 40 mm away from where it belongs, in a script whose job is to
report when geometry is 5e-05 mm away from where it belongs.

Nothing about that failure is visible from the inside. The script
still ran, still compared, still printed a number. So the state is set
in one function, and the weights it computes are asserted to sum to
one in check_hood.py.
"""

try:                                      # inside Blender
    import bpy
except ImportError:                       # plain python, for the weights
    bpy = None

from anatomy import RETRACTIONS, key_name

# The parts that have an 'engorged' key and nothing else.
_PLAIN = ('Glans', 'Body', 'Crus_L', 'Crus_R', 'Bulb_L', 'Bulb_R',
          'Majora_L', 'Majora_R')
_GRID = ('Minora_L', 'Minora_R')


def corner_weights(engorge, retract):
    """Bilinear weights over the engorgement x retraction grid.

    Returns a dict from shape key name to weight, including None for
    the basis, which carries whatever the named keys do not. The
    weights always sum to 1: that is the invariant, and it is the one
    that silently breaks everything else when it does not hold.
    """
    e = min(max(float(engorge), 0.0), 1.0)
    r = min(max(float(retract), 0.0), 1.0)

    # Bracket r between two baked rungs.
    hi = 0
    while hi < len(RETRACTIONS) - 1 and RETRACTIONS[hi] < r:
        hi += 1
    lo = max(hi - 1, 0)
    r_lo, r_hi = RETRACTIONS[lo], RETRACTIONS[hi]
    f = 0.0 if r_hi == r_lo else (r - r_lo) / (r_hi - r_lo)

    w = {}
    for e_w, e_v in ((1.0 - e, 0.0), (e, 1.0)):
        for r_w, r_v in ((1.0 - f, r_lo), (f, r_hi)):
            k = key_name(e_v, r_v)
            v = e_w * r_w
            if v > 0.0 or k in w:
                w[k] = w.get(k, 0.0) + v
    # Drop the zeros, but never the basis, which is what makes the sum
    # come out at one when the named keys do not fill it.
    w = {k: v for k, v in w.items() if v > 1e-12 or k is None}
    if None not in w:
        rest = 1.0 - sum(w.values())
        if rest > 1e-12:
            w[None] = rest
    return w


def set_state(engorge, retract=None):
    """Put the whole model into one state.

    `retract=None` means DRIVE it: the hood follows whichever vacuum is
    pulling harder. Pass a number to hold the hood somewhere the body
    would not hold it on its own, which is what the panel's manual mode
    is for.
    """
    e = min(max(float(engorge), 0.0), 1.0)
    r = e if retract is None else min(max(float(retract), 0.0), 1.0)

    for name in _PLAIN:
        ob = bpy.data.objects.get(name)
        if ob and ob.data.shape_keys:
            for kb in ob.data.shape_keys.key_blocks[1:]:
                kb.value = e

    w = corner_weights(e, r)
    for name in _GRID:
        ob = bpy.data.objects.get(name)
        if not (ob and ob.data.shape_keys):
            continue
        for kb in ob.data.shape_keys.key_blocks[1:]:
            kb.value = w.get(kb.name, 0.0)

    # The skin is draped, not keyed by engorgement; its own ladder is
    # driven from the draw-in, which the panel sets separately.
    if bpy.context.view_layer:
        bpy.context.view_layer.update()
    return e, r
