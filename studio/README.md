# Lory Studio

A bench for what Lory draws in a headset: the page a Crow web build runs in,
held in a made-up headset on a desk, walked by a script, measured, and held
against what a real headset did.

A headset is a slow place to find a fault. It has to be worn, nothing it
shows can be pointed at from outside, and what went wrong a moment ago is
gone. The Studio moves that work to the desk: the page's own program and
Crow's own loader run unchanged, and find a headset where a browser has
none. What only the real one can say (how fast it draws, what the wearer
did) is taken from it over its cable and brought back.

Nothing here is part of a program that uses Lory: the Studio is two pages
(this one, and the Design page below) with their scripts, and the Python
beside them that serves them and drives a browser, a headset and `crow`.

## Three ways in

**A site that serves it.** Myna, and any app on Myna, serve the Studio at
`/studio/` beside their own pages (a link in their `web/` folder to
`studio/web` here). Open it with the page to try:

    http://localhost:3800/studio/?at=/room/index.html?at=/reports

**A build's folder.** For a program built with `crow build --target web`:

    python3 studio/studio.py serve examples/scene/main_web
    # → http://localhost:3990/studio/?at=/index.html

**No window at all.** A walk (below) in a headless browser, its pictures
held to the ones kept:

    python3 studio/studio.py walk studio/walks/scene.json

