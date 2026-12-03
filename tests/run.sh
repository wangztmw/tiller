#!/usr/bin/env bash
# 统一入口。用法：./tests/run.sh [all|gate|measure|selftest]
# 纪律：任何一个 gate 红，就不许往下一关走（见 tests/README.md）。
# 注意：macOS 自带 bash 3.2，不要用 ;;& 之类的 bash4 语法。
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
MODE="${1:-all}"
fail=0
pass=0
red=()

run_one() {
  local f="$1"
  echo
  echo "───── $(basename "$f") ─────"
  if python3 "$f"; then
    pass=$((pass+1))
  else
    fail=$((fail+1)); red+=("$(basename "$f")")
  fi
}

do_gate() {
  echo "== GATE 层：判据（pass/fail）=="
  for f in tests/gate/g*.py; do [ -e "$f" ] && run_one "$f"; done
}

do_measure() {
  echo
  echo "== MEASURE 层：测量器自检（无数据时只跑 selftest）=="
  if python3 src/metric/lci.py --selftest >/dev/null; then
    echo "  [PASS] lci selftest"; pass=$((pass+1))
  else
    echo "  [FAIL] lci selftest"; fail=$((fail+1)); red+=(lci)
  fi
  if python3 src/metric/rho.py --selftest >/dev/null; then
    echo "  [PASS] rho selftest"; pass=$((pass+1))
  else
    echo "  [FAIL] rho selftest"; fail=$((fail+1)); red+=(rho)
  fi
}

case "$MODE" in
  all)      do_gate; do_measure ;;
  gate)     do_gate ;;
  measure)  do_measure ;;
  selftest) python3 src/metric/lci.py --selftest && python3 src/metric/rho.py --selftest ;;
  *)        echo "usage: $0 [all|gate|measure|selftest]"; exit 2 ;;
esac

echo
echo "════════════════════════════════════"
echo "  检查项: $pass passed, $fail failed"
if [ "$fail" -ne 0 ]; then
  printf '  RED: %s\n' "${red[@]}"
  echo "  不许往下一关走。"
  exit 1
fi
echo "  ALL GREEN"
