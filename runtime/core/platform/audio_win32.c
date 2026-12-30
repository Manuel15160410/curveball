// Host audio output on WASAPI (audio_out.h). fastball, our own: it takes the place of the SDL3 audio stream in
// TotK Recomp's audio_mixer.c, so the runtime needs no SDL3.dll.
//
// One thread owns everything COM: it opens the default render endpoint in shared mode with an event-driven float32
// stream (WASAPI converts rate and format to the mix format: AUTOCONVERTPCM), fills the whole free part of the
// endpoint buffer from the pull callback on every period event, and releases the device when told to stop. COM stays
// on that thread, so callers never need an apartment.
//
// curveball: the device may go away or change while the game runs: headphones unplugged, a Bluetooth headset switched
// off, HDMI sound gone with the monitor, another output picked in Windows. A shared-mode stream dies with its endpoint
// and does not follow the default one, so the thread opened once and then wrote nothing for the rest of the run: no
// sound until the game was started again, and nothing pulled either, so audout.c never gave the game its buffers back.
// Now the thread opens the default device again when its stream fails or Windows names another default device, and looks
// once a second while there is none. In between it pulls at the stream's rate and drops the sound, so the game's audio
// keeps its pace. tools/audiotest covers it.
#define COBJMACROS
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <audioclient.h>
#include <mmdeviceapi.h>
#include <mmreg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "audio_out.h"
#include "host.h"

// The GUIDs are defined here rather than taken from uuid.lib, which does not carry all of them in every SDK.
static const GUID clsid_enumerator = {0xBCDE0395, 0xE52F, 0x467C, {0x8E, 0x3D, 0xC4, 0x57, 0x92, 0x91, 0x69, 0x2E}};
static const GUID iid_enumerator = {0xA95664D2, 0x9614, 0x4F35, {0xA7, 0x46, 0xDE, 0x8D, 0xB6, 0x36, 0x17, 0xE6}};
static const GUID iid_notify = {0x7991EEC9, 0x7E89, 0x4D85, {0x83, 0x90, 0x6C, 0x70, 0x3C, 0xEC, 0x60, 0xC0}};
static const GUID iid_unknown = {0x00000000, 0x0000, 0x0000, {0xC0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46}};
static const GUID iid_client = {0x1CB9AD4C, 0xDBFA, 0x4C32, {0xB1, 0x78, 0xC2, 0xF5, 0x68, 0xA7, 0x03, 0xB2}};
static const GUID iid_render = {0xF294ACFC, 0x3146, 0x4483, {0xA7, 0xBF, 0xAD, 0xDC, 0xA7, 0xC2, 0x60, 0xE2}};
static const GUID subtype_float = {0x00000003, 0x0000, 0x0010, {0x80, 0x00, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71}};
static const PROPERTYKEY key_friendly_name = {{0xA45C254E, 0xDF1C, 0x4EFD, {0x80, 0x20, 0x67, 0xD1, 0x46, 0xA8, 0x50, 0xE0}},
                                              14};

#define BUFFER_HNS 200000   // 20 ms endpoint buffer: the mixer's ring holds the rest of the queue
#define NO_DEVICE_MS 10     // without a device: how often the callback is pulled
#define RETRY_MS 1000       // and how often the default device is looked for
#define PULL_FRAMES 1024
#define MAX_CHANNELS 8

struct AudioOut {
    IMMNotificationClient notify;   // first: the callbacks get the AudioOut from it
    AudioPullFn pull;
    void *user;
    int rate, channels;
    HANDLE thread, ready, wake;
    volatile LONG stop, changed;   // changed: Windows named another default playback device
    int ok, period;        // set by the thread before `ready`
    char name[128], err[160];
};

static IMMDeviceEnumerator *enumerator(HRESULT *hr) {
    IMMDeviceEnumerator *en = NULL;
    *hr = CoCreateInstance(&clsid_enumerator, NULL, CLSCTX_ALL, &iid_enumerator, (void **)&en);
    return SUCCEEDED(*hr) ? en : NULL;
}

static IMMDevice *default_device(IMMDeviceEnumerator *en, HRESULT *hr) {
    IMMDevice *dev = NULL;
    *hr = IMMDeviceEnumerator_GetDefaultAudioEndpoint(en, eRender, eConsole, &dev);
    return SUCCEEDED(*hr) ? dev : NULL;
}

