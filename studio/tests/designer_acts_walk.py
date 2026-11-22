"""The designer's walk for flows that act: the kit sample's Things page and its
three flows (a thing added, a row's count changed, a row removed, asked first),
and its Counts page and its three flows (the Things page's list taken from
another flow and handed to a Crow function; a notebook run, its answer kept as
a table; the Things page's list joined with a shop's prices, two outputs
combined, a column worked out; the list's counts added up by day, a question over an
earlier output), made again in the Design page, by its own controls, then
built, and held to the sample. The notebook gives what it keeps, and a flow
of the Things page shows it (heavy-on-things).

Two more flows of the Things page open a dialog and a drawer over it (agreed
screen 13): a row counted again in a dialog that asks how many are left (Save
changes the row, Cancel shuts it), and a row's details read in a drawer
(recount-thing, thing-details).

And a Shelf page of the working page's looks (the forms finchdash's
Simulation brought, 2026-11-20), made from the controls alone: a section laid
as a grid of three columns, a danger half-width button, a row's own button
(it stands in the table's rows), a list laid as a row, a table capped at five
rows, a toned text, a column toned by sign, a chart whose title is a column of
what it reads and custom code whose words once done are a column of its
answer (`done: { column: said }`); and the two forms a group gained
(2026-11-21): the grid's columns read from Weigh's answer (`across: {
reads: weight, column: things }`) and a group shown only while it has a row
(`while: { rows: weight }`), made with + group. It is held to the same page written by
hand (tests/acts_shelf/: its page, its two flows and custom/shelf.co),
built in a copy of the kit sample of its own: Build's generated/shelf.co byte
for byte, and the two described alike.

    python3 -I tests/designer_acts_walk.py --scratch FOLDER [--crow CROW] [--sample KIT-SAMPLE] [--tools DESIGN] [--shots FOLDER]

1. A working copy of the kit sample is made in a new folder under FOLDER
   (`cp -R -P`, without generated/, myna_data/, .crow/, .preview.log; its
   crow_modules/ links pointed again at what they point at). In the copy the
   pages `things` and `counts` (pages/*.yaml and their entries in app.yaml),
   their ten flows (add-thing, change-thing, remove-thing, count-things,
   weigh-things, recount-thing, thing-details, price-things, tally-by-day,
   heavy-on-things) and their sample inputs (the things-* and counts-* lines of
   samples/inputs.yaml) are taken out; the Looks page, its flow, data.yaml,
   the tables' sample rows and the code written by hand (custom/counting.co,
   notebooks/heavy.co) stay, and the Shelf's code written by hand
   (tests/acts_shelf/custom/shelf.co) is put beside them. A second copy, the
   kit sample with the Shelf written by hand (tests/acts_shelf/), is what the
   Shelf is held to.
2. A helper of its own (studio.py serve, a free port) is started with the
   copy's design, the Design page opened in a headless Chrome, and the page
   and the three flows made again as a person would: presses at the
   controls' places, words typed, choices made from the keyboard. The list
   is put after the buttons on the page in Page mode (Earlier and Later), as
   a person orders a section. Then the sample's grants are set in the app's
   Who may view (designer_grants_walk.py's set_grants). Nothing is called in the page and no file is
   written but by the page's Save.
3. Save; then the page's Build: the copy's generated/things.co and
   generated/counts.co are held to the sample's byte for byte, generated/shelf.co
   to the hand copy's, and the copy described is held to the hand copy
   described (the flows, their cards and links, and the rest). It says
   whether the page's own self-check after Save found the reader reading
   back what it wrote, how many controls were pressed and how long it took.
4. The helper and Chrome are stopped; the copy is kept, and its place said.

Standard library only; the browser is driven through studio.py's Chrome and Tab.
"""
import argparse
import difflib
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
sys.path.insert(0, STUDIO)
sys.path.insert(0, HERE)
import studio  # noqa: E402
from designer_walk import Failed, Person, start_helper, stop_helper, ask, plain  # noqa: E402

DEFAULT_SAMPLE = os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'kit', 'sample'))
APP = 'kit-sample'
FLOWS = ('add-thing', 'change-thing', 'remove-thing', 'count-things', 'weigh-things', 'recount-thing', 'thing-details', 'price-things', 'tally-by-day', 'heavy-on-things')
PAGES = ('things', 'counts')
# (the Shelf page of the working page's looks, written by hand in tests/acts_shelf/)
SHELF = os.path.join(HERE, 'acts_shelf')
SHELF_FLOWS = ('shelf-things', 'shelf-drop')


# ---- the working copy ----

