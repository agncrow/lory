"""The designer's walk of names: a thing given another id, or made another
kind of thing, leaves nothing behind that names or says the old one.

    python3 -I tests/designer_names_walk.py --scratch FOLDER [--crow CROW] [--shots FOLDER]

1. A working copy of the kit sample's definition is made in a new folder
   under FOLDER (one flow made to start after another, a journey of three
   flows added, and a few comments in the files), with a second app of
   another id beside it; a helper of its own is started on both and the
   Design page opened in a headless Chrome.
2. COMMENTS: one thing of a flow changed, taken out or moved changes its own
   lines and no other's, and so does each value of each flow, changed in
   turn, and one the tests enter, whether they stand under `inputs:` or
   alone, one the reader says nothing of staying where it is; a comment
   stands with what is under it.
3. ELEMENTS: a dialog, a switch a timer runs on, a table whose row is picked
   and an input are each given another id in Details. The flows, their steps
   and what the tests enter follow, the numbered parts of the dialog with it;
   an id that is no id, or is another thing's, is not taken and is said.
4. OUTPUTS: a question's id changed in the flow view is followed by the flows
   that take its output from there and those of its page that ask it again,
   and by no other flow that has an output of that name. An output is not
   given the id of another one of its flow, and that is said.
5. FLOWS: a flow given another name is followed by the flow that starts after
   it and by the journey. Each time, the reader finds nothing wrong after
   Save, and nothing of the design says the old id.
6. KINDS: custom code made a write, a write made custom code, a dialog's
   action made a change, a question made custom code and back: the file says
   the new kind alone. Custom code set to run on a dialog's button is run by
   it, and gives an output no more once it is told to.
7. TAKEN OUT: an input goes with its element and with the choices a flow shows
   in it; a flow goes with the dialogs and the drawers it opens, and with what
   the tests enter in them.
8. IN THE PAGE: a flow's form of an element is read again once Details has
   changed it. A name that makes no id, or one in use, is said where it was
   asked for, and what is typed there outlives a drawing. A button pressed by
   the keyboard keeps the focus once the page is drawn. Drawn light, the
   structure's line of the page open can be read. A tab is not taken
   off with what is on it. What the browser checker finds of a page is kept
   for that page. A flow opened from the Data page is that app's. A key's
   column taken out of a copied table leaves its import's key too. A new
   table's id starts with a letter, and one renamed may have a dash in it.
9. The helper and Chrome are stopped; the copy is kept, and its place said.

Standard library only; the browser is driven through studio.py's Chrome and Tab.
"""
import argparse
import difflib
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
sys.path.insert(0, STUDIO)
sys.path.insert(0, HERE)
import studio  # noqa: E402
from designer_walk import Failed, start_helper, stop_helper  # noqa: E402
from designer_project_walk import Checks  # noqa: E402
from designer_saving_walk import APP, DEFAULT_SAMPLE, OPENED, Saver, working_copy  # noqa: E402

JOURNEY = '''# The things counted, then added up by day, then weighed.
journey:
  id: count-and-weigh
  label: The things are counted and weighed
  flows:
    - count-things       # Counts: Count pressed
    - tally-by-day       # Counts: the days
    - weigh-things
'''
# (the second app: the first with another id, whose flows have the same ids)
OTHER = 'other-sample'


