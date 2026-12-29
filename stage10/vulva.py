"""vulva.py - the soft tissue over the complex: labia majora and minora.

Kept a SEPARATE module from clitoris.py, as in the JS, and for the same
reason: soft tissue is compliant and the fit check treats everything as
rigid, so these parts are visual context and must never be fed to a
clearance check as though they were plastic.

One fold per side, prepuce included. The prepuce is the first third of
each labium minus, not a third mesh - modelling it separately meant two
closed tubes in the same place, which is what the crumpled, holed
surface over the glans used to be.
"""

import numpy as np

from geom import tube_framed
from anatomy import (RETRACTIONS, ENGORGEMENTS, retract_t,
                     midline_path)
from detail import (vnoise, rugae, follicles, creases, fold_section,
                    taper, taper_at)
from jsmath import clamp01
from dims import VDIMS, BORE_AXIS_PT, BORE_AXIS_DIR, MINORA_FLIP

# There is only a wall to follow inside the cup. The mouth is at
# z = -16; this is full by z = -6 and gone by the mouth.
IN_BORE = lambda P: (P[2] + 16.0) / 10.0


def build_vulva():
    parts = []

    # ---- labia majora ----
    d = VDIMS['majora']
    W = taper_at(d['width'], 0.62)
    T = taper_at(d['thick'], 0.62)
    for sd in (1, -1):
        path = [[sd * x, y, z] for x, y, z in d['path']]
        fat1 = vnoise(31 + sd, 9, 5)
        fat2 = vnoise(57 + sd, 19, 11)
        fat3 = vnoise(83 + sd, 14, 8)       # the missing middle scale
        rug = rugae(0.62, 19, 3 + sd)       # a few, set deep
        rug2 = rugae(0.16, 52, 23 + sd)     # fine texture between
        fol = follicles(0.30, 34, 26, 71 + sd)

        def sec(t, a, direction, sd=sd):
            c, sn = np.cos(a), np.sin(a)
            w, th = W(t), T(t)
            r = (w * th) / np.sqrt((th * c) ** 2 + (w * sn) ** 2)
            # They press against each other at the midline, and pressed
            # tissue goes flat. Eased in, not clipped.
            med = -sd * direction[:, :, 0]
            return r * (1 - 0.26 * np.power(np.maximum(0.0, med), 1.7))

        def section(t, a, direction, sec=sec, fat1=fat1, fat2=fat2, fat3=fat3,
                    rug=rug, rug2=rug2, fol=fol):
            return (sec(t, a, direction) + fat1(t, a) * 3.4 + fat3(t, a) * 2.1
                    + fat2(t, a) * 1.3 + rug(t, a) + rug2(t, a) + fol(t, a))

        v, f = tube_framed(path, 190, 96, section, BORE_AXIS_PT, BORE_AXIS_DIR)
        # The majora swell by a uniform scale about the complex origin,
        # which is what the JS does (scales list, swell 1.10).
        parts.append({'name': 'Majora_%s' % ('L' if sd > 0 else 'R'),
                      'group': 'Soft tissue', 'faces': f, 'grid': (190, 96),
                      'verts': v, 'verts_erect': v * d['swell'],
                      'colors': None})

    # ---- labia minora ----
    d = VDIMS['minora']
    for sd in (1, -1):
        path = [[sd * x, y, z] for x, y, z in d['path']]
        rugae_fine = rugae(0.30, 74, 41 + sd)
        rugae_coarse = rugae(0.20, 31, 53 + sd)
        cr = creases(0.16, 21, 11 + sd)
        rf_wave = vnoise(97 + sd, 5, 2)

        def rf_at(t, rf_wave=rf_wave):
            return d['ruffle'] * (0.30 + 1.45 * clamp01(rf_wave(t, 0.0) + 0.5))

        def build(kw, kt, r=0.0, path=path, rf_at=rf_at, cr=cr,
                  rugae_fine=rugae_fine, rugae_coarse=rugae_coarse):
            sec = fold_section(lambda t: taper(d['width'])(t) * kw,
                               lambda t: taper(d['thick'])(t) * kt,
                               rf_at, 0, 9 + sd, MINORA_FLIP)
            relax = 0.55 if kt > 1 else 1.0     # stretched smooth when full

            def section(t, a):
                return (sec(t, a) + cr(t, a)
                        + (rugae_fine(t, a) + rugae_coarse(t, a)) * relax)

            # The hood is the first third of this sweep. Retraction
            # compresses it back toward the junction and leaves the
            # rest of the labium exactly where it was - see
            # anatomy.retract_t.
            # Always mapped, including r = 0: rest is not "no
            # compression" any more, it is REST_TRIM.
            t_map = (lambda t, r=r: retract_t(t, r))
            # And the head is bent back onto the midline, so the two
            # labia still MEET in front of the glans at the length the
            # hood has been trimmed to. Without this, trimming the
            # overshoot leaves a corridor straight down the middle.
            #
            # The bend is computed ONCE, from the resting margin, and
            # the same path is used for every r. Deriving it from each
            # r seemed natural and was wrong: a different path per
            # state re-parameterises the whole curve by arc length, so
            # every station moves and the posterior pin - the one
            # property this whole feature rests on - is gone. The
            # check caught it at 98.3% of the labium moving.
            swept = midline_path(path, float(retract_t(0.0, 0.0)))
            return tube_framed(swept, 180, 64, section,
                               BORE_AXIS_PT, BORE_AXIS_DIR, IN_BORE, t_map)

        # Engorgement thickens a fold far more than it widens it.
        #
        # Built over a GRID, not two states: the hood retracts under
        # the cylinder's vacuum, which can happen before there is much
        # engorgement, so retraction is its own axis rather than a
        # function of swelling.
        states = {}
        f0 = None
        for e in ENGORGEMENTS:
            kw, kt = (1.10, 1.38) if e else (1.0, 1.0)
            for r in RETRACTIONS:
                v, f = build(kw, kt, r)
                states[(e, r)] = v
                f0 = f
        parts.append({'name': 'Minora_%s' % ('L' if sd > 0 else 'R'),
                      'group': 'Soft tissue', 'faces': f0, 'grid': (180, 64),
                      'verts': states[(0.0, 0.0)],
                      'verts_erect': states[(1.0, 0.0)],
                      'states': states, 'colors': None})

    return parts
