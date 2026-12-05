"""Merges the helper outputs into site/data/alliances.json (validated)."""
import datetime, json, pathlib, sys

try:
    from .validate import validate, year
except ImportError:  # run as a script
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from validate import validate, year

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = ROOT / 'pipelines/alliances'
META_KEYS = ('id', 'set', 'name', 'full', 'colour', 'hub')
PART_KEYS = ('founded', 'hq', 'purpose', 'purposeSrc', 'predecessor', 'predecessorSrc', 'statusDefs', 'members', 'psc', 'treaties', 'sources', 'gaps')
# plain-language defaults (spec §5); a group's own sourced wording overrides them in the UI
STATUS_DEFS = {
    'member': 'Full party to the treaty or organization, with every right and obligation it carries (including mutual defence where the treaty has it).',
    'observer': 'Attends meetings and summits but has no vote and no treaty obligations; often a step towards membership.',
    'partner': 'Cooperates with the group on chosen areas, with no say in decisions; a looser tie than observer status.',
    'suspended': 'Still a member on paper, but barred from (or has frozen) its participation.',
}


def merge(parts, meta, territories, status_defs):
    found = {}
    for p in parts:
        found.update(p.get('groups', {}))
    groups = []
    for m in meta:
        g = {k: m.get(k) for k in META_KEYS}
        src = found.get(m['id'], {})
        for k in PART_KEYS:
            if k in src:
                g[k] = src[k]
        g.setdefault('members', [])
        groups.append(g)
    return {'updated': datetime.date.today().isoformat(), 'statusDefs': status_defs, 'territories': territories, 'groups': groups}


def current_members(g, y):
    return sorted({r['n'] for r in g['members'] if r['status'] == 'member' and year(r['from']) <= y and (r['to'] is None or year(r['to']) > y)})


if __name__ == '__main__':
    names = {f['properties']['n'] for f in json.loads((ROOT / 'site/data/countries.json').read_text(encoding='utf-8'))['features']}
    parts = [json.loads(p.read_text(encoding='utf-8')) for p in sorted((HERE / 'helper_out').glob('*.json'))]
    meta = json.loads((HERE / 'groups.json').read_text(encoding='utf-8'))
    ter = json.loads((HERE / 'territories.json').read_text(encoding='utf-8'))
    data = merge(parts, meta, ter, STATUS_DEFS)
    y = datetime.date.today().year
    for g in data['groups']:
        dim = {r['n'] for r in g['members'] if r['status'] != 'member' and year(r['from']) <= y and (r['to'] is None or year(r['to']) > y)}
        print(f"{g['id']:6} members {len(current_members(g, y)):3}  other tiers {len(dim):3}  rows {len(g['members'])}")
    errs = validate(data, names)
    if errs:
        print('\n'.join(errs)); sys.exit(1)
    (ROOT / 'site/data/alliances.json').write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('wrote site/data/alliances.json')
