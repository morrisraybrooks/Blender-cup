# blender-mods — stage 10, built in Blender

![The organs seated in the cup, engorged under vacuum](preview-seated-1.png)

*Seated: engorged, under vacuum. The cup is drawn as clear acrylic so
the fit is the subject — the chamber overhead, the bore running up to
the glans, the labia and the vestibular bulbs inside, and the body
drawn up into the cup around them. Rendered from `stage10.blend`;
nothing retouched, nothing moved for the camera.*

| At rest | Engorged, under vacuum |
|:--:|:--:|
| ![](preview-seated-0.png) | ![](preview-seated-1.png) |

The same scene, the same camera, one slider apart. At rest the glans
sits part-way up the bore and the body lies low; engorged, it fills the
bore and the body is drawn up into the chamber around it. Measured, not
posed: **0.99 mm** off the bore wall at the closest point, **0.42 mm**
off the shell, nothing through either.

## The parts on their own

![The erectile complex, engorged](preview-complex-1.png)

*The erectile complex at full engorgement: glans, body, crura and the
vestibular bulbs. The red and blue tracery is the vein network, carried
as a colour attribute off the generator and multiplied into the shading.*

| | |
|:--:|:--:|
| ![](preview-tissue-1.png) | ![](preview-skinonly-1.png) |
| **Soft tissue** — labia majora and minora, engorged | **The body sheet** — draped over the organs, filling the cup |

Stage 10 is generated **natively in Blender** here. No browser, no
export, no GLB in the pipeline: `stage10/` is a port of
`clitoris-stage10.js` and `vulva-stage10.js`, so the same measured
numbers and the same noise produce the same mesh.

Nothing in the fit pages was changed to make this work.

## Build it

    cd blender-mods
    blender -b -P build_stage10.py -- stage10.blend

About 3 minutes. Then open `stage10.blend`.

| What | Where |
|---|---|
| Cup (Shell, Chamber, Cylinder) | collection **Cup** |
| Glans, body, crura | collection **Erectile** |
| Vestibular bulbs | collection **Bulbs** |
| Labia majora and minora | collection **Soft tissue** |
| Skin, covering the organs | collection **Skin** |
| Engorgement | shape key **engorged**, 0→1, on every soft part |
| Units | 1 Blender unit = 1 mm, scene set to millimetres |
| Vein cords | colour attribute `cords`, multiplied into the base colour |
| Materials | the page's MeshPhysicalMaterials as node trees, driven by `swell` |
| Every part | a closed solid — capped and welded |

The cup is rigid and has no shape key. The complex is placed on the
bore exactly as `stage10.html` places it at its seated pose.

## The sidebar

Press **N** in the 3D viewport, tab **Stage 10**: a Show toggle per
part — Cup, Erectile tissue, Vestibular bulbs, Labia, Skin plane — and
an Engorged slider with Before / After buttons that drives the shape
key on all ten soft parts at once. The page's own controls, in Blender.

It lives in the file as a registered text datablock,
`stage10_panel.py`. Blender runs it when the file opens **only if
scripts are allowed**: there is an Allow Execution prompt in the
header, or turn on Preferences → Save & Load → Auto Run Python
Scripts. Without it the panel is simply absent and the same toggles are
still in the Outliner, one checkbox per collection — nothing is lost
but the slider.

## The skin

The body the cup works against: a sheet that **covers the organs**, and
that **fills the cup when engorged — except up the clitoral cylinder**,
because that much vacuum on the clitoris hurts.

It has the same `engorged` shape key as everything else, so the one
slider moves tissue and skin together.

**Where it sits.** On the shell's own contact face, measured at build
time: `Shell.stl` is a closed solid with no open rim to read, but it
has a flat band of body-facing faces — 936 of them, 626 mm² — lying at
**z = −1.725 mm** in cup coordinates. The sheet is a 1.5 mm grid
(22 720 vertices) on that plane, 212 × 227 mm, and moves with the cup.

**At rest** it lies on the rim plane or on the tissue beneath it,
whichever is higher, and bulges over the crura where they run out past
the cup's footprint.

**Engorged** it goes to the cavity ceiling, 0.3 mm off the cup's inner
wall — but inside the cylinder it keeps the resting rule and simply
follows the tissue.

### What it measures

Run `blender -b stage10.blend -P check_skin.py`. Every claim is a ray
cast, not an opinion:

