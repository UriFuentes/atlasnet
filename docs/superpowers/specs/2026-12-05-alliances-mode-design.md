# ATLAS — Alliances globe mode: design

Date: 2026-12-05 · Owner: Uriel · Status: draft for approval
Spec source: ATLAS planning doc, section "Alliances and economic organizations" (https://claude.ai/artifact/PdaahHDpzUvmDm4EF2DrRM)
Approved look: mockup `.superpowers/brainstorm/alliances/alliances-v2.html` (served by the `mockups` entry in `.claude/launch.json`, port 8766). Its membership data is sample data typed from memory and must not be reused.

## 1. Intent

ATLAS is Uriel's daily situation-room view of world affairs. The Alliances mode shows who is bound to whom in security terms. It answers questions like "who is in which bloc", "where do blocs overlap", "how did a bloc grow" and "which alliances is this country in". It is phase 3 of the planning doc, security half only. The Economic orgs mode comes later and should reuse this engine.

## 2. Goals, non-goals, anti-goals

**Goals**
- A third globe mode, **Alliances**, in the header mode select (News · Economy · Alliances).
- 13 groups in three sets, exactly the planning doc's list (§4).
- Members of the shown groups light up in the group's colour. A country in 2+ shown groups gets diagonal stripes, one colour per group. Formal non-member tiers (observer, dialogue partner, suspended) get a dimmer dashed outline.
- One **global timeline slider** (with play) that shows memberships as of any year, joins and exits included.
- A **group dashboard** covering founding year, HQ, purpose, member count, combined GDP, population and military spending with world shares, what each status means, a membership-over-time chart, joins/leaves by year, and sources.
- A fourth **country-panel tab, Alliances**, showing the country's memberships, statuses (with a short explanation of each non-member status) and former memberships.
- Military spending data from SIPRI (via the World Bank API, with gaps filled from SIPRI's own spreadsheet), stored in `economy.json`.

**Non-goals (this round)**
- The Economic orgs mode (OPEC, ASEAN, G20 and so on). The engine is built so it can reuse the same code and data shape, but no economic-org data is gathered.
- Per-dashboard timeline sliders. Uriel chose a single global slider.
- NATO's partnership programmes (Partnership for Peace and so on), applicants and candidates.
- Historical combined GDP or military totals per slider year.
- Wiring alliances into the monthly politics refresh (logged as a follow-up issue).

**Anti-goals (a failure even if it works)**
- Any membership, date or status without a source URL. Gaps stay "No information".
- Dropping below 60 fps on phone or desktop, including while the timeline plays.
- Building fills as globe.gl polygons, or adding a second globe layer.
- Opinions about any group or country. Purposes and status meanings are stated as the group's own charter or treaty describes them.

## 3. Constraints (from CLAUDE.md)

- Colours are painted into the existing 4096×2048 colour layer through `paintPolys` / `drawPolys` / `drawPolysRegion`, and into the detail overlay (DET) when zoomed in.
- Research goes to Haiku helpers (`model: haiku`, `effort: low`, background, parallel), with a source URL per claim and no reminders or scheduled tasks. **Uriel's limit: exactly 2 helpers.**
- The artifact is public: publish with `publish_files` patch, `shared_live: "public"`, `artifact_title: "ATLAS"`. Republish automatically, but ask before committing.
- Neutral wording. Data integrity over completeness.
- Issues we don't fully fix go to GitHub Issues (`UriFuentes/atlasnet`).

## 4. The groups

| Set | id | Group | Shape |
|---|---|---|---|
| Western security | `nato` | NATO | bloc |
| | `aukus` | AUKUS | bloc |
| | `quad` | Quad | bloc (dialogue, no defence clause) |
| | `fvey` | Five Eyes | bloc (intelligence) |
| | `usbi` | US bilateral defence treaties: Japan, South Korea, Philippines, ANZUS (Australia; New Zealand's US obligations suspended since 1986), Manila Pact (Thailand) | hub `United States` |
| Eurasian blocs | `csto` | CSTO | bloc |
| | `sco` | SCO | bloc |
| | `ruch` | Russia–China Treaty of Good-Neighbourliness (2001) | hub `Russia` |
| | `runk` | Russia–North Korea Comprehensive Strategic Partnership Treaty (2024) | hub `Russia` |
| Regional security | `eu427` | EU mutual-defence clause (TEU Art. 42.7) | bloc |
| | `rio` | Rio Treaty (TIAR) | bloc |
| | `gccps` | GCC Peninsula Shield Force | bloc |
| | `au` | African Union peace & security: all AU members; suspended members as the dim tier; current 15 PSC members listed in the dashboard | bloc |

**Colours, palette A "distinct hues" (Uriel's choice):** `nato #3d7dff`, `aukus #9b7bff`, `quad #21d0b2`, `fvey #e8e36a`, `usbi #6fc3ff`, `csto #ff4f5e`, `sco #ff9a2e`, `ruch #ff6fb5`, `runk #c23b3b`, `eu427 #4ad66d`, `rio #c7f464`, `gccps #d9a55b`, `au #ffc89a`.

**Default shown on first entry:** NATO, CSTO and SCO. After that the shown set is remembered in localStorage (`atlas-ally`).

## 5. Membership statuses

| Status | Drawn as | Default meaning (shown in UI) |
|---|---|---|
| `member` | fill + solid outline (stripes if in 2+ shown groups) | Full party to the treaty or organization, with every right and obligation it carries (including mutual defence where the treaty has it). |
| `observer` | dashed outline, faint fill if no full membership | Attends meetings and summits but has no vote and no treaty obligations; often a step towards membership. |
| `partner` (e.g. SCO dialogue partner) | dashed outline | Cooperates with the group on chosen areas, with no say in decisions; a looser tie than observer status. |
| `suspended` | dashed outline | Still a member on paper, but barred from (or has frozen) its participation. |

Only **formal tiers the group itself defines** count (Uriel's choice). Each group may override a meaning with its own sourced wording, e.g. SCO dialogue partners, AU suspension after unconstitutional changes of government, or Armenia freezing its CSTO participation. The defaults above are written by us as plain-language summaries. Group-specific wording comes from the helpers with a source.

A country's status in a group for year Y: from all its rows with `from ≤ Y < to`, `member` beats the dim tiers.

## 6. Data

### 6.1 `site/data/alliances.json` (new)

```json
{
  "updated": "2026-12-05",
  "statusDefs": { "member": "…", "observer": "…", "partner": "…", "suspended": "…" },
  "territories": { "Greenland": "Denmark", "Puerto Rico": "United States", "Hong Kong": "China", "…": "…" },
  "groups": [
    {
      "id": "nato", "set": "western", "name": "NATO", "full": "North Atlantic Treaty Organization",
      "colour": "#3d7dff", "founded": 1949, "hq": "Brussels", "hub": null,
      "purpose": "…", "purposeSrc": "https://…",
      "statusDefs": { "partner": { "text": "…", "src": "https://…" } },
      "members": [
        { "n": "Turkey", "status": "member", "from": "1952-02-18", "to": null, "note": null, "src": "https://…" }
      ],
      "psc": [ { "n": "…", "term": "2024–2027", "src": "https://…" } ],
      "treaties": [ { "name": "…", "signed": "1951-08-30", "partners": ["Philippines"], "src": "https://…" } ],
      "sources": [ "https://…" ]
    }
  ]
}
```

- `n` must be an exact `properties.n` from `data/countries.json`.
- `from`/`to` are ISO dates, or a year (`"1952"`) when only the year is sourced. The slider works in years: a row is active in year Y when `year(from) ≤ Y` and (`to` is null or `year(to) > Y`).
- Each status period is its own row. India's SCO membership, for example, is an observer row 2005–2017 and then a member row from 2017. The Quad's 2008–2017 lapse is shown as two member periods.
- **History starts at the legal start of the treaty or charter still in force** (Uriel's choice): NATO 1949, Rio 1947, Five Eyes 1946, CSTO 1992 (same Collective Security Treaty), SCO 2001, AU 2002, EU Art. 42.7 2009 (Lisbon), and so on. `founded` uses the same date. Predecessors (Shanghai Five 1996, OAU 1963, WEU) are named in an optional `predecessor` text field with a source and shown as a note in the dashboard. They are never counted as membership.
- `psc` only for `au`. `treaties` only for hub groups (`usbi`, `ruch`, `runk`).
- `territories` maps each separate territory entity to its sovereign state. It is built from Natural Earth's `SOVEREIGNT` field (the same source as `countries.json`) by the build script, with Hong Kong and Macao mapped to China.

### 6.2 Territories follow their parent (Uriel's choice)

A territory with no row of its own takes its parent's status in every group (Greenland lights with Denmark, Puerto Rico with the US). A territory's own row, if a helper sources one, wins.

*My call:* because treaty coverage of territories can differ (NATO's Article 6 area, for example, doesn't reach Guam), the dashboard footer and the country tab say "Territories are shown with their sovereign state; a treaty's coverage of a territory can differ." This is a factual caveat, not a change to the drawing.

### 6.3 Military spending (in `economy.json`)

- `pipelines/economy/econ_fetch.py` adds World Bank `MS.MIL.XPND.CD` (current US$) and `MS.MIL.XPND.GD.ZS` (% of GDP). Both are SIPRI-sourced, the API was checked reachable on 2026-12-05, and the latest year is 2025.
- New `pipelines/economy/sipri_fill.py` downloads SIPRI's `SIPRI-Milex-data-1949-2025_v1.2.xlsx` (linked from sipri.org/databases/milex) and fills countries or years the World Bank lacks. SIPRI marks some values as estimates or unavailable; carry an `est` flag and never fill "xxx" or ". ." cells.
- Two series per country, `s.mil` and `s.milGdp`, each with `src` (`"SIPRI via World Bank"` or `"SIPRI"`). This is no LLM scraping (Uriel's preference).
- *My call: merge-only, no full economy rebuild.* The raw inputs `econ_build.py` needs aren't in the repo, and a rebuild would refresh every IMF/WB/FX figure, which is the monthly economy refresh Uriel hasn't approved. So `econ_fetch.py` is not rerun. Instead a new `pipelines/economy/mil_merge.py` fetches the two World Bank series and the SIPRI xlsx and adds `s.mil` and `s.milGdp` (aligned to the file's existing `years` window) to the published `site/data/economy.json`, leaving every other field untouched. A copy goes to the artifact's `tools/` folder next to the other economy scripts, so a future monthly economy refresh can call it.

### 6.4 Combined figures

The dashboard sums **current full members** for the latest actual year (`economy.json` `rankYear`, now 2025): nominal GDP (IMF), population, military spending (SIPRI). Each also gets a share of the world total, which is the sum over all countries in `economy.json`. Members without data are listed under the tile ("excludes: …"). If no member has data, the tile says "No information". Territories are not added to totals.

## 7. Pipeline

`pipelines/alliances/`:
- `ALLIANCES.md`: helper rules. These cover the JSON shape above, the exact country-name list, formal tiers only, no applicants or partnership programmes, a source URL per row (prefer the group's official site, treaty depositary or government pages, then Wikipedia only with a primary source cited behind it), exits and suspensions with dates, and "leave a gap with a note rather than guess" (e.g. Venezuela's contested 2019 Rio Treaty re-accession is noted, not counted).
- At most two Haiku helpers run at a time (Uriel's limit). If a job comes back incomplete or fails `validate.py`, a follow-up helper redoes only the missing groups or rows. Jobs: **A** = Western + Eurasian (9 groups), **B** = Regional (4 groups, including AU members, suspensions and current PSC seats). Outputs go to `helper_out/A.json` and `helper_out/B.json`.
- `build.py`: merges, adds colours, set and ids, builds `territories`, and writes `site/data/alliances.json`.
- `validate.py`: checks that every `n` exists in `countries.json`, statuses are in the enum, every row has `src`, dates parse and `from < to`, a country's periods in one group don't overlap with the same status, and hub groups include their hub. It prints member counts per group to compare against official current totals (e.g. NATO 32).
- The Opus orchestrator spot-checks each group against its first source before building.

## 8. UI

### 8.1 Mode switch
- `<select id="mode">` gets `<option value="ally">Alliances</option>`.
- `setMode('ally')` hides the day picker and indicator select, loads `alliances.json` and `economy.json` (lazy, like `loadEco`), sets `S.ctab='alliances'`, clears story markers, story arcs and the ticker like Economy mode, and repaints.
- Every `S.mode==='econ'` check that means "not news" (in `drawLayers`, `renderList`, `_renderFilters` and so on) must also treat `ally` as not-news.

### 8.2 Left panel (`#brief`)
- Header: `ALLIANCES · N SHOWN` with a CLEAR button.
- Three set headings, each with its groups. A row has a toggle (square in the group colour, filled when shown), the name, `+k` for the dim-tier count, and the member count as of the slider year. The toggle shows or hides the group. The name opens its dashboard and also shows the group.
- Footer key: member swatch, stripe swatch (first two shown colours), dashed partner swatch.

### 8.3 Map legend (`#legend`): global timeline
- Contents: play/pause, the year in large mono type, a range slider from the earliest founding year (1946) to the current year, and per-shown-group counts ("■ NATO 32 · ■ CSTO 5 · ■ SCO 10").
- Play steps one year every ~150 ms from 1946 (or from the current position) to today.
- The slider resets to the current year on page load and is not persisted.
- On phones the legend keeps the slider, year and play controls, and the counts wrap or hide. The builder fits this to the existing phone legend layout.

### 8.4 Globe painting (`paintPolys`, new `ally` branch)
- For each country, collect `full` (member) and `dim` (other tiers) among shown groups at `S.allyYear`, using the territory fallback.
- 1 full: fill `rgba(colour,.5)`, outline `rgba(colour,.95)` at 1.5·k.
- 2+ full: fill with a cached diagonal-stripe `CanvasPattern` (bands `rgba(colour,.62)`, 45°, **medium = 10 colour-layer px per band**, which is ~100 km on the ground and the same ground size in DET, so the pattern is built per scale k), outline `rgba(255,255,255,.7)`.
- Each dim tier: dashed outline `[7,6]·k` in its colour at .85 alpha, 2.2·k wide, offset per group. Plus a faint `.07` fill when there's no full membership.
- Selected country: the existing white outline / flicker.
- Pattern cache key: colour list + k.
- **Hub groups:** static `world.arcsData` from the hub's centroid (`properties.c`) to each active partner (full alpha .9, dim tiers .35), with no dash animation. These are replaced on toggle or year change and cleared outside `ally` mode.

### 8.5 Timeline repaint and performance
- A year change repaints **only countries whose status set changed** since the last painted year, through `drawPolysRegion(bbPx(bb))` patches. Countries with `f.wrap` or more than ~25 changes in one step fall back to one `drawPolys()`.
- Slider input is coalesced to one paint per frame (the existing microtask queue plus a rAF gate for `input` events).
- Verify with the Playwright frame-timing scripts in `tests/`: entering the mode, toggling groups, and a full play from 1946 to 2026 must hold ≥ 60 fps median with no long tasks over ~50 ms on desktop. Run the same check with the phone viewport preset.

### 8.6 Group dashboard (`#side`)
Opens from a group name. Header label `GROUP`. Sections in order:
1. **Header:** set label in the group colour (plus `· BILATERAL TREATIES` for hub groups), name, full name, then FOUNDED · HQ · MEMBERS (as of the slider year), then the purpose with its source link.
2. **Combined · current members · 2025:** GDP (nominal), population, military spending, % of world military spending. Each tile gets a world share and source line.
3. **What the statuses mean:** one row per status the group uses (swatch, status name, group-specific or default meaning, current count).
4. **Membership over time:** a canvas step chart of member count by year, with a dashed marker at the global slider year (it follows the global slider, with no slider of its own). Then joins by year (with leaves and status changes) as a list, with years after the slider dimmed.
5. **AU only, Peace and Security Council:** the current 15 seats with terms.
6. **Hub groups, treaties:** treaty name, signing date, partner, source.
7. **Sources:** links, plus the territory caveat line.

### 8.7 Country panel: new Alliances tab
- Tabs become News · Economy · Politics · **Alliances**. In Alliances mode a tapped country opens on this tab.
- **Memberships as of the slider year:** a row per group with swatch, name, full name, status, "since YYYY", and for non-member statuses a faint line with that status's meaning. Group names open the dashboard.
- **Former memberships:** dimmed, e.g. "Member 1992–1999".
- **Territories:** "Territory of X: shown through X's memberships" plus the caveat.
- **None:** "Not a member of any group ATLAS tracks." This is a fact, not missing data. Use "No information" only if `alliances.json` failed to load.

## 9. Approaches considered

| Approach | Trade-off | Verdict |
|---|---|---|
| **Paint into the existing colour layer (+ DET) with canvas stripe patterns** | Zero per-frame cost and reuses the patch/queue system; the year scrub needs patch repaints | **Chosen**: the only one consistent with the house performance rules |
| globe.gl polygons per group | One mesh and outline per ring, so hundreds of draw calls | Ruled out by CLAUDE.md |
| Stripes in the tile shader from a per-country group-index texture | Crisp at any zoom, but adds new shader code and a second lookup texture for no visible gain | Rejected |

## 10. Decisions log

| Decision | By |
|---|---|
| Spec group list as-is; at most 2 Haiku helpers at a time (follow-ups allowed for gaps) | Uriel |
| History from the current treaty/charter's legal start; predecessors noted, not counted | Uriel |
| Military series merged into the published economy.json (no full economy rebuild) | Claude |
| Military spending from SIPRI via World Bank API, SIPRI xlsx for gaps; no LLM scraping unless both fail | Uriel |
| Formal partner tiers only | Uriel |
| NATO + CSTO + SCO shown by default | Uriel |
| New country-panel Alliances tab | Uriel |
| Hub groups draw arcs | Uriel |
| AU: all members, suspended as dim tier, PSC listed | Uriel |
| Palette A distinct hues; medium stripes; territories follow parent | Uriel |
| Global timeline slider only (no per-dashboard slider) | Uriel |
| Brief explanation of each status in the UI | Uriel |
| Turkey is an SCO dialogue partner, so it gets a NATO fill + dashed SCO outline, not stripes (the planning doc's example assumed SCO membership) | Follows from formal tiers |
| Territory caveat line; totals exclude territories; dashboard chart follows the global slider; slider not persisted; patch repaints on scrub; status default wording | Claude (builder's call, open to change) |

## 11. Delivery

1. Data: helper instructions → 2 helpers → build and validate → review.
2. Military series in the economy pipeline.
3. index.html: mode, panel, legend, painting, dashboard, country tab.
4. Tests: screenshots plus frame timing (desktop and phone).
5. Update CLAUDE.md (layout, app structure, scheduled-task gap). Mark Phase 3 security half in the planning doc only if Uriel asks.
6. Publish (patch: `index.html`, `data/alliances.json`, `data/economy.json`), then ask to commit.
7. GitHub issues for follow-ups: monthly refresh wiring, Economic orgs mode, any data gaps the helpers leave.

## 12. Left to the builder

Exact phone legend layout. Hover tooltip content on the globe in Alliances mode (if the existing hover tag is reused, add the statuses). Arc altitude and stroke. Chart axis details. Exact copy of the status-meaning defaults (keep them short and neutral).
