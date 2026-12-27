#!/bin/bash
# Lory's whole suite against a crow binary, from this repository's root:
# each package's test blocks and its example in both modes (design's and
# the kit's from their own folders, below); the tests under
# tests/<area>/; each example's test blocks and the website's; Lory
# Studio's own tests (studio/tests/*_test.py); what each area computes
# written out in both of Crow's modes and held equal
# (tests/modes/<area>.co, by tests/modes.sh); every example built for the
# browser (`crow build --target web`, written to examples/<name>/main_web);
# some of the examples driven in this machine's Chrome where there is one;
# and Lory Studio's walks of the scene example in a made-up headset and of
# the controls example in one that shows the room through the drawing,
# their pictures held to the ones kept beside each walk; and the drawn page
# (packages/drawn) walked against a small served app (tests/drawn/app.co),
# interpreted and compiled.
# What cannot run here is left out and named in the last lines: the
# browser's checks without Chrome, those and the Studio's tests without
# python3, and the design package's and the kit sample's without Myna and
# Magpie, which the sample is linked to (`crow install` in
# packages/kit/sample).
# Usage: ./test.sh [path to crow]   (the crow on the PATH by default)
set -u
CROW=${1:-crow}
CROW=$(command -v "$CROW" || echo "$CROW")
# (its whole path, for the steps that run in another folder; and handed on,
# since the checks in python look for their crow in CROW, then on the PATH)
case "$CROW" in /*) ;; */*) CROW=$PWD/$CROW ;; esac
export CROW
cd "$(dirname "$0")" || exit 1
failed=()
left_out=()
step() {
    local name=$1
    shift
    echo "== $name"
    "$@" || failed+=("$name")
    echo
}
# (`crow test --packages` runs every package's files from this root; design
# and the kit read the kit from their own folder — design's tests `../kit`,
# the kit's `css/kit.css` — so design runs its own checks, test.sh in its
# folder, and the kit's files with test blocks run from packages/kit)
packages=()
for dir in packages/*/; do
    name=$(basename "$dir")
    case "$name" in design|kit) ;; *) packages+=("$name") ;; esac
done
step packages "$CROW" test --packages "${packages[@]}"
for file in packages/kit/*.co; do
    grep -q '^test ' "$file" || continue
    step "package kit: $(basename "$file"), from its folder" bash -c "cd packages/kit && '$CROW' test '$(basename "$file")'"
done
linked=''
[ -e packages/kit/sample/crow_modules/myna/ ] && [ -e packages/kit/sample/crow_modules/magpie/ ] && linked=yes
# (design's checks take a Magpie and a Myna named in MAGPIE and MYNA too)
if [ -n "$linked" ] || [ -n "${MAGPIE:-}" -a -n "${MYNA:-}" ]; then
    step "package design: its own checks, from its folder" env CROW="$CROW" sh packages/design/test.sh
else
    left_out+=("the design package's checks (Myna and Magpie are not linked in packages/kit/sample)")
fi
# (the kit sample's pages, as Build wrote them, and what its own tests ask
# of them are tested as the Studio tests a page: from the app's folder, in
# a Myna workspace of their own)
if [ -n "$linked" ]; then
    for file in packages/kit/sample/generated/*.co packages/kit/sample/tests/*.co; do
        grep -q '^test ' "$file" || continue
        inside="${file#packages/kit/sample/}"
        step "kit sample: $inside, from its folder" bash -c "cd packages/kit/sample && rm -rf .steps && mkdir .steps && trap 'rm -rf .steps' EXIT && MYNA_DATA=.steps/myna '$CROW' test '$inside'"
    done
else
    left_out+=("the kit sample's pages (Myna and Magpie are not linked in packages/kit/sample)")
fi
for file in tests/*/*.co; do
    # (the programs both modes run are tests/modes.sh's, below)
    case "$file" in tests/modes/*) continue ;; esac
    step "${file#tests/}" "$CROW" test "$file"
done
for dir in examples/*/; do
    name=$(basename "$dir")
    # every program of the example's folder: main.co and the parts a
    # gallery is made of
    for file in "$dir"*.co; do
        step "example $name: $(basename "$file")" bash -c "cd '$dir' && '$CROW' test '$(basename "$file")'"
    done
