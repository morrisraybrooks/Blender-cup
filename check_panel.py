#!/usr/bin/env python3
"""check_panel.py - does the sidebar register, and is its maths right?

    blender -b stage10.blend -P check_panel.py

The panel carries its OWN copy of the seated pose and of the placement
maths, because a .blend has to work when it is opened somewhere the
source tree is not. A copy that drifts from the original is worse than
no copy at all: the sliders would move things to the wrong place and
nothing would say so.

So this compares the two, over random poses, and fails on any
disagreement. It also registers the panel and exercises every control,
because a sidebar that throws on click is not a sidebar.
"""

import os
import random
import sys

import numpy as np
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'stage10'))
sys.path.insert(0, HERE)

import place                                             # noqa: E402
from state import corner_weights as ref_weights          # noqa: E402

txt = bpy.data.texts.get('stage10_panel.py')
if txt is None:
    print('FAIL: no panel text datablock in the file')
    sys.exit(1)
panel = {}
exec(txt.as_string(), panel)                             # noqa: S102

fails = []

# ---------------------------------------------------- the copied pose
for k, v in panel['SEATED'].items():
    if place.SEATED_POSE[k] != v:
        fails.append('pose %s: panel %s, dims.py %s'
                     % (k, v, place.SEATED_POSE[k]))
for k, v in (('y', place.BORE['y']), ('mouthZ', place.BORE['mouthZ'])):
    if abs(panel['BORE'][k] - v) > 1e-9:
        fails.append('BORE %s: panel %s, dims.py %s' % (k, panel['BORE'][k], v))
if abs(panel['SHELL_H'] - place.SHELL_H) > 1e-9:
    fails.append('SHELL_H: panel %s, dims.py %s'
                 % (panel['SHELL_H'], place.SHELL_H))
if (panel['GENU']['y'], panel['GENU']['z']) != \
        (place.GENU['y'], place.GENU['z']):
    fails.append('GENU differs')
gd = place.DIMS['glans']
for label, a, b in (('centre', panel['GLANS_CENTRE'], gd['centre']),
                    ('pivot', panel['GLANS_PIVOT'], gd['pivot']),
                    ('pivotErect', panel['GLANS_PIVOT_ERECT'],
                     gd['pivotErect'])):
    if max(abs(x - y) for x, y in zip(a, b)) > 1e-9:
        fails.append('glans %s: panel %s, dims.py %s' % (label, a, b))

# ------------------------------------------------- the copied maths
random.seed(10)
worst_cup = worst_cx = 0.0
for _ in range(200):
    pose = {'depth': random.uniform(0, 40), 'cupY': random.uniform(-20, 60),
            'cupZ': random.uniform(-60, 20), 'cupP': random.uniform(-30, 50),
            'cscale': random.uniform(70, 150), 'cdrop': random.uniform(-40, 20)}
    full = dict(place.SEATED_POSE)
    full.update(pose)

    a = np.array(place.cup_matrix(pose))
    b = np.array(panel['cup_matrix'](full))
    worst_cup = max(worst_cup, float(np.abs(a - b).max()))

    for state in (0, 1):
        c = np.array(place.complex_matrix(place.cup_matrix(pose), state, pose))
        d = np.array(panel['complex_matrix'](
            panel['cup_matrix'](full), full, state))
        worst_cx = max(worst_cx, float(np.abs(c - d).max()))

# mathutils.Matrix is single precision and place.py is float64, so a
# few parts in 10^6 of a 150 mm cup is the floating point and not a
# disagreement. Anything real shows up orders of magnitude above this:
# the first run of this check caught invented glans constants at 64 mm.
TOL = 1e-4
print('cup matrix     : worst disagreement %.3e  (tolerance %.0e)'
      % (worst_cup, TOL))
print('complex matrix : worst disagreement %.3e  (tolerance %.0e)'
      % (worst_cx, TOL))
if worst_cup > TOL or worst_cx > TOL:
    fails.append('the panel\'s placement maths has drifted from place.py')

# -------------------------------------------------- does it work
import stage10_panel as P                                # noqa: E402

try:
    P.register()
except Exception as e:                                   # noqa: BLE001
    fails.append('register() raised %s' % e)

scn = bpy.context.scene
print('panel registered:', hasattr(bpy.types, 'STAGE10_PT_fit'))

