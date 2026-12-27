// curveball: runs the file system probe of fs_host.c (mlb.exe --probe-fs: RomFS mount, saves, Commit with a crash at
// every step, cache storage) without the game, on a made-up RomFS (run.sh). The parts of the runtime it needs are
// stood in for here: host functions by a table, the account, the log.
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "fs.h"
#include "host.h"
#include "platform/platform.h"

unsigned rt_trace;
static RtConfig cfg;
const RtConfig *rt_config(void) { return &cfg; }
void account_uid(uint64_t out[2]) { out[0] = 0x1122334455667788ull, out[1] = 0x99aabbccddeeff00ull; }

static void vlog(const char *pre, const char *fmt, va_list ap) {
    fputs(pre, stderr), vfprintf(stderr, fmt, ap), fputc('\n', stderr);
}
void rt_log(const char *fmt, ...) { va_list ap; va_start(ap, fmt); vlog("[host] ", fmt, ap); va_end(ap); }
void rt_logf(const char *fmt, ...) { va_list ap; va_start(ap, fmt); vlog("", fmt, ap); va_end(ap); }
void rt_log_raw(const char *p, size_t n) { fwrite(p, 1, n, stderr); }
void rt_fatal(const char *fmt, ...) { va_list ap; va_start(ap, fmt); vlog("FATAL: ", fmt, ap); va_end(ap); exit(2); }

// the overrides fs_host.c links into its section, called by the number hostfn_register gave them
extern const RtHostEntry __start_totk_ovr[], __stop_totk_ovr[];
static GuestFn fns[256];
static int nfns;
GuestFn hostfn_override(const char *name) {
    for (const RtHostEntry *e = __start_totk_ovr; e < __stop_totk_ovr; e++)
        if (!strcmp(e->name, name)) return e->fn;
    return NULL;
}
uint64_t hostfn_register(const char *name, GuestFn fn) { (void)name; fns[nfns] = fn; return (uint64_t)++nfns; }
uint64_t rt_call(Cpu *c, uint64_t fn, int n, ...) {
    va_list ap;
    va_start(ap, n);
    for (int i = 0; i < n; i++) c->x[i] = va_arg(ap, uint64_t);
    va_end(ap);
    fns[fn - 1](c);
    return c->x[0];
}
uint64_t rt_original(Cpu *c) { (void)c; return 0; }
const char *ldr_describe(uint64_t a, char *buf, int n) { snprintf(buf, (size_t)n, "%#llx", (unsigned long long)a); return buf; }
void *mem_kernel_alloc(uint64_t size, uint64_t align) { (void)align; return calloc(1, size); }
void mem_kernel_free(void *p, uint64_t size) { (void)size; free(p); }
void mem_thaw(uint64_t a, uint64_t n) { (void)a, (void)n; }

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    cfg.romfs = argv[1];
    cfg.profile = "unused";
    return probe_fs();
}
