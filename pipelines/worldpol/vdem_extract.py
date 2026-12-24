"""V-Dem Country-Year v16 -> vdem.json: latest-year Regimes of the World rating and relative power of head of state / government.
Usage: python vdem_extract.py vdem.RData   (needs pyreadr + pandas)
File: https://raw.githubusercontent.com/vdeminstitute/vdemdata/master/data/vdem.RData (V-Dem Institute's own repository)"""
import json, pathlib, sys
import pyreadr
HERE = pathlib.Path(__file__).resolve().parent
ALIAS = {'Burma/Myanmar': 'Myanmar', 'United States of America': 'United States', 'Republic of the Congo': 'Congo',
         'Democratic Republic of the Congo': 'DR Congo', 'Cape Verde': 'Cabo Verde', 'Ivory Coast': "Côte d'Ivoire", 'The Gambia': 'Gambia',
         'Türkiye': 'Turkey', 'Czech Republic': 'Czechia', 'Sao Tome and Principe': 'São Tomé and Príncipe'}
SKIP = {'Palestine/West Bank', 'Palestine/Gaza', 'Somaliland', 'Zanzibar'}  # no matching ATLAS entity: left as gaps
d = next(iter(pyreadr.read_r(sys.argv[1]).values()))
y = int(d.year.max())
num = lambda x: None if x != x else float(x)
out = {}
for r in d[d.year == y].to_dict('records'):
    if r['country_name'] in SKIP: continue
    v = num(r['v2x_regime'])
    out[ALIAS.get(r['country_name'], r['country_name'])] = {'rating': None if v is None else int(v), 'hos': num(r['v2ex_hosw']), 'hog': num(r['v2ex_hogw'])}
json.dump({'version': 'v16', 'year': y, 'source': 'https://github.com/vdeminstitute/vdemdata', 'doi': 'https://doi.org/10.23696/vdemds26',
           'countries': dict(sorted(out.items()))}, open(HERE / 'vdem.json', 'w'), ensure_ascii=False, indent=0)
print(y, len(out))
