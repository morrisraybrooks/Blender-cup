"""geom.py - the two sweeps the model is built from.

tube_geo     round tube on Frenet frames, the clitoral complex's parts
tube_framed  tube framed on the BORE, the labia

They are separate in the JS for a reason worth keeping: a Frenet frame
twists with the curve's torsion, which is invisible on a round tube and
fatal on a flat fold - the width ends up pointing wherever the torsion
left it. tube_framed builds its frame from the bore axis instead, so
width is tangential and thickness radial by construction.
"""

import numpy as np

from jsmath import CatmullRom, tube_grid, tube_faces, clamp01, lerp

PHI_MAX = 1.15          # about 66 degrees each side, as in the JS


def tube_geo(points, radius_at, seg=72, radial=22, detail=None, color_at=None):
    """THREE.TubeGeometry with the radius profile and relief applied
    along the per-vertex normal, exactly as tubeGeo() in the JS."""
    curve = CatmullRom(points)
    pos, nrm = tube_grid(curve, seg, radial)
    n = pos.shape[0]
    idx = np.arange(n)
    t = np.floor(idx / (radial + 1)) / seg
    a = (idx % (radial + 1)) / radial * np.pi * 2

    r = np.asarray(radius_at(t), dtype=np.float64)
    if detail is not None:
        r = r + detail(t, a)
    pos = pos + nrm * (r - 1.0)[:, None]

    cols = color_at(t, a) if color_at is not None else None
    return pos, tube_faces(seg, radial), cols


def tube_framed(points, seg, radial, section_fn, axis_pt, axis_dir,
                wrap_at=None, t_map=None):
    """The bore-framed sweep. section_fn(t, a, dir) -> radius in mm.

    `t_map` separates WHERE THE TISSUE IS from WHICH TISSUE IT IS.

    Without it the station parameter does both jobs: it picks the point
    on the curve and it indexes the cross-section. That is fine for a
    fold that only ever sits in one place, and wrong for a hood, which
    slides back over itself while remaining the same tissue.

    Given `t_map`, the curve is sampled at `t_map(t)` while the section
    is still evaluated at `t`. So the prepuce compresses back along the
    path carrying its own taper, ruffle and rugae with it, rather than
    being re-tapered to whatever the new position would have had.
    """
    curve = CatmullRom(points)
    axis_pt = np.asarray(axis_pt, dtype=np.float64)
    axis_dir = np.asarray(axis_dir, dtype=np.float64)

    n_st = seg + 1
    n_rad = radial + 1
    P = np.empty((n_st, 3))
    R = np.empty((n_st, 3))
    W = np.empty((n_st, 3))
    U = np.empty((n_st, 3))
    r0 = np.empty(n_st)
    along = np.empty(n_st)

    for s in range(n_st):
        t = s / seg                      # material: which tissue this is
        tc = float(t_map(t)) if t_map else t   # where it now sits
        p = curve.get_point_at(tc)
        tn = curve.get_tangent_at(tc)
        tn = tn / (np.linalg.norm(tn) or 1.0)
        tmp = p - axis_pt
        tmp = tmp - axis_dir * np.dot(tmp, axis_dir)
        if np.dot(tmp, tmp) < 1e-8:
            tmp = np.array([1.0, 0.0, 0.0])
        rr = np.linalg.norm(tmp)
        u = tmp / (rr or 1.0)
        r = tmp / (np.linalg.norm(tmp) or 1.0)
        r = r - tn * np.dot(r, tn)
        if np.dot(r, r) < 1e-8:
            r = np.array([0.0, 0.0, 1.0])
        r = r / np.linalg.norm(r)
        w = np.cross(tn, r)
        w = w / (np.linalg.norm(w) or 1.0)
        P[s] = p
        R[s] = r
        W[s] = w
        U[s] = u
        r0[s] = rr
        along[s] = np.dot(p - axis_pt, axis_dir)

    t_grid = (np.arange(n_st) / seg)[:, None] * np.ones((1, n_rad))
    a_grid = np.ones((n_st, 1)) * (np.arange(n_rad) / radial * np.pi * 2)[None, :]
    ca = np.cos(a_grid)
    sa = np.sin(a_grid)

    direction = (W[:, None, :] * ca[:, :, None] + R[:, None, :] * sa[:, :, None])

    try:
        r = section_fn(t_grid, a_grid, direction)
    except TypeError:
        r = section_fn(t_grid, a_grid)
    r = np.asarray(r, dtype=np.float64).reshape(n_st, n_rad)

    x = ca * r
    y = sa * r

    flat = (P[:, None, :] + W[:, None, :] * x[:, :, None]
            + R[:, None, :] * y[:, :, None])

    if wrap_at is None:
        out = flat
    else:
        wrap = np.clip(np.array([wrap_at(P[s]) for s in range(n_st)]), 0.0, 1.0)
        r0s = r0[:, None]
        # Width read as ARC LENGTH around the bore, not as a straight
        # offset: tissue held against a curved wall follows the curve.
        phi = (x / np.maximum(r0s, 1e-9)) * wrap[:, None]
        extra = np.zeros_like(phi)
        over = np.abs(phi) > PHI_MAX
        sgn = np.where(phi < 0, -1.0, 1.0)
        extra = np.where(over, (np.abs(phi) - PHI_MAX) * r0s * sgn, 0.0)
        phi = np.where(over, PHI_MAX * sgn, phi)
        cf = np.cos(phi)
        sf = np.sin(phi)
        cr2 = np.cross(np.broadcast_to(axis_dir, U.shape), U)
        rad = r0s + y
        f = ((U[:, None, :] * cf[:, :, None] + cr2[:, None, :] * sf[:, :, None])
             * rad[:, :, None]
             + (-U[:, None, :] * sf[:, :, None] + cr2[:, None, :] * cf[:, :, None])
             * extra[:, :, None])
        wpos = (axis_pt[None, None, :]
                + axis_dir[None, None, :] * along[:, None, None] + f)
        live = (wrap[:, None] > 1e-3) & (r0s > 1e-3)
        blend = np.where(live, wrap[:, None], 0.0)[:, :, None]
        out = np.where(live[:, :, None], flat + (wpos - flat) * blend, flat)

    return out.reshape(-1, 3), tube_faces(seg, radial)


