// Regression tests of the Vulkan back end without the game: hand-made NVN op streams go through the real replay
// (vk_backend.c, vk_exec*.c, vk_texture.c, vk_memory.c) on whatever Vulkan device there is, a software one (Mesa's
// lavapipe) included, and the results are read back with ReadTexels. Every test also fails on a validation error of
// its own. No window, no guest code. The shader tests need the translator. Run: tools/gfxtest/run.sh
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

// The queue's counters are file statics: vk_backend.c is compiled into this file (run.sh leaves its object out).
#include "../../runtime/gfx/vk_backend.c"
#include "gfx_wsys.h"
#include "cfg.h"
#include "nvn_tex.h"
#include "sha256.h"

// ---- no window
int wsys_open(void) { return 0; }
VkSurfaceKHR wsys_surface(VkInstance i) { (void)i; return VK_NULL_HANDLE; }
void wsys_client_size(int *w, int *h) { *w = *h = 0; }
int wsys_minimized(void) { return 1; }
void wsys_resize(int w, int h) { (void)w, (void)h; }
int gfx_window_vk_extensions(const char **out, int max) { (void)max; out[0] = "VK_KHR_surface"; return 1; }
int gfx_window_vk_presentable(VkInstance i, VkPhysicalDevice p, uint32_t f) { (void)i, (void)p, (void)f; return 1; }

// ---- what runtime/mlb/main.c and the build's module table provide. Log lines are shown with GFXTEST_LOG=1; validation
// errors and fatal ones always.
unsigned rt_trace;
static int fatal;   // rt_fatal is writing: everything from here on is shown
static void log_v(const char *fmt, va_list ap) {
    static int all = -1;
    if (all <= 0 && fatal) all = 1;
    if (all < 0) all = getenv("GFXTEST_LOG") != NULL;
    char b[4096];
    vsnprintf(b, sizeof b, fmt, ap);
    if (all || strstr(b, "vk validation error")) printf("    %s\n", b);
}
void rt_log(const char *fmt, ...) { va_list ap; va_start(ap, fmt), log_v(fmt, ap), va_end(ap); }
void rt_logf(const char *fmt, ...) { va_list ap; va_start(ap, fmt), log_v(fmt, ap), va_end(ap); }
void rt_vlogf(const char *fmt, va_list ap) { log_v(fmt, ap); }
void rt_log_raw(const char *p, size_t n) { fatal |= n >= 5 && !memcmp(p, "FATAL", 5); }
void rt_sha256(const void *p, size_t n, uint8_t out[32]) { sha256(p, n, out); }
static RtConfig config = {.exefs = "", .romfs = "", .profile = "work/gfxtest"};
const RtConfig *rt_config(void) { return &config; }
const int rt_game_version = 0;
const char rt_game_build[] = "test", rt_port_version[] = "test";
const RtLayoutEntry rt_layout[1];
const int rt_layout_count = 0;
const RtFileHash rt_exefs_sha256[1];
const int rt_exefs_sha256_count = 0;

// ---- op streams
static uint8_t stream[1 << 16] __attribute__((aligned(8)));
static size_t at;

static void op(uint32_t code, const void *payload, size_t n) {
    op_hdr h = {code, (uint32_t)((sizeof h + n + 7) & ~(size_t)7)};
    memcpy(stream + at, &h, sizeof h);
    if (n) memcpy(stream + at + sizeof h, payload, n);
    at += h.size;
}
static void begin(void) { memset(stream, 0, sizeof stream), at = 0, op(OP_BEGIN, NULL, 0); }
static void submit(void) {
    op(OP_END, NULL, 0);
    uint64_t handle = (uint64_t)(uintptr_t)stream;
    gfx_vulkan_backend.fence_wait(gfx_vulkan_backend.submit(&handle, 1), UINT64_MAX);
}

// ---- storage
static pool_t pool;
static uint8_t *heap;
static size_t heap_at;
#define HEAP (64u << 20)

static void *storage(size_t n) {
    void *p = heap + heap_at;
    heap_at += (n + 0xffff) & ~(size_t)0xffff;
    if (heap_at > HEAP) printf("gfxtest: heap too small\n"), exit(2);
    return p;
}

