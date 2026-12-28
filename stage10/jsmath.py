"""jsmath.py - the pieces of three.js this port stands on, in numpy.

Nothing here is a Blender idea. It is three.js arithmetic, reproduced
closely enough that the Blender mesh can be checked vertex-for-vertex
against the browser's, which is the only way to know the port is right
rather than merely plausible.

Three things had to be matched exactly:

1. hash2. The JS multiplies int32 by 1274126177 as a DOUBLE and then
   truncates, so products above 2**53 lose low bits. Doing it in exact
   integer arithmetic gives different noise - the same shapes with
   different lumps on them. to_int32 reproduces ECMAScript ToInt32 on
   the rounded double, so the lumps land where they land in Chrome.

2. CatmullRomCurve3, centripetal, tension 0.5, open. Not a Blender
   curve: Blender's Bezier and NURBS do not pass through the control
   points the same way, and DIMS is a list of points the shape is
   meant to pass through.

3. computeFrenetFrames, including TubeGeometry's `cos = -cos(v)`.
   Get that sign wrong and every section is mirrored - which reads as
   detail in the wrong place rather than as an obvious break.
"""

import numpy as np

TWO32 = 4294967296.0


def to_int32(x):
    """ECMAScript ToInt32 of a float64 array."""
    x = np.trunc(np.asarray(x, dtype=np.float64))
    x = np.fmod(x, TWO32)
    x = np.where(x >= 2147483648.0, x - TWO32, x)
    x = np.where(x < -2147483648.0, x + TWO32, x)
    return x


def hash2(i, j, seed):
    """The JS hash2, value in [0, 1). i, j may be arrays."""
    i = np.asarray(i, dtype=np.float64)
    j = np.asarray(j, dtype=np.float64)
    h = to_int32(i * 374761393.0 + j * 668265263.0 + float(seed) * 2246822519.0)
    hi = h.astype(np.int64)
    shifted = (hi >> 13).astype(np.float64)        # arithmetic shift, as JS
    h = to_int32(np.bitwise_xor(hi, shifted.astype(np.int64)).astype(np.float64)
                 * 1274126177.0)
    hi = h.astype(np.int64)
    out = np.bitwise_xor(hi, hi >> 16).astype(np.int64)
    out = np.where(out < 0, out + 4294967296, out).astype(np.float64)
    return out / 4294967295.0


def lerp(a, b, t):
    return a + (b - a) * t


def clamp01(x):
    return np.clip(x, 0.0, 1.0)


class CatmullRom:
    """three.js CatmullRomCurve3: centripetal, open, tension 0.5."""

    ARC_DIVISIONS = 200

    def __init__(self, points):
        self.p = [np.asarray(q, dtype=np.float64) for q in points]
        self._lengths = None

    # --- the spline itself ---
    def get_point(self, t):
        pts = self.p
        l = len(pts)
        p = (l - 1) * t
        ip = int(np.floor(p))
        weight = p - ip
        if weight == 0.0 and ip == l - 1:
            ip = l - 2
            weight = 1.0
        p0 = pts[ip - 1] if ip > 0 else 2.0 * pts[0] - pts[1]
        p1 = pts[ip]
        p2 = pts[ip + 1]
        p3 = pts[ip + 2] if ip + 2 < l else 2.0 * pts[l - 1] - pts[l - 2]

        pw = 0.25                                    # centripetal
        dt0 = float(np.sum((p0 - p1) ** 2)) ** pw
        dt1 = float(np.sum((p1 - p2) ** 2)) ** pw
        dt2 = float(np.sum((p2 - p3) ** 2)) ** pw
        if dt1 < 1e-4:
            dt1 = 1.0
        if dt0 < 1e-4:
            dt0 = dt1
        if dt2 < 1e-4:
            dt2 = dt1

        t1 = (p1 - p0) / dt0 - (p2 - p0) / (dt0 + dt1) + (p2 - p1) / dt1
        t2 = (p2 - p1) / dt1 - (p3 - p1) / (dt1 + dt2) + (p3 - p2) / dt2
        t1 = t1 * dt1
        t2 = t2 * dt1

        c0 = p1
        c1 = t1
        c2 = -3.0 * p1 + 3.0 * p2 - 2.0 * t1 - t2
        c3 = 2.0 * p1 - 2.0 * p2 + t1 + t2
        w = weight
        return c0 + c1 * w + c2 * w * w + c3 * w * w * w

    # --- arc length reparameterisation ---
    def lengths(self):
        if self._lengths is None:
            n = self.ARC_DIVISIONS
            last = self.get_point(0.0)
            out = [0.0]
            total = 0.0
            for i in range(1, n + 1):
                cur = self.get_point(i / n)
                total += float(np.linalg.norm(cur - last))
                out.append(total)
                last = cur
            self._lengths = np.array(out)
        return self._lengths

    def u_to_t(self, u):
        arcs = self.lengths()
        target = u * arcs[-1]
        i = int(np.searchsorted(arcs, target, side='left'))
        if i >= len(arcs):
            i = len(arcs) - 1
        if arcs[i] == target:
            return i / (len(arcs) - 1)
        before = arcs[i - 1]
        after = arcs[i]
        seg = after - before
        frac = (target - before) / seg if seg else 0.0
        return (i - 1 + frac) / (len(arcs) - 1)

    def get_point_at(self, u):
        return self.get_point(self.u_to_t(u))

    def get_tangent_at(self, u):
        t = self.u_to_t(u)
        d = 1e-4
        t1 = max(0.0, t - d)
        t2 = min(1.0, t + d)
        v = self.get_point(t2) - self.get_point(t1)
        n = np.linalg.norm(v)
        return v / n if n else v


