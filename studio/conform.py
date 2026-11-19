"""A running app held against its design, page by page, on every display.

The design is the folders Lory Studio's Design page opens (app.yaml,
pages/ID.yaml: `studio/README.md`), read by the Studio's own reader
(`web/spec.js`), so this program and the Design page agree on what a design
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
             table a table, a chart a chart, and so on
  label      its words hold the design's label
  group      it stands in the group the design puts it in (the group's card
             carries the group's id)
  order      it comes after the element the design lists before it
  reach      (web, mobile) it does not run past the screen's right edge, and
             the page does not scroll sideways
  press      (vr, ar) a control that is pressed has something to press
  surfaces   an element the design leaves off a display is not on it

and of the frame: its own elements, the navigation's groups and entries in
the design's order, the page's title; and that VR and AR draw the same.

    python3 -I studio/conform.py ../myna/spec ../finchdash/spec --at http://127.0.0.1:3940
    … --page simulation            one page (its id); may be given again
    … --surface web,vr             only these displays
    … --json report.json           the whole report
    … --list                       every fault, not the first few of each page

It presses nothing but a page's own tabs. It exits 1 where a fault is found.
"""
import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'tests', 'drawn'))
import studio  # noqa: E402
import sweep  # noqa: E402

SURFACES = ('web', 'mobile', 'vr', 'ar')
NAMES = {'web': 'Web', 'mobile': 'Phone', 'vr': 'VR', 'ar': 'AR'}
PRESSED = ('button', 'select', 'checkbox', 'slider', 'textfield', 'number', 'datepicker', 'timepicker')

# the design, as the Studio's reader reads it: {apps: [{id, name, type, host, group, shell, pages}]}
READ = r"""((folders) => {
  const S = LorySpec, model = S.build(folders), bad = S.check(model);
  const el = (e, tab) => ({id: e.id, type: e.type, label: e.label || '', group: e.group || '', on: S.on_of(e), place: e.place || '', tab: tab || '', caption: e.caption !== false, free: e.order === 'free'});
  return JSON.stringify({faults: bad, apps: model.apps.map((a) => ({
    id: a.id, name: a.name, type: a.type, host: (S.host_of(model, a) || {}).id || '',
    group: ((a.raw.application || {}).navigation || {}).group || a.name,
    status: (a.raw.application || {}).status || '',
    shell: S.shell_elements(a).filter((e) => e && e.id).map((e) => el(e)),
    pages: a.pages.map((p) => ({
      id: p.id, label: p.meta.label || '', route: p.meta.route || '/' + p.id, nav: p.meta.nav !== false, from: p.meta.from || '', on: S.on_of(p.meta), designed: !!p.body,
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
            chart: has('canvas, svg, [data-crow-widget]'), disabled: has('[disabled]')},
    };
    // (how it looks, as the design's wireframe draws its kind: a field's label over its box, a figure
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
  }
  const t = document.querySelector('.pagetitle');
  return JSON.stringify({got, ids: all.filter((e) => e.id).map((e) => e.id), title: t ? t.innerText.trim() : null, wide: document.documentElement.scrollWidth, screen: innerWidth,
                         failed: (document.body.innerText.match(/error: [^\n]{0,80}/g) || []).slice(0, 3)});
})"""


def tokens(words):
    return re.findall(r'[0-9a-z]+', (words or '').lower())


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
        till = time.time() + 20
        while time.time() < till:
            if self.js("!!document.querySelector('.mainbody, .pagetitle, main, .shell')"):
                break
            time.sleep(0.2)
        time.sleep(self.args.settle)

    def html_facts(self, ids, groups):
        return json.loads(self.js('%s(%s, %s)' % (HTML, json.dumps(ids), json.dumps(groups))))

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


