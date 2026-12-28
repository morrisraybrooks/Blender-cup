"""shading.py - the page's materials, as Blender node trees.

The first build gave every part a plain Principled BSDF, which is why
it rendered like plastic beside the browser. Erectile tissue is lit
from WITHIN: light enters, scatters through a few millimetres of
blood and comes back coloured. Nothing with an opaque base and a
sheen can imitate that.

So each material is rebuilt from the MeshPhysicalMaterial it has in
clitoris-stage10.js and vulva-stage10.js, value for value:

  colour, roughness, ior            -> Principled, directly
  sheen / sheenColor / sheenRough   -> Principled's sheen inputs
  clearcoat / clearcoatRoughness    -> Principled's coat inputs
  transmission                      -> Transmission Weight
  attenuationColor + Distance       -> a Volume Absorption shader, which
                                       is what those two actually mean:
                                       what survives that far of travel
  bumpMap (canvas grain) + scale    -> Noise Texture into Bump
  vertexColors                      -> the `cords` colour attribute,
                                       MULTIPLIED into the base colour

That last one was being thrown away entirely. The vein cords were
computed, baked into a colour attribute by the builders, and then
never connected to anything - the arteries and veins were there in
the relief and absent in the colour.

ENGORGEMENT. The page also darkens the tissue as it fills, and makes
it pass LESS light, not more: it is full of blood. Those are driven
here off a scene property `swell`, the same 0..1 the sidebar sets, so
colour and translucency follow the shape key instead of sitting at the
resting values whatever the model is doing.
"""

import bpy


def srgb(hexv):
    r = ((hexv >> 16) & 255) / 255.0
    g = ((hexv >> 8) & 255) / 255.0
    b = (hexv & 255) / 255.0
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b), 1.0)


def _driver(sock, expr):
    """Tie a socket to the scene's `swell`, which the sidebar sets."""
    d = sock.driver_add('default_value')
    drivers = d if isinstance(d, list) else [d]
    for fc in drivers:
        drv = fc.driver
        drv.type = 'SCRIPTED'
        var = drv.variables.new()
        var.name = 'swell'
        var.type = 'SINGLE_PROP'
        var.targets[0].id_type = 'SCENE'
        var.targets[0].id = bpy.context.scene
        var.targets[0].data_path = '["swell"]'
        drv.expression = expr