static void device_name(IMMDevice *dev, char *out, size_t n) {
    snprintf(out, n, "?");
    IPropertyStore *ps = NULL;
    if (FAILED(IMMDevice_OpenPropertyStore(dev, STGM_READ, &ps))) return;
    PROPVARIANT v;
    PropVariantInit(&v);
    if (SUCCEEDED(IPropertyStore_GetValue(ps, &key_friendly_name, &v)) && v.vt == VT_LPWSTR && v.pwszVal)
        WideCharToMultiByte(CP_UTF8, 0, v.pwszVal, -1, out, (int)n, NULL, NULL);
    PropVariantClear(&v);
    IPropertyStore_Release(ps);
}

int audio_out_default_channels(void) {
    HRESULT hr = CoInitializeEx(NULL, COINIT_MULTITHREADED);
    int com = SUCCEEDED(hr), n = 0;
    IMMDeviceEnumerator *en = enumerator(&hr);
    IMMDevice *dev = en ? default_device(en, &hr) : NULL;
    IAudioClient *client = NULL;
    WAVEFORMATEX *mix = NULL;
    if (dev && SUCCEEDED(IMMDevice_Activate(dev, &iid_client, CLSCTX_ALL, NULL, (void **)&client)) &&
        SUCCEEDED(IAudioClient_GetMixFormat(client, &mix)))
        n = mix->nChannels;
    if (mix) CoTaskMemFree(mix);
    if (client) IAudioClient_Release(client);
    if (dev) IMMDevice_Release(dev);
    if (en) IMMDeviceEnumerator_Release(en);
    if (com) CoUninitialize();
    return n;
}

