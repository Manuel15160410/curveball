"""Minimal AES primitives for Switch container parsing: Windows CNG (bcrypt.dll) on Windows,
OpenSSL's EVP (libcrypto, through ctypes) on every other platform.

No third-party dependencies. Provides AES-128-ECB, AES-128-CTR and the Nintendo
variant of AES-128-XTS (big-endian sector tweak) used for NCA headers.
"""
import ctypes
import sys
import numpy as np


if sys.platform == "win32":
    import ctypes.wintypes as wt

    _bcrypt = ctypes.WinDLL("bcrypt.dll")
    _BCRYPT_ALG = ctypes.c_void_p

    def _check(status, what):
        if status != 0:
            raise OSError(f"{what} failed: NTSTATUS 0x{status & 0xFFFFFFFF:08X}")

    _alg = _BCRYPT_ALG()
    _check(_bcrypt.BCryptOpenAlgorithmProvider(ctypes.byref(_alg), ctypes.c_wchar_p("AES"), None, 0), "OpenAlg")
    _mode = ctypes.create_unicode_buffer("ChainingModeECB")
    _check(_bcrypt.BCryptSetProperty(_alg, ctypes.c_wchar_p("ChainingMode"), _mode,
                                     ctypes.sizeof(_mode), 0), "SetProperty")

    class AesEcb:
        def __init__(self, key: bytes):
            assert len(key) in (16, 32)
            self._h = ctypes.c_void_p()
            kb = ctypes.create_string_buffer(key, len(key))
            _check(_bcrypt.BCryptGenerateSymmetricKey(_alg, ctypes.byref(self._h), None, 0, kb, len(key), 0),
                   "GenerateKey")

        def _run(self, fn, data: bytes) -> bytes:
            assert len(data) % 16 == 0
            n = len(data)
            inp = ctypes.create_string_buffer(bytes(data), n)
            out = ctypes.create_string_buffer(n)
            res = wt.ULONG()
            _check(fn(self._h, inp, n, None, None, 0, out, n, ctypes.byref(res), 0), "Crypt")
            return out.raw[:n]

        def encrypt(self, data: bytes) -> bytes:
            return self._run(_bcrypt.BCryptEncrypt, data)

        def decrypt(self, data: bytes) -> bytes:
            return self._run(_bcrypt.BCryptDecrypt, data)

        def __del__(self):
            try:
                _bcrypt.BCryptDestroyKey(self._h)
            except Exception:
                pass
