# ATLAS — project guide for Claude

ATLAS is a situation-room style world view on a 3D globe: daily geopolitical news, government composition, economic dashboards and election results for every country and territory. It is a single static page plus JSON data files, published as a Claude artifact.

- Live page: https://claude.ai/artifact/AEvEuj1Fv8nqsFzjTyuwuX
- Artifact slug: `4ad3ba26-732e-41f2-bd0a-56717301a65e`
- Owner: Uriel (Puerto Rico, America/Puerto_Rico time; writes in English)

## House rules

- **"commit changes"** means: commit the file changes to this repo with a one-sentence commit message, then push. **Do not add Claude as co-author** (no `Co-Authored-By` or session trailer lines).
- **Performance: at least 60 fps on phone and desktop.** The surface is globe.gl map tiles (512 px, zoom 0–5) cut from our own image packs; country colours are painted in 2D onto a 4096×2048 transparent canvas that the tile shader blends in (not 3D polygons, no second globe layer). Borders are one set of 1:10m line meshes (a lighter 0.04° copy when zoomed out). Overlays (e.g. election results) are painted into the colour layer too, not built as globe.gl polygons: globe.gl makes a mesh and an outline per ring, so one country's regions cost hundreds of draw calls. Colour-layer redraws go through drawPolys/drawPolysRegion (queued, one paint per task; a region patch uploads only its own rectangle). Don't add per-frame work over thousands of DOM/SVG elements; use a canvas for animations (see the seat-chart Orbit animation).
- **Data integrity:** never invent figures. Seats change only from certified/officially final results. Leave gaps as "No information" in the UI.
- **Research and scraping go to Haiku sub-agents** (Agent tool, `model: haiku`, `effort: low`, run in parallel in the background). The main session (Opus) orchestrates: writes instruction + job files, reviews outputs, builds, validates, publishes. Every helper output needs a source URL per claim. Tell helpers not to create reminders/scheduled tasks.
- **Log every issue in GitHub Issues** (`UriFuentes/atlasnet`, `gh issue create`): any bug, performance problem, data gap or follow-up we run into and don't fully fix gets an issue with what was seen, the cause if known, measurements and repro steps, and an existing label (`bug`, `enhancement`, ...). Run `gh issue list` first to avoid duplicates, link the issue in the reply, and comment on or close issues when later work resolves them.
- Ask clarifying questions before big features; Uriel likes being offered options (AskUserQuestion) and seeing previews.
- Neutrality: no opinions on parties or candidates; describe facts.

## Layout

