#!/usr/bin/env python3
"""show_hood.py - open the file already looking at the hood.

    blender --enable-autoexec stage10.blend -P show_hood.py

The file opens framed on the whole vulva, which puts the clitoris
about forty pixels across. This frames the glans and the two labia
that form its hood, turns the sidebar on, and puts it on the Stage 10
tab, so there is something to look at the moment it loads.
"""

import bpy

SHOW = ('Glans', 'Minora_L', 'Minora_R')


def frame_the_hood():
    import traceback
    try:
        return _frame()
    except Exception:                                        # noqa: BLE001
        open('/tmp/claude-1000/s/058961538866/scratchpad/show_hood.marker',
             'w').write('FAILED\n' + traceback.format_exc())
        return None


def _frame():
    scn = bpy.context.scene

    # Rest state, hood following the vacuum - what the hood looks like
    # when nothing is pulling on it.
    try:
        scn.stage10_hood_auto = True
        scn.stage10_swell = 0.0
        scn.stage10_draw_in = 0.0
    except Exception as e:                                   # noqa: BLE001
        print('show_hood: could not set state: %s' % e)

    for ob in bpy.data.objects:
        ob.select_set(False)
    first = None
    for n in SHOW:
        ob = bpy.data.objects.get(n)
        if ob:
            ob.select_set(True)
            first = first or ob
    if first:
        bpy.context.view_layer.objects.active = first

    n_vp = 0
    for area in bpy.context.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        n_vp += 1
        win = next((r for r in area.regions if r.type == 'WINDOW'), None)
        space = area.spaces.active
        space.show_region_ui = True            # the N sidebar
        space.shading.type = 'SOLID'
        space.clip_start = 0.5                 # mm scene: default clips it
        if win:
            with bpy.context.temp_override(area=area, region=win,
                                           space_data=space):
                bpy.ops.view3d.view_selected()
        for r in area.regions:
            if r.type == 'UI':
                try:
                    r.active_panel_category = 'Stage 10'
                except Exception:                            # noqa: BLE001
                    pass
        area.tag_redraw()
    msg = 'show_hood: framed %s in %d viewport(s)' % (', '.join(SHOW), n_vp)
    print(msg, flush=True)
    # A marker, because a print from a timer inside a GUI Blender does
    # not reliably reach the log I can read.
    try:
        open('/tmp/claude-1000/s/058961538866/scratchpad/show_hood.marker',
             'w').write(msg + '\n')
    except OSError:
        pass
    return None


# The screen is not ready while the file is still loading, so do it on
# the first timer tick instead.
bpy.app.timers.register(frame_the_hood, first_interval=0.6)