def working_copy(sample, scratch):
    into = tempfile.mkdtemp(prefix='designer-acts-walk-', dir=scratch)
    copy = os.path.join(into, 'app')
    os.makedirs(copy)
    for name in sorted(os.listdir(sample)):
        if name in ('generated', 'myna_data', '.crow', '.preview.log', '.steps', '.try'):
            continue
        subprocess.run(['cp', '-R', '-P', os.path.join(sample, name), copy + '/'], check=True)
    # (the links to the kit, the design package, Myna and Magpie are relative to the sample: made again whole)
    mods = os.path.join(copy, 'crow_modules')
    for name in os.listdir(mods):
        was = os.path.join(sample, 'crow_modules', name)
        if os.path.islink(was):
            os.remove(os.path.join(mods, name))
            os.symlink(os.path.realpath(was), os.path.join(mods, name))
    design = os.path.join(copy, 'design')
    for pg in PAGES:
        os.remove(os.path.join(design, 'pages', pg + '.yaml'))
    for f in FLOWS:
        os.remove(os.path.join(design, 'flows', f + '.yaml'))
    inputs = os.path.join(design, 'samples', 'inputs.yaml')
    kept = [l for l in studio.read(inputs).splitlines() if not l.strip().startswith(('things-', 'counts-'))]
    with open(inputs, 'w', encoding='utf-8') as f:
        f.write('\n'.join(kept) + '\n')
    # (the pages' entries taken out of app.yaml: `- id: things`, `- id: counts` and the lines under each)
    lines, out, skipping = studio.read(os.path.join(design, 'app.yaml')).splitlines(), [], False
    for l in lines:
        if l.strip() in ['- id: ' + pg for pg in PAGES]:
            skipping = True
            continue
        if skipping and l.startswith('      ') and not l.strip().startswith('- '):
            continue
        skipping = False
        out.append(l)
    with open(os.path.join(design, 'app.yaml'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    # (the Shelf's code, written by hand: the walk makes its page and flows)
    subprocess.run(['cp', os.path.join(SHELF, 'custom', 'shelf.co'), os.path.join(copy, 'custom') + '/'], check=True)
    return copy


def hand_copy(sample, scratch):
    """The kit sample with the Shelf written by hand: its page, its two flows, its code, its entry in
    app.yaml and the place of the row its step picks."""
    into = tempfile.mkdtemp(prefix='designer-acts-hand-', dir=scratch)
    copy = os.path.join(into, 'app')
    os.makedirs(copy)
    for name in sorted(os.listdir(sample)):
        if name in ('generated', 'myna_data', '.crow', '.preview.log', '.steps', '.try'):
            continue
        subprocess.run(['cp', '-R', '-P', os.path.join(sample, name), copy + '/'], check=True)
    mods = os.path.join(copy, 'crow_modules')
    for name in os.listdir(mods):
        was = os.path.join(sample, 'crow_modules', name)
        if os.path.islink(was):
            os.remove(os.path.join(mods, name))
            os.symlink(os.path.realpath(was), os.path.join(mods, name))
    design = os.path.join(copy, 'design')
    subprocess.run(['cp', os.path.join(SHELF, 'design', 'pages', 'shelf.yaml'), os.path.join(design, 'pages') + '/'], check=True)
    for f in SHELF_FLOWS:
        subprocess.run(['cp', os.path.join(SHELF, 'design', 'flows', f + '.yaml'), os.path.join(design, 'flows') + '/'], check=True)
    subprocess.run(['cp', os.path.join(SHELF, 'custom', 'shelf.co'), os.path.join(copy, 'custom') + '/'], check=True)
    with open(os.path.join(design, 'app.yaml'), 'a', encoding='utf-8') as f:
        f.write('    - id: shelf\n      label: Shelf\n      route: /shelf\n')
    with open(os.path.join(design, 'samples', 'inputs.yaml'), 'a', encoding='utf-8') as f:
        f.write('  shelf-list: 1\n')
    return copy


# ---- a person at the page, and a few presses found by what a control says ----

class Walker(Person):
    def pick(self, k, value):
        """A choice made by its value (the rebuild walk's: the option's words found, then chosen)."""
        from designer_rebuild_walk import Rebuilder
        return Rebuilder.pick(self, k, value)

    def press_at(self, find, what):
        """A press at the place of the control a script finds (one with no `data-k`: the
        structure's lines and the details' buttons in Page mode)."""
        till = time.time() + 10
        while True:
            got = self.js('(() => { const e = (%s); if (!e || e.disabled) return null; e.scrollIntoView({block: "center", inline: "nearest"}); const r = e.getBoundingClientRect(); return r.width && r.height ? [r.left + r.width / 2, r.top + r.height / 2] : null; })()' % find)
            if got:
                break
            if time.time() > till:
                raise Failed('there is no ' + what + ' to press')
            time.sleep(0.1)
        for kind in ('mouseMoved', 'mousePressed', 'mouseReleased'):
            self.t.ask('Input.dispatchMouseEvent', {'type': kind, 'x': got[0], 'y': got[1], 'button': 'left', 'clickCount': 1})
        self.presses += 1
        self.settle()


def steps(me, made):
    for verb, element in made:
        # (words typed find the next choice after the one shown that starts so: See typed from See or See
        # change lands on See change or See stay, from Press it is See)
        if verb == 'See':
            me.choose('step.verb', 'Press')
        me.choose('step.verb', verb)
        me.choose('step.element', element)
        me.press('step.add')


def make_flows(me):
    # -- A thing is added: a new page, its first section --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Add thing')
    me.type('nf.label', 'A thing is added, and the list shows it')
    me.press('nf.page.new')
    me.type('nf.plabel', 'Things')
    me.type('nf.pid', 'things')
    me.type('nf.route', '/things')
    me.type('nf.slabel', 'A new thing')
    me.type('nf.sid', 'things-new')
    me.press('nf.create')
    for label, id_, kind, test in [('Name', 'things-name', 'Text', 'Lamp'), ('Count', 'things-count', 'Number', '7')]:
        me.press('add.input')
        me.type('in.label', label)
        me.type('in.id', id_)
        me.choose('in.kind', kind)
        me.type('in.test', test)
        me.press('add.do')
    me.press('add.press')
    me.type('btn.label', 'Add')
    me.type('btn.id', 'things-add')
    me.tick('btn.primary')
    me.press('add.do')
    me.press('add.question')
    me.type('q.id', 'all-things')
    me.type('q.label', 'Ask for the things')
    me.choose('q.table', 'things')
    me.choose('q.rows', 'The latest of each key')
    for c in ('name', 'day', 'count'):
        me.tick('q.col.' + c)
    me.press('q.sort.add')
    me.choose('q.sort.0.column', 'id')
    me.type('q.limit', '50')
    me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'all-things')
    me.press('c.kind.table')
    me.type('c.label', 'Things')
    me.type('c.id', 'things-list')
    me.choose('c.section', 'A new section')
    me.type('c.section.label', 'Things')
    me.type('c.section.id', 'things-all')
    me.type('c.empty', 'No things yet')
    for c, label in [('name', 'Name'), ('day', 'Day'), ('count', 'Count')]:
        me.type('c.col.%s.label' % c, label)
    me.press('add.do')
    me.press('add.action')
    me.choose('a.press', 'Add is pressed')
    me.press('a.kind.write')
    me.choose('a.table', 'things')
    me.choose('a.col.id', 'numbered next')
    me.choose('a.col.name', 'Name (the input)')
    me.choose('a.col.count', 'Count (the input)')
    me.choose('a.col.day', 'a fixed value')
    me.type('a.col.day.value', '2026-11-19')
    me.tick('a.clears.things-name')
    me.tick('a.clears.things-count')
    me.type('a.label', 'Add the thing')
    me.type('a.id', 'add')
    me.shot('acts-add-action')
    me.press('add.do')
    steps(me, [('Type into', 'Name (things-name)'), ('Type into', 'Count (things-count)'), ('Press', 'Add (things-add)'), ('See change', 'Things (things-list)')])

    # -- A row's count is changed: the page it has, the section the list is in --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Change thing')
    me.type('nf.label', 'A row is pressed and its count changed')
    me.press('nf.page.has')
    me.choose('nf.page', 'Things')
    me.choose('nf.section', 'Things')
    me.press('nf.create')
    me.press('add.component')
    me.choose('c.reads', 'the row picked in Things')
    me.type('c.label', 'Picked')
    me.type('c.id', 'things-picked')
    me.choose('c.column', 'name')
    me.press('add.do')
    me.press('add.input')
    me.type('in.label', 'New count')
    me.type('in.id', 'things-new-count')
    me.choose('in.kind', 'Number')
    me.type('in.test', '9')
    me.press('add.do')
    me.press('add.press')
    me.type('btn.label', 'Change')
    me.type('btn.id', 'things-change')
    me.press('add.do')
    me.press('add.action')
    me.choose('a.press', 'Change is pressed')
    me.press('a.kind.change')
    me.choose('a.col.count', 'New count (the input)')
    me.tick('a.clears.things-new-count')
    me.type('a.label', 'Change the count')
    me.type('a.id', 'change')
    me.shot('acts-change-action')
    me.press('add.do')
    steps(me, [('Pick', 'Things (things-list)'), ('Type into', 'New count (things-new-count)'), ('Press', 'Change (things-change)'), ('See change', 'Things (things-list)')])

    # -- A row is removed, asked first --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Remove thing')
    me.type('nf.label', 'A row is pressed and removed, asked first')
    me.press('nf.page.has')
    me.choose('nf.page', 'Things')
    me.choose('nf.section', 'Things')
    me.press('nf.create')
    me.press('add.press')
    me.type('btn.label', 'Remove')
    me.type('btn.id', 'things-remove')
    me.press('add.do')
    me.press('add.action')
    me.choose('a.press', 'Remove is pressed')
    me.press('a.kind.remove')
    me.tick('a.ask')
    me.type('a.ask.words', 'Remove this thing?')
    me.type('a.label', 'Remove the thing')
    me.type('a.id', 'remove')
    me.shot('acts-remove-action')
    me.press('add.do')
    me.press('card.do:remove')
    me.shot('acts-remove-graph')
    steps(me, [('Pick', 'Things (things-list)'), ('Press', 'Remove (things-remove)'), ('See change', 'Things (things-list)')])

    # -- the list put after the buttons of its section, in Page mode --
    me.press('mode.page')
    me.press_at('[...document.querySelectorAll("#tree li.leaf")].find((x) => x.firstChild && x.firstChild.textContent === "things-list")', 'line things-list in the structure')
    for _ in range(4):
        me.press_at('[...document.querySelectorAll("#props button")].find((x) => x.textContent === "Later")', 'Later button')
    make_layers(me)
    order = me.js('JSON.stringify(design.model.apps.find((a) => a.id === "%s").pages.find((p) => p.id === "things").body.elements.map((e) => e.id))' % APP)
    print('the page\'s elements, in order: ' + order)
    me.press('flow.add-thing')

    # -- the list's output reaches the app: a flow of another page takes it --
    me.press('mode.flow')
    me.press('card.out:all-things')
    me.choose('out.reach', 'to the app')
    make_counts(me)


def make_layers(me):
    # -- A row is counted again in a dialog: Count again opens it on the row picked; it asks how
    # many are left (a whole number, 0 to the row's count); Save changes the row, Cancel shuts it --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Recount thing')
    me.type('nf.label', 'A row is counted again in a dialog')
    me.press('nf.page.has')
    me.choose('nf.page', 'Things')
    me.choose('nf.section', 'Things')
    me.press('nf.create')
    me.press('add.press')
    me.type('btn.label', 'Count again')
    me.type('btn.id', 'things-recount')
    me.press('add.do')
    me.press('add.action')
    me.choose('a.press', 'Count again is pressed')
    me.press('a.kind.dialog')
    me.type('a.title', 'How many are left?')
    me.tick('a.shows.name')
    me.tick('a.shows.count')
    me.press('a.asks.add')
    me.type('a.asks.0.label', 'Left')
    me.type('a.asks.0.from', '0')
    me.type('a.asks.0.to', 'count')
    me.type('a.asks.0.test', '2')
    me.press('a.buttons.add')
    me.type('a.buttons.0.label', 'Save')
    me.press('a.buttons.add')
    me.type('a.buttons.1.label', 'Cancel')
    me.choose('a.buttons.1.then', 'nothing: it closes')
    me.type('a.label', 'Ask how many are left')
    me.type('a.id', 'ask-count')
    me.shot('acts-dialog-action')
    me.press('add.do')
    me.press('add.action')
    me.choose('a.press', 'Save is pressed, in How many are left?')
    me.press('a.kind.change')
    me.choose('a.col.count', 'Left (the input)')
    me.type('a.label', 'Save the count')
    me.type('a.id', 'save-count')
    me.shot('acts-dialog-save')
    me.press('add.do')
    me.press('card.do:ask-count')
    me.shot('acts-dialog-graph')
    steps(me, [('Pick', 'Things (things-list)'), ('Press', 'Count again (things-recount)'), ('Press', 'Cancel (things-recount-dialog-3)'),
               ('Press', 'Count again (things-recount)'), ('Type into', 'Left (things-recount-dialog-1)'), ('Press', 'Save (things-recount-dialog-2)'),
               ('See change', 'Things (things-list)')])

    # -- A row's details are read in a drawer: the row picked, read only; Close shuts it --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Thing details')
    me.type('nf.label', "A row's details are read in a drawer")
    me.press('nf.page.has')
    me.choose('nf.page', 'Things')
    me.choose('nf.section', 'Things')
    me.press('nf.create')
    me.press('add.press')
    me.type('btn.label', 'Details')
    me.type('btn.id', 'things-details')
    me.press('add.do')
    me.press('add.action')
    me.choose('a.press', 'Details is pressed')
    me.press('a.kind.drawer')
    me.type('a.title', 'The thing')
    for c in ('name', 'day', 'count'):
        me.tick('a.shows.' + c)
    me.press('a.buttons.add')
    me.type('a.buttons.0.label', 'Close')
    me.choose('a.buttons.0.then', 'nothing: it closes')
    me.type('a.label', 'Show the thing')
    me.type('a.id', 'show-details')
    me.shot('acts-drawer-action')
    me.press('add.do')
    steps(me, [('Pick', 'Things (things-list)'), ('Press', 'Details (things-details)'), ('See', 'The thing (things-details-drawer)'), ('Press', 'Close (things-details-drawer-1)')])


def make_counts(me):
    # -- The things counted: a new page, the list of Things taken from another flow, a Crow function --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Count things')
    me.type('nf.label', 'The things of the Things page are counted')
    me.press('nf.page.new')
    me.type('nf.plabel', 'Counts')
    me.type('nf.pid', 'counts')
    me.type('nf.route', '/counts')
    me.type('nf.slabel', 'Things counted')
    me.type('nf.sid', 'counts-tally')
    me.press('nf.create')
    me.press('add.other')
    me.tick('other.add-thing.all-things')
    me.shot('counts-from-another-flow')
    me.press('add.do')
    me.press('add.press')
    me.type('btn.label', 'Count')
    me.type('btn.id', 'counts-count')
    me.tick('btn.primary')
    me.press('add.do')
    me.press('add.action')
    me.choose('a.press', 'Count is pressed')
    me.press('a.kind.custom')
    me.press('a.as.function')
    me.type('a.custom', 'counting.counted')
    me.type('a.id', 'count')
    me.type('a.label', 'Count the things')
    me.tick('a.with.all-things')
    me.type('a.gives', 'tally')
    me.choose('a.shape', 'one row')
    me.choose('a.reach', 'to the page')
    me.type('a.columns', 'things, total')
    me.shot('counts-custom-function')
    me.press('add.do')
    for label, id_, column in [('Things', 'counts-total', 'things'), ('Count in all', 'counts-sum', 'total')]:
        me.press('add.component')
        me.choose('c.reads', 'tally (one row)')
        me.type('c.label', label)
        me.type('c.id', id_)
        me.choose('c.column', column)
        me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'all-things (rows)')
    me.press('c.kind.table')
    me.type('c.label', 'From Things')
    me.type('c.id', 'counts-things')
    me.choose('c.section', 'A new section')
    me.type('c.section.label', 'From Things')
    me.type('c.section.id', 'counts-from')
    me.type('c.empty', 'No things yet')
    me.type('c.col.name.label', 'Name')
    me.tick('c.col.day.shown')
    me.type('c.col.count.label', 'Count')
    me.press('add.do')
    me.press('card.took:all-things')
    me.shot('counts-taken-output')
    steps(me, [('See', 'From Things (counts-things)'), ('Press', 'Count (counts-count)'), ('See change', 'Things (counts-total)')])

    # -- The heavy things found by a notebook: its answer kept as a table a question reads --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Weigh things')
    me.type('nf.label', 'The heavy things are found by a notebook')
    me.press('nf.page.has')
    me.choose('nf.page', 'Counts')
    me.choose('nf.section', 'From Things')
    me.press('nf.create')
    me.press('add.input')
    me.type('in.label', 'At least')
    me.type('in.id', 'counts-least')
    me.choose('in.kind', 'Number')
    me.choose('in.section', 'A new section')
    me.type('in.section.label', 'Heavy things')
    me.type('in.section.id', 'counts-heavy')
    me.type('in.first', '3')
    me.type('in.test', '2')
    me.press('add.do')
    me.press('add.press')
    me.type('btn.label', 'Find heavy things')
    me.type('btn.id', 'counts-weigh')
    me.press('add.do')
    me.press('add.question')
    me.type('q.id', 'heavy')
    me.type('q.label', 'Ask for the heavy things')
    me.choose('q.table', 'heavy-things')
    me.choose('q.rows', 'The latest of each key')
    for c in ('name', 'count'):
        me.tick('q.col.' + c)
    me.press('q.sort.add')
    me.choose('q.sort.0.column', 'count')
    me.type('q.limit', '50')
    me.press('add.do')
    me.press('add.action')
    me.choose('a.press', 'Find heavy things is pressed')
    me.press('a.kind.custom')
    me.press('a.as.notebook')
    me.type('a.custom', 'heavy')
    me.type('a.id', 'weigh')
    me.type('a.label', 'Find the heavy things')
    me.tick('a.with.counts-least')
    me.choose('a.keeps', 'heavy-things')
    # (what it keeps given as an output whose reach is the app: a flow of the Things page shows it)
    me.type('a.gives', 'weighed')
    me.choose('a.reach', 'to the app')
    me.type('a.columns', 'name, count')
    me.shot('counts-notebook')
    me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'heavy (rows)')
    me.press('c.kind.table')
    me.type('c.label', 'Heavy things')
    me.type('c.id', 'counts-heavy-list')
    me.choose('c.section', 'Heavy things')
    me.type('c.empty', 'Nothing found yet')
    me.type('c.col.name.label', 'Name')
    me.type('c.col.count.label', 'Count')
    me.press('add.do')
    steps(me, [('Type into', 'At least (counts-least)'), ('Press', 'Find heavy things (counts-weigh)'), ('See change', 'Heavy things (counts-heavy-list)')])
    make_prices(me)
    make_over(me)
    me.press('flow.count-things')