| Claim | Measured |
|---|---|
| Covers the deep structures | **0** vertices of corpus, crura or bulbs outside the sheet, in **both** states |
| Fills the cup | median gap to the cup's inner wall **0.57 mm** (mean 0.36 mm) |
| Leaves the cylinder alone | in the bore the sheet moves **19.4 mm** between states while the tissue under it moves **29.4 mm** — it follows the tissue and is never drawn further |
| | sheet top in the bore **46.4 → 47.5 mm**; the cylinder runs from its mouth at 8.25 mm to its dome at 70 mm |

Two numbers it reports rather than hides:

- **The rim presses into tissue in 28 cells, worst 2.16 mm.** Where
  the cup's contact band and the tissue disagree, the model covers the
  tissue and counts the overlap. That is a fit result, not a rendering
  choice.
- **61 cells have tissue nearer the cup than the sheet's thickness and
  clearance allow, worst 23.1 mm.** Checked, not assumed: the only
  parts with no cup above them are the **labia** — 121/1685 sampled
  majora vertices and 450/1070 minora — which run past the cup to the
  perineum. Every deep structure is inside the cup. These are exactly
  the compliant parts `vulva-stage10.js` keeps out of the page's rigid
  fit check.

### What it is not

- **A height field.** It covers what lies under it, never the sides of
  anything. That is right for the deep structures and wrong for the
  glans and minora — which do not need it: inside the bore those *are*
  the exposed surface, drawn up into the cylinder, and the sheet meets
  them at the mouth and stops. The majora are the body's own outer skin
  for the same reason.
- **A curved body.** Flat where the rim is flat, wrong further out. It
  is a grid, so it can be sculpted into a real mons later.
- **In any fit check.** Nothing measures against it yet.

### Three things the check caught

Each one built a plausible-looking sheet, and only the ray count found it.

- **Pinning the rim band** held the sheet flat while the crura ran
  10 mm above it.
- **Clamping to the cup's ceiling** pushed the sheet *under* the
  corpus by 13.6 mm and the crura by 4.4 mm. Coverage is now
  structural: whatever else sets the height, the sheet is never put
  below the tissue.
- **A 1.5 mm grid cannot resolve a near-vertical wall.** Beside the
  glans the corpus rises 5 mm in 0.6 mm of travel, so rays cast at
  grid points missed it and 379 vertices stood proud. No change to the
  rules moved that number. The tissue vertices now raise the corners
  of the cell they fall in, which makes coverage a property of the
  construction rather than of the resolution.

## The materials

The page's `MeshPhysicalMaterial` values, rebuilt as node trees in
`stage10/shading.py`, value for value:

| In the page | In Blender |
|---|---|
| colour, roughness, ior | Principled, directly |
| sheen / sheenColor / sheenRoughness | Principled's sheen inputs |
| clearcoat / clearcoatRoughness | Principled's coat inputs |
| transmission | Transmission Weight |
| attenuationColor + attenuationDistance | a Volume Absorption shader — which is what those two mean |
| bumpMap (canvas grain) + bumpScale | Noise Texture → Bump |
| vertexColors | the `cords` attribute, **multiplied** into the base colour |

Two things that were simply missing before:

- **The vein cords were being thrown away.** They were computed, baked
  into a colour attribute by the builders, and never connected to
  anything — present in the relief, absent in the colour.
- **Engorgement did not change the shading.** The page darkens the
  tissue as it fills and makes it pass *less* light, not more: it is
  full of blood. Colour, transmission and attenuation distance are now
  driven off a scene property `swell`, the same 0→1 the sidebar sets,
  so shading follows the shape key instead of sitting at the resting
  values.

Volume absorption needs volumetrics on in EEVEE; `preview.py` turns
them on, and so should you in the viewport.

## Closed solids

Every part is now watertight — `blender -b stage10.blend -P check_solid.py`:

    Body    7338 verts   0 boundary  closed,  2323 mm3
    Crus_L 12226 verts   0 boundary  closed,  4256 mm3
    Bulb_L 12922 verts   0 boundary  closed,  3490 mm3
    Glans   6818 verts   0 boundary  closed,   432 mm3
    Majora_L 18338 verts 0 boundary  closed, 37109 mm3
    parts that are not closed: 0

Capping the tube ends was not enough, and the boundary count said so: a
crus still had 384 open edges after two caps that could account for a
handful. The sweep emits `radial+1` columns where the last **repeats**
the first — the seam — as separate vertices at the same place, so the
tube never joins up; the sphere does the same at its poles, where 97
vertices share one point. three.js does not care, because it is drawing
rather than measuring. Both states are welded with one mapping taken
from the resting positions, so the shape key stays in step.

The skin is still an open sheet, by design: it is a surface, not a body.

## The skin's edge