def made_ready(copy, other):
    def change(file, *swaps):
        text = studio.read(file)
        for old, new in swaps:
            if text.count(old) != 1:
                raise Failed('the sample is not as this walk knows it: %s has %d times %r' % (file, text.count(old), old))
            text = text.replace(old, new)
        with open(file, 'w', encoding='utf-8') as f:
            f.write(text)

    at = os.path.join(copy, 'design')
    os.makedirs(os.path.join(at, 'journeys'))
    with open(os.path.join(at, 'journeys', 'count-and-weigh.yaml'), 'w', encoding='utf-8') as f:
        f.write(JOURNEY)
    change(os.path.join(at, 'flows', 'weigh-things.yaml'), ('  page: counts\n', '  page: counts\n  after: count-things\n'))
    change(os.path.join(at, 'flows', 'price-things.yaml'),
           ('  label: The things are priced at the shop typed\n', '  label: The things are priced at the shop typed   # said in the journey\n'),
           ('  asks:\n    - id: prices\n', '  # what is asked: the prices first\n  asks:\n    # (the shop typed)\n    - id: prices\n'),
           ('      runs: live\n    - id: priced\n', '      runs: live\n\n    # the two of them together\n    - id: priced\n'),
           ('    - { id: prices, shape: rows, reach: flow }\n    - { id: priced, shape: rows, reach: flow }\n', '    - { id: prices, shape: rows, reach: flow }   # for priced alone\n    # shown\n    - { id: priced, shape: rows, reach: flow }\n'))
    # (a column written the other way round, as a hand may)
    change(os.path.join(at, 'flows', 'list-things.yaml'), ('{ column: day, label: Day }', '{ label: Day, column: day }'))
    # (with it an entry no element has, of which the reader says nothing)
    change(os.path.join(at, 'samples', 'inputs.yaml'), ("  things-recount-dialog-1: 2\n", "  # (for a page still to be made)\n  shelf-name: 'Oak'   # as typed\n  # (what is left, asked in a dialog)\n  things-recount-dialog-1: 2   # of the row picked\n"))
    change(os.path.join(other, 'design', 'app.yaml'), ('  id: kit-sample\n', '  id: %s\n' % OTHER))
    # (the second app's stand alone in their file, not under `inputs:`, which the reader takes too)
    entered = os.path.join(other, 'design', 'samples', 'inputs.yaml')
    alone = studio.read(entered).replace('inputs:\n', '').replace('\n  ', '\n')
    with open(entered, 'w', encoding='utf-8') as f:
        f.write(alone)


class Namer(Saver):
    """A person who gives things other names, and what the design's files then say."""

    def rename(self, page, was, now):
        """An element's id typed in its details."""
        self.element(page, was)
        self.type('props.id', now)
        self.settle()

    def rename_label(self, page, id_, now):
        """An element's label typed in its details."""
        self.element(page, id_)
        self.type('props.label', now)
        self.settle()

    first = ()

    def told(self):
        """What the page says is wrong that it did not say at first (that the shell of the two apps is not here)."""
        return [x for x in self.js('[...document.querySelectorAll("#problems li")].map((e) => e.textContent)') if x not in self.first]

    def saved(self, what):
        """Save, and whether the reader then finds nothing wrong: (it does not, the words of the check)."""
        self.save()
        told = self.told()
        return not told and not self.to_save(), '%s: the reader finds nothing wrong (%s%s)' % (what, self.status(), ''.join('; ' + x[:130] for x in told[:3]))

    def text(self, file):
        """A file as Save would write it now."""
        return self.js('text_of(design.model.apps.find((a) => a.id === %s), %s)' % (json.dumps(APP), json.dumps(file)))

    def saying(self, word):
        """Each file of the design that says a word (as an id is said, not a longer one)."""
        out, top = [], os.path.join(self.copy, 'design')
        for folder, _, files in os.walk(top):
            for f in files:
                if '.removed' not in folder and f.endswith('.yaml') and re.search(r'(?<![\w-])%s(?![\w-])' % re.escape(word), re.sub(r'(?m)^\s*#.*$', '', studio.read(os.path.join(folder, f)))):
                    out.append(os.path.relpath(os.path.join(folder, f), top))
        return sorted(out)

    def model(self, flow):
        return self.js('LoryFlow.state.apps[%s].flows.find((f) => f.o.id === %s).o' % (json.dumps(APP), json.dumps(flow)))


def differs(want, got):
    d = [x for x in difflib.unified_diff(want.split('\n'), got.split('\n'), 'wanted', 'got', n=0, lineterm='') if not x.startswith('@@')][2:]
    return ': ' + ' | '.join(x[:90] for x in d[:6]) if d else ''


