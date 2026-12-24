"""Merges senders.json and helper_out/<sender>.json into site/data/sanctions.json (validated)."""
import json, pathlib, sys

try:
    from .validate import validate
except ImportError:  # run as a script
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from validate import validate

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = ROOT / 'pipelines/sanctions'
ROW = ('id', 'n', 'title', 'from', 'to', 'measures', 'legal', 'note', 'src', 'endSrc')


def merge(senders, parts):
    by = {p['sender']: p for p in parts}
    out = {'asOf': min((p['asOf'] for p in parts), default=None), 'senders': [], 'regimes': [], 'themes': [], 'gaps': {}}
    for s in senders:
        p = by.get(s['id'], {})
        out['senders'].append({**s, 'purpose': p.get('purpose'), 'purposeSrc': p.get('purposeSrc')})
        out['regimes'] += [{'by': s['id'], **{k: r.get(k) for k in ROW}} for r in sorted(p.get('regimes', []), key=lambda r: (r['n'], r['from']))]
        out['themes'] += [{'by': s['id'], **t} for t in p.get('themes', [])]
        if p.get('gaps'):
            out['gaps'][s['id']] = p['gaps']
    return out


if __name__ == '__main__':
    names = {f['properties']['n'] for f in json.loads((ROOT / 'site/data/countries.json').read_text(encoding='utf-8'))['features']}
    load = lambda p: json.loads(p.read_text(encoding='utf-8'))
    data = merge(load(HERE / 'senders.json'), [load(p) for p in sorted((HERE / 'helper_out').glob('*.json'))])
    for s in data['senders']:
        R = [r for r in data['regimes'] if r['by'] == s['id']]
        print(f"{s['id']}: {len({r['n'] for r in R if not r['to']})} countries now, {len(R)} rows, {sum(t['by'] == s['id'] for t in data['themes'])} worldwide")
    errs = validate(data, names)
    if errs:
        print('\n'.join(errs))
        sys.exit(1)
    (ROOT / 'site/data/sanctions.json').write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('wrote site/data/sanctions.json')
