"""Briefing calendar (header, News mode): which days are selectable, older months loaded from the database on demand,
keyboard, and the fallback without a database.
Needs the local server: python -m http.server 8765 --directory site. GLOBE_GL=<globe.gl.min.js> serves globe.gl from a
local copy where jsDelivr can't be reached."""
import copy
import json
import os
import pathlib
import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
NEWS = json.loads((pathlib.Path(__file__).resolve().parent.parent / 'site/data/news.json').read_text(encoding='utf-8'))
BASE = NEWS['days'][0]['stories'][0]


def day(date, thread=()):
    s = copy.deepcopy(BASE)
    s.update(id='s-' + date, headline='Headline ' + date, thread=list(thread), conflict=[])
    return {'date': date, 'stories': [s]}


SAVED = {**NEWS, 'days': [day('2026-12-03')]}
# 7 newest (17-23 Dec), older December days with a hole on the 10th, late November, nothing in October, two in September
DATES = [f'2026-12-{d:02}' for d in range(17, 24)] + [f'2026-12-{d:02}' for d in range(4, 17) if d != 10] + \
        [f'2026-11-{d:02}' for d in range(20, 31)] + ['2026-09-08', '2026-09-09']
DB = [day(d, [{'date': '2026-11-28', 'id': 's-2026-11-28'}] if d == '2026-12-17' else ()) for d in DATES]
FAKE_DB = '''docs=>{window.__q=[];const snap=a=>({docs:a.map(d=>({data:()=>d}))});
 const col=(w,o,n)=>({where:(f,op,v)=>col([...w,[op,v]],o,n),orderBy:(f,d)=>col(w,d,n),limit:k=>col(w,o,k),
  get:async()=>{__q.push(w.map(x=>x.join('')).join(' ')||o);if(window.__fail)throw Error('down');
   return snap(docs.filter(d=>w.every(([op,v])=>op==='>='?d.date>=v:d.date<v)).sort((a,b)=>(a.date<b.date?-1:1)*(o==='desc'?-1:1)).slice(0,n))}});
 window.claude={use:async()=>({collection:()=>col([],'asc',100),doc:()=>({get:async()=>({exists:false})})})}}'''


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


def boot(browser, db=True, vp=None):
    ctx = browser.new_context(viewport=vp or {'width': 1440, 'height': 900})
    pg = ctx.new_page()
    if os.environ.get('GLOBE_GL'):
        pg.route('**/globe.gl.min.js', lambda r: r.fulfill(path=os.environ['GLOBE_GL'], content_type='application/javascript'))
        pg.route('**/fonts.g*/**', lambda r: r.abort())
    pg.route('**/data/news.json', lambda r: r.fulfill(body=json.dumps(SAVED), content_type='application/json'))
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    if db:
        pg.add_init_script(f'({FAKE_DB})({json.dumps(DB)})')
    pg.goto(URL)
    pg.wait_for_function('__atlas.S.booted', timeout=90000)
    return pg


@pytest.fixture
def page(browser):
    pg = boot(browser)
    yield pg
    assert pg.errors == []
    pg.context.close()


def ready(pg):
    pg.wait_for_function('!document.querySelector("#calst").textContent.startsWith("Loading")')


def enabled(pg):
    return pg.eval_on_selector_all('#calg [data-cal]:not([aria-disabled])', 'a=>a.map(b=>b.dataset.cal).sort()')


def current(pg):
    return pg.evaluate('__atlas.S.news.days[__atlas.S.day].date')


def test_month_shows_only_days_with_a_briefing(page):
    assert page.text_content('#day') == 'WED, DEC 23'
    page.click('#day')
    ready(page)
    assert page.text_content('#calm') == 'DECEMBER 2026'
    assert enabled(page) == ['2026-12-03'] + sorted(d for d in DATES if d.startswith('2026-12'))
    assert page.get_attribute('[data-cal="2026-12-23"]', 'aria-pressed') == 'true'
    # 1 December 2026 is a Tuesday: third column of a Sunday-first week
    assert page.evaluate('getComputedStyle(document.querySelector("[data-cal=\'2026-12-01\']")).gridColumnStart') == '3'
    assert page.is_disabled('#calnext')


def test_picking_a_day_and_latest(page):
    page.click('#day')
    ready(page)
    page.click('[data-cal="2026-12-10"]', force=True)  # no briefing: nothing happens
    assert page.is_visible('#cal') and current(page) == '2026-12-23'
    page.click('[data-cal="2026-12-05"]')
    assert page.is_hidden('#cal') and current(page) == '2026-12-05'
    assert page.text_content('#day') == 'SAT, DEC 5'
    assert 'Headline 2026-12-05' in page.text_content('#list')
    page.click('#day')
    page.click('#callast')
    assert current(page) == '2026-12-23'


