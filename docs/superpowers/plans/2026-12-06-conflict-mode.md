# Conflict Mode Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A fourth globe mode, Conflict: every active war, minor armed conflict and frozen conflict/occupation, with sides, control areas, sourced casualties and duration. News stories link to their conflict, and a monthly scheduled task keeps it current.

**Architecture:**
- A Python pipeline (`pipelines/conflicts/`) merges three inputs: UCDP downloads (no LLM), Haiku helper research and licensed control-map adapters.
- It writes `site/data/conflicts.json`, `site/data/conflicts/control.json` and a yearly archive.
- `site/index.html` gets a `conf` mode modelled on the Alliances block: list, tier fill painted into the colour layer, selection painting, backer arcs on the ARC engine, and a dossier card. News stories carry `conflict` ids set by the nightly news task.

**Tech Stack:** Python 3 + shapely + pytest; vanilla JS in `site/index.html` (globe.gl 2.46.2, colour-layer canvas); Playwright (headless Chrome + SwiftShader) for UI tests; claude-artifacts publish tools; Claude scheduled tasks.

**Spec:** `docs/superpowers/specs/2026-12-06-conflict-mode-design.md` (read it with this plan; § numbers below refer to it).

## Global Constraints

- 60 fps on phone and desktop. Paint only into the colour layer via `drawPolys()` / `drawPolysRegion(rect)`. Never use globe.gl polygons, and add no per-frame work over DOM/SVG elements.
- Never invent figures. Gaps show the existing `NOINFO` / "No information".
- Neutrality: facts only. A side is `red`/`blue` only with `basis` + `basisSrc` (§6). Otherwise `grey1`/`grey2`.
- Side colours: blue `#3d8bff`, red `#ff4d4d`, grey1 `#c8ced6`, grey2 `#7d8792` (45° hatch).
- Tier fills (nothing selected): war `rgba(255,77,77,.75)`, minor `rgba(255,77,77,.3)`, frozen a grey 45° hatch.
- Tier rule (§4): war ≥ 1,000 battle-related deaths, minor 25–999, on the higher of the last full UCDP year and the trailing 12 months of Candidate events. Frozen = below 25 but a RULAC occupation/armed conflict, or a UN mission monitoring a ceasefire line. State-based conflicts only.
- Country names = exact `properties.n` in `site/data/countries.json`. Region ids = `properties.id` in `site/data/regions/<ISO3>.json` (ISO 3166-2, e.g. `UA-74`).
- Artifact file budget: 512 per version, 389 used. This work adds `data/conflicts.json`, `data/conflicts/control.json`, `data/conflicts/archive-2026.json` and only the missing `data/regions/<ISO3>.json` files.
- UCDP files come from https://ucdp.uu.se/downloads/ (no token). The API needs a token and is not used.
- ACLED is not used.
- Research goes to Haiku helpers (`model: haiku`, `effort: low`, background), **at most 2 at a time**, with a source URL per claim and no reminders or scheduled tasks. Other sub-agents use Sonnet, never Opus.
- Commits: only when Uriel says "commit changes". The message is one sentence, then push. No co-author or trailer lines. Publish without asking: claude-artifacts `publish_files`, mode `"patch"`, `shared_live: "public"`, `artifact_title: "ATLAS"`, `base_version` = live version.
- Every unfixed problem or gap gets a GitHub issue (`gh issue list` first, then `gh issue create` with an existing label).
- Pipeline scripts take paths as arguments (no `/home/claude/...` literals in new code).

## Review Focus

1. **A news story tagged with an id that isn't in `conflicts.json`** (stale tag after a conflict ends): the link is hidden and nothing throws. Tested in Task 9.
2. **Selecting a conflict whose country wraps the antimeridian** (Russia, `f.wrap`): the selection repaints in full instead of a bad rectangle patch, and Russia is painted in its side colour. Tested in Task 8.
3. **`conflicts.json` or `control.json` fails to load** (404 or bad JSON): the list shows "No information" and selection still opens the dossier with Control "No information". No error. Tested in Tasks 7 and 8.
4. **Switching mode while a conflict is selected:** selection, conflict arcs and the dossier clear; News / Alliances paint as before. Tested in Task 8.
5. **Start dates given as a year only** (`"1974"`) and conflicts started this month: the duration reads "since 1974 · 52 y" and "since 3 Dec 2026 · 0 m", never NaN. Tested in Task 7.