else:
    # curveball: the Linux setup extracts the player's NCAs too (installer/steps.py), so the AES primitive lives
    # here as well. OpenSSL's EVP behind the same bulk-ECB interface AesEcb has on Windows; libcrypto ships with
    # every distribution (libcrypto.so.3 on Ubuntu 22.04+, libcrypto.so.1.1 on older ones).
    _lib = None
    for _name in ("libcrypto.so.3", "libcrypto.so.1.1", "libcrypto.so"):
        try:
            _lib = ctypes.CDLL(_name)
            break
        except OSError:
            pass
    if _lib is None:
        raise ImportError("no OpenSSL libcrypto found: needed for the AES primitives of NCA extraction")

    _lib.EVP_CIPHER_CTX_new.restype = ctypes.c_void_p
    _lib.EVP_aes_128_ecb.restype = ctypes.c_void_p
    _lib.EVP_aes_256_ecb.restype = ctypes.c_void_p
    for _fn in ("EVP_EncryptInit_ex", "EVP_DecryptInit_ex"):
        getattr(_lib, _fn).argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p,
                                       ctypes.c_char_p]
    for _fn in ("EVP_EncryptUpdate", "EVP_DecryptUpdate"):
        getattr(_lib, _fn).argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_int),
                                       ctypes.c_char_p, ctypes.c_int]
    for _fn in ("EVP_EncryptFinal_ex", "EVP_DecryptFinal_ex"):
        getattr(_lib, _fn).argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_int)]
    _lib.EVP_CIPHER_CTX_set_padding.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _lib.EVP_CIPHER_CTX_free.argtypes = [ctypes.c_void_p]

    class AesEcb:
        def __init__(self, key: bytes):
            assert len(key) in (16, 32)
            self._key = key
            self._cipher = _lib.EVP_aes_128_ecb() if len(key) == 16 else _lib.EVP_aes_256_ecb()
            self._enc = _lib.EVP_CIPHER_CTX_new()
            self._dec = _lib.EVP_CIPHER_CTX_new()
            if not self._enc or not self._dec:
                raise MemoryError("EVP_CIPHER_CTX_new")
            # Padding off: the callers pass whole 16-byte blocks (ECB of counters and tweaks).
            _lib.EVP_CIPHER_CTX_set_padding(self._enc, 0)
            _lib.EVP_CIPHER_CTX_set_padding(self._dec, 0)
            self._freed = False

        def _run(self, decrypt: bool, data: bytes) -> bytes:
            assert len(data) % 16 == 0
            n = len(data)
            init = _lib.EVP_DecryptInit_ex if decrypt else _lib.EVP_EncryptInit_ex
            upd = _lib.EVP_DecryptUpdate if decrypt else _lib.EVP_EncryptUpdate
            fin = _lib.EVP_DecryptFinal_ex if decrypt else _lib.EVP_EncryptFinal_ex
            ctx = self._dec if decrypt else self._enc
            if not init(ctx, self._cipher, None, self._key, None):
                raise OSError("AES EVP init failed")
            out = ctypes.create_string_buffer(n)
            outl = ctypes.c_int()
            if not upd(ctx, out, ctypes.byref(outl), data, n):
                raise OSError("AES EVP update failed")
            # Padding is off and the input is whole blocks, so Final writes nothing; a scratch buffer keeps the
            # c_char_p argument type (a cast c_void_p there is a ctypes.ArgumentError).
            finl = ctypes.c_int()
            if not fin(ctx, ctypes.create_string_buffer(64), ctypes.byref(finl)):
                raise OSError("AES EVP final failed")
            return out.raw[:n]

        def encrypt(self, data: bytes) -> bytes:
            return self._run(False, data)

        def decrypt(self, data: bytes) -> bytes:
            return self._run(True, data)

        def __del__(self):
            if not getattr(self, "_freed", True):
                self._freed = True
                try:
                    _lib.EVP_CIPHER_CTX_free(self._enc)
                    _lib.EVP_CIPHER_CTX_free(self._dec)
                except Exception:
                    pass


def aes_ctr(key: bytes, iv_high8: bytes, offset: int, data: bytes) -> bytes:
    """AES-CTR as used in NCA sections: counter = iv_high8 || be64(offset >> 4)."""
    assert offset % 16 == 0
    n = len(data)
    nblocks = (n + 15) // 16
    start = offset >> 4
    ctrs = np.zeros((nblocks, 16), dtype=np.uint8)
    ctrs[:, :8] = np.frombuffer(iv_high8, dtype=np.uint8)
    idx = np.arange(start, start + nblocks, dtype=np.uint64)
    ctrs[:, 8:] = idx.astype(">u8").view(np.uint8).reshape(-1, 8)
    ks = np.frombuffer(AesEcb(key).encrypt(ctrs.tobytes()), dtype=np.uint8)[:n]
    return (np.frombuffer(data, dtype=np.uint8) ^ ks).tobytes()


def _gf_mul_x(t: np.ndarray) -> np.ndarray:
    # multiply 128-bit little-endian value by x in GF(2^128)
    v = int.from_bytes(t.tobytes(), "little")
    v <<= 1
    if v >> 128:
        v = (v & ((1 << 128) - 1)) ^ 0x87
    return np.frombuffer(v.to_bytes(16, "little"), dtype=np.uint8)


def aes_xts_nintendo_decrypt(key32: bytes, data: bytes, sector: int = 0, sector_size: int = 0x200) -> bytes:
    k1, k2 = AesEcb(key32[:16]), AesEcb(key32[16:])
    out = bytearray()
    for s in range(len(data) // sector_size):
        tweak = np.frombuffer(k2.encrypt((sector + s).to_bytes(16, "big")), dtype=np.uint8)
        chunk = np.frombuffer(data[s * sector_size:(s + 1) * sector_size], dtype=np.uint8).reshape(-1, 16)
        tw = np.empty_like(chunk)
        t = tweak.copy()
        for i in range(chunk.shape[0]):
            tw[i] = t
            t = _gf_mul_x(t)
        pt = np.frombuffer(k1.decrypt((chunk ^ tw).tobytes()), dtype=np.uint8).reshape(-1, 16) ^ tw
        out += pt.tobytes()
    return bytes(out)
