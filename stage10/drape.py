"""drape.py - the skin as a surface, not a plane with a hole in it.

The sheet covers the organs and has two states of its own, so it gets
the same `engorged` shape key everything else has.

REST. Skin lies on the body and drapes over what is under it: the
plane's rim height, or the top of the tissue beneath, whichever is
higher. Inside the bore that tissue is the glans and the minora, so
the sheet follows them up rather than capping flat across them.

WHAT THE SHEET COVERS, AND WHAT IT CANNOT.

It is a height field, so it can cover what lies under it and never the
SIDES of anything. That is the right shape for the deep structures -
crura, bulbs, corpus - which lie under the skin and are covered.

It is the wrong shape for the glans and the labia minora, and they do
not need it: inside the bore those ARE the exposed surface, skin and
mucosa already, drawn up into the cylinder. The sheet meets them at
the bore mouth and stops. The labia majora are likewise skin in their
own right, not something skin covers.

So inside the bore the ceiling is not applied at all: the sheet simply
follows the tissue. Outside it, the tissue wins over the ceiling where
the two disagree, and the disagreement is counted rather than hidden -
clipping the sheet to the cup first was quietly pushing it 13.6 mm
BELOW the corpus and 4.4 mm below the crura.

ENGORGED. Vacuum draws the tissue up until it fills the cup, so the
sheet goes to the cavity ceiling, less a small gap - EXCEPT inside the
clitoral cylinder, which is left exactly as it is at rest. Pulling the
skin up the bore the way it fills the chamber would mean putting the
full vacuum on the clitoris, and that hurts. The cylinder is the one
place the fill stops.

Everything is measured by ray, not assumed:
  - the cavity ceiling is the first thing a ray hits going up from the
    rim plane; no hit means there is no cup overhead, so the skin stays
    flat there
  - a hit at zero distance means the ray started under the rim band
    itself, which is contact, so the skin stays flat there too
  - the bore is where a ray upward gets INSIDE the cylinder, which is
    not the same as meeting it: the mouth rim is cylinder too, and the
    skin is allowed up to that

Shell.stl and Chamber.stl are byte-identical, incidentally - the page
draws one mesh twice in two colours - so the cavity is the inside of
the shell and there is no separate chamber volume to fill.
"""

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

GAP = 0.3           # mm held off the cup's inner wall
SKIN_LIFT = 0.25    # mm of skin thickness over the tissue it covers
SMOOTH_PASSES = 4   # skin is not shrink-wrap; it bridges small gaps
RAY_TOP = 400.0     # mm, well above anything in the cup
# Extra relaxation where the sheet leaves the rim. Measured both ways:
# a 6-cell band and 30 passes smoothed the cliff but slackened the fill
# with it, taking the median gap under the cup from 0.57 mm to 1.70 mm,
# because most of the filled region was inside the band. Narrow and
# fewer gets the same edge for a fill that still touches.
EDGE_PASSES = 14
EDGE_BAND = 3       # cells either side of that transition

# THE SILHOUETTE WHERE THE SHEET LEAVES THE TISSUE.
#
# A second, separate scallop, and the one that actually showed in the
# render. The labia reach out past the cup - check_skin counts 450 of
# 1070 minora points with no cup above them - so beyond the rim the
# sheet is draped over bare tissue, and _lift_over_vertices raises a
# cell the moment any tissue vertex lands in it. At 1.5 mm that makes
# the silhouette a staircase.
#
# Relaxed only where there is NO cup above, so the fill inside the cup
# is not touched at all, and clamped from below by the tissue, so it
# cannot uncover anything however many passes it runs.
SKIRT_PASSES = 60
SKIRT_BAND = 6

# THE BODY BEYOND THE CUP.
#
# INVENTED, and the only invented shape in the file. Everything else
# here is measured off Shell.stl or off the tissue. Away from the cup
# the body falls away - the mons is a curved pad, not a table - but
# nothing in this project measures it, so it is a cosine falling MONS_DROP
# over MONS_RUN millimetres, starting at the cup's footprint. Change the
# two numbers, or replace the function, when there is a measurement to
# replace them with. Nothing depends on it: the fit, the fill and the
# coverage are all inside the cup.
MONS_DROP = 14.0    # mm the surface falls, away from the cup
MONS_RUN = 55.0     # mm it takes to fall


def bvh_from(verts, faces):
    vs = [Vector(v) for v in np.asarray(verts, dtype=np.float64)]
    fs = [tuple(int(i) for i in f) for f in faces]
    return BVHTree.FromPolygons(vs, fs, all_triangles=False, epsilon=0.0)


