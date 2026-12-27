#!/usr/bin/env python3
"""The window's host page, checked in headless Chrome.

    python3 -I tests/window/browser.py [--port PORT] [WEB]

WEB is the folder of the host page (index.html and room.js),
packages/window/web by default. The real page's side of the window is all
that is checked: the room's program is a stand-in, which keeps what the
host tells it and says what a program would print (`@at`, `@down`, `@up`,
`@typed`, …), so nothing is built. A small site of this script's own is
served on a free port of this Mac's own address (or on PORT), beside
another site on a port of its own (or on PORT + 1), and this Mac's Chrome
(LORY_CHROME names another) opens it headless, with a headset made up by
the stand-in. Each page of the site is opened in a room, and:

  - what its picture shows (read back from the canvas's own textures) lies
    where the page has it, in the page's colours, whatever the page holds
    before it: an image, a held page, a sheet for print or for a narrow
    window, a sheet made by a script, a root with a theme, words from right
    to left, marks that are none of XML's, a card that fades in, parts as
    tall as a window the page stands over the foot of;
  - a page as tall as its window does not grow with its frame, and a block
    that changes by itself is pictured again where it stands;
  - a question asked over a long page is brought into the window, what it
    covers is not pressed, and the window goes back when the last asked is
    answered; a dialog that is a part of the page itself moves nothing;
  - the room stays on its own site: no page or program of another's;
  - a press, a choice, a slider and typed words do to the page what its
    reader's own hand would, and Cancel leaves a field as it was;
  - a page left in the middle of a word or of a slider's drag, for one
    that is slow to come, stops nothing;
  - a headset that is refused is said, and one left in the middle of a
    press leaves nothing held.

Python's own library alone is used; nothing is installed or downloaded.
"""
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, '..', '..', 'packages', 'window', 'web')
CHROME = os.environ.get('LORY_CHROME') or '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
# (held to this machine: it uses no proxy, and any other host is one it cannot find, so neither the page nor the
# browser itself sends anything out)
HELD = ['--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost']

# ---- the site ----


def page(body, head='', root=''):
    return ('<!doctype html><html lang="en"' + root + '><head><meta charset="utf-8"><title>A page</title><style>'
            'body{margin:0;background:#fff;font:16px sans-serif}main{padding:20px}#spot{width:200px;height:40px;'
            'background:rgb(255,0,0)}</style>' + head + '</head><body>' + body + '</body></html>')


SPOT = '<div id="spot"></div>'
CONFIRM = ('<style>.asked{position:fixed;inset:0;display:flex;align-items:center;justify-content:center;'
           'background:rgba(0,0,0,.4)}.asked div{background:#fff;padding:20px}.asked button{width:300px;height:60px}'
           '</style>')
ASKS = ("const d=document.createElement('div');d.className='asked';d.setAttribute('role','alertdialog');"
        "d.innerHTML='<div><button id=yes>Yes</button></div>';document.body.append(d);"
        "d.querySelector('button').onclick=()=>{document.title='answered';d.remove()}")
