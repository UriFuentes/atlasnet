# Election Night: text for the nightly news task

The block below goes into the ATLAS nightly news task, after its "about 20 stories" and "validate" steps and before the batch write.
`validate.py` ships in the artifact as `tools/elnight/validate.py`; its header describes the document.

---

**Election results (document `news_meta/elnight`).** This step may never delay or block the news. If anything in it fails, or it takes
more than about 10 minutes, leave the document as it is, write the news as usual and say so in the final message.

1. **Read** `news_meta/elnight` with its version, and `data/election-calendar.json`. A missing document counts as
   `{"v": 1, "updated": <now>, "elections": []}`.
2. **Look for results** in two places only: today's stories of category `elections` that report a count or a result, and every direct
   national vote in the calendar whose `next.date` or `last.date` is within the last 10 days, plus the entries already in the document.
   No results found and no entry to update or remove: skip the rest of this step.
3. **Sources for figures**, in this order: the election authority's own site; else AP, Reuters, AFP, BBC or a national public broadcaster
   giving the authority's count. Nothing else: no exit polls, projections, party tallies (except as claims, step 5), social media or
   Wikipedia. Open the page and read the figures there. Each count needs its publisher, the time of the figures and the link.
4. **Never fill gaps.** Copy figures as published. Leave out what the source doesn't give; don't add up, estimate, or turn vote shares
   into seats. If the time of the figures isn't stated, use the page's publication or update time; if there is none, don't use the count.
   Use the party names of `data/politics.json` and `data/elections/<ISO3>.json` when it is clearly the same party. No colours unless official.
5. **Who says so.** Every outcome is a statement with its author ("The election commission says that..."). ATLAS never calls a winner.
   When sides contradict each other or the authority: status `disputed`, each side's figures as a separate count of kind `claim` with `by`,
   the same wording for all, no judgement on who is right.
6. **Status:** `voting` (another day or part of the vote is still open), `counting` (count under way), `provisional` (count finished, not yet
   certified), `certified` (the authority has declared the final result official; say so with its source), `disputed`.
7. **Update the same entry** on later nights: keep its `id`, replace a publisher's older count, add one line to `updates` when something
   material happened (newest 8 stay), add today's story ids to `stories`. For a second round, add its day to `dates`, set `round` to 2, keep the
   first round's last count with `round: 1`, and drop `runoff`. Votes held on the same day in one country share one entry.
8. **`changed` and `until`.** `changed` = the last material change (status, round, first figures, outcome, certification, a new claim; a higher
   share counted is not one). `until` = 5 days after `changed`; while a runoff is pending, 5 days after the runoff. Remove an entry once its
   `until` has passed.
9. **`stake`**: at most 4 plain facts with a source (seats up, what the office decides). No predictions.
10. **Validate:** `python3 tools/elnight/validate.py new.json --countries data/country-names.json --calendar data/election-calendar.json --day <today's news day>.json --prev old.json`.
    Fix errors by correcting or removing the item, never by inventing a value. Still errors after two tries: drop that election from the change (keep its old version).
11. **Write** it in the same batch as `news/<date>` and `news_meta/feed`, pinned to the version read in step 1. If the batch fails because of
    this document, send the batch again at once without it.

Never touch `data/politics.json`, `data/elections/` or the election calendar here: they change only on certified results, in the monthly
politics refresh.
