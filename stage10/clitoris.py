"""clitoris.py - the clitoral complex, built from dims.DIMS.

Returns a list of parts, each with both states already built:

    {name, verts, verts_erect, faces, colors, group}

Both states are real geometry, not a scale of one another. Engorgement
is girth, not length, and the body additionally CHANGES SHAPE - at rest
it curves back under the hood, erect it straightens and stands proud -
so the erect body is swept along its own path, pathErect.

The glans is the exception the JS also makes: it is a scaled sphere, so
its two states differ by a scale (DIMS.glans.swell) and by where its
pivot sits, not by a resweep.
"""

import numpy as np

from anatomy import (GLANS_SEMI, GLANS_SWELL, GLANS_NECK,
                     GLANS_NECK_IN)
from jsmath import CatmullRom, sphere_grid, sphere_faces, lerp
from geom import tube_geo
from detail import (mulberry, vessels, cord_tint, groove, teardrop)
from dims import DIMS, BODY_GROOVE_PHASE, GENU


def _path_len(pts):
    pts = np.asarray(pts, dtype=np.float64)
    return float(np.sum(np.linalg.norm(np.diff(pts, axis=0), axis=1)))


def _rot_about_genu(verts, deg):
    """The stand rotation: about the genu, which stays anchored at the
    symphysis, so all the travel is at the free end. Negative lifts it,
    as rotBuf() in the JS."""
    th = -np.deg2rad(deg)
    c, s = np.cos(th), np.sin(th)
    out = verts.copy()
    dy = verts[:, 1] - GENU['y']
    dz = verts[:, 2] - GENU['z']
    out[:, 1] = GENU['y'] + dy * c - dz * s
    out[:, 2] = GENU['z'] + dy * s + dz * c
    return out


def _rot_point_about_genu(pt, deg):
    """rotPivot() in the JS: the glans PIVOT swings about the genu too,
    not just the shaft. Leaving it where it was put the whole complex
    17.5 mm out, because stage10.html reads the glans origin to decide
    where the bore axis correction goes."""
    th = -np.deg2rad(deg)
    c, s = np.cos(th), np.sin(th)
    dy = pt[1] - GENU['y']
    dz = pt[2] - GENU['z']
    return np.array([pt[0], GENU['y'] + dy * c - dz * s,
                     GENU['z'] + dy * s + dz * c])


def _glans(rest_deg, stand_deg):
    """Ellipsoid on a pivot, with the relief the JS puts on it.

    Amplitudes are in UNIT-SPHERE units and the glans is ~4 mm, so
    0.030 is about 0.12 mm of relief. Kept that small on purpose: the
    bore clearance is only 0.5 mm.
    """
    gd = DIMS['glans']
    v = sphere_grid(96, 72)
    n = v / np.linalg.norm(v, axis=1)[:, None]
    t = np.arccos(np.clip(n[:, 1], -1.0, 1.0)) / np.pi
    a = np.arctan2(n[:, 2], n[:, 0])

    prof = lambda tt: np.maximum(1e-3, np.sin(np.pi * np.asarray(tt)))
    lob = mulberry(prof, np.pi, 0.030, 0.22, 41)
    vas = vessels(prof, np.pi, 0.016, 0.34, 43)
    d, _, _ = vas(t, a)
    v = v + n * (lob(t, a) + d)[:, None]

    # A neck at the proximal end, before the axes are applied, so it
    # scales with the glans instead of being a fixed millimetre amount.
    # Axis 2 is the shaft axis: centre is offset along it in the JS.
    zc = v[:, 2] / max(float(np.abs(v[:, 2]).max()), 1e-9)
    f = np.clip((-zc - GLANS_NECK) / (1.0 - GLANS_NECK), 0.0, 1.0)
    narrow = 1.0 - GLANS_NECK_IN * f * f
    v = v.copy()
    v[:, 0] *= narrow
    v[:, 1] *= narrow

    # The page's glans is a bullet: 4.0 x 4.0 x 4.8, longer than wide.
    # anatomy.py has the proportions the reference actually shows -
    # broader than long, flattened front to back. The relief amplitudes
    # above are NOT touched: they are sized against the bore clearance,
    # which has not changed.
    semi = np.array(GLANS_SEMI)
    swell = np.array(GLANS_SWELL)
    centre = np.array(gd['centre'], dtype=np.float64)
    centre = centre + np.array([0.0, 0.0, 8.0])     # glans.position in the JS

    def placed(scale, pivot, tilt_deg):
        p = v * (semi * scale)[None, :] + centre[None, :]
        th = -np.deg2rad(tilt_deg)
        c, s = np.cos(th), np.sin(th)
        y, z = p[:, 1].copy(), p[:, 2].copy()
        p[:, 1] = y * c - z * s
        p[:, 2] = y * s + z * c
        return p + np.asarray(pivot, dtype=np.float64)[None, :]

    rest = placed(np.ones(3),
                  _rot_point_about_genu(np.array(gd['pivot'], dtype=np.float64),
                                        rest_deg), rest_deg)
    erect = placed(swell,
                   _rot_point_about_genu(np.array(gd['pivotErect'], dtype=np.float64),
                                         stand_deg), stand_deg)
    white = np.ones((v.shape[0], 3))
    return rest, erect, sphere_faces(96, 72), white


