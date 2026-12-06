# Stacked story markers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let users reach every story in an overlapping stack of News markers: wheel (or Shift+wheel) and ↑/↓ cycle the hover preview on desktop, a swipe card does it on phones, the non-focused markers dim, and a ⚙ settings popup replaces the SFX button.

**Architecture:** All code lives in `site/index.html` (the app is one inline script). Stack grouping is a pure function over screen points; the hover pick (`mkPick`, once per pointer-move frame) asks `MK.stackAt` for the stack under the pointer and keeps the focus in one state object `STK`. Dimming is a new per-vertex float attribute `aD` on the two marker meshes (bracket + ripple), written only when the focus changes.

**Tech Stack:** vanilla JS + three.js shaders via globe.gl 2.46.2; pytest + Playwright (headless Chrome, SwiftShader) against `python -m http.server 8765 --directory site`.

**Spec:** `docs/superpowers/specs/2026-12-05-stacked-story-markers-design.md`

## Global Constraints

- ≥ 60 fps on phone and desktop; no per-frame work beyond today's one hit test per pointer-move frame; a focus change never calls `drawPolys` (no colour-layer repaint).
- Dim strength `MK.DIM = 0.3` (alpha multiplier for non-focused stack members).
- Overlap rule: two in-view markers overlap when screen distance < R₁ + R₂ (`m.R`: 16.1 / 20.7 / 26.45 px by level); stacks are connected components.
- Stack order = the app's `sorted()` order (level desc, `other` last, then news.json order).
- Wheel step threshold 100 (|deltaY| or |deltaX| accumulated), cooldown 120 ms between steps; read `deltaY || deltaX`.
- Focus memory: returning to the same stack (same sorted id list) within 2000 ms keeps the index.
- Settings key `localStorage['atlas-stackwheel']` = `'wheel'` (default) | `'shift'`.
- Stack behaviour only when `newsMode()` and not `S.el` (results map) — same gate as marker hover today.
- Phones = the app's `mobile()` (innerWidth ≤ 760). The wheel option row is hidden when `mobile()`.
- Monospace dark UI: reuse `.tip`, `.btn`, `var(--line)`, `var(--dim)`, `var(--diplomacy)`.
- House rules: no git commits until Uriel says "commit changes" (then one-sentence message, no co-author lines). Publish the artifact without asking (patch, `shared_live:"public"`, `artifact_title:"ATLAS"`). Anything found and not fixed → GitHub issue in `UriFuentes/atlasnet`.

## Review Focus

1. **Globe auto-rotation / fly-to while a stack is focused** — markers slide out from under the pointer; the focus must drop (dimming cleared, popup hidden) the frame the pointer is no longer on any stack member, not stay stuck dimmed. Test in Task 2: `test_rotation_clears_focus`.
2. **Day change, category filter or mode change while focused** — `MK.set` rebuilds the buffers; the new `aD` must start all-1 and `STK` must reset. Test in Task 1: `test_mkset_resets_dim`.
3. **A stack member is the selected story (`S.story`)** — dims when not focused, still gets its scan line; clicking opens the focused one, not the selected one. Test in Task 2: `test_selected_story_in_stack`.
4. **Trackpad bursts** — 20 small wheel events (deltaY 10 each) must advance exactly 2 steps, not 20, and must not zoom. Test in Task 2: `test_trackpad_burst`.
5. **Orbit (space) stories** have no ripple (`m.ri < 0`); dimming one must not write into the ripple buffer. Test in Task 1: `test_dim_space_story`.

---

## Test fixture (shared, written in Task 1)

`tests/test_stack_ui.py` boots like `tests/test_ally_ui.py` (`ARGS`, `boot()` waiting for `#boot.gone`, `pageerror` collection), and routes `**/data/news.json` to the real file with `days[0].stories` replaced by (fields copied from the real first story, then overridden):

| id | cat | level | lat, lng |
| --- | --- | --- | --- |
| `jer` | elections | 3 | 31.78, 35.22 |
| `ram` | diplomacy | 2 | 31.90, 35.20 |
| `gaz` | conflict | 2 | 31.50, 34.47 |
| `doh` | diplomacy | 1 | 25.29, 51.53 |
| `orb` | other | 1 | 40.00, 20.00, `space: true` (on screen, away from the stack) |

