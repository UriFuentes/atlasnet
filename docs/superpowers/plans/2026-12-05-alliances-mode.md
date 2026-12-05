# Alliances globe mode Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an Alliances globe mode to ATLAS: 13 security groups painted into the colour layer with stripes for overlaps, a global membership timeline, group dashboards, and an Alliances tab in the country panel, backed by sourced membership data and SIPRI military spending.

**Architecture:** A new `site/data/alliances.json` is built by `pipelines/alliances/` from two Haiku helper outputs plus a territory→sovereign map from Natural Earth. Military spending is merged into the published `economy.json` by a new `mil_merge.py`, without a full economy rebuild. In `site/index.html`, a new `ally` mode adds a code block that paints through the existing `paintPolys` → `drawPolys`/`drawPolysRegion` queue (and the DET overlay), reuses `world.arcsData` for hub treaties, and adds a dashboard and a country tab.

**Tech Stack:** Vanilla JS in the single-file `site/index.html` (globe.gl 2.46.2, Canvas 2D). Python 3.13 pipelines. pytest + Playwright (Python, already installed) for tests. `openpyxl` for the SIPRI spreadsheet (install it).

**Spec:** `docs/superpowers/specs/2026-12-05-alliances-mode-design.md` (read it with this plan). The approved look is `.superpowers/brainstorm/alliances/alliances-v2.html`; reuse its layout and CSS, never its sample data.

## Global Constraints

- Group ids, sets and colours, exactly: `nato #3d7dff`, `aukus #9b7bff`, `quad #21d0b2`, `fvey #e8e36a`, `usbi #6fc3ff` (western); `csto #ff4f5e`, `sco #ff9a2e`, `ruch #ff6fb5`, `runk #c23b3b` (eurasian); `eu427 #4ad66d`, `rio #c7f464`, `gccps #d9a55b`, `au #ffc89a` (regional). Hubs: `usbi`→`United States`, `ruch`/`runk`→`Russia`.
- Statuses: `member`, `observer`, `partner`, `suspended`. Only `member` fills; the rest are the dim dashed tier.
- History starts at the legal start of the treaty or charter in force (CSTO 1992, SCO 2001, AU 2002, EU 42.7 2009). Predecessors go only in a `predecessor` note.
- Default shown: `["nato","csto","sco"]`. localStorage key `atlas-ally`. The timeline is not persisted and starts at the current year. Slider range: 1946 to the current year.
- Stripes: 45°, 10 colour-layer px per band, band alpha .62, outline `rgba(255,255,255,.7)`. Single fill alpha .5 with outline .95 at 1.5·k. Dim tier: dash `[7,6]`·k, alpha .85, width 2.2·k, and fill .07 only when there is no full membership.
- Territories follow their sovereign unless they have their own row in that group. Palestine, Western Sahara, Taiwan, Kosovo and Antarctica never inherit.
- Every membership row, purpose, status definition, PSC seat and treaty carries a source URL. Gaps stay "No information".
- Performance: ≥ 60 fps; no globe.gl polygons; no per-frame work over many elements.
- Haiku helpers: `model: haiku`, `effort: low`, background, **at most 2 at a time** (follow-ups allowed for gaps), source URL per claim, no reminders or scheduled tasks.
- **No commits without asking Uriel.** When he says "commit changes", use a one-sentence message with no co-author lines, then push. Publish to the artifact automatically: `publish_files` patch, `shared_live: "public"`, `artifact_title: "ATLAS"`.
- Neutral wording everywhere. Copy for country with no memberships: `Not a member of any group ATLAS tracks.` Territory caveat: `Territories are shown with their sovereign state; a treaty's coverage of a territory can differ.`

## Review Focus

1. **Territory with its own row in a group** (e.g. a helper sources a separate status for Greenland): its own row must win over the parent's. Test in Task 5.
2. **A year when a shown group has no members yet** (slider at 1946 with NATO shown): counts show `—`, the chart draws, % of world shows no NaN. Tests in Tasks 5 and 8.
3. **All groups cleared:** the legend, the stripe key swatch and the globe must not throw. The mockup crashed here. Test in Task 6.
4. **Antimeridian countries** (Russia, Fiji, United States) during a year change: patch repaint must fall back to a full `drawPolys()` for `f.wrap` features, leaving no half-painted copies. Test in Task 7.
5. **Leaving Alliances mode while the timeline plays,** or switching to Economy or News: play stops, ally arcs clear, news markers return, and `S.ctab` falls back as Economy does. Test in Task 6.

