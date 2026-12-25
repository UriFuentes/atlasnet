"""UN votes mode with made-up votes (unvotes_fixture.py). Needs the local server: python -m http.server 8765 --directory site (GLOBE_GL: see conftest.py)."""
import pathlib
import sys

import pytest
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import unvotes_fixture as fx  # noqa: E402

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
VETO1, VETO2 = 'V2024-12-20-S-2024-TEST1', 'V1971-06-03-S-TEST2'


@pytest.fixture(scope='module')
def out(tmp_path_factory):
    return fx.build(tmp_path_factory.mktemp('un'))


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


def boot(browser, folder, phone=False, status=200):
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True) if phone else browser.new_context(viewport={'width': 1440, 'height': 900})
    pg = ctx.new_page()
    pg.set_default_timeout(60000)
    pg.route('**/data/unvotes/*', lambda r: r.fulfill(path=str(folder / r.request.url.rsplit('/', 1)[1])) if status == 200 else r.fulfill(status=status))
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.goto(URL)
    pg.wait_for_function('window.__atlas&&__atlas.S.booted', timeout=90000)
    pg.select_option('#mode', 'un')
    pg.wait_for_function('__atlas.un.UN.on' if status == 200 else '__atlas.un.UN.failed')
    return pg


@pytest.fixture(scope='module')
def shared(browser, out):
    pg = boot(browser, out)
    yield pg
    assert pg.errors == [], pg.errors
    pg.context.close()


@pytest.fixture
def page(shared):
    shared.evaluate('''()=>{const A=__atlas;A.S.un.card=false;A.closeSide();if(A.S.mode!=="un")A.setMode("un");A.un.UNC.open(false);A.un.set({q:"",body:"",veto:false,old:false,day:null});A.S.un.id=A.un.UN.rows[0].id;A.setMode("un")}''')
    shared.wait_for_function('__atlas.un.UN.on===__atlas.un.UN.rows[0].id')
    return shared


ids = lambda pg: pg.eval_on_selector_all('#list .uni', 'a=>a.map(e=>e.dataset.un)')
vote = lambda pg, n: pg.evaluate('n=>__atlas.un.UN.map.get(n)', n)


def open_vote(pg, i):
    pg.evaluate('i=>__atlas.un.open(i)', i)
    pg.wait_for_function('i=>__atlas.un.UN.on===i', arg=i)


def search(pg, q, n):
    pg.fill('#unq', q)
    pg.wait_for_function('([q,n])=>__atlas.S.un.q===q&&document.querySelectorAll("#list .uni").length===n', arg=[q, n])


def test_opens_with_the_latest_roll_call(browser, out):
    page = boot(browser, out)
    assert ids(page) == [VETO1, '201', '103', '102', '101', '104', '202', '105', '204', VETO2, '203', '106']
    assert page.evaluate('__atlas.un.row().id') == '201' and not page.evaluate('__atlas.sideOn()')   # the veto list has no roll calls
    assert 'latest vote with a roll call' in page.inner_text('#legend') and page.inner_text('#briefhead').startswith('UN VOTES · 12 RECORDED')
    assert 'adopted without a vote' in page.inner_text('#list')
    assert page.errors == []
    page.context.close()


def test_search(page):
    search(page, 'cote  MAPS', 1)
    assert ids(page) == ['101']                       # accents, case, all words; the subject counts
    search(page, '99/1', 2)
    assert ids(page) == ['101', '103']                # the exact number first, then 99/10
    search(page, 'S/RES/9001', 1)
    search(page, 'nothing like this', 0)
    assert 'No recorded vote matches' in page.inner_text('#list')
    page.press('#unq', 'Escape')
    page.wait_for_function('document.querySelectorAll("#list .uni").length===12')
    assert page.evaluate('document.activeElement.id') == 'unq'


def test_filters_and_order(page):
    page.click('[data-unbody="1"]')
    assert ids(page) == [VETO1, '201', '202', '204', VETO2, '203']
    page.click('#unveto')
    assert ids(page) == [VETO1, VETO2]
    page.click('[data-unbody="0"]')
    assert len(ids(page)) == 6 and page.get_attribute('#unveto', 'aria-pressed') == 'false'
    page.click('[data-unsort]')
    assert ids(page)[0] == '106'


