#!/usr/bin/env python3
"""build_stage10.py - build stage 10 natively in Blender.

    cd blender-mods
    blender -b -P build_stage10.py -- stage10.blend

No browser, no export, no GLB. The generators in stage10/ are a port of
clitoris-stage10.js and vulva-stage10.js, so the shapes come out of the
same measured numbers and the same noise - hash2 is reproduced to the
bit, including the double-precision rounding the JS does - and the cup
is the three STLs the page loads.

WHAT YOU GET

  Collections  Cup / Erectile / Bulbs / Soft tissue / Skin
  Shape key    "engorged" on every soft part, 0..1, the page's slider
  Skin         the body the cup rim presses on: a sheet on the
               shell's measured contact face, draped over the organs,
               with its own engorged state that fills the cup - except
               inside the clitoral cylinder
  Sidebar      press N, tab "Stage 10": the page's Show checkboxes
  Units        1 Blender unit = 1 mm, scene set to millimetres
  Colours      the vein cords ride as a colour attribute, as in the page

The cup is rigid and has no key. The complex is placed on the bore the
way stage10.html places it (SEATED_POSE), including the correction that
puts the glans ON the bore axis rather than beside it.
"""

import os
import sys
import math

import numpy as np
import bpy
import bmesh
import mathutils

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'stage10'))

from dims import DIMS, SEATED_POSE, BORE, SHELL_H          # noqa: E402
import clitoris as C                                        # noqa: E402
import vulva as V                                           # noqa: E402
import skin as SK                                           # noqa: E402
from drape import drape                                     # noqa: E402
from geom import cap_ends, weld, cap_states, weld_states    # noqa: E402
from anatomy import ENGORGEMENTS, RETRACTIONS, key_name     # noqa: E402
import shading                                              # noqa: E402


def argv():
    a = sys.argv
    return a[a.index('--') + 1:] if '--' in a else []


# ---------------------------------------------------------------- placement
# In stage10/place.py, because the fit check needs the same numbers.
from place import cup_matrix, complex_matrix, apply        # noqa: E402

# ---------------------------------------------------------------- materials
# The page's own MeshPhysicalMaterials, rebuilt as node trees: see
# stage10/shading.py. Driven off the scene's `swell` so colour and
# translucency follow the shape key.


def build_materials():
    mats = {}
    for name, spec in shading.SPECS.items():
        mats[name] = shading.tissue_material(
            {'Erectile': 'Erectile tissue', 'Bulbs': 'Vestibular bulb',
             'Skin': 'Labial skin', 'Mucosa': 'Mucosa'}[name], spec)
    for name, (c, r, m, a) in shading.CUP.items():
        mats[name] = shading.cup_material(name, c, r, m, a)
    mats['Body skin'] = shading.body_skin_material()
    return mats


