"""What the designer writes into a design's files: the words read back as
they were typed, and the rest of the file as it was.

    python3 -I tests/designer_files_check.py --scratch FOLDER [--crow CROW] [--tools DESIGN] [DESIGN-FOLDER ...]

spec.js and flow.js are run in a page of a headless Chrome, nothing served.
What they write is read twice: by spec.js, and by the design package's own
reader (yaml.co, run interpreted by a small program made in FOLDER).

1. READ: texts a person may write in a design's file (an apostrophe before a
   comment, `1e3`, `Null`, a \\ before a quote's end, a key that starts with a
   digit or is named `constructor`) are read alike by both. MEANT: others are
   read by spec.js as they are meant: a quote inside a plain word, a list at
   its key's own column, a byte-order mark.
2. WORDS: words that YAML would take for something else (`1e3`, `Status:`,
   `a, b` in a list, two lines) are written in every place a file may hold
   one, and both read back the word that was given.
3. KEPT: a file, a change, and the file wanted, byte for byte: the comments,
   the blank lines, the quoting, a map or a list on one line, the line ends.
4. Every YAML file of the design folders named (Myna's beside Lory, the kit's
   sample and the design package's trial unless said) is read alike by both,
   written back unchanged as the same bytes, and each of its values changed in
   turn (at most 40 a file) changes its own line and no other.

Prints PASS or what differs. Standard library only.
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
import studio  # noqa: E402

LORY = os.path.dirname(STUDIO)
DESIGNS = [os.path.join(LORY, 'packages', 'kit', 'sample', 'design'), os.path.join(LORY, 'packages', 'design', 'tests', 'trial', 'design'), os.path.join(os.path.dirname(LORY), 'myna', 'design')]

READ = [
    "label: Reader's choice # as asked\nb: 1\n", 'label: 24" monitor # a note\n', "l: { a: Reader's choice, b: 1 } # a note\n",
    'm: { path: "C:\\\\", b: 1 }\n', 'm: ["a\\\\", b]\n', 'a: "x\\ty\\r\\/z"\n', 'a: "5\\" wide # y"\n', 'a: "5\\" wide" # y\n', "a: 'it''s' # y\n",
    'constructor: 1\n', 'm: { toString: 1, valueOf: 2 }\n', 'm: { __proto__: { x: 1 }, b: 2 }\n', '1: a\nb: c\n', 'm: { 1: a, 2x: b }\n',
    'm: { "a b": 1, \'c\': 2 }\n', 'm: {a:b, c:1}\n', 'm: { a: , b: 1 }\n', 'm: [a, b,]\n', 'a: 1\t# one\n', 'a: b\t#c\n',
    'a: [+5, .5, 5., 1e3, 1E-3, 007, -1.5e+3, 12:30, 2026-11-14, 0x1F, 1_000]\n', 'a: [True, TRUE, FALSE, Null, NULL, ~, yes, no]\n',
    'a: 1\r\nb:\r\n  - x\r\n  - y: 2\r\n', 'a: x\u2028y\n', 'l:\n  -\n    a: 1\n    b: 2\n  - c\n', 'a: http://x.y/z#w\n',
]

# (a text, and the value it holds: yaml.co's own tests hold it to the same)
MEANT = [
    ("a: rock 'n roll # a comment\n", {'a': "rock 'n roll"}), ('a: a "word # a comment\n', {'a': 'a "word'}),
    ("a: it's 5 o'clock, 'twas # a comment\n", {'a': "it's 5 o'clock, 'twas"}),
    ('a: {"k":"x # y", z: \'v # w\'} # a comment\n', {'a': {'k': 'x # y', 'z': 'v # w'}}),
    ("a: ['x # y', it's, \"z # w\"] # a comment\n", {'a': ['x # y', "it's", 'z # w']}),
    ('- \'a # b\' # c\n- k: "d # e" # f\n-   \'g # h\'\n', ['a # b', {'k': 'd # e'}, 'g # h']),
    ('l:\n- id: a\n  t:\n  - x\n  u: 1\n- id: b\nm: 2\n', {'l': [{'id': 'a', 't': ['x'], 'u': 1}, {'id': 'b'}], 'm': 2}),
    ('\ufeffa: x\nb:\t2\n', {'a': 'x', 'b': 2}),
]

WORDS = [
    'yes', 'no', 'on', 'null', 'Null', 'NULL', '~', 'true', 'True', 'FALSE', '1', '007', '1e3', '1E3', '+5', '-5', '.5', '5.', '1.50', '0x1F', '12:30',
    '2026-11-14', '#', 'a # b', 'a#b', 'a: b', 'a:b', 'Status:', ':', '-', '- x', '--', '*a', '&a', '!a', '%', '@a', '`a`', '', ' ', ' a', 'a ',
    'a\nb', '\n', 'a\tb', 'a\t# b', 'a\rb', '"a"', 'a"b', "'a'", "it's", "say 'hi", "Reader's choice # 1", '24" monitor #2', 'both \' and "', 'a\\b', 'a\\',
    'a\\n', '\\"', 'na\u00efve \u2014 words', '\u65e5\u672c\u8a9e', '\U0001f600', 'a, b', '[a]', 'a]', '{ a: b }', 'a}', '? x', '|', '>', '<b>&amp;</b>', 'http://x.y/z',
    'constructor', 'a\u2028b', 'x\u00a0',
]

# (the places a file may hold a word: how it is written there, and where it is found again)
PLACES = r'''({
  'a value': [(w) => S.emit({ k: w }), (v) => v.k],
  'an item': [(w) => S.emit({ k: [w, { id: 'z' }] }), (v) => v.k[0]],
  'a list on one line': [(w) => S.emit({ k: [w, 'z'] }), (v) => (v.k.length === 2 ? v.k[0] : v.k)],
  'the first key of an item': [(w) => S.emit({ k: [{ id: w, z: 1 }] }), (v) => v.k[0].id],
  'a value written over': [(w) => S.rewrite('k: old # a note\nz: 1\n', { k: w, z: 1 }), (v) => v.k],
  'a map on one line written over': [(w) => S.rewrite('k: { a: old, z: 1 } # a note\n', { k: { a: w, z: 1 } }), (v) => v.k.a],
  'a list on one line written over': [(w) => S.rewrite('k: [old, z] # a note\n', { k: [w, 'z'] }), (v) => (v.k.length === 2 ? v.k[0] : v.k)],
  'an item written over': [(w) => S.rewrite('k:\n  - old # a note\n  - id: z\n', { k: [w, { id: 'z' }] }), (v) => v.k[0]],
  'a flow\'s label': [(w) => F.yaml({ flow: { label: w, z: 'x' } }, true), (v) => v.flow.label],
  'a question asked first': [(w) => F.yaml({ flow: { does: [{ id: 'a', trigger: { press: 'b' }, 'ask-first': w }] } }, true), (v) => v.flow.does[0]['ask-first']],
  'a flow\'s map on one line': [(w) => F.yaml({ flow: { takes: [{ element: 'x', default: w }] } }, true), (v) => v.flow.takes[0].default],
  'a flow\'s list on one line': [(w) => F.yaml({ flow: { on: [w, 'z'] } }, true), (v) => (v.flow.on.length === 2 ? v.flow.on[0] : v.flow.on)],
  'a page\'s label': [(w) => F.yaml({ page: { elements: [{ id: 'a', label: w }] } }, false), (v) => v.page.elements[0].label],
})'''

# (a name, the file, the change made to its value `v`, the file wanted)
KEPT = [
    ('a comment above the entry after one that changed', 'a: 1\n# about b\nb: 2\n', 'v.a = 5', 'a: 5\n# about b\nb: 2\n'),
    ('the comment on the line that changed', 'a: 1  # one\nb: 2\n', 'v.a = 5', 'a: 5  # one\nb: 2\n'),
    ('a comment at the end, the last entry changed', 'a: 1\nb: 2\n# the end\n', 'v.b = 5', 'a: 1\nb: 5\n# the end\n'),
    ('a blank line after what changed', 'a: 1\n\nb: 2\n', 'v.a = 5', 'a: 5\n\nb: 2\n'),
    ('an entry taken out, the next one\'s comment', 'a: 1\n# about b\nb: 2\n# about c\nc: 3\n', 'delete v.b', 'a: 1\n# about c\nc: 3\n'),
    ('a heading above an entry taken out', 'a: 1\n\n# ---- the rest ----\n\n# about b\nb: 2\nc: 3\n', 'delete v.b', 'a: 1\n\n# ---- the rest ----\n\nc: 3\n'),
    ('an item on one line, one word changed', "l:\n  - { id: a, n: 1.50, t: 'x' } # first\n  - {id: b, n: 2}\n", "v.l[0].t = 'y'; v.l[1].n = 3", 'l:\n  - { id: a, n: 1.50, t: y } # first\n  - {id: b, n: 3}\n'),
    ('a row with no id on one line', "rows:\n  - { day: '2026-01-02', n: 007 }\n  - { day: '2026-01-03', n: 2 }\n", "v.rows[0].day = 'x'", "rows:\n  - { day: x, n: 007 }\n  - { day: '2026-01-03', n: 2 }\n"),
    ('a number past 2^53 beside what changed', 'l:\n  - { id: a, n: 12345678901234567890, m: 1 }\n', 'v.l[0].m = 2', 'l:\n  - { id: a, n: 12345678901234567890, m: 2 }\n'),
    ('an item moved under its neighbours', 'l:\n  - id: a\n    n: 1\n  # b is special\n  - id: b\n    n: 2\n\n  - id: c\n    n: 3\n', 'v.l.push(v.l.shift())', 'l:\n  # b is special\n  - id: b\n    n: 2\n\n  - id: c\n    n: 3\n  - id: a\n    n: 1\n'),
    ('an item added at the end of a list', 'l:\n  - { id: a }\n# about m\nm: 1\n', "v.l.push({ id: 'b' })", 'l:\n  - { id: a }\n  - id: b\n# about m\nm: 1\n'),
    ('an item\'s id changed', "l:\n  - id: a\n    # the words\n    label: 'A thing'\n    kind: \"x\"\n  - id: b\n", "v.l[0].id = 'q'", "l:\n  - id: q\n    # the words\n    label: 'A thing'\n    kind: \"x\"\n  - id: b\n"),
    ('a key named otherwise where it stands', "a:\n  x: 1\n  # about y\n  y: '2' # two\n  z: 3\n", "v.a = { x: 1, w: '2', z: 3 }", "a:\n  x: 1\n  # about y\n  w: '2' # two\n  z: 3\n"),
    ('a column named otherwise in a row on one line', "rows:\n  - { id: 1, day: '2026-01-02', n: 1.50 } # first\n", "v.rows[0] = { id: 1, on: '2026-01-02', n: 1.5 }", "rows:\n  - { id: 1, on: '2026-01-02', n: 1.50 } # first\n"),
    ('a new key, and another taken out', 'a:\n  x: 1 # one\n  y: 2\n', 'v.a = { w: 5, y: 2 }', 'a:\n  w: 5\n  y: 2\n'),
    ('two items alike, the second changed', 's:\n  - see: a # one\n  - wait: 3\n  - see: a # two\n', "v.s[0].see = 'b'", 's:\n  - see: b # one\n  - wait: 3\n  - see: a # two\n'),
    ('an item\'s first key taken out', 'l:\n  - id: a\n    n: 1 # one\n', 'delete v.l[0].id', 'l:\n  - n: 1 # one\n'),
    ('a list in lines, one word more', 'l:\n  - a # first\n  - b\nz: 1\n', "v.l.push('c')", 'l:\n  - a # first\n  - b\n  - c\nz: 1\n'),
    ('a map and a list emptied', 'a: { x: 1 }\nm:\n  y: 1\nl:\n  - 1\nb: 2\n', 'v.a = {}; v.m = {}; v.l = []', 'a: {}\nm: {}\nl: []\nb: 2\n'),
    ('Windows line ends', 'a: 1\r\nl:\r\n  - id: a\r\n    n: 1\r\n# end\r\nb: 2\r\n', 'v.l[0].n = 5; v.c = 3', 'a: 1\r\nl:\r\n  - id: a\r\n    n: 5\r\n# end\r\nb: 2\r\nc: 3\r\n'),
    ('no line end at the end', 'a: 1\nb: 2', 'v.a = 3', 'a: 3\nb: 2'),
    ('a byte-order mark', '\ufeffa: 1 # one\nb: 2\n', 'v.a = 3', '\ufeffa: 3 # one\nb: 2\n'),
    ('a list at its key\'s own column', 'l:\n- id: a # one\n  n: 1\n# about b\n- id: b\nz: 1\n', "v.l[0].id = 'q'; v.l.push({ id: 'c' })", 'l:\n- id: q # one\n  n: 1\n# about b\n- id: b\n- id: c\nz: 1\n'),
    ('the comment after a word with a quote inside', "a: rock 'n roll # one\nb: jazz # two\n", "v.a = 'jazz'; v.b = \"rock 'n roll\"", 'a: jazz # one\nb: "rock \'n roll" # two\n'),
    ('a file of comments alone', '# what this is for\n\n# and more\n', 'v.x = 1', '# what this is for\n\n# and more\nx: 1\n'),
]

RUN = r'''(async (given) => {
  const S = window.LorySpec, F = window.LoryFlow, cl = (v) => JSON.parse(JSON.stringify(v)), j = JSON.stringify, bad = [];
  const read = (t) => { try { return { v: S.parse(t) }; } catch (e) { return { refused: e.message }; } };
  const texts = given.read.map((t) => ({ t, mine: read(t) }));
  for (const [t, want] of given.meant) { const got = read(t); if (j(got.v) !== j(want)) bad.push(j(t) + ' is read by the page as ' + (got.refused || j(got.v))); }
  const places = PLACES, words = [];
  for (const [place, [make, find]] of Object.entries(places)) for (const w of given.words) {
    let t = '', got;
    try { t = make(w); got = find(S.parse(t)); } catch (e) { got = 'refused: ' + e.message; }
    if (got !== w) bad.push(j(w) + ' as ' + place + ' is read by the page as ' + j(got) + ', written ' + j(t));
    words.push({ w, place, t });
  }
  for (const [name, text, change, want] of given.kept) {
    let got;
    try { const v = S.parse(text) || {}; new Function('v', change)(v); got = S.rewrite(text, v); } catch (e) { got = 'threw ' + e.message; }
    if (got !== want) bad.push(name + ': written\n' + got.replace(/^/gm, '    | ') + '\n  wanted\n' + want.replace(/^/gm, '    | '));
  }
  let torn = 'nothing';
  try { torn = S.rewrite('a: 1\n b: 2\n', { c: 3 }); } catch (e) { torn = ''; }
  if (torn) bad.push('a file that cannot be read is written over: ' + torn);
  let changes = 0;
  const files = given.files.map(([name, text]) => {
    const mine = read(text);
    if (mine.refused || mine.v === null) return { name, mine };
    if (S.rewrite(text, mine.v) !== text) bad.push(name + ': given back unchanged, it is not the same bytes');
    const at = [];
    (function find(x, p) { if (x !== null && typeof x === 'object') for (const k of Object.keys(x)) find(x[k], p.concat(k)); else at.push(p); })(mine.v, []);
    for (let n = 0; n < at.length; n += Math.max(1, Math.ceil(at.length / 40))) {
      const c = cl(mine.v), p = at[n]; let o = c;
      for (const k of p.slice(0, -1)) o = o[k];
      o[p[p.length - 1]] = 'a new: word';
      changes++;
      const made = S.rewrite(text, c), a = text.split('\n'), b = made.split('\n'), off = a.filter((l, i) => l !== b[i]).length;
      if (j(read(made).v) !== j(c)) bad.push(name + ': ' + p.join('.') + ' changed is read back otherwise');
      else if (a.length !== b.length || off !== 1) bad.push(name + ': ' + p.join('.') + ' changed changes ' + (a.length === b.length ? off + ' lines' : 'the number of lines'));
    }
    return { name, mine };
  });
  return JSON.stringify({ bad, texts, words, files, changes });
})'''

READER = '''use yaml

fn main[]
    given = args[]
    for t in split[read[given[0]], '\\n=====#####=====\\n']
        r = yaml.to_json[t]
        if r.ok
            log[r]
        else
            log['!`r.reason`']

main[]
'''


def package_reads(texts, scratch, tools, crow):
    """Each text as the design package reads it: (value, '') or (None, why it is refused)."""
    into = tempfile.mkdtemp(prefix='designer-files-', dir=scratch)
    os.symlink(os.path.join(os.path.abspath(tools), 'yaml.co'), os.path.join(into, 'yaml.co'))
    with open(os.path.join(into, 'read_all.co'), 'w', encoding='utf-8') as f:
        f.write(READER)
    with open(os.path.join(into, 'texts'), 'w', encoding='utf-8', newline='') as f:
        f.write('\n=====#####=====\n'.join(texts))
    r = subprocess.run([crow, 'run', '-i', 'read_all.co', 'texts'], cwd=into, capture_output=True, text=True, timeout=900)
    said = r.stdout.rstrip('\n').split('\n')
    if r.returncode or len(said) != len(texts):
        raise SystemExit('FAIL: the design package\'s reader answered %d of %d texts: %s' % (len(said), len(texts), (r.stderr or r.stdout)[:800]))
    return [(None, s[1:]) if s.startswith('!') else (json.loads(s), '') for s in said]


def designs(folders):
    for folder in folders:
        for root, dirs, files in os.walk(folder):
            dirs[:] = sorted(d for d in dirs if not d.startswith('.'))
            for f in sorted(files):
                if f.endswith('.yaml'):
                    with open(os.path.join(root, f), encoding='utf-8', newline='') as h:
                        yield os.path.relpath(os.path.join(root, f), os.path.dirname(folder)), h.read()


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('designs', nargs='*', help='the design folders whose files are read and written back')
    p.add_argument('--scratch', required=True, help='the folder the small reading program is made in (a new folder in it)')
    p.add_argument('--tools', default=os.path.join(LORY, 'packages', 'design'), help='the design package (lory/packages/design)')
    p.add_argument('--crow', default=os.environ.get('CROW', '') or 'crow', help='the crow the reading program is run by')
    a = p.parse_args()
    began = time.time()
    folders = a.designs or [d for d in DESIGNS if os.path.isdir(d)]
    files = list(designs(folders))
    chrome = studio.Chrome()
    try:
        tab = chrome.tab()
        tab.ask('Runtime.enable')
        tab.evaluate('window.st = { model: { apps: [] }, dirty: new Set() }; window.draw = () => {}; 1')
        for name in ('spec.js', 'flow.js'):
            tab.evaluate('(0, eval)(%s); 1' % json.dumps(studio.read(os.path.join(STUDIO, 'web', name)).replace("'use strict';", '')))
            if name == 'spec.js':
                tab.evaluate('window.S = window.LorySpec; 1')
        given = {'read': READ, 'meant': MEANT, 'words': WORDS, 'kept': KEPT, 'files': files}
        got = json.loads(tab.evaluate('(%s)(%s)' % (RUN.replace('PLACES', PLACES), json.dumps(given)), timeout=120))
    finally:
        chrome.close()
    bad = got['bad']
    theirs = package_reads([t['t'] for t in got['texts']] + [w['t'] for w in got['words']] + [t for _, t in files], os.path.abspath(a.scratch), a.tools, a.crow)
    for t, (value, why) in zip(got['texts'], theirs):
        mine = t['mine']
        if why or 'refused' in mine or not alike(mine['v'], value):
            bad.append('%r is read by the page as %s, by the design package as %s' % (t['t'], mine.get('refused') or json.dumps(mine['v']), why or json.dumps(value)))
    theirs = theirs[len(got['texts']):]
    find = dict((w['place'], None) for w in got['words'])
    for w, (value, why) in zip(got['words'], theirs):
        held = why or value
        if not why:
            held = found(value, w['place'])
        if held != w['w']:
            bad.append('%r as %s is read by the design package as %r, written %r' % (w['w'], w['place'], held, w['t']))
    theirs = theirs[len(got['words']):]
    for f, (value, why) in zip(got['files'], theirs):
        mine = f['mine']
        if bool(why) != ('refused' in mine) or (not why and not alike(mine['v'], value)):
            bad.append('%s is read by the page as %s, by the design package as %s' % (f['name'], mine.get('refused') or 'a value', why or 'another'))
    for b in bad:
        print('FAIL: ' + b)
    print('%s: %d texts read alike, %d as meant, %d words in %d places, %d files kept as wanted, %d files of %d designs (%d values changed), in %.0f s' % (
        '%d wrong' % len(bad) if bad else 'PASS', len(READ), len(MEANT), len(WORDS), len(find), len(KEPT), len(files), len(folders), got['changes'], time.time() - began))
    return 1 if bad else 0


def alike(x, y):
    """Whether two values are the same (1 and 1.0 are, 1 and true are not)."""
    if isinstance(x, dict) and isinstance(y, dict):
        return sorted(x) == sorted(y) and all(alike(x[k], y[k]) for k in x)
    if isinstance(x, list) and isinstance(y, list):
        return len(x) == len(y) and all(alike(a, b) for a, b in zip(x, y))
    return isinstance(x, bool) == isinstance(y, bool) and x == y


def found(value, place):
    """The word a place holds, in the value the design package read."""
    try:
        if 'flow' in value:
            f = value['flow']
            if 'takes' in f:
                return f['takes'][0]['default']
            if 'on' in f:
                return f['on'][0] if len(f['on']) == 2 else f['on']
            return f['does'][0]['ask-first'] if 'does' in f else f['label']
        if 'page' in value:
            return value['page']['elements'][0]['label']
        k = value['k']
        if isinstance(k, dict):
            return k['a']
        if isinstance(k, list):
            if len(k) != (1 if place == 'the first key of an item' else 2):
                return k
            return k[0]['id'] if place == 'the first key of an item' else k[0]
        return k
    except (KeyError, IndexError, TypeError):
        return value


if __name__ == '__main__':
    sys.exit(main())
