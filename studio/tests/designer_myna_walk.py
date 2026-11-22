"""The designer's Myna walk: the controls of what Myna's definition says that
the designer held read-only or wrote its own way, used by hand on a working
copy of Myna, each change held to the file's own lines.

    python3 -I tests/designer_myna_walk.py --scratch FOLDER [--myna MYNA] [--crow CROW] [--shots FOLDER]

1. A working copy of Myna is made in a new folder under FOLDER (design/,
   custom/, generated/, tests/, the crowfile and crow.lock, links to its
   myna/ and crow_modules/), a helper of its own started with it and the
   Design page opened in a headless Chrome. No flow is read only.
2. Lets go: on keep-the-experiments, the Input card of the experiments'
   list ticks the runs' table (`lets-go: [exp-runs]`); unticked, its take
   is one line changed; ticked again, the file is Myna's byte for byte.
3. Played as: change-a-users-role is played as a made-up admin; made a
   member's, its `reader:` line alone changes, and back. read-the-catalog,
   played signed out, made an admin's: one line, `reader: admin`, under its
   page; saved and read back with no difference; then signed out again,
   saved, Myna's byte for byte.
4. A page written again: every page of the copy, unchanged, is written as
   its file is, byte for byte (a label in double quotes kept so). One
   element's label changed (code-restore on Code) changes its own line
   alone; changed back, the file is Myna's.
5. Reached by: Runs, on the app's page list, is reached by rows picked and a
   press (`reach`); its rows made 1, 2 and its press none change its reach
   alone; put back, app.yaml is Myna's byte for byte.
6. Save with a key the designer does not know: the reader answering a key of
   a flow this page does not know (made so in the page, by its fetch), Save
   saves, keeps that flow by hand and says so, and throws nothing; a page
   opened with such a key keeps that flow by hand from the first and says
   which key.
7. Pictures of each control on Web and at a phone's width (375 px).
8. Every file of the copy's design is Myna's, byte for byte.

Standard library only; the browser is driven through studio.py's Chrome and Tab.
7. Removed: a page added by mistake (Stray) is taken out again from its
   panel or by the minus on its line, asked about first (Keep it keeps it); given a group and saved,
   its file is on disk; its group, holding nothing, is removed by its
   panel's button; the page removed and saved, its file is gone and
   app.yaml is Myna's byte for byte. A page a flow is on (Code) is not
   removed, and the flows are named; a group that holds elements is not.
"""
import argparse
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
from designer_walk import Failed, start_helper, stop_helper  # noqa: E402
from designer_rebuild_walk import Rebuilder  # noqa: E402

DEFAULT_MYNA = os.path.abspath(os.path.join(STUDIO, '..', '..', 'myna'))
APP = 'myna'
PARTS = ('design', 'custom', 'generated', 'tests', 'crowfile', 'crow.lock')

# (the reader's answer given a key of one flow this page does not know: the page's own fetch, wrapped)
STRANGE = r"""((id) => {
  window.__fetch = window.__fetch || window.fetch;
  window.fetch = async (u, o) => {
    const r = await window.__fetch(u, o);
    if (!String(u).includes('/flow/describe')) return r;
    const j = await r.clone().json();
    for (const f of j.flows || []) if (f.id === id) f.future_key = 'a key of tomorrow';
    return new Response(JSON.stringify(j), { status: r.status, headers: { 'Content-Type': 'application/json' } });
  };
  return true;
})"""


def working_copy(myna, scratch):
    into = tempfile.mkdtemp(prefix='designer-myna-walk-', dir=scratch)
    copy = os.path.join(into, 'myna')
    os.makedirs(copy)
    for part in PARTS:
        if os.path.exists(os.path.join(myna, part)):
            subprocess.run(['cp', '-R', '-P', os.path.join(myna, part), copy + '/'], check=True)
    os.symlink(os.path.realpath(os.path.join(myna, 'myna')), os.path.join(copy, 'myna'))
    os.makedirs(os.path.join(copy, 'crow_modules'))
    for m in os.listdir(os.path.join(myna, 'crow_modules')):
        os.symlink(os.path.realpath(os.path.join(myna, 'crow_modules', m)), os.path.join(copy, 'crow_modules', m))
    return copy


