"""A running app held against its design, page by page, on every display.

The design is the folders Lory Studio's Design page opens (app.yaml,
pages/ID.yaml: `studio/README.md`). A definition in the new form (flows/
with `flow:`, or data.yaml) is read through the design package's one reader
(`describe.co`, run with --crow from --tools), as play.py and the designer
read it, and held to the faults its checker finds; a design of the older
form (workflows/) is read by the Studio's own reader (`web/spec.js`), as
before. So this program, the designer and Build agree on what a design
says. The app is the one served at `--at`. Each page is opened as a browser
shows it (web), as a phone shows it (mobile: 375 wide, a touch pointer), and
as Lory's drawn page draws it in the Studio's made-up headset (vr, ar:
`/_drawn<route>`, entered, then asked what it drew: `drawn_audit()`). A page
with tabs is visited tab by tab.

For every element of the design, on every display it is on, it checks:

  shown      it is there (by its id). Where it is on one display and not on
             another in the same state, that is a fault; where it is on none,
             it is listed as not shown in the page's opening state (a state
             a flow reaches: not a fault here)
  kind       it is the control its type names: a datepicker a date field (in
             the headset, a field with its calendar), a select a select, a
             table a table (or a short line that says there are no rows), a
             chart a chart, and so on. What no control tells of, a notice, a
             toolbar, a grid of tiles, is told by the class the kit draws it
             under, which the drawn page does not carry: not asked there
  asked      none of it says that its question could not be asked (what the
             kit writes where the answer would be)
  label      its words hold the design's label, or the heading of its group
             does and it is no control that writes its own (a button always
             does, a field unless the heading is its label)
  look       the look the design picks (`look: { shows: icon, icon: play }`
             on a button): for an icon alone, an icon drawn in it, no words
             shown, and its name (its `title` or `aria-label`; in the
             headset, the name its target is pressed by) holding the label,
             and on a phone a square of 44 px at least; for an icon and
             words, both drawn; and the icon the design names
  group      it stands in the group the design puts it in (the group's card
             carries the group's id)
  order      it comes after the element the design lists before it
  reach      (web, mobile) it does not run past the screen's right edge, and
             the page does not scroll sideways
  press      (vr, ar) a control that is pressed has something to press
  surfaces   an element the design leaves off a display is not on it, no id
             of the design's stands on two places of the page, and none of
             the page's own ids is one the design does not have

and of the frame: its own elements, the navigation's groups and entries in
the design's order, the page's title; and that VR and AR draw the same. A
page the app does not give (an answer of 400 or more), and one with nothing
of its design on it, are faults of the page.

    python3 -I studio/conform.py ../myna/design ../finchdash/design --at http://127.0.0.1:3940
    … --page simulation            one page (its id); may be given again
    … --surface web,vr             only these displays
    … --json report.json           the whole report
    … --list                       every fault, not the first few of each page
    … --readers r.json --as member held as a scratch workspace's made-up member
    … --tools ../packages/design --crow crow   the design package and the crow describe runs with

A page whose route varies (`/runs/:run`) is reached as a reader reaches
it: by the first link to it in the element its `from` names, or, where it
says `reach: { pick: TABLE, rows: [1, 2], press: BUTTON }`, by those rows
of that table of another page picked and that button pressed (with no
`press`, the row's own link to it pressed), on each display.

It presses nothing but a page's own tabs, the rows and button a `reach`
names (and, with --readers, the sign-in form's button once, first). It
exits 1 where a fault is found, and where no page was held.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'tests', 'drawn'))
import flowtools  # noqa: E402
import studio  # noqa: E402
import sweep  # noqa: E402

SURFACES = ('web', 'mobile', 'vr', 'ar')
NAMES = {'web': 'Web', 'mobile': 'Phone', 'vr': 'VR', 'ar': 'AR'}
PRESSED = ('button', 'select', 'checkbox', 'slider', 'textfield', 'number', 'datepicker', 'timepicker')

# the design, as the Studio's reader reads it: {apps: [{id, name, type, host, group, shell, pages}]}
READ = r"""((folders) => {
  const S = LorySpec, model = S.build(folders), bad = S.check(model);
  const look = (e) => (e.look && typeof e.look === 'object' && !Array.isArray(e.look) ? e.look : {});
  // (a button whose group is a toolbar of its page stands in the toolbar's group)
  let bars = {};
  const el = (e, tab) => ({id: e.id, type: e.type, label: e.label || '', group: bars[e.group] !== undefined ? bars[e.group] : (e.group || ''), on: S.on_of(e), place: e.place || '', tab: tab || '', caption: e.caption !== false, free: e.order === 'free',
                           shows: look(e).shows || '', icon: look(e).icon || '', stands: look(e).stands || ''});
  return JSON.stringify({faults: bad, apps: model.apps.map((a) => ({
    id: a.id, name: a.name, type: a.type, host: (S.host_of(model, a) || {}).id || '',
    group: ((a.raw.application || {}).navigation || {}).group || a.name,
    status: (a.raw.application || {}).status || '',
    shell: S.shell_elements(a).filter((e) => e && e.id).map((e) => el(e)),
    pages: a.pages.map((p) => (bars = Object.fromEntries(((p.body && p.body.elements) || []).filter((e) => e && e.type === 'toolbar').map((e) => [e.id, e.group || ''])), {
      id: p.id, label: p.meta.label || '', route: p.meta.route || '/' + p.id, nav: p.meta.nav !== false, from: p.meta.from || '', reach: p.meta.reach || null, on: S.on_of(p.meta), designed: !!p.body,
      groups: S.page_groups(p).filter((g) => g && g.id).map((g) => ({id: g.id, label: g.label || ''})),
      tabs: ((p.body && p.body.tabs) || []).filter((t) => t && t.id).map((t) => ({id: t.id, label: t.label || '', on: S.on_of(t)})),
      elements: [...((p.body && p.body.elements) || []).filter((e) => e && e.id).map((e) => el(e)),
                 ...((p.body && p.body.tabs) || []).flatMap((t) => ((t && t.elements) || []).filter((e) => e && e.id).map((e) => el(e, t.id)))],
    })),
  }))});
})"""

# what an HTML page holds of the ids asked: {page: {...}, got: {id: facts}, ids: [every id of the page]}
HTML = r"""((ids, groups) => {
  const all = [...document.querySelectorAll('*')], at = new Map(all.map((e, i) => [e, i]));
  const box = (e) => {
    let r = e.getBoundingClientRect();
    if (r.width > 0 || r.height > 0) return [r.left, r.top, r.right, r.bottom];
    // (a wrapper that lays nothing of its own, `display: contents`: what is in it)
    let b = null;
    for (const k of e.querySelectorAll('*')) { const q = k.getBoundingClientRect(); if (q.width <= 0 && q.height <= 0) continue; b = b ? [Math.min(b[0], q.left), Math.min(b[1], q.top), Math.max(b[2], q.right), Math.max(b[3], q.bottom)] : [q.left, q.top, q.right, q.bottom]; }
    return b;
  };
  const scrolls = (e) => { for (let p = e; p && p !== document.body; p = p.parentElement) { const s = getComputedStyle(p); if (/(auto|scroll)/.test(s.overflowX) || p.tagName === 'TABLE' || p.tagName === 'PRE') return true; } return false; };
  const got = {};
  for (const id of ids) {
    const e = document.getElementById(id);
    if (!e) continue;
    const has = (q) => (e.matches(q) ? 1 : 0) + e.querySelectorAll(q).length;
    const words = [e.innerText || '', e.getAttribute('aria-label') || '', e.title || ''];
    for (const k of e.querySelectorAll('[placeholder], [aria-label], [title]')) words.push(k.getAttribute('placeholder') || '', k.getAttribute('aria-label') || '', k.title || '');
    for (const k of e.querySelectorAll('input, textarea')) if (k.id) { const l = document.querySelector('label[for="' + k.id + '"]'); if (l) words.push(l.innerText); }
    if (e.closest('label')) words.push(e.closest('label').innerText);
    let group = '';
    for (let p = e; p; p = p.parentElement) if (p.id && groups.includes(p.id)) { group = p.id; break; }
    let b = box(e);
    const shut = e.closest('details:not([open])') && !e.closest('summary');
    // (a closed drawer or dialog keeps its box, off the screen or unseen: it is not shown)
    const cs = getComputedStyle(e);
    let unseen = cs.visibility === 'hidden' || !!e.closest('[aria-hidden=true], [inert], dialog:not([open])') || (b && (b[2] <= 0 || b[0] >= innerWidth));
    for (let p = e; p && !unseen; p = p.parentElement) if (Number(getComputedStyle(p).opacity) === 0) unseen = true;
    if (unseen) b = null;
    got[id] = {
      at: at.get(e), box: b, shut: !!shut, scrolls: scrolls(e), group, words: words.join(' ').replace(/\s+/g, ' ').trim().slice(0, 400), tag: e.tagName.toLowerCase(),
      has: {date: has('input[type=date]'), time: has('input[type=time]'), number: has('input[type=number]'), check: has('input[type=checkbox]'), range: has('input[type=range]'),
            field: has('input:not([type=checkbox]):not([type=range]):not([type=hidden]):not([type=radio]), textarea, [contenteditable], [data-crow-widget], canvas'),
            select: has('select'), button: has('button, a.button, summary, [role=button], a[href]'), table: has('table, [role=grid], [data-crow-widget], canvas'),
            chart: has('canvas, svg:not(.icon), [data-crow-widget]'), tabs: has('.crow-tabs'), radio: has('.crow-radio'), disabled: has('[disabled]')},
      parts: %s.filter((k) => has('.kit-' + k)),
    };
    // (how it looks, as the kit draws its kind: a field's label over its box, a figure
    // boxed with its value large, a card's heading in the case it is written)
    const ctl = e.matches('input, select, textarea') ? e : e.querySelector('input:not([type=checkbox]):not([type=hidden]):not([type=radio]):not([type=range]), select, textarea');
    let lab = e.querySelector('label') || e.closest('label'), above = null;
    if (ctl && lab) {
      const w = document.createTreeWalker(lab, NodeFilter.SHOW_TEXT); let tn = null;
      while (w.nextNode()) if (w.currentNode.nodeValue.trim() && !ctl.contains(w.currentNode)) { tn = w.currentNode; break; }
      if (tn) { const rg = document.createRange(); rg.selectNodeContents(tn); const lr = rg.getBoundingClientRect(), cr = ctl.getBoundingClientRect(); if (lr.width > 0 && cr.width > 0) above = lr.bottom <= cr.top + 3; }
    }
    const edged = (x) => { const s = getComputedStyle(x); return parseFloat(s.borderTopWidth) > 0 && parseFloat(s.borderLeftWidth) > 0 && s.borderTopStyle !== 'none'; };
    let big = 0, texts = 0;
    for (const k of [e, ...e.querySelectorAll('*')]) if ([...k.childNodes].some((n) => n.nodeType === 3 && n.nodeValue.trim())) { texts++; big = Math.max(big, parseFloat(getComputedStyle(k).fontSize) || 0); }
    const h3 = e.querySelector('h3');
    got[id].look = {above, texts, boxed: edged(e) || [...e.children].some(edged), big, upper: h3 ? getComputedStyle(h3).textTransform === 'uppercase' : null};
    // (its icons, each its name (Crow's `svg.icon icon-<name>`), the words it shows, its name)
    const icons = [...e.querySelectorAll('svg.icon')].filter((k) => k.getBoundingClientRect().width > 0).map((k) => ([...k.classList].find((c) => c.startsWith('icon-')) || 'icon-').slice(5));
    const named = [e, ...e.querySelectorAll('[title], [aria-label]')].map((k) => [k.getAttribute('aria-label') || '', k.getAttribute('title') || ''].join(' ')).join(' ');
    got[id].face = {icons, shown: (e.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 200), name: named.replace(/\s+/g, ' ').trim().slice(0, 200)};
  }
  const t = document.querySelector('.pagetitle');
  return JSON.stringify({got, ids: all.filter((e) => e.id).map((e) => e.id), title: t ? t.innerText.trim() : null, wide: document.documentElement.scrollWidth, screen: innerWidth,
                         failed: (document.body.innerText.match(/error: [^\n]{0,80}/g) || []).slice(0, 3)});
})"""


def tokens(words):
    return re.findall(r'[0-9a-z]+', (words or '').lower())


def asked_in_vain(words):
    """What a part says of its question where it could not be asked (the kit writes it where the
    answer would be); '' where it says no such thing."""
    m = re.search(r'[^.:]*could not be asked.{0,60}', words or '')
    return m.group(0).strip() if m else ''


# the kinds known by the class the kit draws them under (`kit-notice`; its manifests' `known-by`): no
# control tells of them, and the drawn tree carries no class, so the headset's side is not asked
PARTS = ('notice', 'toolbar', 'tiles', 'spans', 'code-cells', 'code-editor')
# the kinds that show rows, each drawn as a short line where it has none
ROWS = ('table', 'chart', 'tiles', 'spans', 'code-cells')
# the kinds that write their own label wherever they stand
LABELLED = ('button', 'textfield', 'number', 'select', 'checkbox', 'toggle', 'radio', 'tabs', 'datepicker', 'timepicker', 'slider')


class Held(sweep.Swept):
    """The browser the app is held in: the sweep's, with a phone's screen when asked."""

    def phone(self, on):
        if on:
            self.tab.ask('Emulation.setDeviceMetricsOverride', {'width': 375, 'height': 812, 'deviceScaleFactor': 2, 'mobile': True})
            self.tab.ask('Emulation.setTouchEmulationEnabled', {'enabled': True})
            self.tab.ask('Emulation.setEmulatedMedia', {'features': [{'name': 'pointer', 'value': 'coarse'}, {'name': 'hover', 'value': 'none'}]})
        else:
            self.tab.ask('Emulation.clearDeviceMetricsOverride')
            self.tab.ask('Emulation.setTouchEmulationEnabled', {'enabled': False})
            self.tab.ask('Emulation.setEmulatedMedia', {'features': []})

    def html(self, url):
        self.go(url)
        # (what the app does not give is no page of its design: said so, not looked for)
        kind, status = self.js("[location.protocol, (performance.getEntriesByType('navigation')[0] || {}).responseStatus || 0]")
        if kind == 'chrome-error:':
            raise studio.Refused('%s could not be opened' % url)
        if status >= 400:
            raise studio.Refused('the app answered %d at %s' % (status, url))
        till = time.time() + 20
        while time.time() < till:
            if self.js("!!document.querySelector('.mainbody, .pagetitle, main, .shell')"):
                break
            time.sleep(0.2)
        time.sleep(self.args.settle)

    def html_facts(self, ids, groups):
        return json.loads(self.js('%s(%s, %s)' % (HTML % json.dumps(PARTS), json.dumps(ids), json.dumps(groups))))

    def html_tab(self, label):
        """A page's own tab pressed by its words; whether one was found."""
        return bool(self.js(r"""((label) => {
          const said = (e) => (e.innerText || '').replace(/\s+/g, ' ').trim();
          // (a tab before anything else of its words, and never the frame's navigation: a page's tab
          // may be named as a page is, Experiments' Models)
          const fits = (x) => said(x) === label && x.getBoundingClientRect().width > 0 && !x.closest('[id^="nav-"], nav');
          const e = [...document.querySelectorAll('.crow-tabs label, [role=tab]')].find(fits) || [...document.querySelectorAll('button, a, label')].find(fits);
          if (!e) return false;
          (e.querySelector('input') || e).click();
          return true;
        })(%s)""" % json.dumps(label)))

    def drawn_tab(self, label, address=''):
        """A tab chosen in the headset: its button pressed by its words, else the page entered at
        the address the HTML page took when that tab was pressed there (a tab kept in the address)."""
        ok = self.js("drawn_named(%s) ? __sw.pumped(drawn_press(%s)).then(() => true) : false" % (json.dumps(label), json.dumps(label)), timeout=40)
        if ok:
            self.settle(60)
            return True
        if address:
            self.drawn_page(address)
            return True
        return False

    def where(self):
        return self.js("location.pathname + location.search")

    def sign_in(self, url, who):
        """A made-up reader signed in as a person signs in: the page at `url` opened on the web, its
        sign-in form's user and password typed, its button clicked, then waited for until the app's
        cookie stands (every page and display of this browser is then theirs). `who` is
        {user, password} from a readers file (readers_of): a scratch workspace's, never a real one's."""
        self.phone(False)
        self.go(url)
        till = time.time() + 20
        while not self.js("!!document.querySelector('input[type=password]')"):
            if time.time() > till:
                raise studio.Refused('%s shows no sign-in form: the app asks for none (a workspace with no users)' % url)
            time.sleep(0.2)
        for want, value in (('text', who['user']), ('password', who['password'])):
            at = json.loads(self.js(r"""((want) => {
              const f = document.querySelector('input[type=password]').form || document;
              const c = want === 'password' ? f.querySelector('input[type=password]') : f.querySelector('input:not([type=password]):not([type=hidden])');
              c.focus(); c.select && c.select();
              return JSON.stringify({ok: document.activeElement === c});
            })(%s)""" % json.dumps(want)))
            if not at['ok']:
                raise studio.Refused('the sign-in form at %s has no %s field to type in' % (url, want))
            self.tab.ask('Input.insertText', {'text': value})
            time.sleep(0.1)
        b = json.loads(self.js(r"""(() => {
          const f = document.querySelector('input[type=password]').form;
          const c = f && (f.querySelector('button[type=submit], button:not([type])') || f.querySelector('button'));
          if (!c) return JSON.stringify({});
          const r = c.getBoundingClientRect();
          return JSON.stringify({x: r.left + r.width / 2, y: r.top + r.height / 2});
        })()"""))
        if 'x' not in b:
            raise studio.Refused('the sign-in form at %s has no button to sign in with' % url)
        for kind in ('mouseMoved', 'mousePressed', 'mouseReleased'):
            self.tab.ask('Input.dispatchMouseEvent', {'type': kind, 'x': b['x'], 'y': b['y'], 'button': 'left', 'clickCount': 1})
        till = time.time() + 20
        while True:
            cookies = self.tab.ask('Network.getAllCookies').get('cookies') or []
            if any(c.get('name') == 'crow_reader' for c in cookies) and not self.js("!!document.querySelector('input[type=password]')"):
                break
            if time.time() > till:
                said = self.js("(document.body.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 160)") or ''
                raise studio.Refused('the made-up reader %s was not signed in at %s in 20 s (the page says: %s)' % (who['user'], url, said))
            time.sleep(0.2)