static tex_t tex_at(void *mem, int target, int format, uint32_t w, uint32_t h, uint32_t d, uint32_t levels) {
    static uint64_t serial;
    tex_t t = {.magic = NVN_TEX_MAGIC, .pool_flags = (uint16_t)pool.flags, .pool = &pool, .serial = ++serial};
    t.d = (nvn_texdesc){.target = target, .format = format, .width = w, .height = h, .depth = d, .levels = levels,
                        .swizzle_r = NVN_TEXTURE_SWIZZLE_R, .swizzle_g = NVN_TEXTURE_SWIZZLE_G,
                        .swizzle_b = NVN_TEXTURE_SWIZZLE_B, .swizzle_a = NVN_TEXTURE_SWIZZLE_A};
    nvn_tex_layout(&t.d, &t.L);
    t.mem = mem ? mem : storage(t.L.size);
    t.off = t.mem - pool.mem;
    return t;
}
static tex_t tex2d(int format, uint32_t w, uint32_t h, uint32_t levels) {
    return tex_at(NULL, NVN_TEXTURE_TARGET_2D, format, w, h, 1, levels);
}

static void fill(const tex_t *t, int level, int w, int h, int d, const void *px) {   // CPU data
    view_t v = {.set_levels = 1, .base_level = (uint8_t)level, .nlevels = 1};
    NVNcopyRegion r = {0, 0, 0, w, h, d};
    gfx_vulkan_backend.write_texels(t, &v, &r, px, 0, 0);
}
static void read_back(const tex_t *t, int level, int w, int h, int d, void *px) {
    view_t v = {.set_levels = 1, .base_level = (uint8_t)level, .nlevels = 1};
    NVNcopyRegion r = {0, 0, 0, w, h, d};
    gfx_vulkan_backend.read_texels(t, &v, &r, px, 0, 0);
}
static void rt_clear(const tex_t *t, const view_t *v, const float c[4]) {
    p_set_rt rt = {.n = 1, .color = {t}};
    if (v) rt.cview[0] = *v, rt.has_cview[0] = 1;
    op(OP_SET_RT, &rt, sizeof rt);
    p_clear_color cc = {0, 0xf, {c[0], c[1], c[2], c[3]}};
    op(OP_CLEAR_COLOR, &cc, sizeof cc);
}
static void copy(const tex_t *s, NVNcopyRegion sr, const tex_t *d, NVNcopyRegion dr, int flags) {
    p_copy_t2t c = {.src = s, .dst = d, .sr = sr, .dr = dr, .flags = flags};
    op(OP_COPY_T2T, &c, sizeof c);
}

// ---- the tests
static int failed;
static long errors0;
static const char *name;
static void start(const char *n) { name = n, errors0 = vk_validation_errors_total(); }
static void end(int ok) {
    vk_sync_finish();
    long e = vk_validation_errors_total() - errors0;
    printf("%-58s %s", name, ok && !e ? "ok\n" : "FAILED");
    if (!ok || e) printf(" (%s, %ld validation errors)\n", ok ? "content right" : "wrong content", e), failed++;
}
static int all(const uint8_t *p, size_t n, const uint8_t *want, size_t unit) {
    for (size_t i = 0; i < n; i++)
        if (abs((int)p[i] - (int)want[i % unit]) > 1) {
            printf("  %s: byte %zu is %02x, expected %02x\n", name, i, p[i], want[i % unit]);
            return 0;
        }
    return 1;
}

static uint8_t A[1 << 20], B_[1 << 20];
static void pattern(uint8_t *p, size_t n, unsigned seed) {
    for (size_t i = 0; i < n; i++) p[i] = (uint8_t)((i * 31 + (i >> 8) * 7 + seed) | 1);
}

static void clear_through_view(void) {   // an sRGB texture cleared through its linear view takes the value as it is
    start("colour clear through a linear view of an sRGB target");
    tex_t t = tex2d(NVN_FORMAT_RGBA8_SRGB, 64, 64, 1);
    view_t v = {.set_format = 1, .format = NVN_FORMAT_RGBA8};
    begin();
    rt_clear(&t, &v, (float[4]){0.5f, 0.25f, 0.0f, 1.0f});
    submit();
    read_back(&t, 0, 64, 64, 1, A);
    end(all(A, 64 * 64 * 4, (uint8_t[]){0x80, 0x40, 0x00, 0xff}, 4));
}

