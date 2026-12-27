#!/usr/bin/env python3
"""lory.geometry in a real browser: the geometry example (examples/geometry,
built for the web first: `crow build --target web main.co` there) driven in
headless Chrome. Its first picture is the torus knot, solid, with its edges
drawn over it as lines; a drag across the scene turns it; Tab and ArrowDown
choose the next shape in the list (the capsule); Tab to the Edges toggle and
Space take its lines away. The page keeps the drawing at each stage and
measures the scene's box in it: how much of the box the shape covers, how
far each stage's picture is from the last, and how many of the box's pixels
are the edges' near-white. It says what it found in its title, which this
script reads.

Then tests/geometry/scaled.co, which this script builds (CROW names the crow
to build with, else the one on PATH): a knot drawn through matrices that
scale each axis by its own number, or mirror one, on the left, and the same
solid made of its own corners and normals on the right. The two halves of
each picture are held to each other: a surface is lit the same however it
came to its shape.

    python3 -I tests/geometry/browser.py      (from the repository's root)

Nothing is installed: the browser is this Mac's Chrome (LORY_CHROME names
another), and the rest is Python's own library.
"""
import functools
import html
import http.server
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUILD = os.path.join(ROOT, 'examples', 'geometry', 'main_web')
CHROME = os.environ.get('LORY_CHROME') or '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
# (held to this machine: it uses no proxy, and any other host is one it cannot find, so neither the page nor the
# browser itself sends anything out)
HELD = ['--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost']

# The page drives the program by hand (`manual`): frames stepped, input given
# between them, the drawing kept after each stage. The scene's box is the
# example's: right of its 300-pixel panel and 24 pixels in from the page's
# edges (at one drawing pixel a CSS pixel, as headless Chrome draws).
DRIVER = """<!DOCTYPE html><html><head><title>waiting</title>
<script>(async () => { for (let i = 0; i < 4000 && document.title === 'waiting'; i++) await (await fetch('/wait')).text(); })();</script>
<style>html,body{margin:0;height:100%;background:#000}canvas{display:block;width:100vw;height:100vh}</style>
</head><body><canvas id="c"></canvas><script src="crow.js"></script><script>
const canvas = document.getElementById('c');
Crow.start({ canvas, module: 'main.wasm', manual: true, keep: true }).then((page) => {
  let t = 0;
  const step = (n) => { for (let i = 0; i < (n || 1); i++) { t += 16; page.step(t); } };
  const at = (type, x, y) => page.give({ type, device: 'mouse', id: 1, x, y, button: 0, shift: false, ctrl: false, alt: false, meta: false });
  const key = (k, code) => page.give({ type: 'key', key: k, code: code || k, shift: false, ctrl: false, alt: false, meta: false });
  const kept = () => { const c2 = document.createElement('canvas'); c2.width = canvas.width; c2.height = canvas.height;
    const x = c2.getContext('2d'); x.drawImage(canvas, 0, 0); return x.getImageData(0, 0, c2.width, c2.height).data; };
  const w = () => canvas.width, h = () => canvas.height;
  const box = () => [348, 24, w() - 24, h() - 24];
  const ground = (a) => { const i = ((box()[1] + 4) * w() + box()[0] + 4) * 4; return [a[i], a[i + 1], a[i + 2]]; };
  const covered = (a) => { const g = ground(a), b = box(); let n = 0, all = 0;
    for (let y = b[1]; y < b[3]; y++) for (let x = b[0]; x < b[2]; x++) { const i = (y * w() + x) * 4; all++;
      if (Math.abs(a[i] - g[0]) + Math.abs(a[i + 1] - g[1]) + Math.abs(a[i + 2] - g[2]) > 30) n++; }
    return n / all; };
  const pale = (a) => { const b = box(); let n = 0;
    for (let y = b[1]; y < b[3]; y++) for (let x = b[0]; x < b[2]; x++) { const i = (y * w() + x) * 4;
      if (a[i] > 225 && a[i + 1] > 225 && a[i + 2] > 225) n++; }
    return n; };
  const apart = (a, c) => { const b = box(); let s = 0, n = 0;
    for (let y = b[1]; y < b[3]; y++) for (let x = b[0]; x < b[2]; x++) { const i = (y * w() + x) * 4;
      s += (Math.abs(a[i] - c[i]) + Math.abs(a[i + 1] - c[i + 1]) + Math.abs(a[i + 2] - c[i + 2])) / 3; n++; }
    return n ? s / n : 0; };
  step(3);
  const first = kept();
  at('down', 620, 350); step(); at('move', 720, 360); step(); at('up', 720, 360); step(2);
  const turned = kept();
  key('Tab'); step(); key('ArrowDown'); step(3);
  const chosen = kept();
  for (let i = 0; i < 6; i++) { key('Tab'); step(); }
  key(' ', 'Space'); step(3);
  const bare = kept();
  document.title = JSON.stringify({ stopped: page.stopped, size: [w(), h()],
    covered: covered(first), turned: apart(first, turned), chosen: apart(turned, chosen),
    pale_with_edges: pale(chosen), pale_without: pale(bare), covered_without: covered(bare) });
});
</script></body></html>
"""


