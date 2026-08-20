#!/bin/bash
# Which compiled FUNCTION makes a pytest node FAIL or HANG?
#
# The companion to pycomp_bisect.py (which bisects the Zork playthrough).  This
# one bisects any pytest node under PYMDL_PYCOMPILE_ALL, which is how the
# library failures get names: the symptom is normally far from the cause,
# because the game and the package system both catch errors and carry on.
#
#   tools/probes/pycomp_bisect_test.sh tests/test_nlib.py::test_lup_writes_a_real_library
#
# A HANG counts as a failure (timeout 124) -- compiled code that loops forever
# is a divergence too, and one a plain pass/fail bisector would miss.
set -u
NODE="${1:?usage: $0 <pytest-node> [timeout-seconds]}"
LIMIT="${2:-25}"
LOG="$(mktemp)"

# 1. what does this node compile at all?
PYTHONPATH=src PYMDL_PYCOMPILE_ALL=1 PYMDL_PYCOMPILE_LOG="$LOG" \
  timeout "$((LIMIT * 3))" python -m pytest "$NODE" -q >/dev/null 2>&1
mapfile -t ALL < <(sort -u "$LOG")
echo "${#ALL[@]} FUNCTIONs compiled by this node"
[ "${#ALL[@]}" -gt 0 ] || { echo "nothing compiled -- is PYMDL_PYCOMPILE_ALL honoured here?"; exit 0; }

join() { local IFS=,; echo "$*"; }
bad() {   # 0 = node fails or hangs with this subset compiled
  PYTHONPATH=src PYMDL_PYCOMPILE_ALL=1 PYMDL_PYCOMPILE_ONLY="$1" \
    timeout "$LIMIT" python -m pytest "$NODE" -q >/dev/null 2>&1
  [ $? -ne 0 ]
}

lo=("${ALL[@]}")
bad "$(join "${lo[@]}")" || { echo "node is fine with everything compiled"; exit 0; }
while [ "${#lo[@]}" -gt 1 ]; do
  mid=$(( ${#lo[@]} / 2 )); a=("${lo[@]:0:$mid}"); b=("${lo[@]:$mid}")
  if bad "$(join "${a[@]}")"; then lo=("${a[@]}")
  elif bad "$(join "${b[@]}")"; then lo=("${b[@]}")
  else
    echo "no single culprit -- an INTERACTION between ${#lo[@]} of them:"
    printf '  %s\n' "${lo[@]}"; exit 1
  fi
  echo "  narrowed to ${#lo[@]}" >&2
done
echo "CULPRIT: ${lo[0]}"
