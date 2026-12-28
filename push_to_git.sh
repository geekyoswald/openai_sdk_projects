#!/usr/bin/env bash
# Commit everything and push.  Usage: ./push_to_git.sh "commit message"
set -euo pipefail
cd "$(dirname "$0")"
git add -A
git commit -m "${1:-Update}"
git push origin master
