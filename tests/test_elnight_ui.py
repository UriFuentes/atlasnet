"""Election Night View (ELN): banner, live page, vote pages from the calendar, with the FICTIONAL document of
tests/fixtures/elnight_fictional.py in a fake database.
Needs the local server: python -m http.server 8765 --directory site. SHOTS=<folder> saves screenshots."""
import copy
import json
import os
import pathlib

import pytest
from playwright.sync_api import sync_playwright

from tests.fixtures import elnight_fictional as F

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
SITE = pathlib.Path(__file__).resolve().parent.parent / 'site'
read = lambda p: json.loads((SITE / p).read_text(encoding='utf-8'))  # noqa: E731
NEWS, POL, EIX = read('data/news.json'), read('data/politics.json'), read('data/elections/index.json')
STORY = {**copy.deepcopy(NEWS['days'][0]['stories'][0]), 'id': 'eln-story', 'headline': 'Made-up story about the made-up count', 'cat': 'elections',
         'countries': ['Iceland'], 'conflict': [], 'thread': [], 'lat': 64.1, 'lng': -21.9, 'place': 'Reykjavik'}
SAVED = {**NEWS, 'days': [{'date': '2027-03-07', 'stories': [STORY]}, {'date': '2027-03-06', 'stories': [{**STORY, 'id': 'older', 'headline': 'Older'}]}]}
POL = copy.deepcopy(POL)
POL['countries']['Iceland']['chambers'] = [F.CHAMBER]
EIX = {**EIX, 'Iceland': {'iso3': 'ISL', 'legislative': {'name': 'Fictional 2024 election', 'date': '2024-11-30'}}}
SRC = {'source': 'https://example.org/law', 'sourceType': 'official'}
CAL = {'updated': '2027-03-01', 'countries': {
    'Iceland': {'iso3': 'ISL', 'system': 'Made-up republic', 'checked': '2027-03-01', 'elections': [
        {'type': 'legislative', 'body': 'Test Parliament', 'direct': True, 'term_years': 4, 'system_note': 'Made-up lists.', 'next': {'date': '2027-03-07', 'status': 'scheduled', **SRC}},
        {'type': 'presidential', 'body': 'President', 'direct': True, 'term_years': 4, 'note': 'Made-up note.',
         'next': {'date': '2027-06-01', 'status': 'scheduled', 'name': 'Fictional presidential election', 'rule': 'Made-up law, art. 1', **SRC}},
        {'type': 'legislative', 'body': 'Test Parliament', 'direct': True, 'term_years': 4, 'next': {'date': '2027-06-01', 'status': 'scheduled', **SRC}}]},
    'Peru': {'iso3': 'PER', 'system': 'x', 'elections': [{'type': 'upper house', 'body': 'Senate', 'direct': False, 'system_note': 'by <i>delegates</i>', 'next': {'latest': '2028-02-01', 'status': 'due by', **SRC}}]}}}
CLOCK = '''{const O=Date,k=O.parse('%s')-O.now();window.Date=class extends O{constructor(...a){a.length?super(...a):super(O.now()+k)}static now(){return O.now()+k}}}'''
DB = '''d=>{window.claude={use:async()=>{const q={docs:[]},col={orderBy:()=>col,where:()=>col,limit:()=>col,get:async()=>q};
 return {collection:()=>col,doc:p=>({get:()=>p==='news_meta/elnight'?(d==='hang'?new Promise(()=>{}):d==='fail'?Promise.reject(Error('no access')):Promise.resolve(d===null?{exists:false}:{data:()=>d})):Promise.resolve({exists:false})})}}}}'''


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


def boot(browser, d, w=1440, h=900, ctx=None, **kw):
    ctx = ctx or browser.new_context(viewport={'width': w, 'height': h}, has_touch=w < 700, is_mobile=w < 700, **kw)
    pg = ctx.new_page()
    pg.w = w
    for path, body in (('news', SAVED), ('politics', POL), ('election-calendar', CAL), ('elections/index', EIX), ('elections/ISL', F.PREVIOUS)):
        pg.route(f'**/data/{path}.json', lambda r, *, body=body: r.fulfill(body=json.dumps(body), content_type='application/json'))
    pg.route('**/fonts.g*/**', lambda r: r.abort())
    pg.errors, pg.outside = [], []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.on('dialog', lambda e: pg.errors.append('dialog'))
    pg.add_init_script(CLOCK % F.NOW)  # not pg.clock: it freezes performance.now too, and with it the globe
    pg.add_init_script(f'({DB})({json.dumps(d)})')
    pg.goto(URL)
    pg.wait_for_function('window.__atlas&&__atlas.S.booted', timeout=90000)
    return pg


