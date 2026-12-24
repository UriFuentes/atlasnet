"""Ship traffic through the 24 chokepoints -> site/data/trade-traffic.json (the part of Trade routes mode that is refreshed).

  python3 pipelines/trade/traffic.py [--csv daily.csv] [--gates gates.json] [--out trade-traffic.json]

Source: IMF PortWatch, Daily Chokepoints Data (transit calls counted from ships' AIS signals; updated weekly).
Without --csv the last 13 months are read from PortWatch's public feature service and the 2023 averages are kept from the
existing output file. --csv reads a daily CSV instead (columns of github.com/datasets/shipping-chokepoints, a mirror).
Standard library only. On any failure nothing is written, so the page keeps the previous figures."""
import argparse, csv, datetime as dt, json, os, sys, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
API = 'https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0/query'
SRC = 'https://portwatch.imf.org/datasets/3da2b9ca97684916b75c4013f95d18ab'
BASE = 2023  # last full year before the Red Sea attacks (from Nov 2023) and the 2026 Hormuz disruption
WEEKS = 53


def day(v):
    """PortWatch dates come as epoch milliseconds or as text, depending on the service version."""
    if isinstance(v, (int, float)):
        return dt.datetime.fromtimestamp(v / 1000, dt.timezone.utc).date()
    return dt.date.fromisoformat(str(v)[:10].replace('/', '-'))


def from_csv(path):
    out = {}
    with open(path, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            out.setdefault(int(r['chokepoint_id']), {})[day(r['date'])] = (int(r['total_ships']), int(r['tanker_ships']))
    return out


def from_api(since):
    out, off = {}, 0
    while True:
        q = {'where': f"date >= DATE '{since}'", 'outFields': 'date,portid,n_total,n_tanker', 'orderByFields': 'ObjectId',
             'returnGeometry': 'false', 'resultOffset': off, 'resultRecordCount': 1000, 'f': 'json'}
        with urllib.request.urlopen(API + '?' + urllib.parse.urlencode(q), timeout=60) as r:
            d = json.load(r)
        if 'error' in d:
            raise SystemExit(f"PortWatch: {d['error']}")
        for f in d['features']:
            a = f['attributes']
            out.setdefault(int(str(a['portid']).replace('chokepoint', '')), {})[day(a['date'])] = (a['n_total'], a['n_tanker'])
        off += len(d['features'])
        if not d['features'] or not d.get('exceededTransferLimit'):
            return out


def mean(rows, i):
    return round(sum(r[i] for r in rows) / len(rows), 1)


def build(data, gates, old=None):
    """data: {PortWatch id: {date: (ships, tankers)}}; old: the previous file, for the 2023 averages when data lacks 2023."""
    last = min(max(data[g['pw']]) for g in gates)  # the newest day every chokepoint has
    pts = {}
    for g in gates:
        D = data[g['pw']]
        span = lambda n, back=0: [D[d] for d in (last - dt.timedelta(days=back + k) for k in range(n)) if d in D]
        week = span(7)
        if len(week) < 7:
            raise SystemExit(f"{g['id']}: only {len(week)} of the last 7 days")
        b = [v for d, v in D.items() if d.year == BASE]
        if len(b) >= 365:
            base, tbase = mean(b, 0), mean(b, 1)
        elif old and g['id'] in old['points'] and old['base'] == BASE:
            base, tbase = old['points'][g['id']]['base'], old['points'][g['id']]['tbase']
        else:
            raise SystemExit(f"{g['id']}: no {BASE} average")
        wk = [mean(w, 0) if len(w) == 7 else None for w in (span(7, 7 * k) for k in range(WEEKS))]
        pts[g['id']] = {'base': base, 'tbase': tbase, 'now': mean(week, 0), 'tnow': mean(week, 1), 'weeks': wk[::-1]}
    return {'asOf': last.isoformat(), 'base': BASE, 'src': SRC, 'srcName': 'IMF PortWatch', 'points': pts}


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--csv')
    a.add_argument('--gates', default=os.path.join(HERE, 'gates.json'))
    a.add_argument('--out', default=os.path.join(HERE, '../../site/data/trade-traffic.json'))
    a = a.parse_args()
    gates = json.load(open(a.gates, encoding='utf-8'))['gates']
    old = json.load(open(a.out, encoding='utf-8')) if os.path.exists(a.out) else None
    data = from_csv(a.csv) if a.csv else from_api(dt.date.today() - dt.timedelta(days=WEEKS * 7 + 30))
    d = build(data, gates, old)
    if old and d['asOf'] < old['asOf']:
        sys.exit(f"PortWatch's newest day {d['asOf']} is older than the file's {old['asOf']}; nothing written")
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(d, f, separators=(',', ':'))
    print('as of', d['asOf'])
    for k, p in sorted(d['points'].items(), key=lambda x: x[1]['now'] / x[1]['base']):
        print(f"{k:10s} {p['now']:6.1f} a day, {BASE} average {p['base']:6.1f} ({100 * (p['now'] / p['base'] - 1):+.0f}%)")


if __name__ == '__main__':
    main()
