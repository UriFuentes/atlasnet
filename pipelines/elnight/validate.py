"""Checks an Election Night document (artifact database, news_meta/elnight) before it is written. Standard library only; also
shipped as the artifact's tools/elnight/validate.py, so every file is an argument.

Usage: python3 validate.py <elnight.json> --countries <country-names.json> [--calendar <election-calendar.json>]
                           [--day <news day .json> ...] [--prev <the document now in the database>] [--now 2026-12-27T23:30:00Z]
Prints ERROR and WARN lines. Exit code 0 = may be written, 1 = errors (do not write it), 2 = a file could not be read.

The document. Leave a figure out (or null) when no source gives it; never compute it, never write 0 for "unknown".
{ "v": 1, "updated": time,
  "elections": [{                      one per country and voting day; at most 12
    "id": "SRB-2026-12-27",            <iso3>-<first voting day>, never changes
    "country", "iso3", "title"?,       country = a name from country-names.json
    "changed": time,                   last material change: status, round, first figures, reported outcome, certification, new claim
    "until": date,                     last day it is shown: at most 10 days after `changed` (or after a pending runoff)
    "votes": [{                        one per office or chamber voted on that day
      "id": "SRB-presidential-2026-12-27",   <iso3>-<type, spaces as dashes>-<the calendar's date>
      "type", "body", "dates": [date], type as in election-calendar.json; dates = every voting day so far
      "status": voting | counting | provisional | certified | disputed,
      "round"?, "system"?,             round = 1, 2 when there are rounds
      "total"?, "up"?, "majority"?,    seats in the whole chamber; seats up in this vote if fewer; seats needed for a majority
      "counts"?: [{                    one per publisher and round, newest figures only
        "kind": official | media | claim,    election authority | news agency's count or its quote of the authority | what one side says it won
        "by", "source": {name, url}, "asOf": time, "round"?, "certified"?: true,
        "counted"?, "countedOf"?,      % counted, and of what ("polling stations", "votes")
        "turnout"?, "results"?: [{"name", "short"?, "party"?, "pct"?, "votes"?, "seats"?, "color"?}] }],
      "outcomes"?: [{"text", "by", "source", "time"?}],    who says what about the result
      "runoff"?: {"date"?, "text"?, "source"} }],          only while it is still to come
    "stake"?: [{"text", "source"}], "updates"?: [{"time", "text", "source"}], "stories"?: [{"date", "id"}] }] }
time = ISO 8601 with a zone (2026-12-27T21:40:00Z); date = YYYY-MM-DD."""
import argparse
import datetime
import json
import re
import sys

TYPES = ('legislative', 'upper house', 'presidential', 'governor', 'referendum', 'transition', 'other body')
STATUS = ('voting', 'counting', 'provisional', 'certified', 'disputed')
RANK = {s: i for i, s in enumerate(('voting', 'counting', 'provisional', 'disputed', 'certified'))}
KEYS = {
    'doc': ({'v', 'updated', 'elections'}, set()),
    'election': ({'id', 'country', 'iso3', 'changed', 'until', 'votes'}, {'title', 'stake', 'updates', 'stories'}),
    'vote': ({'id', 'type', 'body', 'dates', 'status'}, {'round', 'system', 'total', 'up', 'majority', 'counts', 'outcomes', 'runoff'}),
    'count': ({'kind', 'by', 'source', 'asOf'}, {'round', 'certified', 'counted', 'countedOf', 'turnout', 'results'}),
    'result': ({'name'}, {'short', 'party', 'pct', 'votes', 'seats', 'color'}),
    'outcome': ({'text', 'by', 'source'}, {'time'}),
    'runoff': ({'source'}, {'date', 'text'}),
    'stake': ({'text', 'source'}, set()),
    'update': ({'time', 'text', 'source'}, set()),
    'story': ({'date', 'id'}, set()),
    'source': ({'name', 'url'}, set()),
}
LIMIT = {'elections': 12, 'votes': 8, 'counts': 8, 'results': 40, 'outcomes': 4, 'stake': 6, 'updates': 8, 'stories': 8}
TEXT = {'text': 600, 'title': 120, 'body': 100, 'system': 300, 'name': 120, 'short': 40, 'party': 120, 'by': 120, 'countedOf': 60, 'id': 120}
NOT_A_COUNT = re.compile(r'exit poll|projection|projected|forecast|opinion poll|quick count|estimate', re.I)
MARKUP = re.compile(r'<[a-z/!]|&#|javascript:', re.I)
MAX_BYTES = 100_000


