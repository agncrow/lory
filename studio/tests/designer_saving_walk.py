"""The designer's saving walk: what Save writes is what the page holds, and
nothing on disk that the page has not read is written over unseen.

    python3 -I tests/designer_saving_walk.py --scratch FOLDER [--crow CROW] [--shots FOLDER]

1. A working copy of the kit sample's definition is made in a new folder
   under FOLDER, a helper of its own started on it and the Design page opened
   in a headless Chrome.
2. What is changed while its file is being written is still to be saved: a
   page's element, a flow's question, a table's column and an import's query
   are each changed twice, the second time while Save's ask is held (the
   page's `fetch` is wrapped, so one ask can be held, or answered with a
   fault). The page then says one file is changed, the next Save writes it,
   and the reader is not said to have read the file otherwise.
3. A page removed and made again under its name before a Save, and a flow
   renamed with another made under its old name, are both on disk after it,
   and what stood there is in the design's .removed/.
4. A file another hand changed since the page read it (a page, data.yaml, a
   query), and one that stands where a new page's would, is not written over:
   nothing is saved and the status says which file; the next Save writes the
   page's own and keeps the other in .removed/. Nor is it while a file of the
   design that is no text keeps the helper from telling what stands there.
5. A file that cannot be written does not keep the others from being saved,
   and stays to be saved itself.
6. An import's query that is no queries/NAME.sql is said, and is no file to
   save. A new project is not made over unsaved work, which reading every
   design again would drop.
7. A column taken out of a table and saved, the reader's answer held: the
   table is shown as it was saved, not as the reader said it before, so what
   is done to a column by its place is done to that one.
8. The page opened again on a data.yaml that a hand broke: a table is added
   and saved twice, and the broken file stands as it was. A design with a
   file that is no text: the status says it is not read.
9. The helper stopped and started again on another project while the page
   stands open with work not saved: Save writes nothing there and says so, and
   writes the page's own once its project is open again, wherever in the list.
10. A copy of the project opened beside it, whose application has the same id,
   is said and not shown: a flow changed and saved is the project's own, and
   the copy stands as it was.
11. The page opened with `?helper=` asks the helper it names where that is
   one of this machine, and never another's, whose answers it would show and
   frame as its own helper's.
12. The helper and Chrome are stopped; the copy is kept, and its place said.

Standard library only; the browser is driven through studio.py's Chrome and Tab.
"""
import argparse
import http.server
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
sys.path.insert(0, STUDIO)
sys.path.insert(0, HERE)
import studio  # noqa: E402
import designer_walk  # noqa: E402
from designer_walk import Failed, start_helper, stop_helper  # noqa: E402
from designer_acts_walk import Walker  # noqa: E402
from designer_project_walk import Checks  # noqa: E402

DEFAULT_SAMPLE = os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'kit', 'sample'))
APP = 'kit-sample'
QUERY = 'queries/stock.sql'  # (what the sample's import of its stock reads)
# (one ask of the page held until it is let go, or answered with a fault or with words of the
# walk's own; and how many are under way, so the walk knows when the page has done with its asks)
GATE = '''(() => {
  const was = window.fetch, g = window.gate = { asks: 0, last: 0, caught: false, held: null, failing: null, answering: null };
  let open = null, shut = null;
  g.hold = (re) => { g.held = re; g.caught = false; shut = new Promise((ok) => { open = ok; }); };
  g.release = () => { g.held = null; if (open) open(); open = null; };
  window.fetch = async (u, o) => {
    const words = String(u) + ' ' + ((o && o.body) || '');
    g.asks += 1;
    try {
      if (g.held && g.held.test(words)) { g.caught = true; await shut; }
      if (g.failing && g.failing.test(words)) return new Response('the disk is full', { status: 500 });
      if (g.answering && g.answering[0].test(words)) return new Response(JSON.stringify(g.answering[1]), { headers: { 'Content-Type': 'application/json' } });
      return await was(u, o);
    } finally { g.asks -= 1; g.last = Date.now(); }
  };
})()'''
OPENED = '!!(window.LoryFlow && window.design && window.design.model && document.querySelector(\'[data-k="flow.add-thing"]\'))'


