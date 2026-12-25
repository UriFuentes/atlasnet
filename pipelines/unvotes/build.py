"""UN votes: raw/unvotes/ga.csv + sc.csv + vetoes.(csv|htm) -> site/data/unvotes/ (sources, licence and refresh steps: see fetch.py).

  python3 pipelines/unvotes/build.py [--raw DIR] [--out DIR] [--no-vetoes] [--allow-extra]

ASSUMPTIONS ABOUT THE FILES, to check on the first real download (a wrong one stops the build, except where marked "listed"):
 1. One row per country and vote, UTF-8 (BOM allowed), comma separated, with the header names in GA_COLS and SC_COLS below. Columns are read
    by name, never by position; a missing one or one that is not in the lists stops the build (--allow-extra only lists the latter).
 2. ms_vote is Y, N, A, or X / empty for a member that did not vote. A record in which nobody has Y, N or A was adopted without a vote: left out.
 3. date is YYYY-MM-DD; undl_id identifies the vote record; undl_link opens it.
 4. The rows of a General Assembly vote cover every member of that day (their number is total_ms): a country with no row was not a member.
    For the Security Council they are its 11 (to 1965) or 15 members, or fewer when a seat was empty (listed).
 5. ms_code is an ISO 3166 three-letter code, or one of CODES for older ones. Any code or name that can't be placed stops the build with a list.
 6. subjects are separated by '|' (listed when one is suspiciously long).
 7. The totals are what the roll call adds up to; where they differ the roll call is used and the printed totals are kept beside it (listed).
 8. Titles end in library wording such as ": resolution / adopted by the General Assembly", which is cut (clean_title).
raw/unvotes/report.txt lists every code with the names it had, for a check by eye.

SEATS. The map shows today's countries, and a vote belongs to a country only when its UN membership is the same one:
 - Russia continued the Soviet Union's membership (24 Dec 1991): Soviet votes are Russia's, named "Soviet Union" until then. Ukraine and Belarus have
   been members in their own right since 1945.
 - Yugoslavia (to 1992), Czechoslovakia (to 1992), the German Democratic Republic (1973-1990), Yemen before 22 May 1990 (the Yemen Arab Republic) and
   Democratic Yemen, Tanganyika and Zanzibar (to 1964) are listed under their own names and coloured on no country. Their successors joined anew
   (Czechia, Slovakia, the former Yugoslav republics) or began with a merger of two members (Yemen, Tanzania).
 - Serbia: the Federal Republic of Yugoslavia was admitted on 1 Nov 2000 and became Serbia and Montenegro (2003), whose membership Serbia continued (2006).
 - Germany: the Federal Republic's membership of 1973 goes on. Egypt: its seat was the United Arab Republic's from 1958 to 1971; Syria has no row while
   it was part of it. Malaysia: Malaya's membership of 1957 goes on.
 - China: until General Assembly resolution 2758 (XXVI) of 25 Oct 1971 the seat was held by the Republic of China. Those votes are listed under
   "Republic of China" and coloured on neither China nor Taiwan.
 - Territories never take their sovereign's vote.

OUTPUT (site/data/unvotes, at most 20 files; every file is plain JSON):
 meta.json   members [[site name or null, label], ...] in vote-string order, was {site name: [[label, from, to]]}, subjects, agendas, vetoers, chunks
 index.json  one vote per line, newest first (the page parses it line by line, a few milliseconds a frame):
             [id, body 0 GA / 1 SC, date, number, draft, meeting, session, title, agenda index or -1, [yes, no, abstain, not voting], [subject indexes],
              0 or [member indexes that cast a veto], printed totals when they differ or 0, link when it is not the record's page or 0]
 v<nn>.json  {id: one character per member}: Y yes, N no, A abstain, X member but did not vote, - not a member (or not on the Council) then,
             ? on the Council, vote not in the source. Files are cut at year ends in date order, so a refresh changes only the last one."""
import argparse
import collections
import csv
import datetime
import html.parser
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
RAW = ROOT / 'raw' / 'unvotes'
OUT = ROOT / 'site' / 'data' / 'unvotes'
PER_FILE = 750   # votes in one v<nn>.json before the next year starts a new one
MAX_FILES = 20