def test_map_of_an_assembly_vote(page):
    page.click('[data-un="101"]')
    page.wait_for_function('__atlas.un.UN.on==="101"')
    assert [vote(page, n) for n in ('France', 'United States', 'India', 'Brazil', 'Greenland')] == ['Y', 'N', 'A', 'X', None]
    t = page.inner_text('#card')
    assert 'Made-up vote on the colour of maps' in t and 'A/RES/99/1' in t and 'Adopted' in t and '3 of 3 that day' not in t and '1 of 3 that day' in t
    assert page.get_attribute('#card .src a', 'href') == 'https://digitallibrary.un.org/record/101'
    assert page.eval_on_selector_all('.unl', 'a=>a.map(e=>[e.open,e.querySelector("summary").textContent])') == [[False, 'Yes188'], [True, 'No2'], [True, 'Abstained1'], [True, 'Did not vote2']]


def test_previous_and_next_that_day_keep_focus(page):
    open_vote(page, '101')
    page.focus('[data-unk="n"]')
    page.keyboard.press('Enter')
    page.wait_for_function('__atlas.un.UN.on==="102"')
    assert page.evaluate('document.activeElement.dataset.unk') == 'n'
    page.keyboard.press('Enter')
    page.wait_for_function('__atlas.un.UN.on==="103"')
    assert page.is_disabled('[data-unk="n"]') and page.evaluate('document.activeElement.dataset.unk') == 'p'


def test_changing_the_vote_patches_only_changed_countries(page):
    open_vote(page, '101')
    page.wait_for_function('!__atlas.un.q.raf&&!__atlas.un.q.q.length')
    p0 = page.evaluate('__atlas.un.q.stats.patches')
    open_vote(page, '102')
    page.wait_for_function('!__atlas.un.q.raf&&!__atlas.un.q.q.length')
    assert page.evaluate('__atlas.un.q.stats.last') == 5          # Israel, India, Brazil and Kenya to yes, France to abstained
    assert page.evaluate('__atlas.un.q.stats.patches') - p0 <= 8


def test_patched_map_equals_a_full_repaint(page):
    grab = '''()=>{const c=document.createElement("canvas");c.width=1024;c.height=512;const x=c.getContext("2d");x.drawImage(__atlas.MAP.cv,0,0,1024,512);return Array.from(x.getImageData(0,0,1024,512).data.filter((_,i)=>i%4<3))}'''
    idle = '!__atlas.un.q.raf&&!__atlas.un.q.q.length&&!__atlas.MAP.q'
    for i in ('201', '101', VETO1, '102'):                        # Council, Assembly and back: ~190 countries change each time
        open_vote(page, i)
    page.wait_for_function(idle)
    a = page.evaluate(grab)
    page.evaluate('__atlas.setMode("un")')                        # repaints everything
    page.wait_for_function(idle)
    page.wait_for_timeout(300)
    b = page.evaluate(grab)
    assert sum(abs(p - q) > 40 for p, q in zip(a, b)) < len(a) * .001


def test_council_vote_and_veto(page):
    assert [vote(page, n) for n in ('China', 'Russia', 'Brazil', 'Germany')] == ['N', 'N', '?', None]
    open_vote(page, VETO1)
    t = page.inner_text('#card')
    assert 'Vetoed by China and Russia' in t and 'names only the permanent members' in t
    assert 'No information' in page.inner_text('#legend')


def test_historic_seats(page):
    open_vote(page, '106')
    assert vote(page, 'China') is None and vote(page, 'Yemen') is None and vote(page, 'Serbia') is None and vote(page, 'Russia') == 'N'
    t = page.inner_text('#card')
    assert 'Russia (Soviet Union)' in t and 'Republic of China' in t and 'Yugoslavia' in t
    assert 'as Soviet Union' in page.evaluate('__atlas.un.tip("Russia")') and 'Not a UN member then' in page.evaluate('__atlas.un.tip("China")')
    assert 'Not a UN member' in page.evaluate('__atlas.un.tip("Greenland")')
    open_vote(page, '201')
    assert 'Not on the Security Council then' in page.evaluate('__atlas.un.tip("Germany")')


