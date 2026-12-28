# Clitoral Hood Retraction Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A clitoral hood that retracts as the clitoris engorges and the cylinder pulls, over a glans shaped like a glans.

**Architecture:** Retraction is a remap of the sweep's station parameter: the first third of each labium minus is compressed back toward its junction while every station beyond it keeps its arc-length position, so the posterior labium is pinned by construction. The minora are baked over a 2x5 grid of engorgement x retraction as shape keys and blended with corner weights. The glans keeps its ellipsoid-plus-relief construction and changes only its semi-axes and a distal taper.

**Tech Stack:** Python 3, numpy, Blender 5.1.1 `bpy`. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-28-clitoral-hood-retraction-design.md`

## Global Constraints

- Blender 5.1.1, millimetre scene (`scale_length = 0.001`). One unit is 1 mm.
- **No position moves.** No cup geometry, no cup position, no pose change.
- `stage10.html` is not edited.
- **The complex's registration must not change.** `place.glans_origin()` reads `DIMS['glans']['centre']`, `['pivot']` and `['pivotErect']` - NOT `['semi']`. Changing semi-axes is therefore safe; changing centre or pivot re-registers all ten parts. Do not change centre or pivot.
- New numbers go in `stage10/anatomy.py`, never in `dims.py`, which is a verbatim transcription of the JS.
- Glans relief amplitudes stay as they are: they are sized against bore clearance.
- The air pulse is not modelled. No animation, no timeline, no phase control.
- Checks are standalone scripts in the project's existing style, run with `blender -b stage10.blend -P <script>` or plain `python3` where no scene is needed.
- Every check fails loudly: non-zero exit, with the failing numbers printed.
- **The skin drape is solved at `r = 0` only.** The minora's `'verts'` and `'verts_erect'` stay at the `(0,0)` and `(1,0)` grid points, which is what `build_stage10.py` feeds the drape. This is deliberate and conservative: retraction only moves hood tissue BACK and DOWN, so a sheet solved against the unretracted hood sits at or above the retracted one and cannot uncover it. `check_skin.py` is the proof, not the argument - it must still report 0 deep vertices outside the sheet at every draw-in rung after Task 3.

## Review Focus

Five things the spec implies that no task's happy path exercises:

1. **`r` outside 0..1.** A driver or a stale scene property can hand the remap a negative or >1 value; it must clamp, not produce an inverted path. Test in Task 1.
2. **`r` applied to a path whose first third is shorter than one station.** Degenerate compression must not collapse stations onto each other and produce zero-length faces. Test in Task 1.
3. **Shape-key weights that do not sum to 1.** Corner weights are computed from two floats; rounding can leave a sum of 0.9999 or 1.0001, which scales the whole labium. Test in Task 4.
4. **A retraction value between two baked rungs at full engorgement.** The bilinear blend's far corner is the one most likely to be mis-indexed. Test in Task 4.
5. **The glans at rest vs the hood at `r = 0` on the side with the other noise seed.** The two prepuces carry different seeds; a gap that is positive on the left can be negative on the right. Test in Task 7.

---

### Task 1: The retraction remap

**Files:**
- Create: `stage10/anatomy.py`
- Create: `check_retract.py`

**Interfaces:**
- Produces: `retract_t(t, r)` in `stage10/anatomy.py`, where `t` is a float or numpy array in 0..1 and `r` is a float. Returns the same shape as `t`. Also the constants `HEAD_FRAC`, `R_MAX`, `RETRACTIONS`, `ENGORGEMENTS`.

- [ ] **Step 1: Write the failing test** in `check_retract.py`, runnable as `python3 check_retract.py`, asserting:

```python
t = np.linspace(0, 1, 181)
assert np.allclose(retract_t(t, 0.0), t)                      # identity at rest
post = t >= HEAD_FRAC
for r in (0.25, 0.5, 0.75, 1.0):
    assert np.allclose(retract_t(t, r)[post], t[post], atol=1e-9)   # pinned
    out = retract_t(t, r)
    assert np.all(np.diff(out) >= -1e-12)                     # monotonic
    assert out[0] > retract_t(t, r - 0.25)[0] - 1e-12         # moves back
