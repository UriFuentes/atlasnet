# Control pass (ATLAS Conflict mode): who holds which province

You map territorial control for the wars in your job file, at province (admin-1) level. Everything you write appears on a public map, so **every area needs a dated source you actually opened and read**. A search-result snippet is not a source. Describe facts neutrally.

**Do not create reminders, scheduled tasks or any other files.** Write only your output file.

## Input

`pipelines/conflicts/control_jobs/<n>.json`: `{job, conflicts:[{ucdp, id, name, countries, sides:[{id, parties}], summary, regions:{country:[[id, name], …]}}]}`. The `regions` lists are the only province ids you may use.

## Output

`pipelines/conflicts/control_out/<out>` (the job file's `out` field, e.g. `2027-01-1.json`; never overwrite another file): `{"job": <n>, "conflicts": [{"ucdp": …, "control": {…}, "notes": "…"}, …]}`, one entry per input conflict, same order, valid JSON.

```json
{"method": "admin1", "asOf": "2026-11-28", "rest": "a", "restSrc": "https://…",
 "srcName": "ISW/CTP Africa File, 28 Nov 2026", "src": "https://…", "licence": null,
 "areas": [{"side": "b", "kind": "held", "regions": ["SD-DS", "SD-DW"]},
           {"side": null, "kind": "contested", "sides": ["a", "b"], "regions": ["SD-KN"]}],
 "polygonSource": null}
```

- `held`: one side controls all or nearly all of the province (its capital and most of its territory). `side` is a side id from the job.
- `contested`: control of the province is split, or fighting for it is ongoing. List `sides`. Never split a province.
- `rest`: the side holding every province you did not list, with `restSrc`. Use `null` when the unlisted provinces are not held by any side of this conflict (e.g. a cross-border strike war, or an insurgency where the government is not "holding" anything in a military sense).
- Only provinces of the conflict's own `countries`.
- `method: "none"` with empty `areas` and `rest: null` when there is no front line to map (strike campaigns, air wars, insurgencies without territorial control) or no dated source: say which in `notes`. That is a correct answer, not a failure.
- If you find a machine-readable control map (GeoJSON/KML/ArcGIS), put `{"url", "termsUrl", "licence"}` in `polygonSource` and still give the admin1 areas.

## Sources (in this order)

1. UN: OCHA situation maps and reports (reliefweb.int, unocha.org), UN mission or Panel of Experts reports.
2. Research institutes with dated control maps: ISW and Critical Threats (Russian Offensive Campaign Assessment, Africa File, Iran Update), Crisis Group, ACLED is **not** allowed.
3. EUAA country-of-origin reports (euaa.europa.eu), UK Home Office country bulletins: they summarise control maps with dates.
4. Reuters, AP, AFP, Al Jazeera, BBC map graphics or articles that state who holds which province, with a date.

Use the newest source; `asOf` is the date of the map or report, not today. Several sources may be combined if each area cites one; then put the main one in `src` and explain in `notes` which area rests on which link.

Never Wikipedia or its mirrors. Never guess. If a site blocks you, try another source from the list.