---

### Task 1: Territory → sovereign map

**Files:**
- Create: `pipelines/alliances/build_territories.py`
- Create: `pipelines/alliances/territories.json` (generated, committed)
- Test: `tests/test_alliances_pipeline.py`

**Interfaces:**
- Produces: `territory_map(ne: dict, names: set[str], ren: dict[str,str]) -> dict[str,str]` (ATLAS territory name → ATLAS sovereign name); file `pipelines/alliances/territories.json`.

- [ ] **Step 1: Write the failing tests**

```python
from pipelines.alliances.build_territories import territory_map
NE={'features':[
 {'properties':{'NAME':'Greenland','SOVEREIGNT':'Denmark'}},
 {'properties':{'NAME':'Puerto Rico','SOVEREIGNT':'United States of America'}},
 {'properties':{'NAME':'Palestine','SOVEREIGNT':'Israel'}},
 {'properties':{'NAME':'Denmark','SOVEREIGNT':'Denmark'}}]}
REN={'United States of America':'United States'}
NAMES={'Greenland','Denmark','Puerto Rico','United States','Palestine','Israel'}
def test_territories_map_to_sovereign():
    t=territory_map(NE,NAMES,REN)
    assert t=={'Greenland':'Denmark','Puerto Rico':'United States'}
def test_disputed_never_inherit():
    assert 'Palestine' not in territory_map(NE,NAMES,REN)
```

- [ ] **Step 2: Run and see it fail.** `python -m pytest tests/test_alliances_pipeline.py -q` → ImportError.
- [ ] **Step 3: Implement `territory_map` and a `__main__`.** The main downloads `https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson`, reads `site/data/countries.json` names, and reuses the `REN` dict copied from `pipelines/map/build_countries.py`. It adds `Hong Kong`/`Macao`→`China` if NE lacks them and writes `territories.json`. Skip entries whose names aren't in `names`, self-mapped entries, and the never-inherit set. Add empty `pipelines/__init__.py` and `pipelines/alliances/__init__.py` files, plus a `tests/conftest.py` that puts the repo root on `sys.path`, so the tests can import.
- [ ] **Step 4: Run the tests and the script.** pytest passes. `python pipelines/alliances/build_territories.py` prints the map, which should include Greenland→Denmark, Åland→Finland, Puerto Rico→United States and Aruba→Netherlands, and must not include Taiwan, Kosovo or Palestine.

### Task 2: Validator and builder for `alliances.json`

**Files:**
- Create: `pipelines/alliances/validate.py`, `pipelines/alliances/build.py`, `pipelines/alliances/groups.json` (static per-group meta: id, set, name, full, colour, hub, from the Global Constraints)
- Test: `tests/test_alliances_pipeline.py`

**Interfaces:**
- Consumes: `territories.json` (Task 1).
- Produces: `validate(data: dict, names: set[str]) -> list[str]` (empty = valid); `merge(parts: list[dict], meta: list[dict], territories: dict, status_defs: dict) -> dict` in the shape of spec §6.1; CLI `python pipelines/alliances/build.py`, which writes `site/data/alliances.json`, prints per-group current member counts, and exits 1 on validation errors.
- Year rule used everywhere: `year(s) = int(s[:4])`; a row is active in Y when `year(from) <= Y and (to is None or year(to) > Y)`.

- [ ] **Step 1: Write the failing tests**, each building a minimal valid dict with one group and one row and then breaking one thing:
  - `test_valid_minimal` → `[]`
  - `test_unknown_country` (`n:'Atlantis'`) → error mentioning `Atlantis`
  - `test_bad_status` (`status:'applicant'`) → error
  - `test_missing_src` → error
  - `test_from_after_to` (`from:'2010', to:'2005'`) → error
  - `test_overlap_same_status` (two `member` rows 2001–null and 2005–null for one country) → error
  - `test_hub_must_be_member` (`hub:'Russia'` with no Russia row) → error
  - `test_merge_keeps_meta_colour`: `merge(...)['groups'][0]['colour']=='#3d7dff'` for `nato`
- [ ] **Step 2: Run and see them fail.**
- [ ] **Step 3: Implement `validate` and `merge`.** `merge` takes helper parts keyed by group id and overlays `groups.json` meta. Meta wins for id, set, colour, hub, name and full name. Helpers supply founded, hq, purpose, purposeSrc, statusDefs, members, psc, treaties, predecessor and sources. `merge` also adds `updated` (today), `statusDefs` (the four defaults from spec §5 copied verbatim) and `territories`.
- [ ] **Step 4: Run the tests and confirm they pass.**