After boot: `world.controls().autoRotate=false`, `world.pointOfView({lat:31.8,lng:35.2,altitude:2.2},0)`, then wait until `MK.L.every(m=>m.on)` (except the ones not in view). Helper `scr(id)` = `page.evaluate('id=>__atlas.MK.scr(__atlas.MK.L.find(m=>m.s.id===id))', id)`.

---

### Task 1: Stack grouping and per-marker dimming

**Files:**
- Modify: `site/index.html` — MK block (lines ~555–625), `window.__atlas` (line ~1246)
- Test: `tests/test_stack_ui.py` (create, with the fixture above)

**Interfaces:**
- Produces:
  - `MK.DIM = 0.3`
  - `MK.scr(m) → [x:number, y:number]` client px of marker `m` (same projection as `MK.at`)
  - `MK.groups(pts: {x,y,R}[]) → number[][]` connected components (every index appears once; singletons included)
  - `MK.stackAt(cx, cy) → story[] | null` — the stack (≥ 2 in-view markers, in `sorted()` order) that contains `MK.at(cx,cy)`; `null` for a single marker or nothing
  - `MK.setDim(list: story[] | null, focus: story | null)` — `aD` = 1 for all, `MK.DIM` for `list` members ≠ `focus`; also reorders the bracket index so `focus`'s quad is drawn last; `null` clears
  - `MK.dimOf(s) → number` (reads the bracket `aD` for tests)
  - `__atlas.MK` already exposed; add `__atlas.sorted = sorted`

- [ ] **Step 1: Write the failing tests**

```python
def test_groups_chain(page):   # A–B and B–C overlap, A–C don't → one group; D alone
    g = page.evaluate('__atlas.MK.groups([{x:0,y:0,R:10},{x:18,y:0,R:10},{x:36,y:0,R:10},{x:200,y:0,R:10}])')
    assert sorted(map(sorted, g)) == [[0, 1, 2], [3]]

def test_stack_at(page):
    x, y = scr(page, 'ram')
    ids = page.evaluate('([x,y])=>(__atlas.MK.stackAt(x,y)||[]).map(s=>s.id)', [x, y])
    assert ids == ['jer', 'ram', 'gaz']
    x, y = scr(page, 'doh')
    assert page.evaluate('([x,y])=>__atlas.MK.stackAt(x,y)', [x, y]) is None

def test_set_dim(page):
    page.evaluate("()=>{const M=__atlas.MK,L=M.L.map(m=>m.s),f=id=>L.find(s=>s.id===id);M.setDim([f('jer'),f('ram'),f('gaz')],f('ram'))}")
    d = page.evaluate("()=>Object.fromEntries(__atlas.MK.L.map(m=>[m.s.id,__atlas.MK.dimOf(m.s)]))")
    assert d['ram'] == 1 and abs(d['jer'] - 0.3) < 1e-6 and abs(d['gaz'] - 0.3) < 1e-6 and d['doh'] == 1

def test_mkset_resets_dim(page):  # Review Focus 2
    page.evaluate("()=>{const M=__atlas.MK;M.setDim(M.L.map(m=>m.s),null);M.set(M.L.map(m=>m.s))}")
    assert page.evaluate("()=>__atlas.MK.L.every(m=>__atlas.MK.dimOf(m.s)===1)")

def test_dim_space_story(page):  # Review Focus 5
    page.evaluate("()=>{const M=__atlas.MK,L=M.L.map(m=>m.s);M.setDim(L,L.find(s=>s.id==='jer'))}")
    assert abs(page.evaluate("()=>__atlas.MK.dimOf(__atlas.MK.L.find(m=>m.s.id==='orb').s)") - 0.3) < 1e-6
    # ripple buffer length unchanged = only surface stories
    assert page.evaluate("()=>__atlas.MK.rip.geometry.attributes.aD.count") == 4 * 4
```