def test_subject_searches(page):
    open_vote(page, '104')
    page.click('[data-unsub="LIGHTHOUSES"]')
    page.wait_for_function('document.querySelectorAll("#list .uni").length===1')
    assert page.input_value('#unq') == 'LIGHTHOUSES' and ids(page) == ['104']


def test_country_keeps_the_vote_and_close_goes_back(page):
    open_vote(page, '101')
    page.evaluate('__atlas.openCountry("India",false)')
    page.wait_for_selector('#card .ptab')
    assert page.evaluate('__atlas.un.UN.on') == '101' and vote(page, 'India') == 'A'
    t = page.inner_text('#card')
    assert 'THE VOTE ON THE MAP' in t and 'MOST OFTEN THE SAME' in t and 'VETOES' not in t
    assert t.count('Made-up vote on the colour of maps') == 2
    page.click('#close')
    assert page.inner_text('#sidehead') == 'UN VOTE' and page.evaluate('[__atlas.S.country,__atlas.sideOn()]') == [None, True]
    page.click('#close')
    assert not page.evaluate('__atlas.sideOn()') and page.evaluate('__atlas.un.UN.on') == '101'


def test_agreement_counts_only_votes_both_cast(page):
    # Assembly votes in the window: 101-105. India: A Y A Y Y; Brazil: X Y Y Y Y; United States: N N Y A N
    w = page.evaluate('(()=>{const s=__atlas.un.same("India");return [s.k,s.R.length,s.L.find(q=>q[0]==="Brazil"),s.L.find(q=>q[0]==="United States"),s.L.find(q=>q[0]==="Tuvalu")]})()')
    assert w == [5, 5, ['Brazil', 3, 4, 'Brazil'], ['United States', 0, 5, 'United States'], ['Tuvalu', 3, 5, None]]


def test_vetoes_in_the_country_tab(page):
    page.evaluate('__atlas.openCountry("Russia",false)')
    page.wait_for_selector('#card .ptab')
    t = page.inner_text('#card')
    assert '2 vetoes, to Dec 20, 2024, including those of the Soviet Union' in t
    page.evaluate('__atlas.openCountry("Puerto Rico",false)')
    assert 'is not a member state of the United Nations' in page.inner_text('#card')
    assert len(page.query_selector_all('.tabs .tab')) >= 9


def test_country_tab_from_another_mode(page):
    page.select_option('#mode', 'news')
    page.evaluate('__atlas.openCountry("Kenya",false)')
    page.click('[data-tab="un"]')
    page.wait_for_selector('#card .ptab')
    page.click('.unr[data-ungo="104"]')
    page.wait_for_function('__atlas.S.mode==="un"&&__atlas.un.UN.on==="104"')
    assert page.inner_text('#sidehead') == 'UN VOTE'
    page.select_option('#mode', 'news')
    assert page.evaluate('[__atlas.sideOn(),__atlas.S.ctab,document.querySelector("#unday").hidden,document.body.classList.contains("un")]') == [False, 'news', True, False]


def test_calendar(page):
    page.click('#unday')
    assert page.evaluate('document.activeElement.dataset.uncal') == '2024-12-20'
    assert page.inner_text('[data-uncal="2024-12-12"] small') == '3' and page.get_attribute('[data-uncal="2024-12-13"]', 'aria-disabled') == 'true'
    assert page.inner_text('#uncalst') == '5 recorded votes'
    for _ in range(8):
        page.keyboard.press('ArrowLeft')
    page.keyboard.press('Enter')
    assert page.is_hidden('#uncal') and ids(page) == ['101', '102', '103']
    assert page.inner_text('#unday') == 'DEC 12, 2024'
    page.click('#list [aria-label="Previous day with votes"]')
    assert ids(page) == ['104']
    page.click('#list [aria-label="Show every day"]')
    assert len(ids(page)) == 12 and page.inner_text('#unday') == 'CALENDAR'