def _first_up(bvh, x, y, z0):
    """z of the first surface above (x, y, z0), and its distance."""
    hit = bvh.ray_cast(Vector((x, y, z0)), Vector((0.0, 0.0, 1.0)))
    if hit[0] is None:
        return None, None
    return hit[0].z, hit[3]


def _first_down(bvh, x, y):
    hit = bvh.ray_cast(Vector((x, y, RAY_TOP)), Vector((0.0, 0.0, -1.0)))
    if hit[0] is None:
        return None
    return hit[0].z


def _distance_cells(mask):
    """Rough distance, in cells, from the True region - a few dilations
    rather than an exact transform, which is all the falloff needs."""
    d = np.full(mask.shape, np.inf)
    d[mask] = 0.0
    cur = mask.copy()
    for step in range(1, 120):
        nxt = _dilate(cur)
        new = nxt & ~cur
        if not new.any():
            break
        d[new] = step
        cur = nxt
    return d


def _dilate(m):
    d = m.copy()
    d[1:, :] |= m[:-1, :]
    d[:-1, :] |= m[1:, :]
    d[:, 1:] |= m[:, :-1]
    d[:, :-1] |= m[:, 1:]
    return d


def _lift_over_vertices(grid_x, grid_y, top, pts):
    """Raise the grid so it clears every tissue vertex, not just the
    ones a ray happens to find.

    Rays are cast at grid points, 1.5 mm apart. The corpus beside the
    glans is a near-vertical wall: at one grid point the top of the
    tissue read 21.4 mm while the surface 0.6 mm away stood at 26.7,
    so 379 vertices of the deep structures sat proud of their own skin
    and no amount of changing the assembly rules moved the number.

    Sampling cannot fix that in general - any grid has a gap. So the
    tissue vertices themselves raise the four corners of the cell they
    fall in, which makes coverage a property of the construction
    instead of something to hope the resolution is fine enough for.
    """
    cell = grid_x[1] - grid_x[0]
    fx = (pts[:, 0] - grid_x[0]) / cell
    fy = (pts[:, 1] - grid_y[0]) / cell
    i0 = np.floor(fx).astype(np.int64)
    j0 = np.floor(fy).astype(np.int64)
    ok = (i0 >= 0) & (j0 >= 0) & (i0 < len(grid_x) - 1) & (j0 < len(grid_y) - 1)
    i0, j0, z = i0[ok], j0[ok], pts[ok, 2]
    for dj in (0, 1):
        for di in (0, 1):
            np.maximum.at(top, (j0 + dj, i0 + di), z)
    return top


def _smooth_grid(z, fixed, passes, floor, ceil):
    """A few Laplacian passes, with the constraints put back after each.

    Without this the sheet is a shrink-wrap: it dives into every gap
    between the crura and the bulbs and reads as cling film. Skin
    bridges gaps of a few millimetres instead of entering them.
    """
    for _ in range(passes):
        s = z.copy()
        acc = np.zeros_like(z)
        cnt = np.zeros_like(z)
        for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sh = np.roll(np.roll(s, dj, axis=0), di, axis=1)
            acc += sh
            cnt += 1.0
        z = np.where(fixed, z, 0.5 * z + 0.5 * acc / cnt)
        z = np.maximum(z, floor)
        z = np.minimum(z, ceil)
    return z


def _merge(a, b):
    av, af = a
    bv, bf = b
    off = len(av)
    return (np.concatenate([np.asarray(av, dtype=np.float64),
                            np.asarray(bv, dtype=np.float64)]),
            [tuple(int(i) for i in f) for f in af]
            + [tuple(int(i) + off for i in f) for f in bf])


