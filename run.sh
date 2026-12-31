#!/usr/bin/env bash
# Runs one job from the workflows in this repository.
# Usage: bash run.sh <name> [--site]
# This log gets one line at the end: "ok <time>" or "failed <time>".
# Nothing else is printed here.
set -uo pipefail

name="${1:-}"
site="${2:-}"
t0="$(date +%s)"
limit="${LIMIT:-600}"                       # seconds for the whole job
art="${RUNNER_TEMP:-/tmp}/artifact.tar"     # the site, for the upload step
state=failed
inner=""
built=""
box="$(mktemp -d "${RUNNER_TEMP:-/tmp}/box.XXXXXXXX")" || { echo "failed $(date -u +%H:%M:%SZ)"; exit 1; }
log="$box/log"
: > "$log"
exec 9>&1 >>"$log" 2>&1                     # from here on, output is written to the kept log only
pub_out="${GITHUB_OUTPUT:-/dev/null}"

code_repo="${CODE_REPO:-}"
data_repo="${DATA_REPO:-}"
base="${REMOTE_BASE:-git@github.com:}"
mkdir -p "$box/k" "$box/gh"                 # "$box" is ours alone (mode 700)
(umask 077                                  # key files: mode 600, removed in finish()
 [ -z "${CODE_KEY:-}" ] || printf '%s\n' "$CODE_KEY" > "$box/k/code"
 [ -z "${DATA_KEY:-}" ] || printf '%s\n' "$DATA_KEY" > "$box/k/data")
unset CODE_KEY DATA_KEY CODE_REPO DATA_REPO REMOTE_BASE LIMIT

# GitHub's SSH host keys, from
# https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints
# (read 31 Dec 2026). A host that shows another key is not accepted.
cat > "$box/kh" <<'KEYS'
github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl
github.com ecdsa-sha2-nistp256 AAAAE2VjZHNhLXNoYTItbmlzdHAyNTYAAAAIbmlzdHAyNTYAAABBBEmKSENjQEezOmxkZMy7opKgwFB9nkt5YRrYMjNuG5N87uRgg6CLrbo5wAdT/y6v0mKV0U2w0WZ2YB/++Tpockg=
github.com ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABgQCj7ndNxQowgcQnjshcLrqPEiiphnt+VTTvDP6mHBL9j1aNUkY4Ue1gvwnGLVlOhGeYrnZaMgRK6+PKCUXaDbC7qtbW8gIkhL7aGCsOr/C56SJMy/BCZfxd1nWzAOxSDPgVsmerOBYfNqltV9/hWCqBywINIR+5dIg6JTJ72pcEpEjcYgXkE2YEFXV1JHnsKgbLWNlhScqb2UmyRkQyytRLtL+38TGxkxCflmO+5Z8CSSNY7GidjMIZ7Q4zMjA2n1nGrlTDkzwDCsw+wqFPGQA179cnfGWOWRVruj16z6XyvxvjJwbz0wQZ75XK5tKSb7FNyeIEs4TT4jk+S4dhPeAUC5y+bDYirYgM4GC7uEnztnZyaVWQ7B381AK4Qdrwt51ZqExKbQpTUNn+EjqoTwvqNj4kqx5QUCI0ThS/YkOxJCXmPUWZbhjpCg56i+2aB6CmK2JGhn57K5mj0MNdBXA4/WnwH6XoPWJzK5Nyu2zB3nAZp+S5hpQs+p1vN1/wsjk=
KEYS

ssh_with() {  # the ssh command for one key file
  printf 'ssh -i %q -F /dev/null -o IdentitiesOnly=yes -o IdentityAgent=none -o BatchMode=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=%q -o GlobalKnownHostsFile=/dev/null -o ConnectTimeout=20' "$1" "$box/kh"
}
remote() { printf '%s%s.git' "$base" "$1"; }
val() { grep -qx "$1=true" "$box/gh/output" 2>/dev/null && echo true || echo false; }

