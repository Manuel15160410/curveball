#!/bin/sh
# curveball: builds and runs the test of the WASAPI output (audiotest.c). Needs llvm-mingw (CC, or in
# work/toolchain/mingw) and, on Linux, Wine. sh tools/audiotest/run.sh
set -e
cd "$(dirname "$0")/../.."
CC=${CC:-work/toolchain/mingw/bin/x86_64-w64-mingw32-clang}
mkdir -p work/audiotest
"$CC" -std=gnu11 -O1 -g -Wall -Iruntime/core -o work/audiotest/audiotest.exe tools/audiotest/audiotest.c -lole32
if [ -n "$OS" ]; then exec work/audiotest/audiotest.exe; fi
# a clean environment: Wine 9 on Ubuntu 24.04 aborted at start with this container's own
W=$PWD/work/audiotest/wine
mkdir -p "$W/home"
exec env -i PATH="$PATH" HOME="$W/home" WINEPREFIX="$W/prefix" LANG=C.UTF-8 WINEDEBUG=-all WINEDLLOVERRIDES="mscoree,mshtml=" \
    "${WINE:-$(command -v wine64 || command -v wine)}" work/audiotest/audiotest.exe