def readers_of(path):
    """The made-up readers of a scratch workspace by role ({role: {user, password}}): a JSON file
    its seed wrote, kept in the scratch folder alone (never a real user's, never printed)."""
    with open(path, encoding='utf-8') as f:
        got = json.load(f)
    for role, who in got.items():
        if not isinstance(who, dict) or not who.get('user') or not who.get('password'):
            raise SystemExit('%s: the reader %s has no user and password' % (path, role))
    return got


def surfaces_of(words):
    """The displays `--surface` names; a word that is none of the four is refused, not left out."""
    asked = [s.strip() for s in words.split(',') if s.strip()]
    if not asked or any(s not in SURFACES for s in asked):
        raise SystemExit('--surface “%s”: the displays are %s' % (words, ', '.join(SURFACES)))
    return list(dict.fromkeys(asked))


# (a device type of app.yaml's `devices` as a display: phone is the mobile theme)
DISPLAY_OF = {'web': 'web', 'phone': 'mobile', 'vr': 'vr', 'ar': 'ar'}


def devices_in(folder):
    """A design's app id and the displays it is made for: app.yaml's `devices`, every display where it
    lists none."""
    said = flowtools.app_says(folder, 'devices')
    shown = [DISPLAY_OF[d] for d in said if d in DISPLAY_OF] if isinstance(said, list) else []
    return flowtools.app_says(folder, 'id'), ([s for s in SURFACES if s in shown] if shown else list(SURFACES))