# (each value of each flow of the app APP changed in turn, and put back: how many, and those after
# which more than one line of the flow's file is another)
EACH = r'''((id) => {
  const app = design.model.apps.find((a) => a.id === id), bad = [];
  const others = (a, b) => { const left = new Map(); for (const l of a) left.set(l, (left.get(l) || 0) + 1); return b.filter((l) => { const k = left.get(l) || 0; if (k) left.set(l, k - 1); return !k; }); };
  let n = 0;
  for (const fl of LoryFlow.state.apps[id].flows.filter((f) => !f.kept)) {
    const was = text_of(app, fl.file).split('\n');
    (function each(x, path) {
      for (const k of Object.keys(x)) {
        const v = x[k];
        if (v !== null && typeof v === 'object') { each(v, path.concat(k)); continue; }
        if (!path.length && (k === 'id' || k === 'page')) continue;
        x[k] = typeof v === 'number' ? v + 1 : typeof v === 'boolean' ? !v : 'another';
        const now = text_of(app, fl.file).split('\n');
        if (others(was, now).length > 1 || others(now, was).length > 1) bad.push(fl.file + ' ' + path.concat(k).join('.'));
        x[k] = v; n++;
      }
    })(fl.o, []);
  }
  return { n, bad };
})'''


def comments(me, ck):
    file, was = 'flows/price-things.yaml', me.on_disk('flows/price-things.yaml')
    ck.that(me.text(file) == was, 'a flow not changed is written as it was%s' % differs(was, me.text(file)))

    def after(what, code, *swaps):
        """The flow's model changed by CODE (of `o`), and its file then: as it was, but for SWAPS."""
        want = was
        for old, new in swaps:
            if want.count(old) != 1:
                raise Failed('the walk: %r is %d times in %s' % (old, want.count(old), file))
            want = want.replace(old, new)
        got = me.js('''(() => { const A = LoryFlow.state.apps[%s], fl = A.flows.find((f) => f.file === %s), kept = JSON.stringify(fl.o);
          ((o) => { %s })(fl.o);
          try { return text_of(design.model.apps.find((a) => a.id === %s), fl.file); } finally { fl.o = JSON.parse(kept); } })()''' % (json.dumps(APP), json.dumps(file), code, json.dumps(APP)))
        ck.that(got == want, '%s changes its own lines alone%s' % (what, differs(want, got)))

    priced = was[was.index('    - id: priced\n'):was.index('  gives:\n')]
    prices = was[was.index('    # (the shop typed)\n'):was.index('\n    # the two of them together\n')]
    after('a flow\'s sentence', 'o.label = "Priced"', ('  label: The things are priced at the shop typed   # said', '  label: Priced   # said'))
    after('a question\'s words', 'o.asks[0].label = "Ask"', ('label: Ask for the shop\'s prices', 'label: Ask'))
    after('an output\'s reach', 'o.gives[0].reach = "page"', ('- { id: prices, shape: rows, reach: flow }', '- { id: prices, shape: rows, reach: page }'))
    after('a question taken out', 'o.asks.splice(1, 1)', ('\n    # the two of them together\n' + priced, ''))
    # (the words above the first stand under `asks:`, and stay there)
    top = '    # (the shop typed)\n'
    after('the questions in another order', 'o.asks.reverse()', (prices + '\n    # the two of them together\n' + priced, top + '\n    # the two of them together\n' + priced + prices[len(top):]))
    after('a part taken out', 'o.asks = []', ('  # what is asked: the prices first\n  asks:\n' + prices + '\n    # the two of them together\n' + priced, ''))
    each = me.js('%s(%s)' % (EACH, json.dumps(APP)))
    ck.that(each['n'] > 400 and not each['bad'], 'each of %d values of the flows, changed in turn, changes its own line alone (%s)' % (each['n'], '; '.join(each['bad'][:4]) or 'none another'))
    # (the second app's entries stand alone in their file; the first's hold one the reader says nothing of)
    for app, what in [(APP, 'a value the tests enter'), (OTHER, 'one of a file that holds nothing else')]:
        entered = me.js('design.texts[design.model.apps.find((a) => a.id === %s).at]["samples/inputs.yaml"]' % json.dumps(app))
        got = me.js('''(() => { const A = LoryFlow.state.apps[%s], was = A.inputs["things-recount-dialog-1"]; A.inputs["things-recount-dialog-1"] = 3;
          try { return text_of(design.model.apps.find((a) => a.id === %s), "samples/inputs.yaml"); } finally { A.inputs["things-recount-dialog-1"] = was; } })()''' % (json.dumps(app), json.dumps(app)))
        ck.that(got == entered.replace('dialog-1: 2', 'dialog-1: 3'), '%s changes its own line alone%s' % (what, differs(entered.replace('dialog-1: 2', 'dialog-1: 3'), got)))
    after('a new one', 'o.gives.push({ id: "more", shape: "rows", reach: "flow" })', ('    - { id: priced, shape: rows, reach: flow }\n', '    - { id: priced, shape: rows, reach: flow }\n    - { id: more, shape: rows, reach: flow }\n'))


