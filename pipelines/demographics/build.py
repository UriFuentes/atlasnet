"""raw/demographics/*.zip (fetch.py) -> site/data/demographics.json.  python3 -m pipelines.demographics.build [raw dir] [out file]

Every row is the source's own: nothing is added up, estimated or borrowed from a sovereign state. Per name and series the file holds
[first value, change, change, ...] in whole steps of the series' unit (0.1 years, 0.01 births, 0.1 %), from y0 on, one per year.
Population steps are p[0] people (five digits of the row's largest value), the rest of p being the series. pk = [peak year, people]."""
import csv, io, json, sys, zipfile
from pathlib import Path
from pipelines.demographics.fetch import RAW, ROOT, SLUGS
Y0 = 1950
DIV = {'age': 10, 'fert': 100, 'urb': 10}
KEY = {'age': 'a', 'fert': 'f', 'urb': 'u', 'pop': 'p'}
# our name -> the source's name, where they differ
ALIAS = {'Cabo Verde': 'Cape Verde', 'Curaçao': 'Curacao', "Côte d'Ivoire": "Cote d'Ivoire", 'DR Congo': 'Democratic Republic of Congo',
         'Micronesia': 'Micronesia (country)', 'Sint Maarten': 'Sint Maarten (Dutch part)', 'St-Barthélemy': 'Saint Barthelemy',
         'St-Martin': 'Saint Martin (French part)', 'St. Kitts and Nevis': 'Saint Kitts and Nevis', 'St. Pierre and Miquelon': 'Saint Pierre and Miquelon',
         'St. Vincent and the Grenadines': 'Saint Vincent and the Grenadines', 'São Tomé and Príncipe': 'Sao Tome and Principe',
         'Timor-Leste': 'East Timor', 'U.S. Virgin Islands': 'United States Virgin Islands'}
# the UN's regions; the urban file names them differently. Its "Oceania (UN M49)" row is mislabelled (24% urban in 2025; it leaves out
# Australia and New Zealand), so its "Oceania" is used: weighted by population the six rows below give the world figure (validate.py)
REGIONS = {'World': 'World', 'Africa': 'Africa (UN)', 'Asia': 'Asia (UN)', 'Europe': 'Europe (UN)',
           'Latin America and the Caribbean': 'Latin America and the Caribbean (UN)', 'Northern America': 'Northern America (UN)', 'Oceania': 'Oceania (UN)'}
REGIONS_URB = {**REGIONS, 'Africa': 'Africa', 'Asia': 'Asia', 'Europe': 'Europe', 'Northern America': 'Northern America (UN M49)', 'Oceania': 'Oceania'}
# areas with rows of their own that ATLAS draws as part of another country: said in the panel, never added in
NOTES = {'France': 'The figures are for metropolitan France. The UN lists French Guiana, Guadeloupe, Martinique, Mayotte and Réunion separately.',
         'Netherlands': 'The UN lists Bonaire, Sint Eustatius and Saba separately.', 'New Zealand': 'The UN lists Tokelau separately.'}
SEPARATE = {'France': ['French Guiana', 'Guadeloupe', 'Martinique', 'Mayotte', 'Reunion'], 'Netherlands': ['Bonaire Sint Eustatius and Saba'], 'New Zealand': ['Tokelau']}
SOURCES = [
    {'for': ['age', 'fert', 'pop'], 'n': 'United Nations, World Population Prospects 2024', 'url': 'https://population.un.org/wpp/', 'lic': 'CC BY 3.0 IGO',
     'licUrl': 'https://creativecommons.org/licenses/by/3.0/igo/', 'note': 'with the January 2026 update for Togo'},
    {'for': ['urb'], 'n': 'United Nations, World Urbanization Prospects 2025', 'url': 'https://population.un.org/wup/', 'lic': 'CC BY 3.0 IGO',
     'licUrl': 'https://creativecommons.org/licenses/by/3.0/igo/', 'note': 'national definitions of urban, which differ between countries'}]


def read(raw, slug):
    """(entity -> {year: value} from Y0 on, last year of the estimates column, last year)"""
    z = zipfile.ZipFile(Path(raw) / f'{slug}.zip')
    return parse(io.TextIOWrapper(z.open(f'{slug}.csv'), 'utf-8-sig'))


def parse(f):
    rows = csv.reader(f)
    h = next(rows)
    if h[:3] != ['Entity', 'Code', 'Year'] or len(h) != 5 or '(Projected)' not in h[4]:
        raise SystemExit(f'unexpected columns: {h}')
    out, est, end = {}, 0, 0
    for n, _, y, e, p in rows:
        y = int(y)
        if y < Y0 or not (e or p):
            continue
        if e and p:
            raise SystemExit(f'{n} {y}: both an estimate and a projection')
        out.setdefault(n, {})[y] = float(e or p)
        end = max(end, y)
        if e:
            est = max(est, y)
    return out, est, end


def pack(v):
    return v[:1] + [b - a for a, b in zip(v, v[1:])]


def row(name, D, meta):
    """one name's series; a series that does not cover every year is left out"""
    o = {}
    for k, key in KEY.items():
        s = D[k].get(name[k])
        if not s:
            continue
        if sorted(s) != list(range(Y0, meta[k]['end'] + 1)):
            raise SystemExit(f'{name[k]}: {k} has gaps')
        v = [s[y] for y in sorted(s)]
        if k == 'pop':
            unit = 10 ** max(0, len(str(int(max(v)))) - 5)
            o[key] = [unit] + pack([round(x / unit) for x in v])
            top = max(v)
            o['pk'] = [Y0 + v.index(top), int(top)]
        else:
            o[key] = pack([round(x * DIV[k]) for x in v])
    return o


def build(D, meta, names):
    d = {'y0': Y0, 'series': meta, 'sources': SOURCES, 'notes': NOTES, 'regions': {}, 'countries': {}}
    for n, s in REGIONS.items():
        d['regions'][n] = row({k: REGIONS_URB[n] if k == 'urb' else s for k in KEY}, D, meta)
    for n in names:
        r = row({k: ALIAS.get(n, n) for k in KEY}, D, meta)
        if r:
            d['countries'][n] = r
    return d


if __name__ == '__main__':
    raw = Path(sys.argv[1]) if len(sys.argv) > 1 else RAW
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / 'site/data/demographics.json'
    R = {k: read(raw, s) for k, s in SLUGS.items()}
    D = {k: r[0] for k, r in R.items()}
    meta = {k: {'est': r[1], 'end': r[2], **({'div': DIV[k]} if k in DIV else {})} for k, r in R.items()}
    for n, sep in SEPARATE.items():
        if any(s not in D['pop'] for s in sep):
            raise SystemExit(f'{n}: a separately listed area is gone, check NOTES')
    names = json.loads((ROOT / 'site/data/country-names.json').read_text())
    d = build(D, meta, names)
    out.write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')))
    print(f"{out}: {len(d['countries'])} of {len(names)} names, {out.stat().st_size / 1000:.0f} KB; no information: " +
          ', '.join(n for n in names if n not in d['countries']))
