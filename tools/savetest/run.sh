#!/bin/sh
# curveball: builds and runs the save and file system probe without the game (savetest.c). Linux, needs clang and lld.
#   sh tools/savetest/run.sh
# Writes below work/savetest and a temporary profile it deletes.
set -e
cd "$(dirname "$0")/../.."
OUT=work/savetest
rm -rf "$OUT" && mkdir -p "$OUT/romfs"
i=0
while [ $i -lt 130 ]; do   # the made-up RomFS and its list: size, offset, path
    printf 'file %s of the test, %0*d\n' $i $((i * 7 + 1)) $i > "$OUT/romfs/F$i.BIN"
    printf '%s\t0\t/F%s.BIN\n' "$(wc -c < "$OUT/romfs/F$i.BIN" | tr -d ' ')" $i
    i=$((i + 1))
done > "$OUT/romfs_list.tsv"
echo x > "$OUT/romfs/CHANGELIST.TXT"   # the probe opens it for writing, which must be refused
: > "$OUT/romfs.complete"
clang -std=gnu11 -O1 -g -w -march=x86-64-v3 -fuse-ld=lld -Iruntime/core -Iruntime/mlb -Iruntime/gfx -Iwork/gen \
    -Iwork/deps/include -o "$OUT/savetest" tools/savetest/savetest.c runtime/core/fs_host.c runtime/mlb/game.c \
    runtime/core/platform/linux.c runtime/core/platform/common.c -Wl,--unresolved-symbols=ignore-all,-z,lazy -lm -lpthread -ldl
exec "$OUT/savetest" "$OUT/romfs"