try:
    for k in P.RANGES:
        setattr(scn, 'stage10_' + k, float(P.SEATED[k]))
    cup0 = bpy.data.objects['Shell'].matrix_world.copy()
    glans0 = bpy.data.objects['Glans'].matrix_world.copy()

    scn.stage10_depth = 26.0
    moved_g = (bpy.data.objects['Glans'].matrix_world.translation
               - glans0.translation).length
    moved_c = (bpy.data.objects['Shell'].matrix_world.translation
               - cup0.translation).length
    print('depth 18 -> 26: complex moved %.2f mm, cup moved %.2f mm'
          % (moved_g, moved_c))
    if abs(moved_g - 8.0) > 0.01:
        fails.append('depth should move the complex 8 mm, moved %.3f' % moved_g)
    if moved_c > 1e-6:
        fails.append('depth moved the cup; it should not')

    scn.stage10_cupY = 30.0
    moved_c = (bpy.data.objects['Shell'].matrix_world.translation
               - cup0.translation).length
    print('height 20 -> 30: cup moved %.2f mm' % moved_c)
    if abs(moved_c - 10.0) > 0.01:
        fails.append('height should move the cup 10 mm, moved %.3f' % moved_c)

    bpy.ops.stage10.reset_pose()
    back = (bpy.data.objects['Shell'].matrix_world.translation
            - cup0.translation).length
    print('reset: cup back to within %.4f mm' % back)
    if back > 1e-6:
        fails.append('reset did not put the cup back')

    # The master slider at 1 must put every single-key part at 1 - but
    # NOT the minora, which carry nine keys weighted to sum to one.
    # This check used to assert 'engorged' == 1.0 everywhere, which was
    # the same thing until the hood started retracting. With the hood
    # following the vacuum, a fully engorged minora sits on
    # 'engorged hood 1' at 1.0 and has 'engorged' at 0 - correct, and
    # the old assertion called it a failure.
    scn.stage10_hood_auto = True
    scn.stage10_swell = 1.0
    GRID = ('Minora_L', 'Minora_R')
    vals = {round(ob.data.shape_keys.key_blocks['engorged'].value, 3)
            for ob in bpy.data.objects
            if ob.type == 'MESH' and ob.data.shape_keys
            and ob.name not in GRID
            and 'engorged' in ob.data.shape_keys.key_blocks}
    sums = {n: round(sum(k.value for k in
                         bpy.data.objects[n].data.shape_keys.key_blocks[1:]), 4)
            for n in GRID}
    print('engorged 1.0 ->', vals, '| minora key sums', sums,
          '| scene swell', scn.get('swell'))
    if vals != {1.0} or abs(scn.get('swell', 0) - 1.0) > 1e-9:
        fails.append('master swell did not set everything')
    if set(sums.values()) != {1.0}:
        fails.append('minora weights do not sum to 1 under the master: %s'
                     % sums)

    # The draw-in ladder: every rung must land exactly on its own
    # solved shape, and between rungs it must sit between them. A
    # slider that quietly extrapolated would show a cup sealing when
    # it does not.
    import numpy as _np
    skin = bpy.data.objects['Skin']
    kbs = skin.data.shape_keys.key_blocks

    def sheet_now():
        dgx = bpy.context.evaluated_depsgraph_get()
        m = skin.evaluated_get(dgx).to_mesh()
        a = _np.array([list(v.co) for v in m.vertices])
        skin.evaluated_get(dgx).to_mesh_clear()
        return a

    rungs = P._ladder()
    print('draw-in ladder:', [('full' if mm >= P.FULL_AT else mm)
                              for mm, _ in rungs])
    worst = 0.0
    for mm, key in rungs:
        scn.stage10_draw_in = mm
        want = _np.array([list(v.co) for v in kbs[key].data])
        worst = max(worst, float(_np.abs(sheet_now() - want).max()))
    print('each rung lands on its own solved shape: worst %.2e mm' % worst)
    if worst > 1e-4:
        fails.append('draw-in rung did not land on its shape key')

    scn.stage10_draw_in = 0.0
    basis = sheet_now()
    rises = []
    for mm in (0.0, 5.0, 12.5, 20.0, 30.0, P.FULL_AT):
        scn.stage10_draw_in = mm
        rises.append(float(_np.abs(sheet_now() - basis)[:, 2].max()))
    print('rise by draw-in 0/5/12.5/20/30/full:',
          ' '.join('%.1f' % r for r in rises))
    # The tolerance is 1e-3 mm, not 1e-6. Several rungs plateau at the
    # same height - the sheet is already against the cup and deeper
    # vacuum cannot take it further - and inside a plateau the
    # ordering is decided by float noise: 22.490406 then 22.490402
    # then 22.490406 is one number three times, not a sheet that went
    # backwards by four nanometres. A 1e-6 gate called that a failure.
    if any(b < a - 1e-3 for a, b in zip(rises, rises[1:])):
        fails.append('draw-in is not monotonic: %s' % rises)

    scn.stage10_draw_in = 12.5
    mid = sheet_now()
    scn.stage10_draw_in = 10.0
    lo_s = sheet_now()
    scn.stage10_draw_in = 15.0
    hi_s = sheet_now()
    between = bool(_np.all(mid[:, 2] <= _np.maximum(lo_s[:, 2], hi_s[:, 2])
                           + 1e-4)
                   and _np.all(mid[:, 2] >= _np.minimum(lo_s[:, 2], hi_s[:, 2])
                               - 1e-4))
    print('12.5 mm sits between the 10 and 15 mm solutions:', between)
    if not between:
        fails.append('draw-in interpolation left the bracketing pair')

    scn.stage10_swell = 1.0
    print('master engorged also set draw-in to %.1f mm' % scn.stage10_draw_in)
    if abs(scn.stage10_draw_in - P.FULL_AT) > 1e-6:
        fails.append('master swell did not take the skin with it')

    scn.stage10_swell_labia = 0.0
    lab = bpy.data.objects['Majora_L'].data.shape_keys \
        .key_blocks['engorged'].value
    ere = bpy.data.objects['Glans'].data.shape_keys \
        .key_blocks['engorged'].value
    print('labia alone -> labia %.1f, erectile %.1f' % (lab, ere))
    if lab != 0.0 or ere != 1.0:
        fails.append('per-group swell leaked')

    scn.stage10_clear_cup = True
    got = bpy.data.objects['Shell'].data.materials[0].name
    scn.stage10_clear_cup = False
    back_mat = bpy.data.objects['Shell'].data.materials[0].name
    print('clear cup: %s -> back to %s' % (got, back_mat))
    if got != 'Cup (clear)' or back_mat == 'Cup (clear)':
        fails.append('clear cup did not swap and restore')

    scn.stage10_cutaway = True
    n = sum(1 for o in bpy.data.objects
            if o.modifiers.get('Stage10 cutaway'))
    scn.stage10_cut_at = 10.0
    scn.stage10_cutaway = False
    left = sum(1 for o in bpy.data.objects
               if o.modifiers.get('Stage10 cutaway'))
    print('cutaway: %d modifiers on, %d left after off' % (n, left))
    if n < 10 or left != 0:
        fails.append('cutaway did not add/remove cleanly')

    scn.stage10_show_Cup = False
    off = bpy.context.view_layer.layer_collection.children['Cup'].hide_viewport
    scn.stage10_show_Cup = True
    print('collection toggle works:', off)
    if not off:
        fails.append('collection toggle did nothing')

    # The cup parts are nested, so a toggle that works can still look
    # like it does nothing. Check the mechanism AND the solo buttons.
    for n in P.CUP_PARTS:
        ob = bpy.data.objects[n]
        setattr(scn, 'stage10_part_' + n, False)
        gone = ob.hide_viewport and ob.hide_render
        setattr(scn, 'stage10_part_' + n, True)
        back = (not ob.hide_viewport) and (not ob.hide_render)
        print('%-9s toggles off=%s, back on=%s' % (n, gone, back))
        if not (gone and back):
            fails.append('%s toggle did not hide/show' % n)

    bpy.ops.stage10.solo_cup(part='Cylinder')
    vis = [n for n in P.CUP_PARTS
           if not bpy.data.objects[n].hide_viewport]
    print('solo Cylinder -> visible:', vis)
    if vis != ['Cylinder']:
        fails.append('solo left %s visible' % vis)
    bpy.ops.stage10.solo_cup(part='')
    vis = [n for n in P.CUP_PARTS
           if not bpy.data.objects[n].hide_viewport]
    print('all three     -> visible:', vis)
    if len(vis) != 3:
        fails.append('"All three" did not restore every part')

    scn.stage10_xray = True
    scn.stage10_xray = False
    print('x-ray toggled without raising (headless: no viewport to set)')

    scn.stage10_ghost_skin = True
    gm = bpy.data.objects['Skin'].data.materials[0].name
    scn.stage10_ghost_skin = False
    print('ghost skin: %s -> back to %s'
          % (gm, bpy.data.objects['Skin'].data.materials[0].name))
    if gm != 'Skin (ghost)':
        fails.append('ghost skin did not swap')

    # ---- the hood ----
    #
    # The panel keeps its own copy of the weighting, because it has to
    # be self-contained. A second copy is a second thing to get wrong,
    # so it is checked against stage10/state.py over random states
    # rather than trusted to stay in step by inspection.
    import stage10_panel as pan
    worst = 0.0
    random.seed(17)
    for _ in range(200):
        e = random.random()
        r = random.random()
        a = pan._corner_weights(e, r)
        b = ref_weights(e, r)
        keys = set(a) | set(b)
        for k in keys:
            worst = max(worst, abs(a.get(k, 0.0) - b.get(k, 0.0)))
    print('panel weights vs state.py over 200 states: worst %.2e' % worst)
    if worst > 1e-9:
        fails.append('the panel weights its own hood differently: %.3e'
                     % worst)

    # Follow mode: the hood goes where the vacuum takes it.
    scn.stage10_hood_auto = True
    scn.stage10_swell = 0.3
    got = scn.stage10_hood
    print('auto on: swell 0.3 -> hood %.3f' % got)
    if abs(got - 0.3) > 1e-6:
        fails.append('auto hood did not follow swell: %.3f' % got)

    # Manual mode: it stays where Morris puts it. This is the state the
    # body does not reach - hood forward on a fully engorged glans -
    # and the slider is allowed to reach it on purpose.
    scn.stage10_hood_auto = False
    scn.stage10_hood = 0.0
    scn.stage10_swell = 1.0
    print('auto off: swell 1.0 -> hood %.3f' % scn.stage10_hood)
    if abs(scn.stage10_hood) > 1e-6:
        fails.append('manual hood was overwritten by swell: %.3f'
                     % scn.stage10_hood)
    scn.stage10_hood_auto = True

    for want in (0.0, 0.5, 1.0):
        bpy.ops.stage10.set_hood(value=want)
        if abs(scn.stage10_hood - want) > 1e-6:
            fails.append('hood button %g landed on %.3f'
                         % (want, scn.stage10_hood))
    print('hood buttons land on 0, 0.5, 1')

    # And the weights must actually be ON the mesh.
    scn.stage10_hood_auto = False
    scn.stage10_swell = 1.0
    scn.stage10_hood = 1.0
    kb = bpy.data.objects['Minora_L'].data.shape_keys.key_blocks
    tot = sum(k.value for k in kb[1:])
    live = sorted((k.name, round(k.value, 4)) for k in kb[1:] if k.value > 0)
    print('minora keys at (1, 1): %s, sum %.4f' % (live, tot))
    if abs(tot - 1.0) > 1e-6:
        fails.append('minora key values sum to %.4f, not 1' % tot)
    scn.stage10_hood_auto = True

    # ---- the per-group sliders ----
    #
    # The master slider is not enough to test. The group sliders take a
    # different path through the panel, and when the minora grew nine
    # keys the "Labia" slider quietly stopped moving them: the majora
    # swelled, the minora sat still, and the slider read back 1.00
    # claiming otherwise. Nothing raised. The only way to catch that is
    # to measure the mesh.
    def _mesh(n):
        dg = bpy.context.evaluated_depsgraph_get()
        o = bpy.data.objects[n]
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        v = np.array([list(o.matrix_world @ x.co) for x in me.vertices])
        ev.to_mesh_clear()
        return v

    scn.stage10_swell = 0.0
    scn.stage10_hood_auto = True
    for group, members in (('labia', ('Majora_L', 'Minora_L')),
                           ('erectile', ('Glans', 'Body'))):
        base = {n: _mesh(n) for n in members}
        setattr(scn, 'stage10_swell_' + group, 1.0)
        moved = {n: float(np.linalg.norm(_mesh(n) - base[n], axis=1).max())
                 for n in members}
        print('%s slider -> 1.0 moves %s'
              % (group, {n: round(d, 2) for n, d in moved.items()}))
        for n, d in moved.items():
            if d < 1.0:
                fails.append('the %s slider does not move %s (%.2f mm) '
                             'but reads back %.2f'
                             % (group, n, d, getattr(scn,
                                                     'stage10_swell_' + group)))
        setattr(scn, 'stage10_swell_' + group, 0.0)

    # and the weights must still be weights afterwards
    scn.stage10_swell_labia = 1.0
    kbm = bpy.data.objects['Minora_L'].data.shape_keys.key_blocks
    tot = sum(k.value for k in kbm[1:])
    print('minora key sum after the labia slider: %.4f' % tot)
    if abs(tot - 1.0) > 1e-6:
        fails.append('the labia slider left the minora keys summing to %.4f'
                     % tot)
    scn.stage10_swell_labia = 0.0

    scn.stage10_swell = 1.0
    bpy.ops.stage10.measure()
    print('measure ->', scn.get('stage10_measured'))
    if not scn.get('stage10_measured'):
        fails.append('measure returned nothing')
except Exception as e:                                   # noqa: BLE001
    import traceback
    traceback.print_exc()
    fails.append('a control raised %s' % e)

print()
if fails:
    for f in fails:
        print('FAIL:', f)
    sys.exit(1)
print('ALL PANEL CHECKS PASSED')