def shot(pg, name):
    if os.environ.get('SHOTS'):
        pg.wait_for_timeout(2500)
        pg.screenshot(path=os.path.join(os.environ['SHOTS'], f'{name}-{pg.w}.png'))


def done(pg):
    assert pg.errors == []
    pg.context.close()


def text(pg, sel='#elnv'):
    return pg.inner_text(sel)


def ready(pg):
    pg.wait_for_function('!document.querySelector("#elnv").textContent.includes("Loading…")')


@pytest.fixture(scope='module', params=[(1440, 900), (390, 844)], ids=['desktop', 'phone'])
def page(browser, request):
    pg = boot(browser, F.doc(F.ICELAND, F.NIGERIA, F.SOMALIA), *request.param)
    pg.wait_for_selector('#elnb:not([hidden])')
    yield pg
    done(pg)


@pytest.fixture(autouse=True)
def reset(request):
    yield
    if 'page' in request.fixturenames:
        request.getfixturevalue('page').evaluate('()=>{const {ELN}={ELN:__atlas.eln};ELN.back=null;ELN.close();__atlas.closeSide();localStorage.removeItem("atlas-eln");ELN.gone=null;ELN.i=0;ELN.show()}')


def test_banner_waits_for_a_click_and_steps_through_the_elections(page):
    assert page.is_hidden('#eln') and page.evaluate('__atlas.S.eln') is None
    assert 'ELECTION NIGHT · ICELAND' in text(page, '#elnb') and 'COUNTING · PROVISIONAL · 82.4% COUNTED' in text(page, '#elnb')
    shot(page, 'banner')
    b = page.eval_on_selector('.elnbx', 'e=>{const r=e.getBoundingClientRect();return [r.left,r.right,r.width]}')
    assert b[0] >= 0 and b[1] <= page.w and b[2] > 200
    assert page.text_content('.elnm') == '+2'
    page.click('.elnm')
    assert 'NIGERIA' in text(page, '#elnb') and '2 VOTES' in text(page, '#elnb')
    page.click('.elnm')
    assert 'SOMALIA' in text(page, '#elnb') and 'DISPUTED' in text(page, '#elnb')