def make_prices(me):
    # -- The things priced: the list of Things taken from another flow, joined with the shop's prices --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Price things')
    me.type('nf.label', 'The things are priced at the shop typed')
    me.press('nf.page.has')
    me.choose('nf.page', 'Counts')
    me.choose('nf.section', 'Heavy things')
    me.press('nf.create')
    me.press('add.other')
    me.tick('other.add-thing.all-things')
    me.press('add.do')
    me.press('add.input')
    me.type('in.label', 'Shop')
    me.type('in.id', 'counts-shop')
    me.choose('in.kind', 'Text')
    me.choose('in.section', 'A new section')
    me.type('in.section.label', 'Priced things')
    me.type('in.section.id', 'counts-prices')
    me.type('in.first', 'Market')
    me.type('in.test', 'Corner')
    me.press('add.do')
    me.press('add.question')
    me.type('q.id', 'prices')
    me.type('q.label', 'Ask for the shop\'s prices')
    me.choose('q.table', 'prices')
    me.choose('q.rows', 'The latest of each key')
    me.press('q.where.add')
    me.choose('q.where.0.column', 'shop')
    me.choose('q.where.0.is', 'Shop (the input)')
    me.tick('q.where.0.unless')
    for c in ('name', 'price'):
        me.tick('q.col.' + c)
    me.press('q.sort.add')
    me.choose('q.sort.0.column', 'name')
    me.tick('q.sort.0.newest')
    me.press('add.do')
    # (the two outputs combined: joined on name, every thing kept, its worth worked out)
    me.press('add.combine')
    me.type('mix.label', 'The things with their prices')
    me.type('mix.id', 'priced')
    me.choose('mix.of.0', 'all-things')
    me.choose('mix.of.1', 'prices')
    me.press('mix.how.join')
    me.choose('mix.on', 'name')
    me.choose('mix.keep', 'every row of all-things')
    me.press('mix.col.add')
    me.type('mix.col.0.name', 'worth')
    me.type('mix.col.0.formula', 'count * price')
    me.shot('prices-combine')
    me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'priced (rows)')
    me.press('c.kind.table')
    me.type('c.label', 'Priced things')
    me.type('c.id', 'counts-priced')
    me.choose('c.section', 'Priced things')
    me.type('c.empty', 'No things to price')
    me.type('c.col.name.label', 'Name')
    me.tick('c.col.day.shown')
    me.type('c.col.count.label', 'Count')
    me.type('c.col.price.label', 'Price')
    me.choose('c.col.price.format', 'money')
    me.type('c.col.worth.label', 'Worth')
    me.choose('c.col.worth.format', 'money')
    me.press('add.do')
    me.press('card.mix:priced')
    me.shot('prices-combine-card')
    # (the verb list holds See, See change and See stay: typed from its first verb, See is the one found)
    me.choose('step.verb', 'Type into')
    steps(me, [('See', 'Priced things (counts-priced)'), ('Type into', 'Shop (counts-shop)'), ('See change', 'Priced things (counts-priced)')])