# ---- the design, as the design package's one reader describes it ----

SURFACES_ALL = list(SURFACES)


def new_form(folder):
    """Whether a design is in the new form: data.yaml, or a flow of flows/ (`flow:`)."""
    if os.path.isfile(os.path.join(folder, 'data.yaml')):
        return True
    flows = os.path.join(folder, 'flows')
    return any(re.search(r'^flow:', studio.read(os.path.join(flows, n)), re.M) for n in studio.yaml_files(flows))


def described(args, folder, among=()):
    """A definition as describe.co says it (crow run -i describe.co FOLDER --among OTHERS, in the
    design package): the other folders given are the designs open beside it, its host checked
    among them (one folder alone: its host is not checked)."""
    tools = os.path.abspath(args.tools)
    if not os.path.isfile(os.path.join(tools, 'describe.co')):
        raise SystemExit('the design package\'s describe.co is not in %s (--tools names its folder)' % tools)
    try:
        r = subprocess.run([args.crow, 'run', '-i', 'describe.co', folder] + (['--among'] + list(among) if among else []), cwd=tools, capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise SystemExit('describe.co could not be run: %s' % e)
    if r.returncode != 0:
        raise SystemExit('describe.co could not read %s: %s' % (folder, (r.stderr or r.stdout).strip()[-600:]))
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise SystemExit('describe.co answered what is not JSON for %s' % folder)


def on_of(on):
    """The displays a thing is on: those it lists, every one where it lists none."""
    return list(on) if on else list(SURFACES_ALL)


def model_of(told):
    """The model this program holds a running app to, from describe's answers (one a folder, the
    host's first): the same keys the Studio's reader gave it, each as describe says it."""
    ids = [t.get('app', {}).get('id', '') for t in told]
    apps, faults = [], []
    for t in told:
        a = t.get('app', {})
        look = lambda e: e.get('look') if isinstance(e.get('look'), dict) else {}

        def el(e, bars):
            g = e.get('group', '')
            return {'id': e['id'], 'type': e.get('type', ''), 'label': e.get('label', ''), 'group': bars[g] if g in bars else g,
                    'on': on_of(e.get('on')), 'place': e.get('place', ''), 'tab': e.get('tab', ''), 'caption': e.get('caption', True) is not False,
                    'free': e.get('order', '') == 'free', 'shows': look(e).get('shows', ''), 'icon': look(e).get('icon', ''), 'stands': look(e).get('stands', '')}
        # (the app whose frame shows it: its host where that is one of the folders, else itself where it is the frame)
        host = a.get('host', '') if a.get('host', '') in ids else (a.get('id', '') if a.get('type') == 'shell' else '')
        pages = []
        for p in t.get('pages', []):
            # (a button whose group is a toolbar of its page stands in the toolbar's group)
            bars = {e['id']: e.get('group', '') for e in p.get('elements', []) if e.get('type') == 'toolbar' and not e.get('tab')}
            pages.append({
                'id': p['id'], 'label': p.get('label', ''), 'route': p.get('route') or '/' + p['id'], 'nav': p.get('nav', True) is not False,
                'from': p.get('from', ''), 'reach': p.get('reach') or None, 'on': on_of(p.get('on')), 'designed': bool(p.get('designed', True)),
                'groups': [{'id': g['id'], 'label': g.get('label', '')} for g in p.get('groups', []) if g.get('id')],
                'tabs': [{'id': x['id'], 'label': x.get('label', ''), 'on': on_of(x.get('on'))} for x in p.get('tabs', []) if x.get('id')],
                'elements': [el(e, bars) for e in p.get('elements', []) if e.get('id')],
            })
            for f in p.get('faults', []):
                faults.append({'app': a.get('id', ''), 'file': 'pages/%s.yaml' % p['id'], 'at': p['id'], 'says': f})
        # (a fault describe says the place of, as the Studio's own checks did: its file and the thing it names)
        placed = {x.get('says', ''): x for x in t.get('faults_at', [])}
        for f in t.get('faults', []):
            x = placed.get(f, {})
            faults.append({'app': a.get('id', ''), 'file': x.get('file', ''), 'at': x.get('at', ''), 'says': f})
        apps.append({'id': a.get('id', ''), 'name': a.get('name', ''), 'type': a.get('type', ''), 'host': host,
                     'group': a.get('group') or a.get('name', ''), 'status': a.get('status', ''),
                     'shell': [el(e, {}) for e in a.get('shell', []) if e.get('id')], 'pages': pages})
    return {'faults': faults, 'apps': apps}


def read_design(sw, folders, args=None):
    # (every folder in the new form: read through describe; else the Studio's reader reads them all)
    if args is not None and all(new_form(f) for f in folders):
        return model_of([described(args, f, [g for g in folders if g != f]) for f in folders])
    if args is not None:
        print('read by the Studio\'s reader (web/spec.js): %s not in the new form' % ', '.join(f for f in folders if not new_form(f)))
    files = []
    for i, folder in enumerate(folders):
        got = {n.replace(os.sep, '/'): studio.read(os.path.join(folder, n)) for n in studio.yaml_files(folder)}
        if 'app.yaml' not in got:
            raise studio.Refused('no app.yaml in ' + folder)
        # (and the kit beside it, whose manifests say what each kind of element is and its looks)
        files.append({'at': i, 'folder': folder, 'files': got, 'kit': studio.kit_files(folder)})
    sw.go('about:blank')
    sw.js(studio.read(os.path.join(studio.WEB, 'spec.js')) + '\n; window.LorySpec = window.LorySpec || (typeof LorySpec !== "undefined" ? LorySpec : null); true')
    return json.loads(sw.js('%s(%s)' % (READ, json.dumps(files))))


# ---- what a display holds of a page ----

def html_seen(f):
    """An HTML page's facts as the checks read them: {id: {...}}."""
    seen = {}
    for eid, g in f['got'].items():
        h = g['has']
        # (in the page but taking no room — a closed dialog's, a closed drawer's — is not shown)
        if g['box'] is None:
            continue
        seen[eid] = {
            'at': g['at'], 'group': g['group'], 'words': g['words'], 'box': g['box'], 'shut': g['shut'], 'scrolls': g['scrolls'],
            'look': g.get('look'),
            'kinds': {'datepicker': h['date'] > 0, 'timepicker': h['time'] > 0, 'number': h['number'] > 0 or h['field'] > 0, 'checkbox': h['check'] > 0,
                      'slider': h['range'] > 0, 'select': h['select'] > 0, 'textfield': h['field'] > 0, 'button': h['button'] > 0,
                      'table': h['table'] > 0, 'chart': h['chart'] > 0, 'toggle': h['check'] > 0, 'radio': h['radio'] > 0,
                      'tabs': h['tabs'] > 0, 'pagination': h['tabs'] > 0, **{k: k in g['parts'] for k in PARTS}},
            'found': ', '.join([k for k in ('date', 'time', 'number', 'check', 'range', 'radio', 'tabs', 'select', 'field', 'button', 'table', 'chart') if h[k]] + g['parts']) or g['tag'],
            'presses': True, 'disabled': h['disabled'] > 0,
            'face': g.get('face'),
        }
    return seen


def inside(b, box, slack=2):
    """Whether the box [left, top, width, height] stands within the box [left, top, right, bottom]."""
    return b[0] >= box[0] - slack and b[1] >= box[1] - slack and b[0] + b[2] <= box[2] + slack and b[1] + b[3] <= box[3] + slack


def drawn_seen(a, ids, groups):
    """What the drawn page drew, by design id: the node of that id and all under it."""
    nodes = a.get('nodes') or []
    # (a text has no key of its own, so nodes are told apart by where they stand in the list)
    first = {}
    for i, n in enumerate(nodes):
        first.setdefault(n['key'], i)
    kids = {}
    for i, n in enumerate(nodes):
        up = first.get(n.get('up', -1))
        if up is not None and up != i:
            kids.setdefault(up, []).append(i)
    targets = {}
    for t in a.get('targets') or []:
        parts = str(t.get('id', '')).split(':')
        if len(parts) >= 2 and parts[1].isdigit():
            targets.setdefault(int(parts[1]), []).append(t)
    seen = {}
    for n in nodes:
        eid = n.get('id') or ''
        if eid not in ids or eid in seen:
            continue
        at = nodes.index(n)
        under, todo = [], [at]
        while todo:
            k = todo.pop()
            under.append(k)
            todo.extend(kids.get(k, []))
        under.sort()
        subs = [nodes[k] for k in under]
        ts = [t for k in {x['key'] for x in subs if x['node'] != 'text'} for t in targets.get(k, [])]
        group, up = '', first.get(n.get('up', -1))
        if eid in groups:
            group = eid
        while not group and up is not None:
            if nodes[up].get('id') in groups:
                group = nodes[up]['id']
            nxt = first.get(nodes[up].get('up', -1))
            up = nxt if nxt != up else None
        fields = [s for s in subs if s['node'] == 'control' and s['tag'] == 'field']
        icon = any(str(t.get('id', '')).endswith(':icon') for t in ts)
        is_table = any(s['node'] == 'rows' or 'cells' in s for s in subs)
        is_chart = any(s['node'] == 'widget' and 'cells' not in s for s in subs) or any(str(t.get('id', '')).startswith(('c:', 'h:')) for t in ts)
        tabs = any(s['node'] == 'control' and s['tag'] == 'tabs' for s in subs)
        kinds = {
            'datepicker': any(s.get('type') == 'date' for s in fields) and icon,
            'timepicker': any(s.get('type') == 'time' for s in fields),
            'number': bool(fields), 'textfield': bool(fields) or any(s['node'] == 'widget' for s in subs),
            'checkbox': any(s['node'] == 'control' and s['tag'] in ('checkbox', 'toggle') for s in subs),
            'slider': any(s['node'] == 'control' and s['tag'] == 'slider' for s in subs),
            'select': any(s['node'] == 'control' and s['tag'] == 'select' for s in subs),
            'button': any(s['node'] == 'element' and s['tag'] in ('button', 'a', 'summary') for s in subs),
            'table': is_table, 'chart': is_chart, 'tabs': tabs, 'pagination': tabs,
            'toggle': any(s['node'] == 'control' and s['tag'] in ('checkbox', 'toggle') for s in subs),
            'radio': any(s['node'] == 'control' and s['tag'] == 'radio' for s in subs),
        }
        found = sorted({(s['tag'] + (' ' + s['type'] if s.get('type') else '')) for s in subs if s['node'] in ('control', 'rows', 'widget') or s['tag'] in ('button', 'a')})
        box = None
        for t in ts:
            b = [t['x'], t['y'], t['x'] + t['w'], t['y'] + t['h']]
            box = b if box is None else [min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3])]
        # (what was drawn in its box: the icons and the words; and the names its targets are pressed by)
        face = None
        if box:
            icons = [i[8] for i in a.get('icons') or [] if inside(i, box)]
            shown = ' '.join(t[8] for t in sorted((t for t in a.get('texts') or [] if inside(t, box)), key=lambda t: (round(t[1]), t[0])))
            face = {'icons': icons, 'shown': shown[:200], 'name': ' '.join(t.get('name') or '' for t in ts)[:200]}
        # (its words, then the name of each target the words do not hold already: a button's words
        # are its target's name too, read once, not "Ask again Ask again")
        words = ' '.join(s.get('words') or '' for s in subs).strip()
        for t in ts:
            nm = (t.get('name') or '').strip()
            if nm and nm not in words:
                words = (words + ' ' + nm).strip()
        seen[eid] = {
            'face': face,
            'at': at, 'group': group, 'words': words[:400], 'box': box, 'shut': False, 'scrolls': True,
            'kinds': kinds, 'found': ', '.join(found) or n['tag'], 'presses': bool(ts), 'disabled': any(s.get('disabled') for s in subs),
            'panel': int(box[0] // a['cell']) if box and a.get('cell') else None,
        }
    return seen


# ---- the checks ----

def held(page, surface, seen, said, state, drawn):
    """The faults of one page on one display in one state (a tab, or the opening state)."""
    faults, notes = [], []
    groups = {g['id']: g for g in page['groups']}
    listed = [e for e in page['elements'] if e['tab'] in ('', state)]
    before = None
    for e in listed:
        eid, on = e['id'], surface in e['on']
        s = seen.get(eid)
        if not on:
            if s:
                faults.append(('surfaces', eid, 'is on %s, which the design leaves it off (on: %s)' % (NAMES[surface], ', '.join(e['on']))))
            continue
        if not s:
            # (a button that stands in a table's rows, `stands: in-rows`, is a button of each row of
            # that table, which is held as its table: it has no id of its own)
            if e.get('stands') != 'in-rows':
                notes.append(eid)
            continue
        want = e['type']
        # (a question that failed: no empty state, and nothing of the design's)
        failed = asked_in_vain(s['words'])
        if failed:
            faults.append(('asked', eid, 'its question failed: “%s”' % failed))
        # (rows there are none of may be a short line that says so: no control in it)
        bare = want in ROWS and not any(s['kinds'].values()) and len(tokens(s['words'])) <= 20
        if want in s['kinds'] and not s['kinds'][want] and not bare and not failed:
            faults.append(('kind', eid, 'the design says %s; here it is %s' % (want, s['found'] or 'none of the controls')))
        need = tokens(e['label'])
        have = set(tokens(s['words']))
        # (an element named as its group is: the card's heading over it is its label. A button writes its
        # own words under any heading; a field, a choice or a tick unless the heading is its label)
        heading = set(tokens(groups.get(e['group'], {}).get('label', '')))
        headed = e['group'] and s['group'] == e['group'] and set(need) <= heading
        if want in LABELLED and (want == 'button' or not heading <= set(need)):
            headed = False
        # (`caption: false`: the label names what the element shows, a value; the page does not write it)
        if e['caption'] and need and not headed and sum(1 for t in need if t in have) < max(1, int(len(need) * 0.6 + 0.999)):
            faults.append(('label', eid, 'the design labels it “%s”; here it reads “%s”' % (e['label'], s['words'][:70])))
        # (how it looks, on a page of HTML: as the kit draws an element of its kind)
        look = s.get('look')
        if look and not e['place']:
            if want in ('textfield', 'number', 'datepicker', 'timepicker', 'select') and look['above'] is False:
                faults.append(('look', eid, 'its label stands beside its box; the design draws a field\'s label over it'))
            if want == 'stat' and s['box'] is not None and not (look['boxed'] and (look['big'] >= 16 or look['texts'] < 2)):
                # (a figure with no value now shows its label alone: its size is not asked)
                faults.append(('look', eid, 'is not drawn as a figure: the design draws a stat as a boxed tile, its value large (here %s, the largest words %d px)' % ('boxed' if look['boxed'] else 'no box', look['big'])))
        for says in look_faults(e, s, surface, need):
            faults.append(('look', eid, says))
        if e['group'] and not e['place'] and s['group'] != e['group']:
            faults.append(('group', eid, 'the design puts it in the group %s (“%s”); here it is in %s' % (e['group'], groups.get(e['group'], {}).get('label', '?'), s['group'] or 'no group')))
        # (`order: free`: it stands where its row or its panel does, not where the list has it)
        if not e['place'] and not e['free']:
            if before and s['at'] < before[1]:
                faults.append(('order', eid, 'comes before %s; the design lists it after' % before[0]))
            else:
                before = (eid, s['at'])
        if drawn:
            if want in PRESSED and not s['presses'] and not s['disabled']:
                faults.append(('press', eid, 'is drawn, but nothing of it can be pressed'))
        else:
            if s['box'] is not None and s['box'][2] > said['screen'] + 2 and not s['scrolls']:
                faults.append(('reach', eid, 'runs %d px past the screen\'s right edge' % round(s['box'][2] - said['screen'])))
    for g in page['groups']:
        mine = [e for e in listed if e['group'] == g['id'] and surface in e['on'] and not e['place'] and e['id'] in seen]
        s = seen.get(g['id'])
        if mine and not s:
            faults.append(('group', g['id'], 'the group “%s” has no card of its id, though %d of its elements are shown' % (g['label'], len(mine))))
        elif s and (s.get('look') or {}).get('upper'):
            faults.append(('look', g['id'], 'the card\'s heading is drawn in capitals; the design writes “%s”' % g['label']))
        elif s and tokens(g['label']) and not set(tokens(g['label'])) <= set(tokens(s['words'])):
            faults.append(('label', g['id'], 'the group is headed “%s” in the design; its card does not say so' % g['label']))
    # (an id on two tags: the first is what was held, and the second is a part nothing looked at)
    for eid in dict.fromkeys([e['id'] for e in listed] + list(groups)):
        n = list(said.get('ids') or []).count(eid)
        if n > 1:
            faults.append(('surfaces', eid, 'stands on %d places of the page; the design has it once' % n))
    return faults, notes


def look_faults(e, s, surface, need):
    """Where an element is not the look its design picks: an icon alone (an icon drawn, no words
    shown, its name holding the label, on a phone 44 px square at least), an icon and its words."""
    out, face = [], s.get('face')
    if e.get('shows') not in ('icon', 'both') or face is None:
        return out
    enough = max(1, int(len(need) * 0.6 + 0.999))
    lucky = lambda words: sum(1 for t in need if t in set(tokens(words)))
    if not face['icons']:
        out.append('the design shows it as %s; no icon is drawn in it' % e['shows'])
    elif e.get('icon') and e['icon'].replace('_', '-') not in [i.replace('_', '-') for i in face['icons']]:
        out.append('the design\'s icon is %s; here it is %s' % (e['icon'], ', '.join(face['icons'])))
    if e['shows'] == 'icon':
        if tokens(face['shown']):
            out.append('the design shows an icon alone; it shows the words “%s”' % face['shown'][:70])
        if need and lucky(face['name']) < enough:
            out.append('an icon alone is named by its label, “%s”, as its tip; here its name is “%s”' % (e['label'], face['name'][:70]))
        if surface == 'mobile' and s['box'] is not None and min(s['box'][2] - s['box'][0], s['box'][3] - s['box'][1]) < 44 - 0.5:
            out.append('an icon alone is %d by %d px on a phone; a press needs 44 by 44 (the kit\'s least)' % (round(s['box'][2] - s['box'][0]), round(s['box'][3] - s['box'][1])))
    if e['shows'] == 'both' and need and lucky(face['shown']) < enough:
        out.append('the design shows its icon and its words, “%s”; the words shown are “%s”' % (e['label'], face['shown'][:70]))
    return out


def frame_held(model, app, page, surface, ids, title, bar=None):
    """The frame around a page: its own elements, the navigation in the design's order, the title."""
    faults = []
    host = next((a for a in model['apps'] if a['id'] == app['host']), None) or app
    for e in host['shell']:
        if surface in e['on'] and e['place'] != 'bar' and e['id'] not in ids:
            faults.append(('frame', e['id'], 'the frame\'s “%s” is not on the page' % e['label']))
    # (the headset's own bar under the page: its buttons one for one with the design's, in its order)
    if bar is not None:
        want = [e for e in host['shell'] if surface in e['on'] and e['place'] == 'bar']
        got = {b['id']: b['label'] for b in bar}
        for e in want:
            if e['id'] not in got:
                faults.append(('frame', e['id'], 'the bar has no “%s”' % e['label']))
            elif not set(tokens(e['label'])) <= set(tokens(got[e['id']])):
                faults.append(('label', e['id'], 'the design labels it “%s”; the bar reads “%s”' % (e['label'], got[e['id']])))
        for b in bar:
            if b['id'] not in [e['id'] for e in want]:
                faults.append(('frame', b['id'], 'is in the bar (“%s”), and not in the design' % b['label']))
        both = [b['id'] for b in bar if b['id'] in [e['id'] for e in want]]
        if both != [e['id'] for e in want if e['id'] in both]:
            faults.append(('frame', 'bar', 'its buttons are not in the design\'s order: ' + ' '.join(both)))
    wanted = []
    for a in [host] + [x for x in model['apps'] if x['host'] == host['id'] and x is not host]:
        wanted.append('nav-group-' + a['id'])
        wanted.extend('nav-' + p['id'] for p in a['pages'] if p['nav'] and surface in p['on'])
    have = [i for i in ids if i.startswith('nav-')]
    for w in wanted:
        if w not in have:
            faults.append(('frame', w, 'the navigation has no entry of this id'))
    shown = [i for i in have if i in wanted]
    if shown != [w for w in wanted if w in shown]:
        faults.append(('frame', 'navigation', 'its entries are not in the design\'s order: ' + ' '.join(shown[:8]) + ' …'))
    for i in have:
        if i not in wanted:
            faults.append(('frame', i, 'is in the navigation, and not in the design'))
    # (a page reached from another, `/runs/:run`, is titled by what it shows, not by its name in the design)
    if title is not None and not page.get('from') and tokens(page['label']) and not set(tokens(page['label'])) <= set(tokens(title)):
        faults.append(('frame', 'title', 'the page is titled “%s”; the design calls it “%s”' % (title, page['label'])))
    return faults


def extras(page, ids):
    """Ids the page carries that the design does not list (a numbered repeat of one it lists is let by)."""
    known = {e['id'] for e in page['elements']} | {g['id'] for g in page['groups']} | {t['id'] for t in page['tabs']}
    heads = {}
    for k in known:
        heads[k.split('-')[0]] = heads.get(k.split('-')[0], 0) + 1
    if not heads:
        return []
    head = max(heads, key=heads.get) + '-'
    out = []
    for i in dict.fromkeys(ids):
        if i.startswith(head) and i not in known and re.sub(r'-\d+$', '', i) not in known:
            out.append(i)
    return out


def reached(sw, model, page, base, args):
    """The address of a page whose route varies (`/runs/:run`): the first link to it in the element its `from` names."""
    src = next((p for a in model['apps'] for p in a['pages'] if any(e['id'] == page['from'] for e in p['elements'])), None)
    if not src:
        return ''
    like = '^' + re.sub(r':[A-Za-z_]+', '[^/]+', re.escape(page['route']).replace('\\:', ':')) + '$'
    sw.phone(False)
    sw.html(base + src['route'])
    tab = next((e['tab'] for e in src['elements'] if e['id'] == page['from']), '')
    if tab:
        sw.html_tab(next(t['label'] for t in src['tabs'] if t['id'] == tab))
    time.sleep(args.settle)
    return sw.js("""((id, like) => { const e = document.getElementById(id); if (!e) return '';
      const a = [...e.querySelectorAll('a[href]')].find((x) => new RegExp(like).test(new URL(x.href).pathname));
      return a ? new URL(a.href).pathname : ''; })(%s, %s)""" % (json.dumps(page['from']), json.dumps(like))) or ''


# (the link to the page a reach opens, in the Nth row of a table of the page it starts on)
ROW_LINK = r"""((id, place, head) => {
  const e = document.getElementById(id);
  if (!e) return JSON.stringify({error: 'no element of id ' + id + ' on the page'});
  const rows = [...e.querySelectorAll('tbody tr')];
  if (place < 1 || place > rows.length) return JSON.stringify({error: 'the table ' + id + ' shows ' + rows.length + ' rows, and no row ' + place});
  const at = (p) => p === head || p.startsWith(head + '/') || p.startsWith(head + '?');
  const a = [...rows[place - 1].querySelectorAll('a[href]')].find((x) => at(new URL(x.href).pathname));
  if (!a) return JSON.stringify({error: 'its row ' + place + ' holds no link to ' + head + '/…'});
  a.scrollIntoView({block: 'center', inline: 'center'});
  const r = a.getBoundingClientRect();
  return JSON.stringify({x: r.left + Math.min(r.width / 2, 24), y: r.top + r.height / 2, href: a.getAttribute('href')});
})(%s, %d, %s)"""

# (the Nth row of a table whose rows are not pressed themselves, a page by hand's: its first control
# that sends a click, Experiments' pick)
ROW_CONTROL = r"""((id, place) => {
  const e = document.getElementById(id);
  if (!e) return JSON.stringify({error: 'no element of id ' + id + ' on the page'});
  const rows = [...e.querySelectorAll('tbody tr')];
  if (place < 1 || place > rows.length) return JSON.stringify({error: 'the table ' + id + ' shows ' + rows.length + ' rows, and no row ' + place});
  const c = rows[place - 1].querySelector('[data-crow-click]');
  if (!c) return JSON.stringify({error: 'its row ' + place + ' holds nothing that a press picks'});
  c.scrollIntoView({block: 'center', inline: 'center'});
  const r = c.getBoundingClientRect();
  return JSON.stringify({x: r.left + r.width / 2, y: r.top + r.height / 2, words: (c.innerText || '').trim()});
})(%s, %d)"""

# (what a pick's own control reads once its row is picked: a row shown picked is not pressed again,
# which would take the pick back)
PICKED = ('\u2611', '\u2612', '\u2713', '\u2714')


def reach_from(model, page):
    """The page a reach starts on (the one whose elements hold its `pick`), or None."""
    pick = (page.get('reach') or {}).get('pick', '')
    return next((p for a in model['apps'] for p in a['pages'] if p['id'] != page['id'] and any(e['id'] == pick for e in p['elements'])), None)


def drawn_hand_row(sw, pick, place, head):
    """In the headset, the Nth row of a table written by hand chosen by a press on it, then what it
    holds pressed: its link to `head` (a page's address) where one is named, else its first button."""
    import play
    try:
        sw.drawn_row(pick, place)
    except play.Played as e:
        # (a hand table's row chosen sends nothing: the choice is the drawn page's own)
        if 'sent nothing' not in str(e):
            raise
    sw.js('__sw.frames(6)')
    a = sw.drawn_audit()
    subs = sw.subtree(a, pick) or []
    body = next((i for i, x in enumerate(subs) if x.get('tag') == 'tbody'), -1)
    trs = [i for i, x in enumerate(subs) if i > body and x.get('tag') == 'tr' and x.get('node') == 'element']
    if place > len(trs):
        raise play.Played('its table holds %d rows, and no row %d' % (len(trs), place))
    mine = subs[trs[place - 1]:(trs[place] if place < len(trs) else len(subs))]
    if head:
        want = [x for x in mine if (x.get('href') or '').split('?')[0].startswith(head)]
        what = 'a link to %s/…' % head
    else:
        want = [x for x in mine if x.get('tag') == 'button']
        what = 'a button'
    if not want:
        raise play.Played('its row %d holds no %s' % (place, what))
    key = str(want[0]['key'])
    at = mine.index(want[0])
    if not head and at + 1 < len(mine) and mine[at + 1].get('node') == 'text' and (mine[at + 1].get('words') or '').strip() in PICKED:
        return
    till = time.time() + 5
    while True:
        tid = next((t['id'] for t in a['targets'] if len(t['id'].split(':')) == 2 and t['id'].split(':')[1] == key), '')
        if tid or time.time() > till:
            break
        sw.js('__sw.frames(6)')
        a = sw.drawn_audit()
    if not tid:
        raise play.Played('its row %d was chosen, and %s of it is not drawn to press' % (place, what))
    sw.drawn_hit(tid)
    sw.js('__sw.frames(10)')


def drawn_picked_already(sw, pick, place):
    """Whether the Nth row of a drawn table of the kit's shows picked already (its `_picked` cell, or
    the table's mark): a reader leaves it so, where a press would take the pick back."""
    subs = sw.subtree(sw.drawn_audit(), pick) or []
    rows = next((x for x in subs if x.get('node') == 'rows'), {})
    cells, marked = rows.get('cells') or [], rows.get('marked') or ''
    if marked and len(marked) >= place:
        return marked[place - 1] == 'm'
    head = [str(c) for c in (cells[0] if cells else [])]
    if '_picked' in head and place < len(cells):
        return str(cells[place][head.index('_picked')]).lower() == 'true'
    return False


def reached_by(sw, model, page, surface, base, args):
    """The address of a page whose design says how a reader reaches it (`reach`), reached so on a
    display: the page holding the table opened, its tab chosen, its rows picked as a reader picks them
    (a click, a tap, a press in the headset), its button pressed, and where the display then is. With
    no `press`, the row's own link to the page pressed. Refused, in words, where it is not reached."""
    import play  # (the player's presses: it holds this module's Held as its own)
    r = page['reach']
    pick, press, rows = r.get('pick', ''), r.get('press', ''), r.get('rows') or [1]
    src = reach_from(model, page)
    if not src:
        raise studio.Refused('`%s` is not an element of another page' % pick)
    head = page['route'].split('/:')[0]
    drawn, mobile = surface in ('vr', 'ar'), surface == 'mobile'
    if drawn:
        sw.phone(False)
        sw.args.theme = surface
        sw.drawn_page(base + '/_drawn' + src['route'])
    else:
        sw.phone(mobile)
        sw.html(base + src['route'])
    tab = next((e['tab'] for e in src['elements'] if e['id'] == pick), '')
    if tab:
        label = next(t['label'] for t in src['tabs'] if t['id'] == tab)
        if not (sw.drawn_tab(label) if drawn else sw.html_tab(label)):
            raise studio.Refused('no tab reads “%s” on %s to press' % (label, src['route']))
        if not drawn:
            time.sleep(args.settle)
    labels = {e['id']: e['label'] for e in src['elements']}
    # (a table a page writes by hand, Experiments' runs: in the headset a row is chosen by a press, and
    # what it holds to press, its link and its buttons, is then drawn under the table)
    held = (sw.subtree(sw.drawn_audit(), pick) or []) if drawn else []
    hand = any(x.get('node') == 'element' and x.get('tag') == 'table' for x in held) and not any(x.get('node') == 'rows' for x in held)
    try:
        for n in rows:
            if drawn and hand:
                drawn_hand_row(sw, pick, int(n), head if not press else '')
            elif press and drawn:
                if not drawn_picked_already(sw, pick, int(n)):
                    sw.drawn_row(pick, int(n), (press,))
            elif press:
                try:
                    sw.html_row(pick, int(n), mobile)
                except play.Played:
                    c = json.loads(sw.js(ROW_CONTROL % (json.dumps(pick), int(n))))
                    if c.get('error'):
                        raise play.Played(c['error'])
                    if c.get('words') not in PICKED:
                        sw.html_point(c['x'], c['y'], mobile)
                time.sleep(args.settle)
            elif drawn:
                raise play.Played('its rows are a table of the kit\'s, whose row holds no link of its own to press')
            else:
                c = json.loads(sw.js(ROW_LINK % (json.dumps(pick), int(n), json.dumps(head))))
                if c.get('error'):
                    raise play.Played(c['error'])
                sw.html_point(c['x'], c['y'], mobile)
        if press:
            sw.drawn_press_el(press, labels.get(press, '')) if drawn else sw.html_press(press, mobile)
    except play.Played as e:
        raise studio.Refused(str(e))
    # (where the display is once the page is opened: its address, the drawn page's without /_drawn)
    want = ('/_drawn' if drawn else '') + head
    till = time.time() + 20
    while True:
        at = sw.where() or ''
        path = at.split('?')[0]
        if path == want or path.startswith(want + '/'):
            break
        if time.time() > till:
            raise studio.Refused('its rows %s of `%s` were picked%s, and the display stayed at %s' % (
                ', '.join(str(n) for n in rows), pick, ' and `%s` pressed' % press if press else '', at))
        time.sleep(0.2)
    return at[len('/_drawn'):] if drawn else at


def reach_words(page):
    r = page['reach']
    rows = r.get('rows') or [1]
    return 'row%s %s of `%s` picked%s' % ('' if len(rows) == 1 else 's', ', '.join(str(n) for n in rows), r.get('pick', ''),
                                         ', then `%s` pressed' % r['press'] if r.get('press') else ' (its link)')


def states_of(page, surface):
    tabs = [t for t in page['tabs'] if surface in t['on']]
    return [('', '')] + [(t['id'], t['label']) for t in tabs]


def one_surface(sw, model, app, page, surface, base, args, kept):
    """A page on a display, state by state: {state: {seen, faults, notes}}, and the frame's faults."""
    ids = [e['id'] for e in page['elements']] + [g['id'] for g in page['groups']] + [t['id'] for t in page['tabs']]
    groups = [g['id'] for g in page['groups']]
    out, frame = {}, []
    drawn = surface in ('vr', 'ar')
    if drawn:
        sw.args.theme = surface
        sw.drawn_page(base + '/_drawn' + page['route'])
    else:
        sw.phone(surface == 'mobile')
        sw.html(base + page['route'])
    for k, (state, label) in enumerate(states_of(page, surface)):
        if state:
            pressed = sw.drawn_tab(label, base + '/_drawn' + kept[state] if kept.get(state) else '') if drawn else sw.html_tab(label)
            if not pressed:
                out[state] = {'seen': {}, 'faults': [('shown', state, 'no tab reads “%s” to press' % label)], 'notes': []}
                continue
            if not drawn:
                time.sleep(args.settle)
                # (where the page is now: a tab kept in the address is entered there in the headset)
                at = sw.where()
                if at and at != page['route'] and not kept.get(state):
                    kept[state] = at
        if drawn:
            a = sw.audit()
            seen = drawn_seen(a, set(ids), set(groups))
            said = {'screen': 0, 'wide': 0, 'ids': [n.get('id') for n in a.get('nodes') or [] if n.get('id')], 'title': None, 'failed': [n['words'][:80] for n in a.get('nodes') or [] if n['node'] == 'failed']}
        else:
            f = sw.html_facts(ids, groups)
            seen = html_seen(f)
            said = f
        faults, notes = held(page, surface, seen, said, state, drawn)
        if not drawn and said['wide'] > said['screen'] + 2:
            faults.append(('reach', 'page', 'the page scrolls sideways: %d px wide on a %d px screen' % (said['wide'], said['screen'])))
        for words in said.get('failed') or []:
            faults.append(('shown', 'page', 'a part failed: ' + words))
        if k == 0:
            frame = frame_held(model, app, page, surface, said['ids'], said.get('title'), a.get('bar') or [] if drawn else None)
            for i in extras(page, said['ids']):
                faults.append(('surfaces', i, 'is on the page, and not in the design'))
        out[state] = {'seen': seen, 'faults': faults, 'notes': notes}
    return out, frame


def across(page, got, surfaces):
    """What one display shows and another does not, in the same state; and VR against AR."""
    faults = {s: [] for s in surfaces}
    for state in {k for s in surfaces for k in got.get(s, {})}:
        for e in page['elements'] + [{'id': g['id'], 'on': list(SURFACES), 'tab': ''} for g in page['groups']]:
            on = [s for s in surfaces if s in e['on'] and state in got.get(s, {})]
            have = [s for s in on if e['id'] in got[s][state]['seen']]
            if have and len(have) < len(on):
                for s in on:
                    if s not in have:
                        faults[s].append(('shown', e['id'], 'is on %s and not on %s%s' % (', '.join(NAMES[h] for h in have), NAMES[s], ' (tab %s)' % state if state else '')))
        if 'vr' in surfaces and 'ar' in surfaces and state in got.get('vr', {}) and state in got.get('ar', {}):
            v, r = got['vr'][state]['seen'], got['ar'][state]['seen']
            for eid in v:
                if eid in r and v[eid]['box'] and r[eid]['box'] and any(abs(x - y) > 2 for x, y in zip(v[eid]['box'], r[eid]['box'])):
                    faults['ar'].append(('surfaces', eid, 'stands elsewhere in AR than in VR (%s against %s)' % ([round(x) for x in r[eid]['box']], [round(x) for x in v[eid]['box']])))
    return faults


def main():
    p = argparse.ArgumentParser(description='A running app held against its design, page by page, on every display')
    p.add_argument('design', nargs='+', help='the design\'s folders (each with its app.yaml), the host\'s first')
    p.add_argument('--at', required=True, help='the app\'s address (http://127.0.0.1:3940)')
    p.add_argument('--page', action='append', default=[], help='only this page (its id); may be given again')
    p.add_argument('--surface', default=','.join(SURFACES), help='the displays, of web, mobile, vr, ar')
    p.add_argument('--settle', type=float, default=1.5, help='seconds an HTML page is given to settle')
    p.add_argument('--json', default='', help='write the whole report here')
    p.add_argument('--list', action='store_true', help='every fault, not the first few of each page')
    p.add_argument('--show', action='store_true', help='a browser window, not a headless one')
    p.add_argument('--readers', default='', help='a scratch workspace\'s made-up readers by role (a JSON file its seed wrote): the pages are held as one of them, signed in')
    p.add_argument('--as', dest='reader', default='admin', help='the role of --readers to sign in as (admin unless given)')
    p.add_argument('--tools', default=os.path.join(os.path.dirname(HERE), 'packages', 'design'), help='the folder of describe.co (lory/packages/design, beside this one, unless given)')
    p.add_argument('--crow', default=os.environ.get('CROW', 'crow'), help='the crow describe.co runs with ($CROW, else the one on PATH)')
    args = p.parse_args()
    args.theme = 'vr'
    readers = readers_of(args.readers) if args.readers else {}
    if readers and args.reader not in readers:
        raise SystemExit('%s holds no reader %s (it holds %s)' % (args.readers, args.reader, ', '.join(readers)))
    surfaces = surfaces_of(args.surface)
    base = args.at.rstrip('/')
    # (each app checked on the device types it is made for alone: its app.yaml's devices)
    made_for = {}
    for d in args.design:
        aid, shown = devices_in(os.path.abspath(d))
        made_for[aid] = shown
        left = [s for s in surfaces if s not in shown]
        if left:
            print('%s is made for %s: not checked on %s' % (aid, ', '.join(NAMES[s] for s in shown), ', '.join(NAMES[s] for s in left)))
    import play  # (its player: the presses a page's `reach` makes, over this browser)
    sw = play.Player(args)
    report, bad, t0 = [], 0, time.time()
    try:
        model = read_design(sw, [os.path.abspath(d) for d in args.design], args)
        pages = [p['id'] for a in model['apps'] for p in a['pages']]
        if any(p not in pages for p in args.page):
            raise SystemExit('the design has no page %s (it has %s)' % (', '.join(p for p in args.page if p not in pages), ', '.join(pages) or 'none'))
        if readers:
            # (once: the cookie stands for every page and display of this browser)
            first = next(p for a in model['apps'] for p in a['pages'] if not p['from'])
            sw.sign_in(base + first['route'], readers[args.reader])
            print('held as the made-up %s %s, signed in' % (args.reader, readers[args.reader]['user']))
        for f in model['faults']:
            print('the design itself: %s %s %s: %s' % (f.get('app', ''), f.get('file', ''), f.get('at', ''), f.get('says', '')))
            bad += 1
        print('%-28s' % 'page' + ''.join(' %-7s' % NAMES[s] for s in surfaces) + '  not shown in its opening states')
        for app in model['apps']:
            for page in app['pages']:
                if args.page and page['id'] not in args.page:
                    continue
                row = {'app': app['id'], 'page': page['id'], 'route': page['route'], 'faults': {}, 'not_shown': []}
                got, kept, route = {}, {}, ''
                if page['designed'] and page['from']:
                    why = 'no link in `%s` leads to it (%s)' % (page['from'], page['route'])
                    try:
                        route = reached(sw, model, page, base, args)
                    except studio.Refused as e:
                        why = 'the page with `%s` could not be opened: %s' % (page['from'], e)
                if not page['designed']:
                    row['faults'] = {s: [('shown', page['id'], 'the design has no elements for this page yet')] for s in surfaces}
                elif page['from'] and not route:
                    row['faults'] = {s: [('reach', page['id'], why)] for s in surfaces}
                else:
                    if route:
                        page = dict(page, route=route)
                        row['route'] = route
                    for s in surfaces:
                        if s not in page['on'] or s not in made_for.get(app['id'], SURFACES):
                            continue
                        held = page
                        if page.get('reach'):
                            # (reached on this display as a reader reaches it, then held at that address)
                            try:
                                held = dict(page, route=reached_by(sw, model, page, s, base, args))
                            except studio.Refused as e:
                                row['faults'][s] = [('reach', page['id'], 'not reached by %s: %s' % (reach_words(page), e))]
                                continue
                            if s == 'web':
                                row['route'] = held['route']
                        try:
                            got[s], frame = one_surface(sw, model, app, held, s, base, args, kept)
                            row['faults'][s] = frame + [f for st in got[s].values() for f in st['faults']]
                        except studio.Refused as e:
                            row['faults'][s] = [('shown', page['id'], 'the page could not be held: %s' % e)]
                    for s, fs in across(page, got, [x for x in surfaces if x in got]).items():
                        row['faults'][s].extend(fs)
                    for s in got:
                        # (what a flow brings may be absent as a page opens, never all there is of it)
                        n = sum(1 for e in page['elements'] if s in e['on'])
                        if n and not any(st['seen'] for st in got[s].values()):
                            row['faults'][s].append(('shown', page['id'], 'nothing of the design is on the page, none of its %d element%s and no card' % (n, '' if n == 1 else 's')))
                    everywhere = None
                    for s in got:
                        shown = {eid for st in got[s].values() for eid in st['seen']}
                        missing = {e['id'] for e in page['elements'] if s in e['on'] and e.get('stands') != 'in-rows'} - shown
                        everywhere = missing if everywhere is None else everywhere & missing
                    row['not_shown'] = sorted(everywhere or [])
                sw.phone(False)
                n = sum(len(v) for v in row['faults'].values())
                bad += n
                print('%-28s' % ('%s/%s' % (app['id'], page['id']))[:28] + ''.join(' %-7s' % ('-' if s not in row['faults'] else ('ok' if not row['faults'][s] else str(len(row['faults'][s])))) for s in surfaces)
                      + '  %d of %d' % (len(row['not_shown']), len(page['elements'])))
                for s in surfaces:
                    fs = row['faults'].get(s) or []
                    for kind, at, says in (fs if args.list else fs[:4]):
                        print('    %-6s %-8s %s: %s' % (NAMES[s], kind, at, says))
                    if not args.list and len(fs) > 4:
                        print('    %-6s … and %d more (--list)' % (NAMES[s], len(fs) - 4))
                report.append(row)
    finally:
        sw.close()
    held_on = [s for s in surfaces if any(s in row['faults'] for row in report)]
    n = sum(1 for row in report if row['faults'])
    if n:
        print('-- held %d page%s on %s in %.0f s: %s' % (n, '' if n == 1 else 's', ', '.join(NAMES[s] for s in held_on), time.time() - t0,
                                                       'the app is its design' if not bad else '%d fault%s' % (bad, '' if bad == 1 else 's')))
    else:
        print('-- held no page: none of these is on %s in the design' % ', '.join(NAMES[s] for s in surfaces))
    if args.json:
        with open(args.json, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=1)
    return 1 if bad or not n else 0


if __name__ == '__main__':
    sys.exit(main())
