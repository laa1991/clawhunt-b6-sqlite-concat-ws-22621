#!/bin/bash
# Oracle solution: apply the reference patch, add the regression test and FIX.md, rebuild.
set -euo pipefail
cd /workspace

patch -p1 < /solution/reference.patch

mkdir -p /workspace/tests
cp /solution/concat_ws_regression.sql /workspace/tests/concat_ws_regression.sql
cp /solution/FIX.md /workspace/FIX.md

make -s
echo "solve.sh done"
