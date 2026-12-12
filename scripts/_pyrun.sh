#!/usr/bin/env bash
# Cross-platform Python launcher for AI log hooks.
# Tries python3 → python → py -3 on PATH; on Windows, falls back to common
# Python install locations because Git Bash launched by some hooks gets a
# stripped PATH that omits the Windows Python directory.
# Designed to be sourced or called as: bash scripts/_pyrun.sh <script> [args...]
#
# Exits 0 silently if no Python is found — hooks must never block the AI tool.
set -u

_is_windowsapps_stub() {
  case "$1" in
    *[/\\]Microsoft/WindowsApps/*|*[/\\]WindowsApps/*) return 0 ;;
    *) return 1 ;;
  esac
}

_pick_py() {
  local name resolved
  for name in python3 python; do
    resolved="$(command -v "$name" 2>/dev/null || true)"
    [ -n "$resolved" ] || continue
    if _is_windowsapps_stub "$resolved"; then
      continue
    fi
    echo "$name"
    return 0
  done
  return 1
}

if PY="$(_pick_py)"; then
  :
elif command -v py >/dev/null 2>&1; then
  PY="py -3"
else
  # PATH lookup failed — probe standard Windows install locations.
  PY=""
  shopt -s nullglob 2>/dev/null || true
  for cand in \
    /c/Users/*/AppData/Local/Programs/Python/Python*/python.exe \
    "/c/Program Files/Python"*/python.exe \
    "/c/Program Files (x86)/Python"*/python.exe \
    /c/Python*/python.exe; do
    if [ -x "$cand" ]; then PY="$cand"; break; fi
  done
  shopt -u nullglob 2>/dev/null || true
  [ -n "$PY" ] || exit 0
fi

# shellcheck disable=SC2086
exec $PY "$@"
