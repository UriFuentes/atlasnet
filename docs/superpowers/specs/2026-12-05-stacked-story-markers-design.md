# Stacked story markers: scroll to cycle — design

Date: 2026-12-05 · Status: built and published 2026-12-05 (artifact version 1796525029-acb6) · approved by Uriel 2026-12-05 · plan: docs/superpowers/plans/2026-12-05-stacked-story-markers.md

## Why
In dense areas (Israel/Palestine, the Gulf) the News markers' lock-on brackets overlap at the current zoom. Hover and click
pick only the nearest marker (`MK.at`), so the stories underneath can't be reached without zooming in. Uriel wants every story in an
overlapping stack reachable from the same spot.

## Goals
- Hovering any marker of an overlapping stack shows the story preview, and the scroll wheel steps through the stack's stories.
- The focused story is the one a click opens.
- While a stack is focused, its other markers are dimmed. The dimming follows the focus.
- Phones get the same idea with taps and swipes.
- A new settings popup (gear, top right) holds Sound effects (moved from the SFX button) and the wheel option.

## Non-goals / anti-goals
- No change to single, non-overlapping markers. They keep today's hover and click behaviour.
- No per-frame work over all markers beyond today's one hit test per pointer move (60 fps rule). Changing the focus must not repaint the colour layer.
- No spreading or "spidering" the markers apart. They stay where the story happened.

## Decided (by Uriel)
| Topic | Decision |
| --- | --- |
| Wheel over a stack | Default: the wheel cycles stories and zoom pauses while the pointer is over a stack. The wheel zooms everywhere else. Option in settings: **Shift + wheel** cycles and the plain wheel always zooms. |
| Phones | The first tap on a stack shows the preview card with ‹ › arrows. Swipe it or tap the arrows to cycle, and tap the card to open the story. A tap on a single marker opens it at once, as today. |
| Dimming | Only the stack's non-focused markers dim (brackets + ripple, ~30%). The rest of the globe is unchanged. |
| Order | Biggest story first (marker level 3 → 1). |
| Settings | A gear button **replaces the SFX button**. The popup holds Sound effects on/off plus the "Cycle stacked stories: Scroll wheel / Shift + scroll wheel" option. |

## Approaches considered (wheel)
1. **Wheel cycles, zoom paused over a stack** — easy to discover, but you have to move off the stack to zoom. *Picked as the default.*
2. Wheel cycles, then zooms past the last/first story — no dead end, but it's easy to zoom by accident. Rejected.
3. **Shift + wheel cycles** — zoom is never interrupted, but people will find it less easily. *Kept as the settings option.*

## Design
**Stack detection.** Two in-view markers overlap when their screen distance is under R₁ + R₂ (the bracket half-sizes 16.1/20.7/26.45 px).
A stack is a connected group, so chains count: A–B and B–C make one stack of three. It's computed in the existing hover pick (`mkPick`, once per
pointer-move frame) over the in-view markers only (~20/day), and also when the view moves while a stack is focused (rotation/zoom can
split or merge stacks, and the focus stays on the same story if it is still in the stack).

**Desktop popup.** This is the existing `mkTip` (headline, place · category) plus a footer `◂ 2 / 3 ▸  scroll` (`⇧ scroll` in Shift mode),
shown only for stacks. The first story shown is the biggest. Scrolling down goes to the next story, scrolling up to the previous one, and it wraps.
A click on any marker of the stack opens the focused story.

**Wheel handling.** A `wheel` listener on `#globe` in the capture phase (`passive:false`). Over a stack (and with Shift held in Shift mode) it
calls `preventDefault` + `stopPropagation`, so globe.gl's zoom never sees the event, and steps the focus. Deltas are accumulated so that a trackpad
gives about one step per notch's worth of scrolling (≈100 px, short cooldown) instead of one per event. Shift+wheel arrives as `deltaX` in Chromium on
Windows, so both axes are read.

**Dimming.** A per-marker dim value goes in a new float attribute on the bracket and ripple meshes (`aK` is full: R, t0, on, selected). Both shaders
multiply their alpha by it. A focus change writes the stack's entries and sets one `needsUpdate`. The focused marker draws last so it sits on top.
Leaving the stack clears the dimming.

**Phones.** If the tap hits a stack, the card opens anchored above the stack (below it if there's no room) with ‹ › buttons and a swipe handler.
A tap on the card opens the story, and a tap elsewhere or a globe drag closes the card. Dimming works the same way.

**Settings popup.** The ⚙ button takes the SFX button's place in the header. The popup uses the same dark panel style and closes on an outside click or Esc.
- Sound effects: on/off (same state and `localStorage` as today's SFX button).
- Cycle stacked stories: Scroll wheel / Shift + scroll wheel, saved in `localStorage` `atlas-stackwheel`. Hidden on touch-only devices.

## My calls (correct any)
- **Ties in order:** all markers on the globe are from one day and stories have no time of day, so "newest" can't break ties. Equal-level stories
  keep the briefing's order (their order in `news.json`).
- Coming back to the same stack within ~2 s keeps the focus where you left it. After that it starts again at the biggest story.
- ↑/↓ keys also cycle while the pointer is over a stack.
- A stack's dimming and popup apply in News mode only, and not while the election results map is on (same as today's marker hover).
- The selected story's own scan line and highlight are unchanged. If the selected story is in a stack, it still dims when it isn't focused.

## Left to the builder
- The exact dim value (start at 0.3 and tune by eye), the wheel step threshold, and the card's swipe distance.
- Tests: a Playwright script that puts two stories close together, checks the counter, scrolls, checks which story a click opens and checks the dim
  attribute values, and measures frame time while scrolling (must stay ≥ 60 fps).
