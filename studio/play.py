"""A player of an app's flows: each flow of its design played step by step,
in a real (headless) Chrome, against the running app, on four displays.

    python3 -I play.py <design folder> --at http://127.0.0.1:3950 \
        --tools <lory/packages/design> --kit <lory/packages/kit> --crow <crow> \
        [--app FOLDER] [--flow ID]... [--journey ID]... [--surface web,mobile,vr,ar] \
        [--order flow|display] [--own-rows] [--readers FILE] [--json report.json] [--shots DIR] [--show]

The design is read through the designer's one reader (`describe.co`). The
browser and the headset are Lory Studio's own (studio.py and conform.py
beside this file, tests/drawn/sweep.py). README.md beside this file, under
"Playing a design's flows", says what each verb does on each display.

Beside those: `pick` of a table presses its Nth row (N the place
samples/inputs.yaml gives it, 1 the first row shown), and a press whose
button asks first (it sends `__ask`) is answered yes in the dialog the
page then shows (its Confirm, which sends `__confirm`). A press of a
button the page keeps shut (disabled: an action that names a row, before
a row is picked) fails, said so. After a press whose action empties inputs
(`clears:`), each input it empties must no longer hold what the flow put
in it.

A flow that writes (a `does` that writes, changes or removes a row) begins
each turn (the flow on one display) from the same rows: the tables it
writes are put back from their samples first (the design package's
`seed.co`), and once every turn is played they are put back again. A flow
that writes a table not filled by samples is not played: it would change
the app's own rows. A flow whose action runs a notebook (`as: notebook`)
begins each turn with the table it keeps the answer as emptied (the
notebook writes it whole each time it runs, so nothing of the app's is
lost), so the answer a turn sees is its own. So `--order` (each flow on
every display, or every flow on one display before the next) does not
change what a turn finds.

A flow that starts after another (`after:`) is played after it: the flows
it starts after are played first, on the same page, then its own steps; a
step of theirs that fails fails the turn, said as "before it". A journey
(journeys/) plays its flows in order as one turn, on one page opened once:
the page each leaves the reader on is the next one's start. By default
every flow is played, then every journey; `--flow` and `--journey` name
some. A flow or a journey is played on the displays it is on (`on:`; every
one where none is said), and is "off" on the others, which is no failure.

A flow on a page written by hand says the app's tables its steps write
(`writes:`): its rows are the app's own, so such a flow, and a journey
playing one, is not played unless `--own-rows` says the app played is a
copy whose rows may change.

A flow that says `reader: ROLE` at the top of its file (admin, member) is
played signed in as a made-up reader of that role: `--readers` names a JSON
file of them by role ({"admin": {"user", "password"}, ...}), which the seed
of a scratch workspace wrote and which stays in its scratch folder. Each turn
begins signed out (its cookies cleared), then the reader signs in on the web
page as a person does (the sign-in form's user and password typed, its
button clicked), and the turn is played on its display with that cookie. A
flow that says no reader is played signed out, as before; a flow that says
one is not played without `--readers` (said so, not a failure). A journey's
flows are one reader's.

A step holds by what a reader sees: what is hidden, shows no words, or says
that its question could not be asked is not shown and has not changed. What
goes wrong in a step, whatever it is, is that step's failure, and the next
turn is played. A flow with no steps is not played (there is nothing of it
to do or to see: said so, not a failure). It exits 1 where a step failed,
and where nothing at all was played.
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
# (Lory Studio's folder: this file's own, or STUDIO where this is a copy
# kept elsewhere)
STUDIO = os.environ.get('STUDIO') or HERE
sys.path.insert(0, STUDIO)
sys.path.insert(0, os.path.join(os.path.dirname(STUDIO), 'tests', 'drawn'))
import flowtools  # noqa: E402
import studio  # noqa: E402
import sweep  # noqa: E402
import conform  # noqa: E402

SURFACES = ('web', 'mobile', 'vr', 'ar')
NAMES = {'web': 'Web', 'mobile': 'Phone', 'vr': 'VR', 'ar': 'AR'}
ACTS = ('enter', 'pick', 'press')
VERB_WORDS = {'enter': 'Enter', 'pick': 'Pick', 'press': 'Press', 'shows': 'See', 'changes': 'See change', 'waits': 'Wait', 'stays': 'See stay'}
MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december']

# what the page sends the app over its socket, kept (every page, HTML or drawn)
SENT_HOOK = r"""
(() => {
  window.__played_sent = [];
  const send = WebSocket.prototype.send;
  WebSocket.prototype.send = function (data) {
    try { if (typeof data === 'string') { const m = JSON.parse(data); if (m && m.event) window.__played_sent.push({event: m.event, value: m.value === undefined ? null : m.value, t: Date.now()}); } } catch (e) {}
    return send.call(this, data);
  };
})();
"""

# an element of an HTML page as a reader sees it: {there, shown, words, box}
HTML_READ = r"""((id) => {
  const e = document.getElementById(id);
  if (!e) return JSON.stringify({there: false});
  const r = e.getBoundingClientRect();
  let shown = r.width > 0 || r.height > 0;
  if (!shown) for (const k of e.querySelectorAll('*')) { const q = k.getBoundingClientRect(); if (q.width > 0 || q.height > 0) { shown = true; break; } }
  for (let p = e; p && shown; p = p.parentElement) { const s = getComputedStyle(p); if (s.visibility === 'hidden' || s.display === 'none' || Number(s.opacity) === 0) shown = false; }
  if (e.closest('[aria-hidden=true], [inert], dialog:not([open])')) shown = false;
  const words = [e.innerText || ''];
  for (const k of [e, ...e.querySelectorAll('input, textarea, select')]) {
    if (k.tagName === 'SELECT') { if (k.selectedOptions[0]) words.push(k.selectedOptions[0].text); }
    else if ((k.tagName === 'INPUT' || k.tagName === 'TEXTAREA') && k.type !== 'hidden' && k.type !== 'password') words.push(k.type === 'checkbox' ? String(k.checked) : (k.value || ''));
  }
  // (a widget shows what it is told: a chart's spec, its symbol and day, is what changes when another is shown)
  for (const k of [e, ...e.querySelectorAll('[data-crow-widget]')]) if (k.getAttribute && k.getAttribute('data-crow-props')) words.push(k.getAttribute('data-crow-props'));
  return JSON.stringify({there: true, shown, words: words.join(' ').replace(/\s+/g, ' ').trim()});
})(%s)"""

# the control an element holds (itself, or the first inside it), scrolled to: where it is and what it is
HTML_CONTROL = r"""((id, want, words) => {
  const e = document.getElementById(id);
  if (!e) return JSON.stringify({error: 'no element of id ' + id + ' on the page'});
  const q = want === 'press' ? 'button, a[href], [role=button], summary, input[type=button], input[type=submit]'
                             : 'input:not([type=hidden]), select, textarea, [contenteditable]';
  const said = (x) => (x.innerText || x.value || '').replace(/\s+/g, ' ').trim();
  // (a press given words: the button of the element that reads them, one of a row of choices; in a
  // table, the one of its row picked (marked) first: a button that stands in the table's rows)
  const marked = words ? e.querySelector('tr.marked') : null;
  const c = words ? [...(marked ? marked.querySelectorAll(q) : []), ...(e.matches(q) ? [e] : []), ...e.querySelectorAll(q)].find((x) => said(x) === words)
                  : (e.matches(q) ? e : e.querySelector(q));
  if (!c && words) return JSON.stringify({error: 'the element ' + id + ' holds no button reading “' + words + '” (it holds: ' + [...e.querySelectorAll(q)].map(said).slice(0, 12).join(', ') + ')'});
  if (!c) return JSON.stringify({error: 'the element ' + id + ' holds no ' + (want === 'press' ? 'button' : 'control to put a value in') + ' (it is ' + e.tagName.toLowerCase() + ')'});
  c.scrollIntoView({block: 'center', inline: 'center'});
  const r = c.getBoundingClientRect();
  const x = r.left + r.width / 2, y = r.top + r.height / 2;
  const top = document.elementFromPoint(x, y);
  return JSON.stringify({tag: c.tagName.toLowerCase(), type: (c.type || '').toLowerCase(), disabled: !!c.disabled, x, y, w: r.width, h: r.height,
                         hit: !!top && (top === c || c.contains(top) || top.contains(c) && top === c.parentElement),
                         over: top ? (top.tagName.toLowerCase() + (top.id ? '#' + top.id : '') + (top.className && typeof top.className === 'string' ? '.' + top.className.split(' ')[0] : '')) : 'nothing',
                         value: c.value === undefined ? null : c.value, focused: document.activeElement === c,
                         href: c.tagName === 'A' ? (c.getAttribute('href') || '') : ''});
})(%s, %s, %s)"""

# a value set as a browser's own picker ends up setting it: the value, then `input` and `change`
HTML_PICKED = r"""((id, value) => {
  const e = document.getElementById(id);
  const c = e.matches('input, select, textarea') ? e : e.querySelector('input:not([type=hidden]), select, textarea');
  const proto = c.tagName === 'SELECT' ? HTMLSelectElement.prototype : c.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, 'value').set.call(c, value);
  c.dispatchEvent(new Event('input', {bubbles: true}));
  c.dispatchEvent(new Event('change', {bubbles: true}));
  return c.value;
})(%s, %s)"""

# the Nth row of a table that a press picks (a row that sends its click), scrolled to: where its first cell is
HTML_ROW = r"""((id, place) => {
  const e = document.getElementById(id);
  // (`yet`: what the page is still to be told may mend it)
  if (!e) return JSON.stringify({error: 'no element of id ' + id + ' on the page', yet: true});
  const rows = [...e.querySelectorAll('tbody tr[data-crow-click]')];
  if (!rows.length) return JSON.stringify({error: 'the table ' + id + ' has no row that a press picks (no tr that sends a click)', yet: !e.querySelector('tbody tr')});
  if (place < 1 || place > rows.length) return JSON.stringify({error: 'the table ' + id + ' shows ' + rows.length + ' rows, and no row ' + place, yet: place > rows.length});
  const row = rows[place - 1];
  const c = row.querySelector('td') || row;
  c.scrollIntoView({block: 'center', inline: 'center'});
  const r = c.getBoundingClientRect();
  const x = r.left + Math.min(r.width / 2, 24), y = r.top + r.height / 2;
  const top = document.elementFromPoint(x, y);
  return JSON.stringify({x, y, words: (row.innerText || '').replace(/\s+/g, ' ').trim(), key: row.getAttribute('data-crow-args'),
                         hit: !!top && (top === row || row.contains(top)), over: top ? top.tagName.toLowerCase() + (top.className && typeof top.className === 'string' ? '.' + top.className.split(' ')[0] : '') : 'nothing'});
})(%s, %d)"""

# the yes of the dialog a click that asks first opens (the runtime's own: `.crow-confirm`, its primary button)
HTML_CONFIRM = r"""(() => {
  const d = document.querySelector('.crow-confirm');
  if (!d) return JSON.stringify({there: false});
  const b = d.querySelector('[data-crow-click="__confirm"]') || d.querySelector('button.primary');
  if (!b) return JSON.stringify({there: true, error: 'its dialog has no Confirm'});
  const r = b.getBoundingClientRect();
  return JSON.stringify({there: true, x: r.left + r.width / 2, y: r.top + r.height / 2, question: (d.querySelector('p') || d).innerText.trim(), words: b.innerText.trim()});
})()"""

# a choice of radio buttons or of tabs (Crow's `radio`, `tabs`, the kit's pagination): the label of the
# option of that value, scrolled to: where it is; and the options there are
HTML_CHOICE = r"""((id, value) => {
  const e = document.getElementById(id);
  if (!e) return JSON.stringify({error: 'no element of id ' + id + ' on the page'});
  const ins = [...e.querySelectorAll('input[type=radio]')];
  const c = ins.find((k) => k.value === value);
  if (!c) return JSON.stringify({error: 'its choices are ' + ins.map((k) => k.value).join(', ') + ', and none is “' + value + '”'});
  const l = c.closest('label') || c;
  l.scrollIntoView({block: 'center', inline: 'center'});
  const r = l.getBoundingClientRect();
  const x = r.left + r.width / 2, y = r.top + r.height / 2;
  const top = document.elementFromPoint(x, y);
  return JSON.stringify({x, y, hit: !!top && (top === l || l.contains(top)), over: top ? top.tagName.toLowerCase() : 'nothing', checked: c.checked, disabled: c.disabled});
})(%s, %s)"""

# a field emptied as select-all and delete empties it (a number field cannot be selected)
HTML_EMPTIED = r"""((id) => {
  const e = document.getElementById(id);
  const c = e.matches('input, textarea') ? e : e.querySelector('input:not([type=hidden]), textarea');
  if (!c || !c.value) return '';
  try { c.select(); return 'selected'; } catch (err) {}
  Object.getOwnPropertyDescriptor(c.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype, 'value').set.call(c, '');
  c.dispatchEvent(new Event('input', {bubbles: true}));
  return 'emptied';
})(%s)"""

# what the controls of an element hold, each its value (a tick's true or false, and of a choice the one chosen)
HTML_HOLDS = r"""((id) => {
  const e = document.getElementById(id), q = 'input:not([type=hidden]), select, textarea';
  const all = e ? [...(e.matches(q) ? [e] : []), ...e.querySelectorAll(q)] : [];
  return JSON.stringify(all.filter((c) => c.type !== 'radio' || c.checked).map((c) => c.type === 'checkbox' ? String(c.checked) : c.value));
})(%s)"""


class Played(Exception):
    """A step that could not be done, said so a developer can act on it."""


def tokens(words):
    return conform.tokens(words)


def without_label(words, label):
    """What an element shows, its own label taken off the front (a stat's `Symbols that day` over its value)."""
    w = (words or '').strip()
    if label and w.lower().startswith(label.lower()):
        w = w[len(label):].strip()
    return w


def short(words, n=90):
    w = re.sub(r'\s+', ' ', words or '').strip()
    return w if len(w) <= n else w[:n - 1] + '…'


def drawn_as(words, drawn):
    """Whether a cell of `words` may be drawn as `drawn`: whole, or, in a column too narrow for it, its
    first letters and a `…`."""
    return drawn == words or (len(drawn) > 3 and drawn.endswith('…') and words.startswith(drawn[:-1].rstrip()))


class Player(conform.Held):
    def __init__(self, args):
        super().__init__(args)
        self.tab.ask('Page.addScriptToEvaluateOnNewDocument', {'source': SENT_HOOK})
        self.audit_cache = None
        self.shut_why = ''  # (why the button of the press being played may be shut, in words)

    # ---- a fresh session ----

    def fresh(self, base):
        """Nothing of the last flow left: its page closed (its socket with it), the origin's cookies and storage cleared."""
        self.go('about:blank')
        try:
            self.tab.ask('Network.clearBrowserCookies')
        except studio.Refused:
            pass
        self.tab.ask('Storage.clearDataForOrigin', {'origin': base, 'storageTypes': 'all'})

    def open(self, surface, base, route, who=None):
        self.fresh(base)
        if who:
            # (a made-up reader of a scratch workspace, signed in on the web page first: the
            # cookie then stands for this display's page too)
            self.sign_in(base + route, who)
        if surface in ('vr', 'ar'):
            self.phone(False)
            self.args.theme = surface
            self.drawn_page(base + '/_drawn' + route)
        else:
            self.phone(surface == 'mobile')
            self.html(base + route)

    def sent(self):
        return self.js('JSON.stringify(window.__played_sent || [])')

    def sent_since(self, n):
        return json.loads(self.sent())[n:]

    def sent_count(self):
        return self.js('(window.__played_sent || []).length') or 0

    # ---- reading ----

    def read(self, surface, eid):
        """{there, shown, words} of an element on this display."""
        return self.read_all(surface, [eid])[eid]

    def read_all(self, surface, ids):
        if surface in ('vr', 'ar'):
            a = self.drawn_audit()
            return {i: self.drawn_read(i, a) for i in ids}
        return {i: json.loads(self.js(HTML_READ % json.dumps(i))) for i in ids}

    def drawn_audit(self):
        got = self.js("__sw.pumped(drawn_audit()).then((a) => JSON.stringify(a))", timeout=60)
        if not got:
            raise Played('the drawn page said nothing of what it drew (drawn_audit gave nothing in 5 s)')
        return json.loads(got)

    @staticmethod
    def subtree(a, eid):
        """The node of a design id in an audit and every node under it (by index), or None."""
        nodes = a.get('nodes') or []
        first = {}
        for i, n in enumerate(nodes):
            if n['node'] != 'text':
                first.setdefault(n['key'], i)
        kids = {}
        for i, n in enumerate(nodes):
            up = first.get(n.get('up', -1))
            if up is not None and up != i:
                kids.setdefault(up, []).append(i)
        at = next((i for i, n in enumerate(nodes) if n.get('id') == eid), None)
        if at is None:
            return None
        under, todo = [], [at]
        while todo:
            k = todo.pop()
            under.append(k)
            todo.extend(kids.get(k, []))
        return [nodes[k] for k in sorted(under)]

    def drawn_read(self, eid, a=None):
        a = a or self.drawn_audit()
        subs = self.subtree(a, eid)
        if subs is None:
            return {'there': False}
        words = []
        for s in subs:
            if s.get('words'):
                words.append(s['words'])
            if s.get('value'):
                words.append(str(s['value']))
            for row in s.get('cells') or []:
                words.append(' '.join(str(c) for c in row))
        return {'there': True, 'shown': True, 'words': re.sub(r'\s+', ' ', ' '.join(words)).strip(), 'keys': sorted({str(s['key']) for s in subs if s['node'] != 'text'})}

    def holds(self, surface, eid, label):
        """The values an element's controls hold (the drawn tree tells a field's, a select's and a
        slider's, and not which choice or tick is on)."""
        if surface not in ('vr', 'ar'):
            return json.loads(self.js(HTML_HOLDS % json.dumps(eid)))
        return [without_label(s.get('words'), label) for s in self.subtree(self.drawn_audit(), eid) or [] if s['node'] == 'control' and s.get('tag') in ('field', 'select', 'slider')]

    # ---- acting on an HTML page ----

    def html_point(self, x, y, mobile):
        """A real press where a finger or a mouse would: a tap on a phone, a click elsewhere."""
        if mobile:
            pt = [{'x': x, 'y': y, 'radiusX': 4, 'radiusY': 4, 'force': 1, 'id': 1}]
            self.tab.ask('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': pt})
            time.sleep(0.05)
            self.tab.ask('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        else:
            self.tab.ask('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': x, 'y': y})
            self.tab.ask('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left', 'clickCount': 1})
            time.sleep(0.03)
            self.tab.ask('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': x, 'y': y, 'button': 'left', 'clickCount': 1})

    def html_control(self, eid, want, words=''):
        # (an element the step before brings, a tab's or a choice's, given a few seconds to be there)
        till = time.time() + 5
        while True:
            c = json.loads(self.js(HTML_CONTROL % (json.dumps(eid), json.dumps(want), json.dumps(words))))
            if not str(c.get('error', '')).startswith('no element of id') or time.time() > till:
                break
            time.sleep(0.2)
        if c.get('error'):
            raise Played(c['error'])
        time.sleep(0.15)
        # (read again once the scroll has settled: where it stands now)
        c = json.loads(self.js(HTML_CONTROL % (json.dumps(eid), json.dumps(want), json.dumps(words))))
        if not c['hit']:
            raise Played('its %s is covered where a press would land (by %s)' % (c['tag'], c['over']))
        if c['disabled']:
            raise Played(shut_words(c['tag'], self.shut_why))
        return c

    def html_press(self, eid, mobile, words=''):
        if mobile:
            self.html_menu_for(eid)
        c = self.html_control(eid, 'press', words)
        went = c['href'].split('?')[0] if c['tag'] == 'a' and c['href'].startswith('/') else ''
        self.html_point(c['x'], c['y'], mobile)
        how = '%s on the %s at %d,%d' % ('a tap' if mobile else 'a click', c['tag'], c['x'], c['y'])
        if not went:
            return {'how': how}
        # (a link: the page it names opened, which sends the app nothing over the old page's socket)
        # (the paths held unescaped: the page may write a link's comma as %2C)
        from urllib.parse import unquote
        till = time.time() + 20
        while time.time() < till:
            try:
                if unquote(self.js('location.pathname') or '') == unquote(went) and self.js("document.readyState === 'complete' && !!document.querySelector('.mainbody, .pagetitle, main, .shell')"):
                    break
            except studio.Refused:
                pass
            time.sleep(0.2)
        else:
            raise Played('its link to %s was pressed (%s), and the page stayed at %s' % (went, how, self.where()))
        time.sleep(self.args.settle)
        return {'how': '%s, its page %s opened' % (how, went), 'went': went, 'nothing_to_send': True}

    def html_menu_for(self, eid):
        """On a phone the frame's links (`nav-<page>`) are behind its Menu (Myna's `.phonemenu`, a
        disclosure): a reader opens it first, so a link that takes no room while Menu is shut is
        reached that way."""
        hid = self.js(r"""((id) => {
          const e = document.getElementById(id); const m = document.querySelector('details.phonemenu:not([open]) > summary');
          if (!e || !m || m.getBoundingClientRect().width === 0) return false;
          const r = e.getBoundingClientRect(); return r.width === 0 && r.height === 0;
        })(%s)""" % json.dumps(eid))
        if not hid:
            return
        r = json.loads(self.js("JSON.stringify((() => { const m = document.querySelector('details.phonemenu > summary'); m.scrollIntoView({block: 'center'}); const r = m.getBoundingClientRect(); return {x: r.left + r.width / 2, y: r.top + r.height / 2}; })())"))
        self.html_point(r['x'], r['y'], True)
        till = time.time() + 2
        while time.time() < till and not self.js("!!document.querySelector('details.phonemenu[open]')"):
            time.sleep(0.1)
        time.sleep(0.3)

    def html_row(self, eid, place, mobile):
        """A row of a table pressed, as a reader presses it: its Nth row (1 the first), by a click or a tap."""
        # (rows the step before asks for, given a few seconds to come)
        till = time.time() + 5
        while True:
            c = json.loads(self.js(HTML_ROW % (json.dumps(eid), int(place))))
            if not c.get('yet') or time.time() > till:
                break
            time.sleep(0.2)
        if c.get('error'):
            raise Played(c['error'])
        time.sleep(0.15)
        c = json.loads(self.js(HTML_ROW % (json.dumps(eid), int(place))))
        if c.get('error'):
            raise Played(c['error'])
        if not c['hit']:
            raise Played('its row %d is covered where a press would land (by %s)' % (place, c['over']))
        self.html_point(c['x'], c['y'], mobile)
        return {'how': '%s on row %d (%s)' % ('a tap' if mobile else 'a click', place, short(c['words'], 50)), 'row': c['words']}

    def html_confirm(self, mobile, most=4.0):
        """The dialog a press that asks first opens, answered yes: its Confirm pressed."""
        till = time.time() + most
        while True:
            d = json.loads(self.js(HTML_CONFIRM))
            if d.get('there') or time.time() > till:
                break
            time.sleep(0.2)
        if not d.get('there'):
            raise Played('asked first (it sent __ask), and no dialog came up in %g s' % most)
        if d.get('error'):
            raise Played(d['error'])
        self.html_point(d['x'], d['y'], mobile)
        return {'asked': d['question'], 'answered': '%s on its %s' % ('a tap' if mobile else 'a click', d['words'])}

    def html_enter(self, eid, value, mobile):
        if self.js("(() => { const e = document.getElementById(%s); return !!e && !!e.querySelector('input[type=radio]'); })()" % json.dumps(eid)):
            # (a choice: no field to focus first, its option pressed)
            c = {'tag': 'input', 'type': 'radio'}
        else:
            c = self.html_control(eid, 'enter')
            self.html_point(c['x'], c['y'], mobile)
            time.sleep(0.1)
        kind = c['type'] if c['tag'] == 'input' else c['tag']
        if kind == 'radio':
            # (radio buttons or tabs: the option of that value pressed where a reader presses it, its label)
            o = json.loads(self.js(HTML_CHOICE % (json.dumps(eid), json.dumps(str(value)))))
            if o.get('error'):
                raise Played(o['error'])
            if o['checked']:
                # (it stands on it: a reader leaves it so, and a press of it would tell the app nothing)
                return {'how': 'its choice “%s” chosen already, left as it is' % value, 'holds': str(value), 'nothing_to_send': True}
            time.sleep(0.15)
            o = json.loads(self.js(HTML_CHOICE % (json.dumps(eid), json.dumps(str(value)))))
            if not o['hit']:
                raise Played('its choice “%s” is covered where a press would land (by %s)' % (value, o['over']))
            self.html_point(o['x'], o['y'], mobile)
            got = str(value) if json.loads(self.js(HTML_CHOICE % (json.dumps(eid), json.dumps(str(value)))))['checked'] else ''
            return {'how': 'its choice “%s” pressed by %s' % (value, 'a tap' if mobile else 'a click'), 'holds': got}
        if kind in ('date', 'time', 'datetime-local', 'month', 'week', 'color', 'range', 'select'):
            # (a browser's own picker: the value written, then input and change, as it sends them)
            got = self.js(HTML_PICKED % (json.dumps(eid), json.dumps(value)))
            how = '%s focused by %s, then set as its picker sets it (input, change)' % (kind, 'a tap' if mobile else 'a click')
        elif kind == 'checkbox':
            want = str(value).lower() in ('true', 'yes', '1', 'on')
            if (self.holds('web', eid, '')[0] == 'true') != want:
                self.html_point(c['x'], c['y'], mobile)
            got = self.holds('web', eid, '')[0]
            how = 'checkbox %s' % ('ticked' if want else 'cleared')
        else:
            self.js(HTML_EMPTIED % json.dumps(eid))
            self.tab.ask('Input.insertText', {'text': str(value)})
            got = json.loads(self.js(HTML_CONTROL % (json.dumps(eid), json.dumps('enter'), '""')))['value']
            how = '%s focused by %s and typed' % (kind or c['tag'], 'a tap' if mobile else 'a click')
        if str(got) != str(value) and kind != 'checkbox':
            raise Played('its %s holds “%s” after “%s” was put in' % (kind, got, value))
        return {'how': how, 'holds': got}

    # ---- acting in the headset ----

    def drawn_targets(self):
        return json.loads(self.js('JSON.stringify(__sw.targets().map((t) => ({id: t.id, name: t.name, hidden: t.hidden})))') or '[]')

    def drawn_box(self, tid):
        return self.js('(() => { const t = drawn_target(%s); return t ? JSON.stringify(t) : null; })()' % json.dumps(tid))

    def drawn_own(self, eid, label, kinds):
        """The target of an element in the headset: by its name (its label), where that name is its
        own and one only; else the target under its node. Answers (what to press, how it was found)."""
        # (an element the step before brings, a tab's or a choice's, given a few seconds to be drawn)
        # (and its node drawn a frame or two before what of it can be pressed is laid)
        till = time.time() + 5
        while True:
            a = self.drawn_audit()
            r = self.drawn_read(eid, a)
            if r['there']:
                keys = set(r['keys'])
                ts = [t for t in a['targets'] if t['id'].split(':')[0] in kinds]
                if any(len(t['id'].split(':')) >= 2 and t['id'].split(':')[1] in keys for t in ts):
                    break
            if time.time() > till:
                break
            time.sleep(0.3)
        if not r['there']:
            raise Played('the drawn page has no node of id %s' % eid)
        keys = set(r['keys'])
        ts = [t for t in a['targets'] if t['id'].split(':')[0] in kinds]
        mine = [t for t in ts if len(t['id'].split(':')) == 2 and t['id'].split(':')[1] in keys]
        if not mine:
            # (a control drawn as its parts alone, the kit's pagination: `c:key:p1`, …)
            mine = [t for t in ts if len(t['id'].split(':')) > 2 and t['id'].split(':')[1] in keys]
            if mine:
                return mine[0]['id'], 'by its part %s' % mine[0]['id']
        if not mine:
            raise Played('its node is drawn, but nothing of it can be pressed (no %s target under it)' % '/'.join(kinds))
        named = [t for t in a['targets'] if t['name'] == label and len(t['id'].split(':')) == 2]
        if label and len(named) == 1 and named[0]['id'] == mine[0]['id']:
            return label, 'by its name “%s”' % label
        if label and named:
            return mine[0]['id'], 'by its target %s (its name “%s” is %s)' % (mine[0]['id'], label, 'another control\'s' if named[0]['id'] != mine[0]['id'] else 'not one control\'s alone')
        return mine[0]['id'], 'by its target %s (no control is named “%s”)' % (mine[0]['id'], label)

    def drawn_hit(self, name):
        # (a control the step before brought below its panel's window, the token's Done: brought in,
        # and asked again while the panel's length settles, as a reveal asked too soon stops short)
        # (ten seconds at most: a page under load draws few frames)
        till = time.time() + 10
        while time.time() < till:
            box = json.loads(self.drawn_box(name) or '{}')
            if box and not box.get('hidden'):
                break
            # (one the audit has laid and the program has not yet told as a target: a frame or two more)
            if box:
                self.js('drawn_reveal(%s)' % json.dumps(box['id']))
            self.js('__sw.frames(6)')
            time.sleep(0.3)
        ok =self.js('__sw.pumped(drawn_press(%s))' % json.dumps(name), timeout=60)
        self.js('__sw.frames(6)')
        if not ok:
            raise Played('drawn_press(%s) found nothing to press' % json.dumps(name))

    def drawn_at(self, x, y):
        """A press where the pointer would land, on the page's own coordinates."""
        # (as drawn_press aims one: told to the program, made down one frame and up the next)
        self.js("crow.give({type: 'told', text: JSON.stringify({type: 'press', x: %f, y: %f})})" % (x, y))
        self.js('__sw.frames(8)')

    def drawn_key(self, key):
        self.js("crow.give({type: 'key', key: %s, code: %s, shift: false, ctrl: false, alt: false, meta: false})" % (json.dumps(key), json.dumps(key)))
        self.js('__sw.frames(3)')

    def drawn_stand_in(self, eid, label, group):
        """A headset-only element (`on: [vr, ar]`) whose id the drawn tree does not hold, as Build leaves
        it out: the drawn page's own control that stands for it, the one whose name begins with its
        label (case ignored), among the controls of its group first, of the page otherwise; the first
        in the page's order where there are several (a group of charts, a Stand out each). None where
        its id is drawn or no control is so named. Answers (what to press, how it was found)."""
        want = (label or '').strip().lower()
        if not want:
            return None
        till = time.time() + 5
        while True:
            a = self.drawn_audit()
            if self.subtree(a, eid) is not None:
                return None
            named = [t for t in a['targets'] if (t.get('name') or '').strip().lower().startswith(want)]
            keys = {str(s['key']) for s in (self.subtree(a, group) or []) if s['node'] != 'text'} if group else set()
            inside = [t for t in named if len(t['id'].split(':')) >= 2 and t['id'].split(':')[1] in keys]
            if named or time.time() > till:
                break
            time.sleep(0.3)
        if not named:
            return None
        hit = (inside or named)[0]
        return hit['id'], ('the drawn page\'s own control %s (“%s”), %s: %s is headset-only and Build leaves it out of the tree' %
                           (hit['id'], hit.get('name') or '', 'the first of %d so named in its group %s' % (len(inside), group) if inside else 'the first of %d so named in the page' % len(named), eid))

    def drawn_press_el(self, eid, label, words='', alone=None):
        a = self.drawn_audit()
        stand = self.drawn_stand_in(eid, label, alone) if alone is not None and not words and self.subtree(a, eid) is None else None
        if stand:
            self.drawn_hit(stand[0])
            # (the surface's own: a chart stood out is not sent to the app)
            return {'how': 'drawn_press %s' % stand[1], 'nothing_to_send': True}
        subs = self.subtree(a, eid) or []
        if any(s.get('disabled') for s in subs if s['node'] != 'text'):
            raise Played(shut_words('button', self.shut_why))
        if words:
            # (one of a row of choices: the target under its node that reads the words)
            keys = {str(s['key']) for s in subs if s['node'] != 'text'}
            mine = [t for t in a['targets'] if len(t['id'].split(':')) == 2 and t['id'].split(':')[1] in keys and t['id'].split(':')[0] in ('p', 'g', 't')]
            # (a table's action, of the row chosen: `a:key:k`, a button that stands in its rows)
            mine += [t for t in a['targets'] if len(t['id'].split(':')) == 3 and t['id'].split(':')[1] in keys and t['id'].split(':')[0] == 'a']
            hit = [t for t in mine if (t.get('name') or '').strip() == words]
            if not hit:
                raise Played('its node holds no control reading “%s” (it holds: %s)' % (words, ', '.join((t.get('name') or t['id']) for t in mine[:12])))
            name, how = hit[0]['id'], 'by its target %s, reading “%s”' % (hit[0]['id'], words)
        else:
            name, how = self.drawn_own(eid, label, ('p', 'g', 'w', 't'))
        href = next((s.get('href') for s in subs if s.get('href')), '') or ''
        tid = name if ':' in name else (json.loads(self.drawn_box(name) or '{}').get('id') or '')
        self.drawn_hit(name)
        if not (tid.startswith('g:') and href.startswith('/')):
            return {'how': 'drawn_press %s' % how}
        # (a link: the drawn page of the page it names, which sends the app nothing over the old page's socket)
        want = '/_drawn' + href.split('?')[0]
        if not self.js("__sw.until(() => location.pathname === %s && __sw.stands(), 40000)" % json.dumps(want), timeout=50):
            raise Played('its link to %s was pressed (drawn_press %s), and the drawn page stayed at %s' % (href, how, self.where()))
        self.settle(40)
        return {'how': 'drawn_press %s, its page %s drawn' % (how, href), 'went': href, 'nothing_to_send': True}

    def _row_drawn(self, eid, tid, head, rows, place):
        """Where the Nth row of a drawn table is drawn inside its rows' box: (its text, its words, the
        box), (None, '', box) where it is not, (None, '', None) where the rows are out of view."""
        a = self.drawn_audit()
        box = next((t for t in a['targets'] if t['id'] == tid), None)
        if not box or box.get('hidden'):
            return None, '', None
        drawn = [t for t in a['texts'] if box['y'] - 2 <= t[1] + t[3] / 2 <= box['y'] + box['h'] + 2 and t[8].strip()]
        # (what of each is in sight: a name wider than the panel runs on past its edge)
        drawn = [[max(t[0], box['x'])] + t[1:2] + [min(t[0] + t[2], box['x'] + box['w']) - max(t[0], box['x'])] + t[3:] for t in drawn]
        drawn = [t for t in drawn if t[2] > 4]
        if head and drawn:
            # (the line of its columns' names, where it is drawn, is no row to press)
            top = min(round(t[1]) for t in drawn)
            if all(t[8].strip().lower() in head for t in drawn if round(t[1]) == top):
                drawn = [t for t in drawn if round(t[1]) != top]
        # (pressed where the first of its cells that is drawn stands: a cell of a dash alone, or one
        # too wide for the panel, is passed over; the same words in rows above counted in)
        for j, v in enumerate(rows[place - 1]):
            v = str(v).strip()
            if not v or v in ('-', '\u2014', '\u2013'):
                continue
            inside = sorted([d for d in drawn if drawn_as(v, d[8].strip())], key=lambda d: (round(d[1]), d[0]))
            same = sum(1 for r in rows[:place - 1] if j < len(r) and any(drawn_as(str(r[j]).strip(), d[8].strip()) for d in inside))
            if len(inside) > same:
                return inside[same], v, box
        return None, '', box

    def drawn_row(self, eid, place, opens=()):
        """A row of a drawn table pressed where a reader would: its Nth row's first drawn cell, inside the
        table's rows (its `w` target), after the rows are brought into the panel's window; then the page's
        answer waited for until the drawn page shows the pick (`opens`: the buttons a pick of it opens)."""
        # (rows the step before asks for, given a few seconds to come)
        till = time.time() + 5
        while True:
            a = self.drawn_audit()
            subs = self.subtree(a, eid)
            keys = {str(s['key']) for s in subs or [] if s['node'] != 'text'}
            ws = [t for t in a['targets'] if t['id'].split(':')[0] == 'w' and len(t['id'].split(':')) >= 2 and t['id'].split(':')[1] in keys]
            # (a table's cells as the audit gives them: its columns first, then its rows)
            cells = next((s.get('cells') for s in subs or [] if s.get('cells')), None) or []
            if ws and place < len(cells) or time.time() > till:
                break
            time.sleep(0.3)
        if subs is None:
            raise Played('the drawn page has no node of id %s' % eid)
        if not ws:
            raise Played('its table is drawn, but none of its rows can be pressed (no w target under it)')
        tid = ws[0]['id']
        head = [str(c).strip().lower() for c in (cells[0] if cells else []) if str(c).strip()]
        rows = cells[1:]
        if place < 1 or place > len(rows):
            raise Played('its table shows %d rows, and no row %d' % (len(rows), place))
        self.js('drawn_reveal(%s)' % json.dumps(tid))
        self.js("__sw.until(() => { const t = drawn_target(%s); return t && !t.hidden; }, 2000)" % json.dumps(tid))
        self.js('__sw.frames(6)')
        for tries in range(2):
            t, want, box = self._row_drawn(eid, tid, head, rows, place)
            if t is not None or tries:
                break
            # (its rows shown in part, the row wanted under the panel's window: what the table
            # holds below them, its pages, brought in, as a reader scrolls to it)
            below = [u['id'] for u in self.drawn_audit()['targets'] if u.get('hidden') and u['id'].split(':')[0] in ('n', 'c') and len(u['id'].split(':')) >= 2 and u['id'].split(':')[1] in keys]
            if not below:
                break
            self.js('drawn_reveal(%s)' % json.dumps(below[-1]))
            self.js("__sw.until(() => { const t = drawn_target(%s); return t && !t.hidden; }, 2000)" % json.dumps(below[-1]))
            self.js('__sw.frames(6)')
        if box is None:
            raise Played('its rows stay out of its panel\'s window (drawn_reveal did not bring them in)')
        if t is None:
            first = next((str(c).strip() for c in rows[place - 1] if str(c).strip()), '')
            raise Played('its row %d (“%s”) is not drawn inside its rows (%s)' % (place, first, tid))
        n0 = self.sent_count()
        self.drawn_at(t[0] + t[2] / 2, t[1] + t[3] / 2)
        if not self.js("__sw.until(() => (window.__played_sent || []).length > %d, 3000)" % n0):
            raise Played('its row %d (“%s”) was pressed and the drawn page sent nothing' % (place, want))
        shown = self.drawn_picked(eid, place, opens)
        return {'how': 'row %d pressed where its cell “%s” is drawn, in %s%s' % (place, want, tid, shown), 'row': ' '.join(str(c) for c in rows[place - 1])}

    def drawn_picked(self, eid, place, opens, most=10.0):
        """After a row is picked: the page's answer to it waited for until the drawn page shows it — the
        server's answer to the line come, then the row marked (the table's `mark`) or a button the pick
        opens no longer shut, as the audit says (which lays every panel anew: a press of what the pick
        opens, made before the answer is laid, sends nothing). Bounded, never a fixed sleep; a table that
        shows a pick neither way is waited for only to the answer. Says what it saw."""
        till = time.time() + most
        answered = self.js("__sw.until(() => __sw.stands(), %d)" % int(most * 1000), timeout=most + 10)
        while True:
            a = self.drawn_audit()
            subs = self.subtree(a, eid) or []
            marked = next((s.get('marked') for s in subs if s.get('marked')), '')
            shut = [o for o in opens if any(s.get('disabled') for s in (self.subtree(a, o) or []) if s['node'] != 'text')]
            if marked and len(marked) >= place and marked[place - 1] == 'm':
                return ', the pick shown (its row marked)'
            if opens and len(shut) < len(opens):
                return ', the pick shown (%s no longer shut)' % ', '.join(o for o in opens if o not in shut)
            if not marked and not opens:
                return ', the page\'s answer %s' % ('come' if answered else 'not come in %g s' % most)
            if time.time() > till:
                return ', the pick not shown in %g s (%s)' % (most, 'no row marked' + (', still shut: ' + ', '.join(shut) if shut else ''))
            time.sleep(0.2)

    def drawn_confirm(self, most=4000):
        """The dialog a press that asks first opens, drawn: its Confirm pressed by its name."""
        if not self.js('__sw.until(() => drawn_named("Confirm"), %d)' % most):
            raise Played('asked first (it sent __ask), and the drawn page drew no Confirm in %g s' % (most / 1000.0))
        a = self.drawn_audit()
        asked = ''
        for n in a.get('nodes') or []:
            if n.get('words') and n['words'].strip().endswith('?'):
                asked = n['words'].strip()
        self.drawn_hit('Confirm')
        return {'asked': asked, 'answered': 'drawn_press Confirm'}

    def drawn_sends(self, n0, fits=lambda v: True, most=3.0):
        """The first value the drawn page sends the app after its `n0`th that `fits`; None where none
        comes in `most` s."""
        till = time.time() + most
        while True:
            for x in self.sent_since(n0):
                if fits(x.get('value')):
                    return x.get('value')
            if time.time() > till:
                return None
            self.js('__sw.frames(3)')

    def drawn_shows(self, eid, label):
        """The choice a drawn select shows (its first, where the app chose none for it), '' where it is
        not drawn."""
        words = [s.get('words') for s in self.subtree(self.drawn_audit(), eid) or [] if s['node'] == 'control' and s.get('tag') == 'select']
        return without_label(words[0], label) if words else ''

    def drawn_told(self, eid):
        """The value the app gave the control of an element in the last whole tree it sent (the audit
        does not carry a choice's), None where it gave none."""
        return self.js(r"""((id) => {
          const of = (n, mine) => {
            mine = mine || (n.options && n.options.id === id) || n.id === id;
            if (mine && n.node === 'control') return n;
            for (const k of n.children || []) { const c = of(k, mine); if (c) return c; }
            return null;
          };
          const c = window.drawn_tree_text ? of(JSON.parse(window.drawn_tree_text).tree, false) : null;
          return c && c.value !== undefined ? String(c.value) : null;
        })(%s)""" % json.dumps(eid))

    def drawn_enter(self, eid, label, value):
        # (a control laid again by the change the step before made, the page's own: found once more)
        for _ in range(4):
            name, how = self.drawn_own(eid, label, ('f', 's', 't', 'c', 'r'))
            box = None if ':' in name else self.drawn_box(name)
            if ':' in name or box:
                break
            self.js('__sw.frames(10)')
            time.sleep(0.5)
        if ':' not in name and not box:
            raise Played('its control (%s) was found, and then was no longer drawn' % how)
        tid = name if ':' in name else json.loads(box)['id']
        tid = ':'.join(tid.split(':')[:2])
        kind = tid.split(':')[0]
        if kind == 'f' and self.drawn_box(tid + ':icon') and re.match(r'^\d{4}-\d{2}-\d{2}$', str(value)):
            return self.drawn_calendar(tid, name, how, value)
        if kind == 'f' and re.match(r'^\d\d:\d\d$', str(value)) and any(x['node'] == 'control' and x.get('type') == 'time' for x in self.subtree(self.drawn_audit(), eid) or []):
            return self.drawn_clock(eid, label, name, how, str(value))
        if kind == 's':
            # (a select: opened, then its choice pressed, the one of its own list that reads the value,
            # since a button or another control of the page may read the same)
            want, stood = said_as(value), self.drawn_shows(eid, label) == said_as(value)
            self.drawn_hit(name)
            of_list = 'choices:%s:' % tid
            self.js('__sw.until(() => __sw.targets().some((t) => t.id.startsWith(%s)), 1500)' % json.dumps(of_list))
            one = next((t for t in self.drawn_audit()['targets'] if t['id'].startswith(of_list) and t['name'] == want), None)
            if one:
                n0 = self.sent_count()
                self.drawn_hit(one['id'])
                if self.drawn_sends(n0) is None and stood:
                    # (it stands on it: a press of the choice that is on tells the app nothing)
                    return {'how': 'select opened %s, “%s” chosen already' % (how, value), 'nothing_to_send': True}
                return {'how': 'select opened %s, its choice “%s” pressed, its target %s' % (how, value, one['id'])}
            # (a list longer than its panel has room for shows, and tells, those near the one that is
            # on: one out of sight is chosen by the arrows, as a reader with the focus on it does, down
            # and then up until it sends the value; then Escape shuts them. At an end of the list an
            # arrow sends nothing: three in a row that do not are the end, one may be a slow page)
            for key in ('ArrowDown', 'ArrowUp'):
                quiet, turns = 0, 0
                while quiet < 3 and turns < 500:
                    n0 = self.sent_count()
                    self.drawn_key(key)
                    self.js("__sw.until(() => (window.__played_sent || []).length > %d, 600)" % n0)
                    got = self.sent_since(n0)
                    if any(said_as(g.get('value')) == want for g in got):
                        self.drawn_key('Escape')
                        return {'how': 'select opened %s, “%s” chosen by the arrows (it is not among the choices its list shows)' % (how, value)}
                    quiet, turns = 0 if got else quiet + 1, turns + 1
            self.drawn_key('Escape')
            raise Played('its select opened, but no choice reads “%s”, and its arrows never chose it' % value)
        if kind == 't':
            # (the tree does not tell how it stands: one that stood as wanted already is off it now, and
            # is pressed back, as a reader who sees it leaves it)
            n0 = self.sent_count()
            self.drawn_hit(name)
            is_now = self.drawn_sends(n0)
            if is_now is None or sent_is(is_now, value) or said_as(is_now) not in ('true', 'false'):
                return {'how': 'toggle pressed %s' % how}
            self.drawn_hit(name)
            return {'how': 'toggle pressed %s, and again: it stood so already' % how}
        if kind == 'c':
            # (radio buttons or tabs: the option of those words pressed, by its own target; the kit's
            # pagination, Lory's: its page's own control, `c:key:pN`)
            a = self.drawn_audit()
            ts = [t for t in a['targets'] if t['id'].startswith(tid + ':')]
            page = [t for t in ts if t['id'] == '%s:p%s' % (tid, value)]
            one = page or [t for t in ts if t['name'] == str(value)]
            if not one:
                raise Played('its choices (%s) have none of the words “%s”' % (', '.join(t['name'] for t in ts), value))
            n0 = self.sent_count()
            self.drawn_hit(one[0]['id'])
            if self.drawn_sends(n0) is None and self.drawn_told(eid) == str(value):
                # (it stands on it: a press of the choice that is on tells the app nothing)
                return {'how': '%s “%s” chosen already (%s)' % ('page' if page else 'choice', value, how), 'nothing_to_send': True}
            return {'how': '%s “%s” pressed, its target %s (%s)' % ('page' if page else 'choice', value, one[0]['id'], how)}
        if kind == 'r':
            # (a slider: pressed, which gives it the focus, then Home to its low end and an arrow a step
            # up to the value, as a reader moves it by the keys: a step is what the first arrow moves it)
            lo = 0.0
            for s in self.subtree(self.drawn_audit(), eid) or []:
                if s['node'] == 'control' and s.get('tag') == 'slider' and s.get('lo') not in (None, ''):
                    lo = float(s['lo'])
            self.drawn_hit(name)
            self.drawn_key('Home')
            steps, up = 0, float(value) - lo
            if up > 0:
                n0 = self.sent_count()
                self.drawn_key('ArrowRight')
                at = self.drawn_sends(n0, lambda v: number_of(v) is not None and number_of(v) > lo)
                steps = max(1, int(round(up / (number_of(at) - lo if at is not None else 1.0))))
            for _ in range(steps - 1):
                self.drawn_key('ArrowRight')
            return {'how': 'slider pressed %s, Home, then %d step%s up' % (how, steps, '' if steps == 1 else 's')}
        # (a field: pressed, the drawn keyboard raised; what it held taken out by the keyboard's own ⌫, as
        # a reader empties it (an HTML field is emptied before it is typed in too); every key pressed;
        # then let go by Tab)
        self.drawn_hit(name)
        up = self.js("__sw.until(() => __sw.targets().some((t) => t.name === 'key q' || t.name === 'key Q'), 3000)")
        if not up:
            raise Played('its field was pressed (%s), but the drawn keyboard did not come up' % how)
        held = ''
        for s in self.subtree(self.drawn_audit(), eid) or []:
            if s['node'] == 'control' and s.get('tag') == 'field':
                held = without_label(s.get('words') or '', label)
        for _ in held:
            if not self.js("__sw.pumped(drawn_press('key ⌫'))", timeout=60):
                raise Played('its field held “%s”, and the drawn keyboard has no ⌫ to take it out with' % held)
        typed = self.js('__sw.pumped(drawn_type(%s), 20000)' % json.dumps(str(value)), timeout=120)
        if typed is None:
            raise Played('its field was pressed (%s), and typing “%s” on the drawn keyboard did not end' % (how, value))
        if typed is not True:
            # (a character with no key is lost, and what the field holds is not the value: said so,
            # naming each, rather than going on with less)
            missed = json.loads(self.js('JSON.stringify(window.drawn_untyped || [])') or '[]')
            if missed:
                raise Played('its field was pressed (%s), and “%s” could not be typed on the drawn keyboard: it has no key for %s' % (how, value, ', '.join('“%s”' % m for m in dict.fromkeys(missed))))
            raise Played('its field was pressed (%s), and a key for “%s” on the drawn keyboard could not be pressed' % (how, value))
        self.drawn_key('Tab')
        return {'how': 'field pressed %s, %styped on the drawn keyboard, Tab' % (how, 'emptied by ⌫ (it held “%s”), ' % held if held else '')}

    def drawn_calendar(self, tid, name, how, value):
        """A date chosen in the headset as a reader chooses it: the field pressed, its calendar opened by
        its icon, the month turned to the day's by the calendar's arrows, the day pressed."""
        y, m, d = (int(x) for x in value.split('-'))
        self.drawn_hit(name)
        self.drawn_hit(tid + ':icon')
        if not self.js('__sw.until(() => drawn_named(%s), 3000)' % json.dumps(tid + ':days')):
            raise Played('its calendar did not open when its icon (%s:icon) was pressed' % tid)
        turned = 0
        for _ in range(30):
            # (the calendar brought into its panel's window, as a reader scrolls to it)
            self.js('drawn_reveal(%s)' % json.dumps(tid + ':popup'))
            self.js("__sw.until(() => { const t = drawn_target(%s); return t && !t.hidden; }, 2000)" % json.dumps(tid + ':days'))
            self.js('__sw.frames(6)')
            a = self.drawn_audit()
            days = next((t for t in a['targets'] if t['id'] == tid + ':days'), None)
            if not days:
                raise Played('its calendar closed before a day was pressed')
            if days.get('hidden'):
                raise Played('its calendar stays out of its panel\'s window (drawn_reveal did not bring it in)')
            inside = [t for t in a['texts'] if days['x'] - 2 <= t[0] + t[2] / 2 <= days['x'] + days['w'] + 2 and days['y'] - 2 <= t[1] + t[3] / 2 <= days['y'] + days['h'] + 2 and t[8].strip()]
            title = next((t for t in inside if re.match(r'^[A-Za-z]+ \d{4}$', t[8].strip())), None)
            if not title:
                raise Played('its calendar shows no month to read (%s)' % ', '.join(t[8] for t in inside[:6]))
            mon, yr = title[8].strip().split(' ')
            shown = int(yr) * 12 + MONTHS.index(mon.lower())
            want = y * 12 + (m - 1)
            if shown == want:
                break
            # (its arrows: the corners of the calendar's head, `previous` left, `next` right)
            x = days['x'] + 14 if want < shown else days['x'] + days['w'] - 14
            self.drawn_at(x, days['y'] + 14)
            turned += 1
        else:
            raise Played('its calendar would not turn to %s' % value[:7])
        below = title[1] + title[3]
        nums = sorted([t for t in inside if t[8].strip().isdigit() and t[1] > below], key=lambda t: (round(t[1]), t[0]))
        first = next((i for i, t in enumerate(nums) if t[8].strip() == '1'), None)
        if first is None or first + d - 1 >= len(nums) or nums[first + d - 1][8].strip() != str(d):
            raise Played('its calendar for %s has no day %d to press' % (title[8], d))
        t = nums[first + d - 1]
        n0 = self.sent_count()
        self.drawn_at(t[0] + t[2] / 2, t[1] + t[3] / 2)
        if not self.js("__sw.until(() => (window.__played_sent || []).length > %d, 3000)" % n0):
            raise Played('day %d of its calendar (%s) was pressed and the drawn page sent nothing' % (d, title[8]))
        return {'how': 'field pressed %s, its calendar opened by its icon, %s, day %d pressed' % (how, 'turned %d month%s' % (turned, '' if turned == 1 else 's') if turned else 'on %s already' % title[8], d)}

    def drawn_clock(self, eid, label, name, how, value):
        """A time chosen in the headset as a reader chooses it: the field pressed (Lory's time picker, which
        raises no keyboard), then its arrows, a step of the picker's minutes each, until it reads the
        time, and Tab to close it."""
        def reads():
            for x in self.subtree(self.drawn_audit(), eid) or []:
                if x['node'] == 'control' and x.get('tag') == 'field':
                    m = re.search(r'(\d\d):(\d\d)', without_label(x.get('words') or '', label))
                    return m.group(0) if m else ''
            return ''
        self.drawn_hit(name)
        n0 = self.sent_count()
        was, went, keys = reads(), '', 0
        while was != value:
            key = 'ArrowDown' if (was or '00:00') < value else 'ArrowUp'
            if went and key != went:
                raise Played('its time picker steps past %s (it read %s): the time is not one of its steps' % (value, was))
            self.drawn_key(key)
            keys += 1
            now = reads()
            if now == was or keys > 96:
                raise Played('its time picker was pressed (%s), and its arrows do not move it from %s' % (how, was or 'nothing'))
            was, went = now, key
        self.drawn_key('Tab')
        if not self.js("__sw.until(() => (window.__played_sent || []).length > %d, 3000)" % n0):
            raise Played('its time picker read %s, and the drawn page sent nothing once Tab closed it' % value)
        return {'how': 'time picker pressed %s, %d arrow press%s to %s, Tab' % (how, keys, '' if keys == 1 else 'es', value)}

    # ---- a picture ----

    def picture(self, surface, path):
        if surface in ('vr', 'ar'):
            self.shot(path)
            return
        got = self.tab.ask('Page.captureScreenshot', {'format': 'png', 'captureBeyondViewport': True})
        with open(path, 'wb') as f:
            f.write(base64.b64decode(got['data']))


