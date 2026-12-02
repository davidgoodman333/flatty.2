#!/bin/sh
# Renders flatty-paper.html to flatty-paper.pdf with Google Chrome (A4, Helvetica).
cd "$(dirname "$0")" || exit 1
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --headless --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="$PWD/flatty-paper.pdf" \
  "file://$PWD/flatty-paper.html"