- [ ] **Step 2: Run** `python -m pytest tests/test_stack_ui.py -k "groups or stack_at or dim" -v` (server on :8765). Expected: FAIL (`MK.groups is not a function`).

- [ ] **Step 3: Implement.** In `MK.set` add `aD` (itemSize 1, all 1) to both geometries (`n*4` bracket, `r*4` ripple), keep `MK.D` / `MK.RD` = the attributes' own `.array`. Bracket shaders: `attribute float aD; varying float vD;` → `gl_FragColor=vec4(vC,a*vD)`; same in the ripple shaders. `MK.groups`: O(n²) union-find over ≤ ~25 points. `MK.stackAt` uses `MK.at` for the hit, `MK.scr` + `MK.groups` over `m.on` markers, `sorted()` for order. `MK.setDim` writes `MK.D` (and `MK.RD` via `m.ri` when ≥ 0), sets `needsUpdate` once per mesh, and rebuilds the bracket index with the focus quad's six indices last.

- [ ] **Step 4: Run** the same command. Expected: 5 passed, no page errors.

---

### Task 2: Desktop popup, wheel / keys cycling, click opens the focus

**Files:**
- Modify: `site/index.html` — marker hover block (`mkTip`, `mkPick`, globe `click` handler ~1236–1245), `onGlobeClick` (~748), CSS near `.tip` (~200)
- Test: `tests/test_stack_ui.py`

**Interfaces:**
- Consumes: `MK.stackAt`, `MK.setDim`, `MK.scr` (Task 1)
- Produces:
  - `STK = {list: story[]|null, i: number, acc: number, t: number, last: {key:string, i:number, at:number}|null}`
  - `stkFocus(list: story[]|null)` — sets/clears focus (applies 2 s memory, calls `MK.setDim`, renders popup)
  - `stkStep(d: 1|-1)` — wraps, re-renders popup and dim, `blip(940,.04)`
  - `stkWheelOn(e: WheelEvent) → boolean` — whether this event cycles (wheel mode: always over a stack; shift mode: only with `e.shiftKey`); Task 3 extends it via `S.wheel`
  - `mkTarget(cx, cy) → story|null` — the story a click at that point opens (`STK.list[STK.i]` if the hit is in the focused stack, else `MK.at`)
  - `__atlas.STK = STK`
- Popup footer markup (exact): `<div class="stk">◂ ${i+1} / ${n} ▸ <span>${S.wheel==='shift'?'⇧ scroll':'scroll'}</span></div>` appended to `mkTip`.

- [ ] **Step 1: Write the failing tests**