PAGES = {
    '/plain.html': page('<main>' + SPOT + '<p><a id="far" href="OTHER/plain.html">another site</a></p></main>'),
    '/image.html': page('<main><img src="/pic.svg" alt=""><br><img src="OTHER/pic.svg" alt="">' + SPOT + '</main>'),
    '/pic.svg': '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120"><rect width="200" height="120" fill="#00f"/></svg>',
    '/held.html': page('<main><iframe src="/plain.html" width="300" height="150"></iframe>' + SPOT + '</main>'),
    '/noscript.html': page('<main><noscript><p style="height:90px">Turn scripts on.</p></noscript>' + SPOT + '</main>'),
    '/print.html': page('<main><p class="no-print">Only here.</p>' + SPOT + '</main>',
                        '<link rel="stylesheet" media="print" href="/print.css"><style>@import url("/print.css") print;</style>'),
    '/print.css': '.no-print{display:none}#spot{background:#000}',
    '/narrow.html': page('<main><div class="wide"></div>' + SPOT + '</main>',
                         '<style>.wide{height:10vw}@media (max-width:900px){#spot{background:rgb(0,170,0)}}'
                         '@media (min-width:1500px){.wide{height:300px}}</style>'),
    '/themed.html': page('<main>' + SPOT + '</main>', '<style>html[data-theme="dark"] #spot{background:rgb(0,0,255)}</style>',
                         ' data-theme="dark"'),
    '/made.html': page('<main>' + SPOT + '</main><script>const s=new CSSStyleSheet();s.replaceSync("#spot{background:rgb(0,0,255);'
                       'margin-top:70px}");document.adoptedStyleSheets=[s]</script>'),
    '/percent.html': page('<main><h1 style="margin:0;height:60px">Head</h1><section style="min-height:100%">words</section>' + SPOT + '</main>',
                          '<style>html,body,main{height:100%;box-sizing:border-box}</style>'),
    '/foot.html': page('<main><h1 style="margin:0;height:60px">Head</h1><section style="min-height:100vh">words</section></main>'
                       '<div id="spot" style="position:fixed;left:40px;bottom:0"></div>'),
    '/leaves.html': page('<main><p><input id="word" value=""></p><p><input id="slide" type="range" min="0" max="100" value="0" '
                         'style="width:300px"></p></main>'),
    '/slow.html': page('<main><p>slow</p><img src="/slow.svg" alt=""></main>'),
    '/right.html': page('<main><p>words</p>' + SPOT + '</main>', '', ' dir="rtl"'),
    '/odd.html': page('<main><!-- one -- two --><p @click="go" :class="all">words</p>' + SPOT + '</main>'),
    '/fades.html': page('<main>' + SPOT + '</main>', '<style>#spot{animation:in 1s}@keyframes in{from{opacity:0}}</style>'),
    '/full.html': page('<main><h1>Head</h1><section style="min-height:100vh">' + SPOT + '</section></main>'),
    '/ticks.html': page('<main><p>words</p><div id="spot" style="display:flow-root">1</div></main>'),
    '/asks.html': page('<main><button id="wipe" onclick="' + ASKS + '">Wipe</button><div style="height:4000px"></div>'
                       '<p>The foot.</p></main>', CONFIRM),
    '/steps.html': page('<main><button id="wipe" onclick="ask(\'first\')">Wipe</button><div style="height:4000px"></div><p>The foot.</p>'
                        '</main><script>function ask(id){const d=document.createElement("div");d.className="asked";'
                        'd.setAttribute("role","dialog");d.innerHTML="<div><button id="+id+">"+id+"</button></div>";document.body.append(d);'
                        'd.querySelector("button").onclick=()=>{if(id==="first"){d.remove();ask("next")}else if(id==="next")ask("over");'
                        'else d.remove()};d.addEventListener("leave",()=>d.remove())}</script>', CONFIRM),
    '/shows.html': page('<main><h1>Dialogs</h1><div style="height:3000px"></div><section role="dialog"><button id="spot">As one looks</button>'
                        '</section><div style="height:3000px"></div></main>'),
    '/covered.html': page('<main><div style="display:grid;place-items:center;height:300px"><button id="under" style="width:100px;'
                          'height:30px" onclick="document.title=\'pressed under\'">Row</button></div></main><div class="asked" '
                          'role="dialog"><div><button id="yes" onclick="document.title=\'answered\'">Yes</button></div></div>', CONFIRM),
    '/side.html': page('<nav style="float:left;width:150px"><a href="/plain.html">Nineteen letters ok\U0001F4C8 and more</a></nav>'
                       '<main style="margin-left:150px">' + SPOT + '</main>'),
    '/fields.html': page(
        '<main><p><input id="kept" readonly value="kept"> <input id="off" disabled value="off"> '
        '<input id="off_slide" type="range" disabled value="0" style="width:200px"></p>'
        '<p><input id="slide" type="range" min="0" max="1" step="any" value="0" style="width:300px"></p>'
        '<p><select id="pick"><option disabled selected>Choose</option><option>Alpha</option><option>Beta</option></select></p>'
        '<p><input id="when" type="datetime-local" value="2026-11-06T10:15"></p><p><input id="five" maxlength="5"></p>'
        '<p><input id="secret" type="password" value="hidden words"></p>'
        '<form onsubmit="document.title=\'sent\';return false"><p><textarea id="long"></textarea></p>'
        '<p><input id="word" value="as it was"></p><p><button disabled>Send</button></p></form>'
        '<p><input id="kin"><span id="heard"></span></p></main>'
        # (a library that knows its field's changes by the value it last put there itself)
        "<script>const el=document.getElementById('kin'),own=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value');"
        "let last='';Object.defineProperty(el,'value',{get(){return own.get.call(this)},set(v){last=''+v;own.set.call(this,v)}});"
        "el.addEventListener('input',()=>{const now=own.get.call(el);if(now!==last){last=now;"
        "document.getElementById('heard').textContent=now}});let n=0;"
        "document.getElementById('slide').addEventListener('input',()=>{document.body.dataset.inputs=++n})</script>"),
}