def make_over(me):
    # -- The things added up by day: a question over the Things page's list, taken --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Tally by day')
    me.type('nf.label', 'The things of the Things page are added up by day')
    me.press('nf.page.has')
    me.choose('nf.page', 'Counts')
    me.choose('nf.section', 'Priced things')
    me.press('nf.create')
    me.press('add.other')
    me.tick('other.add-thing.all-things')
    me.press('add.do')
    me.press('add.combine')
    me.press('mix.kind.over')
    me.type('over.label', 'Add up the things\' counts by day')
    me.type('over.id', 'by-day')
    me.choose('over.of', 'all-things')
    me.press('over.rows.sum')
    me.choose('over.by', 'day')
    me.tick('over.col.count')
    me.press('over.sort.add')
    me.choose('over.sort.0.column', 'count')
    me.shot('counts-over')
    me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'by-day (rows)')
    me.press('c.kind.table')
    me.type('c.label', 'By day')
    me.type('c.id', 'counts-days')
    me.choose('c.section', 'A new section')
    me.type('c.section.label', 'By day')
    me.type('c.section.id', 'counts-by-day')
    me.type('c.empty', 'No things yet')
    me.type('c.col.day.label', 'Day')
    me.type('c.col.count.label', 'Count')
    me.press('add.do')
    me.press('card.mix:by-day')
    me.shot('counts-over-card')
    steps(me, [('See', 'By day (counts-days)')])

    # -- What the notebook keeps, shown on Things: weigh-things' weighed, taken --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Heavy on things')
    me.type('nf.label', 'The heavy things the Counts page found are shown on Things')
    me.press('nf.page.has')
    me.choose('nf.page', 'Things')
    me.choose('nf.section', 'Things')
    me.press('nf.create')
    me.press('add.other')
    me.tick('other.weigh-things.weighed')
    me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'weighed (rows)')
    me.press('c.kind.table')
    me.type('c.label', 'Heavy things')
    me.type('c.id', 'things-heavy')
    me.choose('c.section', 'A new section')
    me.type('c.section.label', 'Heavy things, from Counts')
    me.type('c.section.id', 'things-weighed')
    me.type('c.empty', 'Nothing weighed yet')
    me.type('c.col.name.label', 'Name')
    me.type('c.col.count.label', 'Count')
    me.press('add.do')
    steps(me, [('See', 'Heavy things (things-heavy)')])