### Task 3: Membership research (2 Haiku helpers) and real data

**Files:**
- Create: `pipelines/alliances/ALLIANCES.md` (helper rules), `pipelines/alliances/jobs/A.md`, `pipelines/alliances/jobs/B.md`
- Create: `pipelines/alliances/helper_out/A.json`, `helper_out/B.json` (helper outputs)
- Create: `site/data/alliances.json` (built)

**Interfaces:**
- Consumes: `validate`/`merge` (Task 2). Helper output shape is `{"groups": {"<id>": {founded, hq, purpose, purposeSrc, predecessor?, statusDefs?, members:[...], psc?, treaties?, sources:[...]}}}`.

- [ ] **Step 1: Write `ALLIANCES.md`** from spec §5–§7. Include the exact country-name list (every `n` in `countries.json`), formal tiers only, no applicants or partnership programmes, history from the current treaty's start, one row per status period, ISO dates or bare years, and `src` on every row. Source preference: official site, treaty depositary, government page; Wikipedia only when it cites a primary source, and then cite that source. Leave gaps with a `note`, never guess. Name the cases to handle: Venezuela Rio Treaty 2019 contested (note, not counted), Armenia CSTO frozen 2024 (`suspended` + note), Quad lapse 2008–2017, New Zealand ANZUS 1986, AU suspensions with dates and current status, the 15 current AU PSC seats with terms. No reminders or scheduled tasks.
- [ ] **Step 2: Write job files.** A = `nato aukus quad fvey usbi csto sco ruch runk`; B = `eu427 rio gccps au`. Each names its output path.
- [ ] **Step 3: Dispatch both helpers in parallel** (Agent tool, `model: haiku`, `effort: low`, background), each told to read `ALLIANCES.md` and its job file.
- [ ] **Step 4: Validate.** `python pipelines/alliances/build.py`. Expected: exit 0 and current counts NATO 32, CSTO 6 incl. Armenia suspended (5 full), SCO 10, EU 27, GCC 6, AU 55 incl. suspended. Any group that is incomplete or failing → one follow-up helper for just that group (still ≤ 2 at a time).
- [ ] **Step 5: Spot-check** each group's member list and three dates against its first source URL (open the page). Fix or blank anything unsupported, then rebuild.

### Task 4: Military spending merged into `economy.json`

**Files:**
- Create: `pipelines/economy/mil_merge.py`
- Modify: `site/data/economy.json` (adds `s.mil`, `s.milGdp` only)
- Test: `tests/test_mil_merge.py`

**Interfaces:**
- Produces: `combine(wb: dict[int,float], sipri: dict[int,float], years: list[int]) -> dict|None` → `{"v":[...], "src":"SIPRI", "via":"World Bank"|"SIPRI file"|"both"}`, with `v` aligned to `years` (one value per year, `None` where missing), or `None` if every value is missing. `merge(eco: dict, wb_usd, wb_pct, sip_usd, sip_pct) -> dict`, where the inputs are `{atlas_name: {year: value}}`. Units: `mil` in US$ billions (like `gdp`), `milGdp` in % of GDP.
- Consumes: `economy.json` `years` = `[first, lastActual, last]` → actual years `range(first, lastActual+1)`.

- [ ] **Step 1: Write the failing tests:**
  - `test_wb_wins_over_sipri`: `combine({2024:5.0},{2024:6.0,2023:4.0},[2023,2024])['v']==[4.0,5.0]` and `via=='both'`
  - `test_all_missing_is_none`: `combine({},{},[2024]) is None`
  - `test_merge_leaves_other_fields`: after `merge`, every pre-existing key of a country (and its other `s` series) is unchanged
  - `test_sipri_unavailable_markers`: parsing helper `cell(v)` returns `None` for `'xxx'`, `'. .'` and `''`, and a float otherwise