# ---- the stand-in for the room's program, and for a headset ----

LOADER = """'use strict';
const told = [];
const headset = Object.assign(new EventTarget(), { inputSources: [] });
Object.defineProperty(navigator, 'xr', { value: {
  isSessionSupported: async (kind) => kind === 'immersive-vr',
  requestSession: async () => { if (window.parent.refused) throw new Error('not now'); return headset; },
} });
const Crow = { start: async (options) => {
  window.stand_in = { told, headset, module: options.module, says: (line) => options.said('log', line), gl: options.canvas.getContext('webgl2') };
  return {
    gl: window.stand_in.gl,
    give: (event) => told.push(JSON.parse(event.text)),
    enter_vr: () => navigator.xr.requestSession('immersive-vr', {}),
    vr_supported: async () => true,
  };
} };
"""

# ---- what is done in each room ----

WATCH = """<!doctype html><meta charset="utf-8"><title>window check</title><style>body{margin:0}iframe{border:0;width:900px;height:760px;display:block}</style><body>
<script>
'use strict';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const until = async (what, ms = 8000) => {
  for (const end = performance.now() + ms; performance.now() < end; await wait(20)) { const v = what(); if (v) return v; }
  return null;
};

// a room opened at a page, its program the stand-in
async function room(at, more = '') {
  const app = document.createElement('iframe');
  app.src = '/room/index.html?at=' + encodeURIComponent(at) + more;
  document.body.replaceChildren(app);
  await new Promise((r) => app.addEventListener('load', r, { once: true }));
  const w = app.contentWindow, said = w.document.getElementById('said'), frame = w.document.getElementById('page');
  const s = await until(() => w.stand_in);
  const r = { s, w, page: () => frame.contentDocument, says: s.says };
  r.all = (t) => s.told.filter((m) => m.t === t);
  r.last = (t) => r.all(t).pop();
  r.said = () => (said.style.display === 'block' ? said.textContent : '');
  r.el = (id) => r.page().getElementById(id);
  // where a thing of the page is, from the left of its main column
  r.at = (id, along = 0.5) => { const b = r.el(id).getBoundingClientRect(); return [Math.round(b.left + b.width * along - (r.page().querySelector('nav') ? 150 : 0)), Math.round(b.top + b.height / 2)]; };
  r.press = (id, along) => { const at = r.at(id, along).join(' '); r.says('@at ' + at); r.says('@down ' + at); r.says('@up ' + at); };
  r.type = (id, words) => { const n = r.all('ask').length; r.press(id); if (r.all('ask').length === n) return null; r.says('@typed ' + JSON.stringify(words)); return r.last('ask'); };
  // a dot of the page's picture, from the texture its tile is in
  r.dot = ([x, y]) => {
    const gl = s.gl, buffer = gl.createFramebuffer(), rgba = new Uint8Array(4), tile = r.last('page').tile;
    gl.activeTexture(gl.TEXTURE0 + 8 + Math.floor(y / tile));
    gl.bindFramebuffer(gl.FRAMEBUFFER, buffer);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, gl.getParameter(gl.TEXTURE_BINDING_2D), 0);
    gl.readPixels(x * 2, (y % tile) * 2, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, rgba);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.activeTexture(gl.TEXTURE0);
    gl.deleteFramebuffer(buffer);
    return 'rgb(' + rgba[0] + ', ' + rgba[1] + ', ' + rgba[2] + ')';
  };
  r.colour = (id) => r.w.getComputedStyle(r.el(id)).backgroundColor;
  // the page pictured whole, once more than `since`
  r.pictured = async (since = 0) => { await until(() => r.all('page').length > since || r.said()); await wait(60); };
  r.says('@scroll 0 554');
  return r;
}

const checks = [];
const check = (name, f) => checks.push([name, f]);
const same = (got, want, what = '') => { if (JSON.stringify(got) !== JSON.stringify(want)) throw new Error(what + ' is ' + JSON.stringify(got) + ', not ' + JSON.stringify(want)); };

for (const [name, at] of [['an image', 'image'], ['a page held in it', 'held'], ['words for a browser with no scripts', 'noscript'], ['a sheet for print', 'print'],
  ['a rule for a narrow window', 'narrow'], ['a root with a theme', 'themed'], ['a sheet made by a script', 'made'], ['words from right to left', 'right'], ['marks that are none of XML\\'s', 'odd'],
  ['a part as tall as its window', 'percent'], ['a thing held at its window\\'s foot', 'foot']]) {
  check('a page with ' + name + ' is pictured as it stands', async () => {
    const r = await room('/' + at + '.html');
    await r.pictured();
    same(r.said(), '', 'what is said');
    // (an image comes when it comes)
    await until(() => r.dot(r.at('spot', 0.1)) === r.colour('spot'), 2500);
    same([r.dot(r.at('spot', 0.05)), r.dot(r.at('spot', 0.95))], [r.colour('spot'), r.colour('spot')], 'its picture');
  });
}
check('a card that fades in is seen', async () => {
  const r = await room('/fades.html');
  await r.pictured();
  same(await until(() => r.dot(r.at('spot')) === 'rgb(255, 0, 0)', 4000), true, 'whether it is seen');
});
check('a page as tall as its window does not grow with it', async () => {
  const r = await room('/full.html');
  await r.pictured();
  const tall = r.last('page').tall;
  for (const colour of ['rgb(0, 0, 255)', 'rgb(0, 170, 0)', 'rgb(255, 0, 0)']) {
    const n = r.all('page').length;
    r.el('spot').style.marginTop = n + 'px';
    r.el('spot').style.background = colour;
    await r.pictured(n);
  }
  same([r.last('page').tall, r.dot(r.at('spot'))], [tall, 'rgb(255, 0, 0)'], 'how tall it is told, and its picture');
});
check('a block that changes by itself is pictured again', async () => {
  const r = await room('/ticks.html');
  await r.pictured();
  for (const colour of ['rgb(0, 0, 255)', 'rgb(0, 170, 0)', 'rgb(200, 100, 0)']) {
    await wait(1100);
    r.el('spot').style.background = colour;
    r.el('spot').firstChild.nodeValue += '1';
    await until(() => r.dot(r.at('spot', 0.95)) === colour, 3000);
    same([r.dot(r.at('spot', 0.99)), r.dot([r.at('spot')[0], r.at('spot')[1] - 24])], [colour, 'rgb(255, 255, 255)'], 'the block, and what is over it');
  }
});
check('a question asked over a long page comes into the window, and the window goes back', async () => {
  const r = await room('/asks.html');
  await r.pictured();
  const n = r.all('page').length;
  r.press('wipe');
  await r.pictured(n);
  const by = r.last('more') ? r.last('more').dy : 0, mid = r.at('yes')[1];
  same(by < mid - 30 && mid + 30 < by + 554, true, 'whether a window at ' + by + ' shows the question at ' + mid);
  r.says('@scroll ' + by + ' 554');
  await wait(500);
  r.press('yes');
  same(r.page().title, 'answered', 'the page');
  await until(() => r.last('more').dy < 0, 3000);
  same(r.last('more').dy, -by, 'the way back');
});
check('a question in place of another, and one over it, stay in the window until the last is answered', async () => {
  const r = await room('/steps.html');
  await r.pictured();
  let top = 0;
  // what is done, and the window then where the room was told to scroll
  const done = async (does) => {
    const n = r.all('page').length, m = r.all('more').length;
    does();
    await r.pictured(n);
    await wait(100);
    for (const more of r.all('more').slice(m)) top += more.dy;
    r.says('@scroll ' + top + ' 554');
    await wait(500);
    return top;
  };
  const first = await done(() => r.press('wipe'));
  same(first > 1000, true, 'whether the first is gone to, at ' + first);
  same(await done(() => r.press('first')), first, 'the window as the next one takes its place');
  same(await done(() => r.press('next')), first, 'the window as one is asked over it');
  same(await done(() => r.press('over')), first, 'the window as that one is answered');
  same(await done(() => r.el('next').closest('.asked').dispatchEvent(new Event('leave'))), 0, 'the window after the last');
});
check('a dialog that stands in the page as its other parts do is not gone to', async () => {
  const r = await room('/shows.html');
  await r.pictured();
  await wait(300);
  same(r.all('more').length, 0, 'how often the window is told to scroll');
});
check('what a question covers is not pressed', async () => {
  const r = await room('/covered.html');
  await r.pictured();
  r.press('under');
  await wait(50);
  same(r.page().title === 'pressed under', false, 'whether it was pressed');
  r.press('yes');
  same(r.page().title, 'answered', 'the page');
});
check('a name of the side is cut between letters', async () => {
  const r = await room('/side.html');
  await r.pictured();
  same(r.last('menu').names, ['Nineteen letters ok\\u{1F4C8}\\u2026'], 'the menu');
});
check('no page and no program of another site', async () => {
  let r = await room('//OTHER_HOST/plain.html');
  await r.pictured();
  same(r.page() && r.page().location.origin, location.origin, 'the site of the page asked for');
  for (const build of ['//OTHER_HOST/x.wasm', '/\\\\OTHER_HOST/x.wasm', 'http://OTHER_HOST/x.wasm']) {
    r = await room('/plain.html', '&build=' + encodeURIComponent(build));
    same(new URL(r.s.module, location.href).origin, location.origin, 'the site of the program for ' + build);
  }
  r = await room('/plain.html', '&build=/tried/x.wasm');
  same(r.s.module, '/tried/x.wasm', 'the program tried');
  await r.pictured();
  r.press('far');
  same(await until(r.said, 4000), 'the room shows pages of this site only', 'what is said of a link to another site');
  same(await until(() => r.page() && r.page().readyState === 'complete' && r.page().location.pathname, 4000), '/plain.html', 'the page then shown');
});
check('a field takes what its reader could give it', async () => {
  const r = await room('/fields.html');
  await r.pictured();
  same([r.type('kept', 'x'), r.type('off', 'x')], [null, null], 'what is asked for a field that is only shown, and one off');
  r.press('off_slide', 0.6);
  same(r.el('off_slide').value, '0', 'a slider that is off');
  r.press('slide', 0.5);
  same([Math.abs(r.el('slide').value - 0.5) < 0.01, r.page().body.dataset.inputs], [true, '1'], 'a slider of any step, and how often it was told');
  r.press('pick');
  same(r.last('ask').choices, ['Alpha', 'Beta'], 'the choices');
  r.el('pick').add(new Option('First'), 1);
  r.says('@chose 1');
  same(r.el('pick').value, 'Beta', 'the choice made as the list changed');
  r.type('when', '202612261430');
  r.says('@done');
  same(r.el('when').value, '2026-12-26T14:30', 'a day and its hour');
  r.type('five', 'abcdefgh');
  r.says('@done');
  same(r.el('five').value, 'abcde', 'a field of five letters');
  same(r.type('secret', 'new').words, '', 'a password told');
  r.says('@done');
  r.type('kin', 'heard');
  same(r.el('heard').textContent, 'heard', 'what the page\\'s own library heard');
  r.says('@done');
});
check('enter sends a form only as the page would', async () => {
  const r = await room('/fields.html');
  await r.pictured();
  r.type('long', 'one');
  r.says('@entered');
  r.type('word', 'typed');
  r.says('@entered');
  same(r.page().title, 'A page', 'a form whose button is off, and that a long answer is in');
});
check('a typing put away leaves a field as it was', async () => {
  const r = await room('/fields.html');
  await r.pictured();
  r.type('word', 'typed');
  same(r.el('word').value, 'typed', 'a field as it is typed in');
  r.says('@closed');
  same(r.el('word').value, 'as it was', 'the field after');
});
// the page left for one that has not come whole
async function left(r) {
  const was = r.page();
  was.location.href = '/slow.html';
  await until(() => r.page() && r.page() !== was && r.page().readyState !== 'complete', 4000);
  same([was.defaultView, r.page().readyState], [null, 'interactive'], 'the page left, and the one on its way');
}
check('a page left in the middle of a word stops nothing', async () => {
  for (const says of ['@typed "abc"', '@entered', '@done', '@closed']) {
    const r = await room('/leaves.html');
    await r.pictured();
    r.type('word', 'ab');
    await left(r);
    r.says(says);
  }
});
check('a page left in the middle of a slider\\'s drag stops nothing', async () => {
  const r = await room('/leaves.html');
  await r.pictured();
  const [from, to] = [0.2, 0.8].map((k) => r.at('slide', k).join(' '));
  r.says('@at ' + from);
  r.says('@down ' + from);
  await left(r);
  r.says('@at ' + to);
  r.says('@drag ' + to);
  r.says('@up ' + to);
});
check('a headset refused is said, and one left leaves nothing held', async () => {
  window.refused = true;
  const r = await room('/fields.html');
  await r.pictured();
  await until(() => r.w.document.getElementById('vr').style.display === 'block');
  r.w.document.getElementById('vr').click();
  await until(r.said, 2000);
  window.refused = false;
  same(r.said(), 'the headset could not be entered: not now', 'what is said');
  r.w.document.getElementById('vr').click();
  await until(() => r.last('mode'), 2000);
  let settled = 0;
  r.el('slide').addEventListener('change', () => { settled += 1; });
  r.says('@at ' + r.at('slide', 0.2).join(' '));
  r.says('@down ' + r.at('slide', 0.2).join(' '));
  r.s.headset.dispatchEvent(new Event('end'));
  const was = r.el('slide').value;
  r.says('@at ' + r.at('slide', 0.9).join(' '));
  same([settled, r.el('slide').value === was], [1, true], 'the slider let go of, and left');
});

(async () => {
  const found = [];
  localStorage.clear();
  for (const [name, f] of checks) {
    try { await Promise.race([f(), wait(20000).then(() => { throw new Error('it did not end in 20 s'); })]); found.push([name, '']); } catch (e) { found.push([name, String(e && e.message || e)]); }
  }
  await fetch('/done', { method: 'POST', body: JSON.stringify(found) });
})();
</script>"""