assert np.allclose(retract_t(t, -1.0), retract_t(t, 0.0))     # clamps low
assert np.allclose(retract_t(t, 7.0), retract_t(t, 1.0))      # clamps high
assert np.all(np.diff(retract_t(np.linspace(0, 1, 5), 1.0)) >= 0)  # coarse path
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 check_retract.py`
Expected: FAIL, `ImportError` or `NameError: retract_t`

- [ ] **Step 3: Implement `retract_t(t, r)` in `stage10/anatomy.py`**

The head of the path - `t < HEAD_FRAC` - is compressed toward `HEAD_FRAC`; everything else is returned unchanged. `r` is clamped to 0..1 first.

```python
t' = HEAD_FRAC - (HEAD_FRAC - t) * (1 - r * R_MAX)   for t < HEAD_FRAC
t' = t                                                otherwise
```

`HEAD_FRAC = 1/3` (the prepuce is the first third, per `vulva.py`). `R_MAX` starts at `1.0` and is pinned down by Task 7's measurement. `RETRACTIONS = (0.0, 0.25, 0.5, 0.75, 1.0)`, `ENGORGEMENTS = (0.0, 1.0)`.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 check_retract.py`
Expected: `ALL RETRACT CHECKS PASSED`, exit 0

- [ ] **Step 5: Commit**

```bash
git add stage10/anatomy.py check_retract.py
git commit -m "The hood retraction remap, with the posterior pinned"
```

---

### Task 2: The sweep accepts a remapped station parameter

**Files:**
- Modify: `stage10/geom.py` (`tube_framed`)
- Modify: `check_retract.py` (append)

**Interfaces:**
- Consumes: `retract_t` from Task 1.
- Produces: `tube_framed(points, seg, radial, section_fn, axis_pt, axis_dir, wrap_at=None, t_map=None)`. When `t_map` is given it is called as `t_map(t)` for each station's curve parameter; the curve is sampled at `t_map(t)` while `section_fn` is still evaluated at the original `t`.

- [ ] **Step 1: Write the failing test**, appended to `check_retract.py`, asserting that a sweep with `t_map=None` and the same sweep with `t_map=lambda t: t` produce arrays equal to 0.0, and that `t_map=lambda t: retract_t(t, 1.0)` produces a different array whose last `seg * (1 - HEAD_FRAC)` stations are unchanged.

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 check_retract.py`
Expected: FAIL, `TypeError: tube_framed() got an unexpected keyword argument 't_map'`

- [ ] **Step 3: Add `t_map` to `tube_framed` in `stage10/geom.py`**

Inside the station loop, `t = s / seg` stays as the MATERIAL coordinate used for `t_grid` and the section; a second value `tc = t_map(t) if t_map else t` is what `curve.get_point_at` and `get_tangent_at` are called with. The tissue keeps its own cross-section and slides along the path; it is not re-tapered.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 check_retract.py`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add stage10/geom.py check_retract.py
git commit -m "tube_framed can sample the curve on a remapped parameter"
```

---

### Task 3: The minora built over the grid

**Files:**
- Modify: `stage10/vulva.py` (`build_vulva`)
- Modify: `build_stage10.py` (the minora shape keys)

**Interfaces:**
- Consumes: `retract_t`, `RETRACTIONS`, `ENGORGEMENTS` from Task 1; `t_map` from Task 2.
- Produces: each minora part dict gains `'states'`, a dict keyed `(engorge, retract)` -> vertex array, for every pair in `ENGORGEMENTS x RETRACTIONS`. `'verts'` stays `(0.0, 0.0)` and `'verts_erect'` stays `(1.0, 0.0)` so existing consumers are unchanged.
- Produces: shape key names on `Minora_L`/`Minora_R`: `engorged` for `(1, 0)`, `hood <r>` for `(0, r>0)`, `engorged hood <r>` for `(1, r>0)`. Nine keys, basis `(0, 0)`.

- [ ] **Step 1: Write the failing test** in `check_hood.py`, run under Blender, asserting `Minora_L` has exactly 9 shape keys with those names, and that the `(0,0)` basis and the `engorged` key still match `exports/stage10-before.glb` and `-after.glb` to 1e-4 mm.

- [ ] **Step 2: Run it to verify it fails**

Run: `blender -b stage10.blend -P check_hood.py`
Expected: FAIL, only 1 shape key found

- [ ] **Step 3: Build the grid**

In `vulva.py`, the existing `build(kw, kt)` gains a retraction argument and passes `t_map=lambda t: retract_t(t, r)` to `tube_framed`. Engorgement stays `(1.0, 1.0)` vs `(1.10, 1.38)` as now. In `build_stage10.py`, add one shape key per non-basis grid point using the existing `add_key(ob, verts, name)`.

- [ ] **Step 4: Rebuild and run**

Run: `blender -b -P build_stage10.py -- stage10.blend && blender -b stage10.blend -P check_hood.py`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add stage10/vulva.py build_stage10.py check_hood.py
git commit -m "Bake the minora over the engorgement x retraction grid"
```

---

### Task 4: One place sets the state

**Files:**
- Create: `stage10/state.py`
- Modify: `check_skin.py`, `check_fit.py`, `compare_to_page.py`
- Modify: `check_hood.py` (append)

