// curveball: the audio output service's queue (runtime/core/audout.c) against a made-up game and sound card, in simulated
// time. The game is MLB as a player's log shows it: 8 buffers of 256 frames, one mixed again whenever the service gives one
// back. Now and then its audio thread is late, as in a busy scene. How often does the sound card find nothing to play?
//   sh tools/audiotest/ringtest.sh
#include <stdarg.h>
#include <stdio.h>

#include "../../runtime/core/audout.c"

unsigned rt_trace;
void rt_log(const char *fmt, ...) { (void)fmt; }
const char *cushion;   // TOTK_AUDIO_PREFILL_MS
const char *cfg_get(const char *k) { return !strcmp(k, "TOTK_AUDIO_PREFILL_MS") ? cushion : NULL; }
double cfg_double(const char *k) { (void)k; return 100; }
unsigned cfg_version(void) { return 1; }
float audio_device_volume(void) { return 1; }
static uint64_t now_us;
uint64_t kern_now_ns(void) { return now_us * 1000; }
void kern_event_signal(uint32_t h) { (void)h; }
void kern_handle_close(uint32_t h) { (void)h; }
void *ipc_guest(uint64_t a, uint64_t n) { (void)n; return (void *)(uintptr_t)a; }
void ipc_out(IpcResponse *rs, const void *p, uint32_t n) { (void)rs, (void)p, (void)n; }
AudioOut *audio_out_open(int rate, int ch, AudioPullFn pull, void *user, int *period, char *name, size_t n, char *err, size_t ne) {
    (void)rate, (void)ch, (void)pull, (void)user, (void)err, (void)ne;
    *period = 480, snprintf(name, n, "test");
    return (AudioOut *)1;
}

enum { BUFFERS = 8, FRAMES = 256 };
static int16_t pcm[BUFFERS][FRAMES * 6];
static uint64_t rec[BUFFERS][5];

static void append(AudoutOut *o, int k) {
    for (int i = 0; i < FRAMES * 6; i++) pcm[k][i] = 8192;
    rec[k][1] = (uintptr_t)pcm[k], rec[k][2] = rec[k][3] = sizeof pcm[k];
    IpcRequest rq = {0};
    IpcResponse rs = {0};
    rq.na = 1, rq.a[0].addr = (uintptr_t)rec[k], rq.a[0].size = 0x28;
    out_append(o, &rq, &rs);
}
static int take(AudoutOut *o) {   // the index of a buffer the service gave back, -1 none
    uint64_t tag = 0;
    IpcRequest rq = {0};
    IpcResponse rs = {0};
    rq.nb = 1, rq.b[0].addr = (uintptr_t)&tag, rq.b[0].size = 8;
    out_released(o, &rq, &rs);
    for (int k = 0; k < BUFFERS; k++)
        if (tag == (uintptr_t)rec[k]) return k;
    return -1;
}

// 30 s; the game's thread is late by late_ms once a second and needs 2 ms to mix a buffer (5.3 ms of sound).
static void run(const char *ms, int late_ms, int64_t *dry, double *lost_ms, double *held_ms) {
    cushion = ms;
    memset(&out, 0, sizeof out);
    out.played = out.queued = 1;
    out_open();
    static AudoutOut o;
    memset(&o, 0, sizeof o);
    o.channels = 6, o.rate = AUDOUT_RATE, o.volume = 1, o.refs = 1;
    for (int k = 0; k < BUFFERS; k++) append(&o, k);
    out_start(&o);
    uint64_t game_at = 0;
    double held = 0;
    int pulls = 0;
    static float dst[480 * 2];
    for (now_us = 0; now_us < 30000000; now_us += 250) {
        if (now_us % 1000000 == 500000 && late_ms) game_at = now_us + (uint64_t)late_ms * 1000;
        if (now_us >= game_at) {
            int k = take(&o);
            if (k >= 0) append(&o, k), game_at = now_us + 2000;
        }
        if (now_us % 10000 == 0) {
            held += (double)(out.queued - out.played) * 1000 / AUDOUT_RATE, pulls++;
            audout_pull(NULL, dst, 480);
        }
    }
    *dry = out.underruns, *lost_ms = out.missing * 1000.0 / AUDOUT_RATE, *held_ms = held / pulls;
}

int main(void) {
    int failed = 0;
    printf("%-10s %-12s %-14s %-14s %s\n", "late", "setting", "ran dry", "sound lost", "queued on average");
    static const int late[] = {0, 30, 60, 70, 150};   // the default holds 43 + 40 ms less one device period: 73
    for (int i = 0; i < 5; i++)
        for (int j = 0; j < 3; j++) {
            const char *set = (const char *[]){"0", NULL, "200"}[j];
            int64_t dry;
            double lost, held;
            run(set, late[i], &dry, &lost, &held);
            printf("%3d ms     %-12s %4lld times     %7.1f ms     %5.1f ms\n", late[i], set ? set : "default", (long long)dry, lost, held);
            if (dry && (j == 2 || (j == 1 && late[i] <= 73))) failed++;
            if (j == 1 && held > 95) failed++;   // and does not delay the sound more than it says
        }
    printf("ringtest: %d failed\n", failed);
    return failed != 0;
}
