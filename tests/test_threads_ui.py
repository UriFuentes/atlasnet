"""Story threads: the timeline in the story card, older months read from the database when a thread needs them, the way back, and the
DAY marks in the left list. Every story here is made up.
Needs the local server: python -m http.server 8765 --directory site. GLOBE_GL=<globe.gl.min.js> serves globe.gl from a local copy."""
import json
import pytest
from playwright.sync_api import sync_playwright
from tests.test_calendar_ui import ARGS, BASE, FAKE_DB, NEWS, URL

VPS = {'desktop': {'viewport': {'width': 1440, 'height': 900}},
       'phone': {'viewport': {'width': 390, 'height': 844}, 'has_touch': True, 'is_mobile': True}}


def st(sid, date, head, thread=(), countries=('Iran',), cat='conflict', level=2):
    """a made-up story; thread = 'MM-DD:id' strings"""
    return date, {**BASE, 'id': sid, 'headline': head, 'thread': [{'date': '2026-' + t[:5], 'id': t[6:]} for t in thread], 'conflict': [],
                  'countries': list(countries), 'cat': cat, 'level': level, 'place': 'Testville', 'summary': 'Made up.', 'why': 'Made up.'}


STORIES = [
    # a long thread: each day links the day before; the 18th links into days that aren't loaded at boot
    st('ferry-24', '2026-12-24', 'Harbour ferry strike enters second week', ['12-23:ferry-23', '12-22:ferry-22']),
    st('ferry-23', '2026-12-23', 'Harbour ferry strike talks collapse', ['12-22:ferry-22', '12-22:summit-22']),
    st('ferry-22', '2026-12-22', 'Harbour ferry strike widens to cargo', ['12-21:ferry-21']),
    st('summit-22', '2026-12-22', 'Leaders gather for alliance summit', ['12-20:summit-20'], ('France',), 'diplomacy'),
    st('ferry-21', '2026-12-21', 'Harbour ferry strike: army on standby', ['12-20:summit-20', '12-20:ferry-20']),
    st('summit-20', '2026-12-20', 'Summit agenda leaves out budget', [], ('Iran', 'France'), 'diplomacy'),
    st('ferry-20', '2026-12-20', 'Harbour ferry strike hits commuters', ['12-19:ferry-19']),
    st('ferry-19', '2026-12-19', 'Harbour ferry strike begins', ['12-18:ferry-18']),
    st('ferry-18', '2026-12-18', 'Harbour ferry strike vote passes', ['11-29:ferry-1129']),
    st('ferry-1129', '2026-11-29', 'Harbour ferry union threatens strike', ['11-28:ferry-1128']),
    st('ferry-1128', '2026-11-28', 'Harbour ferry pay offer rejected'),
    # targets that don't exist (a lost day, an unknown id), a link to itself, to a later day and in a circle
    st('gone-24', '2026-12-24', 'Lighthouse repair delayed', ['12-23:nope', '12-14:lost-14', '12-13:lost-13'], ('Chile',), 'other'),
    st('loop-24', '2026-12-24', 'Circular bridge survey ends', ['12-24:loop-24', '12-23:loop-23', '12-23:loop-23'], ('Peru',)),
    st('loop-23', '2026-12-23', 'Circular bridge survey goes on', ['12-24:loop-24', '12-22:loop-22'], ('Peru',)),
    st('loop-22', '2026-12-22', 'Circular bridge survey starts', ['12-23:loop-23', '12-24:loop-24'], ('Peru',)),
    st('solo-24', '2026-12-24', 'Museum reopens <b>today</b>', [], ('Italy',), 'other'),
    # direct target in an older month
    st('deep-24', '2026-12-24', 'Glacier drill reaches bedrock', ['11-28:deep-1128'], ('Iceland',), 'other'),
    st('deep-1128', '2026-11-28', 'Glacier drill sets off', [], ('Iceland',), 'other'),
]


