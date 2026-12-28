// curveball: test of the WASAPI output (runtime/core/platform/audio_win32.c) against playback devices simulated here:
// no sound card needed, and devices can go away, come back and change while it plays. Built with llvm-mingw and run
// under Wine or Windows (run.sh). It includes the source, so its CoCreateInstance is the simulated one below.
#define COBJMACROS
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <audioclient.h>
#include <mmdeviceapi.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>

static HRESULT fake_create(REFCLSID c, LPUNKNOWN u, DWORD x, REFIID i, void **out);
#define CoCreateInstance fake_create
#include "../../runtime/core/platform/audio_win32.c"

void rt_log(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    printf("    log: ");
    vprintf(fmt, ap);
    putchar('\n');
    va_end(ap);
}

// ---- the simulated machine
#define FRAMES 960
static volatile LONG def_dev;        // the default device's number, 0: no device
static volatile LONG alive[8];       // device n is plugged in
static volatile LONG played[8];      // frames written to device n
static volatile LONG objects;        // COM objects not released yet
static IMMNotificationClient *notify;

typedef struct { void *vt; LONG refs; int dev; HANDLE ev; LARGE_INTEGER t0; LONGLONG written; float buf[FRAMES * 8]; } Obj;
static Obj *obj_new(void *vt, int dev) {
    Obj *o = calloc(1, sizeof *o);
    o->vt = vt, o->refs = 1, o->dev = dev;
    InterlockedIncrement(&objects);
    return o;
}
static ULONG STDMETHODCALLTYPE f_addref(void *t) { return (ULONG)InterlockedIncrement(&((Obj *)t)->refs); }
static ULONG STDMETHODCALLTYPE f_release(void *t) {
    LONG n = InterlockedDecrement(&((Obj *)t)->refs);
    if (!n) InterlockedDecrement(&objects), free(t);
    return (ULONG)n;
}
static HRESULT STDMETHODCALLTYPE f_qi(void *t, REFIID i, void **o) { (void)t, (void)i, *o = NULL; return E_NOINTERFACE; }

// IAudioRenderClient
static HRESULT STDMETHODCALLTYPE r_get(IAudioRenderClient *t, UINT32 n, BYTE **d) {
    Obj *o = (Obj *)t;
    if (!alive[o->dev]) return AUDCLNT_E_DEVICE_INVALIDATED;
    if (n > FRAMES) return AUDCLNT_E_BUFFER_TOO_LARGE;
    *d = (BYTE *)o->buf;
    return S_OK;
}
static Obj *client_of[8];
static HRESULT STDMETHODCALLTYPE r_rel(IAudioRenderClient *t, UINT32 n, DWORD f) {
    Obj *o = (Obj *)t;
    if (!(f & AUDCLNT_BUFFERFLAGS_SILENT)) InterlockedExchangeAdd(&played[o->dev], (LONG)n);
    if (client_of[o->dev]) client_of[o->dev]->written += n;
    return S_OK;
}
static IAudioRenderClientVtbl render_vt = {(void *)f_qi, (void *)f_addref, (void *)f_release, r_get, r_rel};

