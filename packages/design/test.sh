#!/bin/sh
# The design package's own checks, from this folder:
#   1. the YAML reader's tests;
#   2. the library's own tests (the checker's refusals, a page with no flow
#      and one written by hand, a button's look, main.co, the manifest,
#      flows that act, outputs taken, custom code), design.rows', the one
#      checked path of a write (and forty rows written at once through a
#      program that serves), and design.shared's, an output kept;
#      design.sources' (sources and imports read, checked and written as
#      programs) and design.imports' (what those programs run on);
#   3. Build over tests/trial/design writes exactly tests/trial/expected/sim_trial.co
#      and the manifest a page per dashboard;
#   4. seed.co puts a table's sample rows back (its folder emptied first)
#      and refuses a table whose rows are the app's own; runs.co answers
#      the last runs of an app's schedules, or why it could not, as JSON;
#   5. a definition that does not hold together is refused, nothing written,
#      and so is a Build over a myna.json that is not JSON; one that cannot
#      write a file or make a link ends there and says which;
#   6. new.co makes an app that stands alone and one hosted by Myna, each
#      built, and refuses a folder that holds a design and a device type it
#      does not know.
# Each test runs in a copy: a crow test writes .crow/ beside what it tests.
# The copy takes none of this folder's crow_modules: its links are made
# here, each with `ln -sfn`, which replaces a link already there. (A
# crow_modules/magpie made here by hand had been copied, `ln -s` followed
# it and wrote the copy's link inside Myna's own Magpie, and every crow
# then refused Myna: its Magpie no longer matched crow.lock. 2026-12-19)
# CROW names the crow to use (the one on PATH unless given); KIT the
# component kit (../kit, Lory's packages/kit, unless given); MAGPIE the
# Magpie package rows.co writes with (the kit sample's, unless given);
# MYNA the Myna package new.co links (the kit sample's, unless given).
cd "$(dirname "$0")" || exit 1
CROW="${CROW:-crow}"
KIT="${KIT:-$(cd ../kit && pwd)}"
MAGPIE="${MAGPIE:-$(cd ../kit/sample/crow_modules/magpie && pwd -P)}"
MYNA="${MYNA:-$(cd ../kit/sample/crow_modules/myna && pwd -P)}"
status=0
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/copy/design"
rsync -a --exclude tests --exclude .crow --exclude crow_modules ./ "$work/copy/design/"
ln -s "$KIT" "$work/copy/kit"
mkdir -p "$work/copy/design/crow_modules"
ln -sfn "$MAGPIE" "$work/copy/design/crow_modules/magpie"

echo "== the YAML reader"
(cd "$work/copy/design" && "$CROW" test yaml.co) || status=1

echo "== the library"
(cd "$work/copy/design" && "$CROW" test design.co) || status=1

echo "== the one checked path of a write"
(cd "$work/copy/design" && "$CROW" test rows.co) || status=1

echo "== forty readers who each write a row at once"
# (each asks for a row numbered `next`: every one is written, none over
# another. A test block runs in order, so a program serves the write)
mkdir -p "$work/race/crow_modules"
ln -sfn "$work/copy/design" "$work/race/crow_modules/design"
ln -sfn "$MAGPIE" "$work/race/crow_modules/magpie"
printf "name = 'race'\n" > "$work/race/crowfile"
cat > "$work/race/main.co" <<'RACE'
use web
use design.rows as table_rows

fn none[]
    return slice[[''], 0, 0]

fn add_one[req]
    things = table_rows.declared['things', ['id', 'name'], ['whole', 'text'], ['id'], none[]]
    n = table_rows.written['data/things', things, 'write', ['name'], ['one'], '', ['id']]
    if not n.ok
        return text['refused: `n.reason`']
    return text['ok']

fn how_many[req]
    f = table_rows.live[table_rows.latest_of['data/things']]
    return text['`len[f]`']

