# ATLAS — Conflict globe mode: design

Date: 2026-12-06 · Status: draft for Uriel's review

Mockups (local only, gitignored): `.superpowers/brainstorm/conflict/look.html`. Uriel picked **globe option A (tier fill)** and **card option A (one scrolling dossier)**.

## 1. Intent

A fourth globe mode, **Conflict**, that shows every active war, armed conflict and frozen conflict/occupation in the world. For each one it shows the parties on each side, who controls which territory (in detail where a public source allows), casualty figures with their sources, and how long the conflict has lasted. News stories about a conflict link straight to it. A new monthly scheduled task keeps it current, next to the existing nightly news and monthly politics tasks.

Reader: the same ATLAS reader who sees a headline ("drone barrage on Kyiv", "RSF takes El Fasher") and wants the big picture of that war in one click.

## 2. Goals, non-goals, anti-goals

**Goals**
- Every conflict that meets the scope rule (§4) is listed, with tier, sides, start date, duration, casualties, control and sources.
- Detailed control areas where a public, machine-readable source with a licence that allows republishing exists. Province-level control elsewhere. Each area is dated and sourced.
- Each news story about a conflict carries a link to it, and each conflict's dossier lists its recent stories.
- A monthly refresh with no manual steps. Every month's state is archived so a timeline can be built later.
- 60 fps on phone and desktop (CLAUDE.md rule).

**Non-goals (v1)**
- Reconstructing past control maps or casualty series from before launch. History starts with the first monthly snapshot.
- A timeline slider UI. It comes once there are 3+ monthly snapshots (follow-up issue).
- Event-level dots (single battles, strikes), forecasts, terrorism without an armed conflict.
- Non-state conflicts with no government on either side (cartel wars, communal fighting). *My call, flagged for Uriel*: UCDP keeps these in a separate dataset with different counting. Adding them later is a scope extension, not a redesign.

**Anti-goals (failures even if it works)**
- Any invented or estimated-by-us figure, date, side or territory. Gaps say "No information".
- Calling a side the aggressor without a sourced basis (§6).
- A story linked to the wrong conflict.
- Frame drops from conflict painting (polygons as globe.gl meshes, per-frame DOM work).

## 3. Constraints (from CLAUDE.md and the repo)

