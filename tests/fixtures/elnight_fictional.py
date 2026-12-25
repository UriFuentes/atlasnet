"""FICTIONAL election-night data for the tests. Every party, candidate, figure, source and statement below is made up; the country
names are real only because the page and the validator accept no others. Nothing here may be copied into site/ or the database."""
import copy

SRC = {'name': 'Fictional Election Authority', 'url': 'https://example.org/authority'}
WIRE = {'name': 'Fictional Wire', 'url': 'https://example.com/wire?a=1&b=2'}
NOW = '2027-03-08T01:30:00Z'
TODAY = NOW[:10]

# parties put into politics.json and the results file of Iceland by the tests, so that names, colours and changes can be matched
PARTIES = [('Test Party Alpha', 'TPA', 24, '#3366cc', 'centre-right', 'gov'), ('Test Party Beta', 'TPB', 20, '#cc4433', 'centre-left', 'opp'),
           ('Test Party Gamma', 'TPG', 12, '#33aa66', 'centre', 'gov'), ('Test Party Delta', 'TPD', 7, None, 'left', 'opp')]
CHAMBER = {'name': 'Test Parliament', 'type': 'unicameral', 'total': 63, 'majority': 32, 'asOf': '2026-12-01',
           'parties': [dict(name=n, short=s, seats=k, position=p, side=g, **({'color': c} if c else {})) for n, s, k, c, p, g in PARTIES]}
PREVIOUS = {'iso3': 'ISL', 'country': 'Iceland', 'legislative': {
    'name': 'Fictional 2024 election', 'date': '2024-11-30', 'certified': 'yes', 'regions': {}, 'sources': ['https://example.org/2024'], 'notes': '',
    'national': [{'party': n, 'short': s, 'pct': p, 'votes': v, 'color': c or '#888888'} for (n, s, _, c, *_), p, v in
                 zip(PARTIES, (34.0, 30.0, 20.0, 16.0), (68000, 60000, 40000, 32000))]}}

ICELAND = {
    'id': 'ISL-2027-03-07', 'country': 'Iceland', 'iso3': 'ISL', 'title': 'Fictional test election 2027', 'changed': '2027-03-07T23:40:00Z', 'until': '2027-03-12',
    'votes': [{'id': 'ISL-legislative-2027-03-07', 'type': 'legislative', 'body': 'Test Parliament', 'dates': ['2027-03-07'], 'status': 'counting',
               'system': 'Made-up list system.', 'total': 63, 'majority': 32,
               'counts': [{'kind': 'official', 'by': 'Fictional Election Authority', 'source': SRC, 'asOf': '2027-03-07T23:40:00Z', 'counted': 82.4,
                           'countedOf': 'polling stations', 'turnout': 71.25, 'results': [
                               {'name': 'Test Party Beta', 'short': 'TPB', 'pct': 36.1, 'votes': 59900, 'seats': 21},
                               {'name': 'Test Party Alpha', 'short': 'TPA', 'pct': 31.4, 'votes': 52100, 'seats': 18},
                               {'name': 'Test Party Gamma', 'short': 'TPG', 'pct': 19.0, 'votes': 31500, 'seats': 11},
                               {'name': 'Test Party Newcomer', 'short': 'TPN', 'pct': 13.5, 'votes': 22400}]}],
               'outcomes': [{'text': 'The authority says no list has reached 32 seats in the count so far.', 'by': 'the Fictional Election Authority', 'source': SRC, 'time': '2027-03-07T23:45:00Z'}]}],
    'stake': [{'text': 'All 63 seats of the made-up parliament.', 'source': SRC}],
    'updates': [{'time': '2027-03-07T22:00:00Z', 'text': 'Polling stations closed.', 'source': WIRE},
                {'time': '2027-03-07T23:40:00Z', 'text': 'The authority published figures from 82.4% of polling stations.', 'source': SRC}],
    'stories': [{'date': '2027-03-07', 'id': 'eln-story'}]}


def person(name, party, pct, votes):
    return {'name': name, 'party': party, 'pct': pct, 'votes': votes}


# two rounds, and two votes on one day; the parliament's figures say nothing about seats
NIGERIA = {
    'id': 'NGA-2027-02-21', 'country': 'Nigeria', 'iso3': 'NGA', 'changed': '2027-03-07T20:00:00Z', 'until': '2027-03-12',
    'votes': [
        {'id': 'NGA-presidential-2027-02-21', 'type': 'presidential', 'body': 'President', 'dates': ['2027-02-21', '2027-03-07'], 'status': 'provisional', 'round': 2,
         'counts': [{'kind': 'media', 'by': 'Fictional Wire, quoting the authority', 'source': WIRE, 'asOf': '2027-03-07T20:00:00Z', 'round': 2, 'counted': 100,
                     'results': [person('Candidate One', 'Test Party Alpha', 50.6, 5060000), person('Candidate Two', 'Test Party Beta', 49.4, 4940000)]},
                    {'kind': 'official', 'by': 'Fictional Election Authority', 'source': SRC, 'asOf': '2027-02-24T12:00:00Z', 'round': 1, 'certified': True, 'counted': 100, 'turnout': 55,
                     'results': [person('Candidate Two', 'Test Party Beta', 41, 4100000), person('Candidate One', 'Test Party Alpha', 39, 3900000), person('Candidate Three', 'Test Party Gamma', 20, 2000000)]}]},
        {'id': 'NGA-upper-house-2027-02-21', 'type': 'upper house', 'body': 'Senate', 'dates': ['2027-02-21'], 'status': 'certified', 'total': 109, 'up': 40,
         'counts': [{'kind': 'official', 'by': 'Fictional Election Authority', 'source': SRC, 'asOf': '2027-03-01T09:00:00Z', 'certified': True,
                     'results': [{'name': 'Test Party Alpha', 'seats': 22}, {'name': 'Test Party Beta', 'seats': 18}]}]}]}

# contested: the authority has not published; both sides claim the win
SOMALIA = {
    'id': 'SOM-2027-03-06', 'country': 'Somalia', 'iso3': 'SOM', 'changed': '2027-03-07T18:00:00Z', 'until': '2027-03-12',
    'votes': [{'id': 'SOM-presidential-2027-03-06', 'type': 'presidential', 'body': 'President', 'dates': ['2027-03-06'], 'status': 'disputed',
               'counts': [{'kind': 'claim', 'by': 'the made-up campaign of Candidate Four', 'source': WIRE, 'asOf': '2027-03-07T17:00:00Z', 'results': [
                               {'name': 'Candidate Four', 'pct': 54}, {'name': 'Candidate Five', 'pct': 46}]},
                          {'kind': 'claim', 'by': 'the made-up campaign of Candidate Five', 'source': WIRE, 'asOf': '2027-03-07T18:00:00Z', 'results': [
                               {'name': 'Candidate Four', 'pct': 47}, {'name': 'Candidate Five', 'pct': 53}]}],
               'outcomes': [{'text': 'The authority says it has not finished the count and has declared no result.', 'by': 'the Fictional Election Authority', 'source': SRC}]}]}


def doc(*elections):
    return copy.deepcopy({'v': 1, 'updated': '2027-03-08T00:10:00Z', 'elections': list(elections)})
