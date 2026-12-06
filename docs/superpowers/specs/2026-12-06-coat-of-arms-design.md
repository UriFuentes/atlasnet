# Coat of arms on country selection — design

Date: 2026-12-06 · Status: approved by Uriel (2026-12-06)

## Intent

When a user directly selects a country (click on the globe or a country in a list), its coat of arms appears in
greyscale, lying flat on the globe at the country's centre, like the reference screenshot (US with the Great Seal
over it). It is a visual identity cue for the selected nation; it carries no data.

## Decided with Uriel

- Placement: flat on the surface (curves and tilts with the globe, hidden past the horizon), not screen-facing.
- Fill: keep today's white outline + 10% white fill; only the emblem is new.
- Modes: News, Economy and Alliances. Not while an election results map is shown.
- Size: large watermark, ~45% of the country's main-body width, ~55% opacity; small countries and islands get a
  minimum on-screen size (~90 px) and spill into the sea.
- Entrance animations: A power-on, B scan reveal, D engrave, E decode (mockups/arms-animations.html), with a
  **temporary** chooser in a small panel on the map (Uriel: temporary controls always go on the map, never in ⚙ settings), plus **scale** and **opacity** sliders.
- Source images: Uriel's greyscale set in `C:\Users\uriel\Desktop\Coats of arms - Grey` (232 entities; 5 have none:
  Antarctica, Heard and McDonald Is., Australian Indian Ocean Territories, Saint Helena, Western Sahara).

## Approaches considered

1. **Own textured surface mesh (chosen).** One small spherical-patch mesh with the emblem texture; animations in its
   shader from a time uniform, like the story markers and arcs. Sharp at every zoom, one draw call, no colour-layer
   repaint, texture uploaded once per selection.
2. Paint into the 4096 colour layer (+ detail overlay). Fits the existing paint path, but the layer is ~10 km/px so
   small countries blur, high-latitude countries need distortion correction, and every animation frame would need a
   repaint or a second reveal mask. Rejected for animation cost and sharpness.
3. Screen-facing HTML image (like the name tag). Cheapest, CSS animations, but doesn't lie on the surface — Uriel
   chose flat on the surface.

## Design

**Assets (pipeline).** `pipelines/heraldry/build_site.py` reads the grey PNGs (+ `manifest.json` for licence/author),
cuts the white box out of Niue's JPG, scales each to 512 px on the long side and writes `site/img/arms/<iso-or-key>.webp`
(lossy WebP with alpha, ~20–40 KB each, ~6–8 MB total, fetched only on selection). It also writes
`site/data/arms.json`: per country name → file, aspect ratio, main-body width (km) and centre (from countries.json),
licence, author, Commons page. The grey source PNGs stay out of git (copied to `pipelines/heraldry/grey/`, ignored),
like `raw/`.

**Rendering (ARMS block in index.html).** A 24×24 grid mesh built once. The vertex shader places it on the sphere at the
country centre: each vertex = normalize(C + E·x + N·y)·(R + small lift), with E/N the local east/north. Size in
world units = max(45% of main-body width × scale, 90 px × world-units-per-pixel), so the minimum holds at every zoom
(same uU trick as the marker ripple). depthTest on (hidden behind the globe), depthWrite off, drawn above the tiles and
under borders, markers, arcs and the tag. Colour = grey texel × opacity.

**Animations (fragment shader, time uniform, ~1.3 s in, 0.45 s fade out on deselect):**
- A power-on: the RV flicker curve (on/off/on/off, flash, fading glow) — starts with the country's own power-on.
- B scan: reveal below a sweeping bright line.
- D engrave: edge outline from 4 neighbour texture taps traces in, then the body fades in and the outline dims.
- E decode: UVs quantised to 48→24→12→6→3 px blocks, then full detail.

**When it shows.** `openCountry(name, go=true)` loads the texture (cached by name) and plays the entrance. It fades out
on closeSide, openStory, alliance group select, selecting another country, and while a results map (S.el) is on.
Re-opening the same country without `go` (tab switches, mode switches) leaves it as is. No file → nothing shown.

**Temporary controls (on the map).** A small floating "COAT OF ARMS · TEMP" panel over the globe (not in #settings):
Animation A / B / D / E, Scale 0.5–2× (default 1), Opacity 10–100% (default 55%); saved in localStorage `atlas-arms`;
any change replays on the current selection. Shown in every mode, on phones too, while it's temporary; built as one
removable block (#armsdev) so it can be deleted once a choice is made.

**Performance.** One extra draw call of ~1,100 triangles, one texture upload per selection, no per-frame CPU work
beyond a uniform. Must keep 60 fps (check with the existing frame-timing script).

**Tests.** `tests/test_arms_ui.py`: select a country → ARMS visible with the right texture; each animation renders
without errors (screenshots); deselect hides it; results map hides it; country without arms shows nothing.

## Changed during the build

- Files: the artifact allows 512 files per version (it had 367) and serves only web file types, so the emblems ship as
  29 WebP sprite sheets (8 neighbouring countries each, 4 x 2 cells of 512 px) instead of one file per country. The page
  loads a sheet on demand and crops the country's cell into a canvas texture.
- Placement (Uriel, after the first build): the emblem sits on the geographic centre of the main landmass (the
  area-weighted centre of the largest land piece, or of all pieces when none holds half the land, e.g. Indonesia, the
  Philippines), computed by pipelines/map/places.py. The name tag and the panel coordinates moved to the capital (the
  seat of government where there are several), from site/data/capitals.json; no capital → the centre. The earlier
  up-left offset (made so the tag hung on the emblem's lower right) is gone, and the camera flies to the centre.
- Final look (Uriel, after trying the temporary map panel): the decode entrance only, scale 0.65 (0.5 for China, India
  and Russia), 60% opacity. The panel, the other three animations and the `atlas-arms` setting were removed.

## Open / left to the builder

- Attribution (approved): one small line at the bottom of the country panel, "Coat of arms: Wikimedia Commons ·
  <licence>", linking to the file page.
- Exact lift above the surface and render order relative to borders; tuned visually.
- Multi-part countries use the main-landmass centre (e.g. US → lower 48, Malaysia → Borneo, New Zealand → South Island).