---

## Phase A — Pipeline and first dataset

### Task 1: Validator and schema rules

**Files:**
- Create: `pipelines/conflicts/__init__.py`, `pipelines/conflicts/validate.py`
- Test: `tests/test_conflicts_pipeline.py`

**Interfaces:**
- Produces: `validate(data: dict, country_names: set[str], region_ids: dict[str, set[str]] | None = None, prev_ids: set[str] | None = None, news: dict | None = None, control: dict | None = None) -> list[str]`. Returns error strings, `[]` when valid. CLI: `python -m pipelines.conflicts.validate <site dir> [prev conflicts.json]`, which prints the errors and per-tier counts and exits 1 on any error.
- Enums: `TIERS = ('war','minor','frozen')`, `TYPES = ('interstate','intrastate','internationalized','occupation')`, `ROLES = ('blue','red','grey1','grey2')`, `CAS_TYPES = ('battle_deaths','civilians_killed','killed_total','military_killed','displaced_internal','refugees')`, `METHODS = ('polygon','admin1','none')`, `BACKER_KINDS = ('troops','strikes')`.

- [ ] **Step 1: Write failing tests.** Use an `ok()` fixture with one valid conflict (schema of spec §7.1, `russia-ukraine`, two sides blue/red with basis). Tests:
  - `test_valid_minimal`: `validate(ok(), CN) == []`
  - `test_unknown_country`: `countries: ['Ukrane']` → one error containing `Ukrane`
  - `test_red_blue_needs_basis`: side `role: 'red'`, `basisSrc: None` → error containing `basis`
  - `test_grey_needs_no_basis`: roles `grey1`/`grey2` with no basis → `[]`
  - `test_row_without_src`: a `casualties` row with no `src` → error
  - `test_dates`: `start.date` `'2022-02-31'` → error; `'1974'` → valid; `backers[0].from` `'2024-10'` → valid
  - `test_tier_basis_or_note`: `tierBasis: None` with no `tierNote` → error
  - `test_ids_stable`: `prev_ids={'sudan-war'}` and the id is missing from both `conflicts` and `ended` → error containing `sudan-war`
  - `test_news_ids_exist`: news story `conflict: ['nope']` → error containing `nope`
  - `test_admin1_ids`: control area `regions: ['UA-99']` with `region_ids={'UKR': {'UA-74'}}` → error (ids are checked against the union of all sets)
  - `test_contested_needs_sides`: area `kind: 'contested'` with no `sides` → error
  - `test_rest_side_exists`: `control.rest: 'c'` when sides are `a`, `b` → error
- [ ] **Step 2:** Run `python -m pytest tests/test_conflicts_pipeline.py -v`. Expect failures (ImportError).
- [ ] **Step 3:** Implement `validate` in `pipelines/conflicts/validate.py`. Dates accept `YYYY`, `YYYY-MM` and `YYYY-MM-DD` and must be real dates (`datetime.date.fromisoformat` on the padded form).
- [ ] **Step 4:** Run the tests again. Expect PASS.

### Task 2: UCDP fetch and tiers

**Files:**
- Create: `pipelines/conflicts/ucdp_fetch.py`
- Test: `tests/test_conflicts_pipeline.py` (append), fixtures inline

**Interfaces:**
- Produces:
  - `latest_links(html: str) -> dict`, with keys `acd`, `ged`, `cand_ytd`, `cand_months`. `cand_months` is a list of URLs, newest last.
  - `tier_for(deaths: int) -> str | None`: `'war'` if ≥ 1000, `'minor'` if ≥ 25, else `None`.
  - `candidates(acd_rows: list[dict], ged_rows: list[dict], cand_rows: list[dict], today: str) -> dict[int, dict]`, keyed by UCDP `conflict_id`. Each value is `{name, type, countries, side_a, side_b, deaths, period, tier, src}`.
  - CLI: `python -m pipelines.conflicts.ucdp_fetch <work dir>` downloads into `<work>/ucdp/` and writes `<work>/ucdp/candidates.json`.