SCALED = os.path.join(ROOT, 'tests', 'geometry', 'scaled.co')
PAIRS = ['stretched', 'mirrored', 'physical', 'matte', 'front', 'back']

# Each pair is a frame at its own second (tests/geometry/scaled.co); its left
# half is held to its right, over the dots either one's shape covers.
HALVES = """<!DOCTYPE html><html><head><title>waiting</title>
<script>(async () => { for (let i = 0; i < 4000 && document.title === 'waiting'; i++) await (await fetch('/wait')).text(); })();</script>
<style>html,body{margin:0;height:100%;background:#000}canvas{display:block;width:100vw;height:100vh}</style>
</head><body><canvas id="c"></canvas><script src="crow.js"></script><script>
const canvas = document.getElementById('c');
Crow.start({ canvas, module: 'scaled.wasm', manual: true, keep: true }).then((page) => {
  const found = [];
  for (let k = 0; k < PAIRS; k++) {
    page.step(k * 1000 + 16); page.step(k * 1000 + 32);
    const c2 = document.createElement('canvas'); c2.width = canvas.width; c2.height = canvas.height;
    const x2 = c2.getContext('2d'); x2.drawImage(canvas, 0, 0);
    const a = x2.getImageData(0, 0, c2.width, c2.height).data, w = c2.width, half = Math.floor(w / 2);
    const off = (i) => Math.max(Math.abs(a[i] - 0x20), Math.abs(a[i + 1] - 0x24), Math.abs(a[i + 2] - 0x2c));
    let covered = 0, apart = 0, far = 0;
    for (let y = 0; y < c2.height; y++) for (let x = 0; x < half; x++) {
      const i = (y * w + x) * 4, j = i + half * 4;
      if (off(i) < 8 && off(j) < 8) continue;
      const d = Math.max(Math.abs(a[i] - a[j]), Math.abs(a[i + 1] - a[j + 1]), Math.abs(a[i + 2] - a[j + 2]));
      covered++; apart += d; if (d > 24) far++;
    }
    found.push({ covered: covered / (half * c2.height), apart: covered ? apart / covered : 0, far: covered ? far / covered : 0 });
  }
  document.title = JSON.stringify({ stopped: page.stopped, found });
});
</script></body></html>
""".replace('PAIRS', str(len(PAIRS)))