```
site/                       exactly what the artifact serves
  index.html                the whole app (HTML + CSS + one inline <script>); globe.gl 2.46.2 from jsDelivr
  data/news.json            7 days of stories (≈20/day: ~15 geopolitics + ~5 other)
  data/politics.json        leaders, chambers (seats, position, official colour, gov/opp side), cabinet, elections
  data/economy.json         IMF/WB series 10y + forecasts, ranks, region/world aggregates, trade partners, FX, policy rates, ratings, wages; military spending s.mil (US$ bn) / s.milGdp (%) from SIPRI
  data/alliances.json       13 security groups: members/observers/partners/suspended as dated rows with a source each, status meanings, AU PSC, hub treaties, territory→sovereign map
  data/countries.json       simplified country/territory shapes (237 entities; territories are separate)
  data/borders10.json       1:10m border lines (loaded only when zooming in), delta-encoded
  data/borders-coarse.json  the same lines at 0.04° (loaded at boot, shown zoomed out)
  img/tiles/                base.jpg (world, zoom 0-2) + base3.jpg (world, zoom 3) + <x>-<y>.jpg packs per zoom-3 tile (zoom 4-5), index.json; Natural Earth GRAY_HR_SR_W
  data/capitals.json         name -> {g centre, k capital [lng, lat], city, src} (pipelines/map/places.py: Wikidata P36; seats of government from helper_out/seats.json)
  data/cities.json, country-names.json, img/earth-gray.jpg (boot image + polar caps)
  data/arms.json + img/arms/<b>.webp     coats of arms (greyscale, Wikimedia Commons): 8 per WebP sheet (the artifact allows 512 files/version and only web file types); arms.json gives each country's sheet cell, size, licence and Commons page
  data/regions/<ISO3>.json  state/province shapes for the election overlay (only countries whose results have regions)
  data/elections/<ISO3>.json + index.json   certified results (187 countries/territories; regions {} = national only)
  data/election-calendar.json               election cycles for every country (see below)
  tools/ (artifact only)    economy scripts + calendar_status.py copied here for scheduled runs
pipelines/
  politics/   build.py (merges helper outputs, official colours from Wikipedia Module:Political_party, side overrides)
              wiki_sync.py + WIKI_SYNC.md: agent-free check of every chamber against its Wikipedia infobox (sides, seats); report in wiki_sync/report.md
  economy/    econ_fetch.py → econ_build.py; make_rate_jobs.py + RATES.md (Haiku policy-rate helpers); comtrade.py
  elections/  build_regions.py (Natural Earth admin-1 → regions), ELECTIONS.md (helper rules), validate.py, build.py  [pilot, 29 countries]
              build_regions_world.py, ELECTIONS_WORLD.md, validate_world.py, build_world.py, helper_out_world/  [all other countries, Dec 2026]
  alliances/  groups.json (ids, colours, hubs, sets), ALLIANCES.md + jobs/ (Haiku helper rules), helper_out/ (parts; later files override per group; checks/ = spot-check reports),
              build_territories.py → territories.json, validate.py, build.py → site/data/alliances.json
  economy/mil_merge.py      adds s.mil / s.milGdp to economy.json from World Bank MS.MIL.XPND.* + the SIPRI xlsx (merge only; also in the artifact's tools/)
  calendar/   CALENDAR.md (helper rules), merge.py, calendar_status.py, election-calendar.md
  heraldry/   fetch.py (Wikidata P94/P237/P158 -> Commons thumbnails, manifest.json, gaps.md), build_site.py (grey PNGs -> sheets + arms.json)
  map/        build_countries.py (1:50m shapes for fills/picking), build_borders10.py (1:10m lines), build_tiles.py (relief tile packs), places.py (main-landmass centres + capitals -> capitals.json; used by heraldry/build_site.py)
  news/       initial builders
tests/        Playwright screenshot + frame-timing scripts (headless Chrome + SwiftShader); perf_tiles.py compares an old index.html with the current one;
              pytest suites: test_ally_ui.py (Alliances, needs the :8765 server), test_arms_ui.py + test_arms_pipeline.py (coat of arms; perf_arms.py times it), test_stack_ui.py (stacked markers; perf_stack.py times cycling), test_alliances_pipeline.py, test_mil_merge.py; perf_ally.py times timeline play
```