static void copy_blocks(void) {   // an encoder's block image copied into the compressed texture it is meant for
    start("copy of a 32-bit x4 block image into a BC7 texture");
    tex_t s = tex2d(NVN_FORMAT_RGBA32UI, 16, 16, 1), d = tex2d(NVN_FORMAT_BPTC_UNORM, 64, 64, 1);
    pattern(A, 16 * 16 * 16, 3);
    fill(&s, 0, 16, 16, 1, A);
    begin();
    copy(&s, (NVNcopyRegion){0, 0, 0, 16, 16, 1}, &d, (NVNcopyRegion){0, 0, 0, 64, 64, 1}, 0);
    submit();
    read_back(&d, 0, 64, 64, 1, B_);
    end(!memcmp(A, B_, 16 * 16 * 16));

    start("copy between the linear and sRGB forms of BC7");
    tex_t e = tex2d(NVN_FORMAT_BPTC_UNORM_SRGB, 64, 64, 1);
    begin();
    copy(&d, (NVNcopyRegion){0, 0, 0, 64, 64, 1}, &e, (NVNcopyRegion){0, 0, 0, 64, 64, 1}, 0);
    submit();
    memset(B_, 0, 4096);
    read_back(&e, 0, 64, 64, 1, B_);
    end(!memcmp(A, B_, 16 * 16 * 16));
}

static void copy_array_volume(void) {
    start("copy of a 2D array's layers into a 3D texture");
    tex_t s = tex_at(NULL, NVN_TEXTURE_TARGET_2D_ARRAY, NVN_FORMAT_RGBA8, 16, 16, 4, 1);
    tex_t d = tex_at(NULL, NVN_TEXTURE_TARGET_3D, NVN_FORMAT_RGBA8, 16, 16, 4, 1);
    pattern(A, 16 * 16 * 4 * 4, 5);
    fill(&s, 0, 16, 16, 4, A);
    begin();
    copy(&s, (NVNcopyRegion){0, 0, 0, 16, 16, 4}, &d, (NVNcopyRegion){0, 0, 0, 16, 16, 4}, 0);
    submit();
    read_back(&d, 0, 16, 16, 4, B_);
    end(!memcmp(A, B_, 16 * 16 * 4 * 4));

    start("copy whose destination has fewer layers than the source");
    tex_t f = tex_at(NULL, NVN_TEXTURE_TARGET_2D_ARRAY, NVN_FORMAT_RGBA8, 16, 16, 2, 1);
    begin();
    copy(&s, (NVNcopyRegion){0, 0, 0, 16, 16, 4}, &f, (NVNcopyRegion){0, 0, 0, 16, 16, 1}, 0);
    submit();
    read_back(&f, 0, 16, 16, 2, B_);
    end(!memcmp(A, B_, 16 * 16 * 4 * 2));   // the layers it has
}

static void copy_integer_linear(void) {
    start("scaled copy of an integer texture with the linear flag");
    tex_t s = tex2d(NVN_FORMAT_RGBA8UI, 16, 16, 1), d = tex2d(NVN_FORMAT_RGBA8UI, 32, 32, 1);
    memset(A, 0x37, 16 * 16 * 4);
    fill(&s, 0, 16, 16, 1, A);
    begin();
    copy(&s, (NVNcopyRegion){0, 0, 0, 16, 16, 1}, &d, (NVNcopyRegion){0, 0, 0, 32, 32, 1}, NVN_COPY_FLAGS_LINEAR_FILTER_BIT);
    submit();
    read_back(&d, 0, 32, 32, 1, B_);
    // a device that cannot blit integers (lavapipe) leaves the copy out: then only the validation counts
    VkFormatProperties fp;
    vkGetPhysicalDeviceFormatProperties(vk_ctx()->phys, VK_FORMAT_R8G8B8A8_UINT, &fp);
    end(!(fp.optimalTilingFeatures & VK_FORMAT_FEATURE_BLIT_SRC_BIT) || all(B_, 32 * 32 * 4, (uint8_t[]){0x37}, 1));
}

