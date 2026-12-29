#!/usr/bin/env python3
"""preview.py - a look at what got built, big enough to actually see.

    blender -b stage10.blend -P preview.py -- out.png [swell] [view]

    swell  0..1, the engorged shape key on every soft part
    view   complex | tissue | skin | skinonly | all | seated

The 'seated' view is the one that shows the fit: everything inside the
cup, with the cup itself turned to clear glass so the organs read
through it, and the camera dropped to eye level with the rim so you
are looking INTO the chamber rather than down onto it.

Not a beauty render. EEVEE, three lights, the cup left transparent so
the complex reads through it. The point is to answer "is that the
right thing" without opening the GUI.
"""

import os
import sys
import math

import mathutils
import bpy

a = sys.argv
args = a[a.index("--") + 1:] if "--" in a else []
out = args[0] if args else "preview.png"
swell = float(args[1]) if len(args) > 1 else 0.0
view = args[2] if len(args) > 2 else "all"
# How far the hood is drawn back. Default: wherever the vacuum takes
# it, which is what the body does.
retract = float(args[3]) if len(args) > 3 else None

scn = bpy.context.scene

scn['swell'] = swell          # the materials are driven off this
# Through set_state, not by setting 'engorged' everywhere. The minora
# carry nine keys now; setting the one named 'engorged' would render a
# fully swollen clitoris with its hood still forward - a state the
# vacuum does not produce - and it would look deliberate.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                'stage10'))
from state import set_state                                 # noqa: E402
set_state(swell, retract)

SHOW = {
    'complex': ('Erectile', 'Bulbs'),
    'tissue': ('Soft tissue',),
    'skin': ('Cup', 'Skin'),
    'skinonly': ('Skin',),
    'all': ('Cup', 'Erectile', 'Bulbs', 'Soft tissue', 'Skin'),
    'seated': ('Cup', 'Erectile', 'Bulbs', 'Soft tissue', 'Skin'),
    # The glans and its hood, close. The hood is part of the minora in
    # this model - the page joined the prepuce to them at stage 10 -
    # so the soft tissue has to be on to see it at all.
    'hood': ('Erectile', 'Soft tissue'),
    'hoodskin': ('Erectile', 'Soft tissue', 'Skin'),
}[view]
for col in bpy.data.collections:
    on = col.name in SHOW
    for o in col.objects:
        o.hide_render = not on

if view == 'seated':
    # The cup parts are nested: the Cylinder sits inside the Chamber,
    # which sits inside the Shell. Drawing the Shell as well puts a
    # third clear surface in front of everything and the inside stops
    # reading, so the Shell stays out of this view and the Chamber
    # carries it.
    bpy.data.objects['Shell'].hide_render = True

    # Clear glass, so the fit is the subject and the cup is just the
    # thing holding it.
    #
    # NOT transmission. A Transmission Weight of 1 is physically the
    # right answer and it rendered the cup completely invisible in
    # EEVEE - no silhouette, no rim, nothing - because screen-space
    # refraction has nothing behind it to refract at these angles.
    # Alpha driven by facing angle is what a clear part actually looks
    # like to the eye: almost nothing face-on, bright where the
    # surface turns away. That is the rim, the bore wall and the
    # chamber's curve, which is the whole point of the shot.
    def ghost(name, base, floor_a, edge_a, rough):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes['Principled BSDF']
        bsdf.inputs['Base Color'].default_value = base
        bsdf.inputs['Roughness'].default_value = rough
        bsdf.inputs['IOR'].default_value = 1.49          # acrylic
        fres = nt.nodes.new('ShaderNodeFresnel')
        fres.inputs['IOR'].default_value = 1.49
        ramp = nt.nodes.new('ShaderNodeMapRange')
        ramp.inputs['To Min'].default_value = floor_a
        ramp.inputs['To Max'].default_value = edge_a
        nt.links.new(fres.outputs['Fac'], ramp.inputs['Value'])
        nt.links.new(ramp.outputs['Result'], bsdf.inputs['Alpha'])
        for attr, val in (('blend_method', 'BLEND'),
                          ('shadow_method', 'NONE'),
                          ('show_transparent_back', False),
                          ('use_backface_culling', False)):
            if hasattr(m, attr):
                try:
                    setattr(m, attr, val)
                except TypeError:
                    pass
        return m

    glass = ghost('Cup (clear)', (0.80, 0.90, 0.96, 1.0), 0.10, 0.85, 0.05)
    for name in ('Chamber', 'Cylinder'):
        ob = bpy.data.objects[name]
        ob.data.materials.clear()
        ob.data.materials.append(glass)

    # The body sheet is opaque, and it is drawn up over everything
    # under vacuum - which is correct, and which hides the organs the
    # shot is about. Ghosted, so you can see it pulled into the cup
    # AND see what is underneath it.
    skinm = ghost('Skin (ghost)', (0.85, 0.68, 0.58, 1.0), 0.14, 0.55, 0.5)
    sk_ob = bpy.data.objects['Skin']
    sk_ob.data.materials.clear()
    sk_ob.data.materials.append(skinm)