def main():
    given = sys.argv[1:]
    port = 0
    if given[:1] == ['--port']:
        port = int(given[1])
        given = given[2:]
    web = os.path.abspath(given[0] if given else WEB)
    got = {}
    done = threading.Event()
    other = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def reply(self, body, kind='text/html; charset=utf-8', code=200):
            self.send_response(code)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_GET(self):
            path = self.path.split('?')[0]
            for ours, name, kind in (('/room/index.html', 'index.html', 'text/html; charset=utf-8'),
                                     ('/room/room.js', 'room.js', 'text/javascript; charset=utf-8')):
                if path == ours:
                    with open(os.path.join(web, name), 'rb') as f:
                        return self.reply(f.read(), kind)
            if path == '/room-build/crow.js':
                return self.reply(LOADER.encode(), 'text/javascript; charset=utf-8')
            if path == '/slow.svg':
                time.sleep(2)
                path = '/pic.svg'
            words = WATCH if path == '/watch.html' else PAGES.get(path)
            if words is None:
                return self.reply(b'nothing here', code=404)
            kind = {'.css': 'text/css', '.svg': 'image/svg+xml'}.get(path[-4:], 'text/html; charset=utf-8')
            host = '127.0.0.1:%d' % other['port']
            return self.reply(words.replace('OTHER_HOST', host).replace('OTHER', 'http://' + host).encode(), kind)

        def do_POST(self):
            got['body'] = self.rfile.read(int(self.headers.get('Content-Length', 0)))
            self.reply(b'')
            done.set()

    folder = tempfile.mkdtemp(prefix='lory-window-browser-')
    servers = []
    try:
        for at in (port, port + 1 if port else 0):
            servers.append(http.server.ThreadingHTTPServer(('127.0.0.1', at), Handler))
            threading.Thread(target=servers[-1].serve_forever, daemon=True).start()
        other['port'] = servers[1].server_address[1]
        chrome = subprocess.Popen([CHROME, '--headless=new', *HELD, '--no-first-run', '--no-default-browser-check',
                                   '--window-size=920,900', f'--user-data-dir={folder}/profile',
                                   f'http://127.0.0.1:{servers[0].server_address[1]}/watch.html'],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        finished = done.wait(300)
        chrome.terminate()
        try:
            chrome.wait(10)
        except subprocess.TimeoutExpired:
            chrome.kill()
        if not finished:
            print('the page posted nothing in five minutes')
            return 1
        found = json.loads(got['body'])
        wrong = [(name, why) for name, why in found if why]
        for name, why in wrong:
            print('FAIL', name + ':', why)
        if wrong:
            print(f'{len(wrong)} of {len(found)} failed')
            return 1
        print(f'ok: {len(found)} checks of the pages, their pictures and what was done to them')
        return 0
    finally:
        for server in servers:
            server.shutdown()
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