Two different scallops, and only the second one was the one in the
render.

1. **Where the sheet leaves the rim.** Relaxed over a 3-cell band.
   A wider one (6 cells, 30 passes) smoothed the cliff but slackened
   the fill with it — the median gap under the cup went from 0.57 mm
   to 1.70 mm, because most of the filled region was inside the band.
   Narrow and fewer gets the same edge and a fill that still touches:
   **median 0.63 mm**.
2. **Where the sheet leaves bare tissue.** The labia reach out past
   the cup — `check_skin` counts 450 of 1070 minora points with no cup
   above them — so out there the sheet is draped over tissue, and a
   cell is raised the moment any tissue vertex lands in it. At 1.5 mm
   that makes the silhouette a staircase. Relaxed over 6 cells and 60
   passes, but **only where there is no cup above**, so the fill is
   untouched, and clamped from below by the tissue, so no number of
   passes can uncover anything.

What is left, measured: a mean cell-to-cell step of **0.38 mm at rest
and 0.66 mm engorged**, over 1.5 mm cells. The large steps that remain
are real walls — the cup rim and the bore — not roughness. Some
stair-stepping is still visible on the outer flank of one majus, where
the cup is overhead and the relaxation deliberately does not reach.

The body falls away past the cup by an invented cosine (`MONS_DROP`,
`MONS_RUN`), applied last and only where there is neither cup nor
tissue.

## The fit check, in Blender

`blender -b stage10.blend -P check_fit.py` runs the same test as the
page's "Check fit in both states", by the same definitions. Compared
against the page itself:

| | Blender | the page |
|---|---|---|
| Bore wall clearance, engorged | 0.99 mm | 0.9 mm |
| Through the bore wall | 0 | 0 |
| Shell clearance, engorged | 0.42 mm | 0.7 mm |
| Through the shell | 0 | 0 |
| Glans and shaft drawn into the bore | 90 % | 90 % |

The clearances differ by a few tenths because sampling is every 11th
vertex and the Blender meshes are welded, so the 11th vertex is not the
same vertex. Nothing through a wall, in either tool, in either state.

**Two traps in this check, both caught by disagreeing with the page.**

- **The complex is re-registered on the bore in each state.**
  `placeClitoris()` centres it using the glans's *current* position, so
  the alignment belongs to the state it last ran in. Measuring the
  engorged shape through the resting alignment reported **52 samples
  through the bore wall that are not there** — the page's own comment
  records the same trap costing it a contradictory reading. The page's
  *view* does not re-place, so the Blender model matches the view and
  the check re-registers for itself (2.82 mm).
- **One ray is not enough to decide escape.** A single ray that clips
  an edge or a shared vertex counts a crossing twice. One such fluke in
  4574 samples reported tissue through the shell that a second seed
  could not find. Escape is now decided by majority from three seed
  points, the same way the page makes its parity test robust.

The labia are not measured, exactly as in the page: soft tissue is
compliant, and a rigid check would report hundreds of samples through
the shell — true geometrically, meaningless physically.

## Running it

    blender -b -P build_stage10.py -- stage10.blend     # build
    blender -b stage10.blend -P check_fit.py            # clearance
    blender -b stage10.blend -P check_solid.py          # watertight?
    blender -b stage10.blend -P check_skin.py           # coverage
    blender -b stage10.blend -P check_panel.py          # the sidebar
    blender -b stage10.blend -P preview.py -- out.png 1 seated

Built and checked against Blender 5.1.1. The scene is in millimetres
(`scale_length = 0.001`), so one Blender unit is 1 mm.

`cup/` holds the three printed parts the model is fitted to. They are
nested: the Cylinder (the bore) sits inside the Chamber, which sits
inside the Shell. That is why switching one off on its own often
changes nothing you can see — use **Only** in the sidebar, or turn on
**Clear cup**.

To change the sidebar without regenerating every mesh:

    blender -b stage10.blend -P update_panel.py -- stage10.blend

## The sidebar

Press **N** in the 3D viewport, tab **Stage 10**. Five panels:

| | |
|---|---|
| **Show** | collections, and the three cup parts one at a time |
| **State** | engorgement, together or by group — and the vacuum: how far the body is drawn into the cup |
| **Fit** | the page's seated pose, live: depth, height, reach, pitch, scale, drop |
| **Measure** | nearest approach to the cup, on demand |
| **View** | clear cup, ghosted skin, x-ray, and a cutaway plane |

**What the sidebar can and cannot do is the whole design.** A control
is instant only if it is a rigid move or a material. The fit controls
qualify: the cup is an object matrix and the organs were baked in world
space, so changing the pose recomputes two 4×4s and moves things —
nothing is regenerated, nothing is approximated.