- [ ] **Step 2: Run and see them fail.**
- [ ] **Step 3: Implement.** Fetch WB `MS.MIL.XPND.CD` (÷1e9) and `MS.MIL.XPND.GD.ZS` for `date=2016:2026` and map by `countryiso3code` to the `iso3` in `economy.json`. Download `https://www.sipri.org/sites/default/files/SIPRI-Milex-data-1949-2025_v1.2.xlsx`. Read sheets "Current US$" (US$ m → ÷1000) and "Share of GDP" (fraction → ×100), matching names to ATLAS names through an alias dict and printing the unmatched names. Write `economy.json` back with the same `separators` and `ensure_ascii` style as the existing file, so the diff only adds the two series.
- [ ] **Step 4: Run the tests and the script.** `pip install openpyxl`, then `python pipelines/economy/mil_merge.py`. Expected: the United States 2025 `mil` value is ≈ 954.4 (from the WB API check on 2026-12-05), and the script reports the number of countries with each series. `git diff --stat site/data/economy.json` shows one file changed.

### Task 5: Alliance state logic in index.html

**Files:**
- Modify: `site/index.html`. Add a `/* ---------- ALLIANCES ---------- */` block after the ECONOMY block (~line 753). Extend `window.__atlas` with `ally` and `MAP`, which Task 7's pixel tests read.
- Test: `tests/test_ally_ui.py` (pytest + Playwright sync. A fixture opens `http://localhost:8765/index.html` (preview server `atlas`), waits for `#boot.gone`, and fails on any `pageerror`.)

**Interfaces:**
- Produces (all on `window.__atlas.ally` too):
  - `loadAlly(): Promise<void>`: fetches `data/alliances.json` once (failure → `ALLY={groups:[],territories:{},failed:true}`) and calls `loadEco()`.
  - `S.ally = {shown:Set<string>, year:number, sel:string|null, playing:number|null}`
  - `allyGroup(id): object`
  - `allyStatus(g, name, year): row|null` (member beats dim tiers; territory fallback through `ALLY.territories` only when `g` has no row for `name`)
  - `allyMembers(g, year): string[]` (full members, sovereign names only)
  - `allyState(name, year): {full:string[], dim:string[]}` (ids of shown groups in `ALLY.groups` order)