**Interfaces:**
- Produces: `set_state(engorge, retract=None)` in `stage10/state.py`. Sets the `engorged` key on every soft part, and sets the minora's nine keys to bilinear corner weights. `retract=None` means "drive it": `retract = engorge`.
- Produces: `corner_weights(engorge, retract)` -> `dict[str, float]`, the key-name-to-weight mapping, so it can be tested without a scene.

- [ ] **Step 1: Write the failing tests**, appended to `check_hood.py`:

```python
for e in (0.0, 0.5, 1.0):
    for r in (0.0, 0.1, 0.25, 0.6, 1.0):
        w = corner_weights(e, r)
        assert abs(sum(w.values()) - 1.0) < 1e-9      # Review Focus 3
        assert all(v >= -1e-12 for v in w.values())
assert corner_weights(1.0, 0.0) == {'engorged': 1.0}
# Review Focus 4: the far corner at full engorgement, between rungs
w = corner_weights(1.0, 0.6)
assert set(k for k, v in w.items() if v > 0) == {
    'engorged hood 0.5', 'engorged hood 0.75'}
```

Plus, in the scene: after `set_state(1.0, 0.6)` the evaluated `Minora_L` lies between the `engorged hood 0.5` and `engorged hood 0.75` shapes at every vertex.

- [ ] **Step 2: Run to verify it fails**

Run: `blender -b stage10.blend -P check_hood.py`
Expected: FAIL, `corner_weights` not defined

- [ ] **Step 3: Implement `stage10/state.py`**

The basis `(0,0)` carries an implicit weight: a key's weight is its bilinear coefficient, and the basis takes the remainder. Weights are computed from the bracketing pair in `RETRACTIONS` and from `engorge` directly, then normalised so they sum to 1.

- [ ] **Step 4: Point the three scripts at it**

`check_skin.set_swell`, `check_fit.set_swell` and `compare_to_page.py`'s engorged path all call `set_state` instead of setting keys by name. `compare_to_page.py` must stop setting EVERY key to 1.0 - with nine additive keys that sums to nonsense and passes silently.

- [ ] **Step 5: Run everything**

Run: `blender -b stage10.blend -P check_hood.py && blender -b stage10.blend -P check_skin.py && blender -b stage10.blend -P check_fit.py`
Expected: all PASS, `check_skin` still 0 deep vertices outside the sheet, `check_fit` still 0 through either wall

- [ ] **Step 6: Commit**

```bash
git add stage10/state.py check_skin.py check_fit.py compare_to_page.py check_hood.py
git commit -m "One shared set_state, so nine shape keys cannot silently pass a check"
```

---

### Task 5: A glans shaped like a glans

**Files:**
- Modify: `stage10/anatomy.py` (add constants)
- Modify: `stage10/clitoris.py` (`_glans`)
- Modify: `check_hood.py` (append)

**Interfaces:**
- Consumes: nothing new.
- Produces: `GLANS_SEMI`, `GLANS_SWELL`, `GLANS_FLATTEN`, `GLANS_TIP` in `stage10/anatomy.py`.

- [ ] **Step 1: Write the failing test**, appended to `check_hood.py`:

```python
lo, hi = glans_bounds()                 # world bbox of Glans, rest state
w, h, L = hi - lo
assert w > L                            # broader than long, not a bullet
assert h < w                            # flattened front to back
cup_before, cx_before = ...             # recorded before the change
assert np.allclose(cup_matrix(), cup_before, atol=1e-9)
assert np.allclose(complex_matrix(cup_matrix()), cx_before, atol=1e-9)
```

- [ ] **Step 2: Run to verify it fails**

Run: `blender -b stage10.blend -P check_hood.py`
Expected: FAIL, `w > L` is false - the glans is 4.0 x 4.0 x 4.8

- [ ] **Step 3: Reshape in `stage10/clitoris.py`**

`_glans` reads `GLANS_SEMI` and `GLANS_SWELL` from `anatomy.py` instead of `DIMS['glans']['semi']` and `['swell']`, and applies a distal taper: vertices past a threshold along the glans axis are scaled in toward it, giving a blunt rounded tip rather than a point. `centre`, `pivot` and `pivotErect` are read from `DIMS` as now and are NOT changed - that is what keeps the registration fixed.

Starting values, to be tuned against check 6 in Task 7: `GLANS_SEMI = (4.8, 3.6, 4.0)`, `GLANS_SWELL` unchanged at `(1.85, 1.85, 2.05)`.

- [ ] **Step 4: Rebuild and run**

