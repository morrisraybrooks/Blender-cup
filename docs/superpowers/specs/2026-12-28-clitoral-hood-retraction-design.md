# The clitoral hood that retracts, and a glans worth looking at

2026-12-28

## Intent, and why

The cup pulls a vacuum through the cylinder and the chamber. Under it
the clitoris engorges and is drawn out of its hood. Morris needs to see
that happen in the model, because it is what tells him whether the bore
he has designed leaves the hood anywhere to go.

Stated by him, in his words: the hood is **normal at rest**; **retracted
slightly** when vacuum is applied and the clitoris starts to engorge;
and **completely retracted** when the glans is under full vacuum and
fully engorged.

Alongside it: the glans and hood should be **more anatomically
correct**. Today they are not, and they are the part of the model you
look at first.

## What is there now

- Each labium minus is ONE swept tube, 180 stations x 64 radial. **The
  prepuce is the first third of that path**, not a separate mesh. The
  module says why: modelled separately it was two closed tubes in the
  same place, and the surface over the glans came out crumpled and
  holed.
- The glans is an ellipsoid, semi-axes `[4.0, 4.0, 4.8]` mm, swelling
  by `[1.85, 1.85, 2.05]`. It is **longer than it is wide** - a bullet.
- The glans and the prepuce **interpenetrate**. Neither covers the
  other; they occupy the same space and the render shows hard edges
  where they cross.
- Everything is a verified port: the model matches stage10.html to
  5.0e-05 mm, and `compare_to_page.py` enforces that.

## Goals

1. Hood retraction driven by engorgement AND vacuum, continuous, with
   the three states above landing where Morris described them.
2. At rest the glans sits INSIDE the hood, with a gap - not crossing
   through it.
3. A glans with anatomical proportions: broader than long, blunt
   tipped, slightly flattened front to back.
4. Visible with and without the body skin.
5. Every claim measured, in the style of the rest of this project.

## Non-goals

- The cup. No geometry, no position, no pose changes. (Standing rule.)
- The majora, the bulbs, the crura, the corpus: untouched.
- The page. stage10.html is not edited.
- Photo-realism. This is a fit model, not a render.

## Anti-goals - what would make this a failure even if it ran

- **A hood that retracts by eye but cannot be measured.** If it cannot
  answer "does the hood have room to move inside this bore", it has
  missed the point of the request.
- **Dragging the rest of the labium.** If retracting the hood moves the
  posterior labium, the fold is being deformed rather than the hood
  retracted.
- **Uncovering by accident.** If a DRIVEN retraction setting puts the
  hood through the glans, or the glans through the hood, it is worse
  than what is there now. (The one overridden state that may cross is
  named and accepted below.)
- **Silent divergence.** The model stops being an exact port at two
  parts. If that is not stated and checked, every later number is
  suspect.

## Constraints

- Blender 5.1.1, millimetre scene, EEVEE. Existing module layout.
- The prepuce cannot become a separate object: already tried, already
  failed, reason recorded in `vulva.py`.
- Bore clearance is 0.5 mm in the page's own terms and 0.99 mm as
  measured here. Glans relief amplitudes are deliberately ~0.12 mm.
  Any reshaping has to keep the glans clear of the cylinder.
- Shape keys blend additively from one basis, so anything with two
  independent axes needs corner weights, not a single slider.

## Approaches

Four were considered. One was dropped before costing.

**D - a separate prepuce object that slides.** Dropped. Already built
once in the JS and abandoned: two closed tubes in the same place gave a
crumpled, holed surface over the glans. The current single-tube design
is the fix for exactly this.

**A - parameterise the hood in the generator and bake a ladder.**
A retraction parameter compresses the first third of the minora path
off the glans. Several levels baked as shape keys, blended in the
panel, as draw-in already works. Real re-solve per level; measurable.
Slowest, and touches the generator.

**C - a Blender lattice over the hood.** No generator change, fastest,
art-directable. Rejected: it cannot answer whether the hood has room to
retract inside the bore, which is the question being asked.

**B - resample the sweep over a shorter span. CHOSEN by Morris.**
Same 180 stations, the path's start moved back, so the covering edge
genuinely moves - which is literally what a retracting hood does. The
most anatomically honest of the three and the simplest maths.

Its risk, named when it was offered: moving the start can drag the
whole labium forward. **My call, inside B:** compress the first third
rather than translate the sweep, so the posterior two thirds keep their
arc-length positions and are pinned by construction. This is checked,
not asserted - see Checks.

## The design

### Retraction, as a parameter

