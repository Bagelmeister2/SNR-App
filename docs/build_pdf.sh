#!/bin/sh
# Rebuild USER_GUIDE.pdf from USER_GUIDE.md: pandoc (Markdown -> HTML) + WeasyPrint (HTML -> PDF).
# Needs pandoc >= 2.11 and WeasyPrint (pip install weasyprint). Run from any directory.
set -e
cd "$(dirname "$0")"
pandoc USER_GUIDE.md -f markdown-tex_math_dollars -t html5 --standalone --columns=10000 \
  --metadata title="SNR-App User Guide" --css guide.css -o USER_GUIDE.html
weasyprint USER_GUIDE.html USER_GUIDE.pdf
rm -f USER_GUIDE.html
