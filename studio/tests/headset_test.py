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
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import studio  # noqa: E402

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
        for domain in ('Page', 'Runtime'):
            cls.tab.ask(domain + '.enable')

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
        self.go('/studio/index.html?at=' + at + more)
        self.till('!!(window.studio && studio.at.sim)')

    def test_only_a_page_of_this_site_is_opened(self):
        for at in ('javascript:parent.slipped%3D1', '%20JavaScript:parent.slipped%3D1', 'java%0Ascript:parent.slipped%3D1', 'data:text/html,<script>parent.slipped%3D1</script>', 'http://example.invalid/', 'https:', 'http://['):
            self.go('/studio/index.html?at=' + at)
            time.sleep(0.3)
            self.assertIsNone(self.js('window.slipped || null'), 'a script in the address ran in the Studio\'s page: ' + at)
            self.assertIsNone(self.js('document.getElementById("page").getAttribute("src")'), at)
            self.assertIn('that page is not of this site', self.js('document.getElementById("status").textContent'), at)
        for at in ('/page.html', '../page.html', self.at + '/page.html'):
            self.opened(at)


if __name__ == '__main__':
    unittest.main()