def to_date(s):
    if not isinstance(s, str) or not re.fullmatch(r'\d{4}-\d\d-\d\d', s):
        return None
    try:
        return datetime.date.fromisoformat(s)
    except ValueError:
        return None


def to_time(s):
    if not isinstance(s, str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:\d\d)', s):
        return None
    try:
        return datetime.datetime.fromisoformat(re.sub(r'\.\d+', '', s).replace('Z', '+00:00'))
    except ValueError:
        return None


def number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float('inf')


class Check:
    def __init__(self, countries, calendar=None, days=None, prev=None, now=None):
        self.err, self.warn = [], []
        self.countries = set(countries)
        self.cal = (calendar or {}).get('countries') or {}
        self.days = {d['date']: {s.get('id') for s in d.get('stories', [])} for d in days or [] if isinstance(d, dict) and 'date' in d}
        self.prev = prev or {}
        self.now = now or datetime.datetime.now(datetime.timezone.utc)

    def e(self, at, msg):
        self.err.append(f'{at}: {msg}')

    def w(self, at, msg):
        self.warn.append(f'{at}: {msg}')

    # ----- shapes -----
    def obj(self, o, kind, at):
        """known fields only, required ones present, texts plain and not too long; True when the rest can be checked"""
        if not isinstance(o, dict):
            self.e(at, 'must be an object')
            return False
        need, may = KEYS[kind]
        for k in sorted(need - o.keys()):
            self.e(at, f'missing "{k}"')
        for k in sorted(o.keys() - need - may):
            self.e(at, f'unknown field "{k}"')
        for k, n in TEXT.items():
            v = o.get(k)
            if k not in need | may or v is None and k in may:
                continue
            if k in o and (not isinstance(v, str) or not v.strip()):
                self.e(at, f'"{k}" must be a text')
            elif k in o and len(v) > n:
                self.e(at, f'"{k}" is longer than {n} characters')
            elif k in o and MARKUP.search(v):
                self.e(at, f'"{k}" holds markup')
        return need <= o.keys()

    def items(self, o, key, kind, at):
        v = o.get(key)
        if v is None:
            return []
        if not isinstance(v, list):
            self.e(at, f'"{key}" must be a list')
            return []
        if len(v) > LIMIT[key]:
            self.e(at, f'more than {LIMIT[key]} {key}')
        return [(x, f'{at} {key}[{i}]') for i, x in enumerate(v) if self.obj(x, kind, f'{at} {key}[{i}]')]

    def source(self, o, at):
        s = o.get('source')
        if self.obj(s, 'source', at + ' source') and not (isinstance(s['url'], str) and re.fullmatch(r'https?://[^\s"\'<>`\\]+', s['url'])):
            self.e(at, 'source url must be an http(s) address')

    def when(self, o, key, at):
        t = to_time(o.get(key))
        if t is None:
            self.e(at, f'"{key}" must be a time with a zone, like 2026-12-27T21:40:00Z')
        elif t > self.now + datetime.timedelta(minutes=10):
            self.e(at, f'"{key}" is in the future')
        return t

    def figure(self, o, key, at, hi, whole=False):
        v = o.get(key)
        if v is None:
            return None
        if not number(v) or whole and not isinstance(v, int) or not 0 <= v <= hi:
            self.e(at, f'"{key}" must be a {"whole " if whole else ""}number from 0 to {hi} (leave it out when unknown)')
            return None
        return v

    # ----- the document -----
    def run(self, doc):
        if not self.obj(doc, 'doc', 'document'):
            return self
        if doc['v'] != 1:
            self.e('document', '"v" must be 1')
        self.when(doc, 'updated', 'document')
        if len(json.dumps(doc, ensure_ascii=False).encode()) > MAX_BYTES:
            self.e('document', f'larger than {MAX_BYTES} bytes')
        ids = set()
        for x, at in self.items(doc, 'elections', 'election', 'document'):
            at = str(x['id'])
            if x['id'] in ids:
                self.e(at, 'id used twice')
            ids.add(x['id'])
            self.election(x, at)
        for p in self.prev.get('elections') or []:
            until = to_date(p.get('until'))
            if p.get('id') not in ids and until and until >= self.now.date():
                self.w(str(p.get('id')), f'is in the database until {until} but missing here: remove an entry only after its "until"')
        return self

    def election(self, x, at):
        iso, today = x['iso3'], self.now.date()
        if x['country'] not in self.countries:
            self.e(at, f'"{x["country"]}" is not a name in country-names.json')
        c = self.cal.get(x['country'])
        if c and c.get('iso3') != iso:
            self.e(at, f'iso3 should be {c.get("iso3")}')
        votes = self.items(x, 'votes', 'vote', at)
        if not votes:
            self.e(at, 'no votes')
        old = next((p for p in self.prev.get('elections') or [] if p.get('id') == x['id']), None)
        first, pending = [], []
        for v, vat in votes:
            vat = f'{at} {v["type"]}'
            days = self.vote(v, vat, iso, c, next((o for o in (old or {}).get('votes') or [] if o.get('id') == v['id']), None))
            first += days[:1]
            r = to_date((v.get('runoff') or {}).get('date')) if isinstance(v.get('runoff'), dict) else None
            if r:
                pending.append(r)
        if len({v['id'] for v, _ in votes}) < len(votes):
            self.e(at, 'two votes share an id')
        if first and x['id'] != f'{iso}-{min(first)}':
            self.e(at, f'id should be {iso}-{min(first)}')
        changed, until = self.when(x, 'changed', at), to_date(x['until'])
        if until is None:
            self.e(at, '"until" must be a date')
        elif until < today:
            self.e(at, f'"until" {until} has passed: remove the entry')
        elif changed and until > max([changed.date(), *pending]) + datetime.timedelta(days=10):
            self.e(at, '"until" is more than 10 days after the last material change (or the pending runoff)')
        for o, oat in self.items(x, 'stake', 'stake', at):
            self.source(o, oat)
        for o, oat in self.items(x, 'updates', 'update', at):
            self.source(o, oat)
            self.when(o, 'time', oat)
        for o, oat in self.items(x, 'stories', 'story', at):
            if not to_date(o['date']):
                self.e(oat, '"date" must be a date')
            elif o['date'] in self.days and o['id'] not in self.days[o['date']]:
                self.e(oat, f'no story "{o["id"]}" on {o["date"]}')

    def vote(self, v, at, iso, c, old):
        kind, status = v['type'], v['status']
        if kind not in TYPES:
            self.e(at, f'unknown type "{kind}"')
        if status not in STATUS:
            self.e(at, f'unknown status "{status}"')
        days = [to_date(d) for d in v['dates']] if isinstance(v['dates'], list) else []
        if not days or None in days:
            self.e(at, '"dates" must be a list of dates')
            days = [d for d in days if d]
        elif days != sorted(days):
            self.e(at, '"dates" must be in order')
        if days and days[0] > self.now.date() + datetime.timedelta(days=1):
            self.e(at, 'the vote has not started: coming votes are shown from the election calendar')
        slug = str(kind).replace(' ', '-')
        if not re.fullmatch(rf'{re.escape(str(iso))}-{re.escape(slug)}-\d{{4}}-\d\d-\d\d', str(v['id'])):
            self.e(at, f'id should look like {iso}-{slug}-YYYY-MM-DD')
        elif self.cal:
            known = {(e.get('next') or {}).get(k) for e in (c or {}).get('elections') or [] if e.get('type') == kind for k in ('date', 'latest')} | \
                    {(e.get('last') or {}).get('date') for e in (c or {}).get('elections') or [] if e.get('type') == kind}
            if v['id'][-10:] not in known:
                self.w(at, f'no {kind} vote on {v["id"][-10:]} in the election calendar')
        rnd = self.figure(v, 'round', at, 5, True)
        total, up = self.figure(v, 'total', at, 4000, True), self.figure(v, 'up', at, 4000, True)
        maj = self.figure(v, 'majority', at, 4000, True)
        if total and up and up > total or total and maj and maj > total:
            self.e(at, '"up" and "majority" cannot be larger than "total"')
        counts = [self.count(k, kat, days, rnd, up or total) for k, kat in self.items(v, 'counts', 'count', at)]
        outcomes = self.items(v, 'outcomes', 'outcome', at)
        for o, oat in outcomes:
            self.source(o, oat)
            if o.get('time') is not None:
                self.when(o, 'time', oat)
        seen = [(k['kind'], k['by'], k.get('round')) for k in counts]
        if len(set(seen)) < len(seen):
            self.e(at, 'two counts from the same publisher for the same round: keep the newest')
        claims = [k for k in counts if k['kind'] == 'claim']
        latest = [k for k in counts if not rnd or k.get('round') in (None, rnd)]
        if status == 'voting' and latest:
            self.e(at, 'status "voting" but there are counts')
        if status in ('counting', 'provisional') and not latest and not outcomes:
            self.e(at, f'status "{status}" needs a count or a reported outcome')
        if status == 'certified' and not any(k.get('certified') is True for k in latest) and not outcomes:
            self.e(at, 'status "certified" needs a certified official count or the authority\'s statement as an outcome')
        if status != 'certified' and any(k.get('certified') is True for k in latest):
            self.e(at, 'a certified count of the current round needs status "certified"')
        if claims and status != 'disputed':
            self.e(at, 'counts of kind "claim" need status "disputed"')
        if status == 'disputed' and not claims and len(outcomes) < 2:
            self.e(at, 'status "disputed" needs the claims, or the statements of both sides as outcomes')
        if status == 'disputed' and len({o['by'] for o in claims} | {o['by'] for o, _ in outcomes} | {k['by'] for k in counts}) < 2:
            self.w(at, 'disputed, but only one side is given')
        r = v.get('runoff')
        if r is not None and self.obj(r, 'runoff', at + ' runoff'):
            self.source(r, at + ' runoff')
            d = to_date(r.get('date'))
            if r.get('date') is not None and not d:
                self.e(at, 'runoff "date" must be a date')
            if d and days and d <= days[-1]:
                self.e(at, 'the runoff is not after the last voting day: once held, add its day to "dates", set "round" and drop "runoff"')
        if old:
            if RANK.get(status, 0) < RANK.get(old.get('status'), 0) and rnd == old.get('round'):
                self.w(at, f'status goes back from "{old.get("status")}" to "{status}"')
            for k in counts:
                for q in old.get('counts') or []:
                    a, b = to_time(k.get('asOf')), to_time(q.get('asOf'))
                    if (k['kind'], k['by'], k.get('round')) == (q.get('kind'), q.get('by'), q.get('round')) and a and b and a < b:
                        self.e(at, f'figures by {k["by"]} are older ({a}) than the ones in the database ({b})')
        return days

    def count(self, k, at, days, rnd, seats):
        self.source(k, at)
        t = self.when(k, 'asOf', at)
        if t and days and t.date() < days[0] - datetime.timedelta(days=1):
            self.e(at, '"asOf" is before the vote')
        if k['kind'] not in ('official', 'media', 'claim'):
            self.e(at, f'unknown kind "{k["kind"]}"')
        if k.get('certified') not in (None, True, False) or k.get('certified') and k['kind'] != 'official':
            self.e(at, '"certified" is true or left out, and only for official counts')
        if NOT_A_COUNT.search(' '.join(str(x) for x in (k['by'], k.get('countedOf'), (k.get('source') or {}).get('name') if isinstance(k.get('source'), dict) else ''))):
            self.e(at, 'exit polls, projections and estimates are not counts')
        r = self.figure(k, 'round', at, 5, True)
        if r and rnd and r > rnd:
            self.e(at, 'count of a later round than the vote\'s "round"')
        self.figure(k, 'counted', at, 100)
        self.figure(k, 'turnout', at, 100)
        rows = self.items(k, 'results', 'result', at)
        names = [x['name'] for x, _ in rows]
        if len(set(names)) < len(names):
            self.e(at, 'a name is listed twice')
        P, V, S = ([(x, self.figure(x, key, xat, hi, whole)) for x, xat in rows] for key, hi, whole in
                   (('pct', 100, False), ('votes', 2_000_000_000, True), ('seats', 4000, True)))
        for x, xat in rows:
            if x.get('color') is not None and not re.fullmatch(r'#[0-9a-fA-F]{6}', str(x['color'])):
                self.e(xat, '"color" must be an official #rrggbb colour (leave it out otherwise)')
            if all(x.get(q) is None for q in ('pct', 'votes', 'seats')):
                self.e(xat, f'no figure for {x["name"]}')
        p, votes, s = ([b for _, b in q if b is not None] for q in (P, V, S))
        if sum(p) > 100.6:
            self.e(at, f'shares add up to {sum(p):.1f}%')
        for q, lab in ((p, 'share'), (votes, 'vote'), (s, 'seat')):
            if q and not any(q):
                self.e(at, f'every {lab} figure is 0: leave unknown figures out')
        if seats and sum(s) > seats:
            self.e(at, f'{sum(s)} seats given, only {seats} exist')
        if len(votes) == len(rows) == len(p) and sum(votes) and sum(p) > 97:
            for x, _ in rows:
                if abs(100 * x['votes'] / sum(votes) - x['pct']) > 3:
                    self.w(at, f'share and votes of {x["name"]} do not agree')
        return k


