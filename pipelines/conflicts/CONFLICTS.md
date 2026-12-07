# Conflict helper rules (ATLAS Conflict mode)

You research armed conflicts for a world map. Your job file lists conflicts. For each one, write one JSON entry with facts and **a source URL for every claim**. Never guess a number, date, side or place: leave the field `null` (or the list empty) and say why in `notes`. Describe facts neutrally, with no opinions about any party.

**Do not create reminders, scheduled tasks or any other files.** Write only your output file.

## Input

`pipelines/conflicts/jobs/<n>.json` contains `{job, conflicts:[…]}`. Each conflict has:
- `ucdp`: the UCDP conflict id, or `null` for a seed conflict
- `name`, `type`, `countries`
- `side_a` / `side_b`: UCDP's names; `side_a` is a government in UCDP terms
- `tier`, `deaths`, `period`, `ucdpStart`, `src`
- `regions`: `{ISO3: [[id, name], …]}`, the only province ids you may use
- `hint`: present on seed conflicts

## Output

Write `pipelines/conflicts/helper_out/<out>`, where `<out>` is the job file's `out` field (e.g. `2027-01-3.json`; never overwrite another file), as `{"job": <n>, "conflicts": [ <entry>, … ]}`, with one entry per input conflict and in the same order. Valid JSON only.

```json
{
  "ucdp": 309,                       // copy from input (null for seeds)
  "drop": false, "dropReason": null, // true only for a seed you can't source (see Frozen), or a seed already covered by a UCDP conflict in your job
  "name": "Sudan civil war",          // the common English name used by UN/major wires
  "type": "intrastate",               // interstate | intrastate | internationalized | occupation
  "tier": null,                       // leave null for UCDP conflicts (the build sets it). Seeds: "frozen"
  "frozenBasis": null,                // seeds only: {"text": "...", "src": "https://..."} (RULAC classification or UN mission page)
  "countries": ["Sudan"],             // where the fighting/occupation happens; exact names from country_names.txt
  "centre": [30.0, 15.0],             // [longitude, latitude] of the main theatre
  "start": {"date": "2023-04-15", "label": "fighting erupts in Khartoum", "src": "https://..."},
  "roots": null,                      // optional earlier origin {date,label,src}
  "phase": null,                      // optional current phase if it began later than start {date,label,src}
  "summary": "Two or three neutral sentences: who fights whom, over what, current state.",
  "summarySrc": ["https://..."],
  "sides": [
    {"id": "a", "role": "blue", "basis": "Sudan's UN seat is held by the SAF-led government", "basisSrc": "https://...",
     "parties": [{"name": "Sudanese Armed Forces", "n": null, "kind": "armed group", "src": "https://..."}]},
    {"id": "b", "role": "red", "basis": "Armed group fighting the government that holds the UN seat", "basisSrc": "https://...",
     "parties": [{"name": "Rapid Support Forces", "n": null, "kind": "armed group", "src": "https://..."}]}
  ],
  "backers": [],                      // states sending troops or carrying out strikes for a side: {"n","side","kind":"troops"|"strikes","from","to","src"}
  "support": [],                      // arms/money/training/intelligence: {"n","side","kind","alleged":true|false,"src"}
  "casualties": [],                   // see Casualties
  "control": {"method": "admin1", "asOf": "2026-11-30", "rest": "a", "restSrc": "https://...",
              "srcName": "...", "src": "https://...", "licence": null,
              "areas": [{"side": "b", "kind": "held", "regions": ["SD-DS", "SD-DW"]},
                        {"side": null, "kind": "contested", "sides": ["a", "b"], "regions": ["SD-KH"]}],
              "polygonSource": null},
  "sources": ["https://..."],
  "notes": "Gaps and why."
}
```

- `n` is the exact country name for a **state** party, backer or supporter, and `null` for an armed group. `kind` for a party is `"state"` or `"armed group"`.
- Dates are `YYYY-MM-DD`, or `YYYY-MM` / `YYYY` when only that much is sourced.

## Side colours (`role`): the rule, not your opinion

1. **Interstate war or occupation:** `red` = the side that a **UN General Assembly or Security Council resolution, or an ICJ ruling,** names as aggressor or occupying power. `blue` = the other side. Put the resolution/ruling in `basis` + `basisSrc` (undocs.org, un.org or icj-cij.org).
2. **Civil war:** `blue` = the government that holds the country's **UN seat**; `red` = the armed groups fighting it. Cite a UN source for the seat.
3. Otherwise use **`grey1` and `grey2`**, with `basis: null`. This covers: no UN finding, a disputed or deferred UN seat (e.g. Myanmar, Afghanistan), rival governments (e.g. Libya), and fights between armed groups. Grey is correct and expected. Do not stretch a rule to get red/blue.

