#!/usr/bin/env python3
"""check_solid.py - is each part a closed surface?

    blender -b stage10.blend -P check_solid.py

A mesh with holes in it is not a solid: it has no inside, so it cannot
be printed, measured for volume, or booleaned reliably. The swept parts
come out of THREE.TubeGeometry open at both ends; build_stage10.py caps
them. This counts the boundary edges that are left.

The skin sheet is deliberately an open sheet - it is a surface, not a
body - so it is reported separately rather than counted as a failure.
"""

import bmesh
import bpy

SHEETS = {'Skin'}

print('%-12s %9s %9s %9s  %s' % ('part', 'verts', 'faces', 'boundary', ''))
bad = 0
for ob in sorted(bpy.data.objects, key=lambda o: o.name):
    if ob.type != 'MESH':
        continue
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    border = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nonman = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    vol = bm.calc_volume(signed=False) if border == 0 else None
    note = ''
    if ob.name in SHEETS:
        note = 'open sheet, by design'
    elif border:
        note = 'NOT CLOSED'
        bad += 1
    else:
        note = 'closed, %.0f mm3' % vol
    if nonman:
        note += '  (%d non-manifold edges)' % nonman
    print('%-12s %9d %9d %9d  %s'
          % (ob.name, len(bm.verts), len(bm.faces), border, note))
    bm.free()
print('parts that are not closed: %d' % bad)