def seen(r):
    """An element's words as a reader sees them: none where it is not there, or takes no room."""
    return (r.get('words') or '') if r.get('there') and r.get('shown') else ''


def unseen(eid, r):
    """Why nothing is seen of an element, in words; '' where its words are, and are no failed question."""
    if not r.get('there'):
        return 'no element of id %s is on the display' % eid
    if not r.get('shown'):
        return '%s is on the page but takes no room (hidden)' % eid
    if not r.get('words'):
        return '%s is there and shows no words' % eid
    failed = conform.asked_in_vain(r['words'])
    return 'its question failed: “%s”' % failed if failed else ''


def number_of(v):
    """A value as a number, None where it is none."""
    try:
        return float(said_as(v))
    except ValueError:
        return None


def said_as(v):
    """A value as the page's text of it: JSON's true and false as the words a yes-no is written with."""
    if isinstance(v, bool):
        return 'true' if v else 'false'
    return str(v)


def shut_words(tag, why):
    return 'its %s is shut: the page does not let it be pressed%s' % (tag, ' (%s)' % why if why else '')


# ---- the rows a flow writes, put back ----

def written_tables(flow):
    """The tables a flow's actions write, change or remove rows of."""
    return list(dict.fromkeys(d['table'] for d in flow.get('does') or [] if d.get('kind') in ('write', 'change', 'remove') and d.get('table')))