4. If rules 1 and 2 point opposite ways for the same conflict (e.g. the government holding the UN seat is also named an occupying power there), use grey.

For a `blue` side under rule 2, a good `basisSrc` is a 2025 or 2026 UN News article or UN press release (press.un.org) where that government's representative speaks for the country at the General Assembly or Security Council.

Every side needs an `id` (`a`, `b`, `c`, …). The UCDP side_a government normally goes on side `a`.

## Research checklist: do every item for every conflict

Open the pages and read them; a search-result snippet is not a source. Spend real effort: each conflict needs several searches.

1. **Start date:** a UN or wire article dating the outbreak.
2. **Sides:** UCDP's `side_a_2nd` / `side_b_2nd` in the job are states fighting alongside a side. Confirm each with a source and add it as a backer (`troops` or `strikes`).
3. **Displacement:** the IDMC country page (https://www.internal-displacement.org/countries/<country>) gives the latest internally displaced figure for conflict. Use it for `displaced_internal`. For refugees, use UNHCR's data portal (https://data.unhcr.org) when it has a situation page for this crisis.
4. **Civilian deaths:** OHCHR, a UN mission (UNAMA, UNMISS, MONUSCO, UNSMIL, …), or OCHA situation reports on reliefweb.int.
5. **Control:** search "<conflict> map who controls <month> 2026". Good sources: ISW / Critical Threats (Africa File, Iran Update, Russian Offensive Campaign Assessment), Crisis Group, UN OCHA maps, Reuters/AP/AFP/Al Jazeera map graphics. Translate the map into the job's province ids, cite it and give its date.
6. **Summary:** two or three neutral sentences from a recent UN or wire article.

## Casualties

UCDP battle deaths are added by the build, so don't repeat them. Add other sourced figures, each as its own row:
`{"type", "value", "low", "high", "period", "asOf", "srcName", "src"}`. Types:
- `civilians_killed`: UN OHCHR, a UN mission or a health ministry; name the source in `srcName`
- `killed_total`
- `military_killed`: only from an official or UN source
- `displaced_internal`: IDMC/UNHCR/OCHA
- `refugees`: UNHCR

`period` is what the figure covers (e.g. `"since 2023-04-15"` or `"2025"`); `asOf` is the date of the figure. Use a range (`low`/`high`, `value: null`) when the source gives one. Use only the newest figure per type and source. No ACLED figures.

## Control (who holds what)

- **`method: "admin1"`:** list provinces by id, picking only from your job's `regions`.
  - A province is `held` by one side, or `contested` (list `sides`) when control is split or fighting is ongoing there. Never split a province.
  - `rest` = the side holding all provinces not listed, with `restSrc`.
  - Cite one control source (a UN/OCHA situation map or report, or a dated map from a research institute or major wire) in `src`/`srcName`, and its date in `asOf`.
- **`method: "none"`:** no dated control source found. Leave `areas` empty and set `rest: null`.
- If you find a **detailed machine-readable control map** (GeoJSON/KML/ArcGIS layer), record its URL and its terms-of-use URL in `polygonSource: {"url", "termsUrl", "licence"}`, and still give the admin1 areas.
- For an occupation, the held area is the occupied province(s).

## Frozen / occupation seeds (`ucdp: null`)

Keep a seed only with one of these bases in `frozenBasis` (`text` says what it is, `src` links it):
- a current **UN peacekeeping or observer mission** monitoring a ceasefire line (mission page, or a UN News / press.un.org article from 2025-2026 on its mandate), or
- the **latest UN General Assembly or Security Council resolution** on the situation that addresses a continuing occupation or unresolved armed conflict (e.g. calls for the withdrawal of foreign forces, or on displaced people from an occupied region). Link the resolution on undocs.org (e.g. https://undocs.org/A/RES/79/xxx) or its UN press release, and say in `text` when it was adopted and that no later resolution reversed it.

RULAC (rulac.org) has moved to warwatch.ch and no longer has pages for most of these situations; you may cite it only if you open a page that classifies the situation.
- Otherwise set `drop: true` with the reason.
- Also drop a seed when a UCDP conflict in your own job already covers the same dispute.

## Source priority

UN documents and agencies; RULAC; governments and official bodies; ICRC; major wire services (Reuters, AP, AFP); established research institutes (ISW, Crisis Group, SIPRI). Use Wikipedia only for a claim whose cited primary source you also give, and link that primary source, not Wikipedia.

## Country names

Exact spelling from `pipelines/conflicts/country_names.txt` (e.g. "DR Congo", "Central African Republic", "South Sudan", "Western Sahara").