def test_live_page(page):
    page.click('.elnbo')
    ready(page)
    assert page.evaluate('__atlas.S.country') == 'Iceland' and page.is_hidden('#elnb')
    t = text(page)
    for x in ('COUNTING · PROVISIONAL', 'Provisional figures', '82.4%', 'polling stations', '71.25%', '7 Mar 2027, 23:40 UTC', 'According to the Fictional Election Authority',
              'SEATS · 50 OF 63 DECLARED', 'All 63 seats of the made-up parliament.', 'THE CHAMBER BEFORE THE VOTE', 'PREVIOUS CERTIFIED RESULT', 'Fictional 2024 election',
              'Polling stations closed.', 'Made-up story about the made-up count', 'Made-up list system.'):
        assert x in t, x
    # shares: change only for names found in the certified result; no seat change while seats are undeclared
    rows = page.eval_on_selector_all('#elnv .elnc .elnr:not(.sm)', 'a=>a.map(e=>e.innerText)')
    assert '+6.1 pts' in rows[0] and '−2.6 pts' in rows[1] and '−1 pts' in rows[2] and 'pts' not in rows[3]
    assert not any(x in s for s in page.eval_on_selector_all('#elnv .elnc .elnr.sm b', 'a=>a.map(e=>e.innerText)') for x in '+−')
    # colours come from politics.json by name; an unknown party is grey; undeclared seats stay dark; the majority line uses the full chamber
    col = page.eval_on_selector_all('#elnv .elnc .elnr:not(.sm)', 'a=>a.map(e=>e.style.getPropertyValue("--c"))')
    assert col == ['#cc4433', '#3366cc', '#33aa66', '#6b737b']
    hemi = page.eval_on_selector('#elnv .elnc .hemi', 'e=>[e.querySelectorAll("circle").length,e.querySelectorAll("circle[fill=\'#2a3038\']").length,e.textContent]')
    assert hemi == [63, 13, 'MAJORITY 32']
    # every count block has a source link, and links open safely
    assert page.eval_on_selector_all('#elnv a', 'a=>a.every(e=>/^https?:/.test(e.href)&&e.rel.includes("noopener"))')
    assert page.eval_on_selector('#elnv', 'e=>e.scrollWidth<=e.clientWidth')
    r = page.eval_on_selector('#eln', 'e=>{const r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]}')
    assert r[0] >= 0 and r[1] <= page.w and r[2] >= 48 and r[3] <= page.viewport_size['height']
    shot(page, 'live')
    if os.environ.get('SHOTS'):
        for i in (1, 2, 3):
            page.eval_on_selector('#elnv', f'e=>e.scrollTop={i}*(e.clientHeight-60)')
            page.screenshot(path=os.path.join(os.environ['SHOTS'], f'live{i + 1}-{page.w}.png'))
    # politics data is untouched: the card still shows the certified chamber, with a way back to this page
    page.keyboard.press('Escape')
    assert page.is_hidden('#eln') and not page.evaluate('__atlas.sideOn()') and page.is_visible('#elnb')
    page.evaluate('__atlas.S.ctab="politics";__atlas.openCountry("Iceland",true)')
    page.wait_for_selector('#card .chamber')
    assert '24' in text(page, '#card .pl') and '21' not in text(page, '#card .pl')
    page.click('#card .elngo')
    assert page.is_visible('#eln')
    page.click('#elnx')
    assert page.is_hidden('#eln') and page.evaluate('__atlas.S.country') == 'Iceland'  # back to the card it was opened from
    page.evaluate('__atlas.S.ctab="news"')


def test_two_rounds_and_votes_on_one_day(page):
    page.evaluate('__atlas.eln.open({id:"NGA-2027-02-21"})')
    ready(page)
    t = text(page)
    assert 'round 2' in t and 'Candidate One' in t and 'Round 2 · Fictional Wire, quoting the authority' in t and '21 Feb 2027 and 7 Mar 2027' in t
    assert 'No information' in t  # turnout
    page.click('#elnv details summary >> text=Earlier round')
    assert 'Candidate Three' in text(page) and 'CERTIFIED' in text(page)
    shot(page, 'rounds')
    page.click('[data-elnc="1"]')
    ready(page)
    t = text(page)
    assert 'CERTIFIED' in t and '40 OF 40 DECLARED' in t.replace('SEATS · ', '') and '40 of the chamber’s 109 seats were up' in t
    assert page.query_selector('#elnv .elnc .hemi') is None  # part of the chamber: no majority line
    page.click('.elnsw [data-eln="SOM-2027-03-06"]')
    assert page.inner_text('#elnt') == 'Somalia'


def test_disputed_claims_stand_side_by_side(page):
    page.evaluate('__atlas.eln.open({id:"SOM-2027-03-06"})')
    ready(page)
    t = text(page)
    assert 'DISPUTED' in t and 'ATLAS endorses none of them' in t and t.count('CLAIM, NOT CONFIRMED') == 2
    assert t.count('Claimed by the made-up campaign') == 2 and 'PROVISIONAL' not in page.inner_text('.elncs')
    assert 'declared no result' in t
    shot(page, 'disputed')


def test_story_opens_and_other_views_take_over(page):
    page.evaluate('__atlas.eln.open({id:"ISL-2027-03-07"})')
    ready(page)
    page.click('#elnv .item')
    page.wait_for_function('__atlas.S.story')
    assert page.is_hidden('#eln') and page.evaluate('[__atlas.S.story.id,document.body.classList.contains("eln")]') == ['eln-story', False]
    page.evaluate('__atlas.eln.open({id:"ISL-2027-03-07"})')
    page.click('#elnx')
    assert page.evaluate('__atlas.S.story&&__atlas.S.story.id') == 'eln-story'  # back to the story
    page.evaluate('__atlas.eln.open({id:"ISL-2027-03-07"});__atlas.openCountry("Chad",true)')
    assert page.is_hidden('#eln')
    page.evaluate('__atlas.eln.open({id:"ISL-2027-03-07"});__atlas.eln.hide()')
    assert page.is_hidden('#eln') and page.is_hidden('#elnb') and not page.evaluate('__atlas.sideOn()')
    page.evaluate('__atlas.eln.show()')
    assert page.is_visible('#elnb')