- [ ] **Step 1: Write failing tests.**
  - `test_latest_links`: an HTML snippet with the hrefs from the 2026-12-06 check (`ged261-csv.zip`, `ucdp-prio-acd-261-csv.zip`, `GEDEvent_v26_01_26_09.csv`, `GEDEvent_v26_0_10.csv`) → `acd` ends `ucdp-prio-acd-261-csv.zip`, `cand_months == [...'GEDEvent_v26_0_10.csv']`, `cand_ytd` ends `GEDEvent_v26_01_26_09.csv`.
  - `test_tier_for`: `tier_for(1000)=='war'`, `tier_for(999)=='minor'`, `tier_for(25)=='minor'`, `tier_for(24) is None`.
  - `test_trailing_12_beats_annual`: annual 2025 deaths 300; Candidate events Dec 2025–Nov 2026 summing 1,200 (`best` column, `type_of_violence == 1`) → tier `war`, `period == 'Dec 2025–Nov 2026'`.
  - `test_non_state_excluded`: Candidate rows with `type_of_violence` 2 or 3 are ignored.
  - `test_type_map`: ACD `type_of_conflict` 2 → `interstate`, 3 → `intrastate`, 4 → `internationalized` (1 = extrasystemic → `intrastate`).
- [ ] **Step 2:** Run. Expect FAIL.
- [ ] **Step 3:** Implement.
  - **Deaths:** the max of the latest ACD/GED year's `best` sum and the trailing-12-month Candidate sum, both per `conflict_new_id` / `conflict_id`.
  - **Countries:** `location` mapped to `countries.json` names through a `NAME_FIX` dict (seeded from the mismatches the first real run prints).
  - **Downloads:** `urllib.request` with a generic User-Agent `atlas-pipeline`.
- [ ] **Step 4:** Run. Expect PASS.
- [ ] **Step 5:** Real run: `python -m pipelines.conflicts.ucdp_fetch pipelines/conflicts/work`. It should print counts per tier and every unmapped location. Add the unmapped ones to `NAME_FIX` and rerun until none are left. Add `pipelines/conflicts/work/ucdp/*.csv` and `*.zip` to `.gitignore`.

### Task 3: Region shapes and helper jobs

**Files:**
- Create: `pipelines/map/geo.py` (`fix_dateline`, copied from `pipelines/elections/build_regions_world.py`), `pipelines/conflicts/regions.py`, `pipelines/conflicts/make_jobs.py`, `pipelines/conflicts/CONFLICTS.md`
- Test: `tests/test_conflicts_pipeline.py` (append)

**Interfaces:**
- Consumes: `candidates.json` (Task 2).
- Produces:
  - `region_file(features: list[dict], iso3: str, name: str) -> dict`, in the same shape as the existing files: `{type:'FeatureCollection', country, features:[{properties:{id, n, c}, geometry}]}`, simplified to 0.01°.
  - `make_jobs(cands: dict, extra: list[dict], region_index: dict[str, list[tuple[str,str]]], size: int = 8) -> list[dict]`. Each job is `{job, conflicts:[{ucdp, name, countries, side_a, side_b, tier, regions:{ISO3:[[id, name],…]}}]}`.
  - CLI: `python -m pipelines.conflicts.make_jobs <work> <site> <ne_10m_admin_1.geojson>` writes missing `site/data/regions/<ISO3>.json` (only for conflict countries without one) and `<work>/jobs/<n>.json`.

- [ ] **Step 1: Write failing tests.**
  - `test_region_file_shape`: two NE admin-1 features for `SDN` → 2 features with `id` = `iso_3166_2`, `n` = `name`, `c` a 2-list.
  - `test_jobs_size_and_regions`: 17 candidates → 3 jobs (8, 8, 1), and each conflict carries its countries' region lists.
  - `test_extra_frozen_included`: `extra=[{'name':'Cyprus','countries':['Cyprus'],'tier':'frozen'}]` appears in a job.