- [ ] **Step 1: Write the failing tests**, calling `page.evaluate` on `__atlas.ally` after `loadAlly()`, with a small fixture injected through `__atlas.ally._setData(obj)`:
  - `test_member_beats_observer` (India rows observer 2005–null and member 2017–null → status `member` in 2020, `observer` in 2010)
  - `test_territory_inherits` (Greenland → Denmark's NATO row)
  - `test_territory_own_row_wins` (Greenland with its own `observer` row → `observer`)
  - `test_left_member_inactive` (Uzbekistan CSTO 1992–1999 → `null` in 2000)
  - `test_no_members_year` (`allyMembers(nato,1946)` → `[]`)
- [ ] **Step 2: Run and see them fail.** `python -m pytest tests/test_ally_ui.py -q` → the `__atlas.ally` property is undefined.
- [ ] **Step 3: Implement** the functions above plus `_setData`. `S.ally.shown` loads from `atlas-ally` (falling back to the default trio, and dropping unknown ids).
- [ ] **Step 4: Run and confirm they pass.**

### Task 6: Mode switch, left panel and timeline legend

**Files:**
- Modify: `site/index.html`. Touch the `#mode` options (line 214); `setMode` (~872); `renderList`, `_renderFilters` (~621–626); `drawLayers` (~587); the boot line restoring `atlas-mode` (~983); and add CSS for `.grp`, `.tg`, `.gn`, `.tl*` ported from the v2 mockup.
- Test: `tests/test_ally_ui.py`

**Interfaces:**
- Consumes: Task 5.
- Produces: `setMode('ally')`; `renderAllyList(): string` (HTML for `#list`, using data attributes `data-ally-t` for the toggle and `data-ally-g` for the name); `allyLegend(): string` (HTML for `#legend`, with ids `#allyPlay`, `#allyYear`, `#allyYr`, `#allyCounts`); `allySetYear(y: number): void` (Task 7 fills in the painting); `allyStop(): void` (stops play).

- [ ] **Step 1: Write the failing tests:**
  - `test_mode_option`: `#mode option[value=ally]` exists and selecting it gives `body.ally`, a hidden `#day` and `#ind`, and `S.ctab=='alliances'`.
  - `test_default_shown`: with localStorage cleared, the left list has 3 pressed toggles, `nato csto sco`.
  - `test_toggle_persists`: click the AUKUS toggle, reload, and AUKUS is still shown.
  - `test_clear_all_no_error`: click CLEAR; no pageerror, the counts text reads "No groups shown", and the key swatch still renders.
  - `test_leave_mode_while_playing`: press play, then switch to News. `S.ally.playing` is null, `world.arcsData()` equals the news arcs, story markers are visible, and `S.ctab` is `news`.
  - `test_mode_restored_on_boot`: `atlas-mode=ally` in storage → page boots in Alliances.
- [ ] **Step 2: Run and see them fail.**
- [ ] **Step 3: Implement.** Introduce `const newsMode=()=>S.mode==='news'` and use it where the current code tests `S.mode==='econ'` to mean "not news" (`drawLayers`, the progressive arc step, `renderList`, `_renderFilters`), keeping the econ-specific branches. `setMode('ally')` calls `loadAlly()`, sets `S.ctab='alliances'`, hides `#day`/`#ind`, and calls `allyStop()` when leaving the mode. Leaving `ally` resets `S.ctab` to `news` when it was `alliances`. Play steps one year every 150 ms from 1946 (or the current position) to the current year. The legend counts list each shown group's current members, or `—`.
- [ ] **Step 4: Run and confirm they pass.**

### Task 7: Painting, stripes, arcs and timeline repaint

**Files:**
- Modify: `site/index.html`. Change `paintPolys` (~346) to branch to `paintAlly(x,k)` when `S.mode==='ally'`; arc accessors in `drawLayers`; `world.onArcClick` (~599).
- Test: `tests/test_ally_ui.py`, `tests/perf_ally.py`

**Interfaces:**
- Consumes: Tasks 5–6, `each`, `bbPx`, `drawPolys`, `drawPolysRegion`, `flickPaint`, `MAP.ctx`, `DET`.
- Produces: `paintAlly(x: CanvasRenderingContext2D, k: number): void`; `allyPattern(x, ids: string[], k: number): CanvasPattern`; `allyArcs(): object[]` (same start/end field names as `arcsFor()`, plus `ally:true`, `col`, `alpha`, `g` = group id); `allySetYear(y)` does the patch repaint.

- [ ] **Step 1: Write the failing tests:**
  - `test_stripe_pixels`: show CSTO + SCO and read the colour-layer pixels inside Kazakhstan (at its `properties.c` mapped to MAP px via `__atlas`). Expect both CSTO-red-dominant and SCO-orange-dominant pixels within a 40 px window.
  - `test_single_fill_colour`: a pixel inside Poland with only NATO shown is blue-dominant.
  - `test_partner_outline_only`: Turkey with only SCO shown has its interior pixel equal to the no-overlay pixel (no fill beyond .07 alpha, within a tolerance of 25 per channel).
  - `test_hub_arcs`: show `usbi` → `world.arcsData()` has one arc per active partner, all with `ally:true`. Hide it → 0 ally arcs.
  - `test_year_patch_wrap_fallback`: spy on `drawPolys` and `drawPolysRegion`. Stepping 2023→2024 with NATO shown makes a region call for Sweden only. Stepping 1991→1992 with CSTO shown (Russia changes) makes a full `drawPolys` call.
- [ ] **Step 2: Run and see them fail.**
- [ ] **Step 3: Implement.** Paint values come from the Global Constraints. `allyPattern` builds a tile of `n·10·r` px, where `r = k>=1 ? 1 : Math.min(16, Math.ceil(1.2/k))`, with bands drawn at 45° (the tile geometry from the mockup's `stripes()`), then calls `pattern.setTransform(new DOMMatrix().scale(1/r))`. Cache by `x===MAP.ctx` + ids + r. `allySetYear(y)` compares `allyState` for every name between the last painted year and `y`. If the changes include a `f.wrap` country or there are more than 25 of them, it calls `drawPolys()`, otherwise `drawPolysRegion(bbPx(f.bb))` for each change. It coalesces slider `input` events to one call per animation frame. Ally arcs use `arcColor(rgba(col,alpha))`, stroke .45, no dash animation, and `arcLabel` = group name. Clicking an ally arc opens that group's dashboard.
- [ ] **Step 4: Run and confirm they pass.**
- [ ] **Step 5: Perf check.** Write `tests/perf_ally.py`, modelled on `tests/perf2.py` but with local paths and the bundled Chromium: enter Alliances, measure 2.5 s idle fps, then play 1946→2026 while recording rAF intervals. Run it at 1440×900 and at a 390×844 mobile viewport. Expected: median fps ≥ 60 at both, and no frame over 50 ms during play on desktop. Record the numbers for the final report; any miss → GitHub issue with measurements.

### Task 8: Group dashboard

**Files:**
- Modify: `site/index.html` (side panel `#card`; CSS for `.dh`, `.tiles`, `.mem`, `.yrrow`, `canvas.chart` from the v2 mockup)
- Test: `tests/test_ally_ui.py`

**Interfaces:**
- Consumes: Tasks 5–7; `ECO`, `nf`, `fBn`, `fPop`.
- Produces: `openGroup(id: string): void` (shows the group too); `allyGroupHTML(g): string`; `allyChart(cv: HTMLCanvasElement, g): void` (redrawn by `allySetYear`); `allyTotals(g): {gdp, pop, mil, wGdp, wPop, wMil, missing:{gdp:string[], pop:string[], mil:string[]}}` (current members, `ECO.rankYear.gdp` year index).

- [ ] **Step 1: Write the failing tests:**
  - `test_dashboard_sections`: `openGroup('nato')` shows the headings `COMBINED`, `WHAT THE STATUSES MEAN`, `MEMBERSHIP OVER TIME` and `SOURCES`, and `FOUNDED 1949`.
  - `test_status_section_only_used`: NATO lists only `Member`; SCO lists `Member`, `Observer` and `Dialogue partner` (each with its definition text from the data).
  - `test_totals_no_nan_and_missing_listed`: no `NaN` anywhere in `#card`. A member without `mil` appears in an "excludes:" line.
  - `test_au_psc_and_hub_treaties`: `openGroup('au')` lists 15 PSC rows; `openGroup('usbi')` lists treaties with dates.
  - `test_chart_follows_global_year`: after `allySetYear(1980)`, rows for years > 1980 have class `fut`.
  - `test_alliances_failed_load`: with `_setData({groups:[],territories:{},failed:true})`, the left panel shows `No information`.
- [ ] **Step 2: Run and see them fail.**
- [ ] **Step 3: Implement** the sections in spec §8.6 order. The predecessor note goes under the purpose. The territory caveat goes in SOURCES. Military tiles read `s.mil`/`s.milGdp` with the source line "SIPRI".
- [ ] **Step 4: Run and confirm they pass.**

### Task 9: Country panel Alliances tab

**Files:**
- Modify: `site/index.html` (`openCountry` tab bar ~746, tab click handler, `setMode` default tab)
- Test: `tests/test_ally_ui.py`

**Interfaces:**
- Consumes: Tasks 5, 8.
- Produces: `allyHTML(name: string): string`; tab id `alliances`.

- [ ] **Step 1: Write the failing tests:**
  - `test_tab_present_all_modes`: four tabs in News mode too, and clicking Alliances loads the data.
  - `test_turkey_rows`: in 2026, NATO `Member since 1952`; SCO `Dialogue partner` with its definition line.
  - `test_former_memberships`: Uzbekistan shows CSTO under FORMER.
  - `test_territory_note`: Greenland shows `Territory of Denmark` and the caveat sentence.
  - `test_no_memberships_copy`: Switzerland shows `Not a member of any group ATLAS tracks.`
  - `test_group_link_opens_dashboard`: clicking NATO in Turkey's tab opens the NATO dashboard.
- [ ] **Step 2: Run and see them fail.**
- [ ] **Step 3: Implement** as spec §8.7, rows as of `S.ally.year`.
- [ ] **Step 4: Run and confirm they pass.**

### Task 10: Docs, issues, publish, hand-off

**Files:**
- Modify: `CLAUDE.md` (layout: `data/alliances.json`, `pipelines/alliances/`; app structure: Alliances mode, `S.ally`, `paintAlly`, timeline patch repaint; economy: `mil`/`milGdp`; known gaps found by helpers)
- Modify: `.gitignore` (add `.superpowers/`)

- [ ] **Step 1: Run the full suite.** `python -m pytest tests -q` → all pass. Also `python tests/perf_ally.py` (numbers recorded).
- [ ] **Step 2: Visual check** in the `atlas` preview: desktop and mobile screenshots of Alliances mode with the default trio, the NATO dashboard, and Turkey's tab.
- [ ] **Step 3: GitHub issues** (`gh issue list` first): wire alliances into the monthly politics refresh; Economic orgs mode (reuse engine); each data gap the helpers left; any perf miss.
- [ ] **Step 4: Publish.** `get_artifact` for the live version, then `publish_files` patch with `index.html`, `data/alliances.json`, `data/economy.json` and `tools/mil_merge.py`, plus `shared_live: "public"` and `artifact_title: "ATLAS"`. On a 409, re-read and redo on the live files.
- [ ] **Step 5: Ask Uriel to commit** (spec, plan, pipelines, tests, site files, CLAUDE.md).