- Overlays are painted into the 4096×2048 colour layer through `drawPolys` / `drawPolysRegion`, never as globe.gl polygons. Zoomed in, the detail overlay (DET) repaints at screen resolution.
- Research goes to Haiku helpers (Agent tool, `model: haiku`, `effort: low`, background), **at most two at a time**. Every claim needs a source URL. Helpers must not create reminders or scheduled tasks. Other sub-agents use Sonnet, never Opus (Uriel's preference).
- Neutrality: describe facts, no opinions on parties.
- **Artifact file budget:** the artifact allows 512 files per version and `site/` already has 389. A file per conflict (~70) plus a monthly archive per file would not fit. Hence the file layout in §7.
- Country names must match `properties.n` in `data/countries.json` exactly.
- Every issue not fixed in full goes to GitHub Issues (`UriFuentes/atlasnet`).
- My knowledge stops at June 2026, and the live news already mentions conflicts I can't confirm (an Iran war funding fight in Congress, Houthi strikes on Riyadh, Salvadoran troops in Haiti). The conflict list therefore comes only from fresh research.

## 4. Scope and tiers (Uriel: wars, minor and frozen)

Each conflict has exactly one tier:

| Tier | Rule | Source of the rule |
|---|---|---|
| `war` | ≥ 1,000 battle-related deaths in the latest full year or the trailing 12 months | UCDP state-based conflicts (annual dataset + monthly Candidate Events) |
| `minor` | 25–999 battle-related deaths on the same basis | UCDP, as above |
| `frozen` | below 25, but a UN mission monitors a ceasefire line, or the latest UN GA/SC resolution on the situation addresses a continuing occupation or unresolved armed conflict | UN peacekeeping mission list (UNFICYP, UNMOGIP, UNDOF, …) or the resolution on undocs.org (Uriel, Dec 2026: RULAC moved to warwatch.ch without these pages) |

- Covers UCDP **state-based** conflicts: interstate, intrastate and internationalized intrastate, i.e. a government on at least one side.
- **Tier basis:** the higher of the last full UCDP year and the sum of the trailing 12 months of Candidate events. UCDP's annual release lags about six months, and Candidate data catches wars that began this year.
- A conflict that started after UCDP's latest data and has no Candidate coding yet can enter from news sources. It shows the tier its sourced death counts support, or `minor` with the tier basis "No information" until UCDP codes it. *My call.*
- **Grouping:** UCDP codes a war such as Russia–Ukraine as one conflict, but some countries have several conflict dyads (Myanmar, Nigeria, Mali). We list conflicts as UCDP groups them (by `conflict_id`). Where UCDP lists several conflicts in one country, the helper notes them all and the build keeps them separate unless UCDP merges them. *My call.*
- **Ending:** a conflict below 25 deaths for a full calendar year, with no RULAC or UN-mission basis, moves to an `ended` list. It stays in the archive and is not shown in the active list.

## 5. Parties (Uriel: fighters + direct backers)

- **Sides:** two or more. Each side lists its fighting parties: states and armed groups, with UCDP names where they exist.
- **Direct backers:** states that send troops or carry out strikes for a side (e.g. North Korean troops in Kursk). Each has a side, a kind (`troops` / `strikes`), a from date and a source. Drawn as arcs on the globe.
- **Support:** arms, money, training and intelligence, listed under the side they support, with source. A row whose own source calls it alleged keeps `alleged: true` and shows "(alleged)". Not drawn on the globe.

## 6. Side colours (Uriel: blue defenders, red aggressors, by a sourced rule, grey if unclear)

Each side gets a role:
- **`red` (aggressor / occupier):** the side that a UN General Assembly or Security Council resolution, or an ICJ ruling, names as aggressor or occupying power (e.g. UNGA ES-11/1 for Russia in Ukraine, UNSC 541 for Northern Cyprus).
- **`blue` in interstate wars and occupations:** the other side.
- **Civil wars:** `blue` = the government that holds the country's UN seat; `red` = armed groups fighting it.
- **`grey1` / `grey2`:** neither rule settles it, e.g. the UN seat is disputed or deferred (Myanmar), rival governments (Libya), or interstate fighting without a UN finding.
- Every side stores `basis` (one plain sentence) and `basisSrc` (URL), and the dossier shows them under the sides: "Colours: red/blue per UNGA res. ES-11/1 (2 Mar 2022)".
- **Colours:** blue `#3d8bff`, red `#ff4d4d` (the existing conflict red), grey1 `#c8ced6`, grey2 `#7d8792` with a 45° hatch so the two greys stay apart on any screen. *My call.* Red already means "war tier" in the unselected view, but the tier fill is hidden while a conflict is selected (§9.3), so the two meanings never show together.

## 7. Data

### 7.1 `site/data/conflicts.json` (new; loaded when the mode is first entered)

```json
{
  "updated": "2026-12-06", "month": "2026-12",
  "tierDefs": { "war": {"text": "…", "src": "https://…"}, "minor": {…}, "frozen": {…} },
  "conflicts": [
    {
      "id": "russia-ukraine", "name": "Russia–Ukraine war", "tier": "war",
      "type": "interstate",                       // interstate | intrastate | internationalized | occupation
      "ucdp": 13243,                              // UCDP conflict_id or null
      "tierBasis": { "deaths": 0, "period": "2025", "src": "https://ucdp.uu.se/…" },
      "countries": ["Ukraine", "Russia"],          // where fighting happens (drives the tier fill)
      "centre": [35.0, 48.5],                      // camera target
      "start": { "date": "2022-02-24", "label": "full-scale invasion", "src": "https://…" },
      "roots": { "date": "2014-02-20", "label": "…", "src": "https://…" },   // optional
      "summary": "Two or three neutral sentences.", "summarySrc": ["https://…"],
      "sides": [
        { "id": "a", "role": "blue", "basis": "…", "basisSrc": "https://…",
          "parties": [ { "name": "Ukraine", "n": "Ukraine", "kind": "state", "src": "https://…" } ] },
        { "id": "b", "role": "red", "basis": "…", "basisSrc": "https://…",
          "parties": [ { "name": "Russia", "n": "Russia", "kind": "state", "src": "https://…" } ] }
      ],
      "backers": [ { "n": "North Korea", "side": "b", "kind": "troops", "from": "2024-10", "to": null, "src": "https://…" } ],
      "support": [ { "n": "…", "side": "a", "kind": "arms", "alleged": false, "src": "https://…" } ],
      "casualties": [
        { "type": "battle_deaths", "value": 0, "low": null, "high": null,
          "period": "2025", "asOf": "2026-06-10", "srcName": "UCDP", "src": "https://…" }
        // types: battle_deaths | civilians_killed | killed_total | military_killed | displaced_internal | refugees
      ],
      "control": { "file": "data/conflicts/control.json", "asOf": "2026-11-30", "method": "polygon",   // polygon | admin1 | none
                   "rest": "a", "restSrc": "https://…", "srcName": "…", "src": "https://…", "licence": "…",
                   "shares": [ { "side": "b", "of": "Ukraine", "pct": 0, "computed": true } ] },
      "sources": ["https://…"]
    }
  ],
  "ended": [ { "id": "…", "name": "…", "endedMonth": "2026-11", "reason": "…", "src": "https://…" } ]
}
```
(The `0` values above are placeholders in this schema, not data.)

- `countries` / `n` are exact `countries.json` names. `n` is null for an armed group.
- `casualties` keeps every sourced figure as its own row. No row is "the" number, and the dossier shows them all (Uriel's choice). A figure with only a range uses `low`/`high` and a null `value`.
- `start` is the start of the conflict or occupation as its main source dates it (Northern Cyprus 1974, Western Sahara 1975). When the current phase began later, an optional `phase` (`{date, label, src}`) records it and the card shows it as a second line. *My call.*
- `centre` is one point even for multi-theatre conflicts (Sahel, Myanmar). Backer arcs land there, and the camera fits all `countries` when they span more than one screen. *My call.*
- `shares` (% of a country held by a side) are computed by `build.py` from the polygons in an equal-area projection, only for `method: polygon`, and marked "computed from the source map". *My call.*

### 7.2 Control geometry: `site/data/conflicts/control.json` (one file, loaded on first selection)

- **Why one file:** the file budget (§3). One file keyed by conflict id keeps the artifact at +3 files in all (`conflicts.json`, `control.json`, the archive).
- **Shape:** `{ "<id>": { "asOf", "src", "areas": [ { "side": "b", "kind": "held" | "contested", "sides": ["a","b"] (contested only), "rings" | "regions": [admin-1 ids]: <delta-encoded rings, same encoding as borders10.json> } ] } }`.
- Geometry is simplified to about 0.01° (≈1 km), enough for the 4096 px layer (≈10 km/px) and the zoomed-in detail overlay. *My call.*
- **Province-level conflicts** (`method: admin1`) don't store shapes. Each area lists Natural Earth admin-1 ids and the client paints those regions from `data/regions/<ISO3>.json`. Missing region files (e.g. Sudan, Mali, Burkina Faso) are generated with `pipelines/elections/build_regions.py` (one file per country; about 10–15 new files, within budget).
- **Paint model** (*my call*): each conflict sets `control.rest`, the side that holds land not covered by any area, with a source (e.g. Ukraine: side a). The selection paints, bottom to top: (1) every land area of the conflict's `countries` in the `rest` side's role colour (light). If `rest` is null, or `method` is `none`, it uses a neutral light fill and the Control section says "No information". (2) Held areas in their holder's role colour. (3) Contested areas, hatched in the colours of the sides named in the area's `sides` list. A country that is a side's state in an interstate war (Russia, for example) takes that side's colour. Conflicts with 3+ sides work the same way, since each area names its holder.
- **Admin-1 ids** (*my call*): `make_jobs.py` first builds any missing `data/regions/<ISO3>.json` and puts each conflict country's id + name list in the helper's job file, so helpers pick from a closed list. A province is either held by one side or `contested` (listing the sides). Provinces are never split, and partial control counts as contested.
- **v1 detailed polygons** (*my call*): Ukraine is committed (DeepStateMap or ISW/CTP, whichever licence allows republishing). For every other war, the helper looks for a licensed polygon source. Where none is found the conflict uses `admin1`. Adapters for sources found later are follow-up issues.
- If `control.json` grows past ~1.5 MB, split it into `control-a.json` / `control-b.json` by size. *Left to the builder.*

### 7.3 Monthly archive: `site/data/conflicts/archive-<YYYY>.json`

Kept in the artifact even though the page doesn't read it yet, because the cloud scheduled task works from the artifact (it can't commit to this repo) and must read the previous months to append. One file per year, keyed by month: `{ "2026-12": { conflicts: <the month's conflicts.json without summaries>, control: <the month's control.json> } }`. The monthly task appends the new month. Not loaded by the page in v1. It feeds the future timeline. If a year's file gets too large to keep in the artifact, it moves to the repo only (`pipelines/conflicts/archive/`) and the artifact keeps the latest 12 months. *My call.*

### 7.4 News link: `conflict` field in `news.json` stories

Each story gets `"conflict": ["<id>", …]` (usually one id, or `[]`). The nightly news task sets it from the ids in `conflicts.json`, and only when the story is about that conflict's fighting, diplomacy or casualties. A shared country alone doesn't count (the Japan–China jet scramble gets no link). The task tags only stories whose text names a party or a place in the conflict. `validate.py` (run by both tasks) flags tags where none of the story's `countries` is a conflict country, party, backer or supporter, and the news task drops those tags. *My call.* The existing empty `thread` field is untouched.

## 8. Sources and licences

| What | Primary | Notes |
|---|---|---|
| Conflict list, tiers, battle deaths, parties | UCDP (CC BY 4.0): annual state-based + Candidate Events | Checked 2026-12-06: the API returns 401 without a token, but the downloads page serves the files with no token: `ucdpprio/ucdp-prio-acd-261-csv.zip` (conflict-years through 2025), `ged/ged261-csv.zip` (events through 2025), `candidateged/GEDEvent_v26_01_26_09.csv` (Jan–Sep 2026) and monthly `GEDEvent_v26_0_<m>.csv` (latest: October 2026). `ucdp_fetch.py` reads the file names from the downloads page, so new releases are picked up |
| Frozen/occupation basis | Geneva Academy RULAC; UN peacekeeping mission pages | |
| Red/blue basis | UN documents (undocs.org), ICJ judgments; UN credentials for "UN seat" | |
| Civilian deaths | UN OHCHR, UN missions, health ministries (labelled by name) | Each figure keeps its source name |
| Displacement | UNHCR, IDMC | |
| Detailed control | Per conflict: e.g. DeepStateMap or ISW/CTP for Ukraine; others as found | **Licence must allow republishing** with attribution; the helper records it. Without one, the conflict uses `admin1` or `none` |
| Start dates, backers, support | Government/UN/primary sources first, then wire services; Wikipedia only with a primary source cited behind it | |

**ACLED is excluded in v1.** Its terms restrict redistributing its data, so it is not used unless a licence check clears it. *My call.*

## 9. UI (index.html)

### 9.1 Mode switch
- `<option value="conf">Conflict</option>` in `#mode`, `body.conf` class, `S.conf = {sel, painted}` state.
- `setMode('conf')` loads `conflicts.json` once (like ECO / ALLY), hides `#day` and `#ind`, and saves `atlas-mode`.

### 9.2 Left panel (`#brief`)
- Header "CONFLICT · N ACTIVE", with the date of the data month.
- Groups WAR / MINOR ARMED CONFLICT / FROZEN / OCCUPATION. Each row shows a tier swatch, the name and the duration ("4y 9m", computed in the page from `start.date` to today).
- Sorting: wars and minor conflicts by `tierBasis.deaths` (descending); frozen by start date. *My call.*
- Click → `openConflict(id)`.

### 9.3 Globe, nothing selected (Uriel: option A, tier fill)
- `paintPolys` gets a `conf` branch. Each country in any conflict's `countries` is filled by its highest tier: war `rgba(255,77,77,.75)`, minor `rgba(255,77,77,.3)`, frozen grey 45° hatch.
- Map legend: the three tier swatches.
- No markers and no arcs.

### 9.4 Globe, a conflict selected
- The tier fill is replaced by the conflict's own painting: each of its `countries` gets a light fill in the role colour of the side it belongs to. Control areas are filled in the holder's role colour (held) or hatched (contested), all into the colour layer via `drawPolys`. Admin-1 conflicts paint their listed regions.
- Selected countries light up with the existing power-on reveal (RV).
- The camera flies to `centre`.
- Each direct backer gets one arc in its side's colour, from the backer's capital (`capitals.json`) to the conflict's `centre`, using the ARC launch-track engine as the Alliances hub arcs do.
- Deselect returns to the tier fill.

### 9.5 Dossier card (Uriel: option A, one scrolling card, like the Alliances group dashboard)
Top to bottom:
1. Tier badge, name, "since 24 Feb 2022 (full-scale invasion) · 4 y 9 m", roots line if any.
2. Summary.
3. **Sides:** one column per side with the role colour, its parties, backers ("+ North Korea (troops)"), and the colour basis line with its link.
4. **Control:** as-of date, method, source and licence; shares if computed. Otherwise "No information".
5. **Casualties:** one row per figure: type, value or range, period, source name (linked). Otherwise "No information".
6. **Direct backers** and **Support (sourced)**, alleged rows marked.
7. **Related news:** stories in `news.json` whose `conflict` includes the id (newest first). Clicking one switches to News mode and opens it.
8. **Sources.**

Phones: the same card in the bottom sheet, as the Alliances dashboard does.

### 9.6 Links from news
- A story card (and the phone story card) with a non-empty `conflict` gets a line "→ CONFLICT · Russia–Ukraine war".
- Clicking it runs `confFocus(id)`: switch to Conflict mode, then `openConflict(id)`.
- If `conflicts.json` has no such id (stale tag), the link is hidden.

### 9.7 Country panel
A **Conflict** tab next to Alliances lists the conflicts that country is in (as a fighting country, party, backer or supporter) with its role. Each name opens the dossier. "No information" if none. *My call*, to mirror the Alliances tab.

### 9.8 Performance
- The tier fill is one full paint on mode entry.
- Selecting a conflict repaints only the bounding rectangles of its countries and areas (`drawPolysRegion`), as the Alliances year steps do.
- No per-frame work beyond the existing arc and reveal shaders.
- Measure with a new `tests/perf_conf.py` (mode switch, select/deselect Ukraine and the largest admin-1 conflict) on desktop and a throttled phone profile. Budget: no frame over 50 ms on the desktop run.

## 10. Pipeline: `pipelines/conflicts/`

- `CONFLICTS.md`: helper rules (the schema above, exact country names, the tier/colour/scope rules, source priority, licence capture, "leave a gap with a note rather than guess", no reminders or scheduled tasks).
- `ucdp_fetch.py`: downloads the UCDP state-based annual data and Candidate events and writes `ucdp/candidates.json`: the conflict list, tier basis and parties. No LLM. Fills `ucdp`, `tierBasis` and the UCDP parties.
- `make_jobs.py`: splits conflicts into helper jobs of ~8 each. Haiku helpers research start/roots, sides' basis, backers, support, non-UCDP casualties, frozen-tier basis, control source + licence. At most 2 helpers at a time. Outputs go to `helper_out/<job>.json`.
- `control_fetch.py`: for conflicts with a licensed polygon source, downloads and converts it (simplify, delta-encode). One small adapter per source.
- `build.py`: merges UCDP + helpers + control → `site/data/conflicts.json`, `site/data/conflicts/control.json`, appends to the archive, computes shares.
- `validate.py`: checks names exist, enums, a `src` on every row, dates parse, every red/blue side has a basis, no conflict without a tier basis or "No information" note, ids stable across months (an id never changes once published), and that every `conflict` id in `news.json` exists.
- Tests: `tests/test_conflicts_pipeline.py` (validator and build on fixtures), `tests/test_conf_ui.py` (mode switch, list, select, dossier, news link, country tab; needs the :8765 server).

## 11. Scheduled tasks

- **New: "ATLAS monthly conflict refresh"**, 2nd of each month at 9:17 PM America/Puerto_Rico. Pick that day so it never publishes over the 1st-of-month politics run. *My call.*
  - Opus orchestrator + Haiku helpers: re-run `ucdp_fetch.py`, refresh changed conflicts, move ended ones, append the archive, validate, publish only `data/conflicts.json`, `data/conflicts/*` and any new `data/regions/*.json`.
  - If UCDP or a control source can't be reached from the cloud, the task keeps last month's figures for what it couldn't refresh, says so in the notification, and opens no gap in the data. The first run is watched by hand.
  - Push notification when done. The scripts go to the artifact's `tools/` folder like the economy ones.
- **Changed: "ATLAS nightly news update"** gets a step: read `conflicts.json` ids and names, and tag each story's `conflict` per §7.4. It still writes only `data/news.json`.
- Add both to the scheduled-tasks table in CLAUDE.md.

## 12. Approaches considered

1. **Own pipeline + own monthly task, news tagged by the news task** (chosen by Uriel). Failures stay isolated, it keeps the one-file-per-task habit, and links are precise.
2. Folding the refresh into the monthly politics task: one task, but it couples two heavy runs and breaks "politics task writes politics.json only".
3. Own task with news matched in the page by country + category: no news-task change, but wrong links (anti-goal).

Also considered for the globe: hotspot markers (B) and always-on control areas (C); and for the card, tabs (B). Uriel picked A and A.

## 13. Decisions log

| Decision | By |
|---|---|
| Scope: wars, minor armed conflicts and frozen conflicts/occupations | Uriel |
| Province control for the wars from a Sonnet pass (CONTROL.md, control_out/) | Uriel (Phase A checkpoint) |
| ~~Unknown control: neutral fill + outline, side colours only where control is sourced~~ replaced 11 Dec 2026: fighting states always show their side colour; grey only for listed countries that aren't fighting | Uriel |
| Sides with no sourced aggressor/defender: a fixed colour pair per conflict (picked from its id), never red or blue | Uriel (11 Dec 2026; red/blue excluded from the pairs: my call, they mean aggressor/defender) |
| UN-seat rule kept as is (Sudan, Kashmir blue/red) | Uriel (Phase A checkpoint) |
| Frozen basis broadened to the latest UN GA/SC resolution on the situation | Uriel (Phase A checkpoint) |
| Territory: detailed polygons where sourced and licensed, province-level elsewhere | Uriel |
| Casualties: several sourced figures, no single headline | Uriel |
| Parties: fighters + direct backers (arcs); other support listed | Uriel |
| History: snapshot + monthly archive, timeline later | Uriel |
| Globe: tier fill (A); card: one scrolling dossier (A) | Uriel |
| Blue defenders / red aggressors by a sourced rule; a colour pair when unclear (was greys) | Uriel |
| Own pipeline + task; news tagged by the news task | Uriel |
| UCDP thresholds; RULAC/UN missions for frozen; state-based only | my call |
| ACLED excluded pending licence check | my call |
| One `control.json` + yearly archive (file budget) | my call |
| Country panel Conflict tab | my call |
| Task on the 2nd at 9:17 PM | my call |

## 14. Delivery

1. **Pipeline + first dataset:** UCDP fetch, helpers, control adapters, build, validate. Review the dataset (spot-check each war against its first source) before any UI.
2. **UI:** mode, list, tier fill, selection painting, arcs, dossier, news links, country tab; tests + perf.
3. **Tasks:** update the news task, create the monthly conflict task, CLAUDE.md.
4. **Publish** (patch, `shared_live: "public"`, `artifact_title: "ATLAS"`), commit when Uriel asks. Open issues for gaps found (unlicensed control sources, missing casualty figures, the timeline UI follow-up, non-state conflicts).

## 15. Left to the builder

Function names and internals beyond those named; adapter code per control source; exact hatch patterns; the `control.json` split threshold; job sizes; test fixtures.
