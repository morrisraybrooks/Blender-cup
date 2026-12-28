#!/usr/bin/env python3
"""preview.py - a look at what got built, big enough to actually see.

    blender -b stage10.blend -P preview.py -- out.png [swell] [view]

    swell  0..1, the engorged shape key on every soft part
    view   complex | tissue | all   (default all)

Not a beauty render. EEVEE, three lights, the cup left transparent so
the complex reads through it. The point is to answer "is that the
right thing" without opening the GUI.
"""

import sys
import math

import mathutils
import bpy

a = sys.argv
args = a[a.index("--") + 1:] if "--" in a else []
out = args[0] if args else "preview.png"
swell = float(args[1]) if len(args) > 1 else 0.0
view = args[2] if len(args) > 2 else "all"

scn = bpy.context.scene

scn['swell'] = swell          # the materials are driven off this
for o in bpy.data.objects:
    if o.type != 'MESH':
        continue
    sk = o.data.shape_keys
    if sk and "engorged" in sk.key_blocks:
        sk.key_blocks["engorged"].value = swell

SHOW = {
    'complex': ('Erectile', 'Bulbs'),
    'tissue': ('Soft tissue',),
    'skin': ('Cup', 'Skin'),
    'skinonly': ('Skin',),
    'all': ('Cup', 'Erectile', 'Bulbs', 'Soft tissue', 'Skin'),
}[view]
for col in bpy.data.collections:
    on = col.name in SHOW
    for o in col.objects:
        o.hide_render = not on

vis = [o for o in bpy.data.objects
       if o.type == 'MESH' and not o.hide_render]

mn = mathutils.Vector((1e9,) * 3)
mx = mathutils.Vector((-1e9,) * 3)
for o in vis:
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
d = radius / math.tan(fov / 2) * 1.35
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