def test_calendar_jumps_and_filter(page):
    page.click('[data-unbody="1"]')
    page.click('#unday')
    assert page.query_selector('[data-uncal="2024-12-12"] small') is None and page.inner_text('#uncalst') == '2 Council votes'
    page.select_option('#uncaly', '1971')
    assert page.inner_text('[data-uncal="1971-12-01"] small') == '1'
    page.select_option('#uncalm', '6')
    assert page.inner_text('[data-uncal="1971-06-03"] small') == '1'
    page.select_option('#uncaly', '1970')                          # before the first vote: stops at the oldest month
    assert page.evaluate('__atlas.un.UNC.m') == '1970-11'
    page.focus('#uncaly')
    page.keyboard.press('Escape')
    assert page.is_hidden('#uncal') and page.evaluate('document.activeElement.id') == 'unday'


def test_news_calendar_still_works(page):
    page.select_option('#mode', 'news')
    page.click('#day')
    assert page.is_visible('#cal') and page.is_hidden('#uncal')
    page.keyboard.press('Escape')
    page.select_option('#mode', 'un')
    assert page.is_hidden('#day') and page.is_visible('#unday')


def test_compare_over_a_vote(page):
    open_vote(page, '101')
    page.evaluate('(()=>{__atlas.openCountry("India",false)})()')
    page.click('.cmpb')
    page.evaluate('__atlas.openCountry("Brazil",false)')
    page.click('.cmpb')
    page.click('#cmptray [data-cmpo]')
    page.wait_for_function('__atlas.S.cmp.open')
    page.click('#close')
    assert page.inner_text('#sidehead') == 'UN VOTE' and not page.evaluate('__atlas.S.cmp.open')
    page.evaluate('localStorage.removeItem("atlas-cmp")')


def test_missing_data(browser, out):
    pg = boot(browser, out, status=404)
    assert 'no information' in pg.inner_text('#list').lower() and 'no information' in pg.inner_text('#legend').lower()
    pg.evaluate('__atlas.openCountry("India",false)')
    assert 'no information' in pg.inner_text('#card').lower()
    assert pg.errors == []
    pg.context.close()


def test_missing_roll_call(browser, out):
    pg = boot(browser, out)
    pg.evaluate('(()=>{const U=__atlas.un.UN;U.votes.clear();U.got.clear();U.files={};U.on=null})()')
    pg.unroute('**/data/unvotes/*')
    pg.route('**/data/unvotes/*', lambda r: r.fulfill(status=500))
    pg.evaluate('__atlas.un.open("101")')
    pg.wait_for_function('__atlas.un.UN.bad===true')
    pg.wait_for_function('/no information/i.test(document.querySelector("#card").innerText)&&/no information/i.test(document.querySelector("#legend").innerText)')
    assert pg.evaluate('__atlas.un.UN.map.size') == 0 and pg.errors == []
    pg.context.close()


def test_phone(browser, out):
    pg = boot(browser, out, phone=True)
    assert pg.is_visible('#legend') and pg.evaluate('document.documentElement.scrollWidth') <= 390
    assert pg.evaluate('(()=>{const r=document.querySelector("header .ctrl").getBoundingClientRect();return r.left>=0&&r.right<=391})()')
    pg.tap('#unday')
    box = pg.query_selector('#uncal').bounding_box()
    assert box['x'] >= 0 and box['x'] + box['width'] <= 390
    pg.tap('[data-uncal="2024-12-12"]')
    assert pg.evaluate('document.querySelector("#brief").classList.contains("up")') and ids(pg) == ['101', '102', '103']
    pg.wait_for_timeout(500)
    pg.tap('[data-un="102"]')
    pg.wait_for_function('__atlas.un.UN.on==="102"')
    assert pg.inner_text('#sidehead') == 'UN VOTE'
    pg.evaluate('document.querySelector("[data-unsub]").click()')
    assert not pg.evaluate('__atlas.sideOn()') and pg.evaluate('document.querySelector("#brief").classList.contains("up")')
    assert pg.errors == []
    pg.context.close()
