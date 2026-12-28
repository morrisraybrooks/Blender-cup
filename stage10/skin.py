"""skin.py - the grid the skin sheet is built on.

The sheet used to be a flat plane with the cup's aperture cut out of
it. It is not any more: skin covers the organs, so the sheet is whole
and its height is draped over what lies underneath (see drape.py).
What is left here is where the sheet sits and how finely it is divided.

WHERE IT SITS, MEASURED

Shell.stl is a closed solid, so there is no open rim to read. What
there is, is a flat band of faces pointing away from the body: 936 of
them, 621 mm2 in all, lying at z = -1.725 in the cup's own
coordinates. That band IS the contact face, so the grid goes on it.
Measured at build time, so a new Shell moves the skin with it.
"""

import numpy as np

CELL = 1.5          # mm, the sheet's quad size
MARGIN = 45.0       # mm of body beyond the cup's footprint


def _triangles(verts, faces):
    tris = []
    for f in faces:
        for k in range(1, len(f) - 1):
            tris.append((f[0], f[k], f[k + 1]))
    return np.array(tris)


def rim_plane(verts, faces, tol=0.6):
    """The z of the shell's flat, body-facing contact band."""
    v = np.asarray(verts, dtype=np.float64)
    tris = _triangles(verts, faces)
    a, b, c = v[tris[:, 0]], v[tris[:, 1]], v[tris[:, 2]]
    n = np.cross(b - a, c - a)
    ln = np.linalg.norm(n, axis=1)
    keep = ln > 1e-12
    n[keep] /= ln[keep][:, None]
    facing = n[:, 2] < -0.95
    if not facing.any():
        raise RuntimeError('no body-facing faces in the shell')
    cen = (a + b + c) / 3.0
    z = cen[facing, 2].min()
    band = facing & (np.abs(cen[:, 2] - z) < tol)
    area = float(np.sum(0.5 * ln[band]))
    return float(z), int(band.sum()), area


def grid(verts):
    """The sheet's grid, covering the cup's footprint plus a margin."""
    v = np.asarray(verts, dtype=np.float64)
    lo = v[:, :2].min(axis=0) - MARGIN
    hi = v[:, :2].max(axis=0) + MARGIN
    nx = int(np.ceil((hi[0] - lo[0]) / CELL)) + 1
    ny = int(np.ceil((hi[1] - lo[1]) / CELL)) + 1
    gx = lo[0] + np.arange(nx) * CELL
    gy = lo[1] + np.arange(ny) * CELL
    return gx, gy


def mesh_from(gx, gy, z):
    """Grid heights to verts and quads."""
    X, Y = np.meshgrid(gx, gy)
    verts = np.stack([X.ravel(), Y.ravel(), z.ravel()], axis=1)
    nx, ny = len(gx), len(gy)
    faces = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            faces.append((a, a + 1, a + nx + 1, a + nx))
    return verts, faces
