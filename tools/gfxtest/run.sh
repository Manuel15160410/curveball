#!/bin/sh
# Builds and runs gfxtest.c (Linux) against the runtime's sources, on the installed Vulkan device or lavapipe.
#   sh tools/gfxtest/run.sh
# Needs clang, lld, the Vulkan loader with its development files, a driver (mesa-vulkan-drivers has the software one),
# vulkan-validationlayers and tools/fetch_deps.py run once. Writes only below work/gfxtest. No game files are read: the
# headers normally generated from the game are stubbed when work/gen has none.
set -e
cd "$(dirname "$0")/../.."
OUT=work/gfxtest
mkdir -p "$OUT/obj" "$OUT/stub"
if [ ! -f work/gen/layout.h ]; then
    cat > "$OUT/stub/layout.h" <<'H'
#define MOD_MAIN_BASE 0x7001000000ull
#define MOD_MAIN_SIZE 0x100000ull
#define MOD_SDK_BASE 0x7002000000ull
#define MOD_SDK_SIZE 0x100000ull
#define MOD_RTLD_BASE 0x7003000000ull
#define MOD_RTLD_SIZE 0x100000ull
#define MOD_COUNT 3
#define MOD_LIST(X) X(main, MAIN) X(sdk, SDK) X(rtld, RTLD)
H
fi
if [ ! -f work/gen/prompt_icons.h ]; then
    cat > "$OUT/stub/prompt_icons.h" <<'H'
enum { PROMPT_BLOCKS = 1, PROMPT_RUNS = 1, PROMPT_PATCHES = 1, PROMPT_SETS = 1, PROMPT_SET_PATCHES = 1, PROMPT_TARGETS = 1 };
static const uint64_t prompt_target_hash[1] = {0};
static const uint16_t prompt_target_size[1] = {0};
static const uint8_t prompt_blocks[16] = {0};
static const uint16_t prompt_runs[1][4] = {{0, 0, 0, 0}};
static const uint16_t prompt_patches[1][3] = {{0, 0, 0}};
static const uint16_t prompt_sets[1][1] = {{0}};
H
fi
INC="-I runtime/mlb -I runtime/core -I runtime/gfx -I work/gen -I $OUT/stub -I work/deps/include -I work/deps/include/vma"
FLAGS="-O1 -g -fno-strict-aliasing -march=x86-64-v3 -w"
# every shared source but the window, main() and the file gfxtest.c includes
SRC=$(ls runtime/core/*.c runtime/core/platform/*.c runtime/mlb/*.c runtime/gfx/*.c runtime/gfx/*.cpp |
      grep -v -e _win.c -e win32.c -e audio_win32.c -e _sdl.c -e /mlb/main.c -e /vk_backend.c)
printf '%s\n' $SRC tools/gfxtest/gfxtest.c | xargs -P "$(nproc)" -I{} sh -c '
    o='"$OUT"'/obj/$(echo {} | tr / _).o
    [ "$o" -nt {} ] && [ -z "$(find runtime -name "*.h" -newer "$o" | head -1)" ] && [ {} != tools/gfxtest/gfxtest.c ] && exit 0
    case {} in *.cpp) clang++ -std=c++17 '"$FLAGS $INC"' -c {} -o "$o";; *) clang -std=gnu11 '"$FLAGS $INC"' -c {} -o "$o";; esac'
OBJS=$(printf '%s\n' $SRC tools/gfxtest/gfxtest.c | tr / _ | sed "s|^|$OUT/obj/|; s|\$|.o|")
# the game's code, SDL and the menu are not linked: nothing here calls them
clang++ -fuse-ld=lld $OBJS -o "$OUT/gfxtest" -Wl,--unresolved-symbols=ignore-all -Wl,-z,lazy -lvulkan -lm -lpthread -ldl
exec "$OUT/gfxtest" "$@"
