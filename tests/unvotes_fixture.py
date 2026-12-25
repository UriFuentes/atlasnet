"""MADE-UP votes for the UN votes tests, in the format of the UN Digital Library's CSV files. None of these titles, numbers, dates or votes is real."""
import csv
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
GA = 'undl_id,ms_code,ms_name,ms_vote,date,session,resolution,draft,committee_report,meeting,title,agenda_title,subjects,vote_note,total_yes,total_no,total_abstentions,total_non_voting,total_ms,undl_link'.split(',')
SC = 'undl_id,ms_code,ms_name,permanent_member,ms_vote,date,resolution,draft,meeting,description,agenda,subjects,vote_note,modality,total_yes,total_no,total_abstentions,total_non_voting,total_ms,undl_link'.split(',')
NOT_MEMBERS = {'Puerto Rico', 'Greenland', 'Taiwan', 'Western Sahara', 'Vatican', 'Palestine', 'Kosovo', 'Niue', 'Cook Islands', 'Antarctica'}
P5 = ['CHN', 'FRA', 'RUS', 'GBR', 'USA']
E10 = ['BRA', 'JPN', 'IND', 'KEN', 'GAB', 'GHA', 'NOR', 'IRL', 'MEX', 'ALB']


def members():
    """ISO code -> name of the 193 members: every coded country on the map that is not a territory."""
    eco = json.loads((ROOT / 'site/data/economy.json').read_text())['countries']
    terr = json.loads((ROOT / 'site/data/alliances.json').read_text())['territories']
    return {**{c['iso3']: n for n, c in eco.items() if c.get('iso3') and n not in terr and n not in NOT_MEMBERS}, 'TUV': 'Tuvalu'}


def ga(i, date, no, title, votes, names, subjects='TEST SUBJECT', default='Y', draft=None, **kw):
    v = {c: votes.get(c, default) for c in names}
    tot = [sum(q == k for q in v.values()) for k in 'YNA'] + [sum(q in 'X' or not q for q in v.values())]
    r = dict(undl_id=i, date=date, session=no.split('/')[0], resolution='A/RES/' + no, draft=draft or 'A/TEST/L.' + str(i), committee_report='', meeting='A/TEST/PV.1',
             title=title + ' : resolution / adopted by the General Assembly', agenda_title='TEST ITEM', subjects=subjects, vote_note='RECORDED', total_yes=tot[0], total_no=tot[1],
             total_abstentions=tot[2], total_non_voting=tot[3], total_ms=len(v), undl_link=f'https://digitallibrary.un.org/record/{i}', **kw)
    return [dict(r, ms_code=c, ms_name=names[c].upper(), ms_vote=q) for c, q in v.items()]


def sc(i, date, no, title, votes, members_, names, **kw):
    v = {c: votes.get(c, 'Y') for c in members_}
    r = dict(undl_id=i, date=date, resolution=f'S/RES/{no} ({date[:4]})', draft=f'S/{date[:4]}/{i}', meeting='S/PV.' + str(i), description=title, agenda='TEST AGENDA', subjects='TEST COUNCIL SUBJECT',
             vote_note='', modality='', total_yes=sum(q == 'Y' for q in v.values()), total_no=sum(q == 'N' for q in v.values()), total_abstentions=sum(q == 'A' for q in v.values()),
             total_non_voting=sum(q == 'X' for q in v.values()), total_ms=len(v), undl_link=f'https://digitallibrary.un.org/record/{i}', **kw)
    return [dict(r, ms_code=c, ms_name=names.get(c, c).upper(), permanent_member=str(c in P5), ms_vote=q) for c, q in v.items()]


def rows():
    N = members()
    old = {c: N[c] for c in ['USA', 'GBR', 'FRA', 'EGY', 'IND', 'BRA', 'BLR', 'UKR']}
    hist = {**old, 'SUN': 'USSR', 'YUG': 'Yugoslavia', 'CSK': 'Czechoslovakia', 'YEM': 'Yemen', 'CHN': 'China'}
    G = [*ga(101, '2024-12-12', '99/1', 'Made-up vote on the colour of maps', {'USA': 'N', 'ISR': 'N', 'IND': 'A', 'BRA': 'X', 'KEN': ''}, N, 'MAPS|CÔTE TEST'),
         *ga(102, '2024-12-12', '99/2', 'Made-up vote on globes', {'USA': 'N', 'FRA': 'A'}, N, 'GLOBES|MAPS'),
         *ga(103, '2024-12-12', '99/10', 'Made-up vote on tests', {'CHN': 'N', 'RUS': 'N', 'IND': 'A'}, N, 'TESTING'),
         *ga(104, '2024-11-05', '99/3', 'Made-up vote on lighthouses', {'USA': 'A'}, N, 'LIGHTHOUSES'),
         *ga(105, '2023-10-02', '98/4', 'Made-up vote on calendars', {'USA': 'N', 'RUS': 'N', 'CHN': 'N'}, N, 'CALENDARS'),
         *ga(106, '1970-11-20', '25/7(XXV)', 'Made-up old vote', {'SUN': 'N', 'YUG': 'A', 'YEM': 'X', 'CHN': 'N'}, hist, 'HISTORY')]
    none = ga(107, '2024-12-12', '99/11', 'Made-up text without a vote', {}, N, default='')
    for r in none:
        r['total_yes'] = r['total_no'] = r['total_abstentions'] = ''
    C = [*sc(201, '2024-12-18', 9001, 'Made-up Council vote on radios', {'RUS': 'A', 'CHN': 'A'}, P5 + E10, N),
         *sc(202, '2024-06-10', 9002, 'Made-up Council vote on tides', {'RUS': 'A'}, P5 + E10, N),
         *sc(203, '1971-02-01', 9003, 'Made-up old Council vote', {'CHN': 'A'}, P5 + E10, {**N, 'RUS': 'USSR'}),
         *sc(204, '1971-12-01', 9004, 'Made-up later Council vote', {}, P5 + E10, {**N, 'RUS': 'USSR'})]
    return G + none, C


VETOES = '''<html><body><h1>MADE-UP veto list for tests</h1><table>
<tr><th>Date</th><th>Draft</th><th>Written Record</th><th>Agenda Item</th><th>Permanent Member Casting Negative Vote</th></tr>
<tr><td>20 December 2024</td><td>S/2024/TEST1</td><td>S/PV.TEST1</td><td>Made-up vetoed draft on kites</td><td>China<br>Russian Federation</td></tr>
<tr><td>3 June 1971</td><td>S/TEST2</td><td>S/PV.TEST2</td><td>Made-up vetoed draft of 1971</td><td>USSR</td></tr>
</table></body></html>'''


def write_raw(folder):
    folder.mkdir(parents=True, exist_ok=True)
    G, C = rows()
    for name, cols, R in (('ga', GA, G), ('sc', SC, C)):
        with open(folder / f'{name}.csv', 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, cols)
            w.writeheader()
            w.writerows(R)
    (folder / 'vetoes.htm').write_text(VETOES)


def build(tmp, *args, raw=None):
    """Runs the real build over the made-up files; returns the output folder."""
    raw = raw or tmp / 'raw'
    if not (raw / 'ga.csv').exists():
        write_raw(raw)
    shutil.rmtree(tmp / 'out', ignore_errors=True)
    r = subprocess.run([sys.executable, str(ROOT / 'pipelines/unvotes/build.py'), '--raw', str(raw), '--out', str(tmp / 'out'), *args], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stdout + r.stderr)
    return tmp / 'out'