COMMON = ['undl_id', 'ms_code', 'ms_name', 'ms_vote', 'date', 'resolution', 'draft', 'meeting', 'subjects', 'vote_note',
          'total_yes', 'total_no', 'total_abstentions', 'total_non_voting', 'total_ms', 'undl_link']
GA_COLS = {'need': [c for c in COMMON if c != 'vote_note'] + ['session', 'title'], 'known': ['vote_note', 'committee_report', 'agenda_title']}
SC_COLS = {'need': [c for c in COMMON if c != 'vote_note'] + ['description'], 'known': ['vote_note', 'permanent_member', 'agenda', 'modality']}
# older codes for a membership that goes on under today's code
CODES = {'SUN': 'RUS', 'SVU': 'RUS', 'SU': 'RUS', 'BYS': 'BLR', 'ZAR': 'COD', 'ROM': 'ROU', 'TMP': 'TLS', 'BUR': 'MMR', 'DHY': 'BEN', 'HVO': 'BFA',
         'SCG': 'SRB', 'UAR': 'EGY', 'MYA': 'MYS'}
HIST = {'YUG': 'Yugoslavia', 'CSK': 'Czechoslovakia', 'DDR': 'German Democratic Republic', 'YAR': 'Yemen (Arab Republic)', 'YMD': 'Democratic Yemen',
        'EAT': 'Tanganyika', 'EAZ': 'Zanzibar', 'ROC': 'Republic of China'}
OFF_MAP = {'TUV': 'Tuvalu'}   # a member whose shape the map does not have: listed only
WAS = {'Russia': [['Soviet Union', '1945-10-24', '1991-12-24']], 'Egypt': [['United Arab Republic', '1958-02-22', '1971-09-02']],
       'Germany': [['Federal Republic of Germany', '1973-09-18', '1990-10-03']],
       'Serbia': [['Yugoslavia', '2000-11-01', '2003-02-04'], ['Serbia and Montenegro', '2003-02-04', '2006-06-03']]}
VETOERS = ['ROC', 'CHN', 'FRA', 'RUS', 'GBR', 'USA']
ROC_END, SERBIA, YEMEN, TANZANIA = '1971-10-25', '2000-11-01', '1990-05-22', '1964-04-26'


def norm(s):
    return re.sub(r'\s+', ' ', re.sub(r'[^A-Z ]', ' ', s.upper())).strip()


def seat(code, name, date):
    """The membership a row belongs to: an ISO code of today or a key of HIST (see SEATS above)."""
    c, n = code.strip().upper(), norm(name)
    if 'CZECHOSLOVAK' in n or c in ('CSK', 'CSHH'):
        return 'CSK'
    if 'GERMAN DEMOCRATIC' in n or c == 'DDR':
        return 'DDR'
    if n in ('DEMOCRATIC YEMEN', 'YEMEN DEMOCRATIC', 'SOUTHERN YEMEN', 'PEOPLE S DEMOCRATIC REPUBLIC OF YEMEN') or c == 'YMD':
        return 'YMD'
    if c in ('YEM', 'YAR'):
        return 'YEM' if date >= YEMEN else 'YAR'
    if 'TANGANYIKA' in n and 'UNITED REPUBLIC' not in n:
        return 'EAT'
    if n == 'ZANZIBAR':
        return 'EAZ'
    if c in ('YUG', 'SCG', 'SRB') or 'YUGOSLAVIA' in n and 'MACEDONIA' not in n:
        return 'SRB' if date >= SERBIA else 'YUG'
    if c in ('CHN', 'TWN'):
        return 'CHN' if date >= ROC_END else 'ROC'
    return CODES.get(c, c)


def check_header(fields, cols, what, extra_ok):
    fields = [f.strip().lstrip('\ufeff') for f in fields or []]
    miss = [c for c in cols['need'] if c not in fields]
    extra = [f for f in fields if f not in cols['need'] and f not in cols['known']]
    if miss or (extra and not extra_ok):
        raise SystemExit(f'{what}: unexpected header.\n  missing: {miss}\n  unknown: {extra}\n  found: {fields}')
    if extra:
        print(f'{what}: columns ignored: {extra}')
    return fields


