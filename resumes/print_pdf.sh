#!/usr/bin/env bash
# Convert each resume HTML to PDF with headless Microsoft Edge (Windows host, via WSL).
EDGE="/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
cd "$(dirname "$0")"
for f in *.html; do
  "$EDGE" --headless --disable-gpu --no-pdf-header-footer --print-to-pdf="$(wslpath -w "$PWD/${f%.html}.pdf")" "$(wslpath -w "$PWD/$f")" 2>/dev/null
done
ls -la *.pdf