```python
def hover(page, id): x, y = scr(page, id); page.mouse.move(x, y); page.wait_for_timeout(80); return x, y

def test_popup_counter(page):
    hover(page, 'gaz')
    assert '1 / 3' in page.inner_text('.tip .stk')
    assert page.evaluate('__atlas.STK.list[0].id') == 'jer'

def test_wheel_cycles_not_zoom(page):
    hover(page, 'jer'); alt = page.evaluate('__atlas.world.pointOfView().altitude')
    page.mouse.wheel(0, 100); page.wait_for_timeout(150)
    assert page.evaluate('__atlas.STK.i') == 1 and page.evaluate('__atlas.world.pointOfView().altitude') == alt
    assert page.evaluate("__atlas.MK.dimOf(__atlas.STK.list[1])") == 1
    assert abs(page.evaluate("__atlas.MK.dimOf(__atlas.STK.list[0])") - 0.3) < 1e-6

def test_wraps_and_click_opens_focus(page):
    x, y = hover(page, 'jer'); n = page.evaluate('__atlas.STK.list.length')
    for _ in range(n): page.mouse.wheel(0, 100); page.wait_for_timeout(150)
    assert page.evaluate('__atlas.STK.i') == 0
    page.mouse.wheel(0, -100); page.wait_for_timeout(150)
    want = page.evaluate('__atlas.STK.list[__atlas.STK.i].id'); page.mouse.click(x, y); page.wait_for_timeout(100)
    assert page.evaluate('__atlas.S.story.id') == want

def test_keys_cycle(page):
    hover(page, 'jer'); page.keyboard.press('ArrowDown'); assert page.evaluate('__atlas.STK.i') == 1

def test_trackpad_burst(page):  # Review Focus 4
    hover(page, 'jer'); alt = page.evaluate('__atlas.world.pointOfView().altitude')
    for k in range(20): page.mouse.wheel(0, 10); page.wait_for_timeout(15 if k % 10 else 130)
    assert page.evaluate('__atlas.STK.i') == 2 and page.evaluate('__atlas.world.pointOfView().altitude') == alt

def test_leave_clears_and_memory(page):
    hover(page, 'jer'); page.mouse.wheel(0, 100); page.wait_for_timeout(150)
    hover(page, 'doh'); assert page.evaluate('__atlas.STK.list') is None
    assert page.evaluate("__atlas.MK.L.every(m=>__atlas.MK.dimOf(m.s)===1)")
    hover(page, 'jer'); assert page.evaluate('__atlas.STK.i') == 1          # back within 2 s
    hover(page, 'doh'); page.wait_for_timeout(2100); hover(page, 'jer'); assert page.evaluate('__atlas.STK.i') == 0

def test_single_marker_wheel_zooms(page):
    hover(page, 'doh'); alt = page.evaluate('__atlas.world.pointOfView().altitude')
    page.mouse.wheel(0, 200); page.wait_for_timeout(300)
    assert page.evaluate('__atlas.world.pointOfView().altitude') != alt

def test_rotation_clears_focus(page):  # Review Focus 1
    hover(page, 'jer'); page.evaluate("__atlas.world.pointOfView({lat:31.8,lng:60,altitude:2.2},0)"); page.wait_for_timeout(120)
    assert page.evaluate('__atlas.STK.list') is None and page.evaluate("__atlas.MK.L.every(m=>__atlas.MK.dimOf(m.s)===1)")

def test_selected_story_in_stack(page):  # Review Focus 3
    x, y = hover(page, 'jer')
    page.mouse.click(x, y); page.wait_for_timeout(100)        # selects jer
    hover(page, 'jer'); page.mouse.wheel(0, 100); page.wait_for_timeout(150)
    assert abs(page.evaluate("__atlas.MK.dimOf(__atlas.S.story)") - 0.3) < 1e-6
    page.mouse.click(x, y); page.wait_for_timeout(100); assert page.evaluate('__atlas.S.story.id') != 'jer'
```

(Each test starts with `reset(page)`: close the side panel, `pointOfView` back to the fixture view, move the mouse to a corner, wait 2.1 s only where memory matters.)

- [ ] **Step 2: Run** `python -m pytest tests/test_stack_ui.py -v`. Expected: Task 2 tests FAIL (`.tip .stk` not found).

- [ ] **Step 3: Implement.** `mkPick` calls `MK.stackAt` (gated as today) → `stkFocus`. While `STK.list` is set, `MK.br.onBeforeRender` re-runs the pick when the camera moved (compare `cam.position` to last), so rotation drops the focus (Review Focus 1). Wheel: `$('#globe').addEventListener('wheel', h, {capture:true, passive:false})`; when `STK.list && stkWheelOn(e)` → `preventDefault()`, `stopPropagation()`, accumulate `deltaY||deltaX` into `STK.acc`, step at |acc| ≥ 100 with the 120 ms cooldown, reset acc after the step. `keydown` ArrowUp/ArrowDown on `window` while `STK.list` → step + `preventDefault`. Both click paths use `mkTarget`. CSS `.tip .stk{margin-top:6px;font:11px "IBM Plex Mono",monospace;color:var(--dim)} .tip .stk span{color:var(--diplomacy)}`.

- [ ] **Step 4: Run** the full file. Expected: all pass, `page.errors == []`.

---

### Task 3: ⚙ Settings popup (Sound + wheel mode), replacing SFX

**Files:**
- Modify: `site/index.html` — header `.ctrl` (line ~251), sound block (~295–299), CSS, `stkWheelOn`, popup footer text
- Test: `tests/test_stack_ui.py`