def clean_title(t):
    t = re.sub(r'\s+', ' ', t or '').strip()
    t = re.sub(r'\s*/\s*(adopted by|by|\[?adopted at)\b.*$', '', t, flags=re.I)
    t = re.sub(r'\s*/\s*(United Nations,? )?(General Assembly|Security Council)\.?$', '', t, flags=re.I)
    t = re.sub(r'\s*[:;]\s*(draft )?resolutions?\s*$', '', t, flags=re.I)
    return t.rstrip(' .:;/')


def res_number(r, body):
    """A/RES/79/1 -> 79/1, A/RES/377(V) -> 377 (V), S/RES/2728 (2024) -> 2728 (2024)."""
    r = re.sub(r'\s+', ' ', r or '').strip()
    r = re.sub(r'^[AS]/RES/', '', r)
    return re.sub(r'(?<=[0-9A-Z])\(', ' (', r)


def num(v):
    v = (v or '').strip()
    return int(float(v)) if re.fullmatch(r'\d+(\.0+)?', v) else None


def read_votes(path, body, extra_ok=False, log=None):
    """{undl_id: vote} from one dataset. log collects what a person should look at."""
    what, votes = ('ga', 'sc')[body], {}
    log = log if log is not None else collections.defaultdict(list)
    names = log['names'] if isinstance(log.get('names'), dict) else log.setdefault('names', {})
    with open(path, newline='', encoding='utf-8-sig') as f:
        rd = csv.DictReader(f)
        rd.fieldnames = check_header(rd.fieldnames, (GA_COLS, SC_COLS)[body], what, extra_ok)
        for r in rd:
            i, d = r['undl_id'].strip(), r['date'].strip()[:10]
            if not i:
                raise SystemExit(f'{what}: row {rd.line_num} without undl_id')
            v = votes.get(i)
            if v is None:
                if not re.fullmatch(r'(19|20)\d\d-\d\d-\d\d', d):
                    raise SystemExit(f'{what}: {i}: date {d!r}')
                v = votes[i] = {'id': i, 'b': body, 'd': d, 'no': res_number(r['resolution'], body), 'dr': r['draft'].strip(), 'm': r['meeting'].strip(),
                                's': (r.get('session') or '').strip(), 't': clean_title(r['description' if body else 'title']), 'ag': clean_title(r.get('agenda')) if body else '',
                                'sub': [q.strip() for q in (r['subjects'] or '').split('|') if q.strip()], 'v': {}, 'veto': [], 'url': r['undl_link'].strip(),
                                'tot': [num(r[k]) for k in ('total_yes', 'total_no', 'total_abstentions', 'total_non_voting')], 'ms': num(r['total_ms'])}
            q = (r['ms_vote'] or '').strip().upper() or 'X'
            if q not in 'YNAX' or len(q) != 1:
                raise SystemExit(f'{what}: {i}: unknown vote {q!r} for {r["ms_name"]}')
            s = seat(r['ms_code'], r['ms_name'], d)
            names.setdefault(s, collections.Counter())[(r['ms_code'].strip(), r['ms_name'].strip())] += 1
            if v['v'].get(s, q) != q:
                raise SystemExit(f'{what}: {i} ({v["no"]}, {d}): two different votes for {s}')
            v['v'][s] = q
    out = {}
    for i, v in votes.items():
        if not set(v['v'].values()) & {'Y', 'N', 'A'}:
            log['without a recorded vote'].append(f'{what} {v["no"]} {v["d"]}')
            continue
        if any(len(q) > 90 for q in v['sub']):
            log['long subject (wrong separator?)'].append(f'{what} {v["no"]}: {v["sub"]}')
        n = [sum(1 for q in v['v'].values() if q == k) for k in 'YNAX']
        if any(a is not None and a != b for a, b in zip(v['tot'], n)):
            log['printed totals differ from the roll call'].append(f'{what} {v["no"]} {v["d"]}: printed {v["tot"]}, roll call {n}')
        else:
            v['tot'] = None
        want = v['ms'] if body == 0 else 11 if v['d'] < '1966-01-01' else 15
        if want and want != len(v['v']):
            log['number of members'].append(f'{what} {v["no"]} {v["d"]}: {len(v["v"])} rows, expected {want}')
        out[i] = v
    return out


