"""The designer's walk of a play's marks: what the step player held, what it
found wrong and what it left out are three things, wherever they are shown.

    python3 -I tests/designer_played_walk.py --scratch FOLDER [--crow CROW] [--shots FOLDER]

1. A working copy of the kit sample's definition is made in a new folder
   under FOLDER; a helper of its own is started on it and the Design page
   opened in a headless Chrome. No app is run: the page's asks of the player
   are answered here with what the player reports, one flow held, one failed
   on the phone, one left out on Web (its `on:` does not name it) and one
   played nowhere (it has no steps), and a journey that failed.
2. While they are played, a flow already left out is not said to have failed.
3. Played: the head counts those that failed of those played, says how many
   were left out and names the journey; the rail, the marks under a flow's
   cards and its frames show a cross for the one that failed alone, and the
   player's words for one left out.
4. The helper and Chrome are stopped; the copy is kept, and its place said.

Standard library only; the browser is driven through studio.py's Chrome and Tab.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
sys.path.insert(0, STUDIO)
sys.path.insert(0, HERE)
import studio  # noqa: E402
from designer_walk import Failed, start_helper, stop_helper  # noqa: E402
from designer_saving_walk import Checks, DEFAULT_SAMPLE, OPENED, Saver, working_copy  # noqa: E402

APP = 'kit-sample'
NO_STEPS = 'it has no steps, so there is nothing of it to do or to see'
NOT_HERE = 'count-up is not on Web (on: vr, ar)'
# (as play.py's report and the helper's /flow/play give them)
RESULTS = [
    {'flow': 'add-thing', 'kind': 'flow', 'surface': 'web', 'steps': [{'n': 1, 'ok': True}], 'ok': True, 's': 3.1},
    {'flow': 'add-thing', 'kind': 'flow', 'surface': 'mobile', 'steps': [{'n': 1, 'ok': True}, {'n': 2, 'ok': False}], 'ok': False, 's': 3.4, 'failure': 'add-thing on Phone: step 2 (press things-add): it is under the bar'},
    {'flow': 'count-up', 'kind': 'flow', 'surface': 'web', 'steps': [], 'ok': False, 'off': True, 'failure': NOT_HERE},
    {'flow': 'count-up', 'kind': 'flow', 'surface': 'vr', 'steps': [{'n': 1, 'ok': True}], 'ok': True, 's': 3.0},
    {'flow': 'parts-chart', 'kind': 'flow', 'surface': 'web', 'steps': [], 'ok': False, 'not_played': True, 'failure': NO_STEPS},
    {'flow': 'parts-chart', 'kind': 'flow', 'surface': 'vr', 'steps': [], 'ok': False, 'not_played': True, 'failure': NO_STEPS},
    {'flow': 'the-day', 'kind': 'journey', 'surface': 'web', 'steps': [], 'ok': False, 's': 5.0, 'failure': 'journey the-day on Web: weigh-things step 1 (shows counts-heavy): it is not there'},
]
DONE = [{'flow': 'parts-chart', 'surface': 'web', 'ok': False, 'not_played': True, 'line': 'parts-chart on Web, not played: ' + NO_STEPS},
        {'flow': 'count-up', 'surface': 'web', 'ok': False, 'off': True, 'line': 'count-up on Web: not on this display (on: vr, ar)'}]
# (the app is taken to run, at an address of this helper that holds nothing; the player's answer is held until let go)
ANSWERED = '''(() => {
  const real = window.helper, app = %s, A = LoryFlow.state.apps[app];
  window.played = {};
  const held = new Promise((r) => { played.go = r; });
  window.helper = (at, body) => {
    if (at === '/flow/play') return held.then(() => ({ json: async () => ({ ok: false, results: %s, seconds: 21 }) }));
    if (at.startsWith('/flow/state')) return Promise.resolve({ json: async () => ({ playing: { done: %s } }) });
    return real(at, body);
  };
  A.run = { running: true, url: location.origin + '/none', at: Date.now(), started: '' };
  draw();
})()'''


def marks(me, flow):
    """The rail's words beside a flow, and the class each is drawn with."""
    return me.js('[...document.querySelectorAll(\'[data-k="flow.%s"] .fv-out\')].map((e) => [e.textContent, e.className.split(" ").pop(), e.title])' % flow)