def test_hidden_during_compare(page):
    page.evaluate('__atlas.S.cmp.pins=[{n:"Chad",c:0},{n:"Peru",c:1}];__atlas.eln.open({id:"ISL-2027-03-07"})')
    page.evaluate('__atlas.cmp.restore&&0;document.querySelector("[data-cmpo]")||0')
    page.evaluate('()=>{const b=document.createElement("button");b.dataset.cmpo="";document.body.append(b);b.click();b.remove()}')
    assert page.evaluate('__atlas.S.cmp.open') and page.is_hidden('#eln') and page.is_hidden('#elnb')
    page.evaluate('__atlas.closeSide();__atlas.S.cmp.pins=[]')
    assert page.is_visible('#elnb')


def test_vote_page_from_the_calendar_and_the_politics_tab(page):
    page.click('#ecalb')
    page.wait_for_selector('#ecall .crw')
    assert page.query_selector('#ecall .elngo')
    shot(page, 'calendar')
    page.click('[data-elnn="Iceland"][data-elnk="2027-06-01"]')
    ready(page)
    assert page.is_hidden('#ecal') and page.inner_text('#elnk') == 'VOTE PAGE'
    t = text(page)
    for x in ('UPCOMING', '1 Jun 2027 · in 85 days', 'President, Test Parliament', 'Made-up law, art. 1', 'Made-up note.', 'A term of 4 years.', 'IN OFFICE'):
        assert x in t, x
    assert 'PROVISIONAL' not in t
    page.click('[data-elnc="1"]')
    t = text(page)
    assert '63 seats in the chamber; a majority takes 32.' in t and 'Government parties hold 36 seats; the opposition holds 27.' in t and 'THE CHAMBER NOW' in t and 'Fictional 2024 election' in t
    shot(page, 'vote')
    page.click('#elnx')
    # a day with an active election opens that instead
    page.evaluate('__atlas.eln.openVote("Iceland","2027-03-07")')
    assert page.inner_text('#elnk') == 'ELECTION NIGHT'
    page.click('#elnx')
    page.evaluate('__atlas.S.ctab="politics";__atlas.openCountry("Peru",true)')
    page.wait_for_selector('#card .nel .elnp')
    page.click('#card .nel .elnp')
    ready(page)
    t = text(page)
    assert 'DUE BY' in t and 'by 1 Feb 2028 · at the latest in 330 days' in t and 'Indirect vote: by <i>delegates</i>' in t
    page.evaluate('__atlas.S.ctab="news"')


def test_keyboard(page):
    page.focus('.elnbo')
    page.keyboard.press('Enter')
    assert page.evaluate('document.activeElement.id') == 'elnv'
    page.keyboard.press('Escape')
    assert page.evaluate('document.activeElement.className') in ('elnbo', '')
    assert page.get_attribute('#eln', 'aria-labelledby') == 'elnt' and page.get_attribute('.elnd', 'aria-label') == 'Dismiss the Iceland banner'


def test_dismissal_is_remembered_until_something_material_changes(browser):
    pg = boot(browser, F.doc(F.ICELAND))
    pg.wait_for_selector('#elnb:not([hidden])')
    pg.click('.elnd')
    assert pg.is_hidden('#elnb')
    again = lambda d: boot(browser, d, ctx=pg.context)  # noqa: E731
    d = F.doc(F.ICELAND)
    c = d['elections'][0]['votes'][0]
    c['counts'][0].update(counted=97, asOf='2027-03-08T01:00:00Z')  # more counted: still dismissed
    p2 = again(d)
    p2.wait_for_function('__atlas.eln.L.length')
    assert p2.is_hidden('#elnb') and p2.evaluate('__atlas.eln.live("Iceland").length') == 1
    c['status'] = 'certified'
    c['counts'][0].update(certified=True, counted=100)
    p3 = again(d)
    p3.wait_for_selector('#elnb:not([hidden])')
    assert 'CERTIFIED' in p3.inner_text('#elnb')
    p3.click('.elnbo')
    ready(p3)
    assert 'Certified by the election authority' in text(p3) and 'Provisional figures' not in text(p3)
    assert pg.errors + p2.errors + p3.errors == []
    pg.context.close()


