"""Election calendar: header panel and the NEXT ELECTIONS block in the Politics tab, with a made-up calendar.
Needs the local server: python -m http.server 8765 --directory site."""
import json
import os
import re
from datetime import date, timedelta

import pytest

from tests.test_conf_ui import browser  # noqa: F401  (fixture)
from tests import test_conf_ui as T

U = 'https://example.org/'
D = lambda n: (date.today() + timedelta(days=n)).isoformat()  # noqa: E731


def vote(typ, body, status, d=None, latest=None, **kw):
    n = {'status': status, 'source': U + kw.pop('src', body.replace(' ', '-')), 'sourceType': kw.pop('st', 'official')}
    n.update({k: v for k, v in (('date', d), ('latest', latest), ('rule', kw.pop('rule', None)), ('postponed', kw.pop('postponed', None))) if v})
    return {'type': typ, 'body': body, 'direct': kw.pop('direct', True), 'next': n, **kw}


CAL = {'updated': '2026-12-22', 'countries': {
    'France': {'elections': [vote('legislative', 'National Assembly', 'due by', latest=D(300), rule='Art. 1: five years', note='A snap election is possible.'),
                             vote('presidential', 'President', 'scheduled', D(40)),
                             vote('upper house', 'Senate', 'due by', latest='2032-09-30', direct=False, system_note='local councillors vote', st='wikipedia')]},
    'Brazil': {'elections': [vote('presidential', 'President', 'scheduled', D(40)), vote('legislative', 'Chamber of Deputies', 'scheduled', D(40))]},
    'Kenya': {'elections': [vote('presidential', 'President', 'scheduled', D(-3))]},
    'Mali': {'elections': [vote('transition', 'President', 'promised', latest=D(500), postponed=[{'from': '2024-02-04', 'source': U}])]},
    'Norway': {'elections': [vote('legislative', '<b>Storting</b>', 'unknown', note='No date found.')]},
    'Peru': {'elections': [vote('legislative', 'Chamber of Deputies', 'scheduled', D(50), rule='Same day', src='p'), vote('upper house', 'Senate', 'scheduled', D(50), rule='Same day', src='p'),
                           vote('presidential', 'President', 'scheduled', D(50), rule='Same day', note='Runoff in June.')]},
    'Iran': {'elections': [vote('other body', 'Assembly of Experts', 'due by', latest=D(900), system_note='Chooses the Supreme Leader')]},
    'Vatican': {'elections': [], 'none_reason': 'The Pope is chosen by the cardinals.'}}}


def open_page(browser, w, h):  # noqa: F811
    ctx = browser.new_context(viewport={'width': w, 'height': h}, has_touch=w < 700, is_mobile=w < 700)
    pg = ctx.new_page()
    pg.route('**/data/election-calendar.json', lambda r: r.fulfill(body=json.dumps(CAL), content_type='application/json'))
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.goto(T.URL)
    pg.wait_for_function('document.querySelector("#boot")&&document.querySelector("#boot").classList.contains("gone")', timeout=90000)
    return ctx, pg


@pytest.fixture(scope='module', params=[(1440, 900), (390, 844)], ids=['desktop', 'phone'])
def page(browser, request):  # noqa: F811
    ctx, pg = open_page(browser, *request.param)
    pg.w = request.param[0]
    yield pg
    assert pg.errors == [], pg.errors
    ctx.close()


def shot(pg, name):
    if os.environ.get('SHOTS'):
        pg.screenshot(path=os.path.join(os.environ['SHOTS'], f'cal-{name}-{pg.w}.png'))


def test_panel_list(page):
    page.click('#ecalb')
    page.wait_for_selector('#ecall button.cr')
    rows = page.evaluate('[...document.querySelectorAll("#ecall .cr")].map(e=>e.innerText.replace(/\\s+/g," "))')
    heads = page.evaluate('[...document.querySelectorAll("#ecall h4")].map(e=>e.textContent)')
    assert heads[0].startswith('DATE PASSED') and rows[0].startswith('was') and 'Kenya' in rows[0]
    assert sum('Brazil' in r for r in rows) == 1 and any('President, Chamber of Deputies' in r for r in rows)  # same day = one row
    assert any(r.startswith('by ') and 'France' in r for r in rows)
    assert 'PROMISED BY TRANSITIONAL GOVERNMENTS' in heads and not any('Norway' in r for r in rows)
    assert not any('France' in r and 'Senate' in r for r in rows)
    shot(page, 'panel')
    box = page.evaluate('(()=>{const r=document.querySelector("#ecal").getBoundingClientRect();return [r.left,r.right,r.top,r.bottom,innerWidth,innerHeight]})()')
    assert box[0] >= 0 and box[1] <= box[4] and box[3] <= box[5]
    page.click('[data-calall]')
    assert 'Senate (indirect)' in page.inner_text('#ecall')


def test_header_fits(page):
    over = page.evaluate('(()=>{const e=[...document.querySelectorAll("header .ctrl > *, header .brand")].filter(x=>x.offsetParent&&!x.matches("#ecal,#cal,#settings,label")).map(x=>x.getBoundingClientRect());'
                         'return [Math.max(...e.map(r=>r.right)),innerWidth,Math.min(...e.map(r=>r.left))]})()')
    assert over[0] <= over[1] and over[2] >= 0