class Walk(Rebuilder):
    def __init__(self, tab, shots, myna, copy):
        super().__init__(tab, shots)
        self.myna, self.copy, self.fails, self.passes = myna, copy, 0, 0

    def text(self, file):
        """What Save would write of a file now (the page's own writer)."""
        return self.js('text_of(LorySpec.app_of(design.model, %s), %s)' % (json.dumps(APP), json.dumps(file)))

    def mine(self, file):
        return studio.read(os.path.join(self.myna, 'design', file))

    def on_disk(self, file):
        return studio.read(os.path.join(self.copy, 'design', file))

    def held(self, ok, words):
        if ok:
            self.passes += 1
            print('PASS: ' + words)
        else:
            self.fails += 1
            print('FAIL: ' + words)

    def changed(self, file, text=None):
        """The lines of a file that differ from Myna's: [(line number, Myna's, now)]."""
        a, b = self.mine(file).split('\n'), (self.text(file) if text is None else text).split('\n')
        out = [(i + 1, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]
        if len(a) != len(b):
            out.append((min(len(a), len(b)) + 1, '(%d lines)' % len(a), '(%d lines)' % len(b)))
        return out

    def one_line(self, file, want_old, want_new, what):
        """The file now: one line changed (or added) from Myna's, the one said."""
        a, b = self.mine(file).split('\n'), self.text(file).split('\n')
        if len(b) == len(a) + 1:
            i = next((n for n in range(len(a)) if a[n] != b[n]), len(a))
            ok = b[:i] + b[i + 1:] == a and b[i] == want_new and want_old is None
            self.held(ok, '%s: one line added to %s, line %d: %r' % (what, file, i + 1, b[i]))
            return
        d = self.changed(file)
        ok = len(d) == 1 and d[0][1] == want_old and d[0][2] == want_new
        self.held(ok, '%s: %s changes %s' % (what, file, '; '.join('line %d %r -> %r' % x for x in d) or 'nothing'))

    def same(self, file, what):
        self.held(self.text(file) == self.mine(file), '%s: %s is Myna\'s byte for byte' % (what, file))

    def pressed(self, k):
        return self.js('(() => { const e = document.querySelector(%s); return e ? e.getAttribute("aria-pressed") : null; })()' % json.dumps(self.sel(k)))

    def checked(self, k):
        return self.js('(() => { const e = document.querySelector(%s); return e ? !!e.checked : null; })()' % json.dumps(self.sel(k)))

    def save(self, what):
        self.press('#save')
        self.wait('/^saved|^not saved/.test(document.getElementById("status").textContent)', 90, 'Save')
        time.sleep(0.5)
        said = self.js('document.getElementById("status").textContent')
        self.held(said.startswith('saved'), '%s: Save says %r' % (what, said[:160]))
        return self.js('LoryFlow.state.check || []') or []

    def kept(self):
        return self.js('LoryFlow.state.apps[%r].flows.filter((f) => f.kept).map((f) => [f.o.id, f.kept.why || ""])' % APP) or []

    def flow(self, id_):
        if not self.has('flow.' + id_) and self.has('mode.flow'):
            self.press('mode.flow')
        self.press('flow.' + id_)
        self.wait('LoryFlow.state.open === %s' % json.dumps(APP + '::' + id_), 20, 'the flow ' + id_)

    def phone(self, on):
        self.t.ask('Emulation.setDeviceMetricsOverride', {'width': 375 if on else 1600, 'height': 812 if on else 1000, 'deviceScaleFactor': 1, 'mobile': bool(on)})
        time.sleep(0.4)
        self.settle()

    def both(self, name, k):
        """A picture of a control on Web and at a phone's width, and its height there."""
        for on, sf in ((False, 'web'), (True, 'phone')):
            self.phone(on)
            got = self.js('(() => { const e = document.querySelector(%s); if (!e) return null; e.scrollIntoView({block: "center"}); const r = e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height), Math.round(r.right), innerWidth, document.documentElement.scrollWidth]; })()' % json.dumps(self.sel(k)))
            self.shot('%s-%s' % (name, sf))
            if got is None:
                self.held(False, '%s on %s: %s is not drawn' % (name, sf, k))
            else:
                self.held(got[2] <= got[3] and got[4] <= got[3] + 1, '%s on %s: %s is %dx%d px, inside the screen (%d px wide, the page %d px)' % (name, sf, k, got[0], got[1], got[3], got[4]))
        self.phone(False)


def lets_go(me):
    me.flow('keep-the-experiments')
    cards = me.js('[...document.querySelectorAll("[data-k^=\\"card.\\"]")].map((e) => e.dataset.k).filter((k) => k.endsWith(":exp-list"))') or []
    found = ''
    for c in cards:
        me.card(c[5:])
        if me.has('row.lets-go.exp-runs'):
            found = c
            break
    if not found:
        raise Failed('no card of exp-list offers Lets go (cards: %s)' % ', '.join(cards))
    print('the Input card of the experiments\' list: ' + found)
    file = 'flows/keep-the-experiments.yaml'
    me.held(me.checked('row.lets-go.exp-runs') is True, 'Lets go: the runs\' table is ticked, as the file says (lets-go: [exp-runs])')
    me.both('lets-go', 'row.lets-go.exp-runs')
    me.tick('row.lets-go.exp-runs')
    me.one_line(file, '    - { row: exp-list, lets-go: [exp-runs] }', '    - { row: exp-list }', 'Lets go unticked')
    me.tick('row.lets-go.exp-runs')
    me.same(file, 'Lets go ticked again')


def played_as(me):
    me.flow('change-a-users-role')
    file = 'flows/change-a-users-role.yaml'
    me.held(me.pressed('reader.admin') == 'true', 'Played as: change-a-users-role is a made-up admin\'s, as its file says')
    me.both('reader', 'reader.admin')
    me.press('reader.member')
    me.one_line(file, '  reader: admin', '  reader: member', 'Played as a member')
    me.press('reader.admin')
    me.same(file, 'Played as an admin again')
    me.flow('read-the-catalog')
    file = 'flows/read-the-catalog.yaml'
    me.held(me.pressed('reader.none') == 'true', 'Played as: read-the-catalog is played signed out')
    me.press('reader.admin')
    me.one_line(file, None, '  reader: admin', 'read-the-catalog played as an admin')
    check = me.save('read-the-catalog an admin\'s')
    me.held(not check, 'the read-back after Save: ' + ('the same as written' if not check else '; '.join(check)[:400]))
    me.held(me.on_disk(file) == me.text(file) and me.on_disk(file) != me.mine(file), 'the file on disk holds the reader line')
    me.press('reader.none')
    me.same(file, 'read-the-catalog signed out again')
    check = me.save('read-the-catalog signed out again')
    me.held(not check and me.on_disk(file) == me.mine(file), 'saved and read back: the file on disk is Myna\'s byte for byte' + ('' if not check else ': ' + '; '.join(check)[:300]))


def page_written(me):
    pages = me.js('LorySpec.app_of(design.model, %s).pages.map((p) => p.file)' % json.dumps(APP)) or []
    differ = [p for p in pages if me.text(p) != me.mine(p)]
    me.held(not differ, 'every page of Myna (%d), unchanged, is written as its file is, byte for byte%s' % (len(pages), (': not ' + ', '.join(differ)) if differ else ''))
    me.held("label: \"Versions: the file's commits\"" in me.text('pages/code.yaml'), 'Code\'s "Versions: the file\'s commits" is written in its double quotes')
    if me.has('mode.page'):
        me.press('mode.page')
    me.press('tree.page.myna.code')
    me.press('tree.el.myna.code-restore')
    me.both('element-label', 'props.label')
    me.type('props.label', 'Restore it')
    me.one_line('pages/code.yaml', '      label: Restore', '      label: Restore it', 'code-restore\'s label changed')
    me.type('props.label', 'Restore')
    me.same('pages/code.yaml', 'code-restore\'s label put back')


def reached(me):
    if me.has('mode.page'):
        me.press('mode.page')
    me.press('tree.page.myna.runs')
    me.press('tree.page.myna.runs')
    me.wait('!!document.querySelector(\'[data-k="props.reached"]\')', 10, 'the page\'s Reached control')
    how = me.js('document.querySelector(\'[data-k="props.reached"]\').value')
    rows = me.js('(() => { const e = document.querySelector(\'[data-k="props.reach.rows"]\'); return e ? e.value : null; })()')
    me.held(how == 'reach' and rows == '1', 'Runs is reached by rows picked and a press (%r), its rows %r' % (how, rows))
    me.both('reach', 'props.reach.rows')
    me.type('props.reach.rows', '1, 2')
    d = me.changed('app.yaml')
    me.held(len(d) >= 1 and all('reach' in x[1] or 'reach' in x[2] or x[2].strip().startswith(('pick', 'rows', 'press', '-')) for x in d), 'its rows 1, 2 change app.yaml\'s reach of Runs alone: ' + '; '.join('line %d %r -> %r' % x for x in d)[:400])
    me.type('props.reach.rows', '1')
    me.same('app.yaml', 'its rows put back')
    me.pick('props.reach.press', '')
    d = me.changed('app.yaml')
    me.held(len(d) >= 1 and all('reach' in x[1] or 'reach' in x[2] or x[2].strip().startswith(('pick', 'rows', 'press', '-')) for x in d), 'no press: app.yaml\'s reach of Runs alone changes: ' + '; '.join('line %d %r -> %r' % x for x in d)[:400])
    me.pick('props.reach.press', 'exp-open')
    me.same('app.yaml', 'its press put back')


def removed(me):
    """A page added by mistake taken out again, a group that holds nothing removed; a page with
    flows on it and a group with elements under it kept, and said why."""
    said = lambda: me.js('(() => { const e = document.querySelector(\'[data-k="prop.page.remove.said"]\'); return e ? e.textContent : ""; })()') or ''
    pages = lambda: me.js('LorySpec.app_of(design.model, %s).pages.map((p) => p.id)' % json.dumps(APP)) or []
    if me.has('mode.page'):
        me.press('mode.page')
    before = pages()
    name = me.js('LorySpec.app_of(design.model, %s).name' % json.dumps(APP))
    # -- a page added from the structure --
    me.press_at('[...document.querySelectorAll("#tree button")].find((x) => x.title === %s)' % json.dumps('Add a page to ' + name), 'the + of the pages of ' + name)
    me.t.ask('Input.insertText', {'text': 'Stray'})
    me.key('Enter', 'Enter', 13)
    me.settle()
    me.held(pages() == before + ['stray'], 'a page Stray is added from the structure: %d pages' % len(pages()))
    me.held(len(me.changed('app.yaml')) >= 1, 'app.yaml lists it')
    me.both('remove-page', 'prop.page.remove')
    # -- asked about first: Keep it keeps it --
    me.press('prop.page.remove')
    me.held('Stray goes' in said() and me.has('prop.page.remove.yes'), 'Remove the page asks first: %r' % said()[:120])
    me.both('remove-page-asked', 'prop.page.remove.yes')
    me.press('prop.page.remove.no')
    me.held('stray' in pages() and not me.has('prop.page.remove.yes'), 'Keep it keeps the page')
    # -- the minus on the page's own line in the structure asks the same --
    me.press('tree.page.remove')
    me.held('Stray goes' in said() and me.has('prop.page.remove.yes'), 'the minus on the line of the page asks the same in its panel')
    me.press('prop.page.remove.no')
    # -- given a group and saved: its file is on disk --
    me.press_at('document.querySelector(\'[data-k="tree.page.addgroup"]\')', 'the + group of the page Stray')
    me.t.ask('Input.insertText', {'text': 'Tmp'})
    me.key('Enter', 'Enter', 13)
    me.settle()
    me.save('the page Stray with a group')
    there = os.path.isfile(os.path.join(me.copy, 'design', 'pages', 'stray.yaml'))
    me.held(there and 'id: stray' in me.on_disk('app.yaml'), 'saved: pages/stray.yaml is on disk and app.yaml lists the page')
    # -- its group, holding nothing, removed by its panel's button --
    groups = lambda: me.js('(LorySpec.page_groups(LorySpec.app_of(design.model, %s).pages.find((p) => p.id === "stray")) || []).map((g) => g.id)' % json.dumps(APP)) or []
    if not me.has('prop.group.remove'):
        me.press_at('[...document.querySelectorAll("#tree li.group")].find((x) => /Tmp/.test(x.textContent))', 'the group Tmp in the structure')
    me.both('remove-group', 'prop.group.remove')
    had = groups()
    me.press('prop.group.remove')
    me.held(len(had) == 1 and groups() == [], 'Remove the group takes the empty group off the page (%r -> %r)' % (had, groups()))
    # -- the page removed and saved: its file gone, app.yaml Myna's --
    me.press('tree.page.%s.stray' % APP)
    me.press('prop.page.remove')
    me.press('prop.page.remove.yes')
    me.held(pages() == before, 'Remove it takes the page out: %d pages again' % len(pages()))
    me.same('app.yaml', 'the stray page removed')
    me.save('the page removed')
    gone = not os.path.exists(os.path.join(me.copy, 'design', 'pages', 'stray.yaml'))
    me.held(gone and me.on_disk('app.yaml') == me.mine('app.yaml'), 'saved: pages/stray.yaml is gone from disk and app.yaml is Myna\'s byte for byte')
    # -- a page a flow is on is not removed, and the flows are named --
    me.press('tree.page.%s.code' % APP)
    me.press('prop.page.remove')
    words = said()
    me.held(words.startswith('Not removed') and 'flow' in words and not me.has('prop.page.remove.yes'), 'Code, which a flow is on, is not removed: %r' % words[:160])
    me.press('prop.page.remove.no')
    # -- a group that holds elements is not removed --
    gid = me.js('(LorySpec.page_groups(LorySpec.app_of(design.model, %s).pages.find((p) => p.id === "code"))[0] || {}).id' % json.dumps(APP))
    me.press_at('[...document.querySelectorAll("#tree li.group")].find((x) => (x.querySelector("code.gid") || {}).textContent === %s)' % json.dumps(gid), 'the group %s in the structure' % gid)
    off = me.js('(() => { const e = document.querySelector(\'[data-k="prop.group.remove"]\'); return e ? e.disabled : null; })()')
    why = me.js('(() => { const e = document.querySelector(\'[data-k="prop.group.remove.said"]\'); return e ? e.textContent : ""; })()') or ''
    me.held(off is True and 'Removed once nothing stands under it' in why, 'the group %s, which holds elements, is not removed: %r' % (gid, why[:110]))
    me.held(pages() == before and not me.changed('app.yaml'), 'Myna keeps its %d pages, app.yaml as it was' % len(before))


def strange_key(me, port):
    # (Save, the reader answering a key of read-the-catalog this page does not know)
    me.js(STRANGE + '(%s)' % json.dumps('read-the-catalog'))
    me.flow('read-the-catalog')
    me.press('reader.admin')
    check = me.save('Save with a key the page does not know')
    said = [c for c in check if 'kept by hand' in c]
    me.held(len(said) == 1 and 'future_key' in said[0], 'the read-back keeps read-the-catalog by hand and says so: ' + ('; '.join(check)[:300] or 'nothing said'))
    kept = dict(me.kept())
    me.held('read-the-catalog' in kept, 'read-the-catalog is kept by hand from there (%s)' % kept.get('read-the-catalog', 'not kept'))
    me.held(me.on_disk('flows/read-the-catalog.yaml') != me.mine('flows/read-the-catalog.yaml'), 'what was written before the read-back is on disk (its reader line)')
    # (a page opened with such a key: that flow kept by hand from the first, its key said)
    me.t.ask('Page.addScriptToEvaluateOnNewDocument', {'source': STRANGE + '("keep-the-experiments");'})
    me.t.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html' % port})
    me.wait('!!(window.LoryFlow && window.design && window.design.model && LoryFlow.state.apps[%r] && LoryFlow.state.apps[%r].desc && document.querySelector(\'[data-k="newflow.%s"]\'))' % (APP, APP, APP), 60, 'the Design page again')
    kept = dict(me.kept())
    me.held(list(kept) == ['keep-the-experiments'] and 'future_key' in kept['keep-the-experiments'], 'opened with a key it does not know: keep-the-experiments alone is kept by hand (%s)' % json.dumps(kept))
    me.flow('keep-the-experiments')
    note = me.js('(() => { const e = document.querySelector(".fv-kept"); return e ? e.innerText : ""; })()') or ''
    me.held('Kept by hand' in note and 'future_key' in note, 'the flow says so: ' + note[:200])
    me.both('kept-note', '.fv-kept')
    # (read-the-catalog put back by hand: the file as Myna has it)
    with open(os.path.join(me.copy, 'design', 'flows', 'read-the-catalog.yaml'), 'w') as f:
        f.write(me.mine('flows/read-the-catalog.yaml'))


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--scratch', required=True, help='the folder the working copy is made in (a new folder in it)')
    p.add_argument('--myna', default=DEFAULT_MYNA, help='Myna (its design/)')
    p.add_argument('--tools', default=os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'design')), help='the design package (lory/packages/design)')
    p.add_argument('--crow', default=os.environ.get('CROW', ''), help='the crow the helper runs the design package with')
    p.add_argument('--drawn', default='', help='the drawn page\'s web folder, for the helper')
    p.add_argument('--shots', default='', help='a folder for the pictures of each control, on Web and a phone')
    a = p.parse_args()
    began = time.time()
    myna = os.path.abspath(a.myna)
    copy = working_copy(myna, os.path.abspath(a.scratch))
    print('working copy: ' + copy)
    helper, chrome, me, code = None, None, None, 1
    try:
        helper, port = start_helper(copy, a.crow, os.path.abspath(a.tools), a.drawn)
        print('helper: http://127.0.0.1:%d/studio/design.html (pid %d)' % (port, helper.pid))
        chrome = studio.Chrome(size=(1600, 1000))
        tab = chrome.tab()
        tab.ask('Page.enable')
        tab.ask('Runtime.enable')
        tab.ask('Emulation.setDeviceMetricsOverride', {'width': 1600, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
        tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html' % port})
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
        me = Walk(tab, a.shots, myna, copy)
        me.wait('!!(window.LoryFlow && window.design && window.design.model && LoryFlow.state.apps[%r] && LoryFlow.state.apps[%r].desc && document.querySelector(\'[data-k="newflow.%s"]\'))' % (APP, APP, APP), 60, 'the Design page')
        kept = me.kept()
        me.held(not kept, 'no flow of Myna is read only%s' % ((': ' + json.dumps(kept)) if kept else ''))
        for step in (lets_go, played_as, page_written, reached, removed):
            t0 = time.time()
            step(me)
            print('-- %s in %.1f s' % (step.__name__, time.time() - t0))
        strange_key(me, port)
        # (every file of the copy's design: Myna's)
        differ = []
        for root, _d, names in os.walk(os.path.join(myna, 'design')):
            for n in names:
                rel = os.path.relpath(os.path.join(root, n), os.path.join(myna, 'design'))
                if studio.read(os.path.join(root, n)) != (studio.read(os.path.join(copy, 'design', rel)) if os.path.isfile(os.path.join(copy, 'design', rel)) else None):
                    differ.append(rel)
        me.held(not differ, 'every file of the copy\'s design is Myna\'s, byte for byte' + (': not ' + ', '.join(differ) if differ else ''))
        print('%d held, %d failed; controls pressed: %d (and %d fields typed into, %d choices made)' % (me.passes, me.fails, me.presses, me.typed, me.chosen))
        code = 0 if not me.fails else 1
    except (Failed, studio.Refused, subprocess.CalledProcessError) as e:
        print('FAIL: ' + str(e))
        if me:
            try:
                me.shot('myna-walk-failed')
                print('the open panel says: ' + (me.js('(() => { const p = document.querySelector(".fv-panel"); return p ? p.innerText.slice(0, 1200) : "no panel"; })()') or ''))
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