The pipeline scripts use absolute paths under `/home/claude/...` (they were written in Claude's cloud workspace). Adjust paths if running elsewhere.

## Running locally

```
cd site
python -m http.server 8765      # then open http://localhost:8765
```
Tests in `tests/` expect that server and route globe.gl to a local copy; they print page errors and save screenshots.

## Publishing to the artifact

Use the claude-artifacts tools (`publish_files`, mode `"patch"`, only the changed files). The artifact is **shared publicly**, so every publish must pass `shared_live: "public"` and `artifact_title: "ATLAS"`, with `base_version` = the live version (get it with `get_artifact`/`list_files`). On a 409 conflict, re-read the changed files (scheduled tasks publish too) and redo the change on what's live — never overwrite their data. File paths in the artifact mirror `site/` (e.g. `site/data/news.json` → `data/news.json`). Keep the repo and the artifact in sync: commit what you publish.

## App structure (index.html)

- Globe modes (header select): **News** (stories as pulsing points/arcs, countries shaded by dominant category) **Economy** (countries coloured by a chosen indicator, ranked list in the left panel) and **Alliances** (see below).
- Alliances mode (ALLIANCES block in index.html, state in `S.ally` = {shown, year, sel, painted, playing}): the left panel toggles the 13 groups (default NATO + CSTO + SCO, saved in localStorage `atlas-ally`); paintAlly fills members in the group colour, 45° stripes for 2+ shown groups, dashed outlines for observer/partner/suspended; hub groups (US bilateral, Russia–China, Russia–North Korea) add arcs from the hub. One global timeline (legend: play + slider, 1946–now) drives the map, list, dashboard and country tab. A year step repaints only the countries whose status changed (bbRects patches, both copies for antimeridian countries; >25 changes = full repaint), shares one mipmap rebuild per flush (texMip) and resets arcs only when they change (allySetArcs). Territories follow their sovereign unless the group lists them. Group dashboard (openGroup): facts, combined GDP/population/military of current members (latest actual year, "excludes:" lists gaps), status meanings, membership-over-time chart + joins by year, AU PSC, hub treaties, sources.
- Story markers (MK in index.html): screen-facing lock-on brackets (one merged mesh, depthTest off; half-size 16.1/20.7/26.45 px by level) + a ripple flat on the surface spreading from the story's location (second mesh, sized in screen pixels via uU). Each frame MK.track finds which stories are in view (front side, a little inside the limb, on screen): entering ones lock on, queued at least 200 ms apart (MK.GAP); leaving ones play it backwards. No sound on lock-on. The ripple fades in after the full lock-on (0.66 s) and fades out over the exit. The selected story gets a slow scan line. All animation is in the shaders from a time uniform; the borrowed Float32BufferAttribute copies its array, so write per-frame state to `attribute.array`. Hover/click use MK.at.
- Stacked markers (STK in index.html): markers whose brackets touch on screen (distance < R1+R2, chains included; MK.groups/MK.stackAt) share one preview, biggest story first (sorted()). Desktop: the hover tooltip (#mktip) adds a "◂ i / n ▸ scroll" footer; the wheel (or Shift+wheel, see Settings) and ↑/↓ cycle the focus, caught in the capture phase so globe.gl's zoom never sees it (deltas add up: one step per 100, 120 ms apart); a click opens the focused story (mkTarget); coming back within 2 s keeps the place; a moving view re-runs the pick (MK.stkCam). Phones: a tap on a stack opens #mkcard (‹ › arrows, swipe, tap to open; mkTap); it follows small drift and closes when the stack moves 24+ px or on a tap elsewhere. The non-focused members are dimmed by a per-vertex `aD` attribute on both marker meshes (MK.setDim, MK.DIM = 0.3; the focused quad is drawn last): one small upload, no colour-layer repaint. MK.set resets it (MK.stkReset).
- Header ⚙ (#gear) opens #settings: Sound effects (#snd, was the SFX button) and "Cycle stacked stories: Scroll wheel / Shift + scroll wheel" (S.wheel, localStorage `atlas-stackwheel`; the row is hidden on phones).
- Arcs (ARC in index.html, "launch track"): each arc draws out from the story's location with a white-hot head, holds, retracts into the target (5 s loop), with a screen-facing ring flash at launch and a ripple on impact that lies flat on the globe (tangent-plane quad sized in screen pixels via uU). One merged screen-space ribbon mesh + one endpoint-quad mesh, animated in the shaders. News shows only the selected story's arcs, launched 0.25 s apart (ARC.GAP); with COUNTRY OVERLAY on and nothing selected, every visible story's arcs launch together; otherwise none. Country shading waits for the arcs (litStage, S.lit): a selected story's countries light one by one as each arc lands (with its impact ripple; the story's own country with the first landing), and the overlay appears when its arcs land; each landing repaints only that country's patch. Alliances hub arcs use the same look. globe.gl still gets the arcs for hover labels/clicks, but ARC.hush stops them writing colour or depth (a transparent globe.gl arc still writes depth and would hide ours).
- Country light-up "power-on" (RV in index.html): flicker on/off/on/off, then a white flash and fading glow (0.8 s) with a relay-click, hum and chime sound (SFX on). It plays as each story country lights, when the overlay appears, and on the country a user selects (its white highlight; replaces the old click blink). The colour layer is painted at once; the tile shader (rvApply) reveals it through a 1024x512 mask whose R channel is each country's start time (1/40 s after rvU.x), so the animation costs one small upload per start, not a repaint per frame. A selection joins a reveal still running (RV.add).
- News country shading: off by default; the COUNTRY OVERLAY switch on the map legend (alone on phones) turns on the shading by each country's main topic. A selected story outlines its countries with a light fill in its topic colour and hides the overlay until closed.
- Category colours: conflict `#ff4d4d`, diplomacy `#35d0e6`, trade `#ffb02e`, elections `#8ee05a`, other white. Monospace UI (IBM Plex Mono), dark situation-room look.
- Country panel tabs: **News**, **Economy** (tiles with world rank, gridded charts with green/red rise/fall shading, IMF forecasts dotted, Nominal/PPP and Region/World switches, trade partners, FX/policy rate/ratings, wages vs prices), **Politics** (leaders, Results map buttons, chamber seat charts), **Alliances** (memberships as of the timeline year with status meanings, former memberships, territory note; group names open the dashboard).
- Seat charts: **Party | Governing Bloc**, plus an **Overlay** switch under both that colours seats by left–right position (it stays on across the tabs; S.ovl, localStorage `atlas-ovl`). Modes: party / align (Party + overlay) share left–right seating; bloc / overlay (Governing Bloc + overlay) share government/opposition seating. Moving between seatings uses the **Orbit** animation (seats travel along the arc) drawn on a temporary canvas.
- Election results map: Politics → Results map → Legislative / Presidential (Governor for Puerto Rico). Regions are painted into the colour layer (and the detail overlay when zoomed in), coloured by the leader, stronger with a bigger share; hover/tap (regionAt, screenLL) shows every party's share and votes, and a hover change repaints only the two regions' patches.
- Sections without data show "No information".
- Map tiles (HI in index.html): the artifact can't load images from other sites, so the tiles ship with the page. globe.gl's tile engine asks for a URL; we return a placeholder and paint each tile from `img/tiles` (base.jpg, base3.jpg, or its zoom-3 pack once loaded). The engine keeps every tile it ever made (all 64 at zoom 3, most of the world at zoom 4), so only tiles in view ask for a pack; packs are decoded off the main thread (createImageBitmap), and so is each tile's crop and scale where the browser supports resize + flipY (ibCheck; otherwise a small canvas). At most ~4 ms of tile painting runs per frame, only the 6 most recently used packs stay decoded (3 on phones), base3.jpg is released after ~30 s unused, and a sharp tile out of view for ~10 s drops back to a 128 px image until it is seen again. Only the next-coarser tile level is kept underneath as gap filler. Boot files are preloaded in `<head>` (keep the crossorigin attributes matching how each file is requested).
- Detail overlay (DET in index.html): below altitude 0.9 a second canvas repaints the fills/outlines for the area around the view at about one screen pixel per pixel (the 4096 px colour layer is ~10 km a pixel); the tile shader uses it inside its box and clips it to land using the relief's flat water colour. It redraws when the view leaves the box, the zoom changes a lot, or the colours change (drawPolys).
- Coat of arms (ARMS in index.html): a direct selection (openCountry go=true: globe click or a list item) shows the country's greyscale arms lying flat on the globe: one 24x24 grid mesh bent onto the sphere in its vertex shader at the geographic centre of the main landmass (arms.json `c`, from pipelines/map/places.py: the largest land piece, or all pieces when none holds half the land), 45% of the land's width x 0.65 (0.5 for China, India and Russia: ARMS.BIG), at least 90 px x that scale on screen, 60% opacity; a "decode" entrance (pixel blocks sharpening, 0.16 s steps) in the fragment shader from a time uniform, 0.45 s fade out on deselect, story, group select; hidden while a results map shows (ARMS.suspend). The sheet loads on demand, the cell is cropped to a canvas texture (cached per country). Credit line at the bottom of the country card. The name tag and the panel coordinates sit on the capital (data/capitals.json `k`, PLACES in index.html; the seat of government where there are several; no capital → the centre `g`), and the camera flies to the centre. No emblem: Antarctica, Heard and McDonald Is., Australian Indian Ocean Territories, Saint Helena, Western Sahara.
- `window.__atlas = {S, world, HI, MK, MAP, ally}` is a test hook used by the Playwright scripts.

## Scheduled tasks (Claude scheduled tasks, run in the cloud, push notification when done)

| Task | When (America/Puerto_Rico) | Updates |
| --- | --- | --- |
| ATLAS nightly news update | daily 7:34 PM | `data/news.json` only |
| ATLAS monthly politics refresh | 1st of month, 9:13 PM | `data/politics.json` only; Opus orchestrator + Haiku scrapers; seats only from certified results; recompute gov/opp sides after elections or coalition changes |

Not yet set up (Uriel was asked, no answer yet): a monthly **economy** refresh (scripts are in `pipelines/economy` and the artifact's `tools/`), and wiring the **election calendar** into the monthly politics refresh.

## Election calendar

`site/data/election-calendar.json` lists, per country: system, each direct election (type, body, term, last date + certification date, next date or legal deadline, typical certification lag, results URL), notes and sources. `calendar_status.py <calendar> [elections/index.json]` sorts elections into UPDATE_MAP, REFRESH_POLITICS, AWAIT_CERT, CHECK_RESULT and SOON. A monthly run should use it to pick countries to refresh, then update the calendar (move held elections from next to last, add certification dates, fill the new next date). Readable copy: `pipelines/calendar/election-calendar.md` (also in the claude.ai Atlas project).

## Known gaps

- Results map: about half the elections are national only (whole country coloured by the winner, hover shows national shares) because no official regional figures could be sourced or the constituencies don't nest in admin-1 regions. No data (left as gaps on purpose): Venezuela (2024 result disputed, no tally sheets), Ethiopia/Egypt/Pakistan-style seat-only legislatures, provisional-only counts (DR Congo legislative, Chad legislative, Aruba, Cayman, St-Barthélemy, Zambia 2026 presidential), non-partisan legislatures (Gulf states, Pacific islands, Channel Islands). Each helper file's notes/sources explain its gaps.
- Results map: South Africa is national only (no provincial national-ballot data). Mexico, Peru and Kenya have presidential only. France legislative misses the overseas departments and shows coalitions only; Chile legislative has 11/16 regions; Italy lacks Valle d'Aosta; Russia presidential lacks Perm.
- Results waiting on certification: Brazil 2026 (due Dec 18, 2026), Spain Nov 29, 2026, US House 2026. The map shows the previous certified elections for these.
- Economy: trade partners cover ~127 countries (UN Comtrade is slow); some policy rates come from secondary sources; ILO wage figures can be several years old.
- Alliances: several rows rest on Wikipedia because official sites blocked the helpers; AU Peace and Security Council seats show No information (names unverified) and AU suspensions before 2020 are missing; SCO partners Bahrain, Maldives, Myanmar, UAE and Rio's Cuba are left out (dates/status unsourced); Thailand's post-1977 Manila Pact standing and the Russia–North Korea dates need a working source. Each group's `gaps` field in pipelines/alliances/helper_out says what is missing; GitHub issues track them. Not yet in a scheduled refresh.
- Planned phase still to build: Economic organisations globe mode (reuse the Alliances engine: members light up, stripes, dashboard, timeline).
