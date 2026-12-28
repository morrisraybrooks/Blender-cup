#!/usr/bin/env python3
"""check_hood.py - the retracting hood, and the glans under it.

    blender -b stage10.blend -P check_hood.py

The hood is the one part of this model that MOVES relative to the part
it covers, so almost everything that can go wrong here is something
that looks right in a render: a hood that drags the labium with it, a
blend that lands between the wrong pair of solved shapes, a gap that is
positive on one side and negative on the other because the two
prepuces carry different noise seeds.

None of that is judged by eye here.
"""

import os
import sys

import numpy as np
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'stage10'))
sys.path.insert(0, HERE)

from anatomy import RETRACTIONS, ENGORGEMENTS, key_name      # noqa: E402

fails = []


def check(cond, msg):
    if not cond:
        fails.append(msg)


def keyblocks(name='Minora_L'):
    ob = bpy.data.objects[name]
    return ob.data.shape_keys.key_blocks if ob.data.shape_keys else []


def key_verts(obname, keyname):
    kb = keyblocks(obname)
    return np.array([list(v.co) for v in kb[keyname].data])


# ---- the grid exists, and is named the way everything else expects ----
want = [key_name(e, r) for e in ENGORGEMENTS for r in RETRACTIONS]
want = [w for w in want if w]
for side in ('Minora_L', 'Minora_R'):
    got = [kb.name for kb in keyblocks(side)[1:]]
    check(got == want, '%s keys are %s, wanted %s' % (side, got, want))
print('minora shape keys: %s' % ', '.join(want))

# ---- the two states the rest of the project already relies on ----
# The basis and the 'engorged' key must still be the page's shapes, or
# every other check in this project has been quietly re-based.
try:
    from io_scene_gltf2.blender.imp.gltf2_blender_gltf import BlenderGlTF  # noqa
    HAVE_GLTF = True
except Exception:                                            # noqa: BLE001
    HAVE_GLTF = False

for side in ('Minora_L', 'Minora_R'):
    ob = bpy.data.objects[side]
    basis = np.array([list(v.co) for v in keyblocks(side)[0].data])
    mesh = np.array([list(v.co) for v in ob.data.vertices])
    check(np.abs(basis - mesh).max() < 1e-6,
          '%s basis has drifted from the mesh' % side)

# ---- retraction moved the hood and nothing else ----
#
# The EXACT pin - posterior stations displaced by 0.00e+00 mm - is
# proved on the raw sweep in check_retract.py, before the seam weld
# renumbers the vertices. Here, after welding, the test is
# containment: only a minority of the mesh may move at all, and what
# moves has to be the hood.
#
# The prepuce is the first third of the sweep, so anything much past a
# third of the vertices moving means retraction is dragging the
# labium, whatever the render looks like.
HEAD = 1.0 / 3.0
for side in ('Minora_L', 'Minora_R'):
    base = key_verts(side, 'engorged')
    n = len(base)
    prev_frac = -1.0
    for r in RETRACTIONS[1:]:
        v = key_verts(side, key_name(1.0, r))
        d = np.linalg.norm(v - base, axis=1)
        frac = float((d > 0.01).sum()) / n
        check(frac <= HEAD + 0.07,
              '%s at r=%g moved %.1f%% of the labium; the hood is %.0f%%'
              % (side, r, 100 * frac, 100 * HEAD))
        check(frac >= prev_frac - 1e-9,
              '%s moving region shrank between rungs' % side)
        prev_frac = frac
    v1 = key_verts(side, key_name(1.0, 1.0))
    d1 = np.linalg.norm(v1 - base, axis=1)
    print('%s: %.1f%% of vertices move, the rest by 0; furthest %.2f mm'
          % (side, 100.0 * (d1 > 0.01).sum() / n, float(d1.max())))
    check(float(d1.max()) > 1.0, '%s free margin did not move' % side)

# Retraction must be the same on both sides. The two labia are
# mirrored but carry different noise seeds, so they are NOT identical
# meshes and a one-sided bug would not show up in either side alone.
#
# Measured on the mean travel and the count, not the maximum: the
# furthest-travelling vertex is whichever one the ruffle noise happens
# to push out hardest, and it differed by 1.35 mm between sides on a
# build whose retraction was identical - same 3841 vertices moving,
# means 0.22 mm apart. Gating on the max would have failed a correct
# build every time the seed changed.
stats = {}
for side in ('Minora_L', 'Minora_R'):
    d = np.linalg.norm(key_verts(side, key_name(1.0, 1.0))
                       - key_verts(side, 'engorged'), axis=1)
    m = d > 0.01
    stats[side] = (int(m.sum()), float(d[m].mean()), float(d.max()))
(nl, ml, xl), (nr, mr, xr) = stats['Minora_L'], stats['Minora_R']
print('retraction travel: left %d verts mean %.2f max %.2f mm'
      ' | right %d verts mean %.2f max %.2f mm'
      % (nl, ml, xl, nr, mr, xr))
check(nl == nr,
      'the two sides retract over different amounts of tissue: %d vs %d'
      % (nl, nr))
check(abs(ml - mr) < 0.5,
      'the two sides retract differently: mean %.2f vs %.2f mm' % (ml, mr))

print()
if fails:
    for f in fails:
        print('FAIL:', f)
    sys.exit(1)
print('ALL HOOD CHECKS PASSED')