def elements(me, ck):
    inputs = me.on_disk('samples/inputs.yaml')
    # (the row each is said by elsewhere: a dialog's parts are numbered after it)
    for page, was, now in [('things', 'things-recount-dialog', 'things-left'), ('clock', 'clock-on', 'clock-runs'), ('things', 'things-list', 'things-rows'), ('counts', 'counts-shop', 'counts-at')]:
        me.rename(page, was, now)
        ck.that(*me.saved('the element %s made %s' % (was, now)))
        left = me.saying(was) + (me.saying(was + '-1') if was.endswith('dialog') else [])
        ck.that(not left, '%s: nothing says the old id (%s)' % (was, ', '.join(left) or 'no file'))
    wanted = inputs.replace('things-recount-dialog-1', 'things-left-1').replace('clock-on', 'clock-runs').replace('things-list', 'things-rows').replace('counts-shop', 'counts-at')
    ck.that(me.on_disk('samples/inputs.yaml') == wanted, 'what the tests enter is as it was but for the four ids%s' % differs(wanted, me.on_disk('samples/inputs.yaml')))
    for typed, why in [('a thing', 'a letter, then letters'), ('2-things', 'a letter, then letters'), ('things-name', 'used already')]:
        me.rename('things', 'things-add', typed)
        said = me.js('(document.querySelector(\'[data-k="prop.id.said"]\') || {}).textContent || ""')
        ck.that('things-add' in said and why in said, 'the id %r is not taken, and why is said (%s)' % (typed, said))
        ck.that(me.js('design.ix.by.has("%s.things-add")' % APP) and typed not in me.text('flows/add-thing.yaml').replace('things-name', '', 5 if typed == 'things-name' else 0), 'and nothing follows it')
    me.save()


def outputs(me, ck):
    me.flow('add-thing')
    me.press('card.ask:all-things')
    me.wait('!!document.querySelector(\'[data-k="q.id"]\')', 20, 'the question\'s panel')
    me.type('q.id', 'every-thing')
    me.settle()
    ck.that(*me.saved('the output all-things made every-thing'))
    ck.that(not me.saying('all-things'), 'and nothing says all-things (%s)' % (', '.join(me.saying('all-things')) or 'no file'))
    # (an output of the same name in a flow of another page is another output)
    me.flow('list-things')
    me.press('card.ask:things')
    me.wait('!!document.querySelector(\'[data-k="q.id"]\')', 20, 'the question\'s panel')
    me.type('q.id', 'heavy')
    me.settle()
    weigh = me.on_disk('flows/weigh-things.yaml')
    me.type('q.id', 'looked-at')
    ck.that(*me.saved('the output things made heavy and then looked-at'))
    ck.that(me.on_disk('flows/weigh-things.yaml') == weigh, 'another flow\'s output heavy keeps its name')
    me.flow('price-things')
    me.press('card.out:prices')
    me.type('out.id', 'priced')
    said = me.js('[...document.querySelectorAll(".fv-panel .fv-fault")].map((e) => e.textContent).join("")')
    ck.that('gives priced already' in said and [g['id'] for g in me.model('price-things')['gives']] == ['prices', 'priced'], 'an output is not given another one\'s id, and why is said (%s)' % said)
    me.type('out.id', 'prices')