def db():
    by = {f'2026-12-{d}': [] for d in range(18, 25)}
    for d, s in STORIES:
        by.setdefault(d, []).append(s)
    return [{'date': d, 'stories': s} for d, s in by.items()]


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


@pytest.fixture(params=['desktop', 'phone'])
def page(browser, request):
    ctx = browser.new_context(**VPS[request.param])
    pg = ctx.new_page()
    pg.kind = request.param
    pg.route('**/data/news.json', lambda r: r.fulfill(body=json.dumps({**NEWS, 'days': [{'date': '2026-12-03', 'stories': []}]}), content_type='application/json'))
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.add_init_script(f'({FAKE_DB})({json.dumps(db())})')
    pg.goto(URL)
    pg.wait_for_function('__atlas.S.booted', timeout=90000)
    yield pg
    assert pg.errors == []
    ctx.close()


def open_(pg, sid):
    pg.evaluate('i=>document.querySelector(`#list [data-id="${i}"]`).click()', sid)


def at(pg):
    return pg.evaluate('[__atlas.S.news.days[__atlas.S.day].date,__atlas.S.story&&__atlas.S.story.id]')


def rows(pg):
    """ids in the timeline, the story on screen in brackets"""
    return pg.evaluate('[...document.querySelectorAll("#thr li>*")].map(e=>e.dataset.sid||"["+__atlas.S.story.id+"]")')


def settled(pg):
    pg.wait_for_function('!document.querySelector("#thr").textContent.includes("Loading")')


def test_timeline_in_the_loaded_days(page):
    assert page.evaluate('__q.length') == 1
    open_(page, 'ferry-24')
    # collapsed: this story and the four before it; the off-topic summit is left out, a day's best match is taken instead
    assert rows(page) == ['[ferry-24]', 'ferry-23', 'ferry-22', 'ferry-21', 'ferry-20']
    assert page.inner_text('.thrh span:last-child') == 'DAY 7 · SINCE DEC 18'
    page.click('[data-thrall]')
    assert rows(page)[5:] == ['ferry-19', 'ferry-18']
    assert page.get_attribute('[data-thrall]', 'aria-expanded') == 'true'
    assert page.evaluate('document.activeElement.hasAttribute("data-thrall")')
    assert page.evaluate('__q.length') == 1  # nothing read without asking
    assert page.get_attribute('#thr [data-sid="ferry-23"]', 'aria-label') == 'DEC 23, Conflict & security, level 2 of 3: Harbour ferry strike talks collapse'


def test_hop_and_way_back(page):
    open_(page, 'ferry-24')
    page.click('[data-thrall]')
    page.evaluate('document.querySelector("#thr").scrollIntoView()')
    top = page.evaluate('document.querySelector("#card").scrollTop')
    page.evaluate('document.querySelector(`#thr [data-sid="ferry-19"]`).click()')  # page.click would scroll the card first
    assert at(page) == ['2026-12-19', 'ferry-19']
    assert page.evaluate('document.body.classList.contains("sideopen")&&document.querySelector("#card").scrollTop===0')
    assert page.inner_text('#day').startswith('SAT, DEC 19' if page.kind == 'desktop' else 'DEC 19')
    # later reports come from the same links read backwards
    assert rows(page) == ['ferry-24', 'ferry-23', 'ferry-22', 'ferry-21', 'ferry-20', '[ferry-19]', 'ferry-18']
    # another hop: the way back still leads to where the reader started
    page.click('#thr [data-sid="ferry-21"]')
    assert at(page) == ['2026-12-21', 'ferry-21']
    assert 'Back to DEC 24' in page.inner_text('.thrb')
    assert page.evaluate('document.activeElement.className') == 'thrb'
    page.keyboard.press('Enter')
    assert at(page) == ['2026-12-24', 'ferry-24']
    assert page.locator('.thrb').count() == 0
    assert abs(page.evaluate('document.querySelector("#card").scrollTop') - top) < 2
    assert page.evaluate('document.activeElement.dataset.sid') == 'ferry-21'
    # opening something else ends the tour
    page.click('#thr [data-sid="ferry-23"]')
    open_(page, 'loop-23')
    assert page.locator('.thrb').count() == 0


