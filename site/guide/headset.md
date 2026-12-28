# In a headset: VR and AR

Everything Lory draws runs in a headset as it runs on a screen. Nothing is
rebuilt for VR or AR: Lory reads a headset's controllers as it reads a mouse,
so every control, chart, map and scene works there.

## Entering a headset

A page built with `crow build --target web` enters a headset in one of two
ways:

- **The page's own buttons.** Enter VR shows where a headset can be entered,
  and Enter AR where one can show the room through the drawing.
- **A button the program draws.** When it is pressed, the program paints
  `[["@vr"]]` or `[["@ar"]]`. A browser enters only on the reader's press.
  If none can be entered, a later frame says so.

Each frame tells the program where it is:

| Field | What it says |
|---|---|
| `xr` | A headset shows this frame |
| `vr` | A headset can be entered |
| `ar` | A headset can be entered with the room seen through the drawing |
| `blend` | What is behind the drawing: `opaque` on a screen and in VR, `alpha-blend` or `additive` in AR |

## How things behave

- **Where the page is.** The page is drawn on a panel 2 m wide, 1.5 m ahead
  of the reader, with its top 1.8 m up. A program can instead stand several
  panels around the reader (`lory.xr`'s room, and the `window` package).
- **Pointing and pressing.** A controller's ray is the pointer where it
  meets the panel, and its trigger presses. The trigger held while the ray
  moves drags: sliders, sortable lists, carousels, maps and cards. The ray
  resting on a control is a hover, so hover states light up and tips show.
  A dot marks where the ray meets the panel.
- **Scrolling.** The thumbstick scrolls what the ray rests on, as a wheel
  does on a screen: lists, tables, scroll areas and sideways carousels.
- **Typing.** A headset's browser shows no keyboard over an immersive page,
  so Lory draws one under the field that has the focus, its keys pressed by
  the ray.
- **Menus and dialogs** are drawn on the panel over the page, placed as on a
  screen.
- **3D scenes** stand around the reader. The ray picks things, and the
  sticks walk and turn.

## AR: the room seen through

In AR, `lory.seen_through[c]` is true, and Lory clears each frame to
transparent, whatever colour the program asked for. The room shows wherever
nothing is drawn. Panels, cards and controls keep their own fills, so they
stand in the room as solid things.

A program in AR should draw no backdrop that would hide the room. A 3D scene
should leave out its ground, so its things stand on the reader's own floor.

## Trying it without a headset

Lory Studio (`studio/`) is a made-up headset in a desktop browser. It walks a
program as a headset would (entering, pointing, looking about, walking) and
compares each picture with the one kept for it.

## A served Crow page, drawn

`packages/drawn` draws any served Crow page in a headset, from the page's own
`ui` view. No HTML is pictured. A Crow server with the `live` feature serves
the drawn page at `/_drawn<path>`, for example `/_drawn/execution` for the
page at `/execution`. It serves the files from `CROW_DRAWN`, or from
`~/.crow/drawn` when that is not set. Point `CROW_DRAWN` at
`packages/drawn/web`. Its `build` is a link to `examples/drawn/main_web`, so
build the drawn program once with `cd examples/drawn && crow build --target
web main.co`.

The drawn page opens the page's own socket with `drawn=1` and `changes=1`.
The server sends the view's semantic tree whole (`tree`) when the page
connects, when it moves to another page and when it asks anew. After that
it sends the changed bindings by id (`values`), or, where the page's
structure moved, the changes to the tree it holds (`changes`). Each change
names a node by its path through the tree's children: a node replaced, an
element's own fields set, or its children spliced. A pager's press on
finchdash's Execution page is answered by about 3 KB of changes, the table's
rows alone, where it had been the whole 44 KB tree. A server from before
`changes` sends the tree whole each time, and the page takes that too.

The page builds gui from the tree, sets values where their bindings stand,
makes changes where they are said to be, and sends every event back as the
HTML page would:
- clicks with their arguments;
- `__field:<bind>` for a field, a check, a choice or a slider;
- `__select:<bind>`;
- `__sort`, `__page`, and a form's submit;
- `__ask` for a click that asks first.

The runtime's own question (Cancel / Confirm), notices, `session`, `sign`,
`download` and `url` messages are handled too. A link to another page opens
that page's socket and keeps the address (`/_drawn/two`). The browser's Back
button works.

### What it looks like

The page stands 1.75 m away, a little below the eyes:
- **Main panel.** A root `row` whose first child is a narrow column (a
  sidebar) is split: the sidebar hangs on its own panel, turned towards the
  reader on the left, and the rest is the main panel.
- **Raised panel.** A `modal`, `drawer` or `role=dialog` that is open is
  drawn on a nearer panel. Under a dialog (a `modal`, or what says
  `aria-modal`) the page is dimmed and answers no press until the dialog is
  shut, as on the web: only the dialog's controls and the bar's are targets,
  and a field that was being typed in sends its words and lets the focus go.
  Under a drawer the page stays in use.
- **Lists and calendars.** What opens over a panel, a select's choices or a
  date's calendar, keeps to what the panel shows: a list near its foot opens
  upward, and the panel of a short page shows more for as long as it is
  open. It is pressed before anything it lies over, each choice a target of
  its own (`choices:s:41:2`), and a press anywhere else shuts it.
- **Tips.** What has a `tip`, a button, a tile or words, tells it in a box
  over it once the pointer has rested on it for 0.7 seconds, and no more once
  it is pressed. A button that is shut tells its tip too; it is drawn faint,
  is not outlined, and sends nothing.
- **Notices.** Toasts and `role=status` show above the page.
- **Bar.** A bar under the page holds Move (the page's handle), ‹ Back, the
  title, Again (asks the server for the tree anew) and Centre (stands the
  page in front of the reader again, and puts back what was moved).
- **Keyboard.** A drawn keyboard comes up under a field that has the focus,
  its keys pressed by the ray: the digits, the letters, and on its foot's
  row `,` `-` `/` `:` before the space (`_` `@` `+` on the same keys with
  the shift on), so a date, a time and an address can be typed. Enter
  sends the field's form and puts the keyboard away. It is the only keyboard: in a headset's session no field
  of the page takes the focus, so the headset's own keyboard does not come
  up over it (Meta's browser raises its keyboard for a page's focused
  field, and hands the page only the field's whole value, not its keys).
  Outside a session a desk's keys type into the field as they do on any
  page.
- **Typing.** A field is not sent at every key. A field of a form that
  submits sends its words when the form does (Enter, or its button) or when
  the focus leaves it. Any other field sends its words once its typing has
  rested 300 ms, when the focus leaves it, or before anything else is sent,
  so the server hears what the reader did in order.
- **Where it stands.** On entering a headset the page stands before the
  reader's head, at the theme's distance and a little below the eyes,
  upright and facing them. It follows the head for its first 30 frames that
  hold a real pose (one away from the room's origin), so a headset's first
  frames, which may hold none, do not stand it low or turned. After a pause
  in the frames (a headset taken off and put on) it is stood again. Centre
  stands it again at any time. A head looking almost straight up or down
  (a headset lying on its face or its back) keeps the turn the page had.

### Moving panels

The reader moves the page, a raised panel and the keyboard where they want
them, the way Lory's window moves (`window.moved`):
- **Taking one.** Hold a controller's grip while its ray is on a panel, or
  press (the trigger, or a hand's pinch) on its handle: Move, on the bar for
  the page, at the top of a raised panel, under the keyboard's keys.
- **Moving it.** It follows the hand's ray, as far from the head as it was;
  the hand's thumbstick, pushed or pulled, takes it further or nearer (from
  0.3 to 5 metres). It stays upright and turned to face the reader.
- **Letting go** (the grip, or the trigger that took it by its handle)
  leaves it there. A grab presses nothing: the events it takes are given no
  control, and the hand that holds a panel scrolls nothing.
- **The page** moves with its side panel and its bar. A raised panel, the
  keyboard and a chart stood out keep where they were left as the page
  measures it, so they move with the page, and the keyboard comes back where
  it was left the next time a field takes the focus. Centre puts everything
  back.

Each panel scrolls with the stick or the wheel. A part of the page that
scrolls itself (`scroll[…]`, a long list of choices) goes first where the
pointer is on it, and its panel once it is at its end. The sizes, colours and
distances are a theme of their own (`vr.co`). Sizes are angles: a panel's
pixel is one dp (Android XR's unit), so a control 34 pixels tall is 49 dp,
over the 48 dp a target is asked to be. The page's CSS is not read.

### VR and AR

The host page shows **Enter VR**, and **Enter AR** where the browser offers
`immersive-ar` (a Quest's passthrough). Both say on the page why a headset
refused the session. `?enter` (or `?enter=vr`) enters VR as the page opens,
`?enter=ar` AR. The program reads which it is in from every frame (the
frame's `blend`, `lory.seen_through`) and draws in that mode's theme:

- **vr**, the headset's own world: Lory's dark look, the page's ground a
  little above the headset's black.
- **ar**, the room seen through the drawing: the same sizes, colours made
  for a room behind them. Every ground (a panel's, a field's, the bar's, a
  chart's, which is its panel's) is opaque and well above black, no channel
  under 0.12: a see-through display shows black as nothing, and passthrough
  shows the room through what is not solid. Every tone of words reads at
  4.5:1 or more on each ground it is drawn on. The accent is light and a
  filled button's words dark. There are no shadows, the scrim behind what is
  raised is the page's slate, and the room itself is not drawn: the frame is
  cleared to nothing there, so the real room stands around the panels.

The theme is read through `vr.theme[]`, which answers the one the frames
asked for last; it costs what reading the one theme did. When the mode
changes, every panel is laid anew in the other theme (each panel's kept
drawing is kept under its theme's name). `vr.co`'s test holds the ar
theme's grounds, its contrast and its lack of black; the sweep holds a
page's drawing to the same (`--theme ar`, below).

### A chart on its own panel

Every chart widget (`kite.charts`) has **Stand out** over it. Pressed, its
charts leave the page's column and stand on a panel of their own beside the
page, on its right, turned toward the reader as the side is on the left.
That panel's pixel is 1.3 dp, so the charts and their words are bigger than
in the page; it is 860 of its pixels wide. A second chart stands under the
first, a third beside them, turned further; at most three stand out of a
page, and a fourth puts back the first. Each is still live: the server's
ticks move it (its play-head), the pointer reads its bars, a drag or the
stick pans and zooms a chart of candles, and its charts are targets and
send their picks as in the page. Its panel has Move (its handle) and **Put
back**; a grip on it takes it as the page is taken, and Centre puts it back
beside the page. Where it stood in the page a small box names it and has a
Put back of its own. A panel shows at most 760 of its pixels' height; a
grid of charts taller than that scrolls on its panel, as the page does (the
wheel or the stick over it).

What stands out is the surface's own, as a panel's place is: nothing is
sent to the server. It is kept for the session by the page's path and the
widget's place among the page's widgets of its module (`chart#0`), so it
stands out still when the page's tree changes, comes again whole, or the
reader goes to another page and comes back. A chart stood out at rest costs
what it costs in the page: its panel's ground and controls are laid once
and put back (`lory.kept_words`, `lory.put_kept`), and only its charts are
drawn each frame, as they are in the page.

Every node kind has a drawn form:
- **Controls.** Elements, text, controls, tables, charts and markup are drawn.
- **Tables.** A table is drawn with:
  - a window of columns, moved by ‹ › ;
  - sort buttons;
  - the chosen row's actions;
  - the pager.
- **Charts.** A chart's lines, closes and bars are drawn.
- **Pictures.** An `img`, and an `svg` the page writes as markup, are drawn
  as pictures.
- **Widgets.** A widget is drawn as its app says, in a file beside its
  module: `widgets/<name>.drawn.json`.
  - `{"draws": "kite.charts", "bars": "/app/bars", "candles": "/app/candles"}`:
    its `spec` prop drawn by Kite's charts. Point at a bar to read it. Drag
    a chart of candles, or push the stick across, to move back in the day;
    push the stick along, or turn a wheel, to zoom. Press a bar or a small
    chart that offers a pick to send the widget's `pick`.
  - `{"draws": "lory.table"}`: its `spec` drawn as a table, sorted and
    paged in the headset, its rows and actions sending what the widget
    sends.
  - `{"draws": "lory.text", "buttons": [["Save", "save"]]}`: its `text`
    prop as a field, and buttons that send the words.
- **Placeholders.** A kind the drawn page cannot draw shows as a placeholder
  that names it: a widget with no drawn form, a raw `input`, `video` or
  `iframe`, or an unknown kind.

A compiled page hands on some nodes as markup. The server reads that markup
back as the tree's own kinds (`read`), so the drawn page draws a compiled
page as it draws an interpreted one.

### What it costs

Each panel is laid by itself, and only when something in it changes:
- its part of the tree changed (a new tree, values, changes);
- a press in it on a control that keeps state (a field, a select, a
  slider), or a press anywhere while it holds the focus or a list or a
  calendar is open over it;
- typing in its field (in a headset the caret does not blink: a blink lays
  its field's part again);
- a wheel over a part of it that scrolls itself.

Every other frame puts back the vertices each panel came to. Within a panel
that is laid again, each element, table and chart is a part gui keeps
(`gui.kept_as`): it is laid once, and put back where it now stands while the
tree has not changed there and the reader does nothing to it. A pager's
press lays the table alone. The drawn keyboard's keys are laid once, and the
key under the ray is drawn over them. Only the vertices that changed are
sent to the page's buffer (`bufferSubData`).

A node keeps its key while the tree changes around it, so a change laid
again is the change, not its later siblings. A change's work is spread over
frames: the frame that hears it takes it in, the next builds the panels it
touched, the one after lays them, and what can be pressed is worked out on
a frame that laid nothing.

Hovering outlines the control under the ray. A press on a plain button or
link is found from the boxes already laid. `?stats` shows the frame times,
the time from a press to the change and its bytes, and the work of the frames
that took each tree or change in. `drawn_stats()` gives the same from a
test: each frame's work and the time between frames; each press's time to
its change shown (the program says which answer its panels show,
`@shown`), the server's part of it (`wait_*`) and the frames from the
answer's coming to its showing (`shown_frames_*`); the bytes of each
answer and tick, by kind (`tree`, `values`, `changes`); the time to read
each message; and the worst frame from each message's coming to its
showing (`layout_tree_*`, `layout_changes_*`, `layout_values_*`).

For a run with nobody in the headset (over a cable, from a desk's
console), `drawn_press(name)` presses what `lory_targets()` names so (or
its id: `grab:page`, `key:a`) as a controller's trigger does — the pointer
on it, the trigger down one frame and up the next — and
`drawn_type(words)` presses the drawn keyboard's keys for them while a
field has the focus (the shift pressed before a face the keys show only
with it, and again after; a character with no key is left out and named
in `drawn_untyped`). Both answer a promise, true where every press was
made.

On a desk, in Studio's made-up headset, finchdash's Execution page costs:

| | Chrome as it is | slowed 4 times | slowed 6 times |
|---|---|---|---|
| a frame with the keyboard up, 95 in 100 | 1.2 ms | 5.2 ms | 7.5 ms |
| the worst frame of a pager's change | 5.6 ms | 25 ms | 39 ms |
| the worst frame of a typed field's answer | 7.7 ms | 39 ms | 57 ms |
| a frame that types a key | 5 ms | 20–22 ms | 34–37 ms |
| frames from an answer's coming to its showing | 3 | 3 | 3 |

Before (one frame took a change in, built every view and laid it, the ids
paths) the frame that laid a pager's change took 12, 42 and 65 ms, and a
typed field's 34, 121 and 178 ms.

### Testing it

`tests/drawn/walk.py` serves `tests/drawn/app.co` interpreted and then
compiled, and Lory Studio walks `/_drawn/` with `tests/drawn/walk.json`. The
walk presses every control in a made-up headset and reads the server's
answer back. Compiled, it then walks `tests/drawn/walk_cost.json` with the
page's CPU slowed four times (`studio.py walk --throttle 4`): a field typed
in on the drawn keyboard and sent once, on its form's Enter (no frame over
20 ms while it is typed); the frames while the keyboard is up (95 in 100
under 8 ms); and the pager's answers, which must be changes under 4 KB,
each shown by the third frame after it came, no frame between over 16 ms
(the pager is pressed there and back once before that is counted, as a
browser compiles a function when it is first called).
The walk also moves the page by the grip and by its handle and the
keyboard by its handle, checks that a grab sends nothing, that a control
still presses after a move, that the keyboard comes back where it was
left and that Centre puts both back, and that no field of the page has
the focus in a session.
`tests/drawn/charts/app.co`, an app of widgets, is walked the same way
(`walk_charts.json`, then `walk_charts_cost.json` slowed four times): its
charts pointed at, dragged and zoomed, a bar and a small chart pressed, the
play-head moved by the server's clock, its table sorted, paged and pressed,
its words typed and saved, and its charts widget stood out on a panel of its
own (nothing sent, its charts targets there), that panel moved by its Move
and put back by Centre, and the charts put back in the page.

A control scrolled out of its panel is still named by `lory_targets()`,
marked `hidden`; `drawn_reveal(name)` scrolls it into view, and
`drawn_press(name)` does so before it presses. `drawn_settled()` says
whether the page stands as the server last told it: its tree come and laid,
and every press answered.

`./test.sh` runs it.

### Sweeping a real app

`tests/drawn/sweep.py` checks a served app's pages drawn against the same
pages as HTML, page by page, in Lory Studio's made-up headset. It is given
a sweep file (the pages, each a path, a query and steps that bring it to
the state it is checked in) and the address of an app served with
`CROW_DRAWN` (`tests/drawn/sweep_finchdash.json` sweeps finchdash and the
Myna pages it joins). For each page it reads the HTML page's words and
controls, then asks the drawn page what its frame drew
(`drawn_audit()`: every text and box with where it stands, the box it is
clipped to and its colour, each panel's window, what can be pressed and the
tree's words node by node) and checks four things:

- content: every node's words drawn (a table's within its column window),
  none drawn as a placeholder;
- layout: no words cut by the box they are clipped to or past their
  panel's edge, no words over words, no filled box over words drawn
  before it, none crossing a filled box's edge, no two filled boxes over
  each other where neither holds the other;
- legibility: words at least 14 dp tall and targets at least 48 dp, sized
  from where the reader stands (Studio's `LoryWalk.sized`);
- ar (`--theme ar`: the page entered in AR, the room seen through it): the
  page drawn in the ar theme, no box drawn black, every word's ground (the
  boxes under it, laid one over another in the order drawn) opaque and no
  channel under 0.12, and every word at 4.5:1 or more against it;
- function (`--function`, slower): each button pressed with nothing sent
  (`drawn_dry`), what it would send held against the HTML click; a tab, a
  radio option, a select opened and a choice made by keys and by a press
  on one, a field brought up on the drawn keyboard, a disclosure opened and
  shut, a table paged, sorted, its columns moved and a row pressed, a link
  followed and Back taken. Anything the sweep file's `never` names (an
  order's buttons) is drawn and a target, and never pressed. On a page with a chart widget, its Stand
  out is pressed: its charts must stand on their own panel (each still a
  target there), be drawn there and bigger than in the page, legible (and
  in AR's theme with `--theme ar`), with a box left in the page that puts
  them back and nothing sent; still stand out after a link and Back; and go
  back to the page with Put back.

```
python3 -I tests/drawn/sweep.py tests/drawn/sweep_finchdash.json --at http://127.0.0.1:3991
python3 -I tests/drawn/sweep.py tests/drawn/sweep_finchdash.json --at http://127.0.0.1:3991 --page /reports --function --shots /tmp/shots
python3 -I tests/drawn/sweep.py tests/drawn/sweep_finchdash.json --at http://127.0.0.1:3991 --theme ar --function
```

`--page` sweeps one page (by path or name), `--json` writes the findings,
`--keep-audit` keeps each page's audit in them, `--shots` keeps a picture
of each page as the headset shows it (in AR, over a made-up room).
`--theme ar` enters each page in AR (Studio's made-up headset offers
`immersive-ar`, its frames' `blend` `alpha-blend`). It ends non-zero when a
page has a fault, and prints a table of the pages and the checks.

Layout also holds the drawn page's first view against the HTML page's
first screen: what the HTML page shows to press in its top 496 CSS pixels
(what a drawn panel shows) is in view as the drawn page opens. A few under
a panel's fold are a note; most of them out of view is a fault (a page
whose side stood over its body drew every word and showed none of the
body).

`--quest` runs the same sweep in a real headset on the cable, its browser
open, nobody wearing it: each page is opened there, its VR session entered
(DevTools gives the press a session needs), the drawn page asked what it
drew and its controls pressed by name. It keeps the headset lit while it
runs and reads the headset's own frame times beside each page; legibility
stays the made-up headset's to measure.

```
python3 -I tests/drawn/sweep.py tests/drawn/sweep_finchdash.json --at http://localhost:3940 --quest --function
```

Give the headset `localhost` (its `adb reverse` port), not `127.0.0.1`: the
browser asks once per origin whether a site may open immersive sessions,
and a run over an origin it has not been allowed stops at that question
("Runtime.evaluate was not answered"), which only the wearer can answer.
`--quest --theme ar` enters AR there. A headset whose browser refuses a
session (`NotSupportedError`, after a session was left behind a system
dialog) starts one again once its browser is closed and opened: `adb shell
am force-stop com.oculus.browser`; it may then bring back the tabs it had,
behind the one it opens, and a tab behind draws no frames, so close those
(DevTools' `/json/close/<id>`).

### The way in from an HTML page

A served app that offers its pages drawn carries the drawn host's
`enter.js` on every HTML page (Crow adds it where the drawn folder holds
it). In a browser that can open an immersive session it shows one button,
"View in VR", leading to the same page under `/_drawn`; elsewhere it shows
nothing. An element with `data-drawn-enter` is used in place of the
floating button. The drawn page it leads to offers Enter AR beside
Enter VR where the browser can show the room through the drawing.

### A page's side and its body

Where a page is a row of a side and a body (under wrappers that each draw
one thing: a stack over the shell and a dialog raised elsewhere), the
first of the row stands on the side panel and the rest on the page's. A
control that fills its row (`fill = true`) is given what its line has left
while 240 CSS pixels or more are, so a list and the body beside it stay
side by side on a headset's narrower panel.