Three things are deliberately *not* sliders, because they are baked
into the mesh and a control that silently lied about them would be
worse than none:

- the rest and stand tilt angles, built into the curves
- the skin drape, raycast against wherever the cup *was*
- the engorged shape itself, which is a shape key

Move the cup and the skin no longer belongs to it. The panel says so,
in the panel, rather than letting you find out from a render.

## Draw-in: how far the vacuum takes the body

The setting that matters most while a cup is being designed, because it
decides whether the cup seals and how much tissue it actually takes.

It is **not** a scaled version of the full state. Eight depths — 5, 10,
15, 20, 25, 30, 40 mm and unrestricted — are each a full re-solve of
the drape at that limit, baked as shape keys; the slider blends the two
rungs a value falls between, which is a straight line between two
correct answers rather than a guess stretched from one. The raycasting
against the cup and the tissue does not depend on the limit, so the
whole ladder costs almost nothing to build.

Two guarantees hold at every rung, and are checked at every rung:

- **The floor always wins.** A shallow draw-in cannot uncover tissue —
  `check_skin.py` reports 0 deep vertices outside the sheet at all
  eight settings. You can see it in the numbers: between 5 and 25 mm
  the mean rise climbs 3.1 → 11.6 mm while the *maximum* stays pinned
  at 25.5, because there the labia are holding the sheet up, not the
  vacuum.
- **The bore is untouched.** The sheet follows the tissue up the
  cylinder and is never drawn past it, at any setting. Pulling the
  clitoris up the bore under that much vacuum would hurt.

`check_panel.py` confirms each rung lands exactly on its own solved
shape (worst 3.8e-06 mm), that the slider is monotonic, and that a
value between two rungs stays between their two solutions.

**Measure re-registers, and has to.** The page centres the complex on
the bore from where the glans currently is, so its own fit check
re-places before measuring, while its *view* does not. Measuring the
model as it stands therefore reports the engorged shape through the
resting alignment: that read **0.00 mm** against the bore when the real
answer is **0.99**. Not a tight fit — a misaligned measurement. The
button applies the shift, and says by how much. It agrees with
`check_fit.py` to the sampling: 0.98 vs 0.99 mm at the bore, 0.48 vs
0.42 at the shell.

The cutaway is a boolean, which only became possible once every part
was watertight: a boolean against an open surface has no inside to
subtract.

The cup parts are nested — Cylinder inside Chamber inside Shell — so
each has an **Only** button beside its toggle. A toggle that is working
perfectly looks broken when the thing it hides was never visible.

**The panel carries its own copy** of the seated pose and the placement
maths, because a `.blend` has to work when it is opened somewhere the
source tree is not. `check_panel.py` compares that copy against
`stage10/place.py` over 200 random poses and exercises every control.
It earned its keep on the first run: the glans constants in the panel
were invented rather than copied, and the complex was landing **64 mm**
away.

## The hood, and the glans under it

The clitoral hood retracts. At rest it covers the glans; as the
clitoris engorges and the cylinder's vacuum pulls, it draws back; at
full vacuum the glans stands clear.

![hood covered](preview-hood-covered.png)
![hood clear](preview-hood-clear.png)

The prepuce is not a separate object. It is the first third of each
labium minus, and `vulva.py` records why: modelled separately it was
two closed tubes in the same place, and the surface over the glans
came out crumpled and holed. So retraction cannot slide a hood - it
has to move the tissue that IS the hood.

It does that by remapping the sweep's station parameter. The first
third is compressed toward the junction where the prepuce becomes the
labium proper; everything past that point is returned exactly as it
came in. The posterior labium therefore cannot move, not because it is
corrected afterwards but because nothing computes a new value for it.
Measured: **0.00e+00 mm**.

Retraction is its own axis, not a function of swelling. The cylinder
can pull the hood back before there is much engorgement, which is the
order of operations for this cup: the chamber's near-constant vacuum
over the labia holds the cup on the body, that holds the cylinder in
place, and the cylinder then works the clitoris. Ten states are
solved - engorgement {0, 1} x retraction {0, 0.25, 0.5, 0.75, 1} - and
blended with weights that sum to one.

**The air pulse is not modelled.** Morris asked for it to be left out.

### The sidebar

The **Hood** section follows the vacuum by default. Turn Follow off to
place the hood by hand, which can reach a state the body cannot - hood
forward on a fully engorged glans, where the glans crosses the hood.
That is deliberate, and the panel says so on screen rather than hiding
it.

