# Spot-check job (read-only review)

Input: `C:\Users\uriel\source\atlasnet\pipelines\alliances\spotcheck_input.json`. For each group id you are given, it holds the
group's `founded` date, its member rows as `"Country|status|from|to"` (to = None means still current), the source URLs the rows
cite (`srcs`), and for `au` the Peace and Security Council seats (`psc`).

For **each** of your groups:
1. Open the group's main source URL (the one in `srcs` cited by the most rows; for `runk` also try a Kremlin, Reuters or AP page
   if that URL fails). If it fails to load, say so and use the next URL in `srcs`, then the group's Wikipedia page.
2. **Member list:** compare the set of rows whose `to` is None and status is `member` against the page's current members. List any
   country that is missing from our rows, any that our rows have but the page does not, and any status that differs
   (member / observer / partner / suspended).
3. **Three dates:** pick the founding date and two member `from` (or `to`) dates, preferring rows with full dates. For each,
   say whether the page states the same date.
4. For `au` also check the `psc` seats against the page you used, if it lists the current Council.

Rules:
- Do not edit any file in the repository except your output file. Do not create reminders, scheduled tasks or cron jobs.
- Every finding needs the URL you read it on and a quote of at most 15 words.
- Only report what the page says. If a page does not cover a point, say "not on page".

Output: write JSON to the output path your job names:
```json
{"<group id>": {"url_used": "...", "loaded": true,
  "members": {"ok": true, "missing": [{"n": "...", "url": "...", "quote": "..."}], "extra": [], "status_diff": []},
  "dates": [{"row": "Country|status|from|to or founded", "page_says": "...", "verdict": "same|differs|not on page", "url": "...", "quote": "..."}],
  "psc": "only for au: same | differences listed", "notes": "..."}}
```