- [ ] **Step 2:** Run. Expect FAIL.
- [ ] **Step 3:** Implement.
  - **`extra`** is the frozen/occupation seed list in `pipelines/conflicts/frozen_seed.json`: name + countries only, to be confirmed or rejected by helpers with RULAC / UN-mission sources.
  - **`CONFLICTS.md`** gives the helper rules: spec §4–§8 restated as instructions, the exact output JSON (one entry per conflict, §7.1 fields minus `ucdp`/`tierBasis` which the build fills), "pick region ids only from the list in your job", "leave a gap with a note rather than guess", "record the licence of any control map", "no reminders or scheduled tasks", and a source URL on every row.
- [ ] **Step 4:** Run. Expect PASS.

### Task 4: Control geometry, encoding and shares

**Files:**
- Create: `pipelines/conflicts/control.py`, `pipelines/conflicts/adapters/__init__.py`
- Test: `tests/test_conflicts_pipeline.py` (append)

**Interfaces:**
- Produces:
  - `encode(geom, q: int = 100, tol: float = 0.01) -> list[list[int]]`: rings as `[x0, y0, dx, dy, …]` in 1/q degree, the same scheme as `borders10.json` but with q = 100. Holes are separate rings after their shell, and the ring order keeps even-odd fill correct.
  - `decode(rings, q=100) -> list[list[tuple[float,float]]]`
  - `share(held_geoms: list, country_geom) -> float`: % of the country's area in an equal-area projection (`pyproj` EPSG:6933, or a cylindrical equal-area via `shapely.ops.transform` if pyproj is absent), rounded to 0.1.
  - Adapter contract: `adapters/<name>.py` exposes `fetch(work: str) -> dict` returning `{asOf, src, srcName, licence, areas:[{side_key, kind, geom}]}`, where `side_key` is the adapter's own label that the build maps to a side id.

- [ ] **Step 1: Write failing tests.**
  - `test_roundtrip`: a square with a hole → `decode(encode(g))` within 0.01° of the input; 2 rings.
  - `test_share_half`: a 2°×2° box at the equator, held = its west half → `share == 50.0`.
  - `test_share_high_lat_equal_area`: a box 60–62°N, held = the north half → between 48 and 50 (equal-area, not plate carrée).
- [ ] **Step 2:** Run. Expect FAIL.
- [ ] **Step 3:** Implement `encode`, `decode`, `share`.
- [ ] **Step 4:** Run. Expect PASS.

### Task 5: Build, archive and the Ukraine adapter

**Files:**
- Create: `pipelines/conflicts/build.py`, `pipelines/conflicts/adapters/ukraine.py`
- Test: `tests/test_conflicts_pipeline.py` (append)

**Interfaces:**
- Consumes: `candidates()` output (Task 2), helper outputs `<work>/helper_out/*.json` (Task 3 format), adapters (Task 4), `validate` (Task 1).
- Produces:
  - `merge(cands: dict, helpers: list[dict], control: dict[str, dict], prev: dict | None, month: str) -> tuple[dict, dict]` returns `(conflicts_json, control_json)`. It matches helper entries to UCDP by `ucdp` id first, then by name. Ids are kebab-case slugs fixed on first publish and reused from `prev` by `ucdp` id or name. A conflict in `prev` and not in this month moves to `ended` with `endedMonth` and the reason "below 25 battle deaths for a calendar year".
  - `archive_append(archive: dict, month: str, conflicts: dict, control: dict) -> dict`: drops `summary` and `summarySrc` from the archived copy, and replaces an existing month.
  - CLI: `python -m pipelines.conflicts.build <work> <site>` writes `site/data/conflicts.json`, `site/data/conflicts/control.json` and `site/data/conflicts/archive-<YYYY>.json`. It reads the previous `conflicts.json` and archive from `<site>`, runs `validate`, and writes nothing if there are errors.