def working_copy(sample, scratch, prefix='designer-saving-walk-'):
    into = tempfile.mkdtemp(prefix=prefix, dir=scratch)
    copy = os.path.join(into, 'sample')
    os.makedirs(copy)
    for name in sorted(os.listdir(sample)):
        if name in ('generated', 'scheduled', 'schedules.json', 'myna_data', '.crow', '.crow_build', '.preview.log', 'data'):
            continue
        subprocess.run(['cp', '-R', '-P', os.path.join(sample, name), copy + '/'], check=True)
    return copy


class Saver(Walker):
    """A person who saves, and the design's files as they are on disk."""

    def begin(self, copy):
        self.copy = copy
        self.js(GATE)

    def on_disk(self, name):
        file = os.path.join(self.copy, name if name.startswith('queries/') else 'design/' + name)
        return studio.read(file) if os.path.isfile(file) else ''

    def by_hand(self, name, text):
        with open(os.path.join(self.copy, name if name.startswith('queries/') else 'design/' + name), 'w', encoding='utf-8') as f:
            f.write(text)

    def removed(self, name):
        """What the design's .removed/ keeps of a file, as one text."""
        folder = os.path.join(self.copy, 'design', '.removed')
        return '\n'.join(studio.read(os.path.join(folder, f)) for f in (sorted(os.listdir(folder)) if os.path.isdir(folder) else []) if f.endswith(name.replace('/', '-')))

    def quiet(self):
        """Until the page has no ask under way, and none came for a moment."""
        self.wait('gate.asks === 0 && Date.now() - gate.last > 400', 120, 'the page\'s asks')
        self.settle()

    def status(self):
        return self.js('document.getElementById("status").textContent')

    def to_save(self):
        return self.js('[...design.dirty].map((k) => k.split("::")[1])')

    def save(self):
        """Save, where there is something to save; what the status says then."""
        if not self.js('document.getElementById("save").disabled'):
            self.press('#save')
            self.quiet()
        return self.status()

    def page_mode(self):
        if self.js('LoryFlow.state.mode !== "page"'):
            self.press('mode.page')

    def element(self, page, id_):
        """An element of a page picked in the structure, its details open."""
        self.page_mode()
        self.press('tree.page.%s.%s' % (APP, page))
        self.press_at('[...document.querySelectorAll("#tree li.leaf")].find((x) => x.firstChild && x.firstChild.textContent === %s)' % json.dumps(id_), 'line %s in the structure' % id_)

    def new_page(self, name):
        self.page_mode()
        self.press_at('[...document.querySelectorAll("#tree .plus")].find((b) => (b.title || b.getAttribute("aria-label") || "").startsWith("Add a page to"))', 'the + that adds a page')
        self.wait('!!document.querySelector("#tree li.ask input")', 10, 'the new page\'s name')
        self.t.ask('Input.insertText', {'text': name})
        self.key('Enter', 'Enter', 13, text='\r')
        self.settle()

    def data(self, table):
        if not self.js('document.body.classList.contains("dp-open")'):
            self.press('#data')
        self.press('dp.table.' + table)

    def query(self, table):
        """The words of the query that fills a table, open to be typed in."""
        self.data(table)
        if not self.js('!!document.querySelector(\'[data-k="dp.im.sql"]\')'):
            self.press('dp.im.open')

    def data_shut(self):
        if self.js('document.body.classList.contains("dp-open")'):
            self.press('#data')

    def flow(self, id_):
        self.press('flow.' + id_)
        if self.js('LoryFlow.state.mode === "page"'):
            self.press('mode.flow')


def twice(me, ck, what, file, first, second):
    """A file changed by FIRST, and by SECOND while Save's ask of it is held."""
    words = [first(), None]
    me.js('gate.hold(new RegExp(%s))' % json.dumps('/spec/(write|query) .*"name":"' + file.replace('.', '\\.') + '"'))
    me.press('#save')
    me.wait('gate.caught', 30, 'Save to write ' + file)
    words[1] = second()
    me.js('gate.release()')
    me.quiet()
    held, said = me.on_disk(file), me.status()
    ck.that(words[0] in held and me.to_save() == [file] and not said.startswith('saved'), '%s changed while it is written: %s is still to be saved (%s)' % (what, file, said))
    ck.that('read back differently' not in said, '%s changed while it is written: the reader is not said to have read it otherwise' % what)
    said = me.save()
    ck.that(words[1] in me.on_disk(file) and not me.to_save(), '%s: the next Save writes what came since (%s)' % (what, said))