route['/add', 'POST', add_one]
route['/rows', how_many]
serve[PORT]
RACE
python3 -I - "$CROW" "$work/race" <<'AT_ONCE' || status=1
import concurrent.futures, os, signal, socket, subprocess, sys, time, urllib.request
crow, home = sys.argv[1:3]
with socket.socket() as s:
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
with open(home + '/main.co', encoding='utf-8') as f:
    words = f.read().replace('serve[PORT]', 'serve[%d]' % port)
with open(home + '/main.co', 'w', encoding='utf-8') as f:
    f.write(words)

def asked(path, body=None):
    with urllib.request.urlopen('http://127.0.0.1:%d%s' % (port, path), body, 120) as r:
        return r.read().decode()

with open(home + '/said.txt', 'w') as said:
    run = subprocess.Popen([crow, 'run', '-i', 'main.co'], cwd=home, stdout=said, stderr=said, start_new_session=True)
    try:
        began = time.time()
        while True:
            try:
                asked('/rows')
                break
            except OSError:
                if run.poll() is not None or time.time() - began > 300:
                    sys.exit('   NOT served: ' + open(home + '/said.txt').read())
                time.sleep(0.2)
        with concurrent.futures.ThreadPoolExecutor(20) as many:
            told = list(many.map(lambda i: asked('/add', b''), range(40)))
        rows = asked('/rows')
    finally:
        if run.poll() is None:
            os.killpg(run.pid, signal.SIGTERM)
if told.count('ok') == 40 and rows == '40':
    print('   each written, forty rows')
else:
    sys.exit('   NOT every one written: %d told so, %s rows, %s' % (told.count('ok'), rows, sorted(set(told))[:3]))
AT_ONCE

echo "== an output kept for a flow of another page"
(cd "$work/copy/design" && "$CROW" test shared.co) || status=1

echo "== sources and imports: the definition read and checked, the programs Build writes"
(cd "$work/copy/design" && "$CROW" test sources.co) || status=1

echo "== what an import's program needs as it runs"
(cd "$work/copy/design" && "$CROW" test imports.co) || status=1

