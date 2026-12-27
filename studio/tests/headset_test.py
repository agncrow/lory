"""The Studio's page, its made-up headset and its walks, in a headless Chrome.

    python3 -I studio/tests/headset_test.py

The page tried is a stand-in for one a Crow web build makes: it gives
`window.crow` what the loader gives (a canvas, a way into the headset) and
writes down each press the headset tells it of. Nothing is built, and the
server and the browser are this file's own. Without a Chrome (LORY_CHROME
names one) the tests are skipped.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import studio  # noqa: E402
# (a headset that somebody has on this Mac's cable is asked nothing: there is no cable tool here)
studio.ADB = ''

PAGE = """<!doctype html><meta charset="utf-8"><title>a stand-in for a Crow page</title>
<canvas width="300" height="150"></canvas><a id="away" href="/other.html">elsewhere</a>
<script>
window.heard = [];
window.drawn = 0;
const gl = document.querySelector('canvas').getContext('webgl2');
let session = null;
const enter = (kind) => async () => {
  if (session) return;
  session = await navigator.xr.requestSession(kind);
  session.updateRenderState({ baseLayer: new XRWebGLLayer(session, gl) });
  for (const type of ['selectstart', 'selectend', 'select', 'squeezestart', 'squeezeend', 'squeeze'])
    session.addEventListener(type, (e) => heard.push(type + ' ' + e.inputSource.handedness));
  session.addEventListener('end', () => { session = null; });
  const frame = () => { session.requestAnimationFrame(frame); drawn++; gl.clearColor(0, 0.5, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT); };
  session.requestAnimationFrame(frame);
};
window.crow = { gl, vr_supported: async () => true, enter_vr: enter('immersive-vr'), enter_ar: enter('immersive-ar') };
</script>
"""


@unittest.skipUnless(os.path.exists(studio.CHROME), 'no Chrome at %s (LORY_CHROME names another)' % studio.CHROME)
class InChrome(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = os.path.realpath(tempfile.mkdtemp(prefix='headset-test-'))
        for name, text in (('page.html', PAGE), ('other.html', PAGE.replace('elsewhere', 'back')), ('plain.html', '<!doctype html><title>plain</title>nothing of Crow')):
            with open(os.path.join(cls.folder, name), 'w', encoding='utf-8') as f:
                f.write(text)
        cls.server = studio.serving(cls.folder, 0, studio.Headset())
        cls.at = 'http://localhost:%d' % cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.chrome = studio.Chrome(size=(1100, 800))
        cls.tab = cls.chrome.tab()
        for domain in ('Page', 'Runtime', 'Network'):
            cls.tab.ask(domain + '.enable')
        # (the helper somebody has running on its usual port is asked nothing)
        cls.tab.ask('Network.setBlockedURLs', {'urls': ['*://127.0.0.1:%d/*' % studio.PORT, '*://localhost:%d/*' % studio.PORT]})

    @classmethod
    def tearDownClass(cls):
        cls.chrome.close()
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.folder, True)

    def go(self, path):
        """The browser's page is the one at `path` of the server, loaded."""
        self.tab.ask('Page.navigate', {'url': 'about:blank'})
        self.tab.ask('Page.navigate', {'url': self.at + path})
        self.till('location.href !== "about:blank" && document.readyState === "complete"')
        self.tab.said()

    def js(self, code, timeout=30):
        return self.tab.evaluate(code, timeout)

    def till(self, code, most=15):
        end = time.time() + most
        while not self.js(code):
            if time.time() > end:
                raise AssertionError('it never came: ' + code)
            time.sleep(0.05)


