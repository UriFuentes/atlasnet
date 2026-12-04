# ATLAS politics data — helper instructions

You are filling in current political data (as of December 2026) for a list of countries/territories, for a world-news globe app. Today is 2026-12-03. Use WebFetch / WebSearch only (the shell cannot reach the web). Main source: English Wikipedia (current articles), cross-checked with official parliament/government sites when Wikipedia looks stale. Never invent data: if you can't find something, use null and say why in "notes".

## Output
Write ONE JSON file: `/home/claude/pol/parts/<GROUP>.json` — a JSON array, one object per country, in the order given. **Save the file after every 3–4 countries** (rewrite the whole array each time) so work is never lost. At the end, validate it parses: `python3 -c "import json;d=json.load(open('<path>'));print(len(d))"`.

## Object schema (exact keys)
```json
{
  "country": "<exactly the name you were given>",
  "system": "<form of government, short, from the country infobox, e.g. 'Federal parliamentary republic'>",
  "leaders": null,
  "ruling": "<ruling party or coalition, short, e.g. 'PP–Vox coalition' or 'Military junta'; null if not applicable>",
  "chambers": [
    {
      "name": "<chamber name in English, e.g. 'Congress of Deputies'>",
      "type": "lower | upper | unicameral",
      "total": <total seats, int>,
      "majority": <seats needed for majority, int (floor(total/2)+1)>,
      "asOf": "<YYYY-MM-DD or YYYY-MM: date the composition reflects, e.g. last election date if infobox is post-election>",
      "parties": [
        {"name": "<full party/group name>", "short": "<abbreviation or short name>", "seats": <int>, "position": "<far-left|left|centre-left|centre|centre-right|right|far-right|big-tent|null>"}
      ],
      "source": "<URL you read the composition from>"
    }
  ],
  "cabinet": [
    {"role": "Foreign affairs", "name": "<name or null>"},
    {"role": "Defence", "name": "<name or null>"},
    {"role": "Finance", "name": "<name or null>"},
    {"role": "Interior", "name": "<name or null>"}
  ],
  "elections": {
    "last": {"date": "<YYYY-MM-DD>", "what": "<e.g. 'General election' / 'Presidential election'>"},
    "next": {"date": "<YYYY-MM-DD, or YYYY-MM, or YYYY if only the year is known>", "what": "<...>"}
  },
  "notes": "<anything a reader should know: pending new parliament, suspended legislature, data gaps>",
  "sources": ["<every URL you used>"]
}
```

## Rules
- **Chambers:** include every national chamber (lower + upper, or unicameral). For territories marked [territory], use the territory's own legislature (e.g. Puerto Rico's House + Senate, Hong Kong's LegCo, Greenland's Inatsisartut). If there is no legislature (e.g. Vatican, suspended by a junta), use `"chambers": []` and explain in notes.
- **Parties:** list real parties/parliamentary groups with seat counts. **Do NOT include bloc headings** such as "Government", "Opposition", "Supported by", "Confidence and supply". Include "Independents" and "Vacant" as entries when the infobox shows them. **Seats must sum to `total`** — if they don't, re-check; if still off, add/adjust a "Vacant" or "Other" entry and explain in notes.
- Non-partisan or appointed chambers (e.g. Saudi Consultative Assembly, UK House of Lords groups like Crossbench/Bishops): use the groups shown, or one entry like {"name":"Appointed (non-partisan)","short":"Appointed","seats":<total>,"position":null}.
- **position:** the party's general left–right placement. Use the "Political position" in the party's Wikipedia infobox if you happen to see it, otherwise your own well-established knowledge **only when confident**; otherwise null. Use "big-tent" for catch-all parties, null for independents/vacant/appointed.
- **Recent elections:** if a general election happened but the new chamber hasn't sat yet (e.g. Spain, 29 Nov 2026), use the **new election result** from the election's Wikipedia article as the composition, set asOf to the election date, and say so in notes.
- **Cabinet:** current holders of the four posts (names only). Good sources: "Government of X", "Cabinet of X", or Wikipedia's "List of current foreign ministers" etc. Use null for posts that don't exist.
- **Elections:** most recent national legislative or presidential election (whichever is more recent) and the next scheduled one. The legislature infobox usually has "Last election" / "Next election".
- **leaders:** leave `null` for sovereign states (we already have them). **For entries marked [territory] only**, fill `"leaders": {"headOfState": {"title": "...", "name": "..."}, "headOfGovernment": {"title": "...", "name": "..."}}` (e.g. Puerto Rico: Governor; Greenland: Premier; Hong Kong: Chief Executive).
- Efficiency: usually 2–4 page reads per country (country article for system/legislature names → each chamber article → cabinet if not already found). Prompt WebFetch to return only the fields you need. Keep going until every country in your list is done.
- Final reply: just "<GROUP> done: N countries, file path, and a one-line list of any countries with gaps".