def changed_while_written(me, ck):
    def label(words):
        me.type('props.label', words)
        return words

    def question(words):
        me.type('q.label', words)
        return words

    def column():
        had = set(me.js('[...document.querySelectorAll("[data-k^=\\"dp.col.\\"]")].filter((e) => /\\.id$/.test(e.dataset.k)).map((e) => e.value)'))
        me.press('dp.add-column')
        now = me.js('[...document.querySelectorAll("[data-k^=\\"dp.col.\\"]")].filter((e) => /\\.id$/.test(e.dataset.k)).map((e) => e.value)')
        return 'id: ' + [c for c in now if c not in had][0]

    def query(words):
        me.type('dp.im.sql', words)
        return words

    me.element('clock', 'clock-on')
    twice(me, ck, 'An element', 'pages/clock.yaml', lambda: label('Counting, the first words'), lambda: label('Counting, the second words'))
    me.flow('add-thing')
    me.press('card.ask:all-things')
    me.wait('!!document.querySelector(\'[data-k="q.label"]\')', 20, 'the question\'s panel')
    twice(me, ck, 'A flow\'s question', 'flows/add-thing.yaml', lambda: question('Ask for the first'), lambda: question('Ask for the second'))
    me.data('prices')
    twice(me, ck, 'A table', 'data.yaml', column, column)
    me.query('stock')
    twice(me, ck, 'A query', QUERY, lambda: query('SELECT 1 AS first_words'), lambda: query('SELECT 2 AS second_words'))
    me.data_shut()


def made_again(me, ck):
    me.new_page('Notes')
    me.js('add_element("button")')
    me.save()
    ck.that('id: notes' in me.on_disk('pages/notes.yaml'), 'a page Notes is made and saved')
    me.press('tree.page.%s.notes' % APP)
    me.press('tree.page.remove')
    me.press('prop.page.remove.yes')
    me.new_page('Notes')
    me.js('add_element("text")')
    said = me.save()
    ck.that('type: text' in me.on_disk('pages/notes.yaml') and not me.to_save(), 'removed and made again under its name before a Save, it is written with what it holds (%s)' % said)
    ck.that('type: button' in me.removed('pages/notes.yaml'), 'and the page taken away is in .removed/')
    me.flow('count-up')
    me.press('flow.about')
    me.type('fa.name', 'Count it up')
    me.press('fa.keep')
    me.press('newflow.' + APP)
    me.type('nf.name', 'Count up')
    me.type('nf.label', 'A flow made under the old name')
    me.press('nf.page.has')
    me.press('nf.create')
    me.save()
    ck.that('A flow made under the old name' in me.on_disk('flows/count-up.yaml'), 'a flow made under the name another had is written')
    ck.that('id: count-it-up' in me.on_disk('flows/count-it-up.yaml'), 'and the one renamed stands under its new name')