def build_clitoris(rest_deg=0.0, stand_deg=0.0):
    parts = []

    rest, erect, faces, cols = _glans(rest_deg, stand_deg)
    parts.append({'name': 'Glans', 'group': 'Erectile', 'faces': faces,
                  'verts': rest, 'verts_erect': erect, 'colors': cols,
                  'grid': None})          # a sphere: already closed

    # ---- body, bending at the genu ----
    d = DIMS['body']

    def body(state):
        pts = d['pathErect'] if state else d['path']
        r0, r1 = d['r'][state]
        prof = lambda t: lerp(r0, r1, np.asarray(t, dtype=np.float64))
        ln = _path_len(pts)
        lob = mulberry(prof, ln, 0.55 if state else 0.42, 3.2, 23)
        vas = vessels(prof, ln, 0.34 if state else 0.26, 4.8, 37)
        grv = groove(1.7 if state else 1.2, 0.46, BODY_GROOVE_PHASE)

        def det(t, a):
            dd, _, _ = vas(t, a)
            return lob(t, a) + dd + grv(t, a)

        def col(t, a):
            _, k, art = vas(t, a)
            return cord_tint(k, art)

        return tube_geo(pts, prof, 130, 56, det, col)

    v0, f0, c0 = body(0)
    v1, _, _ = body(1)
    parts.append({'name': 'Body', 'group': 'Erectile', 'faces': f0,
                  'grid': (130, 56),
                  'verts': _rot_about_genu(v0, rest_deg),
                  'verts_erect': _rot_about_genu(v1, stand_deg),
                  'colors': c0})

    # ---- crura, mirrored ----
    d = DIMS['crus']
    ln = _path_len(d['path'])
    for i, sd in enumerate((1, -1)):
        path = [[sd * x, y, z] for x, y, z in d['path']]

        def crus(state, path=path):
            r0, r1 = d['r'][state]
            prof = lambda t: lerp(r0, r1, np.asarray(t, dtype=np.float64))
            # Cell and lobe size are the SAME in both states; only the
            # height changes. Engorgement fills the vessels that are
            # there, it does not lay down new ones.
            lob = mulberry(prof, ln, 0.70 if state else 0.55, 4.2, 17)
            vas = vessels(prof, ln, 0.46 if state else 0.34, 6.4, 29)

            def det(t, a):
                dd, _, _ = vas(t, a)
                return lob(t, a) + dd

            def col(t, a):
                _, k, art = vas(t, a)
                return cord_tint(k, art)

            return tube_geo(path, prof, 190, 64, det, col)

        v0, f0, c0 = crus(0)
        v1, _, _ = crus(1)
        parts.append({'name': 'Crus_%s' % ('L' if sd > 0 else 'R'),
                      'group': 'Erectile', 'faces': f0, 'grid': (190, 64),
                      'verts': v0, 'verts_erect': v1, 'colors': c0})

    # ---- vestibular bulbs ----
    d = DIMS['bulb']
    ln = _path_len(d['path'])
    for sd in (1, -1):
        path = [[sd * x, y, z] for x, y, z in d['path']]

        def bulb(state, path=path):
            prof = teardrop(d['rmax'][state], d['prof'][state])
            det = mulberry(prof, ln, 3.4 if state else 2.8,
                           3.2 if state else 2.7, 11)
            return tube_geo(path, prof, 170, 76, det, None)

        v0, f0, _ = bulb(0)
        v1, _, _ = bulb(1)
        parts.append({'name': 'Bulb_%s' % ('L' if sd > 0 else 'R'),
                      'group': 'Bulbs', 'faces': f0, 'grid': (170, 76),
                      'verts': v0, 'verts_erect': v1,
                      'colors': np.ones((v0.shape[0], 3))})

    return parts