- [ ] **Step 1: Write failing tests.**
  - `test_merge_fills_tier_from_ucdp`: helper entry without a tier + candidate deaths 1,500 → tier `war`, and `tierBasis.deaths == 1500`.
  - `test_ids_reused`: `prev` has `{'id':'sudan-war','ucdp':12345}` and the helper names it "Sudanese civil war" → the id stays `sudan-war`.
  - `test_ended`: `prev` has `x` and this month doesn't → `ended[0]['id']=='x'`, and `x` is not in `conflicts`.
  - `test_shares_computed_only_for_polygon`: `method: 'admin1'` → `shares == []`.
  - `test_archive_replace_month`: appending `2026-12` twice leaves one key, with no `summary` in it.
- [ ] **Step 2:** Run. Expect FAIL.
- [ ] **Step 3:** Implement `merge`, `archive_append` and the CLI.
- [ ] **Step 4:** Run. Expect PASS.
- [ ] **Step 5: Ukraine source licence.** Dispatch one Haiku helper. It checks the terms of use of DeepStateMap and of ISW/CTP's map layers. It reports for each: whether republishing derived polygons with attribution is allowed, the exact terms URL, and the machine-readable endpoint. Implement `adapters/ukraine.py` against the first source whose terms allow it. If neither allows it, Ukraine uses `admin1`: file an issue "Conflict: no licensed polygon source for Ukraine control" (label `enhancement`) and skip the adapter.

### Task 6: First dataset (operational, no new code)