class Quiet(http.server.SimpleHTTPRequestHandler):
    """The folder's files, and `/wait`, answered a moment later: a request on
    its way holds the browser's clock, which runs ahead of the wall's while
    the program is made ready, so the page is not taken before it has said
    what it found."""
    extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map, **{'.wasm': 'application/wasm'})

    def log_message(self, *words):
        pass

    def do_GET(self):
        if self.path != '/wait':
            return super().do_GET()
        time.sleep(0.025)
        self.send_response(200)
        self.send_header('Content-Length', '0')
        self.end_headers()


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def page_said(build, module, driver):
    """What the driver page says it found, driving a web build's module."""
    folder = tempfile.mkdtemp(prefix='lory-geometry-browser-')
    try:
        shutil.copy(os.path.join(build, 'crow.js'), folder)
        shutil.copy(os.path.join(build, module), folder)
        with open(os.path.join(folder, 'drive.html'), 'w') as f:
            f.write(driver)
        port = free_port()
        server = http.server.ThreadingHTTPServer(('127.0.0.1', port), functools.partial(Quiet, directory=folder))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        dom = subprocess.run([CHROME, '--headless=new', *HELD, '--use-angle=swiftshader', '--enable-unsafe-swiftshader',
                              '--window-size=900,700', f'--user-data-dir={folder}/profile',
                              '--virtual-time-budget=20000', '--dump-dom',
                              f'http://127.0.0.1:{port}/drive.html'],
                             capture_output=True, text=True, timeout=300).stdout
        server.shutdown()
        title = re.search(r'<title>(.*?)</title>', dom, re.S)
        said = html.unescape(title.group(1)) if title else ''
        if not said.startswith('{'):
            print('✗ the page said nothing of what it found:', said[:200] or dom[:200])
            return None
        return json.loads(said)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def scales():
    """The knot scaled and mirrored by matrices, held to the same solids."""
    crow = os.environ.get('CROW') or shutil.which('crow')
    beside = os.path.dirname(SCALED)    # (the page is written where crow is run)
    built = subprocess.run([crow, 'build', '--target', 'web', os.path.basename(SCALED)], cwd=beside, capture_output=True, text=True)
    if built.returncode != 0:
        print('✗ tests/geometry/scaled.co does not build:\n' + (built.stderr or built.stdout)[-2000:])
        return 1
    got = page_said(os.path.join(beside, 'scaled_web'), 'scaled.wasm', HALVES)
    if got is None:
        return 1
    failures = []
    if got['stopped']:
        failures.append(f"the program stopped: {got['stopped']}")
    for name, pair in zip(PAIRS, got['found']):
        print(f"{name}: {pair['covered'] * 100:.1f}% of the half covered, {pair['apart']:.2f} apart a dot, "
              f"{pair['far'] * 100:.2f}% of them far apart")
        if pair['covered'] < 0.03:
            failures.append(f'the {name} knot is not drawn')
        if pair['apart'] > 2.0 or pair['far'] > 0.01:
            failures.append(f'the {name} knot is not lit as the same solid is')
    for f in failures:
        print('✗', f)
    if not failures:
        print('✓ a knot scaled and mirrored by its matrix is lit as the same solid of its own corners')
    return 1 if failures else 0


def main():
    if not os.path.exists(os.path.join(BUILD, 'main.wasm')):
        print('no build: run `crow build --target web main.co` in examples/geometry first')
        return 1
    got = page_said(BUILD, 'main.wasm', DRIVER)
    if got is None:
        return 1
    print(f"at {got['size'][0]}x{got['size'][1]}: the knot covers {got['covered'] * 100:.1f}% of the scene; "
          f"turned, the scene moves {got['turned']:.1f} a pixel; the next shape, {got['chosen']:.1f}; "
          f"{got['pale_with_edges']} pixels are its edges' white, {got['pale_without']} once they are taken away")
    failures = []
    if got['stopped']:
        failures.append(f"the program stopped: {got['stopped']}")
    if got['covered'] < 0.03:
        failures.append('the scene shows no shape')
    if got['turned'] < 1.0:
        failures.append('a drag across the scene did not turn it')
    if got['chosen'] < 1.0:
        failures.append('Tab and ArrowDown did not choose another shape')
    if got['pale_with_edges'] < 200:
        failures.append('no edges are drawn over the shape')
    if got['pale_without'] > got['pale_with_edges'] * 0.2:
        failures.append('the Edges toggle did not take the edges away')
    if got['covered_without'] < 0.03:
        failures.append('the shape went with its edges')
    for f in failures:
        print('✗', f)
    if not failures:
        print('✓ geometry in a browser: the knot is drawn with its edges, turned by a drag, '
              'the next shape chosen by keys, and its edges taken away by the toggle')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(max(main(), scales()))