`r` in 0..1 on the minora builder. `r = 0` is today's hood. At `r`, the
path is resampled so that the first third's arc length is scaled by
`(1 - r * R_MAX)` while every station beyond the first third keeps the
arc-length position it has at `r = 0`. Station count stays 180, so the
topology is identical at every value and the results can be shape keys.

`R_MAX` is the deepest retraction, chosen so that at `r = 1` the hood's
free margin clears the engorged glans entirely. Its value is found by
measurement, not picked - see Checks.

### Two axes, not one

Vacuum can pull the hood back before there is much engorgement, so
retraction is not a function of engorgement alone. The minora are baked
over a **grid**: engorgement in {0, 1} x retraction in {0, 0.25, 0.5,
0.75, 1}. Ten solves, nine shape keys, basis at (0, 0). A state is four
corner weights, bilinear - the same trick the draw-in ladder uses in one
dimension.

### Which vacuum

The cup is a TWO-PART vacuum device, and anything here that says
"vacuum" has to say which one.

- **The chamber**, over the labia minora, runs a near-constant vacuum.
  Its job is retention: it draws the minora in, holds the cup on the
  body, and that grip is what keeps the clitoral cylinder in place.
  **This is what the skin draw-in ladder already models.**
- **The cylinder**, over the clitoris, is the variable one. It draws
  the clitoris up the bore. **This is what drives hood retraction.**

The order matters and is worth stating: chamber vacuum attaches the
cup, which holds the cylinder in position, and only then does the
clitoris engorge.

**The air pulse is out of scope.** The cylinder's vacuum can be
modulated after engorgement to give an air-pulse effect. Morris was
asked directly on 2026-12-28 whether to model it and said no - he
wanted the two-part plan recorded, not a time axis in the model. No
animation, no pulse-phase control, no timeline.

### What drives it

The panel already carries engorgement (0..1) and draw-in (mm, the
vacuum). Retraction is driven from both:

    r = max(engorge, cylinder_vacuum)

In the model today there is one vacuum control, the draw-in ladder,
which is the CHAMBER. Since the chamber is near-constant in use and the
cylinder is the one that varies, the hood's manual slider IS the
cylinder vacuum as far as this model is concerned, and the driven
default ties it to engorgement:

    cylinder_vacuum = draw_in / FULL_AT, unless overridden

so that either alone can start the hood moving and both together take
it all the way. This lands Morris's three states:

| State | engorge | vacuum | r |
|---|---|---|---|
| At rest | 0 | 0 | 0 - hood normal |
| Vacuum on, starting to fill | ~0.3 | ~0.4 | 0.4 - slightly retracted |
| Full vacuum, fully engorged | 1 | 1 | 1 - completely retracted |

A manual override on the slider is kept, so the hood can be moved on its
own to look at it.

### The glans

Reshaped toward anatomy, keeping the existing ellipsoid-plus-relief
construction:

- **broader than long**: the transverse semi-axis becomes the largest,
  reversing today's bullet
- **slightly flattened** front to back
- **blunt tip**: a taper on the distal end rather than a point
- the relief amplitudes stay as they are - they are sized against the
  bore clearance on purpose

Exact semi-axes are tuned against the reference and against the bore
check, not picked in advance. The constraint they must satisfy is in
Checks.

### Where the glans sits

At `r = 0` the glans must be inside the hood with a gap. If reshaping
alone does not achieve it, the glans is seated deeper along its own
axis - it has a pivot and a tilt already - rather than the hood being
inflated to swallow it.

### Divergence from the page

`Minora_L`, `Minora_R` and `Glans` stop matching stage10.html.
`compare_to_page.py` is changed to list those three as **diverged by
design**, print how far they have moved, and keep enforcing 5e-05 mm on
the other seven. A diverged part that was NOT expected to diverge is
still a failure.

### The sidebar

A **Hood** section: a retraction slider in 0..1, buttons for the three
named states, and a toggle for "follow engorgement and vacuum" versus
manual. Renders with and without the body skin already exist as the
`hood` and `hoodskin` views in `preview.py`.

## The one Morris decided

**The hood is sized to the reference, not to the worst reachable
state.** It covers the glans at rest as a close cowl, the way the
reference photograph shows it, rather than being inflated until it
could swallow a glans at full engorgement.

The consequence, accepted knowingly: the manual hood slider can reach
(fully engorged, hood forward), which the body never reaches - under
vacuum the hood retracts as the clitoris fills - and in that one
combination the glans crosses the hood. The slider says so. Every
DRIVEN state is correct, and that is what the checks test.

This is why check 4 below is written against `r = 0` with the glans at
rest, and check 3's `R_MAX` is chosen against the engorged glans.

## Calls made after the builder check

A fresh builder read this document and asked eight questions. Seven are
settled here; they are calls, not things Morris chose.