def flows(me, ck):
    me.flow('count-things')
    me.press('flow.about')
    me.type('fa.name', 'Count them all')
    me.press('fa.keep')
    ck.that(*me.saved('the flow count-things made count-them-all'))
    ck.that('  after: count-them-all\n' in me.on_disk('flows/weigh-things.yaml'), 'the flow that starts after it names it so')
    ck.that(me.on_disk('journeys/count-and-weigh.yaml') == JOURNEY.replace('count-things ', 'count-them-all '), 'and so does the journey, the rest of its file as it was')


def kinds(me, ck):
    # (what the file says of an action or a question, by its keys)
    def keys(flow, part, id_):
        return [set(x) for x in me.model(flow)[part] if x['id'] == id_][0]

    of_custom, of_write, of_layer = {'custom', 'as', 'with', 'gives'}, {'write', 'change', 'columns'}, {'dialog', 'shows', 'asks', 'buttons'}
    me.flow('count-them-all')
    me.press('card.do:count')
    me.press('a.kind.write')
    me.choose('a.table', 'things')
    me.choose('a.col.id', 'numbered next')
    me.choose('a.col.name', 'a fixed value…')
    me.type('a.col.name.value', 'Counted')
    me.settle()
    now = keys('count-them-all', 'does', 'count')
    ck.that('write' in now and not now & of_custom, 'custom code made a write says only what a write does (%s)' % ', '.join(sorted(now)))
    ck.that(not me.model('count-them-all').get('gives'), 'and its flow gives its output no more')
    me.press('a.kind.custom')
    me.type('a.custom', 'counting.counted')
    me.settle()
    now = keys('count-them-all', 'does', 'count')
    ck.that('custom' in now and not now & of_write, 'a write made custom code says only what custom code does (%s)' % ', '.join(sorted(now)))
    me.flow('recount-thing')
    me.press('card.do:ask-count')
    me.press('a.kind.change')
    me.choose('a.table', 'things')
    me.choose('a.col.count', 'a fixed value…')
    me.type('a.col.count.value', '3')
    me.settle()
    now = keys('recount-thing', 'does', 'ask-count')
    ck.that('change' in now and not now & of_layer, 'a dialog\'s action made a change says only what a change does (%s)' % ', '.join(sorted(now)))
    me.flow('list-things')
    me.press('card.ask:looked-at')
    me.press('q.by.code')
    me.type('q.custom', 'counting.counted')
    me.settle()
    now = keys('list-things', 'asks', 'looked-at')
    ck.that('custom' in now and 'query' not in now, 'a question made custom code says no query (%s)' % ', '.join(sorted(now)))
    me.press('q.by.query')
    me.settle()
    now = keys('list-things', 'asks', 'looked-at')
    ck.that('query' in now and not now & {'custom', 'with'}, 'and a query again, no custom code (%s)' % ', '.join(sorted(now)))


def run_by_a_button(me, ck):
    me.flow('recount-thing')
    me.press('add.action')
    me.press('a.kind.custom')
    me.type('a.custom', 'counting.counted')
    me.choose('a.press', 'Cancel is pressed, in How many are left?')
    me.settle()
    me.press('add.do')
    made = [x for x in me.model('recount-thing')['does'] if x.get('custom') == 'counting.counted']
    then = [b['then'] for x in me.model('recount-thing')['does'] for b in x.get('buttons', [])]
    ck.that(len(made) == 1 and made[0]['id'] in then, 'custom code set to run on a dialog\'s button is what the button does next (%s)' % ', '.join(then))


def taken_out(me, ck):
    """(of the second app, whose flows are as they were made)"""
    def flow(id_):
        me.page_mode()
        me.press_at('[...document.querySelectorAll(%s)].pop()' % json.dumps('[data-k="flow.%s"]' % id_), 'the flow ' + id_)
        if me.js('LoryFlow.state.mode === "page"'):
            me.press('mode.flow')
        if me.js('LoryFlow.state.open') != OTHER + '::' + id_:
            raise Failed('the flow %s of %s is not open' % (id_, OTHER))

    def says(file):
        return me.js('text_of(design.model.apps[1], %s)' % json.dumps(file))

    flow('parts-inputs')
    me.press('card.in:parts-side')
    me.press('remove')
    me.press('remove.yes')
    ck.that('parts-side' not in says('pages/parts.yaml') and 'element: parts-side' not in says('flows/parts-inputs.yaml'), 'an input taken out goes with its element and the choices shown in it')
    flow('recount-thing')
    me.press('flow.remove')
    me.press('flow.remove.yes')
    ck.that('things-recount-dialog' not in says('pages/things.yaml'), 'a flow taken out goes with the dialog it opens')
    ck.that('things-recount-dialog-1' not in says('samples/inputs.yaml') and 'things-list' in says('samples/inputs.yaml'), 'and with what the tests enter in it, and no more')


