"""UNHCR Refugee Data Finder -> displacement rows on each conflict (spec §8). No LLM, no token.

build.py calls fetch(year) and attach_displacement(): each conflict gets `displaced_internal` and `refugees` rows, the
country-of-origin totals for the year (all causes, labelled as such) of the conflict's first country.
"""
import json
import urllib.request

API = 'https://api.unhcr.org/population/v1/population/?limit=10000&yearFrom={y}&yearTo={y}&coo_all=true'


def _n(v):
    if v is None:
        return 0
    try:
        return int(str(v).replace(',', ''))
    except ValueError:
        return 0


def fetch(year):
    req = urllib.request.Request(API.format(y=year), headers={'User-Agent': 'atlas-pipeline'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)['items']


def attach_displacement(conflicts, items, iso3_of, year):
    """Sum refugees / IDPs by country of origin; add one row per type to each conflict for its first country."""
    tot = {}
    for it in items:
        t = tot.setdefault(it.get('coo_iso'), {'refugees': 0, 'idps': 0})
        t['refugees'] += _n(it.get('refugees'))
        t['idps'] += _n(it.get('idps'))
    src = API.format(y=year)
    for c in conflicts:
        first = (c.get('countries') or [None])[0]
        t = tot.get(iso3_of.get(first))
        if not t:
            continue
        rows = [r for r in c.get('casualties') or [] if not (r.get('srcName') or '').startswith('UNHCR')]
        for typ, key, what in (('displaced_internal', 'idps', 'internally displaced'), ('refugees', 'refugees', 'refugees')):
            if t[key] > 0:
                rows.append({'type': typ, 'value': t[key], 'low': None, 'high': None,
                             'period': f'end of {year}, {first} country total of {what} (all causes)',
                             'asOf': f'{year}-12-31', 'srcName': 'UNHCR Refugee Data Finder', 'src': src})
        c['casualties'] = rows
    return conflicts