def test_older_months_load_once_and_stop_at_the_first_briefing(page):
    assert page.evaluate('__q.length') == 1  # boot reads the newest 7 only
    page.click('#day')
    page.wait_for_function('!document.querySelector("#calprev").disabled')
    seen = []
    for _ in range(3):
        page.click('#calprev')
        ready(page)
        seen.append((page.text_content('#calm'), page.text_content('#calst'), len(enabled(page))))
    assert seen == [('NOVEMBER 2026', '11 briefings', 11), ('OCTOBER 2026', 'No briefings', 0), ('SEPTEMBER 2026', '2 briefings', 2)]
    assert page.is_disabled('#calprev')
    n = page.evaluate('__q.length')
    page.click('#calnext')
    page.click('#calnext')
    assert page.evaluate('__q.length') == n
    assert current(page) == '2026-12-23'  # loading days doesn't move the day on screen
    page.click('[data-cal="2026-11-25"]')
    assert current(page) == '2026-11-25'


def test_failed_month_can_be_retried(page):
    page.click('#day')
    page.wait_for_function('!document.querySelector("#calprev").disabled')
    page.evaluate('window.__fail=true')
    page.click('#calprev')
    page.wait_for_function('document.querySelector("#calst").textContent.startsWith("Could not")')
    page.evaluate('window.__fail=false')
    page.click('#calnext')
    page.click('#calprev')
    ready(page)
    assert page.text_content('#calst') == '11 briefings'


def test_keyboard(page):
    page.focus('#day')
    page.keyboard.press('Enter')
    ready(page)
    page.keyboard.press('ArrowUp')
    page.keyboard.press('ArrowLeft')
    assert page.evaluate('document.activeElement.dataset.cal') == '2026-12-15'
    page.keyboard.press('PageUp')
    ready(page)
    assert page.evaluate('document.activeElement.dataset.cal') == '2026-11-15'
    page.keyboard.press('Escape')
    assert page.is_hidden('#cal') and page.evaluate('document.activeElement.id') == 'day'
    page.keyboard.press('Enter')
    page.keyboard.press('ArrowLeft')
    page.keyboard.press('Enter')
    assert current(page) == '2026-12-22'


def test_thread_link_loads_its_month(page):
    page.click('#day')
    ready(page)
    page.click('[data-cal="2026-12-17"]')
    page.click('#list [data-id="s-2026-12-17"]')
    page.click('#card [data-day="2026-11-28"]')
    page.wait_for_function('__atlas.S.story&&__atlas.S.story.id==="s-2026-11-28"')
    assert current(page) == '2026-11-28'


def test_closes_outside_and_in_other_modes(page):
    page.click('#day')
    page.mouse.click(720, 500)
    assert page.is_hidden('#cal')
    page.click('#day')
    page.select_option('#mode', 'econ')
    assert page.is_hidden('#cal') and page.is_hidden('#day')


def test_without_a_database(browser):
    pg = boot(browser, db=False)
    pg.click('#day')
    assert enabled(pg) == ['2026-12-03']
    assert pg.is_disabled('#calprev') and pg.is_disabled('#calnext')
    assert pg.errors == []
    pg.context.close()


@pytest.mark.parametrize('w', [360, 390])
def test_fits_a_phone(browser, w):
    pg = boot(browser, vp={'width': w, 'height': 780})
    pg.click('#day')
    ready(pg)
    r = pg.evaluate('(()=>{const c=document.querySelector("#cal").getBoundingClientRect(),g=document.querySelector("#gear").getBoundingClientRect();return [c.left,c.right,g.right]})()')
    assert r[0] >= 0 and r[1] <= w and r[2] <= w
    # the button shows a short date that fits, also for a day of another year
    fits = '(()=>{const b=document.querySelector("#day");return b.scrollWidth<=b.clientWidth&&document.querySelector("#gear").getBoundingClientRect().right<=innerWidth})()'
    assert pg.evaluate(fits)
    assert pg.inner_text('#day') == 'DEC 23'
    # pretend it is next year
    pg.evaluate('(()=>{const D=Date,y=D.prototype.getFullYear;D.prototype.getFullYear=function(){return y.call(this)+(Math.abs(this-D.now())<1e4?1:0)}})()')
    pg.click('[data-cal="2026-12-22"]')
    assert pg.text_content('#day') == 'TUE, DEC 22, 2026' and pg.inner_text('#day') == 'DEC 22'
    assert pg.evaluate(fits)
    pg.context.close()
