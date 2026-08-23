#!/bin/sh
# Run a battery through errsweep in BATCHES, appending to sweep-results.txt.
#
# Both errbuild.py and errtable.py have documented this script since they were
# written; it was never in the repo.  It is here now, because the workflow it
# describes is otherwise unrunnable by anyone but its author.
#
#   sh tests/era_battery/runsweep.sh                 # every generator's forms
#   sh tests/era_battery/runsweep.sh forms.txt       # a file you made
#   BATCH=10 sh tests/era_battery/runsweep.sh        # smaller batches
#
# Batching is not cosmetic.  A form boots the era interpreter, so the whole
# battery is ~700 forms at roughly 6s each -- over an hour -- and a batch can
# land in a state where the era side answers
# ATTEMPT-TO-DEFER-UNDEFERABLE-INTERRUPT, or pymdl's listener dies.  Such a
# batch has to be RE-RUN rather than believed, and that is only possible if
# the run is divided into pieces small enough to redo.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
BATCH=${BATCH:-25}
OUT=${OUT:-sweep-results.txt}
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

FORMS=$1
if [ -z "$FORMS" ]; then
    FORMS=$(mktemp)
    for g in errforms valforms intforms surplus surplus_all dispatch; do
        python3 "$HERE/$g.py"
    done | sort -u > "$FORMS"
    echo "generated $(wc -l < "$FORMS") forms from all five generators"
fi

: > "$OUT"
total=$(wc -l < "$FORMS")
n=0
split -l "$BATCH" "$FORMS" /tmp/sweepbatch.
for b in /tmp/sweepbatch.*; do
    n=$((n + $(wc -l < "$b")))
    echo "--- batch $b ($n/$total)" >> "$OUT"
    python3 "$HERE/errsweep.py" "$b" >> "$OUT" 2>&1 || \
        echo "!!! batch $b FAILED -- re-run this one" >> "$OUT"
    echo "  $n/$total"
done
rm -f /tmp/sweepbatch.*
echo "wrote $OUT"
