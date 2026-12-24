"""Election calendar status for ATLAS's monthly refresh.

Usage: python3 calendar_status.py <election-calendar.json> [elections-index.json] [--today YYYY-MM-DD] [--json]

For every country and election it reports one of:
  UPDATE_MAP        a newer certified election than the results map shows -> rebuild that country's results map
  REFRESH_POLITICS  held and certified within the last ~75 days -> update seats, government/opposition, leaders
  AWAIT_CERT        held recently, certification not recorded and not yet overdue -> check; don't apply seats yet
  (an election older than 2x its usual certification lag, min 45 days, is assumed certified)
  CHECK_RESULT  the scheduled date has passed but the calendar has no record of the vote -> look up what happened
  SOON          next election within 60 days -> watch
  OK            nothing to do
Indirect votes (direct: false) count as final on the day they are held and never ask for a map update. Referendums and promised
transitions only have a next date: they show up as SOON and CHECK_RESULT. A vote with no known date (status unknown) stays OK.
"""
import json, sys, datetime
args = [a for a in sys.argv[1:] if not a.startswith('--')]
cal = json.load(open(args[0]))
idx = json.load(open(args[1])) if len(args) > 1 else {}
today = datetime.date.today()
if '--today' in sys.argv: today = datetime.date.fromisoformat(sys.argv[sys.argv.index('--today') + 1])
D = lambda s: datetime.date.fromisoformat(s[:10]) if s and len(s) >= 10 and s[4] == '-' else None
MAP_KEY = {'legislative': 'legislative', 'upper house': 'senate', 'presidential': 'presidential', 'governor': 'presidential'}
rows = []
for country, c in sorted(cal['countries'].items()):
    shown = idx.get(country, {})
    for e in c.get('elections', []):
        last, nxt = e.get('last') or {}, e.get('next') or {}
        ld, lc, nd = D(last.get('date')), D(last.get('certified')), D(nxt.get('date')) or D(nxt.get('latest'))
        direct = e.get('direct') is not False
        kind = MAP_KEY.get(e['type']) if direct else None  # the results map only shows direct votes
        shown_date = D((shown.get(kind) or {}).get('date')) if kind else None
        state, why = 'OK', ''
        lag = e.get('cert_lag_days') or 30
        assumed = direct and ld and not lc and (today - ld).days > max(2 * lag, 45)
        if not direct and ld and not lc: lc = ld  # an indirect vote is final on the day
        certified = lc or (ld + datetime.timedelta(days=max(2 * lag, 45)) if assumed else None)
        if nd and nd <= today:
            state, why = 'CHECK_RESULT', f"next was due {nd}: find out what happened and move it to last"
        elif ld and not lc and not assumed:
            state, why = 'AWAIT_CERT', f"held {ld}; certification usually ~{lag} days: check if official results are out"
        elif kind and shown_date and ld and (ld - shown_date).days > 60 and certified and certified <= today:
            state, why = 'UPDATE_MAP', f"results map shows {shown_date}; certified {ld} results{' (certification date assumed)' if assumed else ''}"
        elif ld and certified and 0 <= (today - certified).days <= 75 and (today - ld).days <= 150:
            state, why = 'REFRESH_POLITICS', f"held {ld}, certified {'~' if assumed else ''}{certified}: update seats, sides, leaders"
        elif nd and (nd - today).days <= 60:
            state, why = 'SOON', f"next on {nd}"
        rows.append({'country': country, 'type': e['type'], 'body': e.get('body'), 'state': state, 'why': why,
                     'last': last.get('date'), 'certified': last.get('certified'), 'next': nxt.get('date') or nxt.get('latest')})
if '--json' in sys.argv:
    print(json.dumps([r for r in rows if r['state'] != 'OK'], ensure_ascii=False, indent=1))
else:
    for st in ('UPDATE_MAP', 'REFRESH_POLITICS', 'AWAIT_CERT', 'CHECK_RESULT', 'SOON'):
        sel = [r for r in rows if r['state'] == st]
        print(f'== {st} ({len(sel)})')
        for r in sel: print(f"  {r['country']} · {r['type']} ({r['body']}): {r['why']}")