static void alias_bc_overwritten(void) {
    // a BC7 texture filled from its block image, then a larger render target over the same storage: the BC7 image is
    // bound again and its old content must go
    start("BC7 texture whose storage a render target took over");
    tex_t bc = tex2d(NVN_FORMAT_BPTC_UNORM, 64, 64, 1);
    storage(512 * 512 * 4);
    tex_t blk = tex_at(bc.mem, NVN_TEXTURE_TARGET_2D, NVN_FORMAT_RGBA32UI, 16, 16, 1, 1);
    tex_t big = tex_at(bc.mem, NVN_TEXTURE_TARGET_2D, NVN_FORMAT_RGBA8, 512, 256, 1, 1);
    tex_t out = tex2d(NVN_FORMAT_RGBA32UI, 16, 16, 1), src = tex2d(NVN_FORMAT_RGBA32UI, 16, 16, 1);
    pattern(A, 16 * 16 * 16, 9);
    fill(&src, 0, 16, 16, 1, A);
    begin();
    copy(&src, (NVNcopyRegion){0, 0, 0, 16, 16, 1}, &blk, (NVNcopyRegion){0, 0, 0, 16, 16, 1}, 0);
    copy(&bc, (NVNcopyRegion){0, 0, 0, 64, 64, 1}, &out, (NVNcopyRegion){0, 0, 0, 16, 16, 1}, 0);   // bc takes blk's blocks
    submit();
    begin();
    rt_clear(&big, NULL, (float[4]){1, 1, 1, 1});
    submit();
    begin();
    copy(&bc, (NVNcopyRegion){0, 0, 0, 64, 64, 1}, &out, (NVNcopyRegion){0, 0, 0, 16, 16, 1}, 0);
    submit();
    read_back(&out, 0, 16, 16, 1, B_);
    end(all(B_, 16 * 16 * 16, (uint8_t[]){0}, 1));
}

static void alias_partial_levels(void) {
    // a mipmapped texture made over a one-level image the GPU wrote: level 0 is that image, the others are the storage's
    start("mip levels an alias source does not have");
    tex_t m = tex2d(NVN_FORMAT_BPTC_UNORM, 256, 256, 4);
    tex_t blk = tex_at(m.mem, NVN_TEXTURE_TARGET_2D, NVN_FORMAT_RGBA32UI, 64, 64, 1, 1);
    uint64_t off1 = nvn_tex_level_offset(&m.d, 1);
    memset(m.mem + off1, 0x5a, m.L.size - off1);
    gfx_vulkan_backend.guest_written((uintptr_t)m.mem, m.L.size);
    tex_t src = tex2d(NVN_FORMAT_RGBA32UI, 64, 64, 1), out = tex2d(NVN_FORMAT_RGBA32UI, 32, 32, 1);
    pattern(A, 64 * 64 * 16, 11);
    fill(&src, 0, 64, 64, 1, A);
    begin();
    copy(&src, (NVNcopyRegion){0, 0, 0, 64, 64, 1}, &blk, (NVNcopyRegion){0, 0, 0, 64, 64, 1}, 0);
    p_copy_t2t c = {.src = &m, .dst = &out, .has_sv = 1, .sv = {.set_levels = 1, .base_level = 1, .nlevels = 1},
                    .sr = {0, 0, 0, 128, 128, 1}, .dr = {0, 0, 0, 32, 32, 1}};
    op(OP_COPY_T2T, &c, sizeof c);
    submit();
    read_back(&out, 0, 32, 32, 1, B_);
    end(all(B_, 32 * 32 * 16, (uint8_t[]){0x5a}, 1));
}