**Interfaces:**
- Consumes: `stkWheelOn`, `STK` (Task 2)
- Produces: `S.wheel: 'wheel'|'shift'` (loaded from `atlas-stackwheel`), `#gear` button (`aria-label="Settings"`, `aria-expanded`), `#settings` popup (`role="dialog"`), inside it `#snd` (kept id, text `ON`/`OFF`, `aria-pressed`) and radios `name="stackwheel"` values `wheel`/`shift` inside `#setwheel` (row hidden when `mobile()`).
- Copy (exact): title `SETTINGS`; `Sound effects`; `Cycle stacked stories`; `Scroll wheel`; `Shift + scroll wheel`.

- [ ] **Step 1: Write the failing tests**

```python
def test_gear_replaces_sfx(page):
    assert page.is_visible('#gear') and not page.is_visible('#snd')
    page.click('#gear'); assert page.is_visible('#settings') and page.is_visible('#snd')
    page.click('#snd'); assert page.get_attribute('#snd', 'aria-pressed') == 'true'
    page.keyboard.press('Escape'); assert not page.is_visible('#settings')

def test_shift_mode(page):
    page.click('#gear'); page.check('input[name=stackwheel][value=shift]'); page.keyboard.press('Escape')
    assert page.evaluate("localStorage.getItem('atlas-stackwheel')") == 'shift'
    hover(page, 'jer'); assert '⇧ scroll' in page.inner_text('.tip .stk')
    alt = page.evaluate('__atlas.world.pointOfView().altitude')
    page.mouse.wheel(0, 200); page.wait_for_timeout(300)
    assert page.evaluate('__atlas.STK.i') == 0 and page.evaluate('__atlas.world.pointOfView().altitude') != alt
    page.keyboard.down('Shift'); page.mouse.wheel(0, 100); page.keyboard.up('Shift'); page.wait_for_timeout(150)
    assert page.evaluate('__atlas.STK.i') == 1

def test_setting_persists(browser):
    pg = boot(browser, storage=[['atlas-stackwheel', 'shift']])
    assert pg.evaluate('__atlas.S.wheel') == 'shift'; pg.context.close()
```

- [ ] **Step 2: Run** `python -m pytest tests/test_stack_ui.py -k "gear or shift or persists" -v`. Expected: FAIL (`#gear` missing).

- [ ] **Step 3: Implement.** Replace the header SFX button with `<button class="btn" id="gear" aria-label="Settings" aria-expanded="false">⚙</button>`; the popup is absolutely positioned under it (right-aligned, `.tip`-style panel, `z-index` above the side panels), closes on outside click / Esc. Move the existing `#snd` click handler unchanged except the text (`ON`/`OFF`). `stkWheelOn(e)` returns `S.wheel==='shift' ? e.shiftKey : true`. Restore the setting at boot next to the other `localStorage` reads.

- [ ] **Step 4: Run** the full file. Expected: all pass.

---

### Task 4: Phone swipe card

**Files:**
- Modify: `site/index.html` — globe click handler / `mkTarget` path, new `#mkcard` element + CSS, `ctr` `'start'` listener (~315)
- Test: `tests/test_stack_ui.py`

**Interfaces:**
- Consumes: `MK.stackAt`, `MK.scr`, `stkFocus`, `stkStep` (Tasks 1–2)
- Produces: `#mkcard` (`role="dialog"`) containing `.mkb` (headline + `<small>` place · category, tap = open), `button.prev` `‹`, `button.next` `›`, counter `i / n`; `stkCard(list)` shows it anchored above the stack's first member (`MK.scr`), below if < 8 px room; `stkCardClose()`.

- [ ] **Step 1: Write the failing tests** (fixture booted at `{'width': 390, 'height': 844}`, `has_touch=True` context; use `page.mouse.click` at `scr`)

