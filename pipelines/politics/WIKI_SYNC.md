# wiki_sync.py: check chambers against Wikipedia without an agent

`wiki_sync.py` reads every chamber's party composition straight from its English Wikipedia infobox and compares it with `site/data/politics.json`. A plain script does the work, so it gives the same answer every time and links each reading to the exact page revision it came from.

```
pip install beautifulsoup4 lxml
python pipelines/politics/wiki_sync.py                      # all chambers (about 10 min cold, seconds when cached)
python pipelines/politics/wiki_sync.py --only Russia Egypt  # some countries
python pipelines/politics/wiki_sync.py --apply-sides        # also write side changes (see below)
python pipelines/politics/wiki_sync.py --refetch            # ignore the 24 h cache
```

Output: `wiki_sync/report.md` (to read) and `wiki_sync/report.json` (for scripts).

## How it works

1. **Find the article.** The title comes from `wiki_aliases.json` `_titles` if pinned there. Otherwise it uses the chamber's `source` if that is a Wikipedia page. Failing that, it tries `<Chamber> (<Country>)`, `<Chamber> of <Country>` and `<Chamber>`. The first page that has a political-groups row wins. A guessed title is flagged in the report: check it, then pin it.
2. **Fetch** the rendered lead section with the MediaWiki API (`action=parse`, section 0). Rendered HTML is used rather than wikitext, so templates such as `{{UK Parliament political groups}}` and footnote breakdowns are already expanded. Pages are cached for 24 h in `%TEMP%/atlas-wiki-cache`. Requests are paced to one every 1.5 s and honour `Retry-After` on HTTP 429.
3. **Parse** the infobox "Political groups" cell:
   - every coloured swatch row with a `(N)` count is a party;
   - bold text without a swatch is a bloc heading;
   - a bold swatch row, or an unlisted row whose list below adds up to it, is an alliance (India's NDA / INDIA). It is matched only if ATLAS has no member party for it, and it is left out of the totals;
   - rows nested under a party (CDU/CSU → CDU, CSU) are kept as sub-rows.
4. **Bloc → side.**

   | Heading text | side |
   | --- | --- |
   | supported by, confidence and supply | `support` |
   | opposition (with no "government" in the heading) | `opp` |
   | government, ruling, coalition, cabinet, majority | `gov` |
   | presiding officer, speaker | ignored |
   | anything else ("Other parties", "Non-partisan", "Independents", "Vacant") | `none` |

   Vacant seats are always `none`. An independents row outside any list belongs to no bloc. If the infobox has no government/opposition heading at all (e.g. Russia's Federation Council), the chamber is reported as having no split.
5. **Match** parties to ATLAS: aliases first, then exact name, short name or link title, then close spelling (≥ 0.88 similarity). Two weaker rules apply only when the seat counts are identical: a shared acronym ("PD" in "PD–IDP") and a partial name. Ties are broken by the closest seat count. Anything left over is listed as "ATLAS only" / "Wikipedia only". Fix a wrong or missing match by adding it to `wiki_aliases.json`:

   ```json
   "Italy": {"Chamber of Deputies": {"PD–IDP": "PD"}, "*": {"Lega (political party)": "Lega"}}
   ```

## What it may change

- **Seats: never.** Seats change only from certified results (house rule). Seat differences are reported for a person to check against the official source.
- **Sides: only with `--apply-sides`**, and only for parties that matched. Changes go into `politics.json` and also into `side_overrides.json`, so the next build keeps them. Read the report first. Wikipedia can be wrong, vandalised or behind, and some headings are judgement calls. Russia's Duma lists KPRF and others under "Other parties", which reads as `none`, while ATLAS shows them as the non-government side (`opp`). Where Wikipedia's heading is vaguer than ATLAS, keep ATLAS and pin it in `side_overrides.json`.

## Not covered

- Chambers with no Wikipedia infobox groups (e.g. Germany's Bundesrat, which seats state governments) are reported as "not found".
- IPU Parline (data.ipu.org), the official cross-country source for seat counts, refuses automated requests (HTTP 403). A seat cross-check against it would need their API access. It is not built.
