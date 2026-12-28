// curveball: a report in mlb.log when the game stops drawing (freeze.c).
#pragma once
#include <stdint.h>

#include "cfg.h"

extern volatile uint64_t gfx_last_present_ns;   // kern_now_ns of the game's last present, 0 before the first
void freeze_watch_start(void);                  // boot.c, before the guest starts
void gfx_freeze_log(void);                      // vk_backend.c: the replay queue, the present thread, the timeline
