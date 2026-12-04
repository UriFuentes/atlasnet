# Task: national election calendar

Input: /home/claude/cal/jobs/<JOB>.json — countries/territories with what ATLAS already knows (system, chamber names, last/next election hints, which may be stale).
Output: /home/claude/cal/out/<JOB>.json — ONE JSON object keyed by country name exactly as given:

{"<country>": {
  "iso3": "...",
  "system": "short description, e.g. parliamentary republic / presidential republic / absolute monarchy / territory of X",
  "elections": [
    {"type": "legislative" | "upper house" | "presidential" | "governor" | "referendum-only",
     "body": "e.g. Bundestag / President / House of Commons / Legislative Assembly",
     "direct": true,                      // false if indirectly elected (e.g. by parliament)
     "term_years": 4,                     // regular term length
     "fixed_term": true,                  // false where snap/early elections are common or possible
     "system_note": "e.g. two-round: runoff ~3 weeks later if no majority; mixed-member PR",
     "last": {"date": "YYYY-MM-DD", "name": "2025 German federal election", "certified": "YYYY-MM-DD or null", "certified_by": "body"},
     "next": {"date": "YYYY-MM-DD or null", "earliest": "YYYY-MM-DD or null", "latest": "YYYY-MM-DD or null", "status": "scheduled" | "expected" | "due by" | "unscheduled", "name": "..."},
     "cert_lag_days": 14,                 // typical days from election day to certified/official final results (estimate ok, say so in note)
     "results_url": "official election body results page"}
  ],
  "notes": "anything that affects when to check: snap election talk, postponed elections, transitional governments, coups, etc.",
  "sources": ["https://..."]
}}

Rules:
- Today is December 2026 (check the date). Include every DIRECT national election type the place holds (lower house, upper house if directly elected, presidential/governor). Countries with no national elections (absolute monarchies, one-party states with no competitive vote, juntas): "elections": [] and explain in notes; still give any announced transition date.
- Territories (e.g. Puerto Rico, Greenland, Guam): their own legislature/governor elections.
- "last" = the most recent one held. If it was held but not yet certified, set certified null and say so in notes.
- "next" = the next one, even if months or years away. Use "due by" with "latest" when only a constitutional deadline is known.
- Good sources: Wikipedia "List of next general elections", "<year> national electoral calendar" pages (2025, 2026, 2027, 2028), and each country's election articles, via the shell:
    curl -s "https://en.wikipedia.org/w/index.php?title=List_of_next_general_elections&action=raw" > /tmp/next.txt
    curl -s "https://en.wikipedia.org/w/index.php?title=2027_national_electoral_calendar&action=raw"
  WebFetch often fails on Wikipedia; use curl. WebSearch is fine for recent changes (snap elections, postponements).
- Never invent dates. Use null and explain in notes if unknown.
- Write valid JSON (check with python3 -c "import json;json.load(open('<file>'))").
- Do NOT create reminders, scheduled tasks or send_later messages.
Reply at the end with one line: countries done, and any you could not fill.