**1. Reshaping the glans must NOT move anything else.**
`place.complex_matrix` derives the whole complex's registration on the
bore from where the glans origin is - this is the bug that once put the
complex 17.5 mm out. New semi-axes would therefore re-register all ten
parts, and check 7 would fail for reasons having nothing to do with
shape. So: **the registration point is pinned to its present value**
and the glans is reshaped around it. The standing rule on this project
is that no position moves, and that includes positions derived from a
shape. Glans work is a local edit.

**2. The minora grid is needed regardless of how `r` is driven.**
Its two axes are engorgement and retraction, and a labium's own
thickness under engorgement is independent of whether the hood has
moved. Ten solves stand.

**3. The engorgement/draw-in coupling stays as it is.**
The master slider sets `draw_in = FULL_AT * swell` on purpose - the
same vacuum does both. With it, `vacuum == engorge` and
`r = max(engorge, vacuum)` collapses to one variable, which is correct:
Morris's middle state is "vacuum applied AND starting to engorge", and
at engorge 0.3 that gives r = 0.3, slightly retracted. The Hood
slider's manual mode is how any other combination is reached.

**4. One place sets the state, and everything uses it.**
`check_skin`, `check_fit` and `compare_to_page` each reach for a shape
key literally named `engorged`, and `compare_to_page --engorged` sets
EVERY key to 1.0 - which with nine additive retraction keys would sum
to nonsense and produce a silently wrong pass. So: the minora keep a
key named `engorged` meaning the (1, 0) corner, the corner weights go
through a single shared `set_state(engorge, retract)` helper in one
module, and all three scripts are changed to call it. This is the
single most likely way for this work to break a check without anyone
noticing.

**5. The drape is solved once per draw-in rung, not per combination.**
Each rung already implies a vacuum, and `r` is driven from vacuum, so
each rung has one retraction. Eight solves, as now - not 8 x 5.

**6. The reference photograph is not going into the repository.**
It is a real person's anatomy and the repository is public. The glans
is shaped from the features described - broader than long, blunt
tipped, slightly flattened - plus published measurements, and tuned
against check 6.

**7. "The hood" means the union of both prepuces.**
Coverage is ray-cast against `Minora_L` and `Minora_R` together, and
the free margin is the start-station ring of each tube. The two sides
carry different noise seeds, so they will not be identical: the
measured margin positions must agree within 0.5 mm, which is checked.

**8. The new numbers get their own module.**
`dims.py` declares itself a plain transcription of the JS so that the
JS can be re-transcribed over it, and none of these numbers exist in
the JS. The glans semi-axes, the taper, `R_MAX` and the retraction grid
go in a new `stage10/anatomy.py`, which the diverged parts read. That
keeps re-transcription possible if the page ever catches up.

## Checks

Every one of these fails loudly rather than printing a number nobody
reads.

1. **The posterior labium is pinned.** Across all five retraction
   levels, every station beyond the first third moves < 0.01 mm.
2. **Retraction is monotonic**: the hood's free margin moves
   progressively off the glans, never back toward it.
3. **Covered at rest, clear at full.** The fraction of the engorged
   glans covered by the hood, measured by ray casting, is high at
   `r = 0` and zero at `r = 1`. `R_MAX` is chosen as the smallest value
   that reaches zero.
4. **No interpenetration at rest.** At `r = 0` with the glans at rest,
   the gap between glans and hood is positive everywhere it is
   measured. NOT required at (engorge = 1, r = 0): that state is
   unphysical and reachable only by overriding the slider - see
   "The one Morris decided".

4b. **Every driven state is clean.** Walking the drive from 0 to 1 -
   where engorgement, vacuum and retraction move together as they do
   in use - the glans never crosses the hood at any point on that
   walk. This is the check that the accepted compromise above does not
   leak into normal operation.
5. **Still closed.** `check_solid.py`: zero boundary edges on every
   part, as now.
6. **Still fits.** `check_fit.py` at every corner of the grid: nothing
   through the bore wall, and the glans no closer to the cylinder than
   it is today.
7. **Still a port everywhere else.** `compare_to_page.py`: seven parts
   at 5e-05 mm, three listed as diverged with their distances.
8. **Still covered.** `check_skin.py`: zero deep vertices outside the
   sheet, at every draw-in rung, as now.

## Left to the builder

- The arc-length resampling itself, and whether the first third is
  measured in path parameter or in true arc length. Arc length is
  likely, since the path is unevenly spaced.
- The exact semi-axes and taper for the glans, tuned against the
  reference image and check 6.
- The value of `R_MAX`, found by check 3.
- Whether the hood's free margin needs a thinning taper to read as an
  edge rather than a tube end, once retraction is working.