vis = [o for o in bpy.data.objects
       if o.type == 'MESH' and not o.hide_render]

# What the shot is FRAMED on is not always what it shows. The body
# sheet is 180 mm across and the cup is 120, so including the sheet in
# the bounds pushed the camera back until the cup was a thumbnail in
# the middle of a big empty plane. Frame on the cup and the organs;
# the sheet can run out of frame, which is what a body does.
if view == 'seated':
    frame_on = [o for o in vis if o.name != 'Skin']
elif view in ('hood', 'hoodskin'):
    # Frame on the glans alone, then pull back by hand: framing on the
    # labia as well puts the subject in the middle distance.
    frame_on = [o for o in vis if o.name == 'Glans']
else:
    frame_on = vis

mn = mathutils.Vector((1e9,) * 3)
mx = mathutils.Vector((-1e9,) * 3)
for o in frame_on:
    for c in o.bound_box:
        w = o.matrix_world @ mathutils.Vector(c)
        mn = mathutils.Vector(map(min, mn, w))
        mx = mathutils.Vector(map(max, mx, w))
centre = (mn + mx) / 2
radius = (mx - mn).length / 2

cam_data = bpy.data.cameras.new("cam")
cam_data.lens = 50
cam = bpy.data.objects.new("cam", cam_data)
scn.collection.objects.link(cam)
# Frame from the camera's own field of view rather than a guessed
# multiple of the radius: at lens 70 and 3.4x the complex was cropped.
fov = 2 * math.atan(18.0 / cam_data.lens)
ZOOM = {"seated": 1.32, "hood": 7.0, "hoodskin": 7.0}
d = radius / math.tan(fov / 2) * ZOOM.get(view, 1.35)
if view in ('hood', 'hoodskin'):
    # Point the camera OUTWARD along the line from the vulva to the
    # glans. Choosing a direction by hand put the camera inside the
    # labia majora and the render was a wall of tissue sliced by the
    # near clip plane. This cannot do that: by construction it stands
    # off the glans on the side away from everything else.
    body = [o for o in vis if o.name.startswith(('Majora', 'Minora'))]
    acc = mathutils.Vector()
    n = 0
    for o in body:
        for c in o.bound_box:
            acc += o.matrix_world @ mathutils.Vector(c)
            n += 1
    away = (centre - acc / n) if n else mathutils.Vector((0, -1, 0))
    away.normalize()
    # Tilt it slightly off that axis so the hood reads in relief
    # rather than straight on.
    side = away.cross(mathutils.Vector((0, 0, 1)))
    if side.length < 1e-6:
        side = mathutils.Vector((1, 0, 0))
    side.normalize()
    cam.location = centre + (away * 0.94 + side * 0.34) * d
elif view == 'seated':
    # Low and round to the side: the bore and the chamber both stay in
    # frame, and you look into the cup instead of at the back of it.
    cam.location = centre + mathutils.Vector((d * 0.70, -d * 0.66, d * 0.30))
else:
    cam.location = centre + mathutils.Vector((d * 0.62, -d * 0.74, d * 0.26))
cam.rotation_euler = (centre - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam_data.clip_start = radius * 0.01
cam_data.clip_end = radius * 40
scn.camera = cam

# SUN lamps, not area lamps. A point or area lamp's power falls off
# with distance, and the scene is in millimetres, so the first attempt
# needed six-figure wattages to light anything and still came out
# nearly black. A sun does not care how far away it is.
for name, loc, energy, colour in (
        ("key", (d, -d, d), 4.0, (1.0, 0.95, 0.90)),
        ("fill", (-d, -d * 0.6, d * 0.3), 1.8, (0.86, 0.92, 1.0)),
        ("rim", (-d * 0.4, d, -d * 0.4), 2.2, (1.0, 0.85, 0.90))):
    ld = bpy.data.lights.new(name, 'SUN')
    ld.energy = energy
    ld.color = colour
    lo = bpy.data.objects.new(name, ld)
    scn.collection.objects.link(lo)
    lo.location = centre + mathutils.Vector(loc)
    lo.rotation_euler = (centre - lo.location).to_track_quat('-Z', 'Y').to_euler()

world = bpy.data.worlds.new("w")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.16, 0.18, 0.20, 1)
scn.world = world

scn.render.engine = 'BLENDER_EEVEE'
# The tissue materials carry a Volume Absorption shader - that is what
# the page's attenuationColor and attenuationDistance actually mean -
# so volumetrics have to be on or the translucency renders as nothing.
if hasattr(scn.eevee, 'use_volumetric_lights'):
    scn.eevee.use_volumetric_lights = True
if hasattr(scn.eevee, 'volumetric_tile_size'):
    scn.eevee.volumetric_tile_size = '2'
if hasattr(scn.eevee, 'volumetric_samples'):
    scn.eevee.volumetric_samples = 128
scn.render.resolution_x = 1800
scn.render.resolution_y = 1350
scn.render.filepath = out
bpy.ops.render.render(write_still=True)
print("wrote %s  swell %.2f  view %s" % (out, swell, view))