class ThePage(InChrome):
    """studio.js: a page of the site opened, entered, left."""

    def opened(self, at='/page.html', more=''):
        self.go('/studio/index.html?helper=http://127.0.0.1:1&at=' + at + more)
        self.till('!!(window.studio && studio.at.sim)')

    def test_only_a_page_of_this_site_is_opened(self):
        for at in ('javascript:parent.slipped%3D1', '%20JavaScript:parent.slipped%3D1', 'java%0Ascript:parent.slipped%3D1', 'data:text/html,<script>parent.slipped%3D1</script>', 'http://example.invalid/', 'https:', 'http://['):
            self.go('/studio/index.html?helper=http://127.0.0.1:1&at=' + at)
            time.sleep(0.3)
            self.assertIsNone(self.js('window.slipped || null'), 'a script in the address ran in the Studio\'s page: ' + at)
            self.assertIsNone(self.js('document.getElementById("page").getAttribute("src")'), at)
            self.assertIn('that page is not of this site', self.js('document.getElementById("status").textContent'), at)
        for at in ('/page.html', '../page.html', self.at + '/page.html'):
            self.opened(at)

    def entered(self, more=''):
        self.opened(more='&enter=vr' + more)
        self.till('studio.at.sim.inside && page.contentWindow.drawn > 3')

    def key(self, type, key, target='window', more=''):
        self.js('%s.dispatchEvent(new KeyboardEvent("%s", { key: "%s", bubbles: true, %s })), 1' % (target, type, key, more))

    def words(self, id):
        return self.js('document.getElementById("%s").textContent' % id)

    def test_a_page_that_goes_to_another_by_itself_is_held_as_it_comes(self):
        self.entered()
        self.js('page.contentWindow.document.getElementById("away").click(), 1')
        self.till('page.contentWindow.location.pathname === "/other.html" && studio.at.win && studio.at.sim && !studio.at.sim.inside')
        self.assertEqual(self.js('document.getElementById("at").value'), '/other.html')
        self.assertFalse(self.js('view.classList.contains("inside")'))
        self.assertEqual(self.js('[document.getElementById("enter").disabled, document.getElementById("leave").disabled]'), [False, True])
        self.js('studio.enter(), 1')
        self.till('studio.at.sim.inside && page.contentWindow.drawn > 3')
        self.assertEqual(self.tab.said(), [])
        # (and one that has no Crow program in it is said to have none, the last page let go of)
        self.js('page.contentWindow.location.href = "/plain.html", 1')
        self.till('page.contentWindow.location.pathname === "/plain.html" && !studio.at.sim')
        self.assertTrue(self.js('document.getElementById("enter").disabled'))

    def test_the_view_alone_enters_the_page_that_came_again(self):
        self.entered('&plain=1')
        self.js('page.contentWindow.location.href = "/other.html", 1')
        self.till('page.contentWindow.location.pathname === "/other.html" && !!studio.at.sim && studio.at.sim.inside && page.contentWindow.drawn > 3')

    def test_a_page_opened_while_another_was_waited_for_is_the_one_held(self):
        self.opened()
        self.js('window.both = Promise.all([studio.open("/plain.html"), new Promise((ok) => setTimeout(ok, 400)).then(() => studio.open("/other.html"))]), 1')
        self.js('both.then(() => 1)', 40)
        self.assertEqual(self.js('[page.contentWindow.location.pathname, !!studio.at.sim, document.getElementById("status").textContent]'), ['/other.html', True, 'open, not in the headset yet: /other.html'])
        self.assertEqual(self.tab.said(), [])

    def test_a_headset_is_followed_once_however_often_that_is_pressed(self):
        self.entered()
        self.js('window.asked = [], window.fetch = (at) => { asked.push(at); return new Promise((ok) => setTimeout(() => ok(new Response(/latest/.test(at) ? "null" : "{}")), 200)); }, 1')
        self.js('(() => { const b = document.getElementById("d-follow"); b.disabled = false; b.click(); b.click(); })(), 1')
        self.till('asked.some((at) => /latest/.test(at))')
        self.js('document.getElementById("d-follow").click(), 1')
        time.sleep(0.5)
        self.js('asked.length = 0, 1')
        time.sleep(1)
        self.assertEqual(self.js('asked'), [])

    def test_a_mirror_put_away_while_a_picture_comes_stays_away(self):
        self.opened()
        self.js("""(() => {
          window.asked = 0;
          const c = document.createElement('canvas'), shot = new Promise((ok) => c.toBlob(ok));
          window.fetch = async (at) => { if (!/shot/.test(at)) return new Response('{}'); asked++; await new Promise((ok) => setTimeout(ok, 300)); return new Response(await shot); };
          document.getElementById('d-mirror').disabled = false;
          document.getElementById('d-mirror').click();
        })(), 1""")
        self.till('asked > 1 && document.getElementById("d-shot").style.display === "block"')
        self.js('(async () => { const n = asked; while (asked === n) await new Promise((ok) => setTimeout(ok, 5)); document.getElementById("d-mirror").click(); })().then(() => 1)')
        time.sleep(0.6)
        self.assertEqual(self.js('[document.getElementById("d-shot").style.display, document.getElementById("d-mirror").textContent, studio.at.mirroring_now]'), ['none', 'Mirror', False])

    def test_the_page_named_is_the_one_opened_though_the_last_went_elsewhere(self):
        self.opened()
        self.js('page.contentWindow.location.href = "/other.html", 1')
        self.till('page.contentWindow.location.pathname === "/other.html" && !!studio.at.sim')
        self.js('studio.open("/page.html").then(() => 1)')
        self.assertEqual(self.js('page.contentWindow.location.pathname'), '/page.html')
        self.assertTrue(self.js('!!studio.at.sim'))

    def test_keys_held_as_the_window_is_left_are_let_go(self):
        for leave in ('window.dispatchEvent(new Event("blur"))', 'window.dispatchEvent(new KeyboardEvent("keydown", { key: "Meta", metaKey: true }))'):
            self.entered()
            for k in ('g', '1', '2', 'w'):
                self.key('keydown', k)
            self.assertEqual(self.js('(({ grip, a, b }) => [grip, a, b])(studio.at.sim.state.hands.right)'), [1, 1, 1])
            self.js(leave + ', 1')
            self.assertEqual(self.js('(({ grip, a, b }) => [grip, a, b])(studio.at.sim.state.hands.right)'), [0, 0, 0], leave)
            self.assertEqual(self.js('studio.at.keys.size'), 0)
            self.assertEqual(self.js('page.contentWindow.heard'), ['squeezestart right', 'squeezeend right', 'squeeze right'])

    def test_a_key_let_go_anywhere_is_let_go(self):
        self.entered()
        self.key('keydown', 'w')
        self.key('keyup', 'w', 'document.getElementById("at")')
        self.assertEqual(self.js('studio.at.keys.size'), 0, 'let go of in a field')
        self.key('keydown', 'w')
        self.js('studio.leave()')
        self.key('keyup', 'w')
        self.assertEqual(self.js('studio.at.keys.size'), 0, 'let go of out of the headset')
        self.js('studio.enter()')
        self.key('keydown', 'w', 'document.getElementById("at")')
        self.assertEqual(self.js('studio.at.keys.size'), 0, 'typed in a field, it walks nobody')

    def test_what_is_kept_is_held_when_its_page_is_left_or_another_opened(self):
        for leave in ('studio.leave()', 'studio.open("/other.html")', 'page.contentWindow.location.href = "/other.html", 1'):
            self.entered()
            self.js('document.getElementById("keep").click(), 1')
            self.till('studio.at.sim.state.keeping.samples.length > 5')
            self.js(leave)
            self.till('!!studio.at.recording')
            self.assertGreater(self.js('studio.at.recording.samples.length'), 5, leave)
            self.assertEqual(self.words('keep'), 'Keep what I do', leave)
            self.assertFalse(self.js('document.getElementById("save").disabled'), leave)

    def test_the_frames_go_on_after_one_that_threw_and_a_stopped_program_is_said(self):
        self.entered()
        self.js('(() => { const gl = page.contentWindow.crow.gl, real = gl.clear; let n = 0; gl.clear = function () { if (++n === 1) throw new Error("once"); return real.apply(this, arguments); }; page.contentWindow.asked = 0; const ask = window.requestAnimationFrame; window.requestAnimationFrame = (f) => { page.contentWindow.asked++; return ask(f); }; })(), 1')
        self.till('page.contentWindow.asked > 20', 5)
        self.js('page.contentWindow.crow.stopped = true, 1')
        self.till('document.getElementById("status").textContent.includes("program stopped")', 5)

    def test_calls_are_counted_in_each_page_opened_while_that_is_ticked(self):
        self.entered()
        self.js('document.getElementById("calls").click(), 1')
        self.till('document.getElementById("cost").textContent.includes("a frame: ")')
        self.js('studio.open("/other.html").then(() => studio.enter())')
        self.till('document.getElementById("cost").textContent.includes("a frame: ")', 5)

    def test_a_walk_into_a_room_seen_through_is_shown_as_one(self):
        self.opened()
        self.js('document.getElementById("walk").value = %s, document.getElementById("run").click(), 1' % json.dumps(json.dumps({'steps': [{'do': 'enter', 'ar': True}, {'do': 'wait', 'frames': 30, 'pause': 20}]})))
        self.till('document.getElementById("walked").textContent === "walked: every step held"')
        self.till('view.classList.contains("inside") && view.classList.contains("ar")', 3)

    def test_the_headset_is_asked_after_once_at_a_time(self):
        # (a cable that does not answer: each asking takes longer than the time to the next)
        self.opened()
        self.js('window.asked = 0, window.fetch = () => { asked++; return new Promise(() => {}); }, document.getElementById("device").open = true, 1')
        time.sleep(7)
        self.assertEqual(self.js('asked'), 1)

    def test_every_control_is_reached_from_the_keyboard(self):
        self.entered()
        self.js('document.querySelectorAll("details").forEach((d) => { d.open = true; }), 1')
        missed = self.js('[...document.querySelectorAll("button, input, select, textarea")].filter((e) => !e.disabled).filter((e) => { e.focus(); return document.activeElement !== e; }).map((e) => e.id || e.textContent)')
        self.assertEqual(missed, [])