- [ ] **Step 1:** Run `ucdp_fetch` (Task 2) and `make_jobs` (Task 3) with the Natural Earth 10m admin-1 file. Download it to a new empty folder under the scratchpad if it isn't local.
- [ ] **Step 2:** Run the Haiku helpers on the jobs, 2 at a time, each with `CONFLICTS.md` + its job file and output to `<work>/helper_out/<job>.json`. A job that fails `validate` or comes back incomplete gets a follow-up helper for only the missing conflicts.
- [ ] **Step 3:** Run `build` (Task 5). Expect "0 errors" and per-tier counts.
- [ ] **Step 4: Spot-check.**
  - Opus orchestrator: every war against its first source (start date, sides' basis, each casualty figure) and 5 random minor/frozen conflicts. Fix or blank what doesn't match.
  - Record the result in `pipelines/conflicts/checks/2026-12.md`.
- [ ] **Step 5:** File an issue for every gap class left (e.g. conflicts with `method: none`, missing casualty types), per the CLAUDE.md issue rule.

**Checkpoint:** show Uriel the dataset summary (counts per tier, wars list, control methods) before Phase B. Ask whether to commit.

## Phase B — UI in `site/index.html`

UI tests follow `tests/test_ally_ui.py`: a module-scoped Playwright browser, routes that serve fixture JSON for `data/conflicts.json`, `data/conflicts/control.json` and `data/news.json`, the `:8765` server (`preview_start` name `atlas`), and the `window.__atlas` hook. Add `conf: {…}` to `window.__atlas` exposing `CONF`, `confDur`, `openConflict`, `confState()`.

### Task 7: Mode, list, tier fill, legend

**Files:**
- Modify: `site/index.html`:
  - the `#mode` select (line ~257)
  - `setMode` (~1112): add `body.conf`; hide `#day` and `#ind`; `loadConf()`; `S.ctab` → `'conflict'`
  - `paintPolys` (~395): add a `conf` branch before `ally`
  - `_renderFilters` / `renderList` (~858/863): add `conf` branches
  - new `CONFLICT` block after the Alliances block (~1290)
  - CSS next to `/* alliances mode */` (~152)
- Test: `tests/test_conf_ui.py`

**Interfaces:**
- Produces (JS):
  - State: `let CONF=null` (loaded data, or `{failed:true}`); `S.conf={sel:null}`.
  - `loadConf(): Promise<void>`
  - `confTierOf(name): 'war'|'minor'|'frozen'|null`: highest tier over conflicts listing the country
  - `confDur(start: string, now: Date) -> {y:number, m:number}`. Year-only starts count from 1 Jan, `YYYY-MM` from the 1st.
  - `confDurText(start, now, short: boolean) -> string`: `"4 y 9 m"`, or `"4y 9m"` when short; `"0 m"` under a month; years alone when the start is year-only (`"52 y"`).
  - `paintConf(x, k)`: tier fill when nothing is selected, selection paint (Task 8) when one is
  - `renderConfList() -> string`: groups WAR / MINOR ARMED CONFLICT / FROZEN / OCCUPATION. Wars and minor sorted by `tierBasis.deaths` (descending, nulls last), frozen by start. Rows are `[data-conf="<id>"]`.
  - `confLegend() -> string`

- [ ] **Step 1: Write failing tests.**
  - `test_mode_option`: `#mode` has option `conf` with text "Conflict".
  - `test_list_groups`: the fixture's 2 wars, 1 minor and 1 frozen give group headers in that order and `#bdate` containing `4 ACTIVE · DEC 2026` (count + the data `month`).
  - `test_dur`: `confDur('2022-02-24', new Date('2026-12-06'))` → `{y:4, m:9}`; `confDurText('1974', new Date('2026-12-06'), false)` → `'52 y'`; `confDurText('2026-12-03', new Date('2026-12-06'), false)` → `'0 m'`.
  - `test_tier_fill`: after `setMode('conf')`, the colour layer pixel at Sudan's `c` has R > 200 and alpha matching .75 (copy the `pixels(pg, name)` helper from `tests/test_ally_ui.py:208`), and a minor-tier country's pixel is fainter.
  - `test_load_failure`: route `data/conflicts.json` → 404, then the list shows "No information" and there are no page errors.
- [ ] **Step 2:** Run `python -m pytest tests/test_conf_ui.py -v` with the atlas preview running. Expect FAIL.
- [ ] **Step 3:** Implement.
  - **Frozen hatch:** use a cached pattern like `allyPattern`, with the same detail-overlay scaling (r factor).
  - **Legend:** the three swatches with labels "war", "minor armed conflict", "frozen / occupation".
- [ ] **Step 4:** Run. Expect PASS.

### Task 8: Selecting a conflict (painting, reveal, camera, arcs)

**Files:**
- Modify: `site/index.html`: the CONFLICT block; `closeSide` (~989) and `openStory` / `openCountry` / `setMode` to clear `S.conf.sel`; `world.onArcClick` (~836) for `a.conf`
- Test: `tests/test_conf_ui.py` (append)

**Interfaces:**
- Consumes: `elFeat(feature)` (~1292) to turn decoded rings / region features into painted paths with `bb`; `bbRects(f)`; `RV.add(fs, ds)`; `fly(lat, lng, alt)`; `ARC.set(list)` + `world.arcsData(list)` as in `allySetArcs`; `capitals.json` via `PLACES`.
- Produces:
  - `openConflict(id: string, go = true)`: sets `S.conf.sel`, clears `S.country` / `S.story`, `ARMS.hide()`, loads `control.json` once (`loadConfControl()`) and any `data/regions/<ISO3>.json` it needs (cached; reuse the `ELC` region cache if its shape fits, otherwise its own `CONF_REG` map), paints, `RV.add` on the conflict's countries, flies to `centre` at altitude 1.6 (or fits the `countries` bbox when wider than ~60°), sets arcs, opens the dossier (Task 9).
  - `confDeselect()`
  - `confArcs(c) -> arc[]`: one per backer, from the backer's capital `PLACES[n].k` (fallback `properties.c`) to `c.centre`, `col` = side role colour, `conf: true`, `id: c.id`, `lbl: "<backer> → <side's first party> (<kind>)"`.
  - `confColour(role) -> string` (the four colours in Global Constraints)
  - Selection paint (in `paintConf`), bottom to top as spec §7.2 "Paint model":
    1. Each conflict country in the `rest` side's colour at .35 alpha. Neutral `rgba(255,255,255,.12)` if `rest` is null or method is `none`. A country that is a side's own state in an interstate war (a party with `kind: 'state'` and `n` = that country) takes that side's colour.
    2. Held areas at .6.
    3. Contested areas hatched in the listed sides' colours.
    4. Outlines.
  - Repaint: patch rectangles via `bbRects` for each painted feature. Any `f.wrap` or a missing `bb` → `drawPolys()`.

- [ ] **Step 1: Write failing tests.**
  - `test_select_paints_sides`: open the fixture `russia-ukraine` (blue Ukraine with `rest: 'a'`, red Russia, one held polygon in the east). The pixel in western Ukraine is blue-ish (B > R), inside the held polygon is red-ish (R > B), and in Russia is red-ish.
  - `test_wrap_full_repaint`: with the spy `MAP.full` set, selecting a conflict with Russia triggers a full repaint, with no page errors.
  - `test_admin1_paint`: a fixture conflict with `method: 'admin1'` and region `SD-DS` held by side b → that region's centre pixel is in side b's colour. Fixture region file routed for `data/regions/SDN.json`.
  - `test_control_missing`: route `control.json` → 404. Selection still opens, the Control section says "No information", and the countries are neutral-filled.
  - `test_backer_arcs`: the fixture with a North Korea backer → `world.arcsData()` has 1 arc with `conf: true`.
  - `test_mode_switch_clears`: select, then `setMode('news')` → `S.conf.sel === null`, no `conf` arcs, `#side` not showing the dossier.
- [ ] **Step 2:** Run. Expect FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run. Expect PASS.

### Task 9: Dossier card, news links, country tab

**Files:**
- Modify: `site/index.html`:
  - the CONFLICT block
  - `openStory` (~868): add a link line after COUNTRIES INVOLVED
  - the country tabs (~985): add `data-tab="conflict"`
  - `openCountry`: a branch for `S.ctab==='conflict'`
  - the `#card` click handler: `[data-conf]` → `confFocus`; `[data-conf-story]` → switch to News, set the day and `openStory`
- Test: `tests/test_conf_ui.py` (append)

**Interfaces:**
- Produces:
  - `confCardHTML(c) -> string`: sections in spec §9.5 order, with headings TIER badge, SIDES, CONTROL, CASUALTIES, DIRECT BACKERS, SUPPORT (SOURCED), RELATED NEWS, SOURCES. Empty sections show `NOINFO`. Alleged rows get " (alleged)". The colour-basis line is "Colours: <basis> ↗" (linked), shown only for red/blue sides.
  - `confFocus(id)`: `setMode('conf')` if needed, `await loadConf()`, then `openConflict(id)`.
  - `confStories(id) -> {date, story}[]`: from all `S.news.days`, newest first.
  - `confCountryHTML(name) -> string`: conflicts where the country is in `countries`, a party `n`, a backer or a supporter, with its role, as `[data-conf]` buttons. `NOINFO` if none.

- [ ] **Step 1: Write failing tests.**
  - `test_card_sections`: open `russia-ukraine` → `#card` text contains, in order, `SIDES`, `CONTROL`, `CASUALTIES`, `RELATED NEWS`, `SOURCES`; casualty rows show each `srcName`; "since 24 Feb 2022".
  - `test_story_link`: a fixture news story with `conflict: ['russia-ukraine']` → its card shows `→ CONFLICT · Russia–Ukraine war`; clicking it gives `S.mode==='conf'` and `S.conf.sel==='russia-ukraine'`.
  - `test_stale_story_link_hidden`: a story with `conflict: ['gone']` → no link, no page errors.
  - `test_related_news`: the dossier lists the fixture story headline; clicking it opens the story in News mode.
  - `test_country_tab`: `openCountry('North Korea')` with `S.ctab='conflict'` → lists Russia–Ukraine with the role "backer (troops)".
  - `test_alleged_marked`: a support row with `alleged: true` shows "(alleged)".
- [ ] **Step 2:** Run. Expect FAIL.
- [ ] **Step 3:** Implement. On phones the card uses the existing `#side` bottom-sheet behaviour (`openSide`), the same as the Alliances dashboard.
- [ ] **Step 4:** Run. Expect PASS.

### Task 10: Performance check and Alliances regression

**Files:**
- Create: `tests/perf_conf.py` (pattern: `tests/perf_ally.py`)

- [ ] **Step 1:** Write `perf_conf.py`. It times frames during: entering Conflict mode, selecting `russia-ukraine`, deselecting, selecting the largest `admin1` conflict, and switching back to News. It runs at desktop size and with `resize_window` mobile + 4× CPU throttle (CDP `Emulation.setCPUThrottlingRate`), and prints max and p95 frame ms per phase.
- [ ] **Step 2:** Run it against the real `site/data`. Pass: desktop max frame ≤ 50 ms in every phase. Record the phone numbers. A phase over budget gets fixed (fewer full repaints, smaller simplification tolerance), or an issue filed with the measurements if it can't be fixed here.
- [ ] **Step 3:** Run `python -m pytest tests/test_ally_ui.py tests/test_stack_ui.py tests/test_arms_ui.py -v`. Expect no new failures beyond the 2 known in issue #11.

**Checkpoint:** publish to the artifact (changed files only: `index.html`, `data/conflicts.json`, `data/conflicts/*`, new `data/regions/*.json`). Screenshot the live page in the browser pane (Conflict mode with Russia–Ukraine selected) for Uriel. Ask whether to commit.

## Phase C — Scheduled tasks and docs

### Task 11: News tagging and the monthly conflict task

**Files:**
- Modify: the "ATLAS nightly news update" scheduled task prompt; `CLAUDE.md` (scheduled-tasks table, layout, app structure, known gaps)
- Create: the "ATLAS monthly conflict refresh" scheduled task; the artifact's `tools/conflicts/` (copies of `pipelines/conflicts/*.py` + `CONFLICTS.md` + `frozen_seed.json`)

- [ ] **Step 1:** Find where the existing tasks live. Use `mcp__scheduled-tasks__list_scheduled_tasks`, and RemoteTrigger / the `schedule` skill for cloud tasks. Read the nightly news prompt in full before changing it.
- [ ] **Step 2:** Add a step to the news prompt. It reads `data/conflicts.json` from the live artifact and sets `conflict: [ids]` on each story per spec §7.4 (only when the story names a party or a place in the conflict). It drops tags where none of the story's countries is a conflict country, party, backer or supporter. It still writes only `data/news.json`.
- [ ] **Step 3:** Create the monthly task: 2nd of each month, 21:17 America/Puerto_Rico, push notification on completion. The prompt:
  - Opus orchestrator.
  - Run `tools/conflicts` `ucdp_fetch` → `make_jobs` (only new conflicts and those whose UCDP deaths, tier or start changed, plus all wars) → Haiku helpers (2 at a time) → `build` → `validate`.
  - Publish only `data/conflicts.json`, `data/conflicts/*` and new `data/regions/*.json` (patch, `shared_live: "public"`, `artifact_title: "ATLAS"`). On a 409, re-read and redo.
  - If UCDP or a control source can't be reached, keep last month's values for those, say so in the notification, and never blank data.
  - No reminders or new scheduled tasks.
- [ ] **Step 4:** Publish `tools/conflicts/*` to the artifact.
- [ ] **Step 5:** Run the news task once by hand (`run_scheduled_task`). Check that `data/news.json` on the live artifact has `conflict` fields and that the Task 1 validator passes with `news`. Watch the first monthly run when it fires (an issue reminds us: "Watch the first monthly conflict refresh run (2 Jan 2027)", label `enhancement`).
- [ ] **Step 6:** Update `CLAUDE.md`: layout lines for `pipelines/conflicts/` and `data/conflicts*`, a Conflict mode paragraph under App structure, both tasks in the table, and known gaps from Task 6. Close or comment on the related issues. File "Conflict timeline slider (after 3 monthly snapshots)" and "Non-state conflicts (cartels, communal) in Conflict mode" as `enhancement` issues.

**Checkpoint:** tell Uriel what changed in the scheduled tasks. Ask whether to commit.