HOSTILE = '"><img src=x onerror=alert(1)><script>alert(2)</script>'


def hostile():
    d = F.doc(F.ICELAND)
    e = d['elections'][0]
    v = e['votes'][0]
    c = v['counts'][0]
    e['title'] = v['body'] = v['system'] = c['by'] = c['countedOf'] = v['outcomes'][0]['text'] = v['outcomes'][0]['by'] = HOSTILE
    e['id'] = 'x' + HOSTILE
    v['id'] = HOSTILE
    for r in c['results']:
        r.update(short=HOSTILE, party=HOSTILE, color='red;background:url(//evil)')
    c['results'][0]['name'] = HOSTILE
    c['source'] = {'name': HOSTILE, 'url': 'https://example.org/'}
    e['stake'] = [{'text': HOSTILE, 'source': {'name': 'x', 'url': 'javascript:alert(3)'}}, {'text': 'kept', 'source': F.SRC}]
    e['updates'][0].update(text=HOSTILE, source={'name': 'q', 'url': 'https://example.org/"onmouseover="alert(4)'})
    e['updates'][1].update(text=HOSTILE)
    e['stories'].append({'date': '2027-03-01', 'id': HOSTILE})
    return d


def test_hostile_text_is_escaped_and_bad_links_dropped(browser):
    pg = boot(browser, hostile())
    pg.wait_for_selector('#elnb:not([hidden])')
    pg.click('.elnbo')
    ready(pg)
    pg.wait_for_timeout(500)
    assert pg.query_selector('#eln img,#eln script,#elnb img,#elnb script') is None
    assert HOSTILE in text(pg) and 'kept' in text(pg)
    assert pg.eval_on_selector_all('#elnv a', 'a=>a.filter(e=>!/^https:\\/\\/example\\.(org|com)\\//.test(e.href)||e.onmouseover).length') == 0
    assert 'evil' not in pg.inner_html('#elnv')
    done(pg)


BAD = [None, 'hang', 'fail', 'text', [], {}, {'elections': 'x'}, {'elections': [None, 1, {}, {'country': 'Iceland'}]}]


def test_missing_or_malformed_documents_show_nothing(browser):
    pg = boot(browser, 'hang')  # a document that never arrives doesn't hold up the page
    pg.wait_for_timeout(600)
    assert pg.is_hidden('#elnb') and pg.query_selector('#list .item')
    for d in BAD:
        pg.evaluate('d=>__atlas.eln.use(d)', d)
        assert pg.is_hidden('#elnb') and pg.evaluate('__atlas.eln.L.length') == 0
    # broken parts are left out, the rest is shown
    d = F.doc(F.ICELAND, {**F.NIGERIA, 'country': '__proto__'}, {**F.SOMALIA, 'until': '2027-03-07'})
    v = d['elections'][0]['votes'][0]
    v['counts'][0].update(counted='82', turnout=None, asOf='yesterday', results=[{'name': 'Test Party Beta', 'pct': 'many', 'votes': -4, 'seats': 1e9}, {'pct': 4}, 7])
    v['counts'].append({'kind': 'official', 'by': 'No source', 'results': [{'name': 'Hidden', 'pct': 99}]})
    d['elections'][0].update(stake={'a': 1}, updates=None, stories='x')
    pg.evaluate('d=>__atlas.eln.use(d)', d)
    assert pg.evaluate('__atlas.eln.L.map(e=>e.country)') == ['Iceland']
    pg.click('.elnbo')
    ready(pg)
    t = text(pg)
    assert 'Hidden' not in t and 'share: No information' in t and t.count('No information') >= 4
    done(pg)
    pg = boot(browser, 'fail')
    pg.wait_for_timeout(400)
    assert pg.is_hidden('#elnb')
    done(pg)


def test_reduced_motion(browser):
    pg = boot(browser, F.doc(F.ICELAND), reduced_motion='reduce')
    pg.wait_for_selector('#elnb:not([hidden])')
    assert pg.eval_on_selector('.elnbx', 'e=>getComputedStyle(e).animationName') == 'none'
    done(pg)