@pytest.mark.parametrize('mode', ['news', 'econ', 'ally', 'conf', 'wp'])
def test_header_controls_usable_in_every_mode(page, mode):
    """Each mode adds its own menu to the header: nothing may overlap or shrink until it can't be tapped."""
    set_mode = 'm=>{const s=document.querySelector("#mode");s.value=m;s.dispatchEvent(new Event("change"))}'
    page.evaluate(set_mode, mode)
    r = page.evaluate('[...document.querySelectorAll("header .brand b,header .ctrl>*")].filter(e=>e.offsetParent&&!e.matches("[role=dialog],label"))'
                      '.map(e=>{const b=e.getBoundingClientRect();return [e.id||e.className||e.tagName,b.left,b.right]})')
    page.evaluate(set_mode, 'news')
    assert all(b[1] >= a[2] - 1 for a, b in zip(r, r[1:])), r
    assert all(b - a >= 34 for _, a, b in r) and all(b - a >= 70 for n, a, b in r if n in ('mode', 'ind', 'wpv')), r


def test_escape_and_outside_close(page):
    page.evaluate('__atlas.ECAL.open(true)')
    page.keyboard.press('Escape')
    assert page.evaluate('document.querySelector("#ecal").hidden')
    page.evaluate('__atlas.ECAL.open(true)')
    page.click('#gear')
    assert page.evaluate('document.querySelector("#ecal").hidden')
    page.click('#ecalb')
    assert page.evaluate('document.querySelector("#settings").hidden')
    page.click('#ecalx')


def test_row_opens_politics_tab(page):
    page.evaluate('__atlas.ECAL.open(true)')
    page.click('#ecall [data-calc="France"]')
    page.wait_for_function('document.querySelectorAll("#card .nel").length===3', timeout=20000)
    t = page.evaluate('[...document.querySelectorAll("#card .nel")].map(e=>e.innerText.replace(/\\s+/g," "))')
    assert 'President' in t[0] and 'official' in t[0]
    assert t[1].startswith('by ') and 'Art. 1: five years. A snap election is possible.' in t[1]
    assert 'Indirect vote: local councillors vote.' in t[2] and 'Wikipedia' in t[2]
    page.evaluate('document.querySelector("#card .nel").scrollIntoView({block:"center"})')
    shot(page, 'tab')


def test_special_cases(page):
    for name, want in (('Mali', 'Postponed once'), ('Norway', 'No date set'), ('Vatican', 'chosen by the cardinals'), ("Chile", "NO INFORMATION")):
        page.evaluate('n=>{__atlas.S.ctab="politics";__atlas.openCountry(n,false)}', name)
        page.wait_for_function('document.querySelector("#card").innerText.includes("NEXT ELECTIONS")', timeout=20000)
        h = page.evaluate('document.querySelector("#card").innerText')
        assert want.lower() in h.lower(), (name, h[:400])
        assert page.evaluate('![...document.querySelectorAll("#card .nel b b")].length')  # names are escaped


def test_other_elected_body_says_what_it_does(page):
    page.evaluate('__atlas.ECAL.open(false)')
    page.evaluate('__atlas.S.ctab="politics";__atlas.openCountry("Iran",false)')
    page.wait_for_function('document.querySelectorAll("#card .nel").length===1', timeout=20000)
    t = page.inner_text('#card .nel')
    assert 'Assembly of Experts' in t and 'Chooses the Supreme Leader.' in t and 'Indirect' not in t


def test_votes_held_together_share_a_row(page):
    page.evaluate('__atlas.S.ctab="politics";__atlas.openCountry("Peru",false)')
    page.wait_for_function('document.querySelector("#card").innerText.includes("Chamber of Deputies, Senate")', timeout=20000)
    rows = page.evaluate('[...document.querySelectorAll("#card .nel")].map(e=>e.innerText.replace(/\\s+/g," "))')
    assert len(rows) == 2 and 'Runoff in June.' in rows[0] + rows[1]  # a vote with its own note keeps its own row


def test_phone_header_shows_the_whole_day(page):
    if page.w > 480:
        pytest.skip('phones only')
    w = page.evaluate('(()=>{const d=document.querySelector("#day");'
                      'return [d.scrollWidth,d.clientWidth]})()')
    assert w[0] <= w[1], w


@pytest.mark.parametrize('part', range(4))
def test_real_calendar_opens_for_every_country(browser, part):  # noqa: F811
    """The shipped file, not the made-up one: each country's block shows its votes, or a sentence saying why there are none."""
    cal = json.load(open(os.path.join(os.path.dirname(__file__), '..', 'site', 'data', 'election-calendar.json')))['countries']
    ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(T.URL)
    pg.wait_for_function('document.querySelector("#boot")&&document.querySelector("#boot").classList.contains("gone")', timeout=90000)
    pg.click('#ecalb')
    pg.wait_for_selector('#ecall button.cr')
    pg.click('#ecalx')
    pg.evaluate("__atlas.S.ctab='politics';__atlas.openCountry('France',false)")
    pg.wait_for_function("[...document.querySelectorAll('#card .lbl')].some(e=>e.textContent==='NEXT ELECTIONS')", timeout=20000)
    bad = []
    for name in sorted(cal)[part::4]:
        r = pg.evaluate("""n=>{__atlas.S.ctab='politics';__atlas.openCountry(n,false);const l=[...document.querySelectorAll('#card .lbl')].find(e=>e.textContent==='NEXT ELECTIONS');
            if(!l)return null;let t='',k=0;for(let e=l.nextElementSibling;e&&(e.classList.contains('nel')||e.classList.contains('soon'));e=e.nextElementSibling){t+=e.innerText+'\\n';if(e.classList.contains('soon'))break;k++}return [t,k]}""", name)
        votes = cal[name]['elections']
        if not r or (votes and not r[1]) or not r[0].strip() or re.search(r'\bundefined\b|\bnull\b|\bNaN\b|Loading', r[0]):
            bad.append((name, r))
    ctx.close()
    assert not bad and not errs, (bad[:5], errs[:3])