def tissue_material(name, spec):
    """spec carries the page's numbers for both states."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes['Principled BSDF']
    out = nodes['Material Output']

    bsdf.inputs['Roughness'].default_value = spec['roughness']
    bsdf.inputs['IOR'].default_value = spec['ior']
    bsdf.inputs['Metallic'].default_value = 0.0

    # --- base colour: the page's colour, reddening as it fills ---
    mix = nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'MIX'
    mix.location = (-620, 320)
    mix.inputs[6].default_value = srgb(spec['color'])
    mix.inputs[7].default_value = srgb(spec['color_erect'])
    _driver(mix.inputs[0], 'swell * swell * (3 - 2 * swell)')

    if spec.get('cords'):
        # The vein cords, multiplied in: a multiplier may go above 1,
        # which is how a blue vein survives a pink base.
        attr = nodes.new('ShaderNodeAttribute')
        attr.attribute_name = 'cords'
        attr.location = (-620, 60)
        mul = nodes.new('ShaderNodeMix')
        mul.data_type = 'RGBA'
        mul.blend_type = 'MULTIPLY'
        mul.location = (-420, 220)
        mul.inputs[0].default_value = 1.0
        links.new(mix.outputs[2], mul.inputs[6])
        links.new(attr.outputs['Color'], mul.inputs[7])
        links.new(mul.outputs[2], bsdf.inputs['Base Color'])
    else:
        links.new(mix.outputs[2], bsdf.inputs['Base Color'])

    # --- sheen and coat ---
    if 'sheen' in spec:
        bsdf.inputs['Sheen Weight'].default_value = spec['sheen']
        bsdf.inputs['Sheen Roughness'].default_value = spec['sheen_rough']
        bsdf.inputs['Sheen Tint'].default_value = srgb(spec['sheen_color'])
    if 'coat' in spec:
        bsdf.inputs['Coat Weight'].default_value = spec['coat']
        bsdf.inputs['Coat Roughness'].default_value = spec['coat_rough']

    # --- transmission, falling as it engorges ---
    t0, t1 = spec['transmission']
    _driver(bsdf.inputs['Transmission Weight'],
            '%f + (%f - %f) * (swell * swell * (3 - 2 * swell))' % (t0, t1, t0))

    # --- attenuation: what survives attenuationDistance of travel ---
    vol = nodes.new('ShaderNodeVolumeAbsorption')
    vol.location = (-220, -220)
    vol.inputs['Color'].default_value = srgb(spec['attenuation'])
    d0, d1 = spec['attenuation_distance']
    # density is 1/distance, in Blender units; the scene is in mm
    _driver(vol.inputs['Density'],
            '1.0 / max(1e-6, %f + (%f - %f) * (swell * swell * (3 - 2 * swell)))'
            % (d0, d1, d0))
    links.new(vol.outputs['Volume'], out.inputs['Volume'])

    # --- the fine grain the page puts on with a canvas texture ---
    if spec.get('bump'):
        noise = nodes.new('ShaderNodeTexNoise')
        noise.location = (-620, -120)
        noise.inputs['Scale'].default_value = 90.0
        noise.inputs['Detail'].default_value = 6.0
        bump = nodes.new('ShaderNodeBump')
        bump.location = (-420, -120)
        bump.inputs['Strength'].default_value = spec['bump']
        bump.inputs['Distance'].default_value = 0.08
        links.new(noise.outputs['Fac'], bump.inputs['Height'])
        links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    return mat


def cup_material(name, colour, roughness, metallic, alpha):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = srgb(colour)
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Alpha'].default_value = alpha
    mat.blend_method = 'BLEND'
    mat.use_backface_culling = False
    return mat


# The page's own numbers. [rest, engorged] where the page moves them.
SPECS = {
    'Erectile': dict(
        color=0xd98a9c, color_erect=0xc05f78, roughness=0.38, ior=1.38,
        sheen=1.0, sheen_color=0xffb3c2, sheen_rough=0.45,
        coat=0.55, coat_rough=0.38,
        transmission=(0.40, 0.25), attenuation=0x8e1a26,
        attenuation_distance=(11.0, 6.0), bump=0.035, cords=True),
    'Bulbs': dict(
        color=0x9c6a9e, color_erect=0x7c4a82, roughness=0.30, ior=1.37,
        sheen=1.0, sheen_color=0xd79ad2, sheen_rough=0.35,
        coat=0.72, coat_rough=0.26,
        transmission=(0.46, 0.30), attenuation=0x5a1444,
        attenuation_distance=(8.0, 4.5), bump=0.05, cords=True),
    'Skin': dict(
        color=0xc98a76, color_erect=0xbd7466, roughness=0.62, ior=1.39,
        sheen=0.6, sheen_color=0xe8b9a6, sheen_rough=0.7,
        coat=0.12, coat_rough=0.7,
        transmission=(0.12, 0.12), attenuation=0x8c3a30,
        attenuation_distance=(16.0, 16.0), bump=0.0, cords=False),
    'Mucosa': dict(
        color=0xa8606a, color_erect=0x92414f, roughness=0.28, ior=1.37,
        sheen=0.9, sheen_color=0xd98f96, sheen_rough=0.35,
        coat=0.6, coat_rough=0.25,
        transmission=(0.34, 0.22), attenuation=0x7d2435,
        attenuation_distance=(7.0, 4.2), bump=0.0, cords=False),
}

CUP = {
    'Shell': (0x8d979f, 0.35, 0.1, 0.34),
    'Chamber': (0x5f87a8, 0.30, 0.05, 0.42),
    'Cylinder': (0x8aa6bd, 0.30, 0.05, 0.40),
}


def body_skin_material(name='Skin (body)'):
    """The sheet standing in for the user's body.

    Deliberately NOT one of the page's tissue shaders. Those carry a
    Volume Absorption node, which is what attenuationColor and
    attenuationDistance actually mean - and a volume shader on an open
    sheet has no inside to fill, so EEVEE rendered the whole body
    surface black. Opaque skin, with the same grain as the rest.
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = srgb(0xD9A98F)
    bsdf.inputs['Roughness'].default_value = 0.78
    bsdf.inputs['IOR'].default_value = 1.4
    for sock, val in (('Sheen Weight', 0.35), ('Sheen Roughness', 0.5)):
        if sock in bsdf.inputs:
            bsdf.inputs[sock].default_value = val

    tex = nt.nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value = 260.0
    tex.inputs['Detail'].default_value = 6.0
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.12
    nt.links.new(tex.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat
