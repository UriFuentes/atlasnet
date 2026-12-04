# ATLAS party colours — helper instructions

Goal: find each party's **official Wikipedia party colour** (hex) for a list of parties. Use WebFetch only (the shell has no web access).

## Source
Wikipedia keeps party colours in lettered data pages, rendered as a table "Political party name | color | abbrev | shortname | …":
`https://en.wikipedia.org/wiki/Module:Political_party/<LETTER>` (A–Z, plus `/1` for names starting with digits or accented characters).
A party is filed under the first letter of its **Wikipedia article title** (e.g. "Labour Party (UK)" → /L, "People's Party (Spain)" → /P, "Spanish Socialist Workers' Party" → /S). The pages are long: use WebFetch's `offset` to read further when the result says it covers only part of the page, and ask WebFetch to return only the rows matching your parties.
If a party isn't in the module, you may open the party's own article with `?action=raw` (e.g. `https://en.wikipedia.org/wiki/Vox_(political_party)?action=raw`) and look for a hex colour in the infobox (`colours =`/`colors =` field or `{{color box|#xxxxxx}}`). If you still can't find one, leave it out — **never guess a colour**.

## Input
`/home/claude/pol/color_jobs/<JOB>.json` — a list of `{"country": "...", "name": "...", "short": "..."}`.

## Output
Write `/home/claude/pol/color_out/<JOB>.json` — an object mapping `"<country>|<name>"` (exactly as given) to `"#RRGGBB"`. Save after every ~20 parties found. Skip independents, vacant, appointed and similar non-party entries. Validate it parses at the end.

Final reply: "<JOB> done: found X of Y".