def another_hand(me, ck):
    def changed(file):
        hand = '-- another hand was here' if file.endswith('.sql') else '# another hand was here'
        me.by_hand(file, hand + '\n' + me.on_disk(file))
        return hand

    def told(what, file, hand, mine, kept=True):
        first = me.save()
        ck.that(hand in me.on_disk(file) and file in me.to_save(), '%s: Save does not write over %s, changed on disk since' % (what, file))
        ck.that(first.startswith('not saved') and file in first and 'changed on disk' in first, '%s: the status says so (%s)' % (what, first[:110]))
        ck.that(me.js('(() => { const e = document.getElementById("status"); return e.scrollWidth <= e.clientWidth + 1 && e.scrollHeight <= e.clientHeight + 1; })()'), '%s: and it can be read whole' % what)
        second = me.save()
        ck.that(mine in me.on_disk(file) and hand not in me.on_disk(file) and not me.to_save(), '%s: saved again, the page\'s own is written (%s)' % (what, second[:80]))
        if kept:
            ck.that(hand in me.removed(file), '%s: and the other is in .removed/' % what)

    me.element('clock', 'clock-on')
    me.type('props.label', 'Counting, by this page')
    told('A page', 'pages/clock.yaml', changed('pages/clock.yaml'), 'Counting, by this page')
    me.by_hand('pages/spare.yaml', 'page:\n  id: spare\n  # written by another hand\n')
    me.new_page('Spare')
    me.js('add_element("text")')
    told('A new page', 'pages/spare.yaml', '# written by another hand', 'type: text')
    me.data('prices')
    me.press('dp.add-column')
    added = me.js('[...document.querySelectorAll("[data-k^=\\"dp.col.\\"]")].filter((e) => /\\.id$/.test(e.dataset.k)).map((e) => e.value).pop()')
    told('The tables', 'data.yaml', changed('data.yaml'), 'id: ' + added)
    me.query('stock')
    me.type('dp.im.sql', 'SELECT 3 AS third_words')
    told('A query', QUERY, changed(QUERY), 'third_words', kept=False)
    me.data_shut()
    me.element('clock', 'clock-on')
    me.type('props.label', 'Counting, beside a file that is no text')
    hand, no_text = changed('pages/clock.yaml'), os.path.join(me.copy, 'design', 'pages', 'half-written.yaml')
    with open(no_text, 'wb') as f:
        f.write(b'page: \xff\xfe\n')
    said = me.save()
    ck.that(hand in me.on_disk('pages/clock.yaml') and said.startswith('not saved'), 'beside a file that is no text, a page changed on disk is not written over (%s)' % said[:110])
    os.remove(no_text)
    told('That file gone', 'pages/clock.yaml', hand, 'Counting, beside a file that is no text')


def one_fails(me, ck):
    me.element('clock', 'clock-on')
    me.type('props.label', 'Counting, not to be written')
    me.element('looks', 'looks-again')
    me.type('props.label', 'Ask, while the other fails')
    me.js('gate.failing = /spec.write .*pages.clock/')
    first = me.save()
    ck.that(first.startswith('not saved: the disk is full'), 'a file that cannot be written is said (%s)' % first)
    me.save()
    ck.that('Ask, while the other fails' in me.on_disk('pages/looks.yaml') and me.to_save() == ['pages/clock.yaml'], 'the others are saved all the same, and it stays to be saved (%s)' % ', '.join(me.to_save()))
    me.js('gate.failing = null')
    said = me.save()
    ck.that('Counting, not to be written' in me.on_disk('pages/clock.yaml') and not me.to_save(), 'and is, once it can be (%s)' % said)


def not_lost(me, ck):
    me.data('stock')
    me.type('dp.im.query', 'stock.sql')
    ck.that('stock.sql' not in me.to_save() and me.js('document.getElementById("datapage").textContent.includes("queries/NAME.sql")'), 'a query that is no queries/NAME.sql is said, and is no file to save (%s)' % ', '.join(me.to_save()))
    me.type('dp.im.query', QUERY)
    me.data_shut()
    me.save()
    ck.that(not me.to_save(), 'and with its own name again all is saved')
    me.element('clock', 'clock-on')
    me.type('props.label', 'Counting, not saved yet')
    me.js('gate.answering = [/project.new/, { ok: true, folder: "none", port: 1, built: { ok: true, seconds: 1 } }]')
    me.press('#projects')
    me.type('np.name', 'Another')
    me.js('make_project()')
    me.quiet()
    ck.that(me.to_save() == ['pages/clock.yaml'] and me.js('S.page_elements(S.app_of(st.model, "%s").pages.find((p) => p.id === "clock")).some((e) => e.label === "Counting, not saved yet")' % APP), 'a new project is not made over work not saved (%s)' % me.js('(document.querySelector("#project .fv-said.bad, #project .np-said") || {}).textContent'))
    me.js('gate.answering = null')
    me.js('if (st.project) { st.project = null; draw(); }')
    me.save()


