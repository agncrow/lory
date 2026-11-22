"""The designer's typing walk: words typed into a field are kept when the Design
page is drawn again before the field is left, and committed once.

    python3 -I tests/designer_typing_walk.py --scratch FOLDER [--crow CROW] [--drawn DRAWN] [--shots FOLDER]

A field is committed when it is left (`change`); Chrome also sends that
`change` when it takes away a field in hand, so the words already typed reach
the model. What is lost when the page is drawn again before the field is left
(a change of another field drawn a moment later, a helper's answer arriving)
is the field itself: the focus falls to the page, and what is typed next goes
nowhere. The page's keep_typed, round every drawing, gives the new field of
the same `data-k` the focus, the words and the caret, and sends its `change`
once, when it is left.

1. A working copy of the kit sample's definition is made in a new folder
   under FOLDER, a helper of its own started on it and the Design page opened
   in a headless Chrome.
2. In a field:
   - words are typed and the page drawn without the keep (`drawn_now`): the
     focus is no longer in the field (the fault shown), and Tab;
   - the field is pressed and the page drawn by `draw()` before a word is
     typed: the focus is in the new field;
   - words are typed and the page drawn twice by `draw()`: the new field is
     in hand, holding the words, the caret at their end; more is typed, then
     Tab: the model holds all of it and the field's `change` came once.
   This is done in the flow view's panel (Add thing's question, its label)
   and in Details (an element's label, Page mode).
   In a select (the steps editor of Count up, its verb and its element):
   - pressed and drawn without the keep: the select in hand is gone;
   - pressed, its list shut, the choice's words typed with the page drawn
     by `draw()` before each key, then Tab: the new select has the focus
     each time, it shows the choice, and the step's draft holds it (a
     select starts its words again when it is new: keep_typed gives the
     new one the words typed toward the choice in the last second).
3. Save: add-thing.yaml and looks.yaml differ from what they were by those
   two lines alone.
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
from designer_walk import Failed, start_helper, stop_helper  # noqa: E402
from designer_acts_walk import Walker  # noqa: E402
from designer_project_walk import Checks  # noqa: E402

DEFAULT_SAMPLE = os.path.abspath(os.path.join(STUDIO, '..', 'packages', 'kit', 'sample'))
QUESTION = 'LoryFlow.state.apps["kit-sample"].flows.find((f) => f.o.id === "add-thing").o.asks.find((a) => a.id === "all-things").label'
ELEMENT = 'design.model.apps.find((a) => a.id === "kit-sample").pages.find((p) => p.id === "looks").body.elements.find((e) => e.id === "looks-again").label'


def working_copy(sample, scratch):
    into = tempfile.mkdtemp(prefix='designer-typing-walk-', dir=scratch)
    copy = os.path.join(into, 'sample')
    os.makedirs(copy)
    for name in sorted(os.listdir(sample)):
        if name in ('generated', 'scheduled', 'schedules.json', 'myna_data', '.crow', '.crow_build', '.preview.log', 'data'):
            continue
        subprocess.run(['cp', '-R', '-P', os.path.join(sample, name), copy + '/'], check=True)
    return copy


def typed_through_drawing(me, ck, find, model, words, more, what):
    """The words put into the field FIND finds, the page drawn again, more typed, then Tab."""
    me.press_at(find, what)
    me.js('(() => { window._changes = 0; const f = %s; window._k = f.dataset.k; if (!window._counting) { window._counting = true; document.addEventListener("change", (e) => { if (e.target.dataset && e.target.dataset.k === window._k) window._changes += 1; }); } f.select(); return 1; })()' % find)
    me.t.ask('Input.insertText', {'text': words + ' at first'})
    # (the fault: drawn afresh without the keep, the field in hand is gone and what is typed next
    # goes nowhere)
    lost = me.js('(() => { drawn_now(); const f = document.activeElement; return [f.tagName, (f.dataset || {}).k || ""]; })()')
    ck.that(lost[1] != me.js('window._k'), '%s: drawn again without the keep, the field in hand is gone (the focus is on %s)' % (what, lost[0]))
    me.key('Tab', 'Tab', 9)
    me.settle()
    # (put back as it was, then typed again, and the page's own drawing, twice, before the Tab)
    was = me.js(model)
    me.press_at(find, what)
    got = me.js('(() => { draw(); const f = document.activeElement; return [(f.dataset || {}).k || f.tagName, f.isConnected]; })()')
    ck.that(got[0] == me.js('window._k'), '%s: pressed, then drawn again by draw() before a word is typed, the focus is in the new field (%s)' % (what, got[0]))
    me.js('(() => { window._changes = 0; const f = %s; f.select(); return 1; })()' % find)
    me.t.ask('Input.insertText', {'text': words})
    got = me.js('(() => { const old = document.activeElement; draw(); draw(); const f = document.activeElement; return [f !== old, (f.dataset || {}).k === window._k, f.value || "", !!f.value && f.selectionStart === f.value.length]; })()')
    ck.that(got[0] and got[1] and got[2] == words and got[3], '%s: drawn again twice by draw(), the new field is in hand with the words and the caret at their end (%s)' % (what, json.dumps(got)))
    me.t.ask('Input.insertText', {'text': more})
    me.key('Tab', 'Tab', 9)
    me.settle()
    time.sleep(0.3)
    ck.that(me.js(model) == words + more, '%s: what was typed before and after the drawing is committed: the model holds %r (it held %r)' % (what, me.js(model), was))
    # (counted where the page's own handlers have had it, as it bubbles to the document)
    ck.that(me.js('window._changes') == 1, '%s: the field\'s change came once (%s)' % (what, me.js('window._changes')))


def chosen_through_drawing(me, ck, k, words, what):
    """A choice made in the select K from the keyboard (pressed, its list shut, its words typed,
    Tab), with the page drawn again by draw() between the press and each key: the new select of
    the same key has the focus each time and goes on reading the words typed toward the choice."""
    sel = json.dumps('select[data-k="%s"]' % k)
    lost = []
    me.press(k)
    me.key('Escape', 'Escape', 27)
    for i, ch in enumerate(words):
        got = me.js('(() => { const old = document.activeElement; draw(); const f = document.activeElement; return [f !== old, (f.dataset || {}).k || f.tagName]; })()')
        if not (got[0] and got[1] == k):
            lost.append('%d: %s' % (i, json.dumps(got)))
        me.key(ch, text=ch)
    me.key('Tab', 'Tab', 9)
    me.settle()
    shown = me.js('(() => { const e = document.querySelector(%s); return e && e.selectedOptions[0] ? e.selectedOptions[0].textContent : null; })()' % sel)
    ck.that(not lost, '%s: drawn again before each of %d keys, the new select had the focus each time%s' % (what, len(words), ' (not at ' + ', '.join(lost) + ')' if lost else ''))
    ck.that(shown == words, '%s: the choice typed through the drawings is made: it shows %r' % (what, shown))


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
    files = {n: studio.read(os.path.join(copy, 'design', n)) for n in ('flows/add-thing.yaml', 'pages/looks.yaml')}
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
        tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html' % port})
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
        me = Walker(tab, a.shots)
        me.wait('!!(window.LoryFlow && window.design && window.design.model && document.querySelector(\'[data-k="flow.add-thing"]\'))', 60, 'the Design page')

        # -- the flow view's panel: Add thing's question, its label --
        me.press('flow.add-thing')
        if not me.js('!!document.querySelector(\'[data-k="card.ask:all-things"]\')'):
            me.press('mode.flow')
        me.press('card.ask:all-things')
        me.wait('!!document.querySelector(\'[data-k="q.label"]\')', 20, 'the question\'s panel')
        typed_through_drawing(me, ck, 'document.querySelector(\'[data-k="q.label"]\')', QUESTION, 'Ask for every', ' thing', 'the question\'s label')
        me.shot('typing-question')

        # -- the steps editor of Count up: a choice made from the keyboard through drawings --
        me.press('flow.count-up')
        if not me.js('!!document.querySelector(\'[data-k="step.verb"]\')'):
            me.press('mode.flow')
        me.wait('!!document.querySelector(\'select[data-k="step.verb"]\')', 20, 'the steps editor')
        # (the fault: pressed, then drawn afresh without the keep, the select is gone and the keys go nowhere)
        me.press('step.verb')
        lost = me.js('(() => { drawn_now(); const f = document.activeElement; return [f.tagName, (f.dataset || {}).k || ""]; })()')
        ck.that(lost[1] != 'step.verb', 'the step\'s verb: drawn again without the keep, the select in hand is gone (the focus is on %s)' % lost[0])
        me.key('Escape', 'Escape', 27)
        chosen_through_drawing(me, ck, 'step.verb', 'See change', 'the step\'s verb')
        ck.that(me.js('LoryFlow.state.stepdraft.verb') == 'changes', 'the step\'s verb: the draft holds %r' % me.js('LoryFlow.state.stepdraft.verb'))
        chosen_through_drawing(me, ck, 'step.element', 'Ticks (clock-ticks)', 'the step\'s element')
        ck.that(me.js('LoryFlow.state.stepdraft.id') == 'clock-ticks', 'the step\'s element: the draft holds %r' % me.js('LoryFlow.state.stepdraft.id'))
        me.shot('typing-steps')

        # -- Details, Page mode: an element's label --
        me.press('mode.page')
        me.press('tree.page.kit-sample.looks')
        me.press_at('[...document.querySelectorAll("#tree li.leaf")].find((x) => x.firstChild && x.firstChild.textContent === "looks-again")', 'line looks-again in the structure')
        field = '[...document.querySelectorAll("#props input[type=text]")].find((i) => i.value === "Ask again")'
        if not me.js('!!%s' % field):
            raise Failed('Details shows no label field of looks-again')
        typed_through_drawing(me, ck, 'document.querySelector(\'#props [data-k="props.label"]\')', ELEMENT, 'Ask once', ' more', 'the element\'s label')

        # -- Save: the two lines alone --
        me.press('#save')
        me.wait('document.getElementById("status").textContent.startsWith("saved")', 60, 'Save')
        for n, was in files.items():
            now = studio.read(os.path.join(copy, 'design', n))
            diff = [l for l in difflib.unified_diff(was.splitlines(), now.splitlines(), lineterm='', n=0) if l[:1] in '+-' and not l.startswith(('+++', '---'))]
            print('%s: %s' % (n, '; '.join(diff) or 'unchanged'))
            ck.that(len(diff) == 2, '%s differs by one line, the label' % n)
        code = 0 if not ck.bad else 1
        print('%d checks failed; controls pressed: %d' % (ck.bad, me.presses))
    except (Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
        if me:
            try:
                me.shot('typing-failed')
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