def test_older_month_by_button(page):
    open_(page, 'ferry-24')
    page.click('[data-thrall]')
    page.click('[data-thrmore="2026-11"]')
    page.wait_for_selector('#thr [data-sid="ferry-1129"]')
    assert rows(page)[-3:] == ['ferry-18', 'ferry-1129', 'ferry-1128']
    assert page.locator('[data-thrmore]').count() == 0
    assert page.inner_text('.thrh span:last-child') == 'DAY 9 · SINCE NOV 28'
    assert page.text_content('#list [data-id="ferry-24"] .thm') == 'DAY 9'
    assert page.evaluate('__q.length') == 2
    page.click('#thr [data-sid="ferry-1128"]')
    assert at(page) == ['2026-11-28', 'ferry-1128']
    page.click('.thrb')
    assert at(page) == ['2026-12-24', 'ferry-24']


def test_direct_target_in_an_older_month_loads_itself(page):
    open_(page, 'deep-24')
    settled(page)
    assert rows(page) == ['[deep-24]', 'deep-1128']


def test_failed_load_and_retry(page):
    page.evaluate('window.__fail=true')
    open_(page, 'deep-24')
    page.wait_for_selector('#thr [data-thrmore]')
    assert 'Could not load older briefings' in page.inner_text('#thr')
    assert rows(page) == ['[deep-24]']
    page.evaluate('window.__fail=false')
    page.click('#thr [data-thrmore]')
    page.wait_for_selector('#thr [data-sid="deep-1128"]')
    assert 'Could not' not in page.inner_text('#thr')


def test_loading_state_and_moving_on_meanwhile(page):
    # both cards open in one task, so the older month can't have arrived in between
    first, then = page.evaluate('''()=>{const o=i=>{document.querySelector(`#list [data-id="${i}"]`).click();return document.querySelector('#thr').textContent.trim()};
      return [o('deep-24'),o('solo-24')]}''')
    assert first.endswith('Loading older briefings…') and then == ''
    page.wait_for_function('__atlas.S.news.days.length>8')
    page.wait_for_timeout(200)
    # the late answer doesn't write into the card of the story opened since
    assert page.text_content('#thr').strip() == '' and at(page)[1] == 'solo-24'
    assert page.inner_text('#card h2') == 'Museum reopens <b>today</b>'


def test_missing_targets_are_named_not_linked(page):
    open_(page, 'gone-24')
    settled(page)
    assert rows(page) == ['[gone-24]']
    # 23 Dec exists but holds no such story; 13 and 14 Dec have no briefing
    assert 'Earlier coverage (DEC 13 to DEC 23) is not stored.' in page.inner_text('#thr')
    assert page.locator('#thr button').count() == 0


def test_cycles_and_doubled_links(page):
    open_(page, 'loop-24')
    assert rows(page) == ['[loop-24]', 'loop-23', 'loop-22']
    page.click('#thr [data-sid="loop-22"]')  # its links to a later day are ignored, not shown as earlier coverage
    assert rows(page) == ['loop-24', 'loop-23', '[loop-22]']


def test_list_marks_and_modes(page):
    marks = page.evaluate('Object.fromEntries([...document.querySelectorAll("#list .item")].map(b=>[b.dataset.id,(b.querySelector(".thm")||{}).textContent||""]))')
    assert marks == {'ferry-24': 'DAY 7', 'gone-24': 'DAY 4', 'loop-24': 'DAY 3', 'solo-24': '', 'deep-24': 'DAY 2'}
    # nothing sticks out of the list or the card
    open_(page, 'ferry-24')
    assert page.evaluate('["#list","#card"].every(s=>{const e=document.querySelector(s);return e.scrollWidth<=e.clientWidth})')
    page.evaluate('document.querySelector("#close").click()')
    page.select_option('#mode', 'econ')
    page.select_option('#mode', 'news')
    assert page.locator('#list .thm').count() == 4