### The glans

The page's glans is a 4.0 x 4.0 x 4.8 ellipsoid: longer than it is
wide, which is a bullet. The real one is broader than long, flattened
front to back, and sits on a slight neck. It is now 9.74 wide, 7.93
front to back, 8.64 long.

Its transverse width is measured, not chosen. At the reference's full
breadth the engorged glans came within **0.12 mm** of the bore wall -
nothing through it, but touching, and this cup is being built. The
figure now is **0.99 mm**, which is the shaft's own clearance and so
the floor for the whole intake.

Reshaping the glans does **not** re-register the complex: `place.py`
reads the centre and the pivots, never the semi-axes. `registration.json`
records the baseline and `check_hood.py` asserts it, because an
accidental edit to the centre would move all ten parts at once and
look like a modelling choice. Measured: **0.00e+00 mm**.

### What the checks say

| | |
|---|---|
| hood covering the glans, engorged | 39% forward, 27 / 7 / 2 / 1% as it retracts |
| of that covering hood, shed by full retraction | **97.5%** |
| glans vertices inside either labium, at rest | **0** |
| ... anywhere on the driven walk 0 to 1, in 21 steps | **0** |
| posterior labium displaced by retraction | **0.00e+00 mm** |
| the two sides | 3841 vertices each, means 18.20 and 18.42 mm |
| parts still matching the page | 9 of 10, within 1e-04 mm |

Coverage never reaches zero however far the hood goes back, and it
should not: the last ~1% of the glans faces the *posterior* labium,
which does not move. The plan asked for zero and the measurement
corrected it.

## Files

    build_stage10.py     the entry point: meshes, keys, materials, placement
    stage10_panel.py     the N-panel sidebar, stored inside the .blend
    stage10/skin.py      where the sheet sits and how finely it is divided
    stage10/drape.py     the drape: coverage, the fill, and the bore
    stage10/shading.py   the page's materials as node trees
    stage10/place.py     where the cup and complex sit, shared with the check
    check_skin.py        the skin's own checks
    check_solid.py       is every part closed?
    check_fit.py         clearance, against the page's definitions
    check_panel.py       the sidebar: its maths and every control
    update_panel.py      swap the sidebar into a built .blend
    compare_to_page.py   the check against the page
    preview.py           quick renders
    stage10/jsmath.py    CatmullRomCurve3, Frenet frames, hash2, sphere/tube grids
    stage10/detail.py    mulberry, vessels, groove, rugae, follicles, fold section
    stage10/geom.py      the two sweeps: Frenet-framed and bore-framed
    stage10/dims.py      the measured numbers, transcribed
    stage10/clitoris.py  glans, body, crura, bulbs
    stage10/vulva.py     labia majora and minora
    exports/             captures of the page, reference data for the check

`dims.py` is the only place the two models can drift apart. If the JS
numbers change, change these and nothing else.

## Three things that were wrong, and how they were caught

None of these showed up as an error. All three built a plausible-looking
model, and the vertex comparison is what found them.

**hash2 loses bits, on purpose.** The JS multiplies an int32 by
1274126177 as a *double*, so products above 2^53 round. Doing it in
exact integer arithmetic gives the same shapes with different lumps on
them. `to_int32` reproduces the rounding, and hash2 now agrees
bit-for-bit.

**A tie in the Frenet frame.** three.js picks the initial normal by
testing x, then y, then z with `<=`, so a tie goes to the *last* axis.
The bulb path's first tangent has `|x| == |z|` exactly. Picking the
first instead rotated each bulb about its own axis: station centres
still matched, ring radii still matched, and every lobe was up to
12.7 mm out of place.

**The glans pivot swings too.** `rotPivot()` in the JS rotates the
glans pivot about the genu, not just the shaft. Leaving it put the
whole complex 17.5 mm out, because `stage10.html` reads the glans
origin to decide where the bore-axis correction goes.

## What is not ported

- **The page's renderer.** The materials carry the same values, but
  EEVEE is not three.js: expect a family resemblance, not a match.
- **A curved body.** The fall-away past the cup is an invented cosine
  (`MONS_DROP`, `MONS_RUN` in `drape.py`) — the only invented shape in
  the project, and labelled as such. Nothing depends on it: the fit,
  the fill and the coverage are all inside the cup.
- **The sheet's outer flank.** Still slightly stepped where the cup is
  overhead, because relaxing there would slacken the fill.
- **A printable assembly.** Each part is a closed solid now, but they
  interpenetrate: the body meets the crura, the skin passes through
  the labia. A print needs them unioned first.