def read_design(sw, folders):
    files = []
    for i, folder in enumerate(folders):
        got = {}
        for root, _dirs, names in os.walk(folder):
            for n in names:
                if n.endswith('.yaml'):
                    path = os.path.join(root, n)
                    got[os.path.relpath(path, folder).replace(os.sep, '/')] = studio.read(path)
        if 'app.yaml' not in got:
            raise studio.Refused('no app.yaml in ' + folder)
        files.append({'at': i, 'folder': folder, 'files': got})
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
                      'table': h['table'] > 0, 'chart': h['chart'] > 0},
            'found': ', '.join(k for k in ('date', 'time', 'number', 'check', 'range', 'select', 'field', 'button', 'table', 'chart') if h[k]) or g['tag'],
            'presses': True, 'disabled': h['disabled'] > 0,
        }
    return seen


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
        kinds = {
            'datepicker': any(s.get('type') == 'date' for s in fields) and icon,
            'timepicker': any(s.get('type') == 'time' for s in fields),
            'number': bool(fields), 'textfield': bool(fields) or any(s['node'] == 'widget' for s in subs),
            'checkbox': any(s['node'] == 'control' and s['tag'] in ('checkbox', 'toggle') for s in subs),
            'slider': any(s['node'] == 'control' and s['tag'] == 'slider' for s in subs),
            'select': any(s['node'] == 'control' and s['tag'] == 'select' for s in subs),
            'button': any(s['node'] == 'element' and s['tag'] in ('button', 'a', 'summary') for s in subs),
            'table': is_table, 'chart': is_chart,
        }
        found = sorted({(s['tag'] + (' ' + s['type'] if s.get('type') else '')) for s in subs if s['node'] in ('control', 'rows', 'widget') or s['tag'] in ('button', 'a')})
        box = None
        for t in ts:
            b = [t['x'], t['y'], t['x'] + t['w'], t['y'] + t['h']]
            box = b if box is None else [min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3])]
        seen[eid] = {
            'at': at, 'group': group, 'words': ' '.join(s.get('words') or '' for s in subs)[:400], 'box': box, 'shut': False, 'scrolls': True,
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
            notes.append(eid)
            continue
        want = e['type']
        # (a table or a chart with nothing to show may be a short line that says so: no control in it)
        bare = want in ('table', 'chart') and not any(s['kinds'].values()) and len(tokens(s['words'])) <= 20
        if want in s['kinds'] and not s['kinds'][want] and not bare:
            faults.append(('kind', eid, 'the design says %s; here it is %s' % (want, s['found'] or 'none of the controls')))
        need = tokens(e['label'])
        have = set(tokens(s['words']))
        # (an element named as its group is: the card's heading over it is its label)
        headed = e['group'] and s['group'] == e['group'] and set(need) <= set(tokens(groups.get(e['group'], {}).get('label', '')))
        # (`caption: false`: the label names what the element shows, a value; the page does not write it)
        if e['caption'] and need and not headed and sum(1 for t in need if t in have) < max(1, int(len(need) * 0.6 + 0.999)):
            faults.append(('label', eid, 'the design labels it “%s”; here it reads “%s”' % (e['label'], s['words'][:70])))
        # (how it looks, on a page of HTML: as the design's wireframe draws an element of its kind)
        look = s.get('look')
        if look and not e['place']:
            if want in ('textfield', 'number', 'datepicker', 'timepicker', 'select') and look['above'] is False:
                faults.append(('look', eid, 'its label stands beside its box; the design draws a field\'s label over it'))
            if want == 'stat' and s['box'] is not None and not (look['boxed'] and (look['big'] >= 16 or look['texts'] < 2)):
                # (a figure with no value now shows its label alone: its size is not asked)
                faults.append(('look', eid, 'is not drawn as a figure: the design draws a stat as a boxed tile, its value large (here %s, the largest words %d px)' % ('boxed' if look['boxed'] else 'no box', look['big'])))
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
    return faults, notes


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
    args = p.parse_args()
    args.theme = 'vr'
    surfaces = [s for s in args.surface.split(',') if s in SURFACES]
    base = args.at.rstrip('/')
    sw = Held(args)
    report, bad, t0 = [], 0, time.time()
    try:
        model = read_design(sw, [os.path.abspath(d) for d in args.design])
        for f in model['faults']:
            print('the design itself: %s %s %s: %s' % (f.get('app', ''), f.get('file', ''), f.get('at', ''), f.get('says', '')))
            bad += 1
        print('%-28s' % 'page' + ''.join(' %-7s' % NAMES[s] for s in surfaces) + '  not shown in its opening states')
        for app in model['apps']:
            for page in app['pages']:
                if args.page and page['id'] not in args.page:
                    continue
                row = {'app': app['id'], 'page': page['id'], 'route': page['route'], 'faults': {}, 'not_shown': []}
                got, kept = {}, {}
                if not page['designed']:
                    row['faults'] = {s: [('shown', page['id'], 'the design has no elements for this page yet')] for s in surfaces}
                elif page['from'] and not reached(sw, model, page, base, args):
                    row['faults'] = {s: [('reach', page['id'], 'no link in `%s` leads to it (%s)' % (page['from'], page['route']))] for s in surfaces}
                else:
                    if page['from']:
                        page = dict(page, route=reached(sw, model, page, base, args))
                        row['route'] = page['route']
                    for s in surfaces:
                        if s not in page['on']:
                            continue
                        try:
                            got[s], frame = one_surface(sw, model, app, page, s, base, args, kept)
                            row['faults'][s] = frame + [f for st in got[s].values() for f in st['faults']]
                        except studio.Refused as e:
                            row['faults'][s] = [('shown', page['id'], 'the page could not be held: %s' % e)]
                    for s, fs in across(page, got, [x for x in surfaces if x in got]).items():
                        row['faults'][s].extend(fs)
                    everywhere = None
                    for s in got:
                        shown = {eid for st in got[s].values() for eid in st['seen']}
                        missing = {e['id'] for e in page['elements'] if s in e['on']} - shown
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
    print('-- held %d page%s on %s in %.0f s: %s' % (len(report), '' if len(report) == 1 else 's', ', '.join(NAMES[s] for s in surfaces), time.time() - t0,
                                                   'the app is its design' if not bad else '%d fault%s' % (bad, '' if bad == 1 else 's')))
    if args.json:
        with open(args.json, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=1)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