class Table(html.parser.HTMLParser):
    """Cells of every table row of a page; links are kept per row."""
    def __init__(self):
        super().__init__()
        self.rows, self.row, self.cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.row = []
        elif tag in ('td', 'th') and self.row is not None:
            self.cell = []
        elif tag == 'br' and self.cell is not None:
            self.cell.append(' ')

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(re.sub(r'\s+', ' ', ''.join(self.cell)).strip())
            self.cell = None
        elif tag == 'tr' and self.row:
            self.rows.append(self.row)
            self.row = None


# the veto lists: our field -> header names accepted (lower case). Neither file could be opened when this was written, so these are to be checked
VETO_COLS = {'date': ['date'], 'draft': ['draft', 'draft resolution', 'draft_resolution', 'draft symbol'], 'meeting': ['written record', 'meeting record', 'meeting', 'record', 'meeting_record'],
             'title': ['agenda item', 'agenda', 'agenda_item', 'topic'],
             'by': ['permanent member casting negative vote', 'vetoing permanent member', 'veto_by', 'vetoed_by', 'permanent member', 'permanent_member', 'vetoing permanent members']}
VETO_WHO = [('REPUBLIC OF CHINA', 'ROC'), ('CHINA', 'CHN'), ('FRANCE', 'FRA'), ('USSR', 'RUS'), ('SOVIET UNION', 'RUS'), ('RUSSIAN FEDERATION', 'RUS'), ('RUSSIA', 'RUS'),
            ('UNITED KINGDOM', 'GBR'), ('UK', 'GBR'), ('UNITED STATES', 'USA'), ('USA', 'USA'), ('US', 'USA')]
MONTHS = {m: i + 1 for i, m in enumerate('january february march april may june july august september october november december'.split())}


def veto_date(s):
    s = s.strip()
    m = re.match(r'(\d{4}-\d\d-\d\d)', s)
    if m:
        return m[1]
    m = re.match(r'(\d{1,2})(?:[-–]\d{1,2})? ([A-Za-z]+)\.? (\d{4})', s)
    k = m and [v for n, v in MONTHS.items() if n.startswith(m[2].lower())]
    if not k:
        raise SystemExit(f'vetoes: date {s!r}')
    return f'{int(m[3]):04d}-{k[0]:02d}-{int(m[1]):02d}'


def veto_who(s, date):
    n, got = ' ' + norm(s) + ' ', []
    for w, c in VETO_WHO:
        if f' {w} ' in n:
            n = n.replace(f' {w} ', ' ')
            c = seat('CHN', '', date) if c in ('CHN', 'ROC') else c
            if c not in got:
                got.append(c)
    left = re.sub(r'\b(AND|OF|AMERICA|THE|NORTHERN IRELAND|GREAT BRITAIN)\b', '', n).strip()
    if not got or left:
        raise SystemExit(f'vetoes: cannot read the vetoing members in {s!r} ({date})')
    return got


def on_council(council, d):
    """Who sat on the Council that day: everybody with a vote in its resolutions of the same calendar year (terms run from January to December),
    less the seats that began or ended within the year (China 1971, Yemen 1990)."""
    return {s for s in council.get(d[:4], ()) if seat({'ROC': 'CHN', 'YAR': 'YEM'}.get(s, s), '', d) == s and not (s == 'YMD' and d >= YEMEN)}