def make_shelf(me):
    # -- The Shelf: a new page, its section a grid whose columns Weigh's answer gives; a danger
    # half-width button runs custom code that says a column of its answer once done; a table capped
    # and a column toned, a list laid as a row, a chart titled by a column, and a group shown only
    # while Weigh has answered, holding a toned text and the notice that tells --
    me.press('mode.flow')
    me.press('newflow.' + APP)
    me.type('nf.name', 'Shelf things')
    me.type('nf.label', 'The things on the shelf are shown and weighed')
    me.press('nf.page.new')
    me.type('nf.plabel', 'Shelf')
    me.type('nf.pid', 'shelf')
    me.type('nf.route', '/shelf')
    me.type('nf.slabel', 'On the shelf')
    me.type('nf.sid', 'shelf-grid')
    me.press('nf.create')
    me.press('add.press')
    me.type('btn.label', 'Weigh')
    me.type('btn.id', 'shelf-weigh')
    me.press('btn.look.weight.danger')
    me.press('btn.look.width.half')
    me.shot('shelf-press')
    me.press('add.do')
    me.press('add.question')
    me.type('q.id', 'shelf')
    me.type('q.label', 'Ask for the things on the shelf')
    me.choose('q.table', 'things')
    me.choose('q.rows', 'The latest of each key')
    for c in ('name', 'count'):
        me.tick('q.col.' + c)
    me.press('q.sort.add')
    me.choose('q.sort.0.column', 'id')
    me.type('q.limit', '50')
    me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'shelf')
    me.press('c.kind.table')
    me.type('c.label', 'Shelf')
    me.type('c.id', 'shelf-list')
    me.choose('c.section', 'On the shelf')
    me.type('c.empty', 'Nothing on the shelf')
    for c, label in [('name', 'Name'), ('count', 'Count')]:
        me.type('c.col.%s.label' % c, label)
    me.pick('c.col.count.tone', 'by-sign')
    me.shot('shelf-table')
    me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'shelf')
    me.press('c.kind.list')
    me.type('c.label', 'Names')
    me.type('c.id', 'shelf-names')
    me.choose('c.section', 'On the shelf')
    me.pick('c.column', 'name')
    me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'shelf')
    me.press('c.kind.chart')
    me.type('c.label', 'Counts')
    me.type('c.id', 'shelf-chart')
    me.choose('c.section', 'On the shelf')
    me.press('c.chart.kind.bars')
    me.pick('c.chart.time', 'name')
    me.tick('c.chart.values.count')
    me.pick('c.chart.title', 'name')
    me.shot('shelf-chart')
    me.press('add.do')
    me.press('add.action')
    me.choose('a.press', 'Weigh is pressed')
    me.press('a.kind.custom')
    me.press('a.as.function')
    me.type('a.custom', 'shelf.weighed')
    me.type('a.id', 'weigh')
    me.type('a.label', 'Weigh the shelf')
    me.tick('a.with.shelf')
    me.type('a.gives', 'weight')
    me.choose('a.shape', 'one row')
    me.choose('a.reach', 'to the page')
    me.type('a.columns', 'things, total, said')
    me.press('a.done.how.column')
    me.pick('a.done.column', 'said')
    me.shot('shelf-done')
    me.press('add.do')
    me.press('add.component')
    me.choose('c.reads', 'weight')
    me.press('c.kind.text')
    me.type('c.label', 'Total')
    me.type('c.id', 'shelf-total')
    me.choose('c.section', 'On the shelf')
    me.pick('c.column', 'total')
    me.press('add.do')
    me.press('add.component')
    me.press('c.kind.notice')
    if me.js('(() => { const e = document.querySelector(\'[data-k="c.reads"]\'); return !!(e && [...e.options].some((x) => x.value === "")); })()'):
        me.pick('c.reads', '')
    me.type('c.label', 'Weighed')
    me.type('c.id', 'shelf-told')
    me.choose('c.section', 'On the shelf')
    me.pick('c.while', 'told')
    me.press('add.do')
    steps(me, [('See', 'Shelf (shelf-list)'), ('Press', 'Weigh (shelf-weigh)'), ('See change', 'Total (shelf-total)')])

    # -- A row's own button: Drop, in each row of the shelf; the flow picks the row, then presses it --
    me.press('newflow.' + APP)
    me.type('nf.name', 'Shelf drop')
    me.type('nf.label', 'A row\'s Drop takes its thing off the shelf')
    me.press('nf.page.has')
    me.choose('nf.page', 'Shelf')
    me.choose('nf.section', 'On the shelf')
    me.press('nf.create')
    me.press('add.press')
    me.type('btn.label', 'Drop')
    me.type('btn.id', 'shelf-drop')
    me.press('btn.look.stands.in-rows')
    me.press('add.do')
    me.press('add.action')
    me.choose('a.press', 'Drop is pressed')
    me.press('a.kind.remove')
    me.type('a.label', 'Drop the thing')
    me.type('a.id', 'drop')
    me.press('add.do')
    me.press('card.press:shelf-drop')
    me.shot('shelf-in-rows')
    steps(me, [('Pick', 'Shelf (shelf-list)'), ('Press', 'Drop (shelf-drop)'), ('See change', 'Shelf (shelf-list)')])

    # -- the looks of the elements and of the section, on their panels in Page mode --
    me.press('mode.page')
    for el, picks in [('shelf-list', ['rows.5']), ('shelf-names', ['lays.row']), ('shelf-total', ['lays.labelled', 'tone.up'])]:
        me.press('tree.el.%s.%s' % (APP, el))
        for x in picks:
            me.press('prop.look.' + x)
    me.press_at('[...document.querySelectorAll("#tree li.group")].find((x) => (x.querySelector("code.gid") || {}).textContent === "shelf-grid")', 'the section shelf-grid in the structure')
    me.press('prop.look.lays.grid')
    me.press('prop.look.columns.3')
    # (the grid's columns read from what Weigh gives: its first row's things, the look's 3 till then)
    me.pick('prop.group.across', 'weight')
    me.pick('prop.group.across.column', 'things')
    me.shot('shelf-group')
    # -- a group shown only while the weight has a row: added with + group, the total and the notice
    # moved into it --
    me.press_at('document.querySelector(\'[data-k="tree.page.addgroup"]\')', 'the + group of the page Shelf')
    me.t.ask('Input.insertText', {'text': 'Weighed'})
    me.key('Enter', 'Enter', 13)
    me.settle()
    me.pick('prop.group.while', 'rows')
    me.pick('prop.group.while.of', 'weight')
    me.shot('shelf-group-while')
    for el in ('shelf-total', 'shelf-told'):
        me.press('tree.el.%s.%s' % (APP, el))
        me.pick('props.group', 'shelf-weighed')
    me.press('mode.flow')


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--scratch', required=True, help='the folder the working copy is made in (a new folder in it)')
    p.add_argument('--sample', default=DEFAULT_SAMPLE, help='the kit sample (lory/packages/kit/sample)')
    p.add_argument('--tools', default=os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'design')), help='the design package (lory/packages/design)')
    p.add_argument('--crow', default=os.environ.get('CROW', ''), help='the crow the helper runs the design package with')
    p.add_argument('--drawn', default='', help='the drawn page\'s web folder, for the helper')
    p.add_argument('--shots', default='', help='a folder for a few pictures of the walk')
    a = p.parse_args()
    began = time.time()
    tools, sample = os.path.abspath(a.tools), os.path.abspath(a.sample)
    copy = working_copy(sample, os.path.abspath(a.scratch))
    print('working copy: ' + copy)
    helper, chrome = None, None
    code = 1
    try:
        helper, port = start_helper(copy, a.crow, tools, a.drawn)
        print('helper: http://127.0.0.1:%d/studio/design.html (pid %d)' % (port, helper.pid))
        before = ask(port, '/flow/describe?at=0')
        left = [f['id'] for f in before.get('flows', []) if f['id'] in FLOWS] + [x['id'] for x in before.get('pages', []) if x['id'] == 'things']
        if left:
            raise Failed('the copy still has %s' % left)
        chrome = studio.Chrome(size=(1600, 1000))
        tab = chrome.tab()
        tab.ask('Page.enable')
        tab.ask('Runtime.enable')
        tab.ask('Emulation.setDeviceMetricsOverride', {'width': 1600, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
        tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html' % port})
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
        me = Walker(tab, a.shots)
        me.wait('!!(window.LoryFlow && window.design && window.design.model && document.querySelector(\'[data-k="newflow.%s"]\'))' % APP, 30, 'the Design page')
        building = time.time()
        make_flows(me)
        make_shelf(me)
        # (and who may: a viewer may not see Counts, only an owner removes a thing, set in Who may)
        from designer_grants_walk import set_grants
        set_grants(me)
        me.shot('acts-made')
        print('the page and its flows made in %.1f s: %d presses, %d fields typed, %d choices made' % (time.time() - building, me.presses, me.typed, me.chosen))
        me.press('#save')
        me.wait('document.getElementById("status").textContent.startsWith("saved")', 60, 'Save')
        me.press('build')
        me.wait('(() => { const s = document.querySelector(".fv-said"); return s && /^built in|^Build found|^not built/.test(s.textContent) && !document.querySelector(\'[data-k="build"]\').disabled; })()', 120, 'Build')
        said = me.js('document.querySelector(".fv-said").textContent')
        print('the page said: ' + said)
        for line in tab.said():
            print('  the page logged: ' + line[:300])
        check = me.js('LoryFlow.state.check')
        print('read back (the page\'s self-check after Save, every key): ' + ('the same as written' if not check else '%d differences' % len(check)))
        for c in check:
            print('  ' + c)
        kept = me.js('LoryFlow.state.apps["%s"].flows.filter((f) => f.kept).map((f) => f.o.id)' % APP)
        print('flows kept read-only (beyond the forms): ' + (', '.join(kept) if kept else 'none'))
        theirs = plain(ask(port, '/flow/describe?at=0'))
        # (held to the kit sample with the Shelf written by hand: described, and its Shelf built)
        hand = hand_copy(sample, os.path.abspath(a.scratch))
        print('the Shelf written by hand: ' + hand)
        ran = subprocess.run([a.crow or 'crow', 'run', '-i', 'describe.co', os.path.join(hand, 'design')], cwd=tools, capture_output=True, text=True)
        want_d = plain(json.loads(ran.stdout))
        built = subprocess.run([a.crow or 'crow', 'run', '-i', 'generate.co', os.path.join(hand, 'design'), hand], cwd=tools, capture_output=True, text=True)
        if built.returncode != 0:
            raise Failed('the Shelf written by hand was not built: ' + (built.stdout + built.stderr)[-600:])
        for f in theirs.get('flows', []) + want_d.get('flows', []):
            f.pop('file', None)
        mine_flows = {f['id']: f for f in theirs.get('flows', [])}
        same_flows = True
        for f in want_d.get('flows', []):
            got = mine_flows.get(f['id'])
            for k in f:
                if got is None or got.get(k) != f[k]:
                    same_flows = False
                    print('  flow %s, %s differs:\n    made:   %s\n    sample: %s' % (f['id'], k, json.dumps(got and got.get(k))[:700], json.dumps(f[k])[:700]))
        print('the flows described (with their cards and links): ' + ('the sample\'s own' if same_flows and len(mine_flows) == len(want_d.get('flows', [])) else 'NOT the sample\'s'))
        same_def = theirs == want_d
        print('the whole definition described: ' + ('the sample\'s own' if same_def else 'NOT the sample\'s'))
        if not same_def:
            for k in theirs:
                if k != 'flows' and theirs[k] != want_d.get(k):
                    print('  %s differs:\n    made:   %s\n    sample: %s' % (k, json.dumps(theirs[k])[:700], json.dumps(want_d.get(k))[:700]))
        same_pages = True
        for pg, against, whose in [(x, sample, 'the kit sample') for x in PAGES] + [('shelf', hand, 'the Shelf written by hand')]:
            made_page = os.path.join(copy, 'generated', pg + '.co')
            if not os.path.isfile(made_page):
                raise Failed('Build wrote no generated/%s.co' % pg)
            with open(made_page, 'rb') as f:
                got = f.read()
            with open(os.path.join(against, 'generated', pg + '.co'), 'rb') as f:
                want = f.read()
            if got == want:
                print('PASS: generated/%s.co is byte for byte %s\'s generated/%s.co (%d bytes)' % (pg, whose, pg, len(got)))
            else:
                same_pages = False
                print('FAIL: generated/%s.co differs from %s\'s:' % (pg, whose))
                sys.stdout.writelines(difflib.unified_diff(want.decode('utf-8', 'replace').splitlines(True), got.decode('utf-8', 'replace').splitlines(True), 'hand/generated/%s.co' % pg, 'copy/generated/%s.co' % pg))
        if same_pages:
            code = 0 if not check and same_def and not kept else 1
        print('controls pressed: %d (and %d fields typed into, %d choices made from the keyboard)' % (me.presses, me.typed, me.chosen))
    except (Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
        if chrome:
            try:
                me.shot('acts-failed')
                for line in tab.said():
                    print('  the page logged: ' + line[:300])
            except Exception:
                pass
    finally:
        if chrome:
            chrome.close()
        stop_helper(helper)
        print('took %.1f s; the helper is stopped; the working copy is kept at %s' % (time.time() - began, copy))
    return code


if __name__ == '__main__':
    sys.exit(main())