def cap_ends(verts, verts_erect, faces, seg, radial):
    """Close the two open ends of a swept tube.

    THREE.TubeGeometry is open at both ends and the page never minded:
    on screen you are looking at the outside. A mesh with two holes in
    it is not a solid, so it cannot be printed, measured for volume, or
    booleaned reliably.

    The caps are added AFTER the swept vertices, so indices 0..N-1 are
    untouched and the comparison against the page still lines up
    vertex for vertex.

    The seam column (j = radial) repeats the first, so the fan is built
    over j = 0..radial-1 only - including the duplicate would put two
    coincident triangles on every cap.
    """
    verts = np.asarray(verts, dtype=np.float64)
    verts_erect = np.asarray(verts_erect, dtype=np.float64)
    w = radial + 1
    out_v = [verts]
    out_e = [verts_erect]
    out_f = list(faces)
    n = len(verts)

    for end, station in (('start', 0), ('end', seg)):
        ring = [station * w + j for j in range(radial)]
        centre = verts[ring].mean(axis=0)
        centre_e = verts_erect[ring].mean(axis=0)
        out_v.append(centre[None, :])
        out_e.append(centre_e[None, :])
        c = n
        n += 1
        for k in range(radial):
            a = ring[k]
            b = ring[(k + 1) % radial]
            # wound so the cap faces out of the tube at each end
            out_f.append((c, a, b) if station == 0 else (c, b, a))

    return (np.concatenate(out_v), np.concatenate(out_e), out_f, 2)


def weld(verts, verts_erect, faces, tol=1e-4):
    """Merge vertices that sit on top of each other.

    Capping the ends was not enough to make a solid, and the boundary
    count said so: a crus still had 384 open edges after two caps that
    could only account for a handful.

    The reason is in the sweep itself. tube_grid emits radial+1 columns
    where the last REPEATS the first - the seam - as separate vertices
    at the same place, so the tube never actually joins up. The sphere
    does the same at its poles, where 97 vertices share one point.
    three.js does not care: it is drawing, not measuring.

    Both states are welded with the SAME mapping, taken from the
    resting positions, so the shape key stays in step.
    """
    verts = np.asarray(verts, dtype=np.float64)
    verts_erect = np.asarray(verts_erect, dtype=np.float64)
    key = np.round(verts / tol).astype(np.int64)
    _u, first, inverse = np.unique(key, axis=0, return_index=True,
                                   return_inverse=True)
    order = np.argsort(first)                  # keep the original order
    rank = np.empty(len(order), dtype=np.int64)
    rank[order] = np.arange(len(order))
    remap = rank[inverse.ravel()]

    keep = first[order]
    new_v = verts[keep]
    new_e = verts_erect[keep]

    new_f = []
    for f in faces:
        idx = [int(remap[i]) for i in f]
        out = [idx[0]]
        for k in idx[1:]:
            if k != out[-1]:
                out.append(k)
        if len(out) > 2 and out[0] == out[-1]:
            out.pop()
        if len(out) >= 3:
            new_f.append(tuple(out))
    return new_v, new_e, new_f, remap


def cap_states(states, faces, seg, radial):
    """cap_ends for a whole family of states at once.

    The minora are built over a grid of engorgement x retraction, so
    there are ten vertex arrays sharing one topology rather than two.
    Capping them one pair at a time would work but would recompute the
    same face list ten times and invite the two halves to drift; this
    takes the faces once and gives every state the cap centre computed
    from ITS OWN ring, which is the only part that differs.

    `states` is a dict; the return is a new dict with the same keys.
    """
    keys = list(states)
    out = {}
    new_faces = None
    added = 0
    for k in keys:
        v, _e, f, n = cap_ends(states[k], states[k], faces, seg, radial)
        out[k] = v
        new_faces, added = f, n
    return out, new_faces, added


def weld_states(states, faces, basis_key, tol=1e-4):
    """weld for a whole family of states, under ONE mapping.

    The mapping is taken from `basis_key` and applied to every state.
    Welding each state on its own would be a quiet disaster: two states
    can round differently at the seam, give different vertex counts,
    and produce shape keys that no longer correspond vertex for vertex
    with the mesh they belong to.
    """
    base = np.asarray(states[basis_key], dtype=np.float64)
    key = np.round(base / tol).astype(np.int64)
    _u, first, inverse = np.unique(key, axis=0, return_index=True,
                                   return_inverse=True)
    order = np.argsort(first)
    rank = np.empty(len(order), dtype=np.int64)
    rank[order] = np.arange(len(order))
    remap = rank[inverse.ravel()]
    keep = first[order]

    new_f = []
    for f in faces:
        idx = [int(remap[i]) for i in f]
        out = [idx[0]]
        for k in idx[1:]:
            if k != out[-1]:
                out.append(k)
        if len(out) > 2 and out[0] == out[-1]:
            out.pop()
        if len(out) >= 3:
            new_f.append(tuple(out))

    return ({k: np.asarray(v, dtype=np.float64)[keep] for k, v in states.items()},
            new_f, remap)