def kept_tables(flow):
    """The tables a flow's notebooks keep their answers as (an action `as: notebook`, `keeps:`)."""
    return list(dict.fromkeys(d['table'] for d in flow.get('does') or [] if d.get('kind') == 'custom' and d.get('as') == 'notebook' and d.get('table')))


def data_folder(args):
    """The app's data folder: app.yaml's `data:` under `application:`, `data` where none is said."""
    return os.path.join(os.path.abspath(args.app), flowtools.data_folder(args.design))


def emptied(args, tables):
    """The tables notebooks keep their answers as, emptied: each a folder of the app's data folder, by name."""
    base = data_folder(args)
    for t in tables:
        if '/' in t or t.startswith('.') or not t:
            continue
        where = os.path.join(base, t)
        if os.path.isdir(where) and not os.path.islink(where):
            shutil.rmtree(where)


def seeded(args, tables):
    """The tables put back from their samples by the design package's seed.co: (ok, its words, own) where
    `own` is true when a table is refused as holding the app's own rows (no samples fill it)."""
    env = dict(os.environ, CROW=args.crow)
    try:
        r = subprocess.run([args.crow, 'run', '-i', 'seed.co', os.path.abspath(args.design), os.path.abspath(args.app)] + list(tables),
                           cwd=args.tools, capture_output=True, text=True, timeout=180, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, 'seed.co could not be run: %s' % e, False
    words = ' '.join(l.strip() for l in ((r.stdout or '') + (r.stderr or '')).splitlines() if l.strip())
    return r.returncode == 0, words, r.returncode == 3


def reader_of(args, flow):
    """The made-up reader a flow is played as (`reader: admin` at the top of its file, a role of
    --readers), '' where it says none: then it is played signed out, as a workspace with no users
    has its one reader. It is describe's `reader` (the flow's own `reader:`); a describe of
    before it gave one leaves it to the flow's file, read here."""
    if 'reader' in flow:
        return flow.get('reader') or ''
    path = os.path.join(os.path.abspath(args.design), flow.get('file') or '')
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                m = re.match(r'^  reader: *([A-Za-z_-]+) *(#.*)?$', line.rstrip('\n'))
                if m:
                    return m.group(1)
    except OSError:
        pass
    return ''


def entered_by(flow):
    """The inputs a flow's steps enter, each to the value the samples give it."""
    return [s['id'] for s in flow['steps'] if s['verb'] == 'enter']


# ---- a flow on a display ----

def step_name(step, labels):
    if step['verb'] == 'waits':
        return 'Wait %s s' % step['id']
    label = labels.get(step['id'])
    return '%s %s' % (VERB_WORDS.get(step['verb'], step['verb']), '%s [%s]' % (label, step['id']) if label else step['id'])


def watched(flow):
    return list(dict.fromkeys(s['id'] for s in flow['steps'] if s['verb'] in ('shows', 'changes', 'stays')))


def settled(pl, surface, ids, most=8.0):
    """The elements read until two reads a second apart agree (the page's first answers in), at most `most` s."""
    last, till = None, time.time() + most
    while True:
        now = pl.read_all(surface, ids)
        if now == last or time.time() > till:
            return now
        last = now
        time.sleep(1.0)


def labels_of(model):
    """Every element's label and type, by its id: the pages', and the frame's links to pages (`nav-<page>`)."""
    labels, types = {}, {}
    for p in model['pages']:
        labels.setdefault('nav-' + p['id'], p['label'])
        types.setdefault('nav-' + p['id'], 'link')
        for e in p.get('elements', []):
            labels.setdefault(e['id'], e['label'])
            types.setdefault(e['id'], e['type'])
    return labels, types


def chain_of(model, flow):
    """A flow and the flows it starts after (`after:`), the first of them first."""
    by = {f['id']: f for f in model['flows']}
    seq, seen, f = [], set(), flow
    while f and f['id'] not in seen:
        seen.add(f['id'])
        seq.insert(0, f)
        f = by.get(f.get('after') or '')
    return seq


def turn_of_flow(model, flow):
    seq = chain_of(model, flow)
    return {'id': flow['id'], 'kind': 'flow', 'flows': seq, 'before': len(seq) - 1}


def turn_of_journey(model, j):
    by = {f['id']: f for f in model['flows']}
    return {'id': j['id'], 'kind': 'journey', 'flows': [by[i] for i in j['flows'] if i in by], 'before': 0, 'on': j.get('on') or []}


# (a device type of app.yaml's `devices` as a display: phone is the mobile theme)
DISPLAY_OF = {'web': 'web', 'phone': 'mobile', 'vr': 'vr', 'ar': 'ar'}


def app_displays(devices):
    """The displays an app is made for, in the displays' order: those its devices list, every one where it lists none."""
    said = [DISPLAY_OF[d] for d in devices if d in DISPLAY_OF]
    return [s for s in SURFACES if s in said] if said else list(SURFACES)


def turn_displays(turn):
    """The displays a turn is played on: those every flow of it is on (a flow with no `on:` is on every one)."""
    out = list(SURFACES)
    for f in turn['flows']:
        if f.get('on'):
            out = [s for s in out if s in f['on']]
    return out


def own_rows_of(turn):
    """The app's own tables a turn's flows say their steps write (`writes:`, a flow on a page by hand)."""
    return list(dict.fromkeys(t for f in turn['flows'] for t in (f.get('writes') or [])))


def play(pl, model, turn, surface, base, args, who=None):
    flows = turn['flows']
    labels, types = labels_of(model)
    looks = {e['id']: e.get('look') or {} for p in model['pages'] for e in p.get('elements', [])}
    # (an element drawn in a headset alone, `on: [vr, ar]`: its group, where the drawn page's own control stands for it)
    alone = {e['id']: e.get('group') or '' for p in model['pages'] for e in p.get('elements', []) if e.get('on') and not set(e['on']) - {'vr', 'ar'}}
    pages = {p['id']: p for p in model['pages']}
    out = {'flow': turn['id'], 'kind': turn['kind'], 'surface': surface, 'steps': [], 'ok': False, 'failure': ''}
    if turn['kind'] == 'journey':
        out['flows'] = [f['id'] for f in flows]
    elif turn['before']:
        out['after'] = [f['id'] for f in flows[:-1]]
    t0 = time.time()
    drawn = surface in ('vr', 'ar')

    def where(k, flow):
        """Which flow of the turn a step is of, in words ('' for a flow played alone)."""
        if turn['kind'] == 'journey':
            return 'flow %d (%s), ' % (k + 1, flow['id'])
        if k < turn['before']:
            return 'before it, %s (after:), ' % flow['id']
        return ''

    first = pages.get(flows[0]['page']) if flows else None
    if not first:
        out['failure'] = '%s: its page %s is not in the design' % (turn['id'], flows[0]['page'] if flows else '(no flow)')
        return out
    try:
        pl.open(surface, base, first['route'], who)
    except studio.Refused as e:
        out['failure'] = '%s on %s: its page %s could not be opened: %s' % (turn['id'], NAMES[surface], first['route'], e)
        return out
    out['opened_s'] = round(time.time() - t0, 1)
    for k, flow in enumerate(flows):
        # (each press's action, of any flow of its page: what keeps its button shut, what it empties)
        acts = {}
        for f in model['flows']:
            if f['page'] == flow['page']:
                for d in f.get('does') or []:
                    acts.setdefault(d.get('press'), d)
        entered = entered_by(flow)
        began = {}  # (what an input held before the flow put its value in, of those an action empties)
        ids = watched(flow)
        if ids:
            settled(pl, surface, ids)
        last_act = None  # (its number, the step, what was read before it)
        for n, step in enumerate(flow['steps'], 1):
            s0 = time.time()
            rec = {'flow': flow['id'], 'n': n, 'verb': step['verb'], 'id': step['id'], 'name': step_name(step, labels)}
            out['steps'].append(rec)
            eid = step['id']
            try:
                if step['verb'] in ACTS:
                    # (read just before it: the honest `before` of a `changes` after it)
                    snap = pl.read_all(surface, ids)
                    rec['before'] = {i: v.get('words') for i, v in snap.items()}
                    n0 = pl.sent_count()
                    if step['verb'] == 'press':
                        act = acts.get(eid) or {}
                        pl.shut_why = 'it opens once a row of %s is picked' % labels.get(act['row'], act['row']) if act.get('row') else ''
                        # (a press given a sample value presses the button of the element reading it)
                        words = str(model['inputs'].get(eid, '')) if eid in model['inputs'] else ''
                        if words:
                            rec['value'] = words
                        at = eid
                        # (a button that stands in a table's rows, `stands: in-rows`: the one reading its
                        # label in the row of the table its action names, the row picked before it)
                        if (looks.get(eid) or {}).get('stands') == 'in-rows' and act.get('row'):
                            at, words = act['row'], labels.get(eid, '')
                        rec.update(pl.drawn_press_el(at, labels.get(at, ''), words, alone.get(at)) if drawn else pl.html_press(at, surface == 'mobile', words))
                    elif step['verb'] == 'pick' and types.get(eid) == 'table':
                        # (a row pressed: its place in the list, from the samples)
                        if eid not in model['inputs']:
                            raise Played('has no sample place: samples/inputs.yaml names no `%s` (1 the first row)' % eid)
                        if not re.fullmatch(r'\d+', str(model['inputs'][eid]).strip()):
                            raise Played('has a sample place that is no number: samples/inputs.yaml says “%s” for `%s` (1 the first row)' % (model['inputs'][eid], eid))
                        place = int(model['inputs'][eid])
                        rec['place'] = place
                        opens = [p for p, d in acts.items() if p and d.get('row') == eid]
                        rec.update(pl.drawn_row(eid, place, opens) if drawn else pl.html_row(eid, place, surface == 'mobile'))
                    else:
                        if eid not in model['inputs']:
                            raise Played('has no sample value: samples/inputs.yaml names no `%s`' % eid)
                        value = model['inputs'][eid]
                        rec['value'] = value
                        if any(eid in (d.get('clears') or []) for d in acts.values()):
                            began.setdefault(eid, pl.holds(surface, eid, labels.get(eid, '')))
                        rec.update(pl.drawn_enter(eid, labels.get(eid, ''), value) if drawn else pl.html_enter(eid, value, surface == 'mobile'))
                    # (what the page sent the app for it: a binding that heard it sends)
                    pl.js('__sw && __sw.frames ? __sw.frames(10) : 1') if drawn else time.sleep(0.3)
                    rec['sent'] = pl.sent_since(n0)
                    if not rec['sent'] and not rec.get('nothing_to_send'):
                        raise Played('was done (%s), but the page sent the app nothing for it' % rec.get('how', ''))
                    if step['verb'] == 'press' and any(x.get('event') == '__ask' for x in rec['sent']):
                        # (it asks first: the question answered yes, and the yes sent)
                        k0 = pl.sent_count()
                        rec.update(pl.drawn_confirm() if drawn else pl.html_confirm(surface == 'mobile'))
                        pl.js('__sw && __sw.frames ? __sw.frames(10) : 1') if drawn else time.sleep(0.3)
                        yes = pl.sent_since(k0)
                        rec['sent'] = rec['sent'] + yes
                        if not any(x.get('event') == '__confirm' for x in yes):
                            raise Played('asked “%s”, and its Confirm was pressed (%s), but the page did not send the yes (__confirm): %s' % (rec.get('asked', ''), rec.get('answered', ''), json.dumps(yes)[:200]))
                    if 'place' not in rec and step['verb'] != 'press' and not rec.get('nothing_to_send'):
                        # (a slider sends what it passes on its way, and the last a moment after)
                        till = time.time() + 3
                        while not left_at(rec['sent'], rec['value']) and time.time() < till:
                            pl.js('__sw && __sw.frames ? __sw.frames(10) : 1') if drawn else time.sleep(0.2)
                            rec['sent'] = pl.sent_since(n0)
                        if not left_at(rec['sent'], rec['value']):
                            raise Played('was done (%s), but what the page sent the app is not “%s”: %s' % (rec.get('how', ''), rec['value'], json.dumps(rec['sent'][-4:])[:200]))
                    # (its action empties inputs once done, each back to what it starts as: what the flow put
                    # in is no longer held, but where it is what stood there before)
                    cleared = [c for c in ((acts.get(eid) or {}).get('clears') or []) if c in began and not any(sent_is(h, model['inputs'][c]) for h in began[c])] if step['verb'] == 'press' else []
                    if cleared:
                        till = time.time() + args.wait
                        while True:
                            got = {c: pl.holds(surface, c, labels.get(c, '')) for c in cleared}
                            still = [c for c in cleared if any(sent_is(h, model['inputs'][c]) for h in got[c])]
                            if not still or time.time() > till:
                                break
                            time.sleep(0.3)
                        rec['emptied'] = {c: ', '.join(got[c]) for c in cleared}
                        if still:
                            raise Played('was done, and its action empties %s (clears), yet %s' % (', '.join(labels.get(c, c) for c in cleared),
                                         '; '.join('%s still holds “%s” after %g s' % (labels.get(c, c), model['inputs'][c], args.wait) for c in still)))
                    last_act = (n, step, snap)
                elif step['verb'] == 'waits':
                    # (a flow on a timer: what is shown is read, the seconds waited, and a
                    # `changes` after it is judged against what was shown before the wait)
                    snap = pl.read_all(surface, ids)
                    rec['before'] = {i: v.get('words') for i, v in snap.items()}
                    seconds = float(eid)
                    till = time.time() + seconds
                    while time.time() < till:
                        if drawn:
                            pl.js('__sw && __sw.frames ? __sw.frames(5) : 1')
                        time.sleep(min(0.25, max(0, till - time.time())))
                    last_act = (n, step, snap)
                elif step['verb'] == 'stays':
                    # (it has stopped: what it shows is what it showed before the last wait)
                    if not last_act:
                        raise Played('cannot be judged: no enter, pick, press or wait of its flow comes before it')
                    an, astep, snap = last_act
                    was = snap.get(eid, {})
                    if drawn:
                        pl.js('__sw && __sw.frames ? __sw.frames(5) : 1')
                    r = pl.read(surface, eid)
                    rec['before'] = seen(was)
                    rec['after'] = seen(r)
                    rec['against'] = an
                    if seen(r) != seen(was):
                        lab = labels.get(eid, '') if types.get(eid) in ('stat',) else ''
                        raise Played('did not hold: it showed “%s” before step %d (%s) and “%s” after it' % (
                            short(without_label(seen(was), lab)), an, step_name(astep, labels), short(without_label(seen(r), lab))))
                    if unseen(eid, r):
                        raise Played('did not hold: %s before and after step %d (%s)' % (unseen(eid, r), an, step_name(astep, labels)))
                elif step['verb'] == 'shows':
                    till = time.time() + args.wait
                    while True:
                        r = pl.read(surface, eid)
                        if not unseen(eid, r) or time.time() > till:
                            break
                        time.sleep(0.3)
                    rec['words'] = r.get('words')
                    if unseen(eid, r):
                        raise Played('did not hold: %s' % unseen(eid, r))
                elif step['verb'] == 'changes':
                    if not last_act:
                        raise Played('cannot be judged: no enter, pick or press of its flow comes before it')
                    an, astep, snap = last_act
                    was = snap.get(eid, {})
                    till = time.time() + args.wait
                    # (its words may change to none, a note taken away; an element gone or hidden is not seen to change)
                    while True:
                        r = pl.read(surface, eid)
                        why = unseen(eid, r)
                        if why and r.get('there') and r.get('shown') and not r.get('words') and seen(was):
                            why = ''
                        if not why and seen(r) != seen(was) or time.time() > till:
                            break
                        time.sleep(0.3)
                    rec['before'] = seen(was)
                    rec['after'] = seen(r)
                    rec['against'] = an
                    if why:
                        raise Played('did not hold: %s after step %d (%s), %g s waited' % (why, an, step_name(astep, labels), args.wait))
                    if seen(r) == seen(was):
                        lab = labels.get(eid, '') if types.get(eid) in ('stat',) else ''
                        raise Played('did not hold: it showed “%s” before and after step %d (%s), %g s waited' % (
                            short(without_label(seen(r), lab)), an, step_name(astep, labels), args.wait))
                else:
                    raise Played('has a verb the player does not know: %s' % step['verb'])
                rec['ok'] = True
            except Exception as e:
                # (whatever it was, it is this step's failure: the other flows are played, and the rows put back)
                says = str(e) if isinstance(e, Played) else 'could not be done: %s: %s' % ('the browser refused' if isinstance(e, studio.Refused) else type(e).__name__, e)
                rec['ok'] = False
                rec['says'] = says
                rec['s'] = round(time.time() - s0, 2)
                out['failure'] = '%s on %s: %sstep %d (%s) %s' % (turn['id'], NAMES[surface], where(k, flow), n, step_name(step, labels), says)
                break
            rec['s'] = round(time.time() - s0, 2)
        if out['failure']:
            break
    else:
        out['ok'] = True
    if args.shots:
        os.makedirs(args.shots, exist_ok=True)
        try:
            pl.picture(surface, os.path.join(args.shots, '%s_%s.png' % (turn['id'], surface)))
        except (studio.Refused, KeyError) as e:
            out['shot'] = 'no picture: %s' % e
    out['s'] = round(time.time() - t0, 1)
    return out


def left_at(sent, value):
    """Whether the value put in is where what the page sent leaves it: the last sent of its event."""
    hits = [x for x in sent if sent_is(x.get('value'), value)]
    return bool(hits) and [x for x in sent if x.get('event') == hits[-1].get('event')][-1] is hits[-1]


def sent_is(sent, value):
    """Whether what the page sent is the value put in (a tick sent as true or false, a time as HH:MM or HH:MM:SS)."""
    a, b = said_as(sent), said_as(value)
    if a == b or a.lower() == b.lower():
        return True
    if re.match(r'^\d\d:\d\d$', b) and a.startswith(b + ':'):
        return True
    return number_of(a) is not None and number_of(a) == number_of(b)


def describe(args):
    """The design as the designer's one reader reads it."""
    r = subprocess.run([args.crow, 'run', '-i', 'describe.co', os.path.abspath(args.design), os.path.abspath(args.kit)],
                       cwd=args.tools, capture_output=True, text=True, timeout=300)
    text = r.stdout.strip()
    start = text.find('{')
    if r.returncode != 0 or start < 0:
        raise SystemExit('describe.co could not read %s: %s' % (args.design, (r.stderr or r.stdout).strip()[-600:]))
    return json.loads(text[start:])


def main():
    p = argparse.ArgumentParser(description='An app\'s flows and journeys played step by step on four displays')
    p.add_argument('design', help='the design folder (its app.yaml, pages/, flows/, journeys/, samples/)')
    p.add_argument('--at', required=True, help='the running app (http://127.0.0.1:3950)')
    p.add_argument('--tools', required=True, help='the folder of describe.co (lory/packages/design)')
    p.add_argument('--kit', required=True, help='Lory\'s component kit (lory/packages/kit)')
    p.add_argument('--crow', required=True, help='the crow to run describe.co and seed.co with')
    p.add_argument('--app', default='', help='the app the design builds, whose rows a flow that writes changes (the design folder\'s own folder unless given)')
    p.add_argument('--flow', action='append', default=[], help='only this flow (its id); may be given again')
    p.add_argument('--journey', action='append', default=[], help='only this journey (its id); may be given again')
    p.add_argument('--surface', default=','.join(SURFACES), help='the displays, of web, mobile, vr, ar')
    p.add_argument('--order', choices=('flow', 'display'), default='flow', help='flow: each flow on every display in turn; display: every flow on one display, then the next')
    p.add_argument('--own-rows', action='store_true', help='the app played is a copy: a flow that says it writes the app\'s own rows (writes:) is played')
    p.add_argument('--wait', type=float, default=20.0, help='seconds a `changes` or `shows` is waited for (an interpreted app may take long: a random day replayed took 17 s)')
    p.add_argument('--settle', type=float, default=1.0, help='seconds an HTML page is given to settle once opened')
    p.add_argument('--json', default='', help='write everything here')
    p.add_argument('--shots', default='', help='keep a picture of each display at the end of each flow here')
    p.add_argument('--show', action='store_true', help='a browser window, not a headless one')
    p.add_argument('--readers', default='', help='a scratch workspace\'s made-up readers by role (a JSON file its seed wrote): a flow that says `reader: ROLE` is played signed in as that one')
    args = p.parse_args()
    readers = conform.readers_of(args.readers) if args.readers else {}
    args.theme = 'vr'
    args.app = args.app or os.path.dirname(os.path.abspath(args.design))
    surfaces = conform.surfaces_of(args.surface)
    base = args.at.rstrip('/')
    t0 = time.time()
    model = describe(args)
    model.setdefault('journeys', [])
    # (only the device types the app is made for: app.yaml's devices, all four where it lists none)
    made_for = app_displays((model.get('app') or {}).get('devices') or [])
    left = [s for s in surfaces if s not in made_for]
    surfaces = [s for s in surfaces if s in made_for]
    if left:
        print('the app is made for %s: not played on %s' % (', '.join(NAMES[s] for s in made_for), ', '.join(NAMES[s] for s in left)))
    bad = 0
    for f in model.get('faults') or []:
        print('the design itself: %s' % json.dumps(f))
        bad += 1
    # (every flow, then every journey; or those named)
    named = bool(args.flow or args.journey)
    flows = [f for f in model['flows'] if (f['id'] in args.flow if named else True)]
    journeys = [j for j in model['journeys'] if (j['id'] in args.journey if named else True)]
    for want in args.flow:
        if want not in [f['id'] for f in model['flows']]:
            print('no flow of the design is named %s (it has %s)' % (want, ', '.join(f['id'] for f in model['flows'])))
            bad += 1
    for want in args.journey:
        if want not in [j['id'] for j in model['journeys']]:
            print('no journey of the design is named %s (it has %s)' % (want, ', '.join(j['id'] for j in model['journeys']) or 'none'))
            bad += 1
    played = [turn_of_flow(model, f) for f in flows] + [turn_of_journey(model, j) for j in journeys]
    results = []
    pl = Player(args)
    try:
        if args.order == 'display':
            turns = [(t, s) for s in surfaces for t in played]
        else:
            turns = [(t, s) for t in played for s in surfaces]
        own = {}       # turn -> why it is not played (it writes the app's own rows)
        put_back = []  # the tables the turns played have written
        for turn, s in turns:
            tid, what = turn['id'], ('journey ' if turn['kind'] == 'journey' else '') + turn['id']
            if s not in turn_displays(turn):
                on = turn_displays(turn)
                results.append({'flow': tid, 'kind': turn['kind'], 'surface': s, 'steps': [], 'ok': False, 'off': True,
                                'failure': '%s is not on %s (on: %s)' % (what, NAMES[s], ', '.join(on) or 'none')})
                print('OFF   %s on %s: not on this display (on: %s)' % (what, NAMES[s], ', '.join(on) or 'none'), flush=True)
                continue
            if not any(f['steps'] for f in (turn['flows'] if turn['kind'] == 'journey' else turn['flows'][-1:])):
                own[tid] = 'it has no steps, so there is nothing of it to do or to see'
            if tid in own:
                results.append({'flow': tid, 'kind': turn['kind'], 'surface': s, 'steps': [], 'ok': False, 'not_played': True, 'failure': own[tid]})
                print('NOT   %s on %s, not played: %s' % (what, NAMES[s], own[tid]), flush=True)
                continue
            mine_own = own_rows_of(turn)
            if mine_own and not args.own_rows:
                own[tid] = 'its steps write %s, whose rows are the app\'s own (writes:): played only on a copy of the app, with --own-rows' % ', '.join(mine_own)
                results.append({'flow': tid, 'kind': turn['kind'], 'surface': s, 'steps': [], 'ok': False, 'not_played': True, 'failure': own[tid]})
                print('NOT   %s on %s, not played: %s' % (what, NAMES[s], own[tid]), flush=True)
                continue
            tables = list(dict.fromkeys(t for f in turn['flows'] for t in written_tables(f)))
            if tables:
                # (every turn of a flow that writes begins from the same rows: its tables' samples)
                ok, words, mine = seeded(args, tables)
                if mine:
                    own[tid] = 'it writes %s, whose rows are the app\'s own (no samples fill it): playing it would change the app\'s own rows (%s)' % (', '.join(tables), words)
                    results.append({'flow': tid, 'kind': turn['kind'], 'surface': s, 'steps': [], 'ok': False, 'not_played': True, 'failure': own[tid]})
                    print('NOT   %s on %s, not played: %s' % (what, NAMES[s], own[tid]), flush=True)
                    continue
                if not ok:
                    bad += 1
                    results.append({'flow': tid, 'kind': turn['kind'], 'surface': s, 'steps': [], 'ok': False, 'failure': '%s on %s: its tables could not be put back from their samples: %s' % (what, NAMES[s], words)})
                    print('FAIL  %s (0.0 s)' % results[-1]['failure'], flush=True)
                    continue
                put_back = list(dict.fromkeys(put_back + tables))
            roles = list(dict.fromkeys(reader_of(args, f) for f in turn['flows']))
            if len(roles) > 1:
                bad += 1
                results.append({'flow': tid, 'kind': turn['kind'], 'surface': s, 'steps': [], 'ok': False, 'failure': '%s: its flows are played as different readers (%s): a turn is one reader\'s' % (what, ', '.join(r or 'none' for r in roles))})
                print('FAIL  %s (0.0 s)' % results[-1]['failure'], flush=True)
                continue
            role = roles[0] if roles else ''
            if role and not readers:
                own[tid] = 'it is played as a made-up %s (reader: %s), signed in: played only with --readers, on a scratch workspace whose seed made them' % (role, role)
                results.append({'flow': tid, 'kind': turn['kind'], 'surface': s, 'steps': [], 'ok': False, 'not_played': True, 'failure': own[tid]})
                print('NOT   %s on %s, not played: %s' % (what, NAMES[s], own[tid]), flush=True)
                continue
            if role and role not in readers:
                bad += 1
                results.append({'flow': tid, 'kind': turn['kind'], 'surface': s, 'steps': [], 'ok': False, 'failure': '%s: it is played as a %s, and %s holds no reader %s (it holds %s)' % (what, role, args.readers, role, ', '.join(readers))})
                print('FAIL  %s (0.0 s)' % results[-1]['failure'], flush=True)
                continue
            kept = list(dict.fromkeys(t for f in turn['flows'] for t in kept_tables(f)))
            if kept:
                # (every turn of a flow that runs a notebook begins with no answer kept yet)
                emptied(args, kept)
            try:
                r = play(pl, model, turn, s, base, args, readers.get(role) if role else None)
            except Exception as e:
                r = {'flow': tid, 'kind': turn['kind'], 'surface': s, 'steps': [], 'ok': False, 'failure': '%s on %s: could not be played: %s: %s' % (tid, NAMES[s], type(e).__name__, e)}
            if role:
                r['reader'] = role
            if tables:
                r['seeded'] = tables
            results.append(r)
            if r['ok']:
                n = len(r['steps'])
                print('ok    %s on %s (%s%s%d step%s, %.1f s)' % (what, NAMES[s], 'as the made-up %s, ' % role if role else '', '%d flows, ' % len(turn['flows']) if len(turn['flows']) > 1 else '', n, '' if n == 1 else 's', r['s']), flush=True)
            else:
                bad += 1
                print('FAIL  %s%s (%.1f s)' % ('journey ' if turn['kind'] == 'journey' else '', r['failure'], r.get('s', 0)), flush=True)
        if put_back:
            # (the rows left as the samples are, once every turn is played)
            ok, words, _ = seeded(args, put_back)
            print('%s the samples put back: %s' % ('--' if ok else 'FAIL', words), flush=True)
            if not ok:
                bad += 1
    finally:
        pl.close()
    w = max([len(t['id']) + (8 if t['kind'] == 'journey' else 0) for t in played] + [4])
    print()
    print('%-*s' % (w, 'flow') + ''.join('  %-6s' % NAMES[s] for s in surfaces))
    for t in played:
        cells = []
        for s in surfaces:
            r = next(x for x in results if x['flow'] == t['id'] and x['kind'] == t['kind'] and x['surface'] == s)
            cells.append('ok' if r['ok'] else 'off' if r.get('off') else 'not' if r.get('not_played') else 'FAIL')
        print('%-*s' % (w, ('journey ' if t['kind'] == 'journey' else '') + t['id']) + ''.join('  %-6s' % c for c in cells))
    if 'vr' in surfaces and 'ar' in surfaces:
        def got(t, s):
            return next(x for x in results if x['flow'] == t['id'] and x['kind'] == t['kind'] and x['surface'] == s)
        differ = [t['id'] for t in played if t['id'] not in own and not got(t, 'vr').get('off') and not got(t, 'ar').get('off') and got(t, 'vr')['ok'] != got(t, 'ar')['ok']]
        if differ:
            print('VR and AR differ on: %s (they are played the same way)' % ', '.join(differ))
            bad += 1
    total = time.time() - t0
    done = {(r['kind'], r['flow']) for r in results if not r.get('off') and not r.get('not_played')}
    nf = len([k for k, _ in done if k == 'flow'])
    nj = len([k for k, _ in done if k == 'journey'])
    left = '; not played (the app\'s own rows, a reader to sign in as, or no steps): %s' % ', '.join(own) if own else ''
    if done:
        print('-- played %d flow%s and %d journey%s on %s in %.0f s: %s%s' % (nf, '' if nf == 1 else 's', nj, '' if nj == 1 else 's', ', '.join(NAMES[s] for s in surfaces), total,
                                                                           'every step held' if not bad else '%d failure%s' % (bad, '' if bad == 1 else 's'), left))
    else:
        # (which says nothing of the app: no run to take for one whose steps held)
        bad += 1
        print('-- played nothing: no flow or journey asked for was played on %s%s' % (', '.join(NAMES[s] for s in surfaces) or 'a display the app is made for', left))
    if args.json:
        with open(args.json, 'w', encoding='utf-8') as f:
            json.dump({'at': base, 'design': os.path.abspath(args.design), 'seconds': round(total, 1), 'results': results}, f, indent=1)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
