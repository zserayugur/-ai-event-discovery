#!/bin/bash
# Event Discovery - Automatic Data Update
# macOS / Linux

cd "$(dirname "$0")" || exit 1

PYTHON=".venv/bin/python"

if [ ! -x "$PYTHON" ]; then
    echo "Python virtual environment not found."
    exit 1
fi

export PYTHONUTF8=1
export PYTHONIOENCODING=utf-8
export PYTHONUNBUFFERED=1

exec "$PYTHON" -m app.scraper_runner