def frenet_frames(curve, segments):
    """three.js Curve.computeFrenetFrames, open curve."""
    tangents = [curve.get_tangent_at(i / segments) for i in range(segments + 1)]
    tangents = [t / (np.linalg.norm(t) or 1.0) for t in tangents]

    t0 = tangents[0]
    # three.js tests x, then y, then z with <=, so a TIE goes to the
    # LAST axis. Not a nicety: the bulb path's first tangent has
    # |x| == |z| exactly, so picking the first instead rotated the
    # whole bulb about its own axis and put every lobe 10 mm out,
    # while its station centres and ring radii still matched.
    mn = float('inf')
    normal = np.zeros(3)
    for k in range(3):
        if abs(t0[k]) <= mn:
            mn = abs(t0[k])
            normal[:] = 0.0
            normal[k] = 1.0
    vec = np.cross(t0, normal)
    vec = vec / (np.linalg.norm(vec) or 1.0)

    normals = [np.cross(t0, vec)]
    binormals = [np.cross(t0, normals[0])]
    for i in range(1, segments + 1):
        n = normals[i - 1].copy()
        v = np.cross(tangents[i - 1], tangents[i])
        if np.linalg.norm(v) > np.finfo(float).eps:
            v = v / np.linalg.norm(v)
            dot = float(np.clip(np.dot(tangents[i - 1], tangents[i]), -1.0, 1.0))
            n = _axis_angle(n, v, np.arccos(dot))
        normals.append(n)
        binormals.append(np.cross(tangents[i], n))
    return np.array(tangents), np.array(normals), np.array(binormals)


def _axis_angle(v, axis, angle):
    """Vector3.applyAxisAngle via quaternion, as three.js does it."""
    half = angle / 2.0
    s = np.sin(half)
    q = np.array([axis[0] * s, axis[1] * s, axis[2] * s, np.cos(half)])
    x, y, z = v
    qx, qy, qz, qw = q
    ix = qw * x + qy * z - qz * y
    iy = qw * y + qz * x - qx * z
    iz = qw * z + qx * y - qy * x
    iw = -qx * x - qy * y - qz * z
    return np.array([
        ix * qw + iw * -qx + iy * -qz - iz * -qy,
        iy * qw + iw * -qy + iz * -qx - ix * -qz,
        iz * qw + iw * -qz + ix * -qy - iy * -qx,
    ])


def tube_grid(curve, segments, radial):
    """Positions and per-vertex unit normals of THREE.TubeGeometry(radius 1).

    Returned in the same vertex order as three.js: station by station,
    radial+1 vertices each, the last repeating the first.
    """
    _, N, B = frenet_frames(curve, segments)
    P = np.array([curve.get_point_at(i / segments) for i in range(segments + 1)])
    v = np.arange(radial + 1) / radial * 2.0 * np.pi
    sin = np.sin(v)
    cos = -np.cos(v)                     # three.js TubeGeometry sign
    nrm = (cos[None, :, None] * N[:, None, :] + sin[None, :, None] * B[:, None, :])
    pos = P[:, None, :] + nrm
    return pos.reshape(-1, 3), nrm.reshape(-1, 3)


def tube_faces(segments, radial):
    """Quad faces over a (segments+1) x (radial+1) vertex grid."""
    f = []
    w = radial + 1
    for i in range(segments):
        for j in range(radial):
            a = i * w + j
            b = (i + 1) * w + j
            f.append((a, b, b + 1, a + 1))
    return f


def sphere_grid(width_segments, height_segments):
    """THREE.SphereGeometry(1, w, h) positions, in three.js vertex order."""
    verts = []
    for iy in range(height_segments + 1):
        vv = iy / height_segments
        for ix in range(width_segments + 1):
            u = ix / width_segments
            x = -np.cos(u * 2 * np.pi) * np.sin(vv * np.pi)
            y = np.cos(vv * np.pi)
            z = np.sin(u * 2 * np.pi) * np.sin(vv * np.pi)
            verts.append((x, y, z))
    return np.array(verts)


def sphere_faces(width_segments, height_segments):
    f = []
    w = width_segments + 1
    for iy in range(height_segments):
        for ix in range(width_segments):
            a = iy * w + ix + 1
            b = iy * w + ix
            c = (iy + 1) * w + ix
            d = (iy + 1) * w + ix + 1
            if iy == 0:
                f.append((a, c, d))
            elif iy == height_segments - 1:
                f.append((a, b, c))
            else:
                f.append((a, b, c, d))
    return f
