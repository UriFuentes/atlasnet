# ATLAS

A situation-room-style world view on a 3D globe: daily geopolitical news, government composition, and economic data for every country and territory.

Live page: https://claude.ai/artifact/AEvEuj1Fv8nqsFzjTyuwuX

## What's in here

```
site/                 The published page (served as-is)
  index.html          The whole app: globe, panels, charts (globe.gl 2.46.2 from jsDelivr)
  data/news.json      Last 7 days of stories (≈20/day), refreshed nightly
  data/politics.json  Leaders, chambers, seats, government/opposition sides, cabinet, elections
  data/economy.json   IMF/World Bank series, trade partners, FX, policy rates, ratings, wages
  data/trade*.json    24 maritime chokepoints: dependence by country, ship traffic, sea lanes
  data/countries.json Country/territory shapes (simplified GeoJSON)
  data/cities.json    City labels shown on zoom
  img/earth-gray.jpg  Grayscale relief texture
pipelines/
  politics/           build.py merges helper outputs into politics.json (official party colours from
                      Wikipedia's Module:Political_party tables, gov/opp labels, manual overrides)
  economy/            econ_fetch.py → econ_build.py; make_rate_jobs.py + RATES.md for policy-rate helpers;
                      comtrade.py for top trading partners
  news/               make_news.py (initial news file builder)
  map/                build_countries.py (shape processing: territories, disputed areas, antimeridian fixes)
tests/                Playwright screenshot and frame-timing scripts used during development
```

## Views

- **News**: stories as pulsing points and arcs, countries shaded by dominant story category.
- **Economy**: globe recoloured by an indicator; Economy tab with 10-year charts, IMF forecasts (dotted), regional/world comparison, world ranks.
- **Sanctions**: who sanctions whom since 1990, from the country programmes of the UN Security Council, the EU and the US Treasury; arcs, stripes and a timeline.
- **Resources**: who produces and who imports 31 energy and mineral commodities; select a country to see its buyers or suppliers.
- **UN votes**: recorded General Assembly and Security Council votes since 1946 on the map, with search and a calendar.
- **Demographics**: UN median age, fertility, urban share and population, with a timeline to 2100.
- **Overview** (News): plays the day's top stories like a broadcast. **Election Night**: a banner and page with sourced provisional results.
- **Politics**: chamber seat charts with Party, Bloc (with an Overlay switch) and Alignment views; seats orbit between seatings.

## Data refresh

Scheduled Claude tasks keep the data current:

| Task | When (America/Puerto_Rico) | Updates |
| --- | --- | --- |
| ATLAS nightly news update | Daily, 7:34 PM | `data/news.json` |
| ATLAS monthly politics refresh | 1st of month, 9:13 PM | `data/politics.json` |

Politics changes to seats are applied only once election results are certified. The pipeline scripts use absolute paths under `/home/claude/` because they run inside Claude's workspace.

## Sources

AP, Reuters, AFP, BBC, Al Jazeera, DW, NPR, The Guardian (news) · Wikipedia, IPU Parline, official election bodies (politics) · IMF World Economic Outlook, World Bank WDI, ILOSTAT, UN Comtrade, BIS, central banks, S&P/Fitch/Moody's via Wikipedia, ExchangeRate-API (economy) · IMF PortWatch, US EIA, Verschuur et al. 2025, Eurostat searoute (trade routes) · UN World Population Prospects and World Urbanization Prospects via Our World in Data (demographics) · UN Dag Hammarskjöld Library (UN votes) · Natural Earth (map).
