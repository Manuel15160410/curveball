#!/bin/sh
# curveball: builds and runs ringtest.c (Linux, needs clang and lld). No sound card, no game files.
set -e
cd "$(dirname "$0")/../.."
mkdir -p work/audiotest
clang -std=gnu11 -O1 -g -w -march=x86-64-v3 -fuse-ld=lld -Iruntime/core -Iruntime/mlb -Iruntime/gfx -Iwork/deps/include \
    -o work/audiotest/ringtest tools/audiotest/ringtest.c runtime/core/platform/linux.c runtime/core/platform/common.c \
    -Wl,--unresolved-symbols=ignore-all,-z,lazy -lm -lpthread -ldl
exec work/audiotest/ringtest
