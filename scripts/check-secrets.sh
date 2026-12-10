#!/usr/bin/env bash
# Blocks commits that add likely secrets. Runs gitleaks when installed, else a pattern scan.
set -euo pipefail
if command -v gitleaks >/dev/null 2>&1; then
  exec gitleaks protect --staged --redact --no-banner
fi
patterns='(sk-[A-Za-z0-9_-]{20,}|sk-proj-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|CLOUDFLARE_API_TOKEN="?[A-Za-z0-9_-]{30,})'
hits=$(git diff --cached -U0 --no-color | grep -E '^\+' | grep -v '^+++' | grep -E -n "$patterns" || true)
blocked=$(git diff --cached --name-only | grep -E '(^|/)\.env($|\.)' | grep -v '\.env\.example$' || true)
if [ -n "$hits" ] || [ -n "$blocked" ]; then
  echo "check-secrets: commit blocked." >&2
  [ -n "$blocked" ] && echo "  env files staged: $blocked" >&2
  [ -n "$hits" ] && echo "  possible secrets in staged lines (values not shown)." >&2
  exit 1
fi
