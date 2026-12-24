#!/bin/sh
# Mac: double-click. Linux: run it.
cd "$(dirname "$0")" || exit 1
PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin"
command -v uv >/dev/null || { echo "uv is missing. Install it first, see README.md."; exit 1; }
exec uv run --no-dev --extra window --extra models python app.py "$@"