class TheHeadset(InChrome):
    """headset.js: a recording made, played back, followed as it is made."""

    def put_on(self):
        """The stand-in page entered in the made-up headset, `sim` its holder's hand on it."""
        self.go('/page.html')
        self.js(studio.read(os.path.join(studio.WEB, 'headset.js')) + '; window.sim = LoryHeadset.simulate(); sim.enter().then(() => sim.pump())')

    def test_a_recording_plays_every_press_it_holds_and_lets_go_of_what_it_held(self):
        # (the last press let go after the last frame kept, as when keeping is stopped just then)
        self.put_on()
        self.js('sim.keep(true); sim.press("right", true); sim.pump(); sim.pump(); sim.press("right", false); sim.pump(); sim.press("left", true); sim.squeeze("left", true); sim.pump(); sim.press("left", false); 1')
        self.js('window.rec = sim.keep(false); sim.squeeze("left", false); heard.length = 0; sim.replay(rec); 1')
        self.js('(() => { for (let i = 0; i < 30 && !sim.played; i++) sim.pump(); })(), 1')
        self.assertEqual(self.js('heard'), ['selectstart right', 'selectend right', 'selectstart left', 'squeezestart left', 'selectend left'])
        self.js('sim.stop(), 1')
        self.assertEqual(self.js('heard.slice(5)'), ['squeezeend left'])
        self.assertEqual(self.js('Object.values(sim.state.hands).map((h) => [h.trigger, h.grip, h.stick, h.a, h.b])'), [[0, 0, [0, 0], 0, 0]] * 2)

    def test_a_recording_stopped_part_way_lets_go_of_the_trigger_with_no_click(self):
        self.put_on()
        self.js('sim.keep(true); sim.press("right", true); sim.stick("right", 0, 1); sim.state.hands.right.a = 1; for (let i = 0; i < 9; i++) sim.pump(); window.rec = sim.keep(false); sim.press("right", false); sim.stick("right", 0, 0); sim.state.hands.right.a = 0; heard.length = 0; 1')
        self.js('sim.replay(rec); sim.pump(); sim.pump(); sim.stop(), 1')
        self.assertEqual(self.js('heard'), ['selectstart right', 'selectend right'])
        self.assertEqual(self.js('[sim.state.hands.right.trigger, sim.state.hands.right.stick, sim.state.hands.right.a]'), [0, [0, 0], 0])

    def test_a_headset_entered_again_holds_nothing_it_held_when_it_was_left(self):
        self.put_on()
        self.js('sim.press("right", true); sim.squeeze("left", true); sim.stick("left", 1, 0); sim.state.hands.right.b = 1; sim.exit().then(() => sim.enter())')
        self.assertEqual(self.js('Object.values(sim.state.hands).map((h) => [h.trigger, h.grip, h.stick, h.a, h.b])'), [[0, 0, [0, 0], 0, 0]] * 2)

    def test_a_press_of_no_hand_in_a_recording_does_not_stop_it(self):
        self.put_on()
        self.js('sim.keep(true); sim.pump(); sim.pump(); window.rec = sim.keep(false); rec.events.push({ t: rec.samples[0].t, type: "selectstart", hand: "none" }); heard.length = 0; sim.replay(rec); sim.pump(); sim.pump(); 1')
        self.assertEqual(self.js('[sim.played, heard.length]'), [True, 0])

    # a real headset's browser stood in for: a session whose frames are handed to it one at a time
    REAL = """
    window.XRSession = class { constructor() { this.heard = {}; this.inputSources = []; this.renderState = { baseLayer: { framebufferWidth: 100, framebufferHeight: 50, getViewport: () => ({ x: 0, y: 0, width: 50, height: 50 }) } }; } addEventListener(type, f) { (this.heard[type] = this.heard[type] || []).push(f); } };
    XRSession.prototype.requestAnimationFrame = function (f) { this.next = f; };
    XRSession.prototype.requestReferenceSpace = function (type) { return Promise.resolve({ type }); };
    window.worn = new XRSession();
    const at = { transform: { matrix: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1.5, 0, 1] } };
    const xr = { getViewerPose: () => Object.assign({ views: [{ eye: 'left', projectionMatrix: at.transform.matrix, transform: at.transform }] }, at), getPose: () => null };
    const draw = () => { worn.requestAnimationFrame(draw); };
    window.clock = 1000;
    window.frames_of = (n) => { for (let i = 0; i < n; i++) { clock += 14; worn.next(clock, xr); } };
    window.pulled = (type) => { for (const f of worn.heard[type] || []) f({ inputSource: { handedness: 'right' } }); };
    LoryHeadset.record({ most: 100 });
    """

    def test_a_long_recording_keeps_the_presses_of_the_frames_it_keeps_alone(self):
        self.go('/page.html')
        self.js(studio.read(os.path.join(studio.WEB, 'headset.js')) + self.REAL + 'draw(); worn.requestReferenceSpace("local").then(() => frames_of(2))')
        self.js('for (let i = 0; i < 300; i++) { pulled("selectstart"); frames_of(1); pulled("selectend"); frames_of(1); } 1')
        self.assertEqual(self.js('LoryHeadset.take().told.frames'), 100)
        self.assertLessEqual(self.js('LoryHeadset.take().told.events'), 100)
        self.assertEqual(self.js('(() => { const r = LoryHeadset.take().recording; return r.events.filter((e) => e.t < r.samples[0].t).length; })()'), 0)

    def test_what_is_followed_gives_each_press_once_and_none_from_before(self):
        self.go('/page.html')
        self.js(studio.read(os.path.join(studio.WEB, 'headset.js')) + self.REAL + 'draw(); worn.requestReferenceSpace("local").then(() => frames_of(3))')
        self.js('pulled("selectstart"); frames_of(1); pulled("selectend"); frames_of(2); window.given = []; window.since = 0; window.poll = () => { const r = LoryHeadset.latest(since); given.push(...r.events.map((e) => e.type)); since = r.since || r.sample.t; }; poll(); 1')
        self.assertEqual(self.js('given'), [], 'the presses made before it was followed are not made again')
        self.js('pulled("selectstart"); poll(); pulled("selectend"); poll(); poll(); frames_of(1); poll(); pulled("selectstart"); pulled("selectend"); frames_of(2); poll(); poll(); 1')
        self.assertEqual(self.js('given'), ['selectstart', 'selectend'] * 2)


