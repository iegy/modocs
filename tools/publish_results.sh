#!/usr/bin/env bash
# Publishes a CI step result to the `ci-results` branch so it can be read with a plain `git fetch`.
# usage: publish_results.sh <name> <status> <logfile>   (needs GITHUB_TOKEN with contents:write)
set -uo pipefail
name="$1"; status="$2"; logfile="$3"
repo_url="https://x-access-token:${GITHUB_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
tmp="$(mktemp -d)"
if ! git clone --quiet --depth 1 --branch ci-results "$repo_url" "$tmp" 2>/dev/null; then
  git init --quiet "$tmp"; git -C "$tmp" checkout --quiet -b ci-results
  git -C "$tmp" remote add origin "$repo_url"
fi
mkdir -p "$tmp/results/$name"
{
  echo "# $name"
  echo
  echo "- status: **$status**"
  echo "- commit: ${GITHUB_SHA:-unknown}"
  echo "- run: ${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY}/actions/runs/${GITHUB_RUN_ID:-0}"
  echo "- finished (UTC): $(date -u +%FT%TZ)"
  echo "- runner: ${RUNNER_OS:-?}/${RUNNER_ARCH:-?}, $(nproc) cpu, $(free -g | awk '/Mem:/{print $2}') GB RAM, free disk: $(df -h / | awk 'NR==2{print $4}')"
  echo
  echo '## log (last 400 lines)'
  echo '```'
  tail -n 400 "$logfile" 2>/dev/null | sed -E 's#x-access-token:[^@]+@#x-access-token:***@#g'
  echo '```'
} > "$tmp/results/$name/latest.md"
cd "$tmp"
git config user.name "modocs-ci"; git config user.email "ci@users.noreply.github.com"
git add -A; git commit --quiet -m "ci result: $name = $status" || exit 0
for i in 1 2 3; do
  git push --quiet origin ci-results && exit 0
  git pull --quiet --rebase origin ci-results || true
done
echo "could not publish results" >&2; exit 0