def drape(grid_x, grid_y, rim_z, shell, cylinder, tissue_rest, tissue_erect,
          draw_ins=(None,)):
    """Both states of the sheet, on the same grid.

    shell / cylinder / tissue_* are (verts, faces) in the CUP's frame.
    Returns (z_rest, z_erect, report).
    """
    # The ceiling is the whole cup, not just the shell: the cylinder
    # hangs down into the chamber, and a sheet filled against the shell
    # alone would rise straight through its outer wall.
    bvh_cup = bvh_from(*_merge(shell, cylinder))
    bvh_cyl = bvh_from(*cylinder)
    cyl_mouth = float(np.asarray(cylinder[0], dtype=np.float64)[:, 2].min())
    bvh_rest = bvh_from(*tissue_rest)
    bvh_erect = bvh_from(*tissue_erect)

    ny, nx = len(grid_y), len(grid_x)
    ceiling = np.full((ny, nx), np.inf)
    under_rim = np.zeros((ny, nx), dtype=bool)
    no_cup = np.zeros((ny, nx), dtype=bool)
    in_cyl = np.zeros((ny, nx), dtype=bool)
    under_cyl = np.zeros((ny, nx), dtype=bool)
    top_rest = np.full((ny, nx), -np.inf)
    top_erect = np.full((ny, nx), -np.inf)

    z0 = rim_z + 1e-3
    for j, y in enumerate(grid_y):
        for i, x in enumerate(grid_x):
            zc, dist = _first_up(bvh_cup, x, y, z0)
            if zc is None:
                no_cup[j, i] = True
            elif dist is not None and dist < 0.25:
                under_rim[j, i] = True          # the rim is sitting on us
            else:
                ceiling[j, i] = zc - GAP
            zcy, _d = _first_up(bvh_cyl, x, y, z0)
            if zcy is not None:
                # Anywhere under the cylinder, mouth rim included: the
                # bore is the sheet's business only as far as its mouth.
                under_cyl[j, i] = True
                # Inside the bore proper: a ray that meets the mouth rim
                # stops at the mouth plane, one that goes up the bore
                # travels on to the dome.
                if zcy > cyl_mouth + 2.0:
                    in_cyl[j, i] = True
            tr = _first_down(bvh_rest, x, y)
            if tr is not None:
                top_rest[j, i] = tr + SKIN_LIFT
            te = _first_down(bvh_erect, x, y)
            if te is not None:
                top_erect[j, i] = te + SKIN_LIFT

    # Only the rim band is pinned: that is where the cup presses on the
    # body. Pinning the whole outside as well held the sheet flat over
    # the crura where they run past the cup, leaving 317 of their
    # vertices standing up to 4.4 mm proud of their own skin.
    top_rest = _lift_over_vertices(grid_x, grid_y, top_rest,
                                   np.asarray(tissue_rest[0], dtype=np.float64))
    top_erect = _lift_over_vertices(grid_x, grid_y, top_erect,
                                    np.asarray(tissue_erect[0], dtype=np.float64))

    # The bore's edge belongs to the bore. Without this one cell of
    # slack, the cells just outside the cylinder's footprint take the
    # mouth plate as their ceiling while the tissue beside them runs
    # 24 mm up the bore, and the result is counted as the cup pressing
    # into tissue when it is only where the grid cut the footprint.
    under_cyl = _dilate(under_cyl)
    flat = under_rim
    free = under_cyl | no_cup             # nothing overhead to clamp to

    floor_rest = np.maximum(rim_z, top_rest)
    floor_erect = np.maximum(rim_z, top_erect)
    ceil = np.where(np.isfinite(ceiling), ceiling, rim_z + 200.0)
    ceil = np.where(free, rim_z + 200.0, ceil)

    # How often the tissue is nearer the cup than the sheet's own
    # thickness and clearance allow. Reported, never silently clipped.
    squeeze_rest = np.where(~free, floor_rest - ceil, -np.inf)
    squeeze_erect = np.where(~free, floor_erect - ceil, -np.inf)
    # The rim band is contact: tissue standing above it there is the cup
    # pressing into the body, which is worth a number of its own.
    rim_press = np.where(under_rim, floor_rest - rim_z, -np.inf)

    # COVERAGE IS STRUCTURAL, NOT HOPED FOR.
    #
    # Whatever else decides the height - the rim, the cavity ceiling,
    # the fill - the sheet is never put BELOW the tissue under it. Both
    # of the earlier rules did exactly that in places and the coverage
    # check found them: pinning the rim band held the sheet flat while
    # the crura ran 10 mm above it, and clamping to the ceiling pushed
    # it under the corpus. Where the model now has to choose between
    # covering the tissue and respecting the cup, it covers the tissue
    # and the disagreement is COUNTED below, because a cup pressing
    # into tissue is a fit result, not a rendering decision.
    base_rest = np.full_like(floor_rest, rim_z)
    z_rest = np.maximum(base_rest, floor_rest)
    z_rest = np.minimum(z_rest, np.maximum(ceil, floor_rest))

    # THE EDGE WHERE THE SHEET LEAVES THE RIM.
    #
    # Filled cells sit at the cavity ceiling and pinned cells sit on the
    # rim plane, so the step between them is a one-cell cliff and the
    # rasterised boundary made it a scalloped one. Four general passes
    # cannot soften a 40 mm step. These passes work only in a band
    # either side of the transition, under the same floor constraint,
    # so the climb is spread over about 9 mm instead of 1.5.
    edge = _dilate(_distance_cells(flat) <= EDGE_BAND) & ~flat
    big = rim_z + 1e4

    def skirt(z, floor):
        """The silhouette where the sheet comes off bare tissue,
        outside the cup. Clamped from below by the tissue itself."""
        raised = z > rim_z + 0.1
        band = (_distance_cells(raised) <= SKIRT_BAND) | \
               (_distance_cells(~raised) <= SKIRT_BAND)
        band &= no_cup
        return _smooth_grid(z, ~band, SKIRT_PASSES,
                            np.maximum(rim_z, floor),
                            np.full_like(ceil, rim_z + 1e4)), band

    def finish(z, floor):
        """Edge, skirt, the body falling away, then a general pass.
        Only the flat body outside the cup is held still: freezing the
        filled cells as well left the sheet's edge a one-cell cliff
        with a picket-fence of vertical quads along it."""
        z = _smooth_grid(z, ~edge, EDGE_PASSES,
                         np.maximum(rim_z, floor),
                         np.full_like(ceil, rim_z + 1e4))
        z, band = skirt(z, floor)
        free_body = no_cup & (floor <= rim_z + 1e-6)
        z = z.copy()
        z[free_body] = z[free_body] - drop[free_body]
        z = _smooth_grid(z, flat, SMOOTH_PASSES,
                         np.maximum(rim_z, floor), np.full_like(ceil, big))
        return z, band

    # The body falling away past the cup. Applied inside finish(), and
    # only where there is no cup and no tissue, so it cannot uncover
    # anything.
    fall = _distance_cells(~no_cup)
    drop = MONS_DROP * 0.5 * (1.0 - np.cos(np.pi * np.clip(
        fall * (grid_x[1] - grid_x[0]) / MONS_RUN, 0.0, 1.0)))

    z_rest, skirt_cells = finish(z_rest, floor_rest)

    def solve_erect(cap):
        """The sheet under vacuum, drawn in no further than `cap` mm
        above the rim plane. None means as far as the cup allows.

        This is the one knob worth having while a cup is being
        designed, and it is a real re-solve rather than a scaled
        version of the full one: the floor still wins everywhere, so
        a shallow draw-in cannot be made to uncover tissue, and the
        bore is untouched at every setting - the sheet follows the
        tissue up the cylinder and is never pulled past it.
        """
        lid = ceil if cap is None else np.minimum(ceil, rim_z + cap)
        base = np.where(flat | free, rim_z, lid)
        z = np.maximum(base, floor_erect)
        z = np.minimum(z, np.maximum(ceil, floor_erect))
        return finish(z, floor_erect)[0]

    # Everything above this line is raycasting against the cup and the
    # tissue, and none of it depends on the draw-in, so the extra
    # levels are nearly free.
    erects = [solve_erect(c) for c in draw_ins]
    z_erect = erects[-1]

    report = {
        'cells': nx * ny,
        'flat': int(flat.sum()),
        'under_rim': int(under_rim.sum()),
        'in_cylinder': int(in_cyl.sum()),
        'filled': int((~flat & ~under_cyl & ~no_cup).sum()),
        'outside_cup': int(no_cup.sum()),
        'rest_above_rim': float(np.max(z_rest) - rim_z),
        'erect_above_rim': float(np.max(z_erect) - rim_z),
        'cyl_moved': float(np.abs(z_erect - z_rest)[in_cyl].max()
                           if in_cyl.any() else 0.0),
        # How far the sheet is from the cup's inner wall where it is
        # meant to be filling it: the fill is only a claim if this is
        # near the gap it was given.
        'under_cylinder': int(under_cyl.sum()),
        'fill_gap_mean': float(np.mean((ceil - z_erect)[
            ~flat & ~free & np.isfinite(ceiling)])),
        'fill_gap_max': float(np.max((ceil - z_erect)[
            ~flat & ~free & np.isfinite(ceiling)])),
        'squeezed_rest': int((squeeze_rest > 0).sum()),
        'squeezed_erect': int((squeeze_erect > 0).sum()),
        'squeeze_worst': float(max(squeeze_rest.max(), squeeze_erect.max())),
        'rim_press_cells': int((rim_press > 0.1).sum()),
        'rim_press_worst': float(rim_press.max()),
        'edge_cells': int(edge.sum()),
        'skirt_cells': int(skirt_cells.sum()),
        'mons_drop': float(drop.max()),
        # In the bore the sheet must follow the tissue, not the vacuum.
        'cyl_tissue_rise': float((floor_erect - floor_rest)[in_cyl].max()
                                 if in_cyl.any() else 0.0),
    }
    report['draw_ins'] = [('full' if c is None else '%g mm' % c)
                          for c in draw_ins]
    report['draw_in_rise'] = [float(np.max(z) - rim_z) for z in erects]
    return z_rest, erects, report