echo "== Build writes the page it is held to"
mkdir -p "$work/app/custom"
cp tests/trial/custom/*.co "$work/app/custom/"
"$CROW" run -i generate.co tests/trial/design "$work/app" "$KIT" > /dev/null || status=1
if diff -u tests/trial/expected/sim_trial.co "$work/app/generated/sim_trial.co" > "$work/diff.txt"; then
  echo "   the same as tests/trial/expected/sim_trial.co"
else
  echo "   NOT the page tests/trial/expected/sim_trial.co holds:"; head -40 "$work/diff.txt"; status=1
fi
if grep -q '^      "page": "/sim-trial",$' "$work/app/myna.json" && grep -q '^      "tiles": \[\]$' "$work/app/myna.json"; then
  echo "   and its manifest lists the page as a dashboard"
else
  echo "   NOT the manifest of one page:"; cat "$work/app/myna.json"; status=1
fi

echo "== what a reader saved into the manifest, kept by a rebuild"
# (Myna saves a dashboard's refresh and tiles, a dashboard of the
# reader's own, a schedule and a dashboard's parameters into myna.json
# while the app runs: a rebuild of the same design keeps them byte for
# byte, and a page taken out of app.yaml takes its own with it)
if cmp -s "$work/app/myna.json" "$work/app/generated/myna_designed.json"; then
  echo "   the manifest as app.yaml alone says it kept beside the pages (generated/myna_designed.json)"
else
  echo "   NOT the manifest as app.yaml says it in generated/myna_designed.json"; status=1
fi
python3 -I - "$work/app/myna.json" <<'SAVED'
import sys
p = sys.argv[1]
s = open(p, encoding='utf-8').read()
s = s.replace('"every": 0,', '"every": 300,', 1)
s = s.replace('      "tiles": []\n    }\n  ],', '      "tiles": [\n        {"title": "Days", "draw": "number", "query": {"verb": "summary", "table": "sim_sessions", "by": "day", "of": "pnl", "how": "sum"}}\n      ]\n    },\n    {\n      "name": "Mine",\n      "program": "",\n      "about": "",\n      "every": 60,\n      "params": [],\n      "tiles": []\n    }\n  ],', 1)
s = s.replace('  "jobs": [],', '  "jobs": [\n    {"notebook": "nightly", "every": 3600, "since": "2026-11-20T00:00:00Z"}\n  ],', 1)
s = s.replace('  "settings": {}', '  "settings": {\n    "params · Simulation (generated)": "day=2026-11-19"\n  }', 1)
open(p, 'w', encoding='utf-8').write(s)
SAVED
cp "$work/app/myna.json" "$work/saved.json"
"$CROW" run -i generate.co tests/trial/design "$work/app" "$KIT" > /dev/null || status=1
if cmp -s "$work/saved.json" "$work/app/myna.json" && grep -q '"every": 300,' "$work/saved.json" && grep -q '"name": "Mine",' "$work/saved.json" && grep -q '"notebook": "nightly"' "$work/saved.json"; then
  echo "   a refresh, a tile, a dashboard, a schedule and parameters saved: kept byte for byte by a rebuild"
else
  echo "   NOT kept by a rebuild:"; diff -u "$work/saved.json" "$work/app/myna.json" | head -30; status=1
fi
cp -R tests/trial/design "$work/moved"
# (one of its two flows is left behind)
rm -f "$work/moved/flows/start-a-session.yaml" "$work/moved/pages/sim-trial.yaml"
printf 'page:\n  id: other\n  groups: []\n  elements: []\n' > "$work/moved/pages/other.yaml"
python3 -I - "$work/moved/app.yaml" <<'MOVED'
import sys
p = sys.argv[1]
s = open(p, encoding='utf-8').read()
s = s.replace('    - id: sim-trial\n      label: Simulation (generated)\n      route: /sim-trial\n', '    - id: other\n      label: Other\n      route: /other\n      by-hand: true\n')
open(p, 'w', encoding='utf-8').write(s)
MOVED
mkdir -p "$work/app/hand"
printf 'use ui\n\nview render\n    p[\x27Other\x27]\n' > "$work/app/hand/other.co"
"$CROW" run -i generate.co "$work/moved" "$work/app" "$KIT" > "$work/moved.txt" 2>&1
if grep -q '^kept: the dashboard Simulation (generated) is no longer in app.yaml: taken out of myna.json with its tiles, its refresh and its saved parameters$' "$work/moved.txt" \
  && ! grep -q 'Simulation (generated)' "$work/app/myna.json" && ! grep -q '"Days"' "$work/app/myna.json" \
  && grep -q '"name": "Mine",' "$work/app/myna.json" && grep -q '"notebook": "nightly"' "$work/app/myna.json" && grep -q '"page": "/other",' "$work/app/myna.json"; then
  echo "   a page taken out of app.yaml took its dashboard, tiles, refresh and parameters, and nothing else, said"
else
  echo "   NOT the page's saved things alone taken out:"; cat "$work/moved.txt" "$work/app/myna.json" | tail -40; status=1
fi
if grep -q '^left out: the flow past-sessions is on the page sim-trial, which the app does not list$' "$work/moved.txt"; then
  echo "   and the flow it left behind is said to be left out"
else
  echo "   NOT said to be left out: the flow of a page taken out"; cat "$work/moved.txt"; status=1
fi

echo "== the samples put back (seed.co)"
mkdir -p "$work/seeded/crow_modules"
cp -R ../kit/sample/design "$work/seeded/design"
ln -sfn "$MAGPIE" "$work/seeded/crow_modules/magpie"
printf "name = 'seeded'\n" > "$work/seeded/crowfile"
mkdir -p "$work/seeded/data/things"
echo stray > "$work/seeded/data/things/stray"
cat > "$work/seeded/rows.co" <<'ROWS'
use magpie
f = magpie.latest['data/things']
log['`len[f]` rows: `f.name[0]` `f.name[3]`']
ROWS
if CROW="$CROW" "$CROW" run -i seed.co "$work/seeded/design" "$work/seeded" > "$work/seed.txt" 2>&1; then
  sed 's/^/   /' "$work/seed.txt"
else
  echo "   NOT seeded:"; cat "$work/seed.txt"; status=1
fi
if [ -e "$work/seeded/data/things/stray" ] || [ -e "$work/seeded/.seed" ]; then
  echo "   the table's folder was not emptied, or .seed/ was left"; status=1
fi
(cd "$work/seeded" && "$CROW" run -i rows.co) > "$work/rows.txt" 2>&1
if grep -q '^4 rows: Lantern Rope$' "$work/rows.txt"; then
  echo "   and the table reads its four sample rows"
else
  echo "   NOT the four sample rows:"; cat "$work/rows.txt"; status=1
fi
# (two tables put back at once, the second begun and done before the first's
# program is opened: each run has a program of its own)
printf '#!/bin/sh\nn=0\nwhile [ ! -e "%s/go" ] && [ $n -lt 900 ]; do sleep 0.2; n=$((n + 1)); done\nexec "%s" "$@"\n' "$work" "$CROW" > "$work/late"
chmod +x "$work/late"
rm -rf "$work/seeded/data"
CROW="$work/late" "$CROW" run -i seed.co "$work/seeded/design" "$work/seeded" things > "$work/one.txt" 2>&1 &
first=$!
while kill -0 "$first" 2>/dev/null && [ -z "$(ls "$work/seeded/.seed" 2>/dev/null)" ]; do sleep 0.2; done
CROW="$CROW" "$CROW" run -i seed.co "$work/seeded/design" "$work/seeded" prices > "$work/two.txt" 2>&1
touch "$work/go"
wait "$first"
if grep -q "of things to" "$work/one.txt" && grep -q "of prices to" "$work/two.txt" && [ -d "$work/seeded/data/things" ] && [ -d "$work/seeded/data/prices" ] && [ ! -e "$work/seeded/.seed" ]; then
  echo "   and two put back at once are both"
else
  echo "   NOT both put back:"; cat "$work/one.txt" "$work/two.txt"; ls -A "$work/seeded"; status=1
fi
sed -i '' 's#filled-by: samples/things.yaml#filled-by: jobs/fill.co#' "$work/seeded/design/data.yaml"
CROW="$CROW" "$CROW" run -i seed.co "$work/seeded/design" "$work/seeded" things > "$work/own.txt" 2>&1
said=$?
if [ "$said" = 3 ] && grep -q "refused: things is not filled by samples" "$work/own.txt"; then
  echo "   a table of the app's own rows is refused by name (3), nothing written"
else
  echo "   NOT refused as the app's own ($said):"; cat "$work/own.txt"; status=1
fi

echo "== the last runs of an app's schedules (runs.co), one JSON answer"
mkdir -p "$work/ran/design" "$work/ran/the day's/_schedule_runs"
printf "application:\n  id: ran\n  data: the day's\n" > "$work/ran/design/app.yaml"
printf "name = 'ran'\n" > "$work/ran/crowfile"
# (the app's Magpie is not linked yet, so its runs cannot be read)
CROW="$CROW" "$CROW" run -i runs.co "$work/ran/design" "$work/ran" > "$work/ran.txt" 2>&1
said=$?
if [ "$said" = 1 ] && python3 -I -c 'import json, sys; sys.exit(not json.load(open(sys.argv[1]))["fault"].startswith("the runs could not be read: "))' "$work/ran.txt" 2> /dev/null; then
  echo "   runs that cannot be read are said, and why"
else
  echo "   NOT said ($said):"; cat "$work/ran.txt"; status=1
fi
mkdir -p "$work/ran/crow_modules"
ln -sfn "$MAGPIE" "$work/ran/crow_modules/magpie"
cat > "$work/ran/keep.co" <<'KEEP'
use frame, magpie
rows = frame.new[flow = ['sum-up', 'sum-up'], at = ['2026-11-05T16:05', '2026-11-06T16:05'], took_ms = [12, 9], said = ['3 rows of totals written', ''], fault = ['', 'the "day" is not there']]
w = magpie.batch['the day\'s/_schedule_runs', rows]
KEEP
(cd "$work/ran" && "$CROW" run -i keep.co) > "$work/keep.txt" 2>&1
if CROW="$CROW" "$CROW" run -i runs.co "$work/ran/design" "$work/ran" 1 > "$work/ran.txt" 2>&1 \
  && python3 -I -c 'import json, sys; sys.exit(json.load(open(sys.argv[1])) != {"columns": {"flow": ["sum-up"], "at": ["2026-11-06T16:05"], "took_ms": [9], "said": [""], "fault": ["the \"day\" is not there"]}})' "$work/ran.txt" 2> /dev/null \
  && [ ! -e "$work/ran/.runs" ]; then
  echo "   and those that can, the newest first"
else
  echo "   NOT the newest run:"; cat "$work/keep.txt" "$work/ran.txt"; status=1
fi

echo "== a definition that does not hold together is refused"
cp -R tests/trial/design "$work/broken"
sed -i '' 's/realized_pnl]/realised_pnl]/' "$work/broken/flows/past-sessions.yaml"
mkdir -p "$work/broken_app"
if "$CROW" run -i generate.co "$work/broken" "$work/broken_app" "$KIT" > "$work/refused.txt" 2>&1; then
  echo "   NOT refused"; status=1
elif [ -e "$work/broken_app/generated" ] || [ -e "$work/broken_app/myna.json" ]; then
  echo "   refused, yet something was written"; status=1
else
  grep -c '^fault:' "$work/refused.txt" | sed 's/^/   refused, faults said: /'
fi
# (the names Crow keeps lie beside Build. Run from another folder it does not
# find them, and an output called `tabs` would be written as Crow's own name,
# which the interpreter lets by and a compiled app is refused for)
here="$PWD"
mkdir -p "$work/elsewhere"
if (cd "$work" && "$CROW" run -i "$here/generate.co" "$here/tests/trial/design" "$work/elsewhere" "$KIT") > "$work/elsewhere.txt" 2>&1 \
  || ! grep -q 'reserved.txt' "$work/elsewhere.txt" || [ -n "$(ls "$work/elsewhere")" ]; then
  echo "   NOT refused from another folder, where the names Crow keeps are not found:"; cat "$work/elsewhere.txt"; status=1
else
  echo "   and a Build run from another folder, where the names Crow keeps are not found"
fi

echo "== a Build that cannot keep the manifest, or write a file, says so"
mkdir -p "$work/shut/custom"
cp tests/trial/custom/*.co "$work/shut/custom/"
printf '{\n  "name": "sim",\n<<<<<<< ours\n' > "$work/shut/myna.json"
cp "$work/shut/myna.json" "$work/half.json"
if "$CROW" run -i generate.co tests/trial/design "$work/shut" "$KIT" > "$work/shut.txt" 2>&1 || ! grep -q '^fault: .*myna.json is not JSON' "$work/shut.txt" \
  || ! cmp -s "$work/half.json" "$work/shut/myna.json" || [ -e "$work/shut/generated" ]; then
  echo "   NOT refused over a myna.json with a merge left in it:"; cat "$work/shut.txt"; status=1
else
  echo "   refused over a myna.json with a merge left in it, which is left as it is"
fi
rm -f "$work/shut/myna.json"
echo "serve[3999]  --- the app's own" > "$work/shut/main.co"
if "$CROW" run -i generate.co tests/trial/design "$work/shut" "$KIT" > "$work/shut.txt" 2>&1 || ! grep -q "^fault: main.co is the app's own" "$work/shut.txt" \
  || [ "$(cat "$work/shut/main.co")" != "serve[3999]  --- the app's own" ] || [ -e "$work/shut/generated" ]; then
  echo "   NOT refused over a main.co written by hand:"; cat "$work/shut.txt" "$work/shut/main.co"; status=1
else
  echo "   and over a main.co written by hand"
fi
rm -f "$work/shut/main.co"
mkdir -p "$work/shut/generated" "$work/shut/crow_modules"
chmod a-w "$work/shut/generated"
if "$CROW" run -i generate.co tests/trial/design "$work/shut" "$KIT" > "$work/shut.txt" 2>&1 || ! grep -q '^fault: .*generated/sim_trial.co' "$work/shut.txt" || grep -q '^wrote' "$work/shut.txt"; then
  echo "   NOT ended at a page it could not write:"; cat "$work/shut.txt"; status=1
else
  echo "   ended at a page it could not write, the page named"
fi
chmod u+w "$work/shut/generated"
chmod a-w "$work/shut/crow_modules"
if "$CROW" run -i generate.co tests/trial/design "$work/shut" "$KIT" > "$work/shut.txt" 2>&1 || ! grep -q '^fault: .*crow_modules/design could not be linked' "$work/shut.txt"; then
  echo "   NOT ended at a link it could not make:"; cat "$work/shut.txt"; status=1
else
  echo "   and at a link it could not make"
fi
chmod u+w "$work/shut/crow_modules"

echo "== a new app, standing alone and hosted by Myna (new.co), each built"
"$CROW" run -i new.co "$work/alone" --id shop --name Shop --port 3968 --host none --devices web,phone,vr --myna "$MYNA" --magpie "$MAGPIE" --kit "$KIT" > "$work/new.txt" 2>&1 || { echo "   NOT made:"; cat "$work/new.txt"; status=1; }
# (a link left pointing nowhere, as a copy of an app may carry one, is made again)
mkdir -p "$work/alone/web"
ln -s ../elsewhere/css "$work/alone/web/kit-css"
"$CROW" run -i generate.co "$work/alone/design" "$work/alone" > "$work/built.txt" 2>&1 || { echo "   NOT built:"; cat "$work/built.txt"; status=1; }
[ -f "$work/alone/web/kit-css/kit.css" ] || { echo "   NOT linked again: web/kit-css, which pointed nowhere"; status=1; }
if grep -q '^  type: app$' "$work/alone/design/app.yaml" && grep -q '^  devices: \[web, phone, vr\]$' "$work/alone/design/app.yaml" \
  && [ -f "$work/alone/generated/app_frame.co" ] && [ -f "$work/alone/generated/app_data.co" ] && [ ! -e "$work/alone/myna.json" ] \
  && ! grep -q 'myna' "$work/alone/main.co" && grep -q "files = 'web'" "$work/alone/main.co" \
  && grep -q '^use generated.app_frame as workbench$' "$work/alone/generated/home.co" && ! grep -q "'ar'" "$work/alone/generated/home.co"; then
  echo "   standing alone: its own frame and data folder, nothing of Myna's served, held on web, phone and vr"
else
  echo "   NOT the app that stands alone:"; cat "$work/alone/design/app.yaml" "$work/alone/main.co"; status=1
fi
mkdir -p "$work/ws/scratch"
"$CROW" run -i new.co "$work/hosted" --id hosted --name Hosted --port 3968 --host myna --workspace "$work/ws" --myna "$MYNA" --magpie "$MAGPIE" --kit "$KIT" > "$work/new2.txt" 2>&1 || { echo "   NOT made:"; cat "$work/new2.txt"; status=1; }
"$CROW" run -i generate.co "$work/hosted/design" "$work/hosted" > "$work/built2.txt" 2>&1 || { echo "   NOT built:"; cat "$work/built2.txt"; status=1; }
if grep -q '^use myna.host$' "$work/hosted/main.co" && [ -f "$work/hosted/myna.json" ] && [ "$(cat "$work/hosted/myna_data/.workspace")" = "$work/ws" ]; then
  echo "   hosted by Myna: in Myna's frame, its manifest written, the workspace it joins noted"
else
  echo "   NOT the hosted app:"; cat "$work/hosted/main.co"; status=1
fi
if "$CROW" run -i new.co "$work/alone" --id shop --port 3968 --host none --myna "$MYNA" --magpie "$MAGPIE" --kit "$KIT" > "$work/again.txt" 2>&1 || ! grep -q 'holds a design/ already' "$work/again.txt"; then
  echo "   NOT refused a folder that holds a design:"; cat "$work/again.txt"; status=1
elif "$CROW" run -i new.co "$work/odd" --id odd --port 3968 --host none --devices web,tv --myna "$MYNA" --magpie "$MAGPIE" --kit "$KIT" > "$work/odd.txt" 2>&1 || ! grep -q 'the device type tv is not one of' "$work/odd.txt" || [ -e "$work/odd" ]; then
  echo "   NOT refused a device type it does not know:"; cat "$work/odd.txt"; status=1
else
  echo "   refused a folder that holds a design, and a device type it does not know, nothing written"
fi
# a folder with a project of its own in it: refused, and what it holds left as it is
mkdir -p "$work/mine"
echo "name = 'mine'" > "$work/mine/crowfile"
if "$CROW" run -i new.co "$work/mine" --id mine --port 3968 --host none --myna "$MYNA" --magpie "$MAGPIE" --kit "$KIT" > "$work/mine.txt" 2>&1 || ! grep -q 'holds a crowfile already' "$work/mine.txt" \
  || [ "$(cat "$work/mine/crowfile")" != "name = 'mine'" ] || [ "$(ls -A "$work/mine")" != crowfile ]; then
  echo "   NOT refused a folder that holds a crowfile:"; cat "$work/mine.txt" "$work/mine/crowfile"; status=1
else
  echo "   refused a folder with a project of its own, which is left as it is"
fi
# packages in a folder whose name holds a quote (each the least new.co takes for one)
mkdir -p "$work/the day's/myna" "$work/the day's/magpie" "$work/the day's/kit/manifests"
touch "$work/the day's/myna/host.co" "$work/the day's/magpie/crowfile"
"$CROW" run -i new.co "$work/the day's/app" --id app --port 3968 --host none --myna "$work/the day's/myna" --magpie "$work/the day's/magpie" --kit "$work/the day's/kit" > "$work/day.txt" 2>&1 || { echo "   NOT made in a folder whose name holds a quote:"; cat "$work/day.txt"; status=1; }
"$CROW" run -i new.co "$work/beside" --id beside --port 3968 --host none --myna "$work/the day's/myna" --magpie "$work/the day's/magpie" --kit "$work/the day's/kit" > "$work/day2.txt" 2>&1 || { echo "   NOT made beside a folder whose name holds a quote:"; cat "$work/day2.txt"; status=1; }
if grep -q "^deps = map\[magpie = '../the day\\\\'s/magpie', myna = '../the day\\\\'s/myna', kit = '../the day\\\\'s/kit'\]\$" "$work/beside/crowfile" && [ -d "$work/beside/crow_modules/kit/manifests" ] && [ -d "$work/the day's/app/crow_modules/kit/manifests" ]; then
  echo "   the packages found in a folder whose name holds a quote"
else
  echo "   NOT the packages' folders:"; cat "$work/beside/crowfile"; ls -l "$work/beside/crow_modules"; status=1
fi
# what git keeps of an app: the queries its imports read and the notebooks its flows run, and not Myna's saved queries
if grep -q '^queries/\*\.json$' "$work/alone/.gitignore" && ! grep -q '^queries/$\|^queries/\*$\|^notebooks' "$work/alone/.gitignore" && grep -q '^data/$' "$work/alone/.gitignore"; then
  echo "   its imports' queries and its flows' notebooks are kept, what running it makes is not"
else
  echo "   NOT what the app keeps:"; cat "$work/alone/.gitignore"; status=1
fi
exit $status
