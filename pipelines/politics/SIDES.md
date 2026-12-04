# Task: label each party as government or opposition

Input: /home/claude/pol/side_jobs/<JOB>.json, a list of countries. Each entry has system, ruling (who governs), leaders, and chambers with parties (name, short, seats).
Output: /home/claude/pol/side_out/<JOB>.json, written with the Write tool as valid JSON:

{"<country>": {"<chamber name exactly as given>": {"<party name exactly as given>": "gov|support|opp|none"}, "_coalition": "short coalition name or empty", "_note": "only if something is unusual"}}

Every party row of every chamber must get a label. Copy country, chamber and party names exactly.

Labels, as of 3 December 2026:
- gov: the party is in the current government (holds cabinet posts), or is the ruling party, or formally belongs to the governing coalition/bloc.
- support: outside the cabinet but formally backs the government (confidence-and-supply, parliamentary support agreement).
- opp: in opposition to the government.
- none: cannot be placed: independents/non-attached with no known alignment, vacant, uncalled, "Others", appointed/nonpartisan blocks with no party, speakers.

Rules:
- Parliamentary systems: government = parties in the cabinet.
- Presidential systems (e.g. United States, most of Latin America): government = the president's party and its formal allies, even if they are a minority in the chamber. Example: US — Republicans gov, Democrats opp.
- One-party or dominant-party states, absolute monarchies and nonpartisan legislatures: the ruling party and its allied/permitted parties (e.g. China's eight minor parties under the united front) are gov; nonpartisan or appointed members with no party are none unless the source says they are appointed by and loyal to the ruler — then gov.
- Caretaker / government-formation situations: label by the government in office now (caretaker), and put that fact in _note.
- Start from the "ruling" field. Where it does not settle a party, check the country's current government or parliament article. Wikipedia works from the shell, for example:
  curl -s "https://en.wikipedia.org/w/index.php?title=<Article_title>&action=raw" | grep -i -m20 "coalition\|government\|opposition"
  WebSearch is fine too. WebFetch often fails on Wikipedia; use curl instead.
- Do not guess. If you truly cannot tell, use none and say why in _note.
- Work through all countries, then write the file once at the end (or write partial progress as you go — the file must be valid JSON at the end).
Reply at the end with one line: how many countries done and any countries left uncertain.
