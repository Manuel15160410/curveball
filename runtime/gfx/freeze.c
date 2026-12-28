// curveball: what the game was waiting for when it stopped drawing (freeze.h).
//
// Two players sent logs of "the game loses the focus and freezes" (2026-12-16 and 2026-12-23). In one the graphics card
// had failed first and the error message took the focus. In the other the frames simply end (4200 was logged, 4800
// never, in the 99 s the log goes on), between the Road to the Show home and an Alt+Tab, and nothing says which thread
// stopped or why: no error, no waiting line, and a player cannot be asked for a memory dump of a frozen game.
//
// So a host thread looks at the frame counter every 2 s. After MLB_FREEZE_REPORT seconds (10) without a new frame it writes, once per
// freeze: the replay queue and the GPU's timeline, every game thread with what it waits on, and the call chain of every
// host thread (Windows). While frames come it costs two loads every 2 s and touches nothing the game uses. A long load
// without a frame gets the same lines, then one that says the frames are back.
#include <stdlib.h>

#include "freeze.h"
#include "gfx.h"
#include "host.h"
#include "platform/platform.h"
#include "prof.h"

#define POLL_MS 2000

volatile uint64_t gfx_last_present_ns;

static int freeze_seconds(void) {   // MLB_FREEZE_REPORT=<seconds>, 0: off
    const char *e = cfg_value("FREEZE_REPORT");
    return atoi(e);
}

static void freeze_main(void *arg) {
    const uint64_t limit = (uint64_t)(uintptr_t)arg * 1000;
    plat_thread_priority(PLAT_PRIO_BELOW_NORMAL);
    uint64_t frames = 0, since = plat_now_ms(), last = since;
    int told = 0;
    for (;;) {
        plat_sleep_ms(limit < 2 * POLL_MS ? (uint32_t)(limit / 2) : POLL_MS);
        uint64_t now = plat_now_ms(), f = gfx_stats().frames;
        if (rt_dying) return;   // an error message is on the screen: the log already says what happened
        if (now - last > limit) since = now;   // the PC slept, or this thread did not run
        last = now;
        if (f != frames) {
            if (told) rt_log("freeze: frames again after %.0f s (frame %llu)", (now - since) / 1e3, (unsigned long long)f);
            frames = f, since = now, told = 0;
            continue;
        }
        if (!f || told || now - since < limit) continue;
        told = 1;
        rt_log("freeze: no new frame for %.0f s, after frame %llu; the window %s the focus. What every thread is doing:",
               (now - since) / 1e3, (unsigned long long)f, gfx_window_focused() ? "has" : "does not have");
        gfx_freeze_log();
        kern_freeze_log();
        prof_stacks_log();   // last: the only part that stops threads (each for a moment)
        rt_log("freeze: end of the report");
    }
}

void freeze_watch_start(void) {
    int s = freeze_seconds();
    if (s > 0 && !plat_thread_spawn(freeze_main, (void *)(uintptr_t)s, "freeze watch", 0))
        rt_log("freeze: cannot start the watch thread");
}