// IAudioClient
static HRESULT STDMETHODCALLTYPE c_init(IAudioClient *t, AUDCLNT_SHAREMODE m, DWORD f, REFERENCE_TIME b, REFERENCE_TIME p,
                                        const WAVEFORMATEX *w, LPCGUID g) {
    (void)t, (void)m, (void)f, (void)b, (void)p, (void)w, (void)g;
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE c_size(IAudioClient *t, UINT32 *n) { (void)t; *n = FRAMES; return S_OK; }
static HRESULT STDMETHODCALLTYPE c_pad(IAudioClient *t, UINT32 *n) {
    Obj *o = (Obj *)t;
    if (!alive[o->dev]) return AUDCLNT_E_DEVICE_INVALIDATED;
    LARGE_INTEGER now, hz;
    QueryPerformanceCounter(&now), QueryPerformanceFrequency(&hz);
    LONGLONG due = (now.QuadPart - o->t0.QuadPart) * 48000 / hz.QuadPart, left = o->written - due;
    if (left < 0) o->t0 = now, o->written = 0, left = 0;   // ran dry: the clock goes on from here
    *n = (UINT32)(left > FRAMES ? FRAMES : left);
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE c_period(IAudioClient *t, REFERENCE_TIME *d, REFERENCE_TIME *m) {
    (void)t;
    if (d) *d = 100000;
    if (m) *m = 100000;
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE c_start(IAudioClient *t) { QueryPerformanceCounter(&((Obj *)t)->t0); return S_OK; }
static HRESULT STDMETHODCALLTYPE c_stop(IAudioClient *t) { (void)t; return S_OK; }
static HRESULT STDMETHODCALLTYPE c_event(IAudioClient *t, HANDLE h) { ((Obj *)t)->ev = h; return S_OK; }
static HRESULT STDMETHODCALLTYPE c_service(IAudioClient *t, REFIID i, void **out) {
    (void)i;
    Obj *o = (Obj *)t;
    client_of[o->dev] = o;
    *out = obj_new(&render_vt, o->dev);
    return S_OK;
}
static IAudioClientVtbl client_vt = {
    .QueryInterface = (void *)f_qi, .AddRef = (void *)f_addref, .Release = (void *)f_release, .Initialize = c_init,
    .GetBufferSize = c_size, .GetCurrentPadding = c_pad, .GetDevicePeriod = c_period, .Start = c_start, .Stop = c_stop,
    .SetEventHandle = c_event, .GetService = c_service};

// IMMDevice
static HRESULT STDMETHODCALLTYPE d_activate(IMMDevice *t, REFIID i, DWORD x, PROPVARIANT *p, void **out) {
    (void)i, (void)x, (void)p;
    if (!alive[((Obj *)t)->dev]) return AUDCLNT_E_DEVICE_INVALIDATED;
    *out = obj_new(&client_vt, ((Obj *)t)->dev);
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE d_props(IMMDevice *t, DWORD a, IPropertyStore **p) { (void)t, (void)a, *p = NULL; return E_FAIL; }
static IMMDeviceVtbl device_vt = {.QueryInterface = (void *)f_qi, .AddRef = (void *)f_addref,
                                  .Release = (void *)f_release, .Activate = d_activate, .OpenPropertyStore = d_props};

// IMMDeviceEnumerator
static HRESULT STDMETHODCALLTYPE e_default(IMMDeviceEnumerator *t, EDataFlow f, ERole r, IMMDevice **out) {
    (void)t, (void)f, (void)r;
    LONG d = def_dev;
    if (!d) return *out = NULL, HRESULT_FROM_WIN32(ERROR_NOT_FOUND);
    *out = (IMMDevice *)obj_new(&device_vt, d);
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE e_reg(IMMDeviceEnumerator *t, IMMNotificationClient *n) { (void)t; notify = n; return S_OK; }
static HRESULT STDMETHODCALLTYPE e_unreg(IMMDeviceEnumerator *t, IMMNotificationClient *n) { (void)t, (void)n; notify = NULL; return S_OK; }
static IMMDeviceEnumeratorVtbl enum_vt = {
    .QueryInterface = (void *)f_qi, .AddRef = (void *)f_addref, .Release = (void *)f_release,
    .GetDefaultAudioEndpoint = e_default, .RegisterEndpointNotificationCallback = e_reg,
    .UnregisterEndpointNotificationCallback = e_unreg};
static HRESULT fake_create(REFCLSID c, LPUNKNOWN u, DWORD x, REFIID i, void **out) {
    (void)c, (void)u, (void)x, (void)i;
    *out = obj_new(&enum_vt, 0);
    return S_OK;
}

// The device's period event, while a device is there.
static DWORD WINAPI ticker(void *a) {
    (void)a;
    for (;;) {
        Sleep(10);
        LONG d = def_dev;
        for (int i = 1; i < 8; i++)
            if (alive[i] && client_of[i] && client_of[i]->ev) SetEvent(client_of[i]->ev);
        (void)d;
    }
}

static void set_default(int d) {
    InterlockedExchange(&def_dev, d);
    if (notify) notify->lpVtbl->OnDefaultDeviceChanged(notify, eRender, eConsole, d ? L"device" : NULL);
}
static void unplug(int d) {
    InterlockedExchange(&alive[d], 0);
    client_of[d] = NULL;
}

static volatile LONG pulled;   // frames the output took from the game
static void pull(void *u, float *out, uint32_t n) {
    (void)u;
    for (uint32_t i = 0; i < 2 * n; i++) out[i] = 0.25f;
    InterlockedExchangeAdd(&pulled, (LONG)n);
}

static int bad;
static void check(int ok, const char *what, LONG got) {
    printf("%s  %s (%ld)\n", ok ? "ok  " : "FAIL", what, got);
    bad += !ok;
}
// Frames in `ms` of time: near the 48 per ms a device takes?
static int realtime(LONG frames, int ms) { return frames > 48 * ms * 7 / 10 && frames < 48 * ms * 14 / 10; }

int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);
    CreateThread(NULL, 0, ticker, NULL, 0, NULL);
    int period = 0;
    char name[128] = "", err[160] = "";
    alive[1] = 1, def_dev = 1;
    AudioOut *o = audio_out_open(48000, 2, pull, NULL, &period, name, sizeof name, err, sizeof err);
    check(o != NULL, "opens the default device", period);
    if (!o) return 1;
    LONG a = pulled;
    Sleep(1000);
    check(realtime(pulled - a, 1000) && played[1] > 0, "plays at 48 kHz", pulled - a);

    unplug(1);   // headphones pulled out, no other device
    set_default(0);
    Sleep(200);
    a = pulled;
    Sleep(1000);
    check(realtime(pulled - a, 1000), "no device: the game's sound keeps its pace", pulled - a);

    alive[2] = 1;   // another device appears
    set_default(2);
    Sleep(1500);
    a = played[2];
    Sleep(1000);
    check(realtime(played[2] - a, 1000), "a device that appears gets the sound", played[2] - a);

    alive[3] = 1;   // the player picks another output in Windows, the old one stays there
    set_default(3);
    Sleep(500);
    a = played[3];
    LONG b = played[2];
    Sleep(1000);
    check(realtime(played[3] - a, 1000) && played[2] == b, "follows the default device", played[3] - a);

    unplug(3);   // gone and the default moves back to one that is there
    set_default(2);
    Sleep(500);
    a = played[2];
    Sleep(1000);
    check(realtime(played[2] - a, 1000), "falls back to the device that is left", played[2] - a);
    alive[5] = 1, def_dev = 5;   // gone without a notice from Windows: the stream's own error says so
    unplug(2);
    Sleep(1500);
    a = played[5];
    Sleep(1000);
    check(realtime(played[5] - a, 1000), "notices a dead stream by itself", played[5] - a);
    audio_out_close(o);
    check(objects == 0 && !notify, "releases every COM object", objects);

    def_dev = 0;   // started without any device
    o = audio_out_open(48000, 2, pull, NULL, &period, name, sizeof name, err, sizeof err);
    check(o != NULL, "starts without a device", 0);
    if (o) {
        a = pulled;
        Sleep(1000);
        check(realtime(pulled - a, 1000), "and keeps the pace", pulled - a);
        alive[4] = 1;
        set_default(4);
        Sleep(500);
        a = played[4];
        Sleep(1000);
        check(realtime(played[4] - a, 1000), "and plays once one is there", played[4] - a);
        audio_out_close(o);
    }
    printf(bad ? "audiotest: %d FAILED\n" : "audiotest: passed\n", bad);
    return bad != 0;
}