def check(doc, countries, **kw):
    c = Check(countries, **kw)
    try:
        c.run(doc)
    except (TypeError, AttributeError, KeyError, ValueError) as x:  # a value of the wrong kind deep inside
        c.err.append(f'document: malformed ({type(x).__name__}: {x})')
    return c.err, c.warn


def main(argv=None):
    a = argparse.ArgumentParser(description='Check an Election Night document before it is written.')
    a.add_argument('doc')
    a.add_argument('--countries', required=True)
    a.add_argument('--calendar')
    a.add_argument('--day', action='append', default=[])
    a.add_argument('--prev')
    a.add_argument('--now')
    a = a.parse_args(argv)

    def read(p):
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    try:
        doc, countries = read(a.doc), read(a.countries)
        cal, prev, days = a.calendar and read(a.calendar), a.prev and read(a.prev), [read(p) for p in a.day]
        now = to_time(a.now) if a.now else None
        if a.now and not now:
            raise ValueError('--now must be a time with a zone')
    except (OSError, ValueError) as x:
        print('ERROR', x)
        return 2
    err, warn = check(doc, countries, calendar=cal, days=days, prev=prev, now=now)
    for m in err:
        print('ERROR', m)
    for m in warn:
        print('WARN', m)
    n = len(doc.get('elections') or []) if isinstance(doc, dict) else 0
    print(f'{n} election{"" if n == 1 else "s"}, {len(err)} errors, {len(warn)} warnings')
    return 1 if err else 0


if __name__ == '__main__':
    sys.exit(main())
