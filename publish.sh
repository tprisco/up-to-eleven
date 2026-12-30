#!/usr/bin/env bash
# Validate the data, then publish it to the live site (GitHub Pages) with one command.
set -euo pipefail
cd "$(dirname "$0")"
# Real problems stop the publish. Notes marked "(allowed" are shown but do not.
report="$(python3 pipeline/measure.py --check 2>&1)" && ok=1 || ok=0
echo "$report"
if [ "$ok" = 0 ]; then
  grep -q '^Checked ' <<<"$report" || { echo "The check could not finish. Nothing published."; exit 1; }
  if grep '^  - ' <<<"$report" | grep -vq '(allowed'; then echo "Fix the problems above first. Nothing published."; exit 1; fi
fi
python3 pipeline/summary.py
git add docs pipeline publish.sh
if git diff --cached --quiet; then echo "Nothing new to publish."; exit 0; fi
git commit -m "${1:-Update measurements}"
git push
echo "Pushed. The site updates in about a minute."