def played(me, ck):
    me.flow('add-thing')
    me.js(ANSWERED % (json.dumps(APP), json.dumps(RESULTS), json.dumps(DONE)))
    me.press('flow.runall')
    me.wait('LoryFlow.state.apps[%s].playing && LoryFlow.state.apps[%s].playing.done.length === 2' % (json.dumps(APP), json.dumps(APP)), 20, 'what is played so far')
    me.js('draw()')
    now = marks(me, 'parts-chart')
    ck.that(now and not any('no' == c or '✗' in w for w, c, _ in now), 'while they are played, a flow left out so far has no cross (%s)' % now)
    me.js('played.go()')
    me.wait('!LoryFlow.state.busy', 20, 'the end of the play')
    me.settle()
    said = me.js('LoryFlow.said_of(%s).text' % json.dumps(APP))
    ck.that('2 of 4 failed' in said and '3 left out' in said, 'the head counts what failed of what was played, and what was left out (%s)' % said)
    ck.that('journey the-day on Web: weigh-things step 1' in said, 'and names the journey that failed, which nothing else shows')
    for flow, words, kind in [('add-thing', '✗ Phone', 'no'), ('count-up', '✓ played on 1', 'ok'), ('parts-chart', '– not played', 'wait')]:
        now = marks(me, flow)
        ck.that([[w, c] for w, c, _ in now] == [[words, kind]], 'the rail says %s of %s (%s)' % (words, flow, now))
    ck.that(NO_STEPS in marks(me, 'parts-chart')[0][2], 'and why one was not played')


def frames(me, ck):
    for flow, surface, mark, words in [('add-thing', 'mobile', '✗', 'under the bar'), ('count-up', 'web', '– not played', NOT_HERE), ('parts-chart', 'vr', '– not played', NO_STEPS), ('count-up', 'vr', '✓', '')]:
        me.press('flow.' + flow)
        if me.js('LoryFlow.state.mode !== "run"'):
            me.press('mode.run')
        me.wait('!!document.querySelector(\'.fv-dev[data-surface="%s"] .fv-devmark\')' % surface, 20, 'the frames')
        me.settle()
        got = me.js('(() => { const f = document.querySelector(\'.fv-dev[data-surface="%s"]\'); return [f.querySelector(".fv-devmark").textContent, f.querySelector(".fv-devsay").textContent, f.classList.contains("no")]; })()' % surface)
        ck.that(got[0] == mark and words in got[1] and got[2] == (mark == '✗'), 'the frame %s of %s shows %s (%s)' % (surface, flow, mark, got))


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
    copy = working_copy(os.path.abspath(a.sample), os.path.abspath(a.scratch), 'designer-played-walk-')
    print('working copy: ' + copy)
    helper, chrome, me, code, ck = None, None, None, 1, Checks()
    try:
        helper, port = start_helper(copy, a.crow, os.path.abspath(a.tools), a.drawn)
        print('helper: http://127.0.0.1:%d/studio/design.html (pid %d)' % (port, helper.pid))
        chrome = studio.Chrome(size=(1600, 1000))
        tab = chrome.tab()
        for ask in ('Page.enable', 'Runtime.enable'):
            tab.ask(ask)
        tab.ask('Emulation.setDeviceMetricsOverride', {'width': 1600, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
        me = Saver(tab, a.shots)
        tab.ask('Page.navigate', {'url': 'http://127.0.0.1:%d/studio/design.html' % port})
        me.wait(OPENED, 90, 'the flows')
        me.begin(copy)
        for name, part in [('played', played), ('the frames', frames)]:
            try:
                part(me, ck)
            except (Failed, studio.Refused) as e:
                ck.that(False, '%s: %s' % (name, e))
            me.shot('played-' + name.replace(' ', '-'))
        code = 0 if not ck.bad else 1
        print('%d checks failed; controls pressed: %d' % (ck.bad, me.presses))
    except (Failed, studio.Refused) as e:
        print('FAIL: ' + str(e))
    finally:
        if chrome:
            chrome.close()
        stop_helper(helper)
        print('took %.1f s; the helper is stopped; the working copy is kept at %s' % (time.time() - began, copy))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