Nothing is installed or downloaded: the browser is this machine's Chrome
(`LORY_CHROME` names another), and the rest is Python's own library. That
browser reaches this machine and the page it is given, and nothing else:
what a page asks for elsewhere (a map's pictures) is refused before it is
sent, and so are the browser's own requests to its makers.

## The page

`Open` loads a page of the same site into the frame, and of no other (the
Studio could not hold it, and an address that is a script would be run
here). `Enter VR` has the
page's program enter its headset as it would a Quest's: the view becomes an
eye's picture of the headset's frame (a Quest 3's, 3360 by 1760, two eyes
64 mm apart), and from then on:

| what is done | what it is in the headset |
|---|---|
| the pointer moves | the right hand's ray passes through that point of the eye's picture (with Shift, the left hand's) |
| a click | that hand's trigger, pulled and let go |
| a right-drag (or Ctrl-drag) | the head turns and nods, the room dragged as if held |
| W A S D, Q E | the head walks; lowers and rises |
| the arrow keys, the wheel | the right thumbstick |
| G, 1, 2 | the grip, the A and the B button |
| an Alt-drag | an angle measured between two points of the picture |
| R, Space, Esc | the head and hands put back; the frames stopped or let run; the measure put away |

Add `&enter` to the address to go straight in. The eye shown is the left,
the right, or both side by side. A page that goes to another by itself is
followed: the one that comes is held in its place, out of the headset.
What is held (a key, a trigger) is let go of as the window loses the focus.

What is told beside the picture:

- **Where the head and each hand are**, what is pressed, and how many
  pulses the program has sent to a hand (a press that is not felt sends
  none).
- **What a frame costs**: the program's own work a frame, in milliseconds,
  as its median, the time 95 in 100 are under, and the worst. This is the
  desk's time; a headset's processor is several times slower, so its own
  time is taken from it (below). `count calls` adds a frame's draws, the
  buffers it fills and their bytes, the pictures it sends.
- **The centre of the view**: the 41° a guideline keeps content within,
  drawn about where the head faces, and the height a panel's middle
  belongs at, 5° under eye level. The `10° grid` draws the room's own
  directions.
- **Sizes**: where the page names what it shows (see *What a page gives*),
  every thing that is pressed is outlined — red under what a guideline
  asks of it, amber at it, green where it is easy — and words whose letters
  are too small are underlined. A size is counted as the guidelines count
  it, in dp on the panel a thing lies on: Android XR's 0.868 dp to a dmm,
  a dmm a millimetre seen from a metre, the metres those from the reader
  to the panel's own plane — so a thing at the edge of a flat window
  measures what it does at its middle. A target is asked to be 48 dp
  (56 to be easy), letters 14 dp (18 to read at ease). The angle a thing
  takes of the view is told beside it, and a thing whose panel is seen
  more than 53° off its face is counted small whatever its size.

## The Design page

Applications' designs, written once and drawn for every surface. A design
is a folder of YAML an application:

    app.yaml               what it is, the group its pages make in the
                           navigation, its pages (id, label, route; `nav: false`
                           for one out of the navigation; `from: ELEMENT`
                           for one whose route varies, `/runs/:run`,
                           reached by a link in that element) and,
                           for a shell, the frame's own elements
    pages/ID.yaml          a page's tabs and elements (an id, a type, a
                           label, `on: [vr, ar]` where a thing is not on
                           every surface, `caption: false` where the label
                           names a value the element shows and is not
                           written on the page, `order: free` where it
                           stands with its row or its panel, not where
                           the list has it)
    flows/**/NAME.yaml     a workflow: steps through those things
                           (journeys/**/NAME.yaml in a definition, a
                           `design/` folder, whose app.yaml also says what
                           the app's manifest says: the Design page keeps
                           those keys as they are)

A **shell** (`type: shell`) owns the frame: the top bar, the navigation,
the theme, the sign-in. An **app shown inside it** (`type: embedded-app`,
`host: application: …`, `inherit: [theme, authentication, workspace,
permissions]`) owns its pages and nothing of the frame; its pages make a
group of their own in the shell's navigation.

A workflow is one of three kinds. A **reach** gets from the frame to a
page (it starts by pressing an entry of the navigation, `nav-PAGE`), and
is the one place that way is written. A **task** is a thing done on one
page (`from: PAGE`, and `after: FLOW` where it needs another done first);
it never finds its own way there. A **journey** is several of them in a
row, each named with `do`. A step is `press`, `pick`, `enter`, `shows` or
`changes` and an id; another application's thing is named with it
(`myna.search`); a reach and a task end with a `shows` or a `changes`.

```
python3 studio.py serve --spec ../../myna/design --spec ../../finchdash/design
```

then `http://localhost:3990/studio/design.html`. The page is laid out as
a designer:

- **Left, Structure:** every application, its frame (a shell's), its pages,
  the open page's groups and elements (a group with nothing in it yet is
  listed too). A `+` beside *pages* adds a page, one beside the open page
  adds an element, `+ group` a group. **Components** lists what Lory
  offers; pressing one adds it to the open page or group.
- **Middle:** the open page **as the app runs it**, on each device type the
  app is made for: Web, Phone, and the drawn page entered in VR and in AR in
  the Studio's made-up headset (its left eye). **Run the app** saves,
  builds, starts the app in a preview on its port (app.yaml's `serve:
  port`, or, for an app whose `main.co` is written by hand as Myna's and
  finchdash's are, the port that `main.co` serves) and shows the page in
  those frames; **Check against the design** runs `conform.py` over that
  page on those device types. Its faults are marked on the frame of each
  display and listed under them; pressing one picks the element or the
  group's card it names in Structure and Details. Elements no display
  showed in the page's opening states (a dialog, a later state, an element
  not built yet) are listed after them, not counted as faults. A design not
  in the form Build reads (no `data.yaml`, no `flow:`) is not run from here.
- **Under it, the flows:** the list by kind, and the chosen flow as a row
  of steps. A flow in the new form opens in the flow view (below) in place
  of the page.
- **Right, Details:** the flow, element, group, page and application chosen,
  changed there; **YAML** shows the file that holds them. The application's
  card says whether it stands alone or is shown inside its host, and the
  device types it is made for.

Save writes each file into its own application's folder, where it was
read (a definition's workflow under `journeys/`); `app.yaml` keeps its own
lines wherever what they say did not change. It looks at the disk first:
where a file is not what the page read or last wrote, or one stands where
a new one would, nothing is saved and the status names the file; the next
Save writes the page's own, and the other is kept in the design's
`.removed/`. A file the page could not read is never written over, and
while the helper cannot tell what stands on disk (a file of the design
that is no text) nothing is saved. A file changed while Save was writing it
stays to be saved. Of two designs open with one application id the first is
shown; the other is said under Problems, with its folder, and is neither
shown nor written. What is wrong is
listed as it is made: an id used twice, a step naming what the design
lacks, a `press` on what is not pressed, a flow run where its element is
not, a flow that ends with nothing to see. An element, an output, a page or
a flow given another id in Details is followed by all that names it: flows,
dialogs, `after:`, journeys, and what the tests enter.

`web/spec.js` reads, writes and checks those files (a small part of YAML:
maps, lists, words, `[a, b]`, comments). `web/page.js` draws the page.

### A project, made or opened

```
python3 studio.py serve --projects ~/apps --ports 4000-4099 [--workspace FOLDER]… [--spec DESIGN]…
```

**Projects** (in the bar, and the page itself when no design is open) is
the New project screen: a **name**; **where it runs**, *In Myna* (its pages
join Myna's sidebar, sign-in, workspace and tables are Myna's) or
*Standalone* (its own frame and navigation with the kit's look, and
*with Myna's services*, sign-in, the workspace and its tables without
Myna's frame, where that is ticked); the **workspace** it joins (its own,
or one of those `--workspace` named); and its **device types**, Web,
Phone, VR and AR. **Create project** makes it in a folder of its own under
`--projects` (`lory/packages/design/new.co`), on the first port of
`--ports` no project uses and nothing answers on, builds it and opens it
on its first page, without the Studio starting again. A folder named by
`--projects` that holds a design itself is refused.

**Open a project** opens any folder that has `design/app.yaml`: those
under `--projects` are listed, any other is named by its folder.

The device types are `devices: [web, phone, vr, ar]` in `app.yaml`
(all four where it says none). The page view, Run, Play and `conform.py`
show and check only those. `--myna` and `--magpie` name Myna's packages,
linked into a project that uses Myna (`../../myna/myna` and
`../../myna/crow_modules/magpie` beside the Studio unless said).

### The flow view

A definition **in the new form** (`designer-trial/app/design`) has
`data.yaml`, `samples/` and flows whose root is `flow:`: what a reader does
end to end, what it takes (inputs, presses and the row a reader picks in a
table), what it asks (a query over a table) or does (a row written, changed
or removed, a value set, questions asked again, a page gone to, or custom
code), what it gives, where that is shown, and its steps. spec.js leaves
those files alone; they are read through the helper's one reader
(`/flow/describe`) and written back by `web/flow.js` in the form the
definition's files use (a flow's parts in the order its file had them).
The page's model holds every key the reader gives; a flow saying something
of a kind no form knows yet is shown read only from the reader's own cards
and Save leaves its file as it is (no flow of the trial, the kit sample,
Myna, finchdash or the samples app is: `kept` stays as the guard for forms
the package gains later, and the forms and rebuild walks' `--kept` names
any such flow, empty today). A flow the reader gives a key of that this
page does not know (a key of describe's flow JSON beyond those it gives
back) is **kept by hand** the same way, and the flow's head says which
key: at load, or at Save's read-back, which then says so in its check and
throws nothing. A panel changes only the keys it holds; every
other key of an item stays where its file had it, and a flow opened and
saved unchanged writes the bytes it was read from. `app.yaml` and `pages/*.yaml` are still read by
spec.js, so the structure stays as it was, and both are written over the
text they were read from (`LorySpec.rewrite`): an element or an entry that
did not change keeps its lines, its comments and its quoting (Code's
`"Versions: the file's commits"` stays in its double quotes), so editing
one element changes that element's lines alone. The comments above an entry
go where it goes, the comment at the end of a line stays on it, a map or a
list on one line stays on one line, and a key renamed in a map keeps its
line. What the page writes is read back as it was typed, by spec.js and by
the design package's own reader (`yaml.co`) alike.

What the page only reads of such a definition is the reader's too: the
problem list (describe's faults, each at the file and the element, group,
tab or page it names, `faults_at`; spec.js's own check only for what is
typed and not saved yet, marked *typed, not saved*, with a line saying
which is which where both show), the run view's address and device types,
and the host whose frame the pages stand in (describe's `app.host` and
`type`; the helper gives describe the other designs open, `--among`, so a
host that is not a shell among them is a fault; a design opened alone has
its host unchecked). spec.js keeps the edit model
(`build`, `index`), the writer (`rewrite`) and the as-you-type check. A
workflow of the older form (a `spec/` folder's `workflow:` files) is the
Studio's alone: read, checked and stepped through by spec.js
(`find`, the strip's steps), and by conform.py through spec.js.

- **In Page mode**, under the stage, such an app lists its flows (the name,
  the page) and **New flow**: a name (its id follows, a free one, and can be
  changed), a sentence of what a reader does or sees, its page (one it has,
  or a new one: a name, an id, an address, added to `app.yaml` with its
  `pages/ID.yaml`) and the section of the page its cards go in. The strip's
  steps are the open flow's only while its app is the one in view.
- **In Flow and Run modes** the flow view has the whole page: the structure,
  the details and the strip are Page mode's. A rail at its left holds the
  app's flows, **New flow** and the app's problems; **Page · Flow · Run**
  above switch back. The head names the flow (**Rename…** changes its name,
  which is its id and file, and its sentence; **Remove flow…** asks first and
  says which elements go with it: the ones no other flow uses), with Build
  and Run the flow.
- **The graph**: cards left to right by what feeds what, joined by lines;
  inputs and presses are one tint, tables another. Pressing a card rings it
  and turns its links blue, and its panel under the graph changes it: an
  input (label, id, kind, section, first value, what a test enters), a
  button, a table (read only), a question (the output it gives, its table,
  rows, where, columns in order, order (worded by the column's kind: largest
  first, Z to A, newest first; the file keeps `newest-first`), limit, asked
  again on, and **Try**, which asks it of the sample rows with the inputs its
  conditions name), an output, a component (a table's columns with their
  labels, format and tone, or a stat's column, which may be a column of the
  row picked in a table) and an action (below). **Add a card** opens the same form empty; an
  input or a button can be **one the page has** (taken by a second flow too:
  Build accepts it) or **a new one**; a new input, button or component goes
  on the page at the end of its section. As a label is typed, the Id field
  shows a free id (a component's is its label's id and its kind,
  `movers-table`; anything else's gets a number), and a clash is said beside
  the Id as it is typed. A card is removed after asking. The graph is worked
  out from the flow each time; nothing of where a card stands is kept.
- **The action card** is the agreed screen 7's form. Its head is the card's
  label, "Action", and what it comes from and goes to. Then **Runs when**
  (one of the flow's presses) and **Step**, one button pressed of seven in
  one row: Write a row · Change a row · Remove a row · Custom code, then the
  rarer Set a value · Ask again · Go to a page. Under it, by kind:
  - *Write a row*: **Table** (only one data.yaml marks `writes: true`) and
    **Columns**, a line a column of the table: what fills it (an input of
    the flow, a fixed value typed, "numbered next" for a whole-number key,
    or nothing), its kind, and whether it is the key or needed. The columns
    are written in the order they are filled (the number beside each); a
    key or a needed column left with nothing is said at its line, as the
    checker says it ("needed: a row of things needs its name"), and Add
    waits for it.
  - *Change a row*: Table, **Row** and **Changes** (the columns other than
    the key). *Remove a row*: Table and Row. **Row** is the table of the
    page whose row a reader picks (one whose component picks a row, showing
    a question over that table): the chip "The row picked in Things" where
    there is one, a choice where there are more. The flow takes that row
    (`{ row: things-list }`, before what it takes besides) once the action
    is added.
  - Each of the three: **Asks first** (a tick and the question, only where
    the button's component asks first by the kit's manifest) and
    **Afterwards**: "things has changed, so Ask for the things is asked
    again", the page's questions ticked (those over the table where nothing
    is chosen, as the package asks them; `again:` is written only where the
    choice is not what the package asks again by itself), and "then
    empties": the flow's inputs, ticked or not (`clears:`).
  - *Set a value*: the input, and a typed value or another input. *Ask
    again*: the page's questions, ticked. *Go to a page*: the page, and
    which of its inputs gets which of this flow's.
  - *Custom code*: `file.function`, what it is handed, what it gives (shape,
    reach, columns), and the custom file's text, read only.
  Then **Label** and **Id** (a new one's id is what it is: add, change,
  remove; custom code's its function's name). In the graph an action links
  to the table it writes ("writes", "changes", "removes"), the table to each
  question asked again ("has changed, so asked again"; one of another flow
  is drawn too, with the component showing it), and the table component
  whose row is picked to the action by "the row picked": a back line, left
  out of the columns, drawn from under the component, below every card, into
  the action's left side. A stat may read "the row picked in Things" and one
  of its question's columns (the flow then takes the row). A step **Pick** is
  done to an input or to a table whose row the flow takes; for a table it
  says the row's place (1 the first row shown), kept in
  `samples/inputs.yaml`.
- **The rest of the package's forms**, each where the forms beside it are,
  each with the checker's fault said at its control:
  - *Runs when* offers "X changes" for each input the flow takes (`trigger:
    { change: X }`); a flow that starts by itself says "each time it starts".
    **It starts** adds *Its actions as the page opens* (`starts: opening`).
  - *Step* gains, behind More…, *The frame's handler* (`frame:`, handed one
    input: Myna's `shell_set_theme`).
  - *Custom code* gains **Row** (the row picked it acts on, `row:`),
    **Signs in** (`signs-in: true`), fills of the row picked, and
    **Afterwards**: the questions asked again, what it empties (its inputs
    and the outputs custom code gives, `clears:`) and **then tells**
    (`done:`, 20 words at most), which every other kind has too.
  - What custom code is handed lists the reader (`reader`) and the reader's
    role (`reader-role`), the outputs of the flow's other custom actions
    and its own; a question by custom code may say **its own** columns
    (`columns: its-own`) and **asked at each refresh** (`fresh: true`).
  - *Go to a page* lists pages by hand too; **Hands it**: each input there
    gets an input or row here, a fixed value, or a column of a one-row
    output (`with: [{ input, is | value | reads, column }]`); **On**: this
    server, or the address a column of a one-row output gives (`at:`).
  - An input is *A password* (`look: { typed: hidden }`), *A choice*, *One
    of a few*, *Tabs* or *A slider* besides; an Input card may take *A name
    of its address* (`{ address: NAME }`, a name the route holds) or *The
    row picked in a table* (`{ row: TABLE }`).
  - A component may be *one the page has*. By its kind: a stat's
    **Format** and **Tone** (by sign, by a column, above a number); a
    chart's **Chart** (bars, a line, lines, points or candles, with their
    columns and numbers); a grid of tiles' columns, outputs and drawn
    elements (`tiles:`); a slider's **Its ends** (`ends:`); a list's empty
    words and the press of an entry; **Shown** (`while:` picked, unpicked,
    rows, no rows, holds, or a notice's *while it tells what was done*,
    `tells: done`); a table whose row the flow takes, **One pick with**
    (`one-of:`), or **Several rows** (`{ rows: TABLE }`, the rows a reader
    ticks; an Input card and a table's component say it too); a table's
    **Heads** (`sort: true`, a reader sorts by its heads); a `spans`
    element's component (the columns a span needs).
  - A question by custom code may say **And more** (`more: true`).
  - *Combine* offers **Over an earlier output** beside two outputs: a
    question asked of an output the flow has (`query: { output, rows: all |
    count | sum, by, columns, conds, order, limit }`), its card and panel
    beside the combine's.
  - A notebook action's **Gives** (`gives:`): the table it keeps, and for
    whom (`reach`) and its columns; its answer is then a question any flow
    takes.
  - In Page mode a group's details say **Drawn** in the page, over it as a
    dialog or as a drawer (`layer: dialog | drawer`), and a group in the
    page may be **In** a layer group (`in:`).
  - The Code page's: an Input card of a name of the address says what it
    **Holds**, a name of its route or a key of its query holding text or a
    list (`{ address: X, holds: text | list }`, and a new one may be named
    so); an input may be **A code editor** (the kit's `code-editor`): what
    it **Edits**, a cell or a whole file, and the buttons of the page that
    Ctrl+S, Ctrl+Enter and Ctrl+Shift+Enter press (`look: { mode, save,
    run, whole }`); a component of code cells (the kit's `code-cells`) says
    its empty words, **Its editor** (the code editor the cell being edited
    draws) and the page's elements drawn in its cards (`cells: { editor,
    drawn: { status, editing, source, output } }`); a text's look offers
    `listing` with the others, from the kit's manifest.
  - A table whose row the flow takes (its Input card, and its component)
    says what a row pressed in it **Lets go**: the other tables of the page
    whose row is picked, ticked (`{ row: exp-list, lets-go: [exp-runs] }`,
    one way only).
  - **Played as**, under **It starts**: signed out, a made-up admin or a
    made-up member (`reader: admin | member`, under the flow's `page:`;
    played so by play.py `--readers`, and Build writes it no test of its
    steps).
  - In Page mode, a page's details (on the app's page list) say how a
    reader **reaches** it: by its own address, by a link in an element of
    another page (`from:`), or by rows picked and a button pressed
    (`reach: { pick, rows, press }`: the table, the rows, 1 the first, and
    the button, none where the row's own link opens it).
- **At a phone's width** (760 px and less) every control of the Design page,
  Page mode and the flow view alike, is 44 px each way, by one rule at the
  end of `web/flow.css` (a tick by the label that holds it).
- **A value changed** in a panel draws the page again around the panel,
  which is kept as it is (focus and a press landing on it are not lost); a
  change of what the panel holds draws it again once the pointer is up,
  with the control in hand kept in hand.
- **The steps** sit under the graph and the panel: added (what is done, and
  to an element that fits it: Press a button, Type into or Pick an input,
  See a component), moved earlier and later, taken out.
- **Save** writes the flow, the page, `app.yaml` and `samples/inputs.yaml`
  (and takes away the file of a flow removed or renamed), then asks the
  reader again and says where it reads back anything other than what was
  written. **Build** saves, then writes the page; its faults are said one a
  line in the head, then "nothing was written", and each, pressed, chooses
  the card it names, which is edged red in the graph. **Run the flow** (and
  the header's Run) saves, builds, puts back the sample rows of each table
  filled by samples that has no rows yet (`seed.co --if-empty`: an app's
  `data/` is not kept in git, so a fresh clone has none), starts the app in
  a preview, shows the
  page on Web (1280 wide, made smaller), Phone (390 wide), VR and AR (the
  drawn page entered in the made-up headset the app serves at `/studio/`,
  opened with `plain=1`: the eye's view alone), then plays the page's tests.
  A failed step is said in the steps' words ("step 2 did not hold: Past
  sessions did not change after step 1 (Type into Day, 2026-11-06)"), its
  chip marked, with the hint that a table's sample rows decide what a test
  sees where the element reads a question. Once the definition is saved
  after a run, the run's line says the preview is older than the definition.

- **The step player in Run mode.** Once the preview is up and the page's
  unit tests have run (they keep their own chip, "its tests"), the flow in
  view is played by `play.py` on Web, Phone, VR and AR (about 3 to 4 s a
  display). Each device frame carries its own tick or cross (or "playing",
  "waiting"); a failing step's words, in the player's own, are shown under
  that frame, and the step is marked in the steps strip with the displays
  it failed on. **Run all** in the rail plays every flow (about 13 s a
  flow), starting the preview first when it is not running or is older than
  the definition. The rail shows each flow's last outcome: its unit test and
  its play; a flow never run shows nothing, and one the player left out (its
  `on:` lacks the display, or its steps write the app's own rows) shows a
  dash and is counted apart from those that failed. The player and a run take turns:
  the helper refuses one while the other is going.
- **Looks.** A Button card's panel shows the looks its kit component lets it
  pick (from `/flow/describe`'s components: for a button, `shows` text, icon
  or both); a choice that needs an icon opens Crow's icon set, each with a
  small picture beside its name (`web/icons.js`, copied from Crow's
  `crow_runtime/src/layout.rs`). It is written on the element in the page's
  file as `look: { shows: icon, icon: refresh }`, and nothing for text. In
  Run mode, **Looks** lists the page's controls that have a look, each
  opening the same choices; a pick saves, builds, starts the preview again
  and loads the four frames again, and says how long it took. Build's look
  faults name the element: pressed, they choose its card.
- **A flow removed** leaves the view in Flow mode, on the next flow, or on
  the app's empty state with New flow.

The Bench takes `plain=1`: the eye's view alone, filling the window, with no
measures over it and none of its controls (the Design page frames it so).

`?flow=APP.FLOW` opens the page on a flow; `?theme=light` draws the page light;
`?helper=` names the helper to ask, one of this machine alone (`localhost`,
`127.0.0.1`, `[::1]`): any other address is left aside.
The helper's asks for it (header `X-Lory-Studio: 1`). A design is named by
its place in the list, `at`; the page says its folder too, `of` (in the
address, or in the body of a POST), and is answered for that folder wherever
it stands in the list, or refused where it is not open: a page left open
while the Studio is started again on other designs writes into none of them.

    GET  /spec/list                      the designs open: {folders: [{folder, files}]}
    GET  /spec/all?at=N                  every .yaml of design N in one answer: {folder, files: {name: text}, kit}
                                         (a hidden file is none of its files; `kit`, the kit's manifests, is /spec/kit?at=N alone)
    GET  /spec/read?at=N&name=NAME       one of them, its text
    POST /spec/write {at, name, text}    one written whole, in one step
    POST /spec/remove {at, name}         one .yaml of a design taken away (a flow removed or renamed): {removed, kept}, `kept` its
                                         name in the design's .removed/, where nothing kept is ever written over
    GET  /spec/queries?at=N              the app's queries/*.sql: {folder, files}; POST /spec/query {at, name, text} writes one
    GET  /flow/describe?at=N             the definition, with each flow's cards and links
    GET  /flow/code?at=N&file=NAME       custom/NAME.co, read only: {path, exists, text} (`&as=notebook`: notebooks/NAME.co)
    POST /flow/build {at}                Build: {ok, wrote, faults, says, seconds}
    POST /flow/try {at, flow, question, inputs}   one question asked over the app's data folder, a table that samples fill given its
                                         sample rows first where it has none: {count, ms, columns} or {refused}, which says where
                                         the samples could not be written
    POST /flow/call {at, flow, action, inputs}    an action's custom code called the same way
    GET  /flow/runs?at=N                 the runs a schedule kept for the app
    POST /flow/run {at}                  Build, then the app in a preview: {running, url, …}
    GET  /flow/state?at=N, POST /flow/stop {at}
    POST /flow/steps {at, page}          the page's tests: {tests: [{name, ok, says}]}
    POST /flow/play {at, flows?, surfaces?}   play.py against the running preview: {ok, results: [{flow, surface, ok, failure, steps}], seconds}
                                         (refused while another play or a run is going; /flow/state says what it has done so far;
                                         a flow left on a display is no failure, its result marked `off` or `not_played`)
    POST /flow/conform {at, page, surfaces?}  conform.py over one page of the preview: {ok, faults: [{surface, kind, at, says}], checked}
                                         (refused where it looked at nothing)
    GET  /project/offered, POST /project/new {name, …}, POST /project/open {folder}

What is refused answers 409 with why. A program it runs (`crow`, the
player, the checker, the preview) is ended with all it started when it is
past its time and when the Studio ends.

`tests/designer_walk.py --scratch FOLDER --trial DESIGNER-TRIAL --crow CROW`
proves it: in a copy of the trial with its flows and page taken out, it makes
both again by the page's own controls, saves, builds, and holds the page
Build writes to the trial's `build/expected/sim_trial.co` byte for byte.
`tests/designer_acts_walk.py --scratch FOLDER --sample KIT-SAMPLE --tools DESIGN --crow CROW`
does the same for flows that act: in a copy of the kit sample with its
Things page, its three flows (a thing added, a row's count changed, a row
removed, asked first, a dialog and a drawer), its Counts page and their
flows (a notebook's answer it gives, prices joined, the counts added up by
day by a question over an earlier output, the notebook's answer shown on the
Things page) and their sample inputs taken out, it makes the pages and the
flows again by the page's controls alone (and puts the list after the
buttons in Page mode), saves, builds, and holds `generated/things.co` and
`generated/counts.co` to the sample's byte for byte and the copy described
to the sample described.
`tests/designer_forms_walk.py --scratch FOLDER --root ROOT --tools DESIGN --crow CROW`
opens every flow of the four designs (Myna, finchdash, the kit sample, the
samples app), none read only, presses each card and gives each field of its
panel its own value again (no file is marked changed), then saves every
flow file and holds the four definitions byte for byte.
`tests/designer_rebuild_walk.py --scratch FOLDER --myna MYNA --tools DESIGN --crow CROW`
takes four of Myna's flows out of a copy (pick-the-theme, keep-the-settings,
open-a-dashboard, compare-runs: a change and the frame's handler, custom
code handed the reader's role and telling done, a go handing a value, shows
while, starts: opening, a take of the address, charts of points and lines),
makes them again by the controls alone, and holds each file to Myna's (less
its comment), the pages Build writes to Myna's, and runs their tests.
`tests/designer_tables_walk.py --scratch FOLDER --sample KIT-SAMPLE --tools DESIGN --crow CROW`
holds the Data page's Build, Remove and Rename (below).
`tests/designer_looks_check.py --samples APP --scratch FOLDER --crow CROW --tools BUILD --drawn DRAWN`
gives two buttons of a copy of the samples app a look through the page
(icon, and both), saves, builds, holds the page file's `look:` lines and the
generated `button[icon['…'], …` lines, then plays the page's flows on four
displays.

### The Data page

**Data** lists the app's tables and sources; a table picked shows its
columns, how it is filled and what reads it. Under the list, **Build**
saves and writes the app, as a flow's Build does, its words and faults said
under it. A table's **Rename…** and **Remove the table…** are refused while
anything names it, saying what: the flows that read it, write it or name it,
the import that fills it, the pages whose elements name it ("Not removed:
things is read by the flows add-thing, change-thing; …. Take it out of each
first."). A table nothing names is renamed in `data.yaml` (and its samples
file's `table:`), or removed from it after asking (its samples file is left,
and said). A rename refuses rather than rewrites the readers: a flow's
custom code, a notebook or a query names a table in words no page here
rewrites, so a rewrite of the flows alone would leave a definition that
reads but does not run.

## Playing a design's flows

`play.py` reads an app's design through the designer's one reader
(`describe.co`). It then plays each flow's `steps` in order, in a headless Chrome,
against the running app, on Web, Phone, VR and AR (those of them the app's
`devices:` names; `conform.py` checks the same). For each flow and each
display it says whether every step held. VR and AR are entered through Lory
Studio's made-up headset, the same one `conform.py` and `sweep.py` use.

    python3 -I play.py <design folder> --at http://127.0.0.1:3950 \
        --tools <lory/packages/design> --kit <lory/packages/kit> --crow <crow> \
        [--app FOLDER] [--flow ID]... [--journey ID]... [--surface web,mobile,vr,ar]
        [--order flow|display] [--own-rows] [--readers FILE] [--json report.json] [--shots DIR] [--show]
        [--wait 20] (seconds a `shows` or `changes` is waited for)

It prints one line for each flow on each display (`ok`, or `FAIL` with the step and
why), then a table of flows by displays. It exits 1 if anything failed, and if nothing
at all was played. What goes wrong in a step, whatever it is, is that step's failure: the
rest is played, and the rows are put back. A flow with no steps has nothing to do or to see:
its line reads `NOT … not played`, which is no failure. `--json`
keeps each step: what was done and how, what the page sent the app, the
words read before and after, and the seconds taken. `--shots` keeps a picture
of each display at the end of each flow. It uses only the standard library and the Studio's own `studio.py`,
`conform.py` and `tests/drawn/sweep.py`.

Each flow on each display starts fresh. The last page is closed (and its socket
with it), the origin's cookies and storage are cleared, and the flow's page
is opened anew: `/route` (Web; Phone at 375 wide with touch) or
`/_drawn/route` entered in VR or AR.

### Flows in order, and journeys

A flow that starts after another (`after:`) is played after it: the flows
it starts after are played first on the same page, then its own steps. A
step of theirs that fails fails the turn, said "before it, start-session
(after:), step 2 …". A journey (`journeys/<id>.yaml`, the design package's
README says its form) plays its flows in order as one turn, on one page
opened once; a failure says which flow of it ("flow 3 (focus-a-symbol),
step 1 …"). By default every flow is played, then every journey; `--flow`
and `--journey` name some (either, or both). A flow or a journey with
`on:` is played on those displays alone; on the others its line reads
`OFF` and its cell `off`, which is no failure.

A flow on a page written by hand says the app's own tables its steps
write (`writes:`). Its line reads `NOT … not played` and is no failure,
unless `--own-rows` says the app played is a copy whose rows may change.
The apps' `test.sh` play every flow and journey after `conform.py`: on
the app `CONFORM_AT` names (`PLAY_OWN_ROWS=1` passes `--own-rows`, for a
copy alone), or, where it names none, on a copy of the app each serves
itself on made-up rows in a scratch folder, stopped and removed after
(finchdash's `tests/play_rows.co`, Myna's scratch workspace).
`SKIP_PLAY=1` skips the flows, `SKIP_BROWSER=1` the browser altogether.

### Signed in as a made-up reader

A workspace with no users has one reader, an admin, and asks nobody to
sign in: every flow is played signed out. A flow that needs a workspace
with users says the role it is played as at the top of its file
(`reader: admin`, `reader: member`); play.py reads it there, and Build writes
it no test of its steps (a page's test has no users). `--readers FILE`
names the made-up readers by role, a JSON file
(`{"admin": {"user": …, "password": …}, …}`) that the seed of a scratch
workspace wrote and that stays in its scratch folder (Myna's
`tests/play_readers.co` makes `play-admin` and `play-member`, their
passwords made up there). Each such turn begins signed out, then the
reader signs in on the web page as a person does (the form's user and
password typed, its button clicked) and the turn is played with that
cookie, on the web or in the headset. Without `--readers` such a flow
reads `NOT … not played` (no failure). A journey's flows are one reader's.
Once a workspace has users, a flow that says no reader meets the sign-in
form: play those before the readers are added. `conform.py` takes
`--readers FILE --as ROLE` and holds the pages signed in as that reader.

### A page reached by a pick and a press

A page whose route has a part that varies (`route: /runs/:run`) has no
address of its own to open, so its entry in `app.yaml` says how a reader
reaches it: `from: ELEMENT`, the element of another page whose first link
to it is followed, or `reach: { pick: TABLE, rows: [1, 2], press: BUTTON }`,
those rows of a table of another page picked and that button then
pressed (Myna's Compare: two runs of Experiments' `exp-runs` picked, then
`exp-compare`; a run's page: one picked, then `exp-open`; a model's page:
a model of `mdl-list` picked, then `mdl-open`). With no `press`, the
row's own link to the page is pressed. `conform.py` reaches such a page so on each display (a
click, a tap, a press in the headset, where a table written by hand has
its row chosen first and what the row holds pressed under it), then holds
it at the address reached; where it is not reached, that is the page's
fault on that display. A row shown picked already (its `_picked` cell,
the table's mark, a ☑) is not pressed again, which would take it back. The Studio's reader refuses a varying route that says neither.

### A flow that writes

A flow whose `does` writes, changes or removes rows changes the app it is
played on. So each turn of it (the flow on one display) begins from the same
rows: before the turn, the tables it writes are put back from their sample
rows by the design package's `seed.co` (each table's folder under the app's
data folder emptied, then its rows from `samples/` written; `--app` names
the app, the design folder's own folder unless given). Once every turn is
played, those tables are put back once more, so the app is left with its
sample rows. A flow played twice, or alone, finds the rows it was written
against, and `--order flow` and `--order display` play the same turns.

A table that no samples fill (`filled-by:` a job, or nothing) holds the
app's own rows: a flow that writes one is not played. Its line reads `NOT
<flow> on <display>, not played: it writes <table>, whose rows are the app's
own …`, its cell in the table `not`, and it is no failure.

### The verbs

| verb | Web and Phone | VR and AR |
|---|---|---|
| `enter`, `pick` | The control in the element with that id is scrolled to and pressed for real (a CDP mouse click on Web, a touch tap on Phone). A date, time, select or range is then set the way a browser's own picker leaves it: the value, then `input` and `change`, which is what Crow's loader listens for. A text or number field is emptied and typed into (`Input.insertText`). The control must then hold the value. | The element's control is found by its label (its name in the drawn page) when that name is its own and only one control has it. Otherwise the target under the node of that id is used, and the report says so. For a date: the field is pressed, its calendar is opened by its icon, the month is turned with the calendar's arrows, and the day is pressed where it is drawn. For a time (Lory's time picker, which raises no keyboard): the field is pressed, then its arrows, a step of the picker's minutes each, until it reads the time, then Tab. For a text field: it is pressed, the drawn keyboard comes up, `drawn_type`, then Tab. A select is opened and its choice pressed by its words, where the list shows it; one out of sight in a list longer than the panel has room for is chosen by the arrow keys. |
| `press` | A real click or tap at the centre of the button in that element (its first, or, where `samples/inputs.yaml` gives the element words, the button reading them: one of a row of choices). A link (the frame's `nav-<page>`) is waited for until its page is open, and sends nothing; on Phone, where the frame's links are behind its Menu, Menu is tapped open first. It fails if something else covers that point, or if the button is shut (disabled): "its button is shut: the page does not let it be pressed (it opens once a row of Things is picked)". After a press whose action empties inputs (`clears:`), each input the flow entered must no longer hold its value (waited for up to `--wait` seconds), but where it held that value before the flow entered it. | `drawn_press` by its label (or its target, as above; given words, the target under its node that reads them; a link waits for its page drawn); a button drawn shut fails the same way, and the emptied inputs are read from the audit. |
| `shows` | The element is there, takes room, and shows words, and they are not that its question could not be asked. This is waited for up to `--wait` seconds. | The node of that id is in the drawn page's audit and has such words (a table's cells count). |
| `changes` | What the element shows now differs from what it showed just before the last `enter`, `pick`, `press` or `waits`. This is waited for up to `--wait` seconds. An element that is gone, hidden or whose question failed is not seen to change; one that is still there and whose words have gone (a note taken away) is. | The same, read from the audit: the node's words and its table cells. |
| `waits` | So many seconds are let go by. | The same, the headset's frames going on. |
| `stays` | The element shows what it showed before the last `waits` (or `enter`, `pick` or `press`), and it does show something. | The same, read from the audit. |

The two acting verbs are also held to one more test: the page must have sent the app
something over its socket. An `enter` or a `pick` must leave the page at the sample
value: the last it sends for that control is that value (a slider sends what it passes on
its way). A binding that did not hear the control fails the step there, and does not
wait for a `changes` to fail later. A choice that is on already tells the app nothing
when it is pressed, so it is left as it is; in the headset, where the drawn page does not
say which is on, the app's own word is taken, and a switch that stood as wanted, and is off
it once pressed, is pressed back. Before the first step, the elements read by
`shows` and `changes` are read until two reads a second apart agree, so a page still
filling in is not counted as a change.

The sample values are the design's `samples/inputs.yaml`. The running app
reads its own data folder, not the design's sample rows. So a value that changes
the output in a unit test might not change it in the app. The `--json` report
shows the words before and after, so you can see what really changed.

### What it cannot do yet

- A code editor is not typed into: no design's flow does, and what it holds is
  no control's value.
- A date in the headset is chosen only in the form `yyyy-MM-dd`, from a
  one-month calendar.
- The calendar's arrows are pressed at the corners of the calendar's head.
  That is where Lory's `pickers.co` takes them today. It is not a named target.
- `shows` asks only for words. It does not check that they are the right words,
  and it does not check that a table has rows.
- An element's own `on:` (displays the design leaves it off) does not say where a flow is
  played: a flow with a step on such an element says its own `on:`, else that step fails on
  the others.
- It does not tell a fault of the app from a fault of the design or of the
  player. The failure line says what was done and what was seen. That call is yours.
- Only the made-up headset is used, not the real Quest over the cable.

## Walks

A walk is a list of steps taken in the made-up headset, as JSON. The
Studio's page runs one pasted into it; `studio.py walk` runs the same from a
shell, in a browser with no window, and a walk draws what it drew the last
time: the headset's clock is the walk's own, a frame a step.

    {"name": "the scene example, in a headset",
     "build": "../../examples/scene/main_web", "at": "/index.html",
     "steps": [
      {"do": "enter"},
      {"do": "wait", "frames": 20},
      {"do": "shot", "name": "standing"},
      {"do": "aim", "at": [0, 1, -2]},
      {"do": "shot", "name": "the ball pointed at"},
      {"do": "stick", "hand": "left", "y": -1, "frames": 36},
      {"do": "cost", "frames": 120}
     ]}

A walk says where its page is: `"build"`, a web build's folder beside the
walk (it is served for the walk's length), or `"at"`, the whole address of
a page some site is serving (`--at` names another).

| step | what it does |
|---|---|
| `enter`, `leave` | into the headset, and out |
| `wait` | frames drawn: `"frames"` of them, or `"ms"` of the headset's time |
| `until` | frames until `"js"` is so (`"most"` milliseconds, then it has failed) |
| `head` | the head put at `x y z`, turned `turn`, nodded `nod` (any of them) |
| `look` | the head turned to face a thing the page names (`"on"`) or a point (`"at"`) |
| `hand`, `aim` | a hand put, or its ray aimed: `"through": [u, v]` a point of an eye's picture, `"at": [x, y, z]` a point of the room, `"on": "name"` a thing the page names |
| `press` | aim, the trigger down, a few frames, up |
| `down`, `up`, `drag` | a press in parts; a press carried from one place `"to"` another |
| `squeeze`, `stick`, `button` | the grip; a thumbstick held `"frames"`; A or B |
| `check` | `"js"` must be so (`"says"` what that means) |
| `shot` | an eye's picture, held to the one kept under its `"name"` |
| `cost` | what a frame costs over `"frames"`; `"under"` a number of milliseconds to hold it to |
| `count` | a frame's WebGL calls; `"draws"` to hold them to |
| `targets` | what the page names, measured in dp: it fails where any is under what a guideline asks (`"note": true` tells it and goes on; `"kind"` `target` or `text` measures the one) |
| `replay` | a recording played through (`"recordings": {"name": "file.json"}` in the walk) |
| `js`, `say` | JavaScript run in the page; words in the report |

In `js`, `sim` is the headset, `crow` the page's program, `page` its
window. A hand is the right one unless the step says `"hand": "left"`.

A step holds only where it did something: a press, a stick or a cost in a
page that is not in its headset, a hand or a head given no place to go, a
page that names nothing to size, a recording with no frames each fail with
what they lacked. After a `check`, a `shot`, a `cost`, a `count` or a
`targets` that failed the walk goes on, to say what else is wrong; any
other step that fails ends it, and so does one in which the page's program
stopped, with what the program said. A walk with no steps is refused, and
so is a page that cannot be opened.

**Pictures.** The first time a walk is taken its pictures are kept beside
it (`scene.shots/standing.png`). After that each is held to the one kept:
more than half a percent of its dots differing fails the step, and the new
picture and a picture of where they differ are written to `scene.out/`.
`--update` keeps the new ones instead, those of steps that held. Kept pictures are a machine's own —
another graphics card rounds an edge another way — so a walk first taken
elsewhere is taken there with `--update`.

`./test.sh` takes `walks/scene.json` and `walks/controls_ar.json` after it
builds the examples, where there is a Chrome.

## Recordings

What a headset did, frame by frame: where the head and each controller
were, what was pressed, what each frame cost. `Keep what I do` keeps one of
the made-up headset; `Save` and `Load` are a JSON file; `Play` has the
headset do it again, frame for frame, and a walk's `replay` step does the
same from a shell. What a recording holds pressed is let go of as it ends
or is stopped. What is being kept when its page is left is kept as far as
it went.

A recording taken from a real headset is played the same way — with its
own eyes (each eye's projection and place, as that headset gave them), so
the desk shows what was shown there. The page is the desk's own copy,
though: it is in the state the recording found it in only if it is brought
there first.

## The real headset

A Quest on its cable, with Developer Mode on and `adb` installed (the
Studio installs nothing; where there is no `adb` it says so):

    python3 studio/studio.py device state          # what it is, what its browser shows
    python3 studio/studio.py device open URL       # a page opened there (this Mac's port reached)
    python3 studio/studio.py device record         # the page's doings in VR kept from now on
    python3 studio/studio.py device take FILE      # the recording, and how its frames went
    python3 studio/studio.py device cost           # frames a second, a frame's cost, the waits between
    python3 studio/studio.py device profile        # where its frames' time goes (worn, in VR)
    python3 studio/studio.py device shot FILE      # a picture of its display, both eyes
    python3 studio/studio.py device eval JS        # JavaScript run in its page
    python3 studio/studio.py device awake | rest   # its display kept lit off the face, and given back
    python3 studio/studio.py device serve          # the helper alone, for a Studio's page some site serves

`record`, `take`, `cost` and `profile` need the page in VR, which needs the
headset worn: a Quest enters no session on a desk. `awake` answers for the
wear sensor so the display stays lit while it is set down; `rest` gives the
sensor back, and is always given after.

With `python3 studio/studio.py serve` running, the Studio's page reaches
the headset too (*The real headset*, at its foot): `Open this page there`,
`Record`, `Take the recording`, `Mirror` (pictures of its display, about
one a second), and `Follow`, which moves the made-up headset as the real
one moves, a dozen times a second, so someone at the desk sees where the
wearer looks and points.

The helper listens on this machine alone and answers pages of this machine
alone (its own name asked for, a local page asking, a header no other
site's page may send): these asks of the headset, and those listed under
*The Design page*, which work on the designs it was started with, a project
made or opened there, and the apps these build, and on nothing else.

## Where the time goes

    python3 studio/studio.py profile walk.json

takes the walk, then profiles six hundred frames where it ended (so the
walk ends in the headset; one that ends before its last step is not
profiled) and says where the time went: by kind — memory
taken and given back, JSON written and read, Crow's runtime, the loader,
the program's own functions, the packages it uses — and by function, each
named as its source names it (`room::kite·wall·drawn`,
`room::lory·space·_uniform`). `device profile` asks the same of the real
headset's frames.

## What a page gives

- **`window.crow`**: the loader's answer (`Crow.start(…).then((page) =>
  { window.crow = page; })`), as the page a web build writes keeps it. The
  Studio enters VR through it and reads its canvas.
- **`window.lory_targets()`**, where sizes are to be measured: a list of
  `{name, kind, quad}`, `kind` `"target"` (a thing pressed) or `"text"`
  (words, the quad as tall as their letters), `quad` four corners in the
  room's metres — top left, top right, bottom right, bottom left. Lory's
  window gives every control and every run of words of the page it shows
  (`packages/window/web/room.js`), and so does Myna's room, which is
  one. A thing marked `hidden: true` is laid but scrolled out of view
  (the drawn page's): it is not sized, and a walk's `press` on it calls
  the page's `drawn_reveal(id)` first and waits for it to show.

The room's axes are WebXR's: x to the right, y up, the reader facing −z;
a turn is to the right as it grows, a nod up.

## What it is not

The made-up headset draws what the program draws and nothing a headset
adds: no lens, no reprojection, no frame dropped for being late. It has
controllers and no bare hands, and a session asked for as passthrough is
shown on a grey ground, not on a room. Its time is the desk's. What a
thing looks like and whether it can be reached are found here; whether it
is comfortable, and whether it is fast enough, are found in the headset —
with `record`, `cost` and `profile` to say what happened there.

## Files

    studio/studio.py          the shell side: serve, walk, profile, device
    studio/flowtools.py       the helper's /flow/ asks: describe, build, try, run, steps, code, conform; new projects;
                              and what any of these files reads of an app.yaml by itself
    studio/conform.py         a running app held to its design on four displays (a definition in the new form read
                              through describe.co, `--tools` and `--crow`; one of the older form through spec.js)
    studio/play.py            a design's flows played step by step on four displays
    studio/web/index.html     the Studio's page (studio.css, studio.js)
    studio/web/headset.js     the made-up headset, and the recorder for a real one
    studio/web/walk.js        the walks, run by the page and by studio.py alike
    studio/web/design.html    the Design page (page.css, page.js)
    studio/web/spec.js        a design's YAML read, written and checked
    studio/web/flow.js        the flow view of a definition in the new form (flow.css)
    studio/web/data.js        the Data page
    studio/web/icons.js       Crow's icon set, for the look picker
    studio/walks/scene.json   the scene example walked (scene.shots/: its pictures)
    studio/walks/controls_ar.json   the controls example walked in a headset that shows the room (controls_ar.shots/)

Its tests. These seven run with no `crow` and no design but their own, a
Chrome where it is said (with none, what needs it is skipped):

    studio/tests/server_test.py    who may ask the helper, a design's files read, written and removed, new projects
    studio/tests/socket_test.py    a browser's debugging socket, a browser and a headset's cable, each stood in for
    studio/tests/tools_test.py     the programs the helper runs, stood in for: their time, their end, two asked at once
    studio/tests/held_test.py      no browser a test starts reaches past this machine (a Chrome)
    studio/tests/headset_test.py   the Studio's page, its headset, recordings and walks (a Chrome)
    studio/tests/conform_test.py   what conform.py lets by and what it does not, small pages held to a design (a Chrome)
    studio/tests/play_test.py      what play.py says held and what it says did not, a small page played (a Chrome)

These drive the Design page in a Chrome, with a `crow`, over a copy of a design:

    studio/tests/designer_walk.py   the trial's flows made again by the page's controls
    studio/tests/designer_acts_walk.py   the kit sample's flows that act made again the same way (acts_shelf/: a page written by hand to hold one to)
    studio/tests/designer_data_walk.py   the kit sample's stock, a table copied in each morning, made again in the Data page
    studio/tests/designer_timer_walk.py   the kit sample's Clock page, a timer and a schedule, made again
    studio/tests/designer_grants_walk.py   who may view and who may run, set again in Who may view
    studio/tests/designer_palette_walk.py   components picked from the kit's manifests, and their looks
    studio/tests/designer_looks_check.py   two buttons' looks picked, held to the page Build writes and to the running app
    studio/tests/designer_project_walk.py   two projects made (in Myna, standalone), a flow built, one run and checked, one opened
    studio/tests/designer_run_walk.py   a page shown running on four displays, checked, a fault pressed
    studio/tests/designer_typing_walk.py   words typed into a field kept, focused and committed once when the page is drawn again
    studio/tests/designer_telemetry_walk.py   finchdash's Telemetry read and written back byte for byte, its fills and Try
    studio/tests/designer_forms_walk.py   every flow of the four designs opened, none read only, saved byte for byte
    studio/tests/designer_rebuild_walk.py   four of Myna's flows made again by the controls alone, built and tested
    studio/tests/designer_tables_walk.py   the Data page's Build, a table's Remove and Rename
    studio/tests/designer_myna_walk.py   Myna's lets-go, readers, a page and its reach changed by hand line for line, Save with a key it does not know
    studio/tests/designer_files_check.py   what the page writes into a design's files read back as it was typed, the rest of each file kept
    studio/tests/designer_saving_walk.py   a change made while Save writes, a file another hand changed, one that cannot be read or written: nothing lost
    studio/tests/designer_names_walk.py   an element, an output, a flow or a key given another name, followed everywhere; what goes with a thing taken out
    studio/tests/designer_played_walk.py   a flow the step player left out told apart from one that failed

### Groups

A page lists its groups once, each with an id and the heading its elements
stand under; an element names its group by that id:

```yaml
page:
  id: simulation
  groups:
    - id: sim-session-setup
      label: Session setup
  elements:
    - id: sim-date
      type: datepicker
      label: Date
      group: sim-session-setup
```

A group's id is unique in its application, as an element's is, and a flow
may say a group `shows`. The app draws each group as one card that carries
the group's id, so a fault on a page is found by the group it is in. In the
Design page a group is a line of the tree (its heading, then its id): the
line picks it (its id and heading are in Details, and its card is outlined on
every surface), the arrow folds it, `+ group` on the page's line adds one,
and an element's group is chosen in its Details.

## A chart's contents

An element of type `chart` may say what it draws, under `chart:` — `sample` (real
figures, a file of the design's `samples/`), `candles`, `lines`, `panes`, `ladder`,
`marks`, `controls`, and `depth`, which is what the third dimension is in VR and AR
(`flat`, `volume-at-price`, `timeframes`, `heavy-days-forward`, `layers`). A chart
with no `chart:` is drawn as a blank. On a page the chart is flat on every surface;
in a VR or AR room the chart that is picked stands out on a panel of its own with
its depth, and a drag on it turns it. The Design page shows the chart as the
app draws it.

### Themes

The shell owns the theme: `shell: themes: {web, mobile, vr, ar}` in its
`app.yaml` names the theme each surface is drawn in, and a surface with no
word there is drawn in its usual one (web and phone light, VR and AR dark).
The Design page keeps the key as it is written.
