#!/usr/bin/env bash
# Derives raster/adaptive assets from the vector originals in brand/. Originals are never modified.
set -euo pipefail
cd "$(dirname "$0")/.."
ICON=brand/modocs-icon.svg
OUT=brand/generated
mkdir -p $OUT/store $OUT/android $OUT/web
DOC='<path d="M148 88H292L368 164V392Q368 416 344 416H148Q124 416 124 392V112Q124 88 148 88Z" fill="#F5F8FF"/><path d="M292 88V144Q292 164 312 164H368Z" fill="#77DCCB"/><path d="M169 307V219L246 282L323 219V307" fill="none" stroke="#233C9C" stroke-width="27" stroke-linecap="round" stroke-linejoin="round"/><path d="M172 350H320" stroke="#77DCCB" stroke-width="12" stroke-linecap="round"/>'
# Android adaptive icon layers (108dp = 432px canvas, content kept inside the 66% safe zone)
cat > $OUT/android/ic_launcher_background.svg <<S
<svg xmlns="http://www.w3.org/2000/svg" width="432" height="432" viewBox="0 0 432 432"><defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#233C9C"/><stop offset="1" stop-color="#121E50"/></linearGradient></defs><rect width="432" height="432" fill="url(#bg)"/></svg>
S
cat > $OUT/android/ic_launcher_foreground.svg <<S
<svg xmlns="http://www.w3.org/2000/svg" width="432" height="432" viewBox="0 0 432 432"><g transform="translate(19.2 14.4) scale(.8)">$DOC</g></svg>
S
# Monochrome (themed icon): single-colour silhouette
cat > $OUT/android/ic_launcher_monochrome.svg <<S
<svg xmlns="http://www.w3.org/2000/svg" width="432" height="432" viewBox="0 0 432 432"><g transform="translate(19.2 14.4) scale(.8)"><path fill-rule="evenodd" fill="#000" d="M148 88H292L368 164V392Q368 416 344 416H148Q124 416 124 392V112Q124 88 148 88ZM169 307V219L246 282L323 219V307Z"/></g></svg>
S
# Android legacy/Play icons
for s in 48 72 96 144 192; do rsvg-convert -w $s -h $s $ICON -o $OUT/android/ic_launcher_$s.png; done
rsvg-convert -w 512 -h 512 $ICON -o $OUT/android/play_store_512.png
for l in background foreground monochrome; do rsvg-convert -w 432 -h 432 $OUT/android/ic_launcher_$l.svg -o $OUT/android/ic_launcher_$l.png; done
# MSIX / Store tile assets
for s in 44 50 71 150 256 310; do rsvg-convert -w $s -h $s $ICON -o $OUT/store/Square${s}x${s}Logo.png; done
rsvg-convert -w 310 -h 150 -b '#121E50' --keep-aspect-ratio brand/modocs-logo.svg -o /dev/null 2>/dev/null || true
convert -size 310x150 xc:'#F5F8FF' \( $OUT/store/Square150x150Logo.png -resize 130x130 \) -gravity center -composite $OUT/store/Wide310x150Logo.png
convert -size 1080x1080 xc:none \( <(rsvg-convert -w 1080 -h 1080 $ICON) \) -composite $OUT/store/StoreLogo_1080.png 2>/dev/null || rsvg-convert -w 1080 -h 1080 $ICON -o $OUT/store/StoreLogo_1080.png
# Web
for s in 16 32 180 192 512; do rsvg-convert -w $s -h $s $ICON -o $OUT/web/icon-$s.png; done
cp $ICON $OUT/web/favicon.svg
cp brand/modocs-icon.ico $OUT/web/favicon.ico
# Social preview 1200x630
rsvg-convert -w 900 brand/modocs-logo.svg -o $OUT/web/logo-900.png
convert -size 1200x630 xc:'#F5F8FF' $OUT/web/logo-900.png -gravity center -composite $OUT/web/social-preview.png
