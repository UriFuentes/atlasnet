# ATLAS sanctions research: helper rules

You research the country sanctions programmes of ONE sender (the UN Security Council, the EU or the US Treasury's OFAC) for ATLAS, a
neutral world-news globe. Accuracy matters more than completeness: **never invent a programme, a date or a measure.** What you cannot
source goes in `gaps`, not in a row. Do not create reminders or scheduled tasks. Write only your own output file.

## What counts

- **Country programmes only**: a regime whose title or legal basis names a country or the situation in a country (UN 1718 North Korea,
  EU "Belarus", OFAC "Iran Sanctions"). Uriel's decision, 24 Dec 2026.
- **Worldwide programmes** (terrorism, ISIL/Al-Qaida, cyber, chemical weapons, human rights / Magnitsky, narcotics, hostage-taking,
  election interference, ICC) go in `themes`. They never colour a country, however many of its people are listed.
- In force at any time from 1 January 1990. A programme that ended before 1990 is left out; one that began earlier keeps its real start.
- US: programmes OFAC administers or administered. Not export controls (Commerce), visa bans (State), tariffs, or aid cuts.
- EU: autonomous EU regimes and those that implement UN ones. If the EU only carries out the UN measures, say so in `note`.
- A programme about one country that lists people from others stays on the country it is about. Measures over occupied or breakaway
  areas of Ukraine go on Russia (the state they answer), with a `note`. The EU regime on misused Ukrainian state funds is about Ukraine and stays there.

## Output: helper_out/<sender>-<part>.json (path in your job file)

    {"sender": "eu", "asOf": "2026-12-24", "purpose": "One neutral sentence on the legal basis and who must apply it.", "purposeSrc": "https://...",
     "regimes": [{"id": "eu-belarus", "n": "Belarus", "title": "Restrictive measures: Belarus", "from": "2004-09-24", "to": null,
                  "measures": ["assets", "travel"], "legal": "Common Position 2004/661/CFSP", "note": null, "src": "https://...", "endSrc": null}],
     "themes": [{"name": "Terrorism", "from": "2001", "note": "One short sentence.", "src": "https://..."}],
     "gaps": "Plain sentences on what could not be sourced."}

- `n`: exactly a name in site/data/countries.json. One row per country: a programme on two countries is two rows with different ids.
- `from` / `to`: YYYY-MM-DD, YYYY-MM or YYYY, as precise as the source. `from` = the act that first imposed the programme; `to` = the day it
  was ended, `null` while in force. Suspended is not ended: keep `to: null` and explain in `note`. Ended and later re-imposed = two rows.
- `to` needs `endSrc`: the page that states the end.
- `measures`: any of `arms`, `assets`, `travel`, `trade` (named goods or sectors), `finance` (lending, bonds, banks, investment),
  `embargo` (a broad ban on trade with the country). For an ended programme, the measures it had. Leave `[]` if not sourced.
- `src`: the official page or legal text first; Wikipedia only when nothing official is reachable, and say so in `gaps`.
- `note`: a short fact when needed (what is suspended, what is disputed and by whom). Describe, never judge.
