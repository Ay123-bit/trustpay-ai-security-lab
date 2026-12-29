#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "Running local regression tests"
TRUSTPAY_AI_PROVIDER=mock python3 -m pytest -q
echo "Checking Python syntax"
python3 -m compileall -q app scripts tests
echo "Checking whitespace in tracked changes"
git diff --check
echo "Local checks complete"
