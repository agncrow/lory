# design

The design package: an app's definition read, held to itself and turned
into the app's Crow code. It is step 4 of the re-architecture
(`myna/docs/rearchitecture-steps.md`), grown from the designer trial's
Build (`designer-trial/build/`, which it replaces).

## The definition

An app's definition is one folder of YAML, `design/`
(`myna/docs/rearchitecture.md`, section 7, says it whole):

```
design/
  app.yaml        the app: id, name, its host (Myna) or its own frame, the port
                  it is served on, its navigation group, its pages; and all that
                  Myna's manifest (myna.json) says of it (below)
  pages/<id>.yaml what is on a page: groups (sections) and elements, each with
                  an id, a type (a component of the kit) and a label
  flows/<id>.yaml how a page works: takes, asks, does, gives, shows, steps;
                  on a page written by hand, its steps alone
  data.yaml       the tables the flows read: columns, kinds, key, what fills
                  each (`filled-by:`), `writes: true` on a table a flow's
                  action writes, `needed: true` on a column no row leaves empty;
                  the sources the app copies from and the imports that fill
                  its copied tables (Sources and imports, below)
  samples/        sample rows for each table (`samples:`), and what a test
                  enters (inputs.yaml)
  journeys/<id>.yaml  several flows played in order as one (below)
```

`app.yaml` holds what `myna.json` holds, so a page is listed once and
Build writes `myna.json` whole, keeping what Myna saves into it while the
app runs (below). Beside the app's own keys
under `application:`:

| Key | Says | Manifest |
| --- | --- | --- |
| `data` | the data folder (`data` where none is said) | `data` |
| `programs` | the programs the app compiles, each a `.co` file | `programs` |
| `dashboards` | dashboards that are no page of the app's own: `name`, `program`, `about`, `every`, `params`, `tiles`, and `page`, `nav` where they have them | `dashboards` |
| `jobs` | notebooks run on a schedule: `notebook`, `every`, `since` | `jobs` |
| `settings` | the app's settings, a map of text | `settings` |