Run: `blender -b -P build_stage10.py -- stage10.blend && blender -b stage10.blend -P check_hood.py && blender -b stage10.blend -P check_fit.py`
Expected: PASS, and `check_fit` shows the glans no closer to the bore wall than 0.99 mm

- [ ] **Step 5: Commit**

```bash
git add stage10/anatomy.py stage10/clitoris.py check_hood.py
git commit -m "A glans with anatomical proportions, registration untouched"
```

---

### Task 6: The Hood section in the sidebar

**Files:**
- Modify: `stage10_panel.py`
- Modify: `check_panel.py`

**Interfaces:**
- Consumes: `corner_weights` logic from Task 4, re-implemented in the panel's own embedded copy (the panel is self-contained by design; `check_panel.py` compares the copy against the original).
- Produces: scene properties `stage10_hood` (0..1), `stage10_hood_auto` (bool).

- [ ] **Step 1: Write the failing test** in `check_panel.py`: with `stage10_hood_auto` on, setting `stage10_swell = 0.3` leaves `stage10_hood` at 0.3; with it off, `stage10_hood` holds its own value while swell changes; each named state button lands on its value; and the panel's `corner_weights` agrees with `stage10/state.py`'s over 200 random `(e, r)` pairs to 1e-9.

- [ ] **Step 2: Run to verify it fails**

Run: `blender -b stage10.blend -P check_panel.py`
Expected: FAIL, no `stage10_hood`

- [ ] **Step 3: Add the Hood panel**

A `STAGE10_PT_hood` panel with the slider, a "follow engorgement and the cylinder" toggle, and three buttons for Morris's named states (at rest, starting, fully retracted). When the toggle is on, `_set_swell` also sets the hood. The slider's tooltip says the fully-engorged-hood-forward combination is not a state the body reaches.

- [ ] **Step 4: Update the blend and run**

Run: `blender -b stage10.blend -P update_panel.py -- stage10.blend && blender -b stage10.blend -P check_panel.py`
Expected: `ALL PANEL CHECKS PASSED`

- [ ] **Step 5: Commit**

```bash
git add stage10_panel.py check_panel.py
git commit -m "A Hood section in the sidebar, following engorgement and the cylinder"
```

---

### Task 7: The checks that make it true, and R_MAX

**Files:**
- Modify: `check_hood.py` (the coverage and gap checks)
- Modify: `stage10/anatomy.py` (`R_MAX`, final value)
- Modify: `compare_to_page.py` (expected divergence)
- Modify: `README.md`
- Create: `preview-hood-*.png`, `preview-hoodskin-*.png`

**Interfaces:**
- Consumes: everything above.

- [ ] **Step 1: Write the failing checks** in `check_hood.py`:

Coverage, by ray casting from each glans vertex along its own normal against the union of `Minora_L` and `Minora_R`: high at `r = 0`, **exactly zero** at `r = 1`. Gap at rest: positive everywhere, **measured on both sides separately** (Review Focus 5 - the two prepuces carry different noise seeds). Driven walk: stepping the drive 0 to 1 in 20 steps, the glans never crosses the hood at any step. Symmetry: the two margin positions agree within 0.5 mm.

- [ ] **Step 2: Run to verify it fails**

Run: `blender -b stage10.blend -P check_hood.py`
Expected: FAIL on coverage at `r = 1` being non-zero with `R_MAX = 1.0`, or on the rest gap being negative

- [ ] **Step 3: Pin `R_MAX` and the glans by measurement**

Raise `R_MAX` until coverage at `r = 1` reaches zero against the ENGORGED glans; take the smallest value that does. If the rest gap is negative, adjust `GLANS_SEMI` down within anatomical proportion before considering anything else. Record both measured numbers in `anatomy.py` as comments next to the values.

- [ ] **Step 4: Teach `compare_to_page.py` the divergence**

`Minora_L`, `Minora_R` and `Glans` are listed as diverged by design with their measured distances; the other seven still enforce 5e-05 mm. A part diverging that is NOT on that list is still a failure, and a listed part that has NOT diverged is reported too.

- [ ] **Step 5: Run the whole suite**

Run each of `check_retract.py` (python3), then under Blender: `check_hood.py`, `check_panel.py`, `check_skin.py`, `check_solid.py`, `check_fit.py`, `compare_to_page.py` both states.
Expected: all pass; `check_solid` still 0 parts not closed; `check_skin` still 0 deep vertices outside the sheet at every draw-in rung.

- [ ] **Step 6: Render and document**

Render `hood` and `hoodskin` at the three named states. Update `README.md` with the retraction section, the divergence table, and the measured `R_MAX`.

- [ ] **Step 7: Commit**

```bash
git add -A
git commit -m "Pin R_MAX by measurement, and teach the comparison which parts diverge"
```