```python
def test_phone_tap_stack_opens_card(phone):
    x, y = scr(phone, 'jer'); phone.mouse.click(x, y); phone.wait_for_timeout(100)
    assert phone.is_visible('#mkcard') and phone.evaluate('__atlas.S.story') is None
    assert '1 / ' in phone.inner_text('#mkcard')

def test_phone_arrows_swipe_and_open(phone):
    x, y = scr(phone, 'jer'); phone.mouse.click(x, y); phone.click('#mkcard button.next')
    assert phone.evaluate('__atlas.STK.i') == 1
    b = phone.locator('#mkcard .mkb').bounding_box(); cx, cy = b['x'] + b['width']/2, b['y'] + b['height']/2
    phone.mouse.move(cx + 60, cy); phone.mouse.down(); phone.mouse.move(cx - 60, cy, steps=5); phone.mouse.up()
    assert phone.evaluate('__atlas.STK.i') == 2
    want = phone.evaluate('__atlas.STK.list[2].id'); phone.click('#mkcard .mkb')
    assert phone.evaluate('__atlas.S.story.id') == want and not phone.is_visible('#mkcard')

def test_phone_single_marker_opens(phone):
    x, y = scr(phone, 'doh'); phone.mouse.click(x, y); phone.wait_for_timeout(100)
    assert phone.evaluate('__atlas.S.story.id') == 'doh'

def test_phone_tap_elsewhere_closes(phone):
    x, y = scr(phone, 'jer'); phone.mouse.click(x, y); phone.mouse.click(20, 400)
    assert not phone.is_visible('#mkcard') and phone.evaluate("__atlas.MK.L.every(m=>__atlas.MK.dimOf(m.s)===1)")
```

- [ ] **Step 2: Run** `python -m pytest tests/test_stack_ui.py -k phone -v`. Expected: FAIL (`#mkcard` missing).

- [ ] **Step 3: Implement.** On `mobile()`, the globe click path: `MK.stackAt` hit → `stkFocus(list)` + `stkCard(list)` and don't open; single → open as today. Swipe: pointerdown/up on `.mkb`, |dx| ≥ 40 px → `stkStep(dx<0?1:-1)` and suppress the tap; tap (|dx| < 8) → `openStory(STK.list[STK.i],true)` + close. A tap outside the card or `ctr` `'start'` (globe drag) → `stkCardClose()` + `stkFocus(null)`. Card style: `.tip` panel, max-width `min(320px, 100vw - 16px)`, arrows 34 px tall (`.btn`).

- [ ] **Step 4: Run** the full file. Expected: all pass.

---

### Task 5: Frame time, docs, publish

**Files:**
- Create: `tests/perf_stack.py`
- Modify: `CLAUDE.md` (App structure: Story markers bullet + header/settings), `docs/superpowers/specs/...` status line

- [ ] **Step 1: Write `tests/perf_stack.py`** (style of `tests/perf_ally.py`): fixture view, hover `jer`, record rAF deltas for 3 s idle, then 3 s while dispatching `mouse.wheel(0,100)` every 150 ms. Print both medians and p95.

- [ ] **Step 2: Run** `python tests/perf_stack.py`. Expected: cycling median ≤ idle median × 1.10 + 1 ms, p95 ≤ idle p95 × 1.15, no page errors. If not, profile `stkStep`/`setDim` before going on (no `drawPolys` in the call tree).

- [ ] **Step 3: Run** `python -m pytest tests/test_stack_ui.py tests/test_ally_ui.py -v`. Expected: all pass (Alliances unaffected by the header change).

- [ ] **Step 4: Check in the browser pane** (preview `atlas`): desktop hover over Israel stack — screenshot of popup + dimming; phone preset — screenshot of the card. Reset viewport to desktop.

- [ ] **Step 5: Update `CLAUDE.md`** (Story markers bullet: stacks, `STK`, `aD` dimming, wheel/Shift setting, phone card; header: ⚙ settings with Sound + wheel option) and set the spec status to "built".

- [ ] **Step 6: Publish** `site/index.html` → `index.html` with `publish_files` (mode `patch`, `base_version` from `get_artifact`, `shared_live:"public"`, `artifact_title:"ATLAS"`). On 409: re-read live `index.html`, redo the change on it.

- [ ] **Step 7: Log** anything left unfixed as a GitHub issue (`gh issue list` first). Ask Uriel before committing.
