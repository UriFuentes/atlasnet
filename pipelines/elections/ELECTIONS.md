# Task: certified election results by region

Input: /home/claude/elec/jobs/<JOB>.json — a list of countries, each with its regions (id, name, other names).
Output: one file per country: /home/claude/elec/out/<ISO3>.json (valid JSON, written with the Write tool or python).
Check each output with:  python3 /home/claude/elec/validate.py /home/claude/elec/out/<ISO3>.json
Fix every error it reports before you finish.

For each country, collect TWO elections (today is in December 2026; check the date):
1. "legislative": the most recent NATIONAL lower-house / unicameral parliament election whose results are CERTIFIED or officially final.
   If the most recent one is not yet certified, use the previous one and say why in "notes".
   Which vote to use: proportional/party-list vote where there is one (Germany second vote, Japan PR vote, Spain/Netherlands/Portugal/Poland/Sweden list vote, South Africa national ballot, Russia party list, Italy proportional, Taiwan party-list vote, Korea proportional vote, Philippines party-list is NOT needed — use House district votes if available, else null).
   For single-member systems (US House, UK, Canada, France first round, India, Australia House first preferences, Nigeria House, Kenya National Assembly), sum the votes each party got in the constituencies of each region.
2. "presidential": the most recent CERTIFIED direct election of the head of state (or Puerto Rico's governor), FINAL round only (the runoff if there was one). Use null if the country has no direct presidential election (parliamentary systems, Japan, UK, Canada, Australia, Germany, Italy, Spain, Netherlands, Sweden, South Africa, India), with "presidential_reason".

Output shape:
{
 "iso3": "DEU", "country": "Germany",
 "legislative": {
   "name": "2025 German federal election", "date": "YYYY-MM-DD", "body": "Bundestag",
   "vote": "party-list (second) vote", "certified": "YYYY-MM-DD, Federal Returning Officer",
   "national": [{"party": "Christian Democratic Union/Christian Social Union", "short": "CDU/CSU", "pct": 28.5, "votes": 14156460}],
   "regions": {"<region id from the job file>": {"total": 1234567, "results": [{"short": "CDU/CSU", "pct": 31.2, "votes": 385000}]}},
   "sources": ["https://..."], "notes": ""
 },
 "presidential": {
   "name": "...", "date": "...", "round": "second round", "certified": "...",
   "national": [{"party": "Workers' Party", "short": "PT", "candidate": "Luiz Inácio Lula da Silva", "pct": 50.9, "votes": 60345999}],
   "regions": {"<region id>": {"total": ..., "results": [{"short": "PT", "pct": 48.4, "votes": ...}]}},
   "sources": [...], "notes": ""
 },
 "presidential_reason": ""
}

Rules:
- Every region id in the job file must appear in "regions" (unless no regional data exists at all — then explain in notes). Map results to regions by name; the job file lists other names. If the official results use different units (e.g. districts, counties, constituencies, newer provinces), ADD them up into the job's regions and say so in notes. Indonesia: fold the new Papua provinces into Papua / Papua Barat as listed. UK: England regions + Scotland, Wales, Northern Ireland. Italy/Philippines: regions. France: départements (overseas départements included; overseas collectivities/abroad votes are left out).
- "short" is the key that links regional results to "national": every short used in a region must exist in "national".
- Include every party/candidate with at least 1% nationally; put the rest in one entry {"party": "Others", "short": "Others"}. Within a region you may also group sub-1% parties into "Others". Percentages are of valid votes; each region's percentages should add to about 100.
- "votes" are optional if only percentages are published, but give them when you can. "total" = valid votes in the region (optional).
- Sources: Wikipedia election articles work well from the shell (WebFetch often fails on Wikipedia):
    curl -s "https://en.wikipedia.org/w/index.php?title=<Article_title>&action=raw" > /tmp/x.txt
  Look for "Results by state/province/region/department" tables. Official election commission sites are best when reachable. Also fine: other-language Wikipedia (es., pt., fr., de., ja., ko., zh., tr., ru., id. …) via the same URL pattern on that language's host.
- Parse tables with python, do not retype numbers by hand where you can avoid it. Never invent numbers. If a region's figures cannot be found, leave that region out and list it in notes.
- Do NOT create reminders, scheduled tasks or send_later messages. Only read sources and write your output files.
Reply at the end with one line per country: elections used, regions filled / total, anything missing.
