#!/usr/bin/env sh
# Run the teachme CLI from any directory (macOS, Linux, Git Bash).
#
#   <teachme>/scripts/teachme.sh status <project repo>/teacher/<paper>/<module>
#
# Python: $TEACHME_PYTHON if set, else python3, else python.
# PYTHONPATH is set for this process only.
set -e

REPO="$(cd "$(dirname "$0")/.." && pwd)"
PY="${TEACHME_PYTHON:-}"
if [ -z "$PY" ]; then
    if command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi
fi

PYTHONPATH="$REPO${PYTHONPATH:+:$PYTHONPATH}" PYTHONIOENCODING=utf-8 exec "$PY" -m teachme "$@"