def read_vetoes(path, council):
    """Vetoed drafts. The lists name only the permanent members that voted against, so everybody else on the Council is '?' (no information)."""
    if path.suffix == '.csv':
        with open(path, newline='', encoding='utf-8-sig') as f:
            rows = list(csv.reader(f))
    else:
        t = Table()
        t.feed(path.read_text(encoding='utf-8', errors='replace'))
        rows = t.rows
    head = next((i for i, r in enumerate(rows) if 'date' in [c.lower() for c in r]), None)
    if head is None:
        raise SystemExit(f'vetoes: no header row with "Date" in {path.name}')
    cols = [c.lower().strip() for c in rows[head]]
    ix = {}
    for k, al in VETO_COLS.items():
        hit = [i for i, c in enumerate(cols) if c in al]
        if len(hit) != 1:
            raise SystemExit(f'vetoes: column for {k!r} not found once in {cols}')
        ix[k] = hit[0]
    by = {}
    for r in rows[head + 1:]:
        if len(r) < len(cols) or not r[ix['date']]:
            continue
        d, dr = veto_date(r[ix['date']]), r[ix['draft']]
        key = (d, dr, r[ix['meeting']])
        v = by.get(key)
        if v is None:
            v = by[key] = {'id': 'V' + re.sub(r'[^A-Za-z0-9]+', '-', f'{d}-{dr}').strip('-'), 'b': 1, 'd': d, 'no': '', 'dr': dr, 'm': r[ix['meeting']], 's': '',
                           't': clean_title(r[ix['title']]), 'ag': '', 'sub': [], 'v': {s: '?' for s in on_council(council, d)}, 'veto': [], 'url': VETO_LINK, 'tot': None}
        for s in veto_who(r[ix['by']], d):   # one row per veto, or per draft with every name: both work
            v['v'][s] = 'N'
            if s not in v['veto']:
                v['veto'].append(s)
    seen = collections.Counter(v['id'] for v in by.values())
    out = {}
    for v in by.values():
        if seen[v['id']] > 1:
            v['id'] += '-' + re.sub(r'[^A-Za-z0-9]+', '-', v['m'])
        while v['id'] in out:   # several votes on one draft in one meeting (paragraph by paragraph)
            v['id'] += 'x'
        out[v['id']] = v
    return out


VETO_LINK = 'https://www.un.org/depts/dhl/resguide/scact_veto_table_en.htm'
LINK = 'https://digitallibrary.un.org/record/'


