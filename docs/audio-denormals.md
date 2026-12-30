# Denormal floats in the sound mixer

Set `audio_ftz` in `tools/data/patches-1.0.20.txt` (`MLB_AUDIO_FTZ`, on by default). Game 1.0.15 does not have it yet:
its address has not been checked against that version.

## What a player's log showed (0.1.2+2419e62, game 1.0.20)
- The sound card ran dry for seconds at a time (up to 12 s of silence between two lines), at 58 fps.
- The game froze for 178 s, then went on. The GPU and the replay queue were idle. The main thread waited for the lock
  `0x7004898018`. Thread `0x1040` (priority 37), in the same lock call, was ready but had no core. Thread `0x103d` (priority
  36, `f_7001b46910`, the sound output thread) was running, inside a reverb (`f_7001b7f060` -> `f_7001b76d60`).

## Cause
The reverb's filters feed their output back. When the input goes quiet, the state decays into denormal floats and rounding
keeps it there. The game leaves FPCR.FZ clear, which costs little on the console's CPU; x86 needs a slow path per operation.

`f_7001b68800`, lifted by this repository's generator, 256 frames of 4 channels, one stage:

| input | FZ off | FZ on |
| --- | --- | --- |
| signal | 0.99 us | 0.99 us |
| silence after a signal | 15.20 us (state stuck at -1.26e-44) | 0.99 us |

## In play, with the patch
The same player, PC and game version, two sessions with a build of this branch (`audio_ftz on` in both logs):

| | before | session 1 | session 2 |
| --- | --- | --- | --- |
| length | - | 2 h 16 min | 2 h 52 min |
| freezes | 1 (178 s) | 0 | 0 |
| sound card ran dry | up to 12 s in one log line | 9 ms in all | 5 ms in all, at start |

## What is not proven
The log does not record the filters' values, so denormals in that very freeze are inferred from the thread, the function,
the measurement and the two sessions above. The freeze was occasional and only one PC has been tried. A NaN in the filter
state is slow too, and FZ does not help there.