class TheWalk(InChrome):
    """walk.js: a step that did nothing, or a page that broke, is no step that held."""

    def walked(self, steps, page='/page.html', **more):
        """A walk of the stand-in, taken as `studio.py walk` takes one: each step's `ok` and what it said."""
        self.go(page)
        self.js(''.join(studio.read(os.path.join(studio.WEB, f)) + '\n' for f in ('headset.js', 'walk.js')) + 'LoryHeadset.simulate(); 1')
        got = json.loads(self.js('LoryWalk.run(%s, %s).then((out) => { out.shots = Object.keys(out.shots); return JSON.stringify(out); })' % (json.dumps({'steps': steps}), json.dumps(more)), 60))
        self.assertEqual(got['ok'], all(s['ok'] for s in got['steps']))
        return [(s['do'], s['ok'], s['said']) for s in got['steps']]

    def fails(self, steps, words):
        """The last of the steps, and no other, fails and says so."""
        got = self.walked(steps)
        self.assertEqual([ok for _, ok, _ in got], [True] * (len(steps) - 1) + [False], got)
        self.assertIn(words, got[-1][2])

    def test_a_walk_of_every_kind_of_step_holds(self):
        point, there = [0, 1, -2], [1, 1, -2]
        rec = self.kept([[0, 0.5]] * 4)
        for do, ok, said in self.walked([
                {'do': 'head', 'turn': 5}, {'do': 'enter'}, {'do': 'wait'}, {'do': 'until', 'js': 'page.drawn > 5'}, {'do': 'look', 'at': point}, {'do': 'hand', 'x': 0.1}, {'do': 'aim', 'at': point},
                {'do': 'press', 'at': point}, {'do': 'press'}, {'do': 'down', 'through': [0.5, 0.5]}, {'do': 'up'}, {'do': 'drag', 'at': point, 'to': {'at': there}},
                {'do': 'drag', 'through': [0.2, 0.5], 'to': {'through': [0.7, 0.5]}, 'grip': True}, {'do': 'drag', 'at': point, 'grip': True, 'stick': 1}, {'do': 'squeeze'}, {'do': 'stick', 'y': 1}, {'do': 'button', 'which': 'b'},
                {'do': 'check', 'js': 'sim.inside'}, {'do': 'shot'}, {'do': 'cost', 'frames': 5}, {'do': 'count'}, {'do': 'replay', 'recording': rec, 'pace': 'fast'}, {'do': 'leave'}]):
            self.assertTrue(ok, (do, said))

    def kept(self, sticks):
        """A recording of as many frames as `sticks`, the head and the right hand still."""
        hand = lambda stick: {'r': [0.2, 1, -0.3, 0, 0, 0, 1], 'b': [0, 0, 0, 0, 0, 0], 'a': [0, 0] + stick, 'bare': False}
        return {'samples': [{'t': 10 * i, 'c': 1, 'h': [0, 1.2, 0, 0, 0, 0, 1], 'k': {'right': hand(s)}} for i, s in enumerate(sticks)], 'events': []}

    def test_a_walk_of_no_steps_is_refused(self):
        for walk in ('{}', '{steps: []}', '{step: [{do: "check", js: "false"}]}', '{steps: {}}'):
            self.go('/page.html')
            self.js(studio.read(os.path.join(studio.WEB, 'headset.js')) + studio.read(os.path.join(studio.WEB, 'walk.js')) + '; 1')
            with self.assertRaisesRegex(studio.Refused, 'the walk has no steps'):
                self.js('LoryWalk.run(%s)' % walk)

    def test_a_program_that_stopped_fails_the_step_it_stopped_in_and_ends_the_walk(self):
        got = self.walked([{'do': 'enter'}, {'do': 'js', 'js': '(page.crow.stopped = true, 1)'}, {'do': 'cost', 'under': 5}, {'do': 'leave'}])
        self.assertEqual([ok for _, ok, _ in got], [True, False])
        self.assertIn('the page\'s program stopped', got[-1][2])

    def test_a_step_that_needs_the_headset_fails_out_of_it(self):
        for step in ({'do': 'press', 'at': [0, 1, -2]}, {'do': 'down'}, {'do': 'up'}, {'do': 'drag', 'at': [0, 1, -2], 'to': {'at': [1, 1, -2]}}, {'do': 'squeeze'}, {'do': 'stick', 'y': 1}, {'do': 'button'},
                     {'do': 'cost', 'under': 5}, {'do': 'count', 'draws': 0}, {'do': 'replay', 'recording': self.kept([[0, 0]])}):
            self.fails([{'do': 'wait', 'frames': 2}, step], 'not in its headset')

    def test_a_step_that_says_nothing_to_do_fails(self):
        enter = {'do': 'enter'}
        for step, words in (({'do': 'aim', 'onn': 'Catalog'}, '`aim` takes'), ({'do': 'head', 'yaw': 5}, '`head` takes'), ({'do': 'hand', 'hand': 'left'}, '`hand` takes'), ({'do': 'stick', 'frames': 4}, '`stick` takes'),
                            ({'do': 'button', 'which': 'y'}, '`button` is'), ({'do': 'drag', 'at': [0, 1, -2]}, '`drag` goes'), ({'do': 'drag', 'at': [0, 1, -2], 'to': {'through': [0, 0]}}, '`drag` goes'),
                            ({'do': 'replay', 'recording': {'samples': [], 'events': []}}, 'holds no frames'), ({'done': 'wait'}, 'there is no step'), (None, 'there is no step'), ({'do': 'constructor'}, 'there is no step')):
            self.fails([enter, step], words)

    def test_sizes_are_not_held_where_the_page_names_nothing(self):
        none = {'do': 'js', 'js': '(page.lory_targets = () => [{name: "words", kind: "text", quad: [[0, 1, -1], [1, 1, -1], [1, 0, -1], [0, 0, -1]]}], 1)'}
        self.fails([{'do': 'enter'}, none, {'do': 'targets', 'kind': 'text'}, {'do': 'targets', 'kind': 'target', 'note': True}, {'do': 'targets', 'kind': 'target'}], 'names nothing to measure')

    def test_calls_counted_before_a_walk_are_counted_after_it(self):
        self.walked([{'do': 'enter'}, {'do': 'js', 'js': '(sim.count(true), 1)'}, {'do': 'count'}])
        self.assertTrue(self.js('!!LoryHeadset.now.state.counting'))
        self.walked([{'do': 'enter'}, {'do': 'count'}])
        self.assertFalse(self.js('!!LoryHeadset.now.state.counting'))


