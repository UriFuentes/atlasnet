# Coat of Arms on Selection Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show the selected country's greyscale coat of arms lying flat on the globe, with four switchable entrance animations and temporary scale/opacity controls on the map.

**Architecture:** A pipeline script turns Uriel's grey PNGs into small WebPs + `data/arms.json`. index.html gets an ARMS block: one spherical-patch mesh (built like MK's meshes from globe.gl's own THREE classes) whose vertex shader places it at the country centre and whose fragment shader runs the animation from a time uniform. openCountry(go=true) shows it; deselect paths fade it out.

**Tech Stack:** Python 3 + Pillow (pipeline), globe.gl 2.46.2 / three.js shaders (inline in site/index.html), pytest + Playwright (SwiftShader).

**Spec:** docs/superpowers/specs/2026-12-06-coat-of-arms-design.md

## Global Constraints

- 60 fps on phone and desktop; no per-frame CPU work beyond uniforms; no colour-layer repaint for the emblem.
- Size: 45% of main-body width × scale (0.5–2, default 1), minimum 90 CSS px on screen; opacity 10–100%, default 55%.
- Animations: A power-on, B scan, D engrave, E decode; ~1.3 s in, 0.45 s fade out.
- Temporary controls in a floating map panel `#armsdev` ("COAT OF ARMS · TEMP"), never in #settings; localStorage `atlas-arms`.
- Shown only after a direct selection (openCountry go=true), in News, Economy, Alliances; hidden while a results map (S.el) is on.
- Credit line at the bottom of the country panel: "Coat of arms: Wikimedia Commons · <licence>" linking to the file page.
- Countries without a file show nothing (no placeholder).
- Publish with `shared_live:"public"`, `artifact_title:"ATLAS"`, patch mode; ask before committing.

## Review Focus

- Antimeridian countries (Fiji, Russia, Kiribati): the patch must sit at the label point and not wrap around the globe. → test selects Fiji and checks the mesh centre.
- Rapid re-selection (click A then B within the entrance): the old emblem must not flash back; texture of B only. → test selects two countries 100 ms apart.
- Selecting a country whose image is still loading, then deselecting: nothing appears afterwards. → test deselects before load finishes.
- Results map opened while the emblem shows: emblem hides; closing the results map with the country still selected shows it again (no entrance replay needed).
- Mode switch / tab switch re-renders the panel via openCountry(go=false): emblem stays, animation does not replay.

---

### Task 1: Assets — `pipelines/heraldry/build_site.py`

**Files:** Create `pipelines/heraldry/build_site.py`, `tests/test_arms_pipeline.py`; output `site/img/arms/*.webp`, `site/data/arms.json`; `.gitignore` add `pipelines/heraldry/grey/`.

**Interfaces — Produces:** `site/data/arms.json` = `{ "<country name as in countries.json>": {"f": "img/arms/<key>.webp", "ar": w/h, "w": main-body width in degrees of arc (great-circle, at centre), "c": [lng, lat], "lic": str, "by": str (plain text), "page": url} }`. Key = ISO numeric id, or name with spaces→_ when id is null.

- [ ] Test `test_arms_json`: every entry's file exists, ≤ 80 KB, long side 512 (or smaller source), mode has alpha; names are a subset of countries.json names; the 5 known gaps are absent; Niue's corner pixels have alpha 0.
- [ ] Implement `build(src_dir, manifest, countries, out_img, out_json)`; Niue: flood-fill near-white from the corners to transparent. Main body = largest polygon by area; width = its east–west extent × cos(lat) in degrees.
- [ ] Run the pipeline from `C:\Users\uriel\Desktop\Coats of arms - Grey`, then the test passes.

### Task 2: Surface mesh + animations (ARMS block)

**Files:** Modify `site/index.html` (new ARMS block after RV).

**Interfaces — Produces:** `ARMS.show(name)` (fetch texture if needed, start entrance), `ARMS.hide()` (fade out), `ARMS.suspend(bool)` (results map), `ARMS.opts = {anim:'A'|'B'|'D'|'E', scale, op}`, `ARMS.replay()`; state `ARMS.cur` (name or null), `ARMS.vis` (bool) for tests; added to `window.__atlas.ARMS`.

- [ ] Mesh: 24×24 grid, attribute aO in [-.5,.5]²; uniforms uC (centre unit vector), uE, uN, uW (width in world units), uAR, uU (world units per px, as MK), uMin (90), uT, uT0, uOut (fade start or -1), uA (anim 0–3), uOp, uMap. Vertex: `p = normalize(C + E*x*w + N*y*w/ar) * (R + lift)` with w = max(uW*scale, uMin*uU). depthTest on, depthWrite off, transparent, renderOrder 12 (above tiles, below borders/markers).
- [ ] Fragment animations as in the spec (A uses the RV curve on t = uT-uT0; D edge from 4 taps at 1/256; E block sizes 48,24,12,6,3 then 1, 0.16 s each).
- [ ] Texture cache by name (Map), `premultiplyAlpha`, mipmaps on; stale-load guard: ignore a load whose name ≠ ARMS.cur.

### Task 3: Wiring, map panel, credit

**Files:** Modify `site/index.html` (openCountry, openStory, closeSide, ally group select, results map start/stop, card HTML, new #armsdev markup + CSS).

- [ ] openCountry: `if(go) ARMS.show(name)`; if `name !== ARMS.cur` and not go → `ARMS.hide()`. openStory / closeSide / ally select → `ARMS.hide()`. Results map start → `ARMS.suspend(true)`, stop → `ARMS.suspend(false)`.
- [ ] #armsdev: floating panel over the globe (bottom-left above the legend; phones: above the bottom sheet), radios A/B/D/E, two range inputs with % readouts; changes save to localStorage and call ARMS.replay().
- [ ] Credit line appended to the country card when arms.json has the country.

### Task 4: Tests, frame timing, screenshots — `tests/test_arms_ui.py`

- [ ] Tests: select US → ARMS.vis, ARMS.cur=='United States'; each anim A/B/D/E renders with no page errors (screenshot each at 0.4 s and 1.6 s); closeSide hides; open a story hides; results map hides and restores; Antarctica shows nothing; Fiji centre within 1° of its label point; rapid A→B selection ends with B; tab switch doesn't replay (uT0 unchanged); panel controls persist after reload.
- [ ] Frame timing: perf script rotating the globe with the emblem on vs off; mean frame time difference < 1 ms.

### Task 5: Publish

- [ ] get_artifact → publish_files patch: index.html, data/arms.json, img/arms/*.webp (shared_live public, artifact_title ATLAS); verify live; ask Uriel before commit; update CLAUDE.md (layout + app structure lines).