# ---------------------------------------------------------------- mesh making
def make_mesh(name, verts, faces, colors=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate(verbose=False)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if colors is not None:
        # Vertex colours carry the vein cords, which are baked once in
        # the page too - the relief morphs, the colour does not.
        attr = me.color_attributes.new(name='cords', type='FLOAT_COLOR',
                                       domain='POINT')
        flat = np.concatenate([np.clip(colors, 0.0, 4.0),
                               np.ones((len(colors), 1))], axis=1).ravel()
        attr.data.foreach_set('color', flat)
    return ob


def add_key(ob, verts_erect, name='engorged'):
    if ob.data.shape_keys is None:
        ob.shape_key_add(name='rest', from_mix=False)
    sk = ob.shape_key_add(name=name, from_mix=False)
    sk.data.foreach_set('co', np.asarray(verts_erect, dtype=np.float32).ravel())
    sk.slider_min, sk.slider_max, sk.value = 0.0, 1.0, 0.0
    return sk


def shade_smooth(ob):
    for p in ob.data.polygons:
        p.use_smooth = True


# ---------------------------------------------------------------- the build
def main():
    out = argv()[0] if argv() else 'stage10.blend'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    scn.unit_settings.system = 'METRIC'
    scn.unit_settings.scale_length = 0.001      # 1 unit = 1 mm
    scn.unit_settings.length_unit = 'MILLIMETERS'
    # The one value the materials and the sidebar both read.
    scn['swell'] = 0.0

    mats = build_materials()

    cols = {}
    for name in ('Cup', 'Erectile', 'Bulbs', 'Soft tissue', 'Skin'):
        c = bpy.data.collections.new(name)
        scn.collection.children.link(c)
        cols[name] = c

    def put(ob, where):
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        cols[where].objects.link(ob)

    cup_m = cup_matrix()
    cx_m = complex_matrix(cup_m)

    # ---- cup: the same three STLs the page loads ----
    for part in ('Shell', 'Chamber', 'Cylinder'):
        path = os.path.join(HERE, '..', 'cup', '%s.stl' % part)
        before = set(bpy.data.objects)
        bpy.ops.wm.stl_import(filepath=path)
        new = [o for o in bpy.data.objects if o not in before]
        for i, ob in enumerate(new):
            ob.name = part if i == 0 else '%s_%d' % (part, i)
            ob.matrix_world = mathutils.Matrix(cup_m.tolist())
            ob.data.materials.append(mats[part])
            put(ob, 'Cup')

    # ---- the complex and the soft tissue ----
    parts = C.build_clitoris(rest_deg=SEATED_POSE['restand'],
                             stand_deg=SEATED_POSE['stand'])
    parts += V.build_vulva()

    # ---- the skin: what the rim presses against, and what fills the cup ----
    # Built before the tissue objects exist, straight off the vertex
    # arrays, so the sheet is draped over the SAME geometry in each
    # state rather than over whatever a shape key happens to be set to.
    shell = bpy.data.objects.get('Shell')
    cyl = bpy.data.objects.get('Cylinder')

    def local_of(ob):
        # v.co is LOCAL already - the cup transform lives in
        # matrix_world - so these are the cup's own coordinates and
        # need no inverse. Taking one anyway put the sheet 14 mm off
        # the contact face.
        return (np.array([v.co[:] for v in ob.data.vertices]),
                [tuple(p.vertices) for p in ob.data.polygons])

    sv, sf = local_of(shell)
    cv, cf = local_of(cyl)
    rim_z, band_faces, band_area = SK.rim_plane(sv, sf)
    gx, gy = SK.grid(sv)

    to_cup = np.linalg.inv(cup_m) @ cx_m          # complex frame -> cup frame
    def merged(key):
        vs, fs, off = [], [], 0
        for p in parts:
            v = apply(to_cup, p[key])
            vs.append(v)
            fs += [tuple(int(i) + off for i in f) for f in p['faces']]
            off += len(v)
        return np.concatenate(vs), fs

    # HOW FAR THE VACUUM DRAWS THE BODY IN.
    #
    # The setting that matters most while a cup is being designed, so
    # it is baked as a ladder of shape keys rather than left as one
    # all-or-nothing state. Each rung is a full re-solve of the drape
    # at that limit - the floor still wins, so a shallow draw-in
    # cannot uncover tissue, and the bore is untouched at every rung.
    # The raycasting is shared, so the ladder costs almost nothing.
    DRAW_INS = (5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 40.0, None)

    z_rest, erects, rep = drape(gx, gy, rim_z, (sv, sf), (cv, cf),
                                merged('verts'), merged('verts_erect'),
                                draw_ins=DRAW_INS)
    skin_v, skin_f = SK.mesh_from(gx, gy, z_rest)
    skin = make_mesh('Skin', apply(cup_m, skin_v), skin_f)
    for cap, z in zip(DRAW_INS, erects):
        name = 'engorged' if cap is None else 'draw %g' % cap
        add_key(skin, apply(cup_m, SK.mesh_from(gx, gy, z)[0]), name)
    skin['stage10_draw_ins'] = [float(c) if c is not None else -1.0
                                for c in DRAW_INS]
    shade_smooth(skin)
    skin.data.materials.append(mats['Body skin'])
    put(skin, 'Skin')

    made = []
    caps_added = 0
    welded = 0
    for p in parts:
        # A part built over a grid - the minora, which retract -
        # carries ten vertex arrays sharing one topology. They must be
        # capped and welded TOGETHER, under one mapping, or the shape
        # keys stop corresponding vertex for vertex with their mesh.
        if p.get('states'):
            seg, radial = p['grid']
            st, f, nc = cap_states(p['states'], p['faces'], seg, radial)
            before = len(st[(0.0, 0.0)])
            st, f, _remap = weld_states(st, f, (0.0, 0.0))
            p['states'], p['faces'] = st, f
            p['verts'] = st[(0.0, 0.0)]
            p['verts_erect'] = st[(1.0, 0.0)]
            caps_added += nc
            welded += before - len(p['verts'])
            continue_grid = True
        else:
            continue_grid = False

        if not continue_grid:
            if p.get('grid'):
                seg, radial = p['grid']
                v, ve, f, nc = cap_ends(p['verts'], p['verts_erect'],
                                        p['faces'], seg, radial)
                # The colour attribute is per vertex, so the cap
                # centres need one too: neutral, they carry no cords.
                if p.get('colors') is not None:
                    p['colors'] = np.concatenate(
                        [p['colors'], np.ones((nc, 3))])
                p['verts'], p['verts_erect'], p['faces'] = v, ve, f
                caps_added += nc
            # Weld after capping: the caps are built on grid indices,
            # and welding renumbers them.
            before = len(p['verts'])
            v, ve, f, remap = weld(p['verts'], p['verts_erect'], p['faces'])
            if p.get('colors') is not None:
                cols_new = np.ones((len(v), 3))
                cols_new[remap] = p['colors']
                p['colors'] = cols_new
            p['verts'], p['verts_erect'], p['faces'] = v, ve, f
            welded += before - len(v)
        verts = apply(cx_m, p['verts'])
        ob = make_mesh(p['name'], verts, p['faces'], p.get('colors'))
        if p.get('states'):
            for e in ENGORGEMENTS:
                for r in RETRACTIONS:
                    nm = key_name(e, r)
                    if nm:
                        add_key(ob, apply(cx_m, p['states'][(e, r)]), nm)
        else:
            add_key(ob, apply(cx_m, p['verts_erect']))
        shade_smooth(ob)
        group = p['group']
        mat = mats['Erectile'] if group == 'Erectile' else \
            mats['Bulbs'] if group == 'Bulbs' else \
            mats['Mucosa'] if p['name'].startswith('Minora') else mats['Skin']
        ob.data.materials.append(mat)
        put(ob, group)
        made.append((p['name'], len(verts), len(p['faces'])))

    # ---- the sidebar, stored in the file ----
    panel_path = os.path.join(HERE, 'stage10_panel.py')
    txt = bpy.data.texts.load(panel_path)
    txt.use_module = True          # register it when the file opens

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, out)
                                if not os.path.isabs(out) else out)

    print('---- build_stage10.py ----')
    for n, nv, nf in made:
        print('  %-12s %7d verts  %7d faces' % (n, nv, nf))
    print('  cup parts   : %d' % len(cols['Cup'].objects))
    print('  end caps    : %d added (2 per swept part);'
          ' %d duplicate vertices welded (seams and poles)'
          % (caps_added, welded))
    print('  skin        : %d verts  %d faces  on the contact band'
          ' (%d faces, %.0f mm2) at cup z = %.3f mm'
          % (len(skin_v), len(skin_f), band_faces, band_area, rim_z))
    print('    cells %d: %d pinned under the rim, %d filled,'
          ' %d under the cylinder (%d up the bore), %d past the cup'
          % (rep['cells'], rep['under_rim'], rep['filled'],
             rep['under_cylinder'], rep['in_cylinder'], rep['outside_cup']))
    print('    fill gap to the cup wall: mean %.2f mm, max %.2f mm'
          % (rep['fill_gap_mean'], rep['fill_gap_max']))
    print('    rim band pressing into tissue: %d cells, worst %.2f mm'
          % (rep['rim_press_cells'], rep['rim_press_worst']))
    print('    tissue nearer the cup than the sheet allows:'
          ' %d cells at rest, %d engorged, worst %.2f mm'
          % (rep['squeezed_rest'], rep['squeezed_erect'], rep['squeeze_worst']))
    print('    rises above the rim: rest %.1f mm, engorged %.1f mm'
          % (rep['rest_above_rim'], rep['erect_above_rim']))
    print('    in the bore the sheet moves %.2f mm between states,'
          ' and the tissue under it moves %.2f mm'
          % (rep['cyl_moved'], rep['cyl_tissue_rise']))
    print('  saved       : %s' % out)


main()
