# ATLAS alliance membership research: helper rules

You research the membership history of security alliances for ATLAS, a neutral world-news globe. Accuracy matters more than completeness: **never invent a member, a date or a status.** If you cannot source something, leave it out and say so in a `note`.

Do **not** create reminders, scheduled tasks or any other files. Write only your own output file.

## What to produce

One JSON file (path given in your job file), UTF-8, shaped like this:

```json
{
  "groups": {
    "<group id>": {
      "founded": "1949-04-04",
      "hq": "Brussels",
      "purpose": "One or two neutral sentences, in your own words, on what the treaty/organization commits its members to.",
      "purposeSrc": "https://...",
      "predecessor": "Optional: named predecessor body and years, e.g. 'Shanghai Five (1996–2001)'. Omit if none.",
      "predecessorSrc": "https://...",
      "statusDefs": {
        "observer": {"text": "What observer status means in THIS group, one sentence, your own words.", "src": "https://..."}
      },
      "members": [
        {"n": "Turkey", "status": "member", "from": "1952-02-18", "to": null, "note": null, "src": "https://..."}
      ],
      "psc": [],
      "treaties": [],
      "sources": ["https://...", "https://..."],
      "gaps": "Plain sentence listing anything you could not source."
    }
  }
}
```

### Field rules

- **`n`**: the country's name **exactly** as it appears in `C:\Users\uriel\source\atlasnet\pipelines\alliances\country_names.txt` (one name per line). Examples: `United States`, `United Kingdom`, `Turkey`, `South Korea`, `North Korea`, `DR Congo`, `Congo`, `Côte d'Ivoire`, `Czechia`, `North Macedonia`, `Eswatini`, `Western Sahara` (use this for the Sahrawi Arab Democratic Republic). If a member has no matching name, skip it and mention it in `gaps`.
- **`status`**: one of `member`, `observer`, `partner`, `suspended`.
  - `member` = full member / party to the treaty.
  - `observer` = a formal observer status the group itself grants.
  - `partner` = a formal partner tier the group itself defines (for example SCO "dialogue partner").
  - `suspended` = still a member on paper but suspended from participation, or has formally frozen its participation.
  - **Only formal tiers defined by the group's own charter or decisions.** Do NOT include applicants, candidates, aspirants, invitees, NATO partnership programmes (Partnership for Peace, Mediterranean Dialogue, Partners across the globe, etc.) or "guests".
- **One row per status period.** If a country changed status, write one row per period. Example: India in the SCO was `observer` from 2005 to 2017, then `member` from 2017: two rows (`observer` with `to: "2017-06-09"`, and `member` with `from: "2017-06-09"`, `to: null`). A country that left and later rejoined gets two `member` rows. A suspension gets its own `suspended` row. End the `member` row at the suspension date, and if the suspension was lifted, start a new `member` row.
- **`from` / `to`**: ISO date `YYYY-MM-DD` when the source gives the day, otherwise just the year `"1952"`. `to` is `null` while the status is current.
- **History starts at the legal start of the treaty or organization that exists today.** Do NOT include membership of predecessor bodies (for example the Shanghai Five before 2001, the OAU before the African Union in 2002, the Western European Union for the EU clause). Name the predecessor in `predecessor` instead.
- **`src`** on every row: the URL of the page that states that country's membership and date. It's fine to reuse one URL for many rows if one page lists them all. Source preference: (1) the group's official website, (2) the treaty depositary or a government/foreign-ministry page, (3) a reputable news agency or encyclopedia (Britannica), (4) Wikipedia **only** when no better page is reachable. In that case, give the Wikipedia URL and add the primary source it cites to `sources` if you can open it.
- **`note`**: short factual note when needed (e.g. "participation frozen by Armenia in 2024; has not formally withdrawn"), else `null`.
- **`statusDefs`**: for every non-member status this group uses, one sentence in your own words on what it means in this group, with a source. Do not include `member`.
- **Neutral language.** Describe, don't judge. Paraphrase; never copy sentences from sources.

## Specific cases to handle

- NATO: all 32 members with accession dates.
- CSTO: the treaty was signed 15 May 1992. Membership counts from the treaty. Include countries that left (Azerbaijan, Georgia, Uzbekistan, with their dates; Uzbekistan rejoined in 2006 and left again in 2012). Armenia froze its participation in 2024 (a `suspended` row plus a note).
- SCO: founded 15 June 2001. Include members, observers and dialogue partners with the dates each status was granted. Include status upgrades (observer → member).
- Quad: dialogue began 2007, lapsed after 2008, revived 2017. Model the lapse as two member periods per country if sources support the dates; otherwise one period from 2017 and explain in `gaps`.
- Five Eyes: UKUSA agreement 1946 (US, UK); Canada, Australia, New Zealand joined later. Give the years the sources state.
- US bilateral treaties (`usbi`): the US mutual-defence treaties with Japan, South Korea and the Philippines; ANZUS (Australia, New Zealand). The US suspended its ANZUS obligations to New Zealand in 1986 (a `suspended` row for New Zealand from then). The Manila Pact / Thanom–Rusk communiqué (Thailand). Include the United States itself as a `member` from its earliest treaty. Fill `treaties`: `{"name", "signed", "partners": ["Japan"], "src"}`.
- Russia–China (`ruch`): Treaty of Good-Neighbourliness and Friendly Cooperation, 16 July 2001. Both as members. Fill `treaties`.
- Russia–North Korea (`runk`): Comprehensive Strategic Partnership Treaty, signed June 2024, in force December 2024. Members from entry into force. Fill `treaties` with both dates in `signed`/`note`.
- EU mutual-defence clause (`eu427`): Article 42(7) TEU, in force since the Lisbon Treaty, 1 December 2009. Members are the EU member states from 2009 (or from their accession if later: Croatia 2013). The United Kingdom from 2009 until it left the EU on 31 January 2020.
- Rio Treaty (`rio`): Inter-American Treaty of Reciprocal Assistance, signed 1947. Include parties with ratification/accession years and withdrawals (e.g. Mexico, Bolivia, Ecuador, Nicaragua, Venezuela). Venezuela's contested 2019 re-accession: do NOT count it; mention it in a `note` on Venezuela's row.
- GCC Peninsula Shield Force (`gccps`): established 1984, members are the six GCC states.
- African Union (`au`): founded 2002 (Constitutive Act in force 26 May 2001, AU launched 9 July 2002; use 2002-07-09). All member states with join dates (South Sudan 2011, Morocco 2017, the Sahrawi Republic as `Western Sahara`). **Suspensions** with dates (and reinstatement dates where lifted) for every suspension that is current or happened since 2002. Fill `psc` with the 15 **current** members of the Peace and Security Council: `{"n": "...", "term": "2024–2027", "src": "..."}`.

## Before you finish

- Re-read your file: valid JSON, every `n` exactly in `country_names.txt`, every row has `src`, no predecessor-body rows.
- Count current full members per group and put the count at the top of `gaps` (e.g. "Current members: 32."). Compare it with the official current total the group states.