done
step "the website: site.co" "$CROW" test site/site.co
# (Lory Studio's own tests are Python's unittest: nothing is built, and
# those that open a browser say so and are skipped where there is none)
if command -v python3 >/dev/null; then
    for file in studio/tests/*_test.py; do
        [ -e "$file" ] || continue
        step "studio: $(basename "$file")" python3 -I "$file"
    done
else
    left_out+=("Lory Studio's own tests (no python3 on the PATH)")
fi
for program in tests/modes/*.co; do
    step "both modes: $(basename "$program" .co)" bash tests/modes.sh "$CROW" "$program"
done
# (the crates every example stands on are compiled once, into one folder:
# a build folder for each had come to 15 GB. It is lent to an example while
# the example is built, by a link, and the link taken away after: every
# example's program is named `main`, and Cargo knows one from another in
# one folder only by its source being newer than the last build, so a
# source left as it was is touched first, or the example would be given
# the program built before it. An example that has a folder of its own
# keeps it)
mkdir -p .crow_build/examples
lent_link=''
trap '[ -z "$lent_link" ] || rm -f "$lent_link"' EXIT
lent() {
    local web=$1/.crow_build/web code
    shift
    mkdir -p "$web"
    if [ ! -e "$web/target" ]; then
        lent_link=$web/target
        ln -sfn "$PWD/.crow_build/examples" "$lent_link"
    fi
    if [ -L "$web/target" ] && [ -e "$web/src/main.rs" ]; then
        touch "$web/src/main.rs"
    fi
    "$@"
    code=$?
    [ -z "$lent_link" ] || rm -f "$lent_link"
    lent_link=''
    return $code
}
for dir in examples/*/; do
    name=$(basename "$dir")
    step "web $name" lent "${dir%/}" bash -c "cd '$dir' && '$CROW' build --target web main.co"
done
CHROME=${LORY_CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}
missing=''
[ -x "$CHROME" ] || missing="no Chrome at $CHROME: LORY_CHROME names another"
command -v python3 >/dev/null || missing="no python3 on the PATH"
if [ -z "$missing" ]; then
    step "gui in a browser: a layer opened and closed" python3 -I tests/gui/browser.py
    step "colors in a browser: each swatch its colour, a theme chosen" python3 -I tests/colors/browser.py --built
    step "geometry in a browser: a shape drawn, turned, chosen, its edges taken away" python3 -I tests/geometry/browser.py
    step "motion in a browser: a timeline played, paused, reversed and sought, a spring" python3 -I tests/motion/browser.py
    step "map in a browser: tiles, drag, wheel, fly-to, clusters, a popup" python3 -I tests/map/browser.py
    step "charts in a browser: a gallery drawn, a dataset hidden, a tooltip, new data" python3 -I tests/charts/browser.py --built
    step "models in a browser: a model read and drawn, turned, chosen, its file written" python3 -I tests/models/browser.py
    step "datatable in a browser: paged, sorted, searched, a row chosen" python3 -I tests/datatable/browser.py
    step "datagrid in a browser: a cell focused, edited and saved, keys, the wheel, a live feed, a sheet" python3 -I tests/datagrid/browser.py
    step "sound in a browser: a press plays a rendered buffer" lent examples/sound bash -c "cd examples/sound && '$CROW' build --target web main.co >/dev/null && cd ../.. && python3 -I tests/sound/browser.py"
    step "icons in a browser: the whole sheet drawn, light and dark" python3 -I tests/icons/picture.py
    # (these build nothing: a stand-in answers for the Crow program)
    for file in tests/kit/*.py tests/drawn/host.py tests/window/browser.py; do
        [ -e "$file" ] || continue
        step "$file, in a browser" python3 -I "$file"
    done
    step "studio walk: scene in a headset" python3 -I studio/studio.py walk studio/walks/scene.json
    step "studio walk: controls in a headset that shows the room" python3 -I studio/studio.py walk studio/walks/controls_ar.json
    step "drawn page: a served app's every control, drawn in a made-up headset, both modes" python3 -I tests/drawn/walk.py "$CROW"
else
    left_out+=("the browser's checks ($missing)")
fi
if [ ${#left_out[@]} -gt 0 ]; then
    printf '== not run: %s\n' "${left_out[@]}"
    echo
fi
if [ ${#failed[@]} -gt 0 ]; then
    printf '✗ failed: %s\n' "${failed[@]}"
    echo "✗ lory: steps that failed: ${#failed[@]} ($CROW)"
    exit 1
fi
if [ ${#left_out[@]} -gt 0 ]; then
    echo "✓ lory: every step that ran passes ($CROW), but not every step ran: see above"
else
    echo "✓ lory: every step passes ($CROW)"
fi