// ---- IMMNotificationClient: Windows' notices about its audio devices, on a thread of its own. The object is part of the
// AudioOut, which outlives the registration, so its reference count stands still.
static HRESULT STDMETHODCALLTYPE n_query(IMMNotificationClient *t, REFIID iid, void **out) {
    int known = !memcmp(iid, &iid_notify, sizeof iid_notify) || !memcmp(iid, &iid_unknown, sizeof iid_unknown);
    *out = known ? t : NULL;
    return known ? S_OK : E_NOINTERFACE;
}
static ULONG STDMETHODCALLTYPE n_ref(IMMNotificationClient *t) { (void)t; return 1; }
static HRESULT STDMETHODCALLTYPE n_state(IMMNotificationClient *t, LPCWSTR id, DWORD state) {
    (void)t, (void)id, (void)state;
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE n_device(IMMNotificationClient *t, LPCWSTR id) { (void)t, (void)id; return S_OK; }
static HRESULT STDMETHODCALLTYPE n_default(IMMNotificationClient *t, EDataFlow flow, ERole role, LPCWSTR id) {
    (void)id;
    AudioOut *o = (AudioOut *)t;
    if (flow == eRender && role == eConsole) {
        InterlockedExchange(&o->changed, 1);
        SetEvent(o->wake);
    }
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE n_property(IMMNotificationClient *t, LPCWSTR id, const PROPERTYKEY key) {
    (void)t, (void)id, (void)key;
    return S_OK;
}
static IMMNotificationClientVtbl notify_vtbl = {n_query, n_ref, n_ref, n_state, n_device, n_device, n_default, n_property};

// ---- a stream on the default playback device
typedef struct {
    IMMDevice *dev;
    IAudioClient *client;
    IAudioRenderClient *render;
    UINT32 frames;   // the endpoint buffer's size
} Stream;

static void stream_close(Stream *s) {
    if (s->client) IAudioClient_Stop(s->client);
    if (s->render) IAudioRenderClient_Release(s->render);
    if (s->client) IAudioClient_Release(s->client);
    if (s->dev) IMMDevice_Release(s->dev);
    *s = (Stream){0};
}

// 1 when the default device plays; else *step and *hr say what failed, and nothing is left open.
static int stream_open(AudioOut *o, IMMDeviceEnumerator *en, Stream *s, const char **step, HRESULT *hr) {
    *s = (Stream){0};
    *step = "the default playback device";
    if (!(s->dev = default_device(en, hr))) goto fail;
    device_name(s->dev, o->name, sizeof o->name);
    *step = "IAudioClient";
    if (FAILED(*hr = IMMDevice_Activate(s->dev, &iid_client, CLSCTX_ALL, NULL, (void **)&s->client))) goto fail;

    WAVEFORMATEXTENSIBLE f = {0};
    f.Format.wFormatTag = WAVE_FORMAT_EXTENSIBLE;
    f.Format.nChannels = (WORD)o->channels;
    f.Format.nSamplesPerSec = (DWORD)o->rate;
    f.Format.wBitsPerSample = 32;
    f.Format.nBlockAlign = (WORD)(o->channels * 4);
    f.Format.nAvgBytesPerSec = (DWORD)o->rate * f.Format.nBlockAlign;
    f.Format.cbSize = sizeof f - sizeof f.Format;
    f.Samples.wValidBitsPerSample = 32;
    f.dwChannelMask = o->channels == 6 ? (SPEAKER_FRONT_LEFT | SPEAKER_FRONT_RIGHT | SPEAKER_FRONT_CENTER |
                                          SPEAKER_LOW_FREQUENCY | SPEAKER_BACK_LEFT | SPEAKER_BACK_RIGHT)
                                       : (SPEAKER_FRONT_LEFT | SPEAKER_FRONT_RIGHT);
    f.SubFormat = subtype_float;
    *step = "IAudioClient::Initialize";
    *hr = IAudioClient_Initialize(s->client, AUDCLNT_SHAREMODE_SHARED,
                                  AUDCLNT_STREAMFLAGS_EVENTCALLBACK | AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM |
                                      AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY,
                                  BUFFER_HNS, 0, &f.Format, NULL);
    if (FAILED(*hr)) goto fail;
    *step = "the endpoint buffer";
    if (FAILED(*hr = IAudioClient_SetEventHandle(s->client, o->wake))) goto fail;
    if (FAILED(*hr = IAudioClient_GetBufferSize(s->client, &s->frames))) goto fail;
    if (FAILED(*hr = IAudioClient_GetService(s->client, &iid_render, (void **)&s->render))) goto fail;
    REFERENCE_TIME period_hns = 0;
    if (FAILED(IAudioClient_GetDevicePeriod(s->client, &period_hns, NULL)) || period_hns <= 0) period_hns = 100000;
    o->period = (int)(period_hns * o->rate / 10000000);
    BYTE *data;
    *step = "the first fill";
    if (FAILED(*hr = IAudioRenderClient_GetBuffer(s->render, s->frames, &data))) goto fail;
    memset(data, 0, (size_t)s->frames * f.Format.nBlockAlign);
    IAudioRenderClient_ReleaseBuffer(s->render, s->frames, AUDCLNT_BUFFERFLAGS_SILENT);
    *step = "IAudioClient::Start";
    if (FAILED(*hr = IAudioClient_Start(s->client))) goto fail;
    return 1;
fail:
    stream_close(s);
    return 0;
}

// The free part of the endpoint buffer, filled from the callback; 0 when the stream is gone (the device went away).
static int stream_fill(AudioOut *o, Stream *s) {
    UINT32 pad = 0;
    if (FAILED(IAudioClient_GetCurrentPadding(s->client, &pad))) return 0;
    if (pad >= s->frames) return 1;
    BYTE *data;
    UINT32 n = s->frames - pad;
    if (FAILED(IAudioRenderClient_GetBuffer(s->render, n, &data))) return 0;
    o->pull(o->user, (float *)data, n);
    return SUCCEEDED(IAudioRenderClient_ReleaseBuffer(s->render, n, 0));
}

// Without a device: the frames that would have played since *last are pulled and dropped.
static void pull_silent(AudioOut *o, uint64_t *last) {
    static float drop[PULL_FRAMES * MAX_CHANNELS];   // written only
    uint64_t now = GetTickCount64(), ms = now - *last;
    *last = now;
    if (ms > 200) ms = 200;   // after a sleep of the PC: no burst
    for (uint32_t left = (uint32_t)(ms * (uint64_t)o->rate / 1000); left;) {
        uint32_t n = left < PULL_FRAMES ? left : PULL_FRAMES;
        o->pull(o->user, drop, n);
        left -= n;
    }
}

static DWORD WINAPI out_thread(void *p) {
    AudioOut *o = p;
    HRESULT hr = CoInitializeEx(NULL, COINIT_MULTITHREADED);
    int com = SUCCEEDED(hr), playing = 0;
    const char *step = "CoInitializeEx";
    IMMDeviceEnumerator *en = NULL;
    Stream s = {0};
    if (com) {
        step = "the audio device list";
        en = enumerator(&hr);
    }
    if (en) {
        o->ok = 1;   // with no device yet the output waits for one
        IMMDeviceEnumerator_RegisterEndpointNotificationCallback(en, &o->notify);
        playing = stream_open(o, en, &s, &step, &hr);
        if (!playing) snprintf(o->name, sizeof o->name, "none yet: %.60s failed (%#lx)", step, (unsigned long)hr);
        if (!o->period) o->period = o->rate / 100;
    } else snprintf(o->err, sizeof o->err, "%s failed (%#lx)", step, (unsigned long)hr);
    int ok = o->ok;
    SetEvent(o->ready);   // o may only be touched by this thread from here on, until audio_out_close joins it
    if (ok) {
        SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_TIME_CRITICAL);
        uint64_t last = GetTickCount64(), retry = last + RETRY_MS;
        while (!o->stop) {
            WaitForSingleObject(o->wake, playing ? 100 : NO_DEVICE_MS);
            if (o->stop) break;
            int changed = InterlockedExchange(&o->changed, 0) != 0;
            if (playing && (changed || !stream_fill(o, &s))) {
                rt_log("audio: %s", changed ? "Windows has another default playback device" : "the playback device is gone");
                stream_close(&s);
                playing = 0;
                last = GetTickCount64(), retry = last;   // another one may be there already
            }
            if (playing) continue;
            if (changed || GetTickCount64() >= retry) {
                playing = stream_open(o, en, &s, &step, &hr);
                retry = GetTickCount64() + RETRY_MS;
                if (playing) rt_log("audio: playing on '%s'", o->name);
            }
            if (!playing) pull_silent(o, &last);
        }
        stream_close(&s);
    }
    if (en) {
        if (ok) IMMDeviceEnumerator_UnregisterEndpointNotificationCallback(en, &o->notify);
        IMMDeviceEnumerator_Release(en);
    }
    if (com) CoUninitialize();
    return 0;
}

AudioOut *audio_out_open(int rate, int channels, AudioPullFn pull, void *user, int *period, char *name, size_t nname,
                         char *err, size_t nerr) {
    AudioOut *o = calloc(1, sizeof *o);
    if (!o) {
        snprintf(err, nerr, "out of memory");
        return NULL;
    }
    if (channels < 1 || channels > MAX_CHANNELS) {
        snprintf(err, nerr, "%d channels", channels);
        free(o);
        return NULL;
    }
    *o = (AudioOut){.notify.lpVtbl = &notify_vtbl, .pull = pull, .user = user, .rate = rate, .channels = channels};
    o->ready = CreateEventW(NULL, TRUE, FALSE, NULL);
    o->wake = CreateEventW(NULL, FALSE, FALSE, NULL);
    if (o->ready && o->wake) o->thread = CreateThread(NULL, 0, out_thread, o, 0, NULL);
    if (!o->thread) {
        snprintf(err, nerr, "cannot start the output thread");
    } else {
        WaitForSingleObject(o->ready, INFINITE);
        if (o->ok) {
            *period = o->period;
            snprintf(name, nname, "%s (WASAPI)", o->name);
            return o;
        }
        snprintf(err, nerr, "%s", o->err);
        WaitForSingleObject(o->thread, INFINITE);
        CloseHandle(o->thread);
    }
    if (o->ready) CloseHandle(o->ready);
    if (o->wake) CloseHandle(o->wake);
    free(o);
    return NULL;
}

void audio_out_close(AudioOut *o) {
    if (!o) return;
    InterlockedExchange(&o->stop, 1);
    SetEvent(o->wake);
    WaitForSingleObject(o->thread, INFINITE);
    CloseHandle(o->thread);
    CloseHandle(o->ready);
    CloseHandle(o->wake);
    free(o);
}