static void depth_stencil(void) {
    start("whole clear and copy of a depth-stencil texture");
    tex_t s = tex2d(NVN_FORMAT_DEPTH24_STENCIL8, 64, 64, 1), d = tex2d(NVN_FORMAT_DEPTH24_STENCIL8, 64, 64, 1);
    begin();
    p_clear_tex c = {.tex = &s, .r = {0, 0, 0, 64, 64, 1}, .mask = 0xf};
    c.c.f[0] = 0.75f, c.c.u[1] = 0x42;
    op(OP_CLEAR_TEX, &c, sizeof c);
    copy(&s, (NVNcopyRegion){0, 0, 0, 64, 64, 1}, &d, (NVNcopyRegion){0, 0, 0, 64, 64, 1}, 0);
    submit();
    // ReadTexels has no packed depth-stencil: the destination image's planes are read directly
    const VkTexImage *im = vk_texture_get(&d);
    VkBuffer b;
    VmaAllocation a;
    VkCommandBuffer cb = vk_upload_begin();
    const uint8_t *map = vk_staging(64 * 64 * 5, &b, &a);
    VkBufferImageCopy rg[2] = {{.imageSubresource = {VK_IMAGE_ASPECT_DEPTH_BIT, 0, 0, 1}, .imageExtent = {64, 64, 1}},
                               {.bufferOffset = 64 * 64 * 4, .imageSubresource = {VK_IMAGE_ASPECT_STENCIL_BIT, 0, 0, 1},
                                .imageExtent = {64, 64, 1}}};
    vkCmdCopyImageToBuffer(cb, im->image, VK_IMAGE_LAYOUT_GENERAL, b, 2, rg);
    vk_upload_end();
    vk_upload_flush(1);
    float z;
    memcpy(&z, map, 4);
    int ok = z == 0.75f && map[64 * 64 * 4] == 0x42;
    if (!ok) printf("  depth %g stencil %#x\n", z, map[64 * 64 * 4]);
    vmaDestroyBuffer(vk_ctx()->vma, b, a);
    end(ok);
}

static void frame_bound(void) {   // texture releases must not count as presents handled
    start("replay queue: releases do not loosen the frame bound");
    tex_t t = tex2d(NVN_FORMAT_RGBA8, 16, 16, 1);
    for (int i = 0; i < 5; i++) gfx_vulkan_backend.texture_release(&t);
    replay_drain(DR_FINISH);
    if (r_presents_done != r_presents_queued)
        printf("  presents handled %llu, queued %llu\n", (unsigned long long)r_presents_done, (unsigned long long)r_presents_queued);
    end(r_presents_done == r_presents_queued);
}

// ---- shaders: a few lines of Maxwell code go through the real translator (work/xlate, tools/build_xlate.py) and the real
// back end. Each writes one texel per invocation into a 32x1 image. Without the translator these tests are left out.
#ifndef NVN_STAGE_CS
#define NVN_STAGE_CS NVN_SHADER_STAGE_COMPUTE
#endif
#define INS_S2R_X(d) (0xF0C8ull << 48 | 33ull << 20 | 7ull << 16 | (d))                                     // S2R d, TID.X
#define INS_AND(d, a, i) (0x3847ull << 48 | (uint64_t)(i) << 20 | 7ull << 16 | (a) << 8 | (d))              // LOP.AND d, a, i
#define INS_SHL(d, a, i) (0x3848ull << 48 | (uint64_t)(i) << 20 | 7ull << 16 | (a) << 8 | (d))              // SHL d, a, i
#define INS_LDC2(d, a, o) (0xEF94ull << 48 | 2ull << 36 | (uint64_t)(o) << 20 | 7ull << 16 | (a) << 8 | (d))   // LDC d, c2[a + o]
#define INS_MOVI(d, v) (0x0100ull << 48 | (uint64_t)(v) << 20 | 7ull << 16 | 0xfull << 12 | (d))            // MOV32I d, v
#define INS_MOV(d, a) (0x5C98ull << 48 | 0xfull << 39 | (uint64_t)(a) << 20 | 7ull << 16 | (d))             // MOV d, a
#define INS_TEXB(d, a, b, dim) (0xDEB8ull << 48 | 1ull << 37 | 0xfull << 31 | (uint64_t)(dim) << 28 | (uint64_t)(b) << 20 | \
                                7ull << 16 | (a) << 8 | (d))                                                // TEX.B.LZ d, a, b
#define INS_SUST(s, a) (0xEB28ull << 48 | 0x48ull << 36 | 3ull << 33 | 0xfull << 20 | 7ull << 16 | (a) << 8 | (s))   // SUST.P.2D.RGBA image 0
#define INS_EXIT (0xE300ull << 48 | 7ull << 16 | 0xf)
#define INS_NOP (0x50B0ull << 48 | 7ull << 16)
enum { DIM_2D = 2, DIM_CUBE = 6 };