def pack(votes, site_names):
    """The output files as {name: text}. site_names: {ISO code: name on the map}."""
    seats = set().union(*(v['v'] for v in votes))
    bad = sorted(s for s in seats if s not in site_names and s not in HIST and s not in OFF_MAP)
    if bad:
        raise SystemExit(f'country codes that are not on the map and not in HIST or OFF_MAP: {bad} (see report.txt; add them to CODES, HIST or seat())')
    order = sorted((s for s in seats if s in site_names), key=lambda s: site_names[s]) + sorted(s for s in seats if s not in site_names)
    ix = {s: i for i, s in enumerate(order)}
    key = lambda v: (v['d'], v['b'], [int(x) for x in re.findall(r'\d+', v['no'] or v['dr'])][:6], v['id'])
    votes = sorted(votes, key=key)
    count = lambda k: [q for q, _ in collections.Counter(q for v in votes for q in k(v)).most_common()]
    subjects, agendas = count(lambda v: v['sub']), count(lambda v: [v['ag']] if v['ag'] else [])
    si, ai = {s: i for i, s in enumerate(subjects)}, {s: i for i, s in enumerate(agendas)}
    files, chunks, cur, rows = {}, [], [], []
    js = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'))

    def flush():
        name = f'v{len(chunks):02d}.json'
        chunks.append([name, cur[0]['d'], cur[-1]['d'], len(cur)])
        files[name] = '{\n' + ',\n'.join(f'{js(v["id"])}:{js("".join(v["v"].get(s, "-") for s in order))}' for v in cur) + '\n}\n'
        cur.clear()
    for v in votes:
        if len(cur) >= PER_FILE and v['d'][:4] != cur[-1]['d'][:4]:
            flush()
        cur.append(v)
        link = 0 if v['url'].rstrip('/') == LINK + v['id'] else v['url'] or 0
        rows.append(js([v['id'], v['b'], v['d'], v['no'], v['dr'], v['m'], v['s'], v['t'], ai.get(v['ag'], -1), [sum(q == k for q in v['v'].values()) for k in 'YNAX'],
                        [si[q] for q in v['sub']], [ix[s] for s in v['veto']] or 0, v['tot'] or 0, link]))
    flush()
    files['index.json'] = '[\n' + ',\n'.join(reversed(rows)) + '\n]\n'
    last = lambda b: max((v['d'] for v in votes if v['b'] == b), default=None)
    vet = [v['d'] for v in votes if v['veto']]
    files['meta.json'] = js({'built': datetime.date.today().isoformat(), 'through': [last(0), max((v['d'] for v in votes if v['b'] and v['no']), default=None)],
                             'n': [sum(v['b'] == b for v in votes) for b in (0, 1)], 'vetoes': {'n': len(vet), 'through': max(vet)} if vet else None,
                             'members': [[site_names[s], site_names[s]] if s in site_names else [None, {**HIST, **OFF_MAP}[s]] for s in order],
                             'was': {n: w for n, w in WAS.items() if n in {site_names.get(s) for s in seats}}, 'vetoers': [ix[s] for s in VETOERS if s in ix],
                             'subjects': subjects, 'agendas': agendas, 'chunks': chunks}) + '\n'
    if len(files) > MAX_FILES:
        raise SystemExit(f'{len(files)} files, at most {MAX_FILES}: raise PER_FILE')
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--raw', type=pathlib.Path, default=RAW)
    ap.add_argument('--out', type=pathlib.Path, default=OUT)
    ap.add_argument('--no-vetoes', action='store_true', help='build without vetoed drafts (the page then says they are not included)')
    ap.add_argument('--allow-extra', action='store_true')
    a = ap.parse_args()
    csv.field_size_limit(1 << 24)
    log = collections.defaultdict(list)
    ga, sc = read_votes(a.raw / 'ga.csv', 0, a.allow_extra, log), read_votes(a.raw / 'sc.csv', 1, a.allow_extra, log)
    council = collections.defaultdict(set)
    for v in sc.values():
        council[v['d'][:4]] |= set(v['v'])
        # a draft that got a permanent member's No: only if the Library starts to publish them
        if not v['no']:
            v['veto'] = [s for s, q in v['v'].items() if q == 'N' and s in VETOERS]
    votes = [*ga.values(), *sc.values()]
    if not a.no_vetoes:
        src = next((p for p in (a.raw / 'vetoes.csv', a.raw / 'vetoes.htm') if p.exists()), None)
        if not src:
            raise SystemExit('no vetoes.csv or vetoes.htm in the raw folder (see fetch.py); --no-vetoes builds without them')
        have = {v['dr'] for v in sc.values() if v['veto']}
        vetoes = [v for v in read_vetoes(src, council).values() if v['dr'] not in have]
        for v in vetoes:
            if len(v['v']) not in (11, 15):
                log['Council members in the year of a veto'].append(f'{v["dr"]} {v["d"]}: {len(v["v"])}')
        votes += vetoes
    eco = json.loads((ROOT / 'site/data/economy.json').read_text())['countries']
    site_names = {c['iso3']: n for n, c in eco.items() if c.get('iso3')}
    names = log.pop('names')
    lines = [f'{s}  ' + '; '.join(f'{c} {n!r} x{k}' for (c, n), k in q.most_common()) for s, q in sorted(names.items())]
    for k, L in log.items():
        print(f'{k}: {len(L)}')
        lines += ['', f'## {k}: {len(L)}'] + L
    (a.raw / 'report.txt').write_text('\n'.join(lines) + '\n')
    files = pack(votes, site_names)
    a.out.mkdir(parents=True, exist_ok=True)
    for p in a.out.glob('*.json'):
        if p.name not in files:
            p.unlink()
    for n, t in files.items():
        (a.out / n).write_text(t, encoding='utf-8')
    print(f'{len(ga)} General Assembly and {len(votes) - len(ga)} Security Council votes in {len(files)} files -> {a.out}; read {a.raw / "report.txt"}')


if __name__ == '__main__':
    sys.exit(main())
