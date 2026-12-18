#!/usr/bin/env bash
# Commit and push the data branch checkout (data/store) after a job.
# Usage: bash backend/ci/save_data.sh "commit message"
# Also brings the branch's README.md up to date with backend/ci/data_branch/README.md.
# Commits as the GitHub Actions bot unless GIT_AUTHOR_* / GIT_COMMITTER_* are set.
# Pushes to the branch named by DATA_BRANCH (default: data). Retries after a
# rebase if the branch moved (the workflows also queue so only one job writes).
set -euo pipefail
msg="${1:?commit message}"
branch="${DATA_BRANCH:-data}"
ci_dir="$(cd "$(dirname "$0")" && pwd)"
repo_root="$(cd "$ci_dir/../.." && pwd)"
readme="$ci_dir/data_branch/README.md"
sync_script="$repo_root/backend/scripts/sync_eccc_alerts.py"
cd "${DATA_DIR:-data/store}"

# Keep the branch's README the same as backend/ci/data_branch/README.md on main
# (it was copied only when the branch was seeded before 28 Nov 2026).
if [ -f "$readme" ] && ! cmp -s "$readme" README.md; then
  cp "$readme" README.md
fi

export GIT_AUTHOR_NAME="${GIT_AUTHOR_NAME:-github-actions[bot]}"
export GIT_AUTHOR_EMAIL="${GIT_AUTHOR_EMAIL:-41898282+github-actions[bot]@users.noreply.github.com}"
export GIT_COMMITTER_NAME="${GIT_COMMITTER_NAME:-$GIT_AUTHOR_NAME}"
export GIT_COMMITTER_EMAIL="${GIT_COMMITTER_EMAIL:-$GIT_AUTHOR_EMAIL}"

git add -A
if git diff --cached --quiet; then
  echo "No data changes to save."
  exit 0
fi
git diff --cached --shortstat
git commit -q -m "$msg"
for try in 1 2 3; do
  if git push -q origin "HEAD:$branch"; then
    echo "Saved to the $branch branch: $(git rev-parse --short HEAD)"
    exit 0
  fi
  echo "Push refused (try $try); rebasing on the newest $branch branch."
  sleep $((try * 10))
  if ! git pull -q --rebase origin "$branch"; then
    resolved=1
    while [ -d "$(git rev-parse --git-path rebase-merge)" ] || [ -d "$(git rev-parse --git-path rebase-apply)" ]; do
      conflicts="$(git diff --name-only --diff-filter=U)"
      if [ -z "$conflicts" ]; then
        resolved=0
        break
      fi
      while IFS= read -r rel; do
        [ -z "$rel" ] && continue
        if uv run --project "$repo_root" --no-sync python "$sync_script" --store "$PWD" --resolve-conflict "$rel"; then
          git add "$rel"
        else
          echo "::error::No rule to resolve the conflict on $rel"
          resolved=0
          break
        fi
      done <<< "$conflicts"
      if [ "$resolved" -ne 1 ]; then
        git rebase --abort 2>/dev/null || true
        break
      fi
      if GIT_EDITOR=true git rebase --continue >/dev/null 2>&1; then
        break
      fi
    done
    if [ "$resolved" -ne 1 ]; then
      echo "::error::Rebase conflict on the $branch branch could not be resolved"
      exit 1
    fi
  fi
done
echo "::error::Could not push the $branch branch"
exit 1