and on each entry under `pages:` its dashboard's own: `dashboard` (the
name the Dashboards page lists it by, its label where none is said),
`program`, `about`, `every` (seconds, 0 for never), `params` (a `name` and
a `default` each) and `tiles` (a `title`, a `draw` of bars, number or
table, and a `query` with Myna's keys: verb, table, by, of, how, on, op,
value, words, column, k, columns). The sidebar's link to a page reads its
label; the manifest's `nav` is written where the dashboard's name is
another. A page marked `by-hand: true` has its code written by hand: Build
lists it in the manifest and writes no code for it. Where the app is served
by itself (`serve.port`), the `main.co` Build writes serves such a page
from its module, `hand/<page>.co` (`use hand.<page>` and
`page['<route>', <page>.render]`, after Build's own pages), with the
words of the entry's `hand-note` said above its `use` line, why it is by
hand; Build refuses the app where that module is not there.

```yaml
application:
  id: finchdash
  name: Finchdash
  host: { application: myna }
  navigation: { group: Finchdash }
  pages:
    - id: scanner
      label: Scanner
      route: /scanner
      by-hand: true
      dashboard: 'VWAP Scanner'
      program: dashboards/scanner.co
      params:
        - { name: day, default: '' }
      tiles:
        - { title: Symbols, draw: number, query: { verb: run, table: scanner_summary, k: '1', columns: symbols } }
  programs: [dashboards/scanner.co]
  jobs: []
  settings:
    scanner_pinned: ''
```

An `app.yaml` that names none of these gets the manifest of one dashboard
a page and nothing else, as the trial's Build wrote it.

**How Build writes `myna.json`.** Key by key, as Myna itself writes the
manifest (`myna/myna/workspace.co`, `manifest_json`): a dashboard's keys a
line each, its tiles a line each, `group` and `status` where app.yaml says
them, `jobs` and `settings` always. So a rebuild of an unchanged definition
changes no byte of it, and what Myna saves changes its own lines alone.

**Who owns each key.** While the app runs Myna saves into the same file
(`workspace.co`): a setting's value (`put_setting`: a filter, a pin, the
account picked, a dashboard's parameters as `params · NAME`), a dashboard's
refresh and its tiles (`put_board`, `put_tiles`: the Dashboards page), a
dashboard made or removed there, and a notebook's schedule (`put_schedule`:
the Code page, the manifest's `jobs`). Those are the reader's once saved;
the rest is app.yaml's alone:

| Key | Owner | Build writes |
| --- | --- | --- |
| `name`, `group`, `status`, `about`, `data`, `programs` | app.yaml | app.yaml's, always |
| each dashboard of app.yaml (a page's, `dashboards:`): that it is there, its `name`, `program`, `about`, `params` (their names and defaults), `page`, `nav`, `see` | app.yaml | app.yaml's, always; one a reader removed is written again (Build says so) |
| a dashboard's `every` and `tiles` | the reader, once saved | the manifest's where a reader changed them since the last Build, else app.yaml's |
| a dashboard a reader made (no page, not app.yaml's) | the reader | kept as Myna wrote it, after app.yaml's |
| `jobs`, each notebook's schedule | the reader, once saved | as `every` and `tiles`, in the manifest's order, then app.yaml's the manifest lacks |
| `settings`, each value | the reader, once saved | as `every` and `tiles`; a key app.yaml names starts from app.yaml's value |

They stay in `myna.json` rather than moving into the workspace's records:
Myna's readers of them (the Dashboards page, the scheduler, the Code page,
every `setting`) read the manifest, and so does every app's page that keeps
a setting, so moving them would change Myna's every reader and every
running app's saved file; kept where they are, Myna is not changed at all.

**What a reader saved, told apart.** Build keeps the manifest as app.yaml
alone says it, beside the pages it writes: `generated/myna_designed.json`.
A value the manifest holds as that file has it was saved by nobody since the
last Build, and app.yaml's value now is written (so a tile renamed in
app.yaml reaches the dashboard); one that differs is the reader's, and kept.
Where both changed, the reader's stands and Build says it (`kept: the
dashboard Q: its tiles are kept as a reader saved them, and app.yaml's
change to them is not taken`); take the saved value out of `myna.json` to
have app.yaml's. With no `generated/myna_designed.json` (the first Build),
every value the manifest holds is kept. A page taken out of app.yaml takes
its own dashboard with it, its saved tiles, refresh and parameters
(`params · NAME`), and nothing else (a dashboard of a page is always
app.yaml's, since Myna makes none with a page; one under `dashboards:` is
told by the last Build's file).

**What the checker holds.** Every page is held to its own file (no id
twice, no element in a group the page lacks), and its id to being one the
code can carry (letters, digits and dashes, a letter first, and no other
page's there, where a dash is an underscore). A page written by hand is
held to nothing more: its elements need neither a flow nor a component
of the kit, and a flow on it says its steps alone (Flows in order). A page Build writes is held to the kit
(each element a component's, each look one its manifest declares) and to
its flows; while it has no flow (a page being drawn, a new app's first
page), an input or a button no flow uses is no fault. A group with nothing
in it is drawn as its heading and the line "Nothing in this section yet".
What `app.yaml` says for the manifest is checked too: programs are `.co`
files, a dashboard's name is one of a kind, `every` is a whole number, a
tile is drawn as bars, number or table and asks one of Myna's verbs with
Myna's keys alone, and a setting is one value.

**What the Studio's own check said, said here too.** describe also says
what the Studio's reader (`lory/studio/web/spec.js`, its check) said of a
definition as saved, so the Design page, its tests and the browser checker
read every fault through describe (each also in `faults_at`, with its file
and the thing it names: an element's, a group's, a tab's or a page's id,
`host`, or the app's id):

- a key a part does not take: app.yaml's `application` (id, name, type,
  status, host, services, devices, navigation, pages, about, serve, data,
  programs, dashboards, jobs, settings, when-refused), its `host`
  (application, shell, inherit), a page's entry there (id, label, route,
  nav, from, reach, on, by-hand, hand-note, dashboard, program, about,
  every, params, tiles, may-see), a page's file (id, groups, tabs,
  elements, seeds), a group (id, label, layer, in, look, while, across),
  a tab (id, label, elements, on), an element (id, type, label, group,
  required, primary, on,
  place, chart, caption, order, look, tip), a chart (sample, candles,
  lines, panes, ladder, marks, controls, depth, depth-samples), a reach
  (pick, rows, press) and a flow (id, label, page, on, reader, after,
  takes, asks, does, steps, gives, shows, starts, writes, may-run);
- a page, a group, a tab or an element with no label, and a tab with no id;
- a group that holds no element (while the page has some);
- a display an `on` names that is not one (web, mobile, vr, ar), or an
  `on` that is not a list;
- the host: a shell among the designs given beside this one
  (`describe.co DESIGN --among OTHER...`: the Studio gives the other
  designs open, conform.py the other folders it was given); with no
  `--among` (a design opened or checked alone) the host is not checked. What a host gives is theme, authentication, workspace or
  permissions, and an app that is not a shell names its host or stands
  alone (`type: app`);
- `reach` names an element of another page to pick and to press, its
  rows whole numbers from 1, and `from` an element of another page (of
  this app or of a design given beside it);
- the frame's elements (app.yaml's `shell:`): an id, a label, a kind the
  kit draws, no group but a toolbar of the frame (a page's elements are
  held to their kinds and groups with the page);
- an id the app uses twice: its frame's elements, its pages and their
  entries in the navigation (`nav-ID`), its groups, tabs and elements.

A workflow in the older form (a `spec/` folder's `workflow:` files) is not
the package's: the Studio reads and checks it itself, as conform.py does.

## Flows that act

A flow's `does` lists its actions. Each starts on a press
(`trigger: { press: ID }`, one action a press), or on a button of a dialog
the flow opens (below), and is one of:

| Action | Says | Written as |
| --- | --- | --- |
| `custom: file.function` (`as: function`, the default) | a Crow function of `custom/file.co`, handed `with: [ids]` (inputs, and outputs the flow takes), giving `gives` | the function called; its error is the page's notice |
| `custom: NAME`, `as: notebook` | a notebook, `notebooks/NAME.co`, handed `with: [inputs]`, its answer kept as `keeps: TABLE` | Myna's engine runs it (`engine.kept_run`); a question over the table reads it after |
| `write: TABLE` | a new row: `columns:` each `{ column, is: INPUT }`, `{ column, value: V }` or `{ column, next: true }` (one past the greatest, a whole number) | one call of `design.rows.written` |
| `change: TABLE` | the row picked in `row: TABLE-ELEMENT`: the `columns:` given, its key left alone | the same call |
| `remove: TABLE` | the row picked in `row: TABLE-ELEMENT` | the same call |
| `set: INPUT` | the input given `value: V` or `is: OTHER-INPUT` | the input's variable written |
| `again: [QUESTIONS]` | those questions asked again, and nothing else | their counters raised |
| `go: PAGE` | the page gone to, `with: [{ input: ITS-INPUT, is: MY-ELEMENT }]` | a link, the inputs in its address (below) |
| `dialog: ELEMENT` | a dialog over the page, handed `row: TABLE-ELEMENT`, showing `shows: [COLUMNS]`, asking `asks:`, its `buttons:` each doing an action next or closing it | the kit's `dialog` component in Crow's `modal` (below) |
| `drawer: ELEMENT` | a drawer at the page's side, showing the row it is handed, read only, and its `buttons:` | the kit's `dialog` component in Crow's `drawer` |
| `frame: HANDLER` | the frame's own handler (Myna's `workbench`), handed `with: [INPUT]`: `shell_set_theme`, the reader's theme | the handler called with the input's value |

An action may instead start on a change of an input the flow takes
(`trigger: { change: INPUT }`): Crow's `change = handler` on a bound input,
run once the change is written (a select as it is moved, a field when it
is left or Enter is pressed). One change, one action; a password's change
starts none. Where the action refuses it (custom code that answers
`error[...]`, a write that is refused, a reader who may not), a choice (a
select, tabs, a radio, a slider, a tick) goes back to what it stood on, so
that no page shows as set what was not; what is typed in a field stays as
it was typed, to be mended.

A write, change or remove, custom code or the frame's handler may say
`clears: [INPUT ids]`: once it is done (never when it was refused) each
input named goes back to what it starts as (its `default` in `takes`, else
'' or 0), so a form is not sent twice by two presses of Enter. It may also
name an output a custom action gives, which is emptied (no rows): a part
shown `while: { rows: editing }` is put away by the action that saves it.

A write, change or remove may say `ask-first: 'Remove this thing?'`: its
button asks, by Crow's own dialog (`button[..., confirm = ...]`, the words
the button's manifest gives under `asks-first`), and the server runs it
only on a yes. Each says what it asks again with `again: [question ids]`
(any question of the page); where it says none, each question of its own
flow over the table it writes is asked again. `again: []` says none: an
action is never written to ask nothing again, since a question of its own
flow over the table it has just written would show rows that are no longer
there.

```yaml
flow:
  id: remove-thing
  page: things
  takes:
    - { row: things-list }          # the row a reader pressed in the table
    - { press: things-remove }
  does:
    - id: remove
      trigger: { press: things-remove }
      remove: things
      row: things-list
      ask-first: 'Remove this thing?'
      again: [all-things]
  steps:
    - pick: things-list             # samples/inputs.yaml: `things-list: 1`, the first row
    - press: things-remove          # a test presses it; the player answers the dialog yes
    - changes: things-list
```

```yaml
    - id: add
      trigger: { press: things-add }
      write: things
      columns:
        - { column: id, next: true }
        - { column: name, is: things-name }
        - { column: count, is: things-count }
        - { column: day, value: '2026-11-19' }
      clears: [things-name, things-count]
    - id: change
      trigger: { press: things-change }
      change: things
      row: things-list
      columns: [{ column: count, is: things-new-count }]
      again: [all-things]
    - { id: clear, trigger: { press: things-clear }, set: things-name, value: '' }
    - { id: more, trigger: { press: things-more }, again: [all-things] }
    - id: away
      trigger: { press: things-looks }
      go: looks
      with: [{ input: looks-name, is: things-name }]
```

**The row picked.** A flow takes `{ row: TABLE-ELEMENT }`, a table whose
component says `picks-row: true` in its manifest. The table is written
with Crow's `click`, `key` (the table's key column, given by its
question), `mark` (the row picked is tinted) and `hide`; the key pressed
is kept as `<element>_picked`. A stat shows a column of it:
`{ element: things-picked, reads: things-list, column: name }`. A step
`pick: TABLE-ELEMENT` presses the row at the place samples/inputs.yaml
gives (1 the first row shown). A button whose action names a row (a
change, a removal) is shut until a row is picked: it is written with the
words its manifest gives under `shuts` (`disabled = things_list_picked eq
''` for Crow's button), so it cannot be pressed, nor its question asked,
before then; its handler still says "pick a row of Things first".

**One checked path for every write.** `rows.co` (`design.rows`, linked
into the app as `crow_modules/design` by Build) is the only way a page
Build writes changes a table: `written[dir, decl, mode, cols, vals,
picked, nexts]` holds the row to its declaration (every column one the
table has, each value of its kind, the key's columns there, a new row's
key not there yet as the table would keep it (`02` is the row 2) and not
empty, a changed or removed row there and its key unchanged,
no column the table says is `needed` left empty) and refuses with words the
page shows as its notice ("Add: a row of things needs its name"). The
writes of a table take turns, each from reading its rows to writing its
own, so readers who press at once are never given one number. A row
changed keeps what the table holds beside the declared columns. The
declaration is built once in the page, one function a table that every
action of it hands over:

```
fn things_declared[]
    return table_rows.declared['things', ['id', 'name', 'day', 'count'], ['whole', 'text', 'text', 'whole'], ['id'], ['name']]
```

A needed column is empty where it is text or a date of no words (spaces
are none); a number or a yes-no always holds one. A removed row is written again with `_removed` true (Magpie
keeps every batch); every question over a writable table reads through
`design.rows.live`, which leaves those out. Only a table marked
`writes: true` in data.yaml is written.

**Going to a page.** Crow has no handler that leaves a page, so a `go` is
a link (`a[label, href = ...]`); the inputs it hands are the target
page's facts in its address, as `page[route, view, url = [...]]` in the
`main.co` Build writes carries them. It asks nothing first.

**A dialog or a drawer.** An action may open a dialog over the page
(`dialog: ELEMENT`) or a drawer at its side (`drawer: ELEMENT`): the
element is the page's own, of type `dialog` or `drawer`, and its label is
the title. It is handed the row picked (`row: TABLE-ELEMENT`, which the flow
takes) and shows the columns of it named in `shows`. A dialog asks
(`asks:`, each `{ label, kind, from, to }`): `kind` is `whole` (a whole
number) or `text`, and a whole number's `from` and `to` are its bounds, each
a number or a column of the row it is handed ("1 to the trade's
quantity": `{ label: Quantity, kind: whole, from: 1, to: quantity }`). Its
`buttons:` are each `{ label, then }`: `then` names an action of the flow,
run when the button is pressed, or is `close`, which does nothing and shuts
it. What it holds is numbered after its element, what it asks first, then
its buttons: a step enters `things-recount-dialog-1` and presses
`things-recount-dialog-2`, and samples/inputs.yaml gives what a test enters
in what it asks. An action a button runs has no `trigger` of its own. A
drawer asks nothing: it shows the row, read only, and its buttons close it. Either may say a
line of words it holds (`says: WORDS`), written over what it asks; one
opened with no `row:` shows its words and its buttons alone.

```yaml
  does:
    - id: ask-count
      label: Ask how many are left
      trigger: { press: things-recount }
      dialog: things-recount-dialog      # an element of the page, type dialog, its label the title
      row: things-list
      shows: [name, count]
      asks:
        - { label: Left, kind: whole, from: 0, to: count }    # things-recount-dialog-1
      buttons:
        - { label: Save, then: save-count }                   # things-recount-dialog-2
        - { label: Cancel, then: close }                      # things-recount-dialog-3
    - id: save-count
      change: things
      row: things-list
      columns:
        - { column: count, is: things-recount-dialog-1 }
      again: [all-things]
    - id: show-details
      trigger: { press: things-details }
      drawer: things-details-drawer
      row: things-list
      shows: [name, day, count]
      buttons:
        - { label: Close, then: close }
```

Build writes it with the kit's components alone, never a page's own markup:
the kit's `dialog` view (`views.dialog[id, title, body]`) inside Crow's
`modal[..., open = ELEMENT_open]` or `drawer[..., open = ELEMENT_open, side
= 'right']`, after the other parts of its section (it takes no room where
it stands). The press that opens it (shut until a row is picked) empties
what it asks and opens it; what it asks is a fact of the page
(`things_recount_dialog_1`), a field of the input's kit line; the row it is
handed is a line of muted words in a dialog, a stat a column in a drawer;
its buttons stand in a row at its foot, those that close it first and
those that do something next last (primary). A button that does something
next holds what is asked to its bounds (the bound by a column read from
the row picked), runs its action (a write through `design.rows.written`,
its questions asked again) and shuts the dialog; one that closes only shuts
it. On a phone the dialog is as wide as the screen and the drawer rises
from the bottom (the kit's stylesheet); in a headset the drawn page draws
it as a raised panel in front of the window, the window dimmed, with the
same buttons (VR and AR alike).

**What the checker holds of actions.** An action says what it is; runs on
a button of its page; a write, change or remove names a table data.yaml
declares and marks `writes: true`, and columns the table has, each given
an input the flow takes, a value of its kind or `next` (a write's whole
number); a write gives every key column; a change or remove names its row
by a table the flow takes as a row, showing rows of that table, whose key
is one column, and a change leaves the key alone; `ask-first` is on a
component whose manifest says `asks-first`; `again` names questions of
the page; `set` sets an input; `go` goes to a page of the app that Build
writes, handing it inputs it has. A press starts one action at most, and
a press that starts one is not also in a question's `again`. A `pick` of
a table is of one the flow takes as a row, at a place inputs.yaml gives.
A write gives every column its table says is `needed` (an `is`, a `value`
or `next`); `clears` names inputs of the page, on a write, change or remove
alone. A dialog's or drawer's element is one of the page, of its type,
opened by one action alone and with a label (its title); it is handed a
row the flow takes, and shows and bounds only columns that row has; what
it asks is a whole number or text, a bound a number or a column, and a
bound by a column needs a row. Each button says words and what it does
next: an action of the flow (not one that starts on a press, a `go` or
another dialog) or `close`; a button whose `then` names nothing, or no
action of the flow, is a fault, and so is a dialog with no button that
closes it. A drawer that asks is a fault: it shows the row, read only.
The checker's words: "its button Save names nothing it does next", "bounds
things-recount-dialog-1 by the column colour, which the row picked in
things-list lacks", "opens a dialog with no way to close it", "opens a
drawer that asks".

**In the designer.** Each action is a card `do:ID`, its words what it is
("action, asked first, removes the row picked"), linked from its press,
from the row picked and from the inputs it gives columns from, to the
table it writes, and from that table to each question asked again (and on
to what shows it). The row a flow takes has no card of its own: it is the
table's component card (`show:ELEMENT`, "component, a table"), added where
the flow does not show the table itself, and the line "the row picked"
runs from it back to each action that names it, as the designer's agreed
screen draws it. Such a line is a back link (`back: true`): it may close a
circle (component, action, table, question, output, component), so whoever
lays the graph out in columns leaves it out of them. A stat that shows a
column of the row picked is linked from the table's card, the line saying
the column. What an action empties (`clears`) gets no card. An action that
opens a dialog is a card "action, opens a dialog"; each thing it asks is an
input card of its own ("input, a whole number, asked in the dialog"), the
line to it saying "asks", and a line runs from it to each action a button
does next, saying the button's words. An action a button runs has no line
from a press.

**The samples put back.** A flow played changes the rows of the app it is
played on. `seed.co` writes a table filled by samples (`filled-by:
samples/<file>.yaml`) afresh from its sample rows, as a page's tests write
them; the Studio's player does so before each turn of a flow that writes,
and the Studio's Run for a table with no rows yet. A table filled by
anything else holds the app's own rows, and is never written over.

## Outputs taken by another flow

A flow takes an output of another flow by naming both:

```yaml
flow:
  id: count-things
  page: counts
  takes:
    - { flow: add-thing, output: all-things }   # add-thing gives all-things, reach: app
    - { press: counts-count }
  does:
    - id: count
      trigger: { press: counts-count }
      custom: counting.counted
      as: function
      with: [all-things]
      gives: tally
  shows:
    - { element: counts-things, reads: all-things, ... }
```

**Its reach decides who may take it.** An output whose `reach` is `flow`
is its flow's alone; `page`, any flow of its page; `app`, any flow of the
app, on any page. A taken output is used as the flow's own: an action is
handed it (`with:`), a component shows it.

**What the checker holds of it** (each said with the flow and the output):
the take names the flow it is from (not itself, and one of the app); that
flow gives the output (else "an output in use is not removed (X takes
it)": removing an output another flow takes is refused this way); the
reach allows it (a flow's own reach: none; on another page: `app` alone);
neither page is written by hand; something of the giver gives it (a
question, or an action's `gives`); outputs are not taken in a circle (a
flow taking from one that takes, at any remove, from it); across pages, the
giving question asks with no input of its own page held to it, and is over
a table or combines two outputs over tables (not a question over an earlier
output: the taking page takes that output and asks over it itself), and an
action's answer comes from a Crow function or is the table a notebook keeps;
the taking page has no element and no flow's output of that name; and the
flow uses what it takes.

**What Build writes.** On one page, nothing more: the output is already a
variable of the page, which the taker reads. Across pages, the platform
hands it over in one of two ways, both in the taking page's section
`--- ---- what the flows take from flows of other pages ----`:

- an output a question gives: that question is written again on the
  taking page (`fn all_things_asked[]` over the same table, read through
  `design.rows.live`), so each page reads the same rows as they are now;
- an output a notebook gives (`gives:` on its action: the table it keeps,
  below): the taking page asks that table, as it would a question's
  (`fn weighed_asked[]` over `heavy-things`), and sees what the notebook
  kept when it last ran;
- an output a Crow function gives: the giving page keeps it, written whole
  each time the action runs, as the table `_shared_<output>` of the app's
  data folder (`shared = shared_outputs.kept[workspace.at['_shared_made'], got]`),
  and the taking page reads it from there (`derive made` / `return
  shared_outputs.taken[workspace.at['_shared_made']]`). Both ends
  `use design.shared as shared_outputs` (`shared.co`).

## Two outputs combined into one

A question may combine two outputs in place of asking a table: `combine:`
where a query says `query:`. The two are outputs of rows the flow gives or
takes (one may be taken from another page); the question gives an output of
its own, said in `gives:` as any question's is. The kit sample's
`price-things` (on the Counts page) joins the Things page's list with the
prices of the shop typed:

```yaml
  takes:
    - { flow: add-thing, output: all-things }   # from the Things page
    - { element: counts-shop, default: Market }
  asks:
    - id: prices
      query: { table: prices, rows: latest, where: [{ column: shop, is: counts-shop }], columns: [name, price] }
      runs: live
    - id: priced
      label: The things with their prices
      combine:
        of: [all-things, prices]        # the first and the second
        how: join                       # join, stack or add-up
        on: name                        # a join: the column both have
        keep: first                     # a join: both (the rows in both, the default) or first (every row of the first)
        columns:                        # columns worked out from the others, in order
          - { column: worth, formula: count * price }
        # same-name: [{ column: count, from: prices }]   # a column both have: which is kept
  gives:
    - { id: priced, shape: rows, reach: flow }
```

**How.** `join` joins the rows on `on`: the first's columns, then the
second's but the one joined on (a column both have is kept from the side
`same-name` says). With `keep: first` every row of the first is kept, and
one the second has no row for holds 0, `false` or empty words in the
second's columns. `stack` puts the second's rows after the first's: both
have the same columns, of the same kinds. `add-up` puts them one after the
other and adds them up by `by`: one row for each of its values, with every
number column (whole, number, money) added up; the rest are left out.

**A worked-out column** is named by a letter, then letters, digits or `_`,
and its formula is of a small grammar: column names and numbers, joined by
`+ - * /` and brackets (`quantity * price / budget`). It names columns of
numbers the combined rows have (or a column worked out before it), and is a
number.

**What the checker says** (each said "flow F, question ID ..."): it combines
two outputs (`of: [first, second]`), not itself, each one the flow gives or
takes and of rows; outputs are not combined in a circle; `how` is one of the
three; a join names its column (`on: COLUMN`), and both sides have it ("joins
on C, which S lacks"), of one kind; `keep` is both or first; two columns of
one name: "both A and B have the column C: say which to keep (same-name: [{
column: C, from: B }])", and what `same-name` says is a column of both, kept
from A or B; one after the other: each side has the other's columns ("B
lacks C, which A has"), of one kind; added up: by a column the first has,
which has a column of numbers to add up; a worked-out column: a name of the
grammar, not one it has already, a formula of the grammar ("which is no
formula of the designer's (why): column names and numbers, joined by + - * /
and brackets"), naming no column neither side has ("which neither A nor B
has"), none the combined rows leave out, none that is not a number ("which is
text: a column worked out adds up numbers"). A component showing it names
columns the combined rows give. Across pages, a combine is not taken (a
question over a table or a Crow function gives one, in the trial), and a row
picked of a table showing one is not in the trial yet.

**What Build writes.** A function of the two outputs and a derive of the
page over both; a derive is worked out again whenever what it reads changes,
so when either output changes (a thing added on Things, another shop typed)
the combined rows are worked out again:

```
fn priced_combined[rows_a, rows_b]
    ...
    fb._matched = true
    f = join[fa, fb, 'name', 'left']
    f = fill[f, 'price', 0.0]
    f = fill[f, '_matched', false]
    f.worth = where[f._matched, f.count .* f.price, 0.0]
    return frame.select[f, ['name', 'day', 'count', 'price', 'worth']]

derive priced
    return priced_combined[all_things, prices]
```

It uses Crow's frame operations: `join` (and `join[..., 'left']`),
`frame.stack`, `group` (then `rename` back from `col_sum`), `fill` and
`where`; a formula's `*` and `/` are written `.*` and `./`. An output taken
from another page is written again on the page as "Outputs taken by another
flow" says; a question two flows of the page take is written once.

**In the designer.** The card `mix:ID` (kind `combine`, its words "Join on
name", "Put one after the other" or "Add up by X"): each output it combines
runs into it (`took:` for a taken one, `out:` for the flow's own), and it
into its output `out:ID`. describe gives every ask a `combine` key
(`{of, how, on, by, keep, columns: [{column, formula}], same_name: [{column,
from}]}`, empty for a query; a combine's ask has table `''` and rows
`combined`), and the definition a top-level `combined`: each combine's
flow, id, label, words, the names and kinds of its columns, and its two
sides'. Try works a combine out of the app's data (a table samples fill and
that has no rows yet gets its sample rows first) with the samples' inputs.

## A question over an earlier output

A question may ask over an output in place of a table: `output:` where a
query says `table:`. The output is one the flow gives or takes (taken from
another flow of its page, or of another page where its reach is the app);
the question keeps its rows where a column is an input's value (`where`, as
a query's), keeps every row (`rows: all`, the default), counts them (`rows:
count`, one row, its column `count`) or adds up `columns` (`rows: sum`, one
row), a row for each value of `by` where it says one, then orders them
(`sort`: by the first column it says, the rows alike in that one by the
next, as a table's question does too) and cuts them (`limit`). The kit
sample's `tally-by-day` (on the Counts page) adds up the Things page's list
by day:

```yaml
  takes:
    - { flow: add-thing, output: all-things }   # from the Things page
  asks:
    - id: by-day
      query:
        output: all-things     # the rows of an output, not a table's
        rows: sum              # all (the default), count or sum
        by: day                # count or sum: a row for each day
        columns: [count]       # sum: the columns added up; all: those kept
        sort: [{ column: count, newest-first: true }]
  gives:
    - { id: by-day, shape: rows, reach: flow }
```

**What the checker says** (each "flow F, question ID ..."): "asks over X,
which the flow neither gives nor takes (takes: { flow: …, output: X })";
"asks over X, which is one value: a question asks over rows"; "asks over
itself"; "asks over outputs that ask over it in turn: outputs are not asked
over in a circle"; "rows are R; over an output, all, count or sum"; a column
the output does not list: "keeps the rows whose C is I, and X lists no C",
"asks X for the column C, which X does not list", "counts or adds up by B,
which X does not list", "adds up C, which X does not list"; "adds up C,
which is text: a sum adds up numbers"; "adds up no column"; "says by: B, and
keeps every row"; "counts the rows and names columns"; "counts by count, and
a count is given in a column of that name: the two would be one"; "names the
column C twice" (a table's question too); "orders by C, which its rows do
not have". A component showing it names columns it gives (the
column added up by and those added up; `count`; or those kept). Across
pages it is not handed over: a flow of another page takes the earlier output
and asks over it there.

**What Build writes.** One function of the page, handed the output's rows
and the inputs its `where` names, and a derive over them, worked out again
whenever the output changes (a thing added on Things is added up on Counts
as the list changes); it uses Crow's frame operations alone (a row's mask,
`group` then `rename` back from `col_sum`, `sort`, `head`, `frame.select`):

```
--- asks by_day: the rows of all-things added up by day
fn by_day_over[rows]
    f = rows
    if len[f] eq 0
        return f
    f = group[f, ['day'], ['count', 'sum']]
    f = rename[f, 'count_sum', 'count']
    f = sort[f, 'count', desc = true]
    return frame.select[f, ['day', 'count']]

derive by_day
    return by_day_over[all_things]
```

(A count groups on a column of ones, `_counted`; one added up whole groups on
a column of one value, `_all`; and where the rows have a column named as a
sum would be, `count_sum` here, each column added up is given another name
first and its own back after.) It is read as a combine of the one output
whose how is `over`, so describe gives its ask the `combine` key (`{of:
[X], how: "over", by, keep: all|count|sum, ...}`, its `where`, `sort`,
`limit` and `columns` the ask's own), a card `mix:ID` ("Count by day", "Sum
by day", "Rows of X") with the output run into it, and Try works it out of
the app's data with the samples' inputs. The designer has no form for it
yet: such a flow is shown read-only.

## Custom code: a Crow function or a notebook

An action written as custom code says how (`as:`):

```yaml
    # a Crow function: custom/counting.co, fn counted[all_things]
    - id: count
      trigger: { press: counts-count }
      custom: counting.counted
      as: function
      with: [all-things]
      gives: tally
    # a notebook: notebooks/heavy.co, run with the flow's inputs, its answer kept
    - id: weigh
      trigger: { press: counts-weigh }
      custom: heavy
      as: notebook
      with: [counts-least]
      keeps: heavy-things
```

and data.yaml says the table the notebook fills, with its key:

```yaml
  - id: heavy-things
    key: [id]
    filled-by: notebooks/heavy.co
    columns: [{ id: id, kind: whole }, { id: name, kind: text }, { id: count, kind: whole }]
```

**A Crow function** is called with what `with:` names, in that order
(`got = custom_counting.counted[all_things]`), its answer the output
`gives` names; where its file is missing, Build writes its first lines
(every function the app's flows and imports call of that file, each
returning `error['… is not written yet']`), never over a file that is
there.

**A notebook** is Myna's: cells begun by `--- %%` lines. Its first cell is
what the flow hands in: a line `name = value` for each input named in
`with:` (the input's id, `-` written `_`); when the flow runs it, Myna's
engine (`myna/engine.co`, `kept_run`) puts the flow's own values in those
lines, runs the cells in order in the app's data folder, and keeps the
last cell's `answer` (a frame) as the table `keeps` names, written whole
by its key. The handler Build writes is one call:

```
got = engine.kept_run[workspace.home[], workspace.notebook_file['heavy'], ['counts_least'], ['`counts_least`'], ['whole'], 'heavy-things', ['id'], 120, workspace.base_path[]]
```

then the questions over that table asked again (its `_rounds` raised), so
a plain question shows the answer. Where the notebook is missing, Build
writes it: the first cell with each input at its first value, an empty
cell for the code, and a last cell whose answer is `error['heavy is not
written yet']`. A page's tests put the notebook into their own workspace.

**What the checker holds of custom code.** As well as what it holds of any
action: `as` is `function` or `notebook`; a function is named
`file.function`, and the file there has a function of that name ("flow F,
action A runs p.f, and custom/p.co has no function f"), taking as many
parameters as the flow hands it ("hands f 1 (all-things), and it takes 2
(a, b)"); `with` names what the flow takes. A notebook is named by its file
alone, is handed inputs alone, keeps its answer (`keeps:` a table data.yaml
declares, with a key, `filled-by` the notebook), and its first cell gives
each name it is handed ("hands the notebook heavy counts_least, which its
first cell does not give").

**A notebook's output.** A notebook may give what it keeps (`gives: weighed`
on its action, `{ id: weighed, shape: rows, reach: app, columns: [name,
count] }` under the flow's gives): the table, each key's latest row, of the
columns the output lists (every one where it lists none). It is read as a
question of the flow over that table (asked again once the notebook ran), so
its page shows it as a question's rows and a flow of another page takes it
by asking the table again (Outputs taken by another flow). The checker says
"gives X, which the flow does not list under gives", "gives X, the table it
keeps: an output of rows (shape: rows)", "gives X, whose column C the table
T it keeps does not have", and "gives X, and the flow asks a question of
that name: one gives it". The kit sample's `weigh-things` gives `weighed`,
which the Things page's `heavy-on-things` shows. The designer has no form
for it yet: such a flow is shown read-only.
Describe says each piece of custom code's state (below): `missing`, `no
function`, `not written yet` (it only returns an error) or `written`.

**A question asked by custom code.** Where a page's rows come from a
reading no query says (a data folder, a formula), a question names a Crow
function in place of a table, with the columns of its answer and the key
its rows are picked by:

```yaml
  asks:
    - { id: kinds, custom: lists.kinds, with: [], columns: [option] }
    - id: rows
      custom: lists.rows
      with: [q-kind, q-on, q-list]
      columns: [name, count]
      key: [name]
      again: [{ press: q-again }]
```

Build writes it as a derive, asked again as any question is:

```
derive rows
    again_q_again = q_again_presses
    return custom_lists.rows[q_kind, q_on, q_list_picked]
```

It is handed what `with:` names: an input's value, the key of the row
picked in a table the flow takes as a row (`<table>_picked`, '' for none),
an output, or another question. The checker holds it as an action's code
(the file's function, its parameters) and as well: "custom code is named
as file.function", "is handed W, which the flow does not take", "is handed
itself", "custom code says the columns of its answer (columns: [...], or columns: its-own)",
"its key K is none of its columns", a key of one column. Describe draws a
card "question, custom code lists.rows", what it is handed run into it.
Where two questions are asked again by one press, one handler raises both.

**A select's choices.** A select shows a column of an output as its
choices (`{ element: q-kind, reads: kinds, column: option }`); Build writes
a view of its own for it, `_q_kind[]`, its choices `q_kind_choices[asked]`,
the column's values as text. A select whose
component takes choices and that no flow shows "has no choices"; a column
the question does not ask for is refused as for a stat. Tabs and a radio
take their choices the same way, and a
pagination its pages (`{pages}` in its manifest); a radio with
`trigger: { change: q-kind }` acts on the choice as it is made.

**A toolbar.** A toolbar holds the buttons of the page whose `group:` is
the toolbar's id (`{ id: p-tools, type: toolbar, group: p-shows }`, then
`{ id: p-copy, type: button, group: p-tools }`); it stands in its own
group, and Build writes each button in it, in the page's order, as a
press of a group is written. The checker: "X is in the toolbar T, and is
a K: a toolbar holds buttons", "the toolbar T holds no button". The
design's checkers (Myna's `design.co`, the Studio's `spec.js` and
`conform.py`) take such a button as one of the toolbar's group.
**A chart of an output.** A chart (the kit's `chart`, `manifests/chart.yaml`)
shows an output of rows as its configuration sets it up:

```yaml
shows:
  - element: q-trend
    reads: rows
    chart: { kind: bars, time: day, values: [pnl], series: book }
```

`kind` is `bars`, `line` or `candles` (below); `time` the
column across; `values` the columns of numbers, a chart each; `series`, where
said, a chart for each distinct cell of that column. Build writes the view
`_q_trend[]`: the output's columns read as text and numbers
(`charts.texts_of`, `charts.numbers_of`), a chart a value
(`charts.of_rows`, or `charts.of_series`), in the tone its look picks
(`look: { tone: blue }`; `sign` where it picks none), drawn by
`charts.chart_box` under the element's label, with the output's refusal or
its empty words in its place where it has no rows. On Web and Phone Kite's
own program draws it, in VR and AR the drawn page with Kite's wall; the
app ships no chart program. The checker: "says no configuration", "is of
the kind K: one of bars, line, lines, points, candles", "names no column
for its time", "names no column for its values", "names the column C,
which O does not give (…)", "reads O, which is not rows".

**Several lines, and one value against another.** `kind: lines` draws
several lines on one chart, a line for each distinct cell of the column
`lines` names, its numbers across read from `time`
(`chart: { kind: lines, time: step, values: [loss], lines: run }`; with
`series`, a chart each distinct cell of it, `charts.of_lines_apart`).
`kind: points` is a scatter of one value against another: `time` the
numbers across, `values` the numbers up, `label` the column a point's
words come from, and `note`, where said, a column whose first cell is
said under the chart (`charts.note_of`). Build writes `charts.of_lines`
or `charts.of_points` over `charts.numbers_of` of the column across. The
checker: "is of lines, and names no column for its lines", "names its
lines by C, and only a chart of lines draws several", "is of points,
which is one chart: no series", "says its points by C, and only a chart
of points has points to say", and each column is held to what the output
gives.

**A chart of candles.** A chart of `kind: candles` is of one symbol's day,
read from an output of one row; its candles come from the app's own route
that answers a symbol's bars of a day (`GET ROUTE?day=…&symbol=…`, written
by `charts.bars_json`), asked once by Kite's program, so a playing chart
costs a render a few numbers:

```yaml
  - element: q-chart
    reads: focus                      # one row: day, symbol, lo, hi, secs, playing
    chart:
      kind: candles
      bars: /app/bars
      day: day
      symbol: symbol
      from: lo
      to: hi
      head: secs
      playing: playing
      every: 30
      recent: 600
      in-view: 60
      look: scanner
      marks: over
```

`day`, `symbol`, `from`, `to` (the window, seconds of the day) and `head`
(shown up to) name the row's columns, `playing` (a yes-no: on from the
head with the clock) one too where said; `every` is the candle's seconds (1
where none is said), `recent` the seconds before the head shown (0, the
whole window), `in-view` the candles across at first (0, Kite's own), and
`look` `scanner` (the VWAP lines, the volume, the percentage ladder) or
`plain` (the default). `marks` names an output whose rows are drawn over
it, each `what` it is: a `mark` (a fill: `secs`, `price`, `words`, `side`),
a `level` (a price across: `price`, `words`, `tint`) or a `band` (a stretch
shaded: `secs` to `until`, in its `tone`, `won`, `lost` or `open`); the
output gives all eight columns. Build writes `charts.candle_chart` over the
row's cells (`charts.whole_in` for the numbers) with `charts.drawn_over`
of the marks' columns, in `charts.fed_grid` with the route. The checker:
"is of candles, which read one row (a day and a symbol)", "says no route
that answers its bars", "names its bars at R, which is no route of the app
(one starts /)", "names no column for its day" (its symbol, from, to,
head), "names the column C, which the output does not give", "is of
candles of N seconds: a whole number, 1 at the least", "has the look L:
scanner or plain", "draws M over its candles, which nothing gives", "which
does not give C".

**Tiles of an output.** The kit's `tiles` (`manifests/tiles.yaml`) is a
grid of cards, a card a row of an output, each drawn by its kind: `bars`
(a bar a label, its share of the largest, its amount; one below zero in
the colour of a loss), `number` (one figure, large, with the words under
it) or `table` (the tile's rows, its columns of short words on one line).
Its configuration names the output's columns and the outputs a tile's
parts come from:

```yaml
shows:
  - element: board-tiles
    reads: tiles                   # a row a tile, its key the tile's
    empty: No tiles yet
    tiles:
      title: title
      draw: draw
      caption: caption
      problem: problem
      figure: figure
      said: said
      bars: tile-bars
      cells: tile-cells
      drawn: { bars: board-bars, number: board-number, table: board-table }
```

`title` and `draw` (the kind: `kind` is every value's own name in Crow)
are needed; `caption` is the line under a card, `problem` why it has no
answer (shown in its place), `figure` and `said` a number tile's figure and
the words under it. `bars` names an output of a row a bar (`tile`, `label`,
`amount`) and `cells` one of a row a cell (`tile`, `at` its row's place,
`name` its column, `cell` its words), each row with the key of its tile;
a table tile's columns come in the order its cells first name them.
`drawn` names the page's elements whose ids the first tile of each kind
carries (Myna's `dashboard-tile-bars`): Build draws them inside the tiles,
not where they stand. Build writes the view `_board_tiles[]` and a card's
`_board_tiles_card[...]` with the kit's views (`views.tile_grid`,
`views.tile`, `views.tile_bars`, `views.tile_figure`, `views.tile_rows`,
`views.tile_table`); where a flow takes the tile picked (`{ row:
board-tiles }`), a press on a card's heading picks it, as a press on a
table's row does (`board_tiles_picked`, its key; the card marked and its
heading saying "picked"), so a tile's Earlier, Later and Remove are a tile
picked, then the page's buttons. A grid is three cards across on a desk
and one under another on a phone; in a headset the drawn page draws the
grid's cards as Lory's own (a card a panel, its heading an entry pressed,
a bar a bar). The checker: "the tiles T say no configuration", "name no
column for a tile's title" (its kind), "name the column C, which O does
not give (…)", "read O, whose rows have no key", "draw their bars from O,
which nothing gives", "which does not give C", "give the first K tile the
id E, which the page P does not have", "give the first K tile their own
id".

**Several lines of text.** A text field whose look is `typed: lines` is a
box of several lines (Crow's `field[..., lines = 8]`): what a program is
handed, a `name=value` line each.

**An answer that fills inputs.** A custom action whose output is one row
puts its columns into the page's inputs (`fills: [{ input: q-kind, column:
kind }]`): text as it is, a yes-no from `'true'`, a whole number from its
text (kept as it was where the text is no whole number, by
`design.rows.whole_or`), nothing filled where the answer has no row. The
checker: "fills I, which is no input of the page", "which the flow does
not take", "fills I from C, which O does not list", the output one row.
A table the flow takes as a row may be filled too (`fills: [{ input:
q-list, column: name }]`): the row picked is then the one whose key is the
column's (`q_list_picked`), as a press on it would pick it: "fills the row
picked in T, which the flow does not take as a row".

**An action handed its own answers.** A custom action may be handed a
question of its own flow (`with: [clock]`) or the output it gives itself
(`with: [replay]`, `gives: replay`): it is handed the answer as it is now,
the last its action gave, so a state of one row (a replay) is stepped by
the actions that give it. A question by custom code handed an output that
the flow takes from another counts as a use of it. A question by custom
code, and a table, may also read an output a custom action of its own flow
gives (`with: [answered]`, `{ element: q-answer, reads: answered }`): an
answer that must be asked in a handler (one that writes, as a query
does) is given by the action, and the questions and tables read it as it
is now, empty before the action runs.

**An action handed the row picked.** A custom action may be handed a table
the flow takes as a row (`with: [q-list]` hands `q_list_picked`, '' for
none). Where it says the row it acts on (`row: q-list`), its button is
shut until a row is picked, and its handler says so and does nothing where
none is: "Configure: pick a row of Things first". This is how a table's
row of buttons (Configure, Stop, Delete in each row) is written: a row
picked, then the page's button. The checker: "names its row by q-list,
which the flow does not take as a row ({ row: q-list })".

**Words once done.** An action may say what the page tells once it is
done (`done: Saved`, 20 words at most): a notice of the page shown
`{ element: set-saved, tells: done }` says them, in its tone, until the next
action of the page starts (each handler empties them first), and nothing
while none are said. A refusal is the page's notice as before ("Save: only
an admin saves the settings"). The checker: "says "Saved" once done, and no
notice of the page tells it ({ element: NOTICE, tells: done })", "a go does
nothing on the page to tell", "tells what was done, and is a text: a notice
tells it", "no action of the page says words once done".
The words are the reader's they were said to: the page keeps whose they
are (`done_for`, the reader's id as `done_reader` reads it, or the row an
action signs in as), and a notice shows them only while that reader is the
page's, so a sign-out and another sign-in in one tab shows nothing done.

**A password.** A text field whose look is `typed: hidden` (the kit's
`text-field`) is a password: drawn as Crow's `type = 'password'` field (Lory's
field draws it as dots in a headset), starting empty, handed to custom code
alone, which hashes it, and emptied as soon as it has been handed, the action
done or refused. Nothing else may hold it: "takes P, a password, with a
default: a password starts empty", "hands P, a password, to another page: it
would be kept in the address", "to the frame", "gives C from P, a password",
"fills P, a password: nothing puts a password back", "shows O in P, a
password", "starts on a change of P, a password: it is sent by a press". A
fault never says a password's value; a page's tests enter made-up ones.

**Signed in as the answer.** A custom action may sign the reader in as
the one row its code answers (`signs-in: true`, a Crow function whose
output is one row of `id`, `name` and `role`, as Crow's `sign_in` takes
them): Myna's Users signs the one reader of a workspace with no users in
as its first user, an admin. Where the answer has no row nobody is signed
in. The checker: "signs the reader in, and only custom code's answer names
whom (signs-in: true on a Crow function)", "signs the reader in as the row
it answers, and gives no output of one row", "and O lists no C".

**Tabs.** The kit's `tabs` is an input whose value is the tab shown: its
tabs are a column of an output, as a select's choices are (`{ element:
m-tab, reads: tabs, column: option }`), its first tab its `default` in
`takes` (Build writes `m_tab_choices[asked]`, as for a select), and a
part is shown while it holds one (`while: { holds: m-tab,
is: Versions }`, any input and value alike). The checker: "holds a value,
which the flow does not take as an input", "and says none". Where a part is shown
on one tab only while something else holds too (a form on Overview while
it is open), its question is handed the tabs' value and answers no rows
on the other tabs: a show says one `while`.

**The reader, as the frame keeps them.** Custom code may be handed `reader`
(`with: [reader]`): whose own preferences the frame keeps
(`workbench.shell_who`: the signed-in reader, `*` where nobody signs in),
so it reads what the frame reads for them (Settings' themes, the one kept
first).

**A row let go.** `set` on a table the flow takes as a row, with `value:
''`, lets the row picked go (`q_list_picked = ''`); its button is shut
while none is picked. Any other value is refused: "sets the row picked in
q-list, which is let go alone (value: '')".

**A table under its own label.** A table whose label is not its group's
heading is drawn under its label (the kit's `views.titled`), so its words
show.

**A question asked afresh, an answer of its own columns.** A question by
custom code whose reading changes outside the page (a run, a process of
its own) says `fresh: true`: its derive reads `asked_at = now[]`, so it is
asked again at each refresh. One whose columns are the reading's own (a
table picked, each with columns of its own) says `columns: its-own`: its
rows are shown as they come, every column, and it has no key ("an answer of
its own columns has no key (its rows are shown, not picked)").

**The reader's role.** Custom code may be handed `reader-role` (`with:
[reader-role]`), which the page reads from Myna's access (`use myna.access`,
`access.reader_role`: `admin`, `member` or '' in a workspace). The code
refuses what the role may not do, on the server, whatever the page sends:

```yaml
    - id: stop
      trigger: { press: job-scheduler-stop }
      custom: jobs.stop
      as: function
      with: [reader-role]
      again: [scheduler-state]
```

## Parts shown while something holds, words, links

**Words.** A `text` element (the kit's text.yaml) is a line of words: its
label as it is where no flow shows it, or the column of a one-row output
(or of the row picked) where one does (`{ element: cat-whose, reads:
catalog-whose, column: line }`), its label then the words drawn while the
answer has no row. Its look `lays` is `words` (a muted line, the default),
`labelled` (the label over the words, in the code face) or `block` (the
words kept as written, line by line, in a box that scrolls: what a run
printed), and either may wrap where a line is longer than its room:
`wrapped` (the words breaking anywhere: a command run, a path) or
`wrapped-block` (a block whose long lines wrap at its edge rather than
scroll sideways: what a run printed, read in a narrow card). A text that reads an output of many rows is refused: "the text T
reads O, which is not one row".

**Shown while.** A show says when its element is drawn at all:

```yaml
    - { element: cat-pick-hint, while: { no-rows: chosen } }
    - { element: cat-rows, reads: chosen-rows, while: { rows: chosen } }
    - { element: job-run-close, while: { picked: job-runs } }
```

`picked` and `unpicked` name a table the flow takes as a row; `rows` and
`no-rows` an output of rows the flow asks or gives (one that could not be
asked has neither rows nor none: "Not asked", below). Build writes a derive
`<element>_showing` and a
view that draws nothing while it is false; a group whose every element is
shown while something holds is drawn only while one is. A show that says
only `while:` reads nothing (a button, words); a step that says it changes
or stays is refused, since nothing it reads changes. The checker: "is shown
while "X": while: { picked: TABLE }, { unpicked: TABLE }, { rows: OUTPUT }
or { no-rows: OUTPUT }", "a row of T is picked, which the flow does not
take as a row", "O has rows, which nothing gives", "which is one value,
not rows".
A part hidden so is written `stack[hidden = true, class = 'kit-gone']`
(`hidden_part[]`), which the kit's sheet takes out of the layout
(`.kit-gone[hidden]`): an empty `stack[]` had kept its gap (96 px under
Runs' tabs).

**A group shown while.** A page's group may say when it is drawn at all,
as a show does, with any of the show's conditions, of what the page's
flows take, ask or give:

```yaml
  groups:
    - id: sim-session-setup
      label: Session setup
    - id: sim-play-bar
      label: Play bar
      while: { rows: replay }
```

Build writes a derive `<group>_showing` and the group's view draws nothing
while it is false (and, where its elements are shown while something holds
too, only while one of them is as well), and a test of the page: as it
opens the card is drawn just where the derive says, and not drawn where
the output is one an action gives (`rows`), or a table no row of which is
picked yet (`picked`). describe gives it on the group (`"while": {"how",
"of", "is"}`). A layer (a dialog or a drawer) says none: it is open while
its parts are shown. The checker: "the group G of the page P is shown
while "X": ...", "a row of T is picked, which no flow of the page takes as
a row", "I holds a value, which no flow of the page takes as an input",
"O has rows, which nothing gives", "which is one value, not rows", "and is
a dialog, open while its parts are shown".

**Not asked.** A question may fail: a table that cannot be read, a door
that does not answer, custom code that answers `error[...]`. Whatever a
page draws from its output says so where it stands, by the output's name,
and the reason is under the pointer: "days could not be asked". That is
every element that reads one: a table, a chart, a list, a trace's spans,
tiles and code cells, a figure or a line of words (of the output, or of
the row picked in a table whose question failed), an input whose choices it
gives, a slider whose ends it gives, and a dialog or a drawer handed the
row. A button whose words it gives says its label. The rest of the page is
drawn as it is, and an element keeps its id.

What is shown `while:` such an output has rows, or has none, is told
neither: the first element of a group that names it says it could not be
asked, in its place, and the group's others that name it are not drawn (a
page that said "No runs yet" would say what is not so, and one that drew
none of them would not say why). A group that names it itself is drawn as
its card with those words alone. A layer is not opened to say it: they
stand on the page, where the layer does, until something else opens it.
Tiles whose bars or cells could not be asked say so, tile by tile, the
others drawn; a candle chart whose marks could not be draws its bars, and
says it beside its title. An output an action gives is no question of the
page: until the action has run it has no rows.

**A group's columns read from an output.** A group laid as a grid may take
how many columns it has from what a flow gives, a number in the first row
of an output (Simulation's Expand card: the charts in one column, or back
in two):

```yaml
    - id: sim-charts
      look: { lays: grid, columns: 2 }
      across: { reads: expand-words, column: across }
```

Build writes a derive `<group>_across` (the output's first row's column as
a whole number; the look's columns where the output is not given, holds no
row or no number) and lays the grid in that many columns: a grid of each
count from 1 to 4 beside the look's, the view choosing by the derive (Crow
takes a grid's `columns` only as written, never a name). describe
gives it on the group (`"across": {"reads", "column"}`). The checker: "the
group G of the page P takes its columns from O, which no flow of the page
gives", "the column C of O, which gives no such column", "and is not laid
as a grid".

**Two tables of one pick.** `{ row: cat-shared, one-of: cat-tables }`
takes a row of either table as one pick: a row pressed in one lets the
other's go, a set of either to '' lets both go, and a button shut while
none is picked is shut while neither is. The checker: "takes the row picked
in T as one with U's, which the flow does not take as a row".

**A row pressed that lets another table's pick go.** `{ row: exp-list,
lets-go: [exp-runs] }` (on a take of a row or of rows): a row pressed in
the first table lets the second's pick go, one way only, so the runs
picked are let go when another experiment is picked in the list. Build
writes it into the first table's handler (`exp_list_chose` sets
`exp_runs_picked` to ''); describe gives it on the take (`lets_go`). The
checker: "says lets-go: on its take of T, which is no row picked", "a row
pressed in T lets T's own pick go", "lets U's pick go, which the flow
does not take as a row".

**A link that hands values.** A `go` hands the page it goes to an input's
value (`{ input: X, is: MY-INPUT }`), a value as written (`{ input:
naming, value: 'true' }`), the key of a row picked (`is:` a table taken as
a row), or a column of a one-row output (`{ input: tbl, reads: chosen,
column: table }`, written as a derive `<element>_hands_<input>`, '' while
the output has no row). Each is a key of the address
(`/query?tbl=...&from=w`). A table of the page it goes to
(`{ input: exp-list, ... }`) is handed the row to pick there, its key
the pick's own fact (`/experiments?exp_list_picked=...`), as that page's
`url` reads it. A `go` may go to a page written by hand
(app.yaml's `by-hand: true`): its keys are then the address's own, as its
code reads them, each a name ("a key of its address is a name"), and what
it reads is an output the flow gives ("hands I the C of O, which the flow
does not give"). A go is drawn as a link styled as a button (`button
kit-go`). An element of no group (a press beside the page's title) is
drawn in the frame's top bar (`view _top[]`).
It is shown while something holds as one in a group is (`while:`, a
New project only on the workspace's own server).

**A link to another server.** A `go` may go to the page on another server
whose address is a column of a one-row output the flow gives (`at: {
reads: front, column: address }`): Myna's Projects page links an app's
server to the workspace's own (`go: projects`, the address where that
server answers). The link is the address, then the page's route
(`href = '\`proj_ws_own_server_at\`/projects'`, a derive
`<element>_at`, '' while the output has no row), and it hands no values.
The checker: "goes to the server at the C of O, which the flow does not
give", "which is not one row", "which O does not list", "and hands it
values: a page on another server is reached by its address alone", and
"says another server (at:), and only a go goes to one". Describe gives
the action its `at` (`{"reads", "column"}`), only where it says one.

## Lists, a button's words, a slider's ends, the frame's links

**A list of an output's entries.** A `list` (the kit's list.yaml) shows a
column of an output of rows, an entry a row, and its empty words where it
has none:

```yaml
  shows:
    - { element: sim-pinned, reads: pins, column: symbol, empty: None pinned }
```

Build writes `<list>_entries[f]` (the column's words) and a view
`_<list>[]` that reads the output itself (its refusal said where its
entries would be) and draws the kit's `views.entries`. The checker: "the
list L takes its entries from O, and names no column of it", "from the
column C, which the question Q does not ask for" (or "which O does not
list"), "which is not rows".

**An entry pressed.** A flow that takes a press of a list (`{ press:
sim-pinned }`) runs its action on a press of an entry, and the action is
handed the entry's words (`with: [sim-pinned]`); a step `press: LIST`
presses its first entry. Build writes each entry as the kit's `entry` line
(a button of class `kit-entry`, its id the list's and its place, 1 the
first), in the kit's `page-pressed` list (`views.pressed_entries`), and
the action's handler takes the words (`fn sim_pinned_pressed[one]`,
keeping them as `sim_pinned_entry`, which the action hands on). An entry
whose action names a row (`row:`) is shut until a row is picked, as a
button is. In a headset an entry is Lory's list entry, pressed as one. The
checker: "takes a press of the list L, whose entries no flow shows".

**A button's words.** A show of a button reads a column of an output of
one row (`{ element: sim-chart-expand, reads: expand-words, column: words
}`): Build writes a derive `<button>_words` (its label where the output
has no row or could not be asked), which the button says. The checker:
"takes its words from O, which is not one row".

**A slider's ends.** `ends:` on a show gives a slider its two ends from
two columns of an output of one row:

```yaml
    - { element: sim-scrub, ends: { reads: replay, from: lo, to: hi } }
```

Build writes `<slider>_from` and `<slider>_to` (whole numbers, the kit's
0 and 100 where the output has no row) after the slider's value, as the
kit's `ends` line writes them (`min = {from}, max = {to}, step = 1`). A
step that says the slider changes holds it to the output of its ends. The
checker: "S is a T, and only a slider has ends", "takes its ends from an
output, and says not all of it", "from O, which nothing gives", "which is
not one row", "from the column C, which O does not list".

**The frame's links.** A flow of a page Build writes may press the frame's
link to another page (`press: nav-reports`), as one of a page by hand may:
its steps up to the link are held with its page (and run in the page's
test), those after it as the steps of a page by hand are, on the page the
link went to ("a step names X, which neither the page P nor the frame
has").

**What a page's tests read.** A page's own file may name custom code of
no inputs that writes the data its tests read (`seeds:
simulation.test_day`: a day of an app's own store, which the design's
sample rows do not hold); Build's tests call it before their steps, after
the sample rows. A flow's test runs, before its own steps, the steps of
each flow of its page it starts after (`after:`, the first of them
first), as play.py plays it: its steps begin where that one leaves the
page.

**A name of the page's address.** A route may name a value in its path
(`route: /runs/:run` in app.yaml): the thing the page shows. A flow takes
it as `{ address: run }`, a value no control holds; Build writes it as a
fact of the page (`run = ''`, under "what the page's address names"),
which Crow reads from the path as the page opens (`page['/runs/:run',
runs.render]` in the `main.co` that serves it), and custom code is handed
it (`with: [run]`). A `go` to such a page hands it in the path (`{ input:
run, reads: run-info, column: parent }` is written `/runs/<the parent>`),
and a go to a page Build writes hands every name its route holds. Two
actions may give one output (an Add and an Edit both give `editing`): it
is one variable of the page. The checker: "takes the address's X, which
the route R of the page P does not name (:X)", "and the page P has an
element of that name", "goes to P, whose route R names X, and hands it
none". The name is a Crow name of the path (no `-`), and no other module
the server loads may have a fact of that name (Crow reads a path's
`:name` as a fact by its last name).

## Several rows picked, heads that sort, layers and spans

**Several rows picked.** A flow takes `{ rows: TABLE-ELEMENT }`, a table
whose rows a reader picks several of: a press on a row puts it with the
others picked, a press on one picked lets it go, and each is marked. They
are kept as one text, their keys joined by commas, in `<element>_picked`
('' for none), so a `go` hands them as one value (`{ input: runs, is:
exp-runs }` is `/compare?runs=r1,r2`), custom code is handed them (`with:
[exp-runs]`), an action that names them (`row: exp-runs`) is shut until one
is picked, `set` with `value: ''` lets them all go, and a custom action may
let them go once done (`clears: [exp-runs]`). A stat or a text cannot show
a column of several rows: a question by custom code handed them says what
they come to. A table picks one row or several, never both. The checker:
"takes the rows picked in T, which a flow of the page takes as one row
picked: a table picks one row or several", "reads the rows picked in T,
which picks several: a question by custom code handed them says what they
come to".

**Heads that sort.** A table's show may say `sort: true`: a press on a
column's head sorts its rows by it, and a second press the other way
(Crow's `table[..., sort = true]`, sorted in the browser; the drawn page
keeps the order the page gives). The checker: "says sort: X: true or
false", "sorts by its heads, and is a T: only a table's heads sort it".

**Columns the data has.** A question by custom code that says its columns
may say `more: true`: its answer then has columns of its own after those
(a metric or a param a column, as many as the runs have), shown after the
ones it says, each under its own name. The checker: "says more: X: true
or false", "says more: true, and only custom code's answer has columns of
its own after those it says", "and its columns are its own already
(columns: its-own)".

**Layers: a dialog and a drawer.** A group of a page may say `layer:
dialog` or `layer: drawer` (pages/*.yaml): it is drawn over the page, a
dialog in the middle (Crow's `modal`) or a drawer at the right (Crow's
`drawer[..., side = 'right']`), not in the page's body, and open while
any of its parts is shown (`derive <group>_open`, `view _<group>_layer[]`).
A group may be drawn in a layer (`in: GROUP`): Feedback in the Trace's
drawer, its card after the layer's own. So each of a layer's elements is
shown while something holds (the output an action gives, a row picked),
and an action that empties it (`clears:`) or lets the row go (`set ...
value: ''`) shuts it. The checker: "is drawn as L: a layer is a dialog or
a drawer", "is drawn in X and as a layer of its own: one or the other",
"is a L, and something of it is always shown: it would never shut (each
of its elements shown while something holds)".

**A group inside a group.** A group may name any other group of its page
in `in:`, a card of the page as well as a layer: it is then drawn inside
that group's card, as a card of its own with its heading, after the
card's own elements, in the page's order (pages/*.yaml):

```yaml
groups:
  - { id: parts-shows, label: What a page shows }
  - { id: parts-words, label: Words it shows, in: parts-shows }
```

Build writes the inner card as the kit's `views.inner_card` (quieter than
the card it stands in: a lighter edge, less room, a smaller heading; Lory's
card in the card in a headset, VR and AR the same) and puts `_<group>[]`
in its parent's view, not the page's body. A parent laid as a grid
(`look: { lays: grid }`) lays the cards in it as cells with its elements.
A group shown `while:` is hidden alone; a parent hidden hides the cards in
it, and a parent is drawn while any of its elements or of the cards in it
is (each card's own `while:` counted). Groups stand three deep at most, a
card of the page's body counted. The checker: "is drawn in itself: a
group is drawn in another group of the page", "is drawn in X, which the
page P does not have", "is drawn in X, which is drawn in it: a group is
never drawn inside itself (A in X in A)", "is drawn in X, 4 groups deep
(D in C in B in A): a group stands 3 deep at most, its own card counted".
In the Studio a group's `+` adds a component or a group inside it, its
Details say which group it is inside (none, or one that makes no circle),
and a group is removed only once nothing stands in it.

**Spans.** The kit's `spans` (manifests/spans.yaml) draws a trace's spans
as a waterfall: a line a span, moved in by its depth, its bar placed on
its track where the span began and as wide as it took, a percent of the
trace's time (`views.span_left`, `views.span_wide`). Its question gives
`id, name, span_type, began, ended, depth, took` (`span_type`, since a
frame's `kind` is the kind of value it is; `began` and `ended` numbers of
one clock, `took` words) and is keyed by `id`; a flow may take a span as a row picked (`{ row:
exp-spans }`), the line pressed then marked. In a headset the drawn page
draws each line as Lory's entry over a painted track (VR and AR the
same). The checker: "the spans S read O, which no question gives", "which
is not rows", "which does not give C (a span's id, name, ...)", "a span of
S is picked by its id, and O is not keyed by it (key: [id])", "takes
several spans picked in S: a span is picked alone".

## The address's own values, a code editor, code cells, a listing

**A value the address holds.** A flow may take a name of its page's
address that its route's path does not name: `{ address: tabbed, holds:
list }` or `{ address: current, holds: text }`. It is a key of the
address's query (`/?current=notebooks/a.co&tabbed=a|b`), kept as a fact
of the page (`tabbed = ''`) that the page's `url = [...]` in `main.co`
names, so a reload opens the same. The page's own actions fill it as an
input (`fills: [{ input: current, column: current }]`), `set` it
(`set: naming, value: 'true'`), and show parts while it holds a value
(`while: { holds: naming }`); a `go` from another page hands it. A list
is kept as its values joined by bars, and custom code is handed it as
the list (`split[tabbed, '|']`); a fill of it is the one cell custom
code gives, joined by bars. The checker: "takes the address's X, which
holds H: a name of the address holds text or a list".

**A code editor.** An element of type `code-editor` (the kit's
`code-editor.yaml`) is Lory's editor program (`widget['editor', ...]`,
`drawn/edit.co` mounted by Myna's `widgets/editor.js`): an input that
holds text, as a text field, and its keys press buttons of the page:
`look: { mode: cell, save: code-cell-save, run: code-cell-run, whole:
code-run-all }`, Ctrl+S, Ctrl+Enter and Ctrl+Shift+Enter. Build writes
four handlers, each handed the text: `<input>_change` keeps it,
`<input>_save`, `_run` and `_whole` keep it and press the button the key
names (its handler, `<button>_pressed[]`, so a press refused on the
server is refused alike). In VR and AR the drawn page draws the editor as
its widget's own file says (Lory's text field, with Save, Run and Run
all). The checker: "X: its key K presses B, which is no button of the
page P".

**Code cells.** An element of type `code-cells` (the kit's
`code-cells.yaml`) shows a question's rows as a notebook's cells, a card a
row, one under another: its heading (`number`, `status`, `took`), its
`source` as a numbered listing, Crow coloured, and its `output`. The
question is keyed (a cell is known by its key) and gives those columns
and `editing`, which says true on the row being edited. A reader picks a
cell by pressing its heading (`{ row: code-cells }`), the cell picked
marked, and the page's buttons act on it: pick a row, then act. The show
may say `cells: { editor: ELEMENT, drawn: { status, editing, source,
output } }`: the row being edited draws the page's code editor in its
card in place of its source, and the first card read carries the ids of
the page's elements for its heading, its source and its output (the
edited card the id of its editing words); those elements are drawn in
the cards, not where they stand. The checker: "the cells C read O, which
is not rows", "whose rows have no key", "which does not give K (number,
status, took, source, output, editing)", "draw the editor E, which the
page P does not have", "a T, not a code-editor", "give a card the id D,
which the page P does not have", "give a card their own id".

**A listing.** A text's look `lays: listing` draws its column's words as
an editor does, to read: each line numbered, and Crow coloured where the
question gives a column `crow` that says true (`views.listing`, doc's
highlighter).

## Formats, tones and tips

**A column's format.** A table's column, or a stat's, says how its value is
written (`format:` `money`, `count`, `whole`, `percent`, `date`, `time` or
`datetime`):

```yaml
  shows:
    - { element: bud-list, reads: accounts, columns: [{ column: daily_limit, format: money }] }
    - { element: bud-used, reads: totals, column: used_pct, format: percent }
```

Build writes a table's as Crow's `formats = map['Daily limit' = 'money']`
(`count` is Crow's `whole`), and a stat's value through the kit's
`cells.formatted[value, how]`; the drawn page shows the table's and the
stat's words as the web writes them. The checker: "shows C as F, which is
no format (the formats: ...)", "is shown as F, and names no column (a
stat's format is its column's: { element, reads, column, format })".

**A stat's tone.** A stat may be toned by its value (`tone: by-sign`: up
above nothing, down under it), by a column of its row that names the tone
(`tone: { column: state_tone }`), or above a number (`tone: { above: 0, is:
down }`: Jobs' Failed is down while any failed). Build writes the kit's
`views.toned_stat[id, label, value, tone]` with `cells.sign_tone`,
`cells.tone_named` or `cells.above_tone`; the drawn page draws the tone.
The checker: "is a table, and a tone is a stat's", "is toned, and names no
column its value is", "is toned as T, which is no tone: by-sign, { column:
COLUMN } or { above: NUMBER, is: TONE }", "is toned above X, which is no
number", "is toned T above X, which is no tone (up, down, accent, muted)".

**A table column's tone.** A column of a table may be toned by its sign
(`{ column: pnl, tone: by-sign }` among a show's `columns`): Build writes
Crow's `delta = ['P&L']`, its cells up above nothing and down under it;
the drawn page tones them as the web does.

**A working page's looks.** A page a person works at all day (finchdash's
Simulation) says how its parts sit, each a look its kit manifest declares
and Build writes itself (`built: true` on the look):

```yaml
  groups:
    - { id: sim-charts, label: Charts, look: { lays: grid, columns: 2 } }
    - { id: sim-play-bar, label: Play bar, look: { buttons: end } }
  elements:
    - { id: sim-buy, type: button, label: BUY, group: sim-order-ticket, look: { weight: primary, width: half } }
    - { id: sim-sell-all, type: button, label: SELL ALL, group: sim-order-ticket, look: { weight: danger, width: half } }
    - { id: sim-pin-row, type: button, label: Pin, group: sim-scanner-group, look: { stands: in-rows } }
    - { id: sim-patterns, type: list, label: Patterns, group: sim-scanner-group, look: { lays: row } }
    - { id: sim-scanner, type: table, label: VWAP Scanner, group: sim-scanner-group, look: { rows: 8 } }
    - { id: sim-clock, type: text, label: Session clock, group: sim-play-bar, look: { lays: labelled, tone: accent } }
```

- A group `lays: grid` (`columns:` 2, 3 or 4) is Crow's `grid[..., columns
  = N, class = 'kit-grid']`, a part a cell and its lines of controls and
  of words across it; one column on a phone (the kit's stylesheet) and in
  a headset's panel narrower than two cells (the drawn page). `buttons:
  end` writes its lines of controls `justify = 'end'` (`kit-ends`: at the
  start on a phone).
- A button's `weight` is `primary` (as `primary: true`), `secondary`,
  `success` or `danger`, and its `width` `fit`, `half`, `third` or
  `whole` of its row: each the class its manifest's `class:` names
  (`kit-danger`, `kit-half`), which the kit's stylesheet draws. In a
  headset a `success` button is Lory's filled one and a `danger` one its
  quiet one (Lory's button has no tone of its own), and a row lays its
  buttons at their own widths.
- A button that `stands: in-rows` is not drawn in its group: it is a
  button of each row of the table its action's `row:` names (Crow's
  `actions = map['Pin' = sim_pin_row_in_row]`, and `confirm = map[...]`
  where its action asks first), whose handler picks that row and runs
  the button's press. One press on the web and the phone; in a headset
  Lory's table shows a chosen row's buttons under it, so a row is chosen
  first. A flow says it as a pick of the table then a press of the
  button; Build's test presses the button of the row picked
  (`click[a, sim_pin_row_in_row[a.sim_scanner_picked]]`), play.py the
  button reading its label in the marked row (in a headset the table's
  action `a:key:k`), and conform.py holds it as its table.
- A list `lays: row` is the kit's `views.row_entries` (chips) or
  `views.pressed_row` (small buttons, where a flow presses it), one line
  where it fits; a headset draws Lory's row of them.
- A table's `rows: N` (5, 8, 10, 15 or 20) is that many rows tall at most,
  scrolling inside itself after them, and fewer as tall as they are
  (`scroll[..., height = 'Hpx', class = 'kit-rows kit-rows-N']`: the kit's
  css makes the height a cap).
- A text's `tone` (`muted`, the default, `plain`, `accent`, `up`, `down`)
  writes `views.toned_words` or, under its label, `views.toned_labelled`:
  the accent bold.

The checker: "a group columns one of 2, 3, 4", "says N columns, and is not
laid as a grid", "stands in a table's rows, and the action its press
starts names no row", "stands in the rows of T, which is no table of the
page", "stands in a table's rows, and starts no action", and a choice that
is none of a look's as for any look.

**A chart's own title.** A chart's configuration may say `title: COLUMN`
(the first cell of that column of what it reads is Kite's title) or
`title: none` (no title of Kite's: its box's label says what it is, once);
none said, Kite's title is the element's label, as before. The checker:
"takes its title from C, which O does not give".

**Words custom code chooses.** An action of custom code may say `done: {
column: said }`: once done, the page's notice (`tells: done`) says that
column of the one row the code answered, and nothing where the column is
empty (Skip stock's "No more in-gate stocks"). The checker: "says the
column C once done, and only custom code answers a row to take words
from", "… and gives no output", "… which O does not give".

**A tip.** An element may say a tip (`tip: 'The most a day may buy'`),
the browser's tooltip as the reader rests on it (Crow's `tip =`). A tip on
a component that takes none is refused ("has a tip, and a stat takes none:
a tip is a control's (a button, a field, a choice)").

## Flows in order

**A flow on a page written by hand** says its steps alone: what a person
does (`enter`, `pick`, `press`) and what must then be so (`shows`,
`changes`). Build writes no code for such a page: a flow there is a
definition `lory/studio/play.py` plays against the page as it is and the
checker checks, and what else it says (`takes`, `gives`, `shows`, as the
kit sample's Parts flow does for the day Build writes that page) is no
fault, only not written.

```yaml
flow:
  id: focus-a-symbol
  label: A row of the scanner puts its symbol in focus
  page: simulation
  after: start-session
  steps:
    - pick: sim-scanner          # samples/inputs.yaml: `sim-scanner: 1`
    - changes: sim-chart
```

A step names an element of the page the flow is on, one of the frame's
own (app.yaml's `shell: elements:`), or the frame's link to a page,
`nav-<page>`, which is pressed; after it, the steps are on that page. What
a step enters has its value in `samples/inputs.yaml`, and a table picked
its row's place there. A press of an element that holds a row of buttons
(a range's Today, 7D, … Custom) presses its first, or the one whose words
`samples/inputs.yaml` gives for the element (`rep-range: Custom`). A flow whose steps write the app's own tables says
so, `writes: [TABLE]`: its rows are the app's, so it is played only on a
copy of the app (play.py's `--own-rows`). A flow on a page Build writes
says what it writes in its `does`.

**After another.** `after: FLOW` says a flow starts where another leaves
its page: a scanner row is picked once a session has started. It is
played after that flow (and that one after its own), on the same page.
The flow it starts after leaves the reader on its page.
A page's test that Build writes plays the flows it starts after first
(theirs before them, eight at the most), on the same page, then its own
steps: `--- (it starts where X leaves the page: those steps first)`.

**As a made-up reader.** `reader: admin` (or `member`) says a flow is
played signed in as a made-up reader of that role, in a scratch workspace
that has users (play.py's `--readers`; the Studio's README, "Signed in as
a made-up reader"), which reads it from the flow's file). Describe gives
it as the flow's `reader` (`''` where none is said), and the designer has
a control for it on the flow's head. Build
writes such a flow no test of its steps: a page's test has no workspace
with users. A flow that says none is played signed out.

**On some displays.** `on: [vr, ar]` plays a flow on those displays alone
(every one where none is said); VR and AR are the same, so a flow on one
is on both.

**A journey** (`journeys/<id>.yaml`) is several flows played in order as
one, on one page opened once: the page a flow leaves the reader on (its
own, or the one its last link of the frame or `go` went to) is the next
one's start.

```yaml
journey:
  id: replay-a-day
  label: A day is replayed, then read in the reports
  flows:
    - reach-simulation       # Scanner: the sidebar's Simulation pressed
    - start-session          # Simulation
    - reach-reports          # Simulation: the sidebar's Reports pressed
    - filter-by-day          # Reports
```

**What the checker holds of them.** On a page by hand, each step's
element is on the page the step is on (or the frame's), what it enters
has a value, and a `changes` comes after a step that does something.
`after` names a flow of the design that
leaves the reader on this one's page, and no flow comes after itself. `on`
names displays of web, mobile, vr and ar, VR and AR alike. A journey has
an id of its own (no flow's, no other journey's), plays two flows or
more, each one of the design, each on the page the one before it leaves
the reader on, a flow that starts after another only once that one has
been played, and is on a display every flow of it is on. A file of
journeys/ that says no `journey:` is a fault. Build refuses a definition
whose flows or journeys do not hold, as it refuses any other fault.

## Who may see a page and run a flow

Myna already says who may do what (`myna/myna/access.co`): a workspace
user is an `admin` or a `member`, and a member's grant on a project is
`viewer` (read), `editor` (read and write) or `owner` (read, write and
grant). An app's grants use those roles, as the app's reader holds them
(`access.app_role`): an admin is the app's `owner`, a member the role
their grant on the app's project gives, a member in Myna's own folder (no
project) an `editor`, and '' for a reader with no grant or none signed in.
The designer's screen calls the middle role "member": it is Myna's
`editor`.

**The form.** A page's entry in `app.yaml` says who may see it
(`may-see:`), a flow's own file who may run it (`may-run:`, after its
`page:`), and `application:` says what a control someone may not press
is (`when-refused:`, `off` or `hide`):

```yaml
application:
  when-refused: hide        # (`off`, the default, is said by saying nothing)
  pages:
    - id: counts
      label: Counts
      route: /counts
      may-see: [owner, editor]
```

```yaml
flow:
  id: remove-thing
  page: things
  may-run: [owner]
```

They are kept where the rest of each is said: `app.yaml` lists the pages
and how they are reached, so whether a page is reached at all is said
there; a flow's file says how the page works, so who may make it work is
said there. Nothing about grants is in `myna.json` but what the frame
reads (below), and Build writes that.

**The defaults.** A page or flow that says nothing is every role's, as an
app was before grants. A flow is run only by whoever may see its page and
may run each flow it takes an output from (`takes: - { flow, output }`),
whatever it says: the roles it runs for are what it says (every role,
where it says nothing), less those its page is not seen by, less those
any flow it takes from is not run by, followed until nothing changes. An
owner sees every page and runs every flow.

**What the checker says.** Each is a fault, said as the designer's
screen says it:

- a role the workspace does not have: "the page t may be seen by member,
  a role the workspace does not have (its roles: owner, editor, viewer)",
  and the same of a flow;
- an owner left out: "flow remove-thing leaves out owner: an owner (every
  admin of the workspace is one) runs every flow", and the same of a page;
- a flow allowed where its page is not: "Viewers may not see Things, but
  may run remove on it: a flow is run only by whoever may see its page";
- a flow allowed while a flow it takes from is not: "Viewers may not run
  add, but count takes all from it: viewers may not run count either"
  (or "Viewers may not see Things, but count takes all from it: …" where
  the flow taken from is on a page they may not see);
- `when-refused` neither off nor hide: "when-refused is off (the control
  shut, saying who may) or hide, not grey";
- a page written by hand that says who may see it, or a flow on one that
  says who may run it: its code is its own (not in the trial yet).

Where a flow says nothing of a role and the checker follows a shared
output to leave that role out, it is no fault but a note, ending "Right
as it stands." ("Editors may not run add-thing, but count-things takes
all-things from it: editors may not run count-things either. Right as it
stands.").

**What Build writes.** A page every role may see, whose flows every role
may run, is written byte for byte as before. Else the page also
`use`s `myna.access` and `design.rows` and gains a part "who may":
`<page>_may_see[]` and `<page>_seen`, and for each flow `<flow>_may_run[]`
(and `<flow>_runs`, where fewer may run it than see the page and
something of the page is drawn by it). Then:

- the page's controls: a press of a flow some reader of the page may not
  run is shut for them (`disabled = ... or not <flow>_runs`), with a line
  under its section saying who may ("Remove: an owner may.", the screen's
  "Buy and Reset the book: an owner or a member may."); with
  `when-refused: hide` it is not drawn for them at all (`_<el>_shown[]`).
  A press in the frame's top bar stands in no section, so no line says who
  may make it;
- a button that `stands: in-rows` and the entries of a list a flow takes a
  press of, `off` or `hide`: Crow's table shuts no button of a row, so one
  a reader may not press is left out of the rows they see (`if not
  <flow>_runs`, the table without it), and the entries are words alone, as
  in a list no flow presses. The line under the section the table or the
  list stands in names them with the others ("Pinned: an owner or an
  editor may.");
- an input whose change starts an action (`trigger: { change }`: a select,
  tabs, a slider) stays as it is, since what it holds is read by every flow
  that takes it: the action is refused at its handler (next), which puts a
  choice back to what it stood on;
- the server's refusal, whatever the page sends: a write, change or
  remove goes through `table_rows.written_by[access.app_role,
  <flow>_may_run[], ...]` in `design.rows`, which writes nothing for a
  reader who may not run the flow and says so ("an owner may, and you are
  a viewer"); an action that only reads, runs custom code or asks a
  question again is refused at its handler's start, in the same words;
  what a dialog's or drawer's buttons write goes through `written_by` too;
- a dialog's or drawer's buttons that write nothing (open, ask again, run
  custom code) are refused at their handler, as its opening press is;
- a flow on a timer: its runs are counted only for a reader who may run
  it (`<flow>_runs` answers the runs it held, none more, for anyone else);
  a combined output's derive answers the refusal's words as its error for
  a reader who may not run the flow;
- a flow on a schedule runs on the server with no reader, so it says no
  `may-run` ("runs on a schedule, on the server with no reader, and says
  who may run it: there is no one to hold to it");
- a page someone may not see: the page's `render` shows "You may not see
  Counts: an owner or an editor may." in its place, and the manifest's
  dashboard carries `"see": ["owner", "editor"]`, which Myna's frame reads
  to leave the page out of the sidebar of a reader who may not see it
  (`workspace.paged_for`, `workbench.app_pages_seen`).

Describe gives `grants`: `roles`, `when_refused`, each page's `id`,
`label`, `by_hand`, `says`, `said` and `see`, each flow's `id`, `label`,
`page`, `says`, `said`, `run` and `takes_from`, and the checker's `notes`.

## How a flow starts

A flow starts in one of five ways. **From a button**: an action names the
press that runs it (`trigger: { press }`), as above. **When the page
opens**: a flow none of whose actions names a press; what it asks is asked
as the page opens. The other two say so in `starts:`, and their actions
name no press: they run each time the flow starts.

**An action run as the page opens** (`starts: opening`): a flow whose
actions run once each time the page opens, before the reader does
anything: fields filled from what was kept (a custom action with
`fills:`), a value set, a question asked again. Build writes each action
as `<flow>_<action>_on_opening[]` and calls it from the page's `opened`
(`page[route, view, init = part.opened]`), and the page's tests open the
page with it. The checker: "starts as the page opens and does nothing",
"its action A runs on P: an action of it runs as the page opens, on no
press", "its action A is a K: as the page opens an action runs a Crow
function (custom code), sets an input or asks again".

**Every so often**, a timer on the page:

```yaml
flow:
  id: count-up
  page: clock
  starts: { every: 1, while: clock-on, at-most: 5 }
  takes:
    - { element: clock-on }          # a toggle: Counting
  does:
    - { id: tick, set: ticks, from: 0, by: 1 }
    - { id: recount, again: [counted-things] }
  gives:
    - { id: ticks, shape: value, reach: page }
  steps:
    - enter: clock-on
    - waits: 3
    - changes: clock-ticks
    - waits: 4
    - changes: clock-ticks
    - waits: 3
    - stays: clock-ticks             # five runs, the most: it has stopped
```

`every` is whole seconds, 1 at the least (the floor: the tick that runs
it is the server's refresh, a whole number of seconds). `while` names a
yes or no the flow takes (a `toggle` or a `checkbox`), or is `always`.
`at-most` is how many runs it makes, none where it is not said. Each run,
its actions run: a `set` of a value with `from` and `by` (the value the
flow gives the page counts from `from`, `by` more each run), an `again`.
It stops when its `while` is off, when the page closes, or after
`at-most` runs; its `while` is turned by a reader's press, by an action
that fills or empties it, and by a link that hands it over in the page's
address. Crow has no timer of its own, so Build counts the runs
from the clock: the page holds when its `while` was last turned on and the
runs made before then, a derive reads `now[]`, and the server's refresh
tick (`serve[..., refresh = N]`, N the whole seconds every timer of the app
divides, 10 at the most) renders it again. A run that takes longer than
its interval stacks nothing: the next is counted when it ends. A timer
that runs `always` starts as the page opens (`page[route, view, init =
part.opened]`). Its page's test moves the clock (`change[a, 'now', …]`)
for a `waits`; `stays` holds that what a component shows has not changed.

**On a schedule**, on the server with no page open:

```yaml
flow:
  id: sum-up-things
  page: clock
  starts: { schedule: { days: market, at: '16:05', zone: America/New_York } }
  does:
    - { id: sum-up, custom: totals.sum_up, writes: thing_totals }
```

`days` is `each` (every day), `weekdays` (Monday to Friday) or `market`
(the days the NYSE trades, from finch's market package); `at` is HH:MM
on a 24-hour clock; `zone` is a named time zone. Its action is custom
code handed the app's data folder, giving the rows of the table it
`writes` (one data.yaml declares, `writes: true`), which design.rows
writes whole: a cell they leave empty (a join's row with no partner) is
written as a column they do not give is (0, no, or no words), each row
says its key, one handed with `_removed` true stays removed, and
`frame.new[]` writes nothing. Build writes it as a program of its own,
`scheduled/<flow>.co`, and lists it in `schedules.json`; Myna's
scheduler (`myna/schedules.co`, run by `myna/scheduler.co`) runs each
when it is due, in the app's folder, and keeps each run in the app's
data, table `_schedule_runs`: flow, at, took_ms, said (the program's
`said:` line), fault (its `fault:` line, or why it could not run). A run
that fails is kept with its fault, and the next still runs; a run is not
run twice for one due time. A question of any page over the table a
schedule writes reads the last run too, so it is asked again when a run
ends, and answers no rows before the first run.

**What the checker says of them.** Of a timer: an `every` under the
floor, 1 second, or no whole number; no `while`, or a `while` that is no
yes or no input of the page (a toggle or a tick) or one the flow does not
take; an `at-most` that is no whole number; no action; an action that
names a press too, or is of a kind a timer does not run (a timer's run
sets a value or asks a question again); a set of a value the flow does
not give as one value, or a `from` or `by` that is no number; a question
asked again that is no question of the page. Of a schedule: `days` none
of each, weekdays and market; an `at` that is not HH:MM; no time zone; a
schedule that asks a person (it takes an input or a press, has steps, asks
or shows anything, an action asks first or is handed inputs); no action,
an action that names a press, or one that is not custom code
(file.function); an action that writes no table, a table no definition
declares, or one data.yaml does not mark `writes: true`. A `starts:` of
neither kind is a fault too. An app hosted in Myna's own server (no port
of its own) renders every 10 seconds, so a timer there runs every 10
seconds or a multiple of 10.

## Sources and imports

A table the app copies from another database says so in `data.yaml`: the
database is a **source**, read only, and the table is filled by an
**import**, which reads the source and writes the table by its key.

```yaml
tables:
  - id: stock
    key: [name]
    filled-by: import-stock        # the import that fills it
    columns:
      - { id: name, kind: text, needed: true }
      - { id: count, kind: whole }
sources:
  - { id: stock-db, kind: sqlite, access: read-only, env: KIT_STOCK_DB }
imports:
  - id: import-stock
    label: The stock is copied in each morning
    source: stock-db
    query: queries/stock.sql       # one SELECT, its ? handed by with:
    into: stock
    key: [name]
    with:
      - { arg: shop, default: north }
    schedule: { days: each, at: '07:00', zone: America/New_York }
```

A source's `kind` is `postgres`, `clickhouse` or `sqlite`; `access` is
`read-only` (the only access there is); `env` names the environment
variable that holds its address. Where a source is and its password are
the machine's settings, never the definition's: a source that says its
`address`, `url`, `host`, `user`, `password` or the like is refused.

An import reads a **query file** of the app's `queries/` folder (one
SELECT or WITH … SELECT; no INTO, no second statement: what its quoted
words, its quoted names and its comments, `-- …` and `/* … */`, hold is
no part of it), each `?` in it
handed a value by `with:` (an argument of the program, `name=value`, its
`default` where none is given; each is text, so a query casts where it
needs a number, `?::int`), or calls **custom code** (`custom:
file.function` of `custom/file.co`) where a query cannot say it: the
function is handed the source's connection, the app's data folder and the
program's words, and gives the rows (a frame). `into` is the table it
fills, whose `filled-by:` names the import. Its `key` is the table's (say
it, or leave it to the table); `adds: true` instead adds the rows as they
come, a log no key folds. How often: `schedule:` as a flow's (`days`
each, weekdays or market, `at` HH:MM, `zone`), or `schedule: by-hand`,
run only when someone runs it. `after-imports: { custom: file.function }`
names custom code handed what every import did, run once they all have.

**Build** writes `imports/imported.co`, a function an import, and a
program an import, `imports/<import>.co`, run from the app's folder:

```
crow run -i imports/import_stock.co [data folder] [name=value ...]
```

It takes the source's address from its variable (refused where none is
set, where it is no address of the source's kind, or where a sqlite file
is not there: reading never makes a database), reads the query (held
again to reading only, and to the values it is handed), and writes the
table by design.rows' `import_written`: every column the rows give is one
the table declares and every one it declares is given, the key is there
(a NULL in a key of one column is refused: rows with no key would be
written over each other), each column holds its kind (from its first
hundred rows; a NULL cell is no fault; a yes-no column may come as 1 and
0, as SQLite keeps it, and is written as yes or no), and no needed column
of words is empty. The rows are written in the kinds declared, whatever
this run's happen to hold: a number whose every value is whole is written
as a number, and a column of NULLs alone in its kind, since a column
keeps the kind it was first written in. Rows with
no columns at all (custom code's `frame.new[]`) write nothing. It says `said: N rows
of T imported from S`, or `fault: …` and ends with 1. An import on a
schedule is listed in `schedules.json` beside the flows' (`"kind":
"import"`), and Myna's scheduler runs it when it is due; each run is kept
in `_schedule_runs`. `imports/all.co` runs every import in the order
data.yaml lists them, keeps each run, says a line an import, hands the
after-imports code what they did (a row an import: import_id, table,
copied, held, problem, took_ms) and ends with 1 where one failed (a
problem that starts "kept" is a table left as it was, not a failure).
One import failing stops none of the others: each import's answer
reaches `all.co` through `imports/imported.co`'s `<id>_ran`, a
`design.imports.Ran` (the rows written, or why none were), since a failed
value handed to a function is no call in Crow.
The first lines of the custom code the imports name are written where
the file is not there yet, never over it.

A question of a page over a table an import fills is asked again at each
refresh (`asked_at = now[]`), as one over a table a schedule writes: its
rows change with no write of the page's.

**What the checker says of them.** Of a source: no id or one twice, a
kind that is none of the three, an access that is not read-only, no
variable or one that is not capitals, digits and `_`, an address or a
password said, a key a source does not say. Of an import: no id, one
twice, a flow's id or Build's own (`all`, `imported`); a source data.yaml
does not declare; a query and custom code both, or neither; a query that
is no `.sql` file of `queries/`, not there, not one SELECT, or whose `?`
are not as many as `with:` hands it; custom code not written as
file.function, or a file there without the function; no table, a table
not declared, two imports into one table, a table whose `filled-by:` is
not the import, a table marked `writes: true`, a key that is not the
table's (or none to write by), `adds: true` with a key; how often not
said, or a schedule's days, time or zone as a flow's are held. A table
whose `filled-by:` names no import (an id, no path) is a fault too, and
one filled by a file of samples/ that is not there, that says its rows
are another table's (`samples:`, `table:`), or beside which a second file
holds rows of the table.

**A table declared before it has rows.** Magpie holds no table of no
rows, so a table of data.yaml is there from the start in two halves: the
`main.co` Build writes makes each table's folder as the app starts
(`table_rows.folders_declared`), and every question Build writes reads its
table through `table_rows.asked_rows` (`asked_every_row` for `rows: all`),
which answers the declared columns and no rows where the table has none:
a question over a table nothing has filled yet answers no rows, not
"could not be asked". A column declared after the table had rows is in
none of them, and a cell may be empty (a NULL an import copied): the rows
are answered as the table is declared, such a cell 0, no or no words by
its column's kind, as a row with no partner of two outputs combined is.
Where app.yaml says `serve: { port: …, seed:
if-empty }`, the same `main.co` writes each table samples fill from its
sample rows where it has none yet, as `seed.co --if-empty` does.

## What describe gives of a flow

`describe.co` answers one JSON object: `app`, `pages`, `flows`, `journeys`,
`tables`, `samples`, `inputs`, `components`, `grants` (Who may see a page and run a flow, above), `faults`. Each of `components` is the
kit's component as its manifest says it: `id`, `label`, `draws`, `role`,
`holds`, `shows`, `lory`, `looks`, and three booleans: `picks_row` (a row of
it may be picked, which a flow then takes), `asks_first` (a press of it may
ask first) and `shuts` (a press of it is shut until its row is picked).
Each of `flows` is

```
{"id", "file", "label", "page",
 "takes":  [{"what": "element"|"press"|"row"|"output", "id": ELEMENT or OUTPUT,
             "default": TEXT, "flow": FLOW (an output's, '' for the rest)}],
 "asks":   [{"id", "label", "table", "rows": "latest"|"all",
             "where": [{"column", "is": INPUT, "unless_empty": BOOL}],
             "columns": [COLUMN], "sort": [{"column", "newest_first": BOOL}],
             "limit": N, "again": [PRESS]}],
 "does":   [ACTION],
 "gives":  [{"id", "shape": "rows"|"row"|"value", "reach": "flow"|"page"|"app", "columns": [COLUMN]}],
 "shows":  [{"element", "reads", "column", "empty",
             "columns": [{"column", "label", "format", "tone"}],
             "format": a stat's, where it says one, "tone": a stat's, where it says
             one (by-sign, column:C or above:N:T),
             "while": {"how": "picked"|"unpicked"|"rows"|"no-rows"|'', "of": TABLE or OUTPUT}}],
 "steps":  [{"verb": "enter"|"pick"|"press"|"shows"|"changes"|"waits"|"stays", "id": ELEMENT or SECONDS}],
 "after":  FLOW or '', "reader": "admin"|"member"|'', "on": [DISPLAY], "writes": [TABLE], "ends": PAGE,
 "starts": {"how": "press"|"opens"|"every"|"schedule", "every", "while", "at_most": N,
            "days", "at", "zone", "words"},
 "cards":  [{"id", "kind", "label", "words", "ref"}],
 "links":  [{"from": CARD, "to": CARD, "says", "back": BOOL}]}
```

`reader` is the made-up reader it is played as ('' where it says none:
signed out). `ends` is the page the flow leaves the reader on. `starts` says how it
starts: `every`, `while` and `at_most` a timer's, `days`, `at` and `zone` a
schedule's ('' or 0 for the others), `words` its when for a reader ("every
second while Counting is on, at most 5 runs"). A taken output is a
card of kind `taken`, `took:OUTPUT`, its words "output of FLOW", linked
to what it is handed to ("handed") and what shows it. Each of `journeys` is
`{"id", "file", "label", "flows": [FLOW], "on": [DISPLAY]}`, its `on` the
displays every flow of it is on.

Each of `pages` says, beside what the page draws with (`id`, `label`,
`route`, `module`, `by_hand`, `groups`, `elements`, `faults`), how it is
reached and shown, as app.yaml and its file say it: `nav` (false where
its entry says `nav: false`), `from` (the element whose link reaches it),
`reach` (`{"pick", "rows": [N], "press"}`, null where none is said), `on`
(its displays, [] for every one), `designed` (it has a file) and `tabs`
(`[{"id", "label", "on"}]`). Each of its `elements` says, beside `id`,
`type`, `label`, `group`, `primary`, `tip` and `look`, its `on`, `place`,
`caption` (false where it says `caption: false`), `order` (`free` where
it keeps no order) and `tab` ('' for the page's own). `app` says, beside
the rest, its `type`, its `host` (the application whose frame shows it,
'' for none) and `shell` (the frame's own elements, app.yaml's `shell:
elements:`, each said as a page's element is). This is what the Studio's
conform.py reads a definition through.

Every ACTION has every key, '' or [] where its kind has none:

```
{"id", "kind", "label", "words", "press", "custom", "as", "with", "gives", "table", "row",
 "ask_first", "again", "columns", "target", "hands", "clears", "from", "by", "writes",
 "layer", "title", "asked", "buttons", "reads", "runs_on"}
```

| key | holds |
| --- | --- |
| `kind` | `custom`, `write`, `change`, `remove`, `set`, `again`, `go`, `dialog` or `drawer` |
| `label` | the file's own `label`, '' where it gives none (a card's label stands in a name) |
| `words` | what it does, for a reader: "writes a new row of things, then empties Name and Count" |
| `press` | the button whose press starts it (`trigger: { press }`) |
| `custom`, `as`, `with`, `gives` | custom code: `file.function` (a notebook: its name), `function` or `notebook`, what it is handed, the output it gives |
| `table`, `row` | write, change, remove: the table, and (change, remove) the table element whose row picked names its row; a notebook: the table it keeps its answer as |
| `ask_first` | the question its button asks first, '' for none |
| `again` | the questions asked again once it is done: those it names, else its flow's own over the table it writes |
| `columns` | write, change: `[{"column", "is": INPUT, "value", "next": BOOL}]`; set: one, `column` '' (its `is` or `value` the input's) |
| `target` | set: the input set; go: the page gone to |
| `hands` | go alone: `[{"input": ITS-INPUT, "is": MY-ELEMENT or OUTPUT, "value"}]`, `value` the value written or the column read; [] for every other kind |
| `clears` | write, change, remove: the inputs emptied once it is done |
| `from`, `by` | a timer's set: the value it counts from, and by how much each run |
| `writes` | a schedule's custom code: the table its rows are written to |
| `layer`, `title` | dialog, drawer: the element it opens, and its label |
| `asked` | dialog: `[{"id", "label", "kind", "from", "to"}]`, the ids numbered after the element |
| `buttons` | dialog, drawer: `[{"id", "label", "then"}]`, `then` an action of the flow or `close` |
| `reads` | dialog, drawer: the columns of the row it is handed that it shows |
| `runs_on` | any action: the button of a dialog of the flow that runs it, '' where none does |

A card's `kind` is `input`, `press`, `table`, `question`, `output`,
`action`, `component`, `page` or `start`, its id that kind's word and the
thing's id (`in:`, `press:`, `table:`, `ask:`, `out:`, `do:`, `show:`,
`page:`, `start:`). A flow on a timer or a schedule has a `start` card
first, labelled with its when; the input it runs while links to it ("while
on"), it links to each action ("each time", in place of a press's
"starts"), a timer's set links to the value it sets ("sets"), and a
schedule's action to the table it writes ("writes"), which links to each
question of the app over it ("written, so asked again").
Of `tables`, each is `{"id", "key": [COLUMN], "columns": [{"id", "kind",
"needed": BOOL}], "writes": BOOL, "filled_by": TEXT}`.

`codes` holds each piece of custom code an action runs, as it is written
now:

```
{"flow", "action", "as": "function"|"notebook", "file": "custom/counting.co",
 "function", "with": [ID], "names": [CROW NAME], "kinds": [KIND],
 "takes": [PARAMETER], "gives", "keeps",
 "state": "missing"|"no function"|"not written yet"|"written", "text"}
```

`names` and `kinds` are what the flow hands it (Crow's names, each with
its kind: an input's, or `rows`/`row`/`value` for an output); `takes` what
the function's parameters (a notebook's first cell) are; `text` the
function's lines (the notebook whole). A function whose body only returns
an error (as Build writes it first), or a notebook whose answer is one, is
"not written yet". The checker's faults of sharing and custom code are
among the app's own `faults`.

## The programs

Each is run from this folder (it reads `reserved.txt`, the names Crow
keeps, from here). The kit is the app's `crow_modules/kit` unless a folder
is said.

```
crow run -i generate.co <design folder> <app folder> [<kit folder>]
    Build: generated/<page>.co for each page Build writes, the first lines
    of custom/<name>.co a flow names and of notebooks/<name>.co a flow runs
    (never written over), myna.json where
    the app is hosted by Myna or served by itself with Myna's services,
    main.co (serving Build's pages and each page by hand from hand/<page>.co)
    and css/app.css where it is served by itself, and, for an app that
    stands alone, its frame (generated/app_frame.co) and, without Myna's
    services, its data folder (generated/app_data.co), and imports/ (an
    import a program, over imports/imported.co, and imports/all.co) where
    data.yaml has imports. A definition that does not hold together
    is refused with every fault said, and nothing is written; so is a Build
    over a myna.json that is there and is no JSON (a merge left in it),
    which would lose what readers saved in it, and one over a main.co, or a
    program under scheduled/ or imports/, whose first line does not say that
    Build wrote it: that one is the app's own. A file or a link that cannot
    be made is said (`fault: …`) and ends Build there with 1, the files
    before it written. Build takes no file away: the code of a page, a
    schedule or an import taken out of the definition stays, and the app no
    longer serves or runs it; a flow left on a page app.yaml does not list
    is said (`left out: …`)

crow run -i describe.co <design folder> [<kit folder>] [--among <design folder>...]
    the definition as one JSON answer, for the designer: the app, its pages
    with their faults, each flow with its cards and links, the tables (each
    with what fills it, `fills`: how and by what, and the flows that read
    and write it, `read_by` and `written_by`), the sources and the imports,
    the samples, the kit's components, the app's own faults (and where
    those the Studio's check said are, `faults_at`); the designs after
    --among are those open beside it, its host checked among them

crow run -i seed.co <design folder> <app folder> [--if-empty] [TABLE ...]
    each table named (every one samples fill where none is) written afresh
    from its sample rows: its folder under the app's data folder (app.yaml's
    `data`, `data` where none is said) emptied, then its rows written with
    the kinds and key data.yaml declares. A table not filled by samples is
    refused by name, nothing is written, and it ends with 3. `--if-empty`:
    only the tables with no rows yet. It prints what it wrote. The writing
    is a program of its own, run in the app's folder (whose crow_modules
    hold Magpie) by the crow CROW names (`crow` where none is)

crow run -i runs.co <design folder> <app folder> [N]
    the last N runs (20 where none is said) Myna's scheduler kept of the
    app's schedules, newest first, as one JSON answer: {"columns": {"flow",
    "at", "took_ms", "said", "fault"}}, a run at each place of the lists
    ({"columns": {}} where none ran yet; {"columns": {}, "fault"} and 1
    where they could not be read). The designer's "Its last runs"

crow run -i try.co <design folder> <flow> <question> <data folder> [input=value ...]
    one question of a flow as a program of its own, printed; run from the
    app's folder, it prints the answer as JSON

crow run -i call.co <design folder> <flow> <action> <data folder> [input=value ...]
    an action's Crow function as a program of its own, printed (the
    designer's "Try with the flow's inputs"): run from the app's folder, it
    asks each output the function is handed over the data folder, calls it
    with those and the inputs given, and prints {"count", "ms", "names",
    "rows"}

crow run -i convert.co <spec folder> [<myna.json>] <design folder to write>
    an app's old spec/ and its manifest as a definition: app.yaml with the
    manifest merged in and each page marked by-hand, the pages and samples
    as they are, spec/flows/** under journeys/. Myna, the host, has no
    manifest: give its spec alone

crow run -i new.co <app folder> --id ID --name NAME --port PORT --host myna|none \
    [--services myna|none] [--devices web,phone,vr,ar] [--workspace FOLDER] \
    --myna <myna package> --magpie <magpie package> --kit <kit>
    an app's skeleton: design/ with one page of one empty section, no
    table, nothing entered; custom/, css/app.css, a crowfile, crow_modules/
    links to the three packages and a .gitignore. `--host myna`: shown in
    Myna's frame (type: embedded-app). `--host none`: it stands alone
    (type: app), in its own frame and navigation with the kit's look;
    `--services myna` gives it Myna's workspace, tables and who may without
    Myna's frame, `none` (the default) nothing of Myna's at run time (Myna's
    package is still linked: the page tests' design reader is Myna's).
    `--devices` the device types it is made for (app.yaml's `devices`, all
    four unless said). `--workspace` the Myna workspace a project with Myna
    joins, noted as myna_data/.workspace. A folder that holds a design/, a
    crowfile, a .gitignore, a css/app.css or a crow_modules/ already, an
    unknown device type or none is refused, nothing written. Then Build it,
    and `crow run -i main.co` in the app serves it
```

Where the app runs and on which device types, in app.yaml under
`application:`:

```
type: embedded-app        with host: { application: myna }: in Myna's frame
type: app                 standing alone: generated/app_frame.co is its frame
services: myna | none     an app that stands alone: Myna's services or none
                          (none: generated/app_data.co is its data folder,
                          and who may, notebooks and schedules are refused)
devices: [web, phone, vr, ar]
                          the device types it is made for: the page tests
                          Build writes, play.py and conform.py take these
                          alone (all four where none is said)
```

describe gives them as `app.devices`, `app.standalone` and `app.services`.
An app that stands alone is served by the main.co Build writes from its
web/ folder, where Build links the kit's stylesheet (/kit-css/), the
Studio's page (/studio/, so the made-up headset draws /_drawn/<route>
from the app's own address) and, with Myna's services, Myna's stylesheet;
its first page is served at / too.

## What is here

```
design.co      the library: the reader, the checker, Build, describe, try,
               the manifest; with its tests
yaml.co        a reader of the YAML subset the definition uses (what stands
               in braces or brackets ends on its line), with its tests
rows.co        design.rows, the one checked path of a page's writes (and an
               import's), a table's declared columns where it has no rows, with its tests
sources.co     design.sources: the sources and imports of data.yaml read,
               checked, written as programs and described, with its tests
imports.co     design.imports: what an import's program uses as it runs, with its tests
shared.co      design.shared, an output kept for a flow of another page, with its test
generate.co, describe.co, try.co, call.co, seed.co, runs.co, convert.co, new.co   the programs
reserved.txt   the names Crow keeps, which no variable of a page may take
tests/trial/   the package's fixture: the designer trial's definition, its
               custom code, and the page Build must write from it
test.sh        the package's checks
```

## Tests

```
CROW=<crow> ./test.sh          # KIT=<kit folder> where it is not ../kit,
                               # MAGPIE=<magpie> where it is not the kit sample's
```

runs the YAML reader's tests, the library's own (the checker's refusals,
a page with no flow and one written by hand, an empty group, a button's
look, a chart held to the columns its configuration names and written as
the kit's, `main_code` with a page by hand served from `hand/`, the manifest written and checked, actions held to
their tables and written as the one checked path, a row's buttons shut,
inputs emptied, needed columns, the graph's row picked, describe's labels
and hands, a flow on a page by hand, `after` and `on`, journeys, the
samples put back, an output taken as its reach allows and nothing else,
circles refused and a question held to its page's inputs kept to it,
an output handed over on another page, a notebook run with the flow's
inputs and its answer kept, custom code held to the function or notebook
it names, a timer's and a schedule's forms, faults, what Build writes of
them and their graph, two outputs combined held to their columns, a formula
held to its grammar, a combine built and worked out again, a question over
an earlier output held and built, a notebook's kept table taken on another
page, the manifest keeping what a reader saved and a page removed taking
its own, and a part
shown while something holds, words, two tables of one pick, a link to a
page by hand with the values it hands, a question asked afresh, an answer
of its own columns and the reader's role, held and built), `rows.co`'s (and forty rows written at once through a
program that serves) and `shared.co`'s, Build over
`tests/trial/design` against `tests/trial/expected/sim_trial.co`, `seed.co`
over a copy of the kit sample (a table's folder emptied and its four rows
written; a table of the app's own refused with 3), `runs.co` over runs that
can and cannot be read, a broken definition refused with nothing written, a
Build that cannot keep the manifest, write a page or make a link, and
`new.co`'s apps, standing alone and hosted by Myna, each built. Each `crow test` runs in a
copy, since a test run writes `.crow/` beside what it tests. The fixture's
page is the trial's: `designer-trial/test.sh` holds the trial's app to it
and runs the page's own tests there.