// Invocation i samples the texture of handle-table entry i & 3 (c2 0x168 + 8 (i & 3)), as MLB's crowd picks each
// spectator's texture, in the middle of the texture (of face +X for a cube), and stores it at (i, 0).
static const prog_t *table_shader(int dim) {
    static uint8_t mem[2][0x880 + 32 * 8];
    static prog_t prog[2];
    int k = dim == DIM_CUBE;
    uint8_t *ctl = mem[k];
    uint64_t *code = (uint64_t *)(void *)(mem[k] + 0x880);
    uint32_t half = 0x3f000000u, x = dim == DIM_CUBE ? 0x3f800000u : half, y = dim == DIM_CUBE ? 0 : half;
    const uint64_t ins[] = {INS_S2R_X(0),   INS_AND(1, 0, 3), INS_SHL(1, 1, 3),  INS_LDC2(2, 1, 0x168),
                            INS_MOVI(4, x), INS_MOVI(5, y),   INS_MOVI(6, 0),    INS_TEXB(8, 4, 2, dim),
                            INS_MOV(12, 0), INS_MOVI(13, 0),  INS_SUST(8, 12),   INS_EXIT};
    uint32_t n = 0;
    for (size_t i = 0; i < sizeof ins / 8; i++) {
        if (!(n & 3)) code[n++] = 0x001F8000FC0007E0ull;   // a scheduling word before every three instructions
        code[n++] = ins[i];
    }
    while (n & 3) code[n++] = INS_NOP;
    uint32_t len = n * 8, stage = NVN_STAGE_CS, local[3] = {32, 1, 1};
    memcpy(ctl + 0x700, &len, 4), memcpy(ctl + 0x704, &len, 4), memcpy(ctl + 0x714, &stage, 4), memcpy(ctl + 0x748, local, 12);
    prog[k] = (prog_t){.nstage = 1, .serial = 0x7000u + (unsigned)k};
    prog[k].sd[0].data = (uintptr_t)code, prog[k].sd[0].control = ctl;
    return &prog[k];
}

static tex_t out_image(void) {
    tex_t t = tex2d(NVN_FORMAT_RGBA8, 32, 1, 1);
    t.d.flags = NVN_TEXTURE_FLAGS_IMAGE;
    return t;
}
static void run_table(const prog_t *p, const int tex[4], const tex_t *out) {
    enum { OUT_ID = 90, SAMP_ID = 5 };
    samp_par sp = {.lod_max = 1000.0f};
    gfx_vulkan_backend.sampler_register(SAMP_ID, &sp);
    gfx_vulkan_backend.texture_register(OUT_ID, out, NULL);
    begin();
    p_bind_program bp = {p, 1 << NVN_STAGE_CS};
    op(OP_BIND_PROGRAM, &bp, sizeof bp);
    p_bind_handles t = {.stage = NVN_STAGE_CS, .first = 0, .n = 4}, im = {.stage = NVN_STAGE_CS, .first = 0, .n = 1};
    for (int i = 0; i < 4; i++) t.h[i] = tex[i] ? (uint64_t)tex[i] | (uint64_t)SAMP_ID << 20 : 0;
    im.h[0] = OUT_ID;
    op(OP_BIND_TEX, &t, sizeof t), op(OP_BIND_IMG, &im, sizeof im);
    p_dispatch d = {1, 1, 1, 0};
    op(OP_DISPATCH, &d, sizeof d);
    submit();
}

