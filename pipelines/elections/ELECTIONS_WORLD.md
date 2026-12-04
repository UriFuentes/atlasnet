# Task: certified national election results (by region where available)

Work folder: W = <work dir> (has jobs/, out/, tmp/, validate.py, regions_index.json)
Shell: Git Bash on Windows. Use `python` (not python3). Run python with `PYTHONUTF8=1` so UTF-8 files work.
Input: W/jobs/<JOB>.json — a list of countries. Each has iso3, country, national_only, and its regions (id, name, other names).
Output: one file per country: W/out/<ISO3>.json (valid UTF-8 JSON, written with python or the Write tool).
Scratch files: put downloads in W/tmp/<ISO3>/ (create it). Never write anywhere else.
Check each output with:  PYTHONUTF8=1 python W/validate.py W/out/<ISO3>.json
Fix every ERROR before you finish. Read the WARNINGS and fix what you can.

Today is 3 December 2026. For each country collect up to TWO elections:

1. "legislative": the most recent NATIONAL lower-house / unicameral parliament election held by direct popular vote whose results are CERTIFIED or officially final.
   If the newest one is not yet certified (or was annulled), use the previous one and say why in "notes".
   Which vote: the party-list / proportional vote where there is one (mixed systems: the list vote).
   For single-member or block-vote systems, sum the votes each party got across constituencies (in each region, and nationally).
2. "presidential": the most recent CERTIFIED DIRECT election of the head of state (for territories: a directly elected governor/head of government, if any), FINAL round only (the runoff if there was one).

Use null for an election that does not exist or has no usable results, and give the reason:
 "legislative_reason": "..." / "presidential_reason": "..."  (e.g. "President elected by parliament", "no direct election",
 "non-partisan legislature: all candidates run as independents", "elections cancelled since 2021 coup").
Non-partisan legislatures (Pacific islands, Gulf states, Channel Islands etc.): legislative = null with that reason.
Presidential elections WITHOUT parties still count: use the candidate's name as "party" and surname as "short".
Single-party / no-choice votes (only one list or candidate allowed, e.g. a single approved list): still record it if official figures exist, and say so in notes.

Output shape:
{
 "iso3": "PAK", "country": "Pakistan",
 "legislative": {
   "name": "2024 Pakistani general election", "date": "YYYY-MM-DD", "body": "National Assembly",
   "vote": "first-past-the-post constituency votes, summed", "certified": "YYYY-MM-DD, Election Commission of Pakistan",
   "national": [{"party": "Pakistan Muslim League (N)", "short": "PML(N)", "pct": 24.0, "votes": 13900000}],
   "regions": {"<region id from the job file>": {"total": 1234567, "results": [{"short": "PML(N)", "pct": 31.2, "votes": 385000}]}},
   "sources": ["https://..."], "notes": ""
 },
 "presidential": {
   "name": "...", "date": "...", "round": "second round", "certified": "...",
   "national": [{"party": "...", "short": "...", "candidate": "Full Name", "pct": 50.9, "votes": 60345999}],
   "regions": {...}, "sources": [...], "notes": ""
 },
 "presidential_reason": ""
}

Rules:
- "national_only": true in the job → "regions": {} for every election (only national figures). Otherwise fill every region id
  of the job that you can. If the official results use other units (districts, constituencies, communes, newer provinces),
  ADD them up into the job's regions and say so in notes. If results exist only by units that cannot be added into the
  job's regions, or there is no regional breakdown at all, use "regions": {} and explain in notes — national results are still wanted.
- "short" links regional results to "national": every short used in a region must exist in "national". Shorts must be unique.
- Include every party/candidate with at least 1% nationally; put the rest in one entry {"party": "Others", "short": "Others"}.
  Within a region you may also group small parties into "Others". Percentages are of valid votes; each region's should add to ~100.
- "votes" optional if only percentages are published, but give them when you can. "total" = valid votes in the region (optional).
- Sources: Wikipedia works from the shell (WebFetch often fails on Wikipedia):
    curl -sL "https://en.wikipedia.org/w/index.php?title=<Article_title>&action=raw" -o W/tmp/<ISO3>/x.txt
  Look for results tables and "Results by province/region/district/constituency". Official election commission sites are best
  when reachable. Other-language Wikipedias (fr., es., pt., ru., ar., de. …) use the same URL pattern on their host and often
  have the regional tables (French-speaking Africa: fr.wikipedia; Latin America: es.wikipedia; post-Soviet: ru.wikipedia).
- Parse tables with python; do not retype numbers by hand where you can avoid it. NEVER invent or estimate numbers.
  If a region's figures cannot be found, leave that region out and list it in notes.
- Every election object needs at least one source URL that actually contains its figures.
- Do NOT create reminders, scheduled tasks or send_later messages. Do not edit any file outside W/out and W/tmp.
Reply at the end with one line per country: elections used, regions filled / total, anything missing or doubtful.