def form_read_again(me, ck):
    label = 'design.model.apps[0].pages.find((p) => p.id === "things").body.elements.find((e) => e.id === "things-name").label'
    me.page_mode()  # (its list holds every app's flows, the first app's first)
    me.flow('add-thing')
    me.press('card.in:things-name')
    if me.js('LoryFlow.state.open') != APP + '::add-thing':
        raise Failed('the flow add-thing of %s is not open' % APP)
    me.rename_label('things', 'things-name', 'What it is called')
    me.press('mode.flow')
    if not me.js('!!document.querySelector(\'[data-k="in.label"]\')'):
        me.press('card.in:things-name')
    me.type('in.test', 'Lamp two')
    me.settle()
    ck.that(me.js(label) == 'What it is called', 'a label changed in Details is not put back by the form its flow held of it (%s)' % me.js(label))


def asked_names(me, ck):
    def ask(find, what, words):
        me.press_at(find, what)
        me.wait('!!document.querySelector("#tree li.ask input")', 10, 'the name asked for')
        me.t.ask('Input.insertText', {'text': words})

    me.page_mode()
    add_page = '[...document.querySelectorAll("#tree .plus")].find((b) => (b.title || "").startsWith("Add a page to"))'
    pages = me.js('design.model.apps[0].pages.length')
    for words, why in [('Clock', 'another name'), ('株価', 'a letter a to z')]:
        ask(add_page, 'the + that adds a page', words)
        me.key('Enter', 'Enter', 13, text='\r')
        me.settle()
        said = me.js('(document.querySelector("#tree li.ask") || {}).textContent || ""')
        ck.that(why in said and me.js('design.model.apps[0].pages.length') == pages, 'a page cannot be named %s, and why is said (%s)' % (words, said))
        ck.that(me.js('(document.querySelector("#tree li.ask input") || {}).value') == words, 'what was typed stays to be mended')
        me.key('Escape', 'Escape', 27)
        me.settle()
    ask(add_page, 'the + that adds a page', 'Half a na')
    me.js('draw()')
    me.settle()
    me.t.ask('Input.insertText', {'text': 'me'})
    ck.that(me.js('(document.querySelector("#tree li.ask input") || {}).value') == 'Half a name', 'a name half typed outlives a drawing of the page (%s)' % me.js('(document.querySelector("#tree li.ask input") || {}).value'))
    # (and a drawing takes nobody out of the field written in)
    me.press('tree.page.%s.clock' % APP)
    me.press('props.label')
    me.js('draw()')
    me.settle()
    ck.that(me.js('(document.activeElement.dataset || {}).k') == 'props.label', 'the field written in keeps the focus (%s)' % me.js('(document.activeElement.dataset || {}).k || document.activeElement.tagName'))
    if me.js('!!document.querySelector("#tree li.ask input")'):
        me.js('document.querySelector("#tree li.ask input").focus()')
        me.key('Escape', 'Escape', 27)
    me.settle()