static void shader_tests(void) {
    if (access("work/xlate/totk_xlate", X_OK)) {
        printf("shader tests: left out, no translator (tools/build_xlate.py)\n");
        return;
    }
    static const uint8_t col[4][4] = {{0xff, 0, 0, 0xff}, {0, 0xff, 0, 0xff}, {0, 0, 0xff, 0xff}, {0xff, 0xff, 0, 0xff}};
    tex_t t[4], out = out_image();
    int id[4];
    for (int i = 0; i < 4; i++) {
        t[i] = tex2d(NVN_FORMAT_RGBA8, 4, 4, 1);
        for (int k = 0; k < 16; k++) memcpy(A + 4 * k, col[i], 4);
        fill(&t[i], 0, 4, 4, 1, A);
        gfx_vulkan_backend.texture_register(id[i] = 40 + i, &t[i], NULL);
    }
    start("each invocation its own texture of a table (the crowd)");
    run_table(table_shader(DIM_2D), id, &out);
    read_back(&out, 0, 32, 1, 1, B_);
    end(all(B_, 32 * 4, &col[0][0], 16));

    // MLB binds its 1x1 white 2D texture where the stadium's shaders sample a cube (0x161e01000, at every stadium load)
    start("1x1 2D textures bound where a shader samples a cube");
    static const uint8_t one[4][4] = {{0xff, 0xff, 0xff, 0xff}, {0x80, 0x40, 0x20, 0xff}, {0xff, 0xff, 0xff, 0xff}, {0, 0, 0, 0xff}};
    tex_t u[4], out2 = out_image();
    for (int i = 0; i < 4; i++) {
        u[i] = tex2d(NVN_FORMAT_RGBA8, 1, 1, 1);
        fill(&u[i], 0, 1, 1, 1, one[i]);
        gfx_vulkan_backend.texture_register(id[i] = 50 + i, &u[i], NULL);
    }
    run_table(table_shader(DIM_CUBE), id, &out2);
    read_back(&out2, 0, 32, 1, 1, B_);
    end(all(B_, 32 * 4, &one[0][0], 16));

    // the same in a pool the CPU has no access to: the game writes such textures with WriteTexels, and only the image has them
    start("the same, in a pool without CPU access");
    static pool_t gpu;
    gpu = (pool_t){.flags = NVN_MEMORY_POOL_FLAGS_CPU_NO_ACCESS | NVN_MEMORY_POOL_FLAGS_GPU_CACHED, .size = 1u << 20};
    gpu.mem = mmap((void *)0x1010000000ull, gpu.size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    gfx_vulkan_backend.pool_init(&gpu);
    tex_t w[4], out4 = out_image();
    for (int i = 0; i < 4; i++) {
        w[i] = tex_at(gpu.mem + i * 0x10000, NVN_TEXTURE_TARGET_2D, NVN_FORMAT_RGBA8, 1, 1, 1, 1);
        w[i].pool = &gpu, w[i].pool_flags = (uint16_t)gpu.flags, w[i].off = i * 0x10000;
        fill(&w[i], 0, 1, 1, 1, one[i]);
        gfx_vulkan_backend.texture_register(id[i] = 60 + i, &w[i], NULL);
    }
    run_table(table_shader(DIM_CUBE), id, &out4);
    read_back(&out4, 0, 32, 1, 1, B_);
    end(all(B_, 32 * 4, &one[0][0], 16));

    start("... and no old colour once the GPU cleared one of them");
    begin();
    rt_clear(&w[0], NULL, (float[4]){0, 1, 0, 1});
    submit();
    run_table(table_shader(DIM_CUBE), id, &out4);
    read_back(&out4, 0, 4, 1, 1, B_);
    end(all(B_, 4, (uint8_t[]){0}, 1) && all(B_ + 4, 12, one[1], 12));

    start("empty entries of a texture table read as zero");
    tex_t out3 = out_image();
    run_table(table_shader(DIM_2D), (int[4]){0, 0, 0, 0}, &out3);
    memset(B_, 0xee, 32 * 4);
    read_back(&out3, 0, 32, 1, 1, B_);
    end(all(B_, 32 * 4, (uint8_t[]){0}, 1));
}

int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);
    cfg_set("VK_VALIDATION", "1"), cfg_set("REPLAY_ASYNC", "1");
    cfg_set("XLATE", "work/xlate/totk_xlate"), cfg_set("SHADER_CACHE", "work/gfxtest/shader-cache");
    // a low address, as the guest's: the page tables of vk_memory.c cover 2^39 bytes
    heap = mmap((void *)0x1000000000ull, HEAP, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    if (heap == MAP_FAILED) return perror("mmap"), 2;
    if (!vk_init()) return printf("gfxtest: no usable Vulkan device\n"), 2;
    if (!vk_ctx()->validation) return printf("gfxtest: the Khronos validation layer is not installed\n"), 2;
    pool = (pool_t){.flags = NVN_MEMORY_POOL_FLAGS_CPU_UNCACHED | NVN_MEMORY_POOL_FLAGS_GPU_CACHED, .mem = heap, .size = HEAP};
    if (!gfx_vulkan_backend.pool_init(&pool)) return printf("gfxtest: pool\n"), 2;
    clear_through_view();
    copy_blocks();
    copy_array_volume();
    copy_integer_linear();
    alias_bc_overwritten();
    alias_partial_levels();
    depth_stencil();
    frame_bound();
    shader_tests();
    printf("gfxtest: %d failed\n", failed);
    fflush(stdout);
    _Exit(failed != 0);
}