def still_being_read(me, ck, go):
    """A table saved, and looked at again before the reader has answered."""
    columns = '[...document.querySelectorAll(".dp-cols tbody tr")].map((r) => r.querySelector("input").value)'
    was = me.on_disk('data.yaml')
    me.data('stock')
    before = me.js(columns)
    me.press('dp.col.1.remove')
    me.js('gate.hold(/flow.describe/)')
    me.press('#save')
    me.wait('gate.caught', 20, 'the ask of the reader')
    me.press('dp.table.things')
    me.press('dp.table.stock')
    now, side = me.js(columns), me.js('document.querySelector(".dp-side").textContent')
    ck.that(before[0] == now[0] and now == before[:1] + before[2:], 'a column taken out of a table and saved stays out of it while the reader is still at work (%s)' % ', '.join(now))
    ck.that('not saved' not in side, 'and the table is not said to be unsaved')
    me.js('gate.release()')
    me.quiet()
    ck.that(me.js(columns) == now, 'and once it has answered (%s)' % ', '.join(me.js(columns)))
    me.by_hand('data.yaml', was)
    go()


def cannot_be_read(me, ck, go):
    whole = me.on_disk('data.yaml')
    broken = whole + '  a line: [broken by hand\n'
    me.by_hand('data.yaml', broken)
    go()
    me.press('#data')
    me.press('dp.new-table')
    me.type('dp.new-name', 'spare')
    me.press('dp.new-ok')
    first = me.save()
    second = me.save()
    ck.that(me.on_disk('data.yaml') == broken, 'a data.yaml that cannot be read is not written over by the table added to it')
    ck.that(first.startswith('not saved') and 'data.yaml cannot be read' in first, 'and the status says so (%s; then %s)' % (first[:90], second[:60]))
    me.by_hand('data.yaml', whole)
    with open(os.path.join(me.copy, 'design', 'pages', 'clock.yaml'), 'ab') as f:
        f.write(b'# caf\xe9\n')
    go(False)
    till = time.time() + 20
    while me.status() == 'reading the design…' and time.time() < till:
        time.sleep(0.2)
    ck.that('not read' in me.status(), 'a file that is no text: the status says the design is not read (%s)' % me.status()[:90])


def started_again(me, ck, again):
    """The Studio started again on another project while the page stands open, then on both."""
    two = os.path.join(os.path.dirname(me.copy), 'another project')
    subprocess.run(['cp', '-R', '-P', me.copy, two], check=True)

    def held():
        return {n: studio.read(os.path.join(two, 'design', n)) for n in studio.yaml_files(os.path.join(two, 'design'))}
    theirs = held()
    me.element('clock', 'clock-on')
    me.type('props.label', 'Counting, for this project alone')
    me.new_page('Only here')
    me.js('add_element("text")')
    mine = sorted(me.to_save())
    again(two)
    first, second = me.save(), me.save()
    ck.that(held() == theirs, 'the Studio started again on another project: nothing of this page\'s is written into it')
    ck.that(first.startswith('not saved') and me.copy in first and second.startswith('not saved') and sorted(me.to_save()) == mine, 'and the status says whose is not open (%s)' % first[-170:])
    again(two, me.copy)
    said = me.save()
    ck.that('Counting, for this project alone' in me.on_disk('pages/clock.yaml') and 'id: only-here' in me.on_disk('pages/only-here.yaml') and not me.to_save(), 'its own open again, second in the list, it is saved there (%s)' % said)
    ck.that(held() == theirs, 'and the other stands as it was')
    again(me.copy)


def copy_beside(me, ck, go):
    """A copy of the project opened beside it: two designs of one application id."""
    flow, two = 'flows/add-thing.yaml', os.path.join(os.path.dirname(me.copy), 'a copy beside it')
    subprocess.run(['cp', '-R', '-P', me.copy, two], check=True)
    theirs = re.sub(r'(?m)^( +)label: .*$', r'\1label: The words of the copy', me.on_disk(flow))
    with open(os.path.join(two, 'design', flow), 'w', encoding='utf-8') as f:
        f.write(theirs)
    me.js('helper("/project/open", { folder: %s }).then((r) => r.status)' % json.dumps(two))
    go()
    me.wait(OPENED, 60, 'the flows')
    said = me.js('[...document.querySelectorAll("#problems li")].map((e) => e.textContent).find((x) => x.includes("a copy beside it")) || ""')
    ck.that('is not shown' in said and '`%s`' % APP in said, 'a copy of the project opened beside it is said, and not shown (%s)' % said[-190:])
    me.flow('add-thing')
    me.press('flow.about')
    me.type('fa.label', 'A thing is added, beside a copy')
    me.press('fa.keep')
    me.save()
    now = me.on_disk(flow)
    ck.that('A thing is added, beside a copy' in now and 'The words of the copy' not in now, 'a flow saved is the project\'s own, none of the copy\'s words in it')
    ck.that(studio.read(os.path.join(two, 'design', flow)) == theirs, 'and the copy\'s stands as it was')