# Files that may be published, by path. Anything else stops the deploy.
allow='^([a-z0-9]+(-[a-z0-9]+)*\.json|(backtest|marine|sky|stations)/[a-z0-9]+(-[a-z0-9]+)*\.json|app/(index\.html|manifest\.webmanifest|CREDITS\.md)|app/data/radar/(world|-?[0-9]+_-?[0-9]+)\.json|app/data/radar/GSHHG-LICENSE\.txt|app/(brand|css|fonts|icons|img|js)/([A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.(css|js|svg|png|webp|ttf|txt))$'

gate() {  # $1 = folder to publish
  local dir="$1" bad=0 n=0 p id
  [ -d "$dir" ] || { echo "gate: no folder"; return 1; }
  while IFS= read -r -d '' p; do
    p="${p#./}"
    [ "$p" = .gitkeep ] && continue                    # never packed: dot files are left out below
    if [ -L "$dir/$p" ]; then echo "gate: link $p"; bad=1; continue; fi
    [ -d "$dir/$p" ] && [[ ! "$p" =~ (^|/)\. ]] && continue
    if [ ! -f "$dir/$p" ] || [[ ! "$p" =~ $allow ]]; then echo "gate: not allowed $p"; bad=1; continue; fi
    n=$((n + 1))
    case "$p" in
      */*|places.json) ;;
      *) id="${p%.json}"                               # a top-level file must say it is that file
         jq -e --arg id "$id" '.place.id == $id' "$dir/$p" >/dev/null || { echo "gate: wrong content $p"; bad=1; } ;;
    esac
  done < <(cd "$dir" && find . -mindepth 1 -print0)
  [ "$n" -gt 0 ] || { echo "gate: empty"; return 1; }
  [ "$bad" -eq 0 ]
}

save_log() {  # the kept log is saved in the data repository, branch "logs", folder logs/, 14 days
  [ -s "$box/k/data" ] && [ -n "$data_repo" ] || return 0
  local f="$box/keep" g="$box/lg" day old blob tree commit cut try
  day="$(date -u -d "@$t0" +%Y-%m-%d)"
  {
    echo "job $name ${site}  run ${GITHUB_RUN_ID:-0}.${GITHUB_RUN_ATTEMPT:-0}  event ${GITHUB_EVENT_NAME:-}  ref ${GITHUB_REF:-}"
    echo "start $(date -u -d "@$t0" +%FT%TZ)  end $(date -u +%FT%TZ)  result $state"
    echo "--- log"
    if [ "$(wc -c < "$log")" -gt 1000000 ]; then
      head -c 200000 "$log"; printf '\n--- cut ---\n'; tail -c 800000 "$log"
    else
      cat "$log"
    fi
    echo "--- summary"; cat "$box/gh/summary" 2>/dev/null
    echo "--- outputs"; cat "$box/gh/output" 2>/dev/null
  } > "$f"
  gzip -9n "$f" || return 1
  git init -q --bare "$g" || return 1
  git -C "$g" config core.sshCommand "$(ssh_with "$box/k/data")"
  git -C "$g" remote add o "$(remote "$data_repo")"
  cut="$(date -u -d "@$((t0 - 14 * 86400))" +%Y-%m-%d)"
  for try in 1 2 3; do
    old=""
    timeout 40 git -C "$g" fetch -q --depth 1 --filter=blob:none o "+refs/heads/logs:refs/remotes/o/logs" 9>&- \
      && old="$(git -C "$g" rev-parse -q --verify refs/remotes/o/logs)"
    blob="$(git -C "$g" hash-object -w "$f.gz")" || return 1
    rm -f "$g/idx"
    {
      [ -z "$old" ] || git -C "$g" ls-tree -r "$old" | awk -F '\t' -v cut="logs/$cut" '$2 >= cut'
      printf '100644 blob %s\tlogs/%s/%s-%s-%s-%s.log.gz\n' "$blob" "$day" "$(date -u -d "@$t0" +%H%M%SZ)" \
        "$name" "${GITHUB_RUN_ID:-0}" "${GITHUB_RUN_ATTEMPT:-0}"
    } | GIT_INDEX_FILE="$g/idx" git -C "$g" update-index --index-info || return 1
    tree="$(GIT_INDEX_FILE="$g/idx" git -C "$g" write-tree --missing-ok)" || return 1
    commit="$(GIT_AUTHOR_NAME='github-actions[bot]' GIT_AUTHOR_EMAIL='41898282+github-actions[bot]@users.noreply.github.com' \
      GIT_COMMITTER_NAME='github-actions[bot]' GIT_COMMITTER_EMAIL='41898282+github-actions[bot]@users.noreply.github.com' \
      git -C "$g" commit-tree "$tree" -m "Logs")" || return 1
    # One commit, replaced each time, so old logs take no room. The lease keeps a log saved by a job beside this one.
    timeout 40 git -C "$g" push -q o "$commit:refs/heads/logs" --force-with-lease="refs/heads/logs:$old" 9>&- && return 0
    sleep $((try * 2 + RANDOM % 4))
  done
  return 1
}

finish() {
  trap - EXIT INT TERM HUP
  set +e
  save_log
  cd /
  rm -rf "$box"
  [ -n "$built" ] || rm -f "$art"
  echo "$state $(date -u +%H:%M:%SZ)" >&9
  [ "$state" = ok ] && exit 0
  exit 1
}
stop() { [ -z "$inner" ] || kill -TERM "$inner" 2>/dev/null; exit 1; }
trap finish EXIT
trap stop INT TERM HUP

main() {
  local w="$box/w" left rc
  rm -f "$art"
  [[ "$name" =~ ^[a-z]+$ ]] || { echo "bad name"; return 1; }
  [[ "$code_repo" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ && "$data_repo" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] ||
    { echo "repository names missing"; return 1; }
  [ -s "$box/k/code" ] && [ -s "$box/k/data" ] || { echo "keys missing"; return 1; }

  # Quiet clones over SSH; the first key is removed as soon as it has been used.
  GIT_SSH_COMMAND="$(ssh_with "$box/k/code")" timeout 180 \
    git clone -q --depth 1 --single-branch --branch main "$(remote "$code_repo")" "$w" 9>&- || return 1
  rm -f "$box/k/code"
  GIT_SSH_COMMAND="$(ssh_with "$box/k/data")" timeout 300 \
    git clone -q --depth 1 --single-branch --branch data "$(remote "$data_repo")" "$w/data/store" 9>&- || return 1
  git -C "$w/data/store" config core.sshCommand "$(ssh_with "$box/k/data")"

  # The job gets its own files for outputs and summaries, and a time limit that leaves room to save the log.
  left=$((limit - ($(date +%s) - t0)))
  [ "$left" -gt 5 ] || { echo "no time left"; return 1; }
  (cd "$w" && exec env GITHUB_OUTPUT="$box/gh/output" GITHUB_STEP_SUMMARY="$box/gh/summary" \
     GITHUB_ENV="$box/gh/env" GITHUB_PATH="$box/gh/path" GITHUB_STATE="$box/gh/state" \
     timeout -k 30 "$left" bash backend/ci/run.sh "$name") 9>&- < /dev/null &
  inner=$!
  wait "$inner"
  rc=$?
  inner=""
  echo "job ended with $rc"

  # Only these reach the workflow, as true or false.
  { echo "idle=$(val idle)"; echo "again=$(val again)"; } >> "$pub_out"
  [ "$rc" -eq 0 ] || return 1
  if [ "$site" = --site ] && [ "$(val idle)" = false ]; then
    gate "$w/public" || return 1
    # As actions/upload-pages-artifact packs it, without the list of names.
    tar --dereference --hard-dereference --directory "$w/public" -cf "$art" \
      --exclude=.git --exclude=.github --exclude='.[^/]*' . || return 1
    built=1
    echo "site=true" >> "$pub_out"
  fi
  [ "$(val late)" = false ]
}

main && state=ok
exit 0