def by_the_keyboard(me, ck):
    def pressed(find, what):
        me.js('(%s).focus()' % find)
        me.key('Enter', 'Enter', 13, text='\r')
        me.settle()
        return me.js('(() => { const e = document.activeElement; return e.dataset.k || (e === document.body ? "nothing" : e.textContent); })()')

    me.page_mode()
    me.element('things', 'things-count')
    later = '[...document.querySelectorAll("#props button")].find((b) => b.textContent === "Later")'
    got = pressed(later, 'Later')
    ck.that(got == 'Later', 'Later pressed by Enter keeps the focus (%s)' % got)
    me.press('tree.page.%s.things' % APP)
    got = pressed('document.querySelector(\'[data-k="prop.page.addtab"]\')', 'Add a tab')
    me.wait('(document.activeElement.dataset || {}).k === "tree.ask"', 10, 'the name of a tab asked for, in hand')
    me.key('Escape', 'Escape', 27)
    me.settle()
    behind = me.js('(() => { const b = document.body, was = b.dataset.theme, of = (e) => getComputedStyle(e).backgroundColor; b.dataset.theme = "light"; const got = [of(document.querySelector("#tree li.page.on")), of(b)]; if (was) b.dataset.theme = was; else delete b.dataset.theme; return got; })()')
    ck.that(behind[0] == behind[1], 'drawn light, the line of the page open is light as the rest (%s on %s)' % tuple(behind))
    ck.that(me.js('document.activeElement.getAttribute("role")') == 'treeitem', 'a name let go by Escape leaves the focus in the structure (%s)' % me.js('document.activeElement.tagName'))
    me.flow('add-thing')
    got = pressed('document.querySelector(\'[data-k="card.in:things-name"]\')', 'a card')
    ck.that(got == 'card.in:things-name' and me.js('LoryFlow.state.sel') == 'in:things-name', 'a card pressed by Enter is picked and keeps the focus (%s)' % got)
    me.page_mode()


def tabs(me, ck):
    me.press('tree.page.%s.clock' % APP)
    me.press('prop.page.addtab')
    me.wait('!!document.querySelector("#tree li.ask input")', 10, 'the new tab\'s name')
    me.t.ask('Input.insertText', {'text': 'More'})
    me.key('Enter', 'Enter', 13, text='\r')
    me.settle()
    me.js('add_element("text")')
    # (the tab's own card, its one element no longer picked)
    me.js('st.sel = ""; draw()')
    me.settle()
    held = 'design.model.apps[0].pages.find((p) => p.id === "clock").body.tabs[0]'
    remove = '[...document.querySelectorAll("#props button")].find((b) => b.textContent === "Remove the tab")'
    said = me.js('(document.querySelector(\'[data-k="prop.tab.remove.said"]\') || {}).textContent || ""')
    ck.that(me.js(remove + '.disabled') and '1 element' in said, 'a tab that holds an element is not taken off, and why is said (%s)' % said)
    me.js(held + '.elements.pop(); draw()')
    me.settle()
    me.press_at(remove, 'Remove the tab')
    ck.that(me.js('!(design.model.apps[0].pages.find((p) => p.id === "clock").body.tabs || []).length'), 'an empty one is')


def checked_page(me, ck):
    said = {'faults': [{'surface': 'web', 'at': 'clock-runs', 'kind': 'gap', 'says': 'stands too low'}], 'checked': ['web'], 'seconds': 1}
    me.press('tree.page.%s.clock' % APP)
    me.js('gate.answering = [/flow.conform/, %s]; gate.hold(/flow.conform/); void check_page()' % json.dumps(said))
    me.wait('gate.caught', 20, 'the check')
    me.press('tree.page.%s.looks' % APP)
    me.js('gate.release()')
    me.quiet()
    got = me.js('Object.keys(design.checked)')
    ck.that(got == [APP + '::clock'], 'what the checker finds of a page is kept for that page (%s)' % ', '.join(got))
    me.js('gate.answering = null')