def helper_named(me, ck, go):
    """The page opened with ?helper= of another machine's name, and of this one's: who is asked."""
    asked = []

    class Other(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.headers.get('Host', '').split(':')[0])
            self.send_error(404)

        do_POST = do_OPTIONS = do_GET

        def log_message(self, *said):
            pass

    server = http.server.ThreadingHTTPServer(('127.0.0.1', designer_walk.free_port()), Other)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        # (a browser finds every name under .localhost on this machine, so no other is asked)
        go(False, '?helper=http://not-this-machine.localhost:%d' % server.server_port)
        try:
            me.wait(OPENED, 20, 'the design')
        except Failed:
            pass
        ck.that(not asked and me.js(OPENED), 'a helper of another machine\'s name is not asked: the page speaks to the one that serves it (%d asks)' % len(asked))
        go(False, '?helper=http://localhost:%d' % server.server_port)
        till = time.time() + 20
        while not asked and time.time() < till:
            time.sleep(0.2)
        ck.that(asked[:1] == ['localhost'], 'one of this machine is (%s)' % ', '.join(sorted(set(asked))))
    finally:
        server.shutdown()
        server.server_close()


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
    copy = working_copy(os.path.abspath(a.sample), os.path.abspath(a.scratch))
    print('working copy: ' + copy)
    helper, chrome, tab, me = None, None, None, None
    ck = Checks()
    code = 1
    try:
        helper, port = start_helper(copy, a.crow, os.path.abspath(a.tools), a.drawn)
        print('helper: http://127.0.0.1:%d/studio/design.html (pid %d)' % (port, helper.pid))
        chrome = studio.Chrome(size=(1600, 1000))
        tab = chrome.tab()
        tab.ask('Page.enable')
        tab.ask('Runtime.enable')
        tab.ask('Emulation.setDeviceMetricsOverride', {'width': 1600, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
        me = Saver(tab, a.shots)

        def go(ready=True, query=''):
            # (what is not saved is let go of: the page asks before it is left with some)
            if me.js('!!window.design'):
                me.js('design.dirty.clear()')
            tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html%s' % (port, query)})
            me.wait('document.readyState === "complete" && !!(window.design && document.getElementById("status"))', 60, 'the Design page')
            if ready:
                me.wait('!!(window.design.model && window.LoryFlow && Object.values(LoryFlow.state.apps).some((x) => x.desc))', 90, 'the design')
            me.begin(copy)

        def again(first, *beside):
            # (the helper stopped and started on the same port, as the page knows it)
            nonlocal helper
            stop_helper(helper)
            helper, _ = start_helper(first, a.crow, os.path.abspath(a.tools), a.drawn, beside, port)

        go()
        me.wait(OPENED, 60, 'the flows')
        for name, part in [('changed while it is written', lambda: changed_while_written(me, ck)), ('made again', lambda: made_again(me, ck)), ('another hand', lambda: another_hand(me, ck)),
                           ('one fails', lambda: one_fails(me, ck)), ('nothing lost', lambda: not_lost(me, ck)), ('still being read', lambda: still_being_read(me, ck, go)), ('started again', lambda: started_again(me, ck, again)),
                           ('a copy beside', lambda: copy_beside(me, ck, go)), ('a helper named', lambda: helper_named(me, ck, go)),
                           ('cannot be read', lambda: cannot_be_read(me, ck, go))]:
            try:
                part()
            except Failed as e:
                ck.that(False, '%s: %s' % (name, e))
                me.shot('saving-' + name.replace(' ', '-'))
                for line in tab.said():
                    print('  the page logged: ' + line[:300])
                me.js('window.gate && gate.release()')
                go(name != 'cannot be read')
        code = 0 if not ck.bad else 1
        print('%d checks failed; controls pressed: %d' % (ck.bad, me.presses))
    except (Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
        if me:
            try:
                me.shot('saving-failed')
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
