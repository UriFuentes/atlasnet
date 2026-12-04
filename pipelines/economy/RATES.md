# Task: current central bank policy rate per country

Input: /home/claude/econ/rate_jobs/<JOB>.json — list of {country, iso3, currency}.
Output: /home/claude/econ/rate_out/<JOB>.json (valid JSON, write with the Write tool), shaped:
{"<country>": {"rate": 7.5, "since": "YYYY-MM-DD", "bank": "Central Bank of X", "name": "policy rate name e.g. Monetary Policy Rate", "source": "https://..."}}

Rules:
- "rate" = the official monetary policy rate in percent as of today (check the date; latest decision on or before today). "since" = effective date of the latest decision.
- If the place has no independent monetary policy (uses another country's currency, currency board, territory of another state, hard peg with no policy rate), write {"rate": null, "note": "uses USD / pegged via currency board / ..."}.
- Sources: the central bank's own website first; otherwise Reuters, Bloomberg, AP, AFP, central-bank news pages, or the Wikipedia article on that central bank via the shell:
  curl -s "https://en.wikipedia.org/w/index.php?title=<Article>&action=raw" | grep -i -m10 "rate"
  WebSearch is fine (e.g. "<central bank> policy rate decision 2026"). WebFetch can fail on some sites; try curl.
- Prefer decisions dated in 2026. If the newest you can verify is older, still give it with that date.
- Never guess. If you cannot verify, write {"rate": null, "note": "not verified"}.
Reply at the end with one line: how many countries found, how many null.

- Do NOT create reminders, scheduled tasks or send_later messages. Only read sources and write your output file.