class TheShell(InChrome):
    """`studio.py walk` and `profile`: a walk file taken in a browser of their own."""

    def shell(self, what, walk, *more):
        """What the command came to and said, for a walk written out as JSON (or as the text given)."""
        file = os.path.join(self.folder, 'a walk.json')
        with open(file, 'w', encoding='utf-8') as f:
            f.write(walk if isinstance(walk, str) else json.dumps(walk))
        r = subprocess.run([sys.executable, '-I', '-B', os.path.join(studio.HERE, 'studio.py'), what, file] + list(more), capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def walk(self, steps):
        return {'name': 'a walk', 'at': self.at + '/page.html', 'steps': steps}

    def shots(self):
        folder = os.path.join(self.folder, 'a walk.shots')
        return sorted(os.listdir(folder)) if os.path.isdir(folder) else []

    def test_a_file_that_is_no_walk_is_refused_in_a_line(self):
        for walk, words in (('[1, 2]', 'an object with its "steps"'), ('{"steps"', 'not JSON'), ({'at': self.at + '/page.html'}, 'the walk has no steps'), ({'steps': [{'do': 'enter'}]}, 'says no page to walk'),
                            (dict(self.walk([{'do': 'enter'}]), recordings={'one': 'no such file.json'}), 'the walk\'s recording "one" cannot be read')):
            code, said = self.shell('walk', walk)
            self.assertEqual(code, 2, said)
            self.assertIn(words, said)
            self.assertNotIn('Traceback', said)

    def test_a_page_that_cannot_be_reached_is_said_at_once(self):
        began = time.time()
        code, said = self.shell('walk', dict(self.walk([{'do': 'enter'}]), at='http://localhost:1/'))
        self.assertEqual(code, 2)
        self.assertIn('the page could not be opened', said)
        self.assertLess(time.time() - began, 15)

    def test_a_picture_is_kept_once_and_held_to_after_but_not_of_a_program_that_stopped(self):
        shot = {'do': 'shot', 'name': 'ahead', 'wide': 60}
        stop = {'do': 'js', 'js': '(page.crow.gl.clear = () => { page.crow.stopped = true; }, 1)'}
        code, said = self.shell('walk', self.walk([{'do': 'enter'}, stop, shot]))
        self.assertEqual((code, self.shots()), (1, []), said)
        code, said = self.shell('walk', self.walk([{'do': 'enter'}, shot]))
        self.assertEqual((code, self.shots()), (0, ['ahead.png']), said)
        self.assertIn('ahead: as kept', self.shell('walk', self.walk([{'do': 'enter'}, shot]))[1])
        red = {'do': 'js', 'js': '(page.crow.gl.clearColor = () => page.WebGL2RenderingContext.prototype.clearColor.call(page.crow.gl, 1, 0, 0, 1), 1)'}
        code, said = self.shell('walk', self.walk([{'do': 'enter'}, red, shot]))
        self.assertEqual(code, 1, said)
        self.assertIn('differs from the one kept in 100.00% of its dots', said)

    def test_a_profile_is_of_a_walk_that_came_to_its_end(self):
        code, said = self.shell('profile', self.walk([{'do': 'enter'}, {'do': 'aim'}, {'do': 'wait', 'frames': 30}]), '--frames', '20')
        self.assertEqual(code, 2, said)
        self.assertIn('did not come to its end', said)
        code, said = self.shell('profile', self.walk([{'do': 'enter'}, {'do': 'wait'}]), '--frames', '20')
        self.assertEqual(code, 0, said)


if __name__ == '__main__':
    unittest.main()
