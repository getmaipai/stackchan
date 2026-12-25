#!/usr/bin/env bash
# Intent: draw the real face (LVGL and the unit's own face classes) into memory on this Mac, so a look can be judged and tested
# without flashing the unit. render < script.txt writes PNGs (commands: style, emotion, speak, advance, snap, tile, sheet, count).
# MAIPAI_RENDER_SRC=<render_fx.cc> builds the version that also draws overlays, screen effects and the speech bubble (patches TA01 to TA04).
# MAIPAI_RENDER_DEFS='-DBUILTIN_TEXT_FONT=font_noto_sans_basic_20_4' with the font's C file in MAIPAI_RENDER_CFILES draws the subtitles in the unit's own font.
# MAIPAI_RENDER_HOOKS=<hooks_banner.cc> MAIPAI_RENDER_EXTRA=<firmware/main/hal/maipai_banner.cc> adds the banner row (patch N01) and its commands (bpost, bsession, bflag, bcaps, bclear, bshift).
# Usage: MAIPAI_FW_TREE=<a built firmware tree: its firmware/ folder with managed_components and build-bench/config> bash build.sh [OUTDIR]
# Placement: Mac that holds a firmware tree (development only). Upstream: none.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
FW="${MAIPAI_FW_TREE:?set MAIPAI_FW_TREE to the firmware folder of a built tree, for example ~/esp/stackchan-rebuild/main-ref/firmware}"
OUT="${1:-$HERE/build}"
mkdir -p "$OUT/obj/lv" "$OUT/inc"
if [ -n "${MAIPAI_RENDER_SDKCONFIG:-}" ]; then
  cp "$MAIPAI_RENDER_SDKCONFIG" "$OUT/inc/sdkconfig.h"
else
  cp "$FW/build-bench/config/sdkconfig.h" "$OUT/inc/sdkconfig.h" 2>/dev/null || cp "$FW/build/config/sdkconfig.h" "$OUT/inc/sdkconfig.h" 2>/dev/null || cp "$FW/build-devcapture/config/sdkconfig.h" "$OUT/inc/sdkconfig.h"
fi
L="$FW/managed_components/lvgl__lvgl"
S="$FW/main/stackchan/avatar/skins/default"; H="$FW/main/hal"
U="$FW/components/smooth_ui_toolkit/src"
CFLAGS=(-O1 -ffp-contract=off -w -I"$OUT/inc" -I"$HERE/stub" -I"$L" -I"$L/src" -DESP_PLATFORM=1 -DLV_CONF_SKIP=1)
if [ ! -f "$OUT/lvgl.a" ]; then
  OBJS=()
  while IFS= read -r f; do
    o="$OUT/obj/lv/$(echo "${f#$L/}" | tr '/' '_').o"
    [ -f "$o" ] || nice -n 15 clang "${CFLAGS[@]}" -c "$f" -o "$o"
    OBJS+=("$o")
  done < <(find "$L/src" -name '*.c')
  rm -f "$OUT/lvgl.a"; ar rcs "$OUT/lvgl.a" "${OBJS[@]}"
fi
CXXFLAGS=(-std=gnu++20 -O1 -ffp-contract=off -w -I"$OUT/inc" -I"$HERE" -I"$HERE/stub" -I"$L" -I"$L/src" -DESP_PLATFORM=1 -DMAIPAI_HOST_RENDER=1 -DMD_HOST_SWITCH=1 -DLV_CONF_SKIP=1 -I"$U" -I"$U/lvgl" -I"$U/.." -I"$FW/main" -I"$H")
CXXFLAGS+=($MAIPAI_RENDER_DEFS)
KITREAL_SOURCES=()
if [ "${MAIPAI_RENDER_KITREAL:-0}" = "1" ]; then
  CXXFLAGS+=(-DMAIPAI_KITREAL=1 -DCONFIG_MAIPAI_ASSET_STORE=1 -DCONFIG_MAIPAI_PICTURE_FACES=1 -DCONFIG_MAIPAI_FACE_CONFIG=1)
  KITREAL_SOURCES=("$HERE/kit_real.cc" "$HERE/kit_real_stubs.cc" "$H/maipai_kitface.cc")
fi
BIGEYE_SOURCES=()   # the live Big eyes drawer (patch SF244), which maipai_kitface.cc calls (patch SF246); unused code is harmless to the other programs
[ -f "$H/maipai_bigeye_draw.cc" ] && BIGEYE_SOURCES=("$H/maipai_bigeye_draw.cc")
OBJS=()
for f in "${MAIPAI_RENDER_SRC:-$HERE/render.cc}" "${MAIPAI_RENDER_HOOKS:-$HERE/hooks_new.cc}" $MAIPAI_RENDER_EXTRA "${KITREAL_SOURCES[@]}" "${BIGEYE_SOURCES[@]}" "$S/default.cpp" "$S/speech_bubble.cpp" "$H/maipai_facefx.cc" "$HERE/mumble_stub.cc"; do
  o="$OUT/obj/$(basename "$f").o"; nice -n 15 clang++ "${CXXFLAGS[@]}" -c "$f" -o "$o"; OBJS+=("$o")
done
for f in $MAIPAI_RENDER_CFILES; do o="$OUT/obj/$(basename "$f").o"; nice -n 15 clang "${CFLAGS[@]}" -c "$f" -o "$o"; OBJS+=("$o"); done
o="$OUT/obj/arrow.o"; nice -n 15 clang "${CFLAGS[@]}" -c "$S/assets/default_bubble_arrow.c" -o "$o"; OBJS+=("$o")
# A tree whose lvgl uses the unit's custom allocator (patch SF292) has no lv_free_core in lvgl.a: add the plain host one.
if ! nm "$OUT/lvgl.a" 2>/dev/null | grep -q ' T _lv_free_core'; then
  o="$OUT/obj/lv_mem_host.o"; nice -n 15 clang "${CFLAGS[@]}" -c "$HERE/stub/lv_mem_host.c" -o "$o"; OBJS+=("$o"); ar rcs "$OUT/lvgl.a" "$o"
fi
nice -n 15 clang++ "${OBJS[@]}" "$OUT/lvgl.a" -o "$OUT/render" -lz
echo "built $OUT/render"