def data_page(me, ck):
    def named(k, words):
        me.press(k)
        me.key('a', 'KeyA', 65, mods=4, commands=['selectAll'])
        me.t.ask('Input.insertText', {'text': words})
        me.key('Enter', 'Enter', 13, text='\r')
        me.settle()

    me.press('#data')
    me.choose('dp.app', me.js('design.model.apps[1].name || design.model.apps[1].id')) if me.js('design.model.apps[0].name !== design.model.apps[1].name') else me.pick('dp.app', OTHER)
    me.press('dp.table.prices')
    me.press('dp.link.read.price-things')
    me.settle()
    ck.that(me.js('LoryFlow.state.open') == OTHER + '::price-things', 'a flow opened from the Data page is of the app shown there (%s)' % me.js('LoryFlow.state.open'))
    me.press('#data')
    if me.js('LoryData.state.app') != APP:
        me.pick('dp.app', APP)
    me.press('dp.table.stock')
    me.press('dp.col.0.remove')
    got = me.js('(() => { const v = LoryData.state.edits[%s].value; return [v.tables.find((t) => t.id === "stock").key, v.imports.find((m) => m.into === "stock").key]; })()' % json.dumps(APP))
    ck.that(got[0] == got[1], 'the key\'s column taken out of a copied table: its import writes by the same key (%s, %s)' % tuple(got))
    me.press('dp.new-table')
    me.settle()
    named('dp.new-name', '2024-sales')
    said = me.js('document.querySelector("#datapage .dp-list .fv-said.bad") ? document.querySelector("#datapage .dp-list .fv-said.bad").textContent : ""')
    ck.that('starts with a letter' in said and me.js('document.querySelector("[data-k=\\"dp.new-name\\"]").value') == '2024-sales', 'a table whose id starts with a digit is not made, and why is said (%s)' % said)
    named('dp.new-name', 'sales')
    me.press('dp.rename')
    named('dp.rename.name', 'heavy-sales')
    ck.that(me.js('LoryData.state.edits[%s].value.tables.some((t) => t.id === "heavy-sales")' % json.dumps(APP)), 'a table is renamed heavy-sales, as heavy-things is called')
    me.press('#data')


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--scratch', required=True, help='the folder the working copies are made in (a new folder in it)')
    p.add_argument('--sample', default=DEFAULT_SAMPLE, help='the kit sample (lory/packages/kit/sample)')
    p.add_argument('--tools', default=os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'design')), help='the design package (lory/packages/design)')
    p.add_argument('--crow', default=os.environ.get('CROW', ''), help='the crow the helper runs the design package with')
    p.add_argument('--drawn', default='', help='the drawn page\'s web folder, for the helper')
    p.add_argument('--shots', default='', help='a folder for a few pictures of the walk')
    a = p.parse_args()
    began = time.time()
    copy, other = [working_copy(os.path.abspath(a.sample), os.path.abspath(a.scratch), 'designer-names-walk-') for _ in range(2)]
    print('working copy: ' + copy)
    helper, chrome, tab, me = None, None, None, None
    ck = Checks()
    code = 1
    try:
        made_ready(copy, other)
        helper, port = start_helper(copy, a.crow, os.path.abspath(a.tools), a.drawn, [other])
        print('helper: http://127.0.0.1:%d/studio/design.html (pid %d)' % (port, helper.pid))
        chrome = studio.Chrome(size=(1600, 1000))
        tab = chrome.tab()
        tab.ask('Page.enable')
        tab.ask('Runtime.enable')
        tab.ask('Emulation.setDeviceMetricsOverride', {'width': 1600, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
        me = Namer(tab, a.shots)
        tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html' % port})
        me.wait('document.readyState === "complete" && ' + OPENED, 180, 'the design')
        me.begin(copy)
        me.first = me.told()
        for name, part in [('comments', comments), ('elements', elements), ('outputs', outputs), ('flows', flows), ('run by a button', run_by_a_button), ('kinds', kinds), ('taken out', taken_out), ('a form held', form_read_again), ('names asked for', asked_names), ('by the keyboard', by_the_keyboard),
                           ('tabs', tabs), ('checked', checked_page), ('the Data page', data_page)]:
            try:
                part(me, ck)
            except (Failed, studio.Refused) as e:
                ck.that(False, '%s: %s' % (name, e))
                me.shot('names-' + name.replace(' ', '-'))
                for line in tab.said():
                    print('  the page logged: ' + line[:300])
                me.js('window.gate && gate.release()')
        code = 0 if not ck.bad else 1
        print('%d checks failed; controls pressed: %d' % (ck.bad, me.presses))
    except (Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
        if me:
            try:
                me.shot('names-failed')
                for line in tab.said():
                    print('  the page logged: ' + line[:300])
            except Exception:
                pass
    finally:
        if chrome:
            chrome.close()
        stop_helper(helper)
        print('took %.1f s; the helper is stopped; the working copies are kept at %s and %s' % (time.time() - began, copy, other))
    return code


if __name__ == '__main__':
    sys.exit(main())
