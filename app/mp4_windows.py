"""H.264 MP4 writer for Windows with the system's own encoder (Media Foundation, ctypes only).

OpenCV can also write H.264 through Media Foundation, but it fixes the bitrate at about 27 Mbps
for 720p (200 MB per minute) and can't open paths with accents.
"""
from __future__ import annotations

import ctypes
import uuid
from ctypes import wintypes
from pathlib import Path

import cv2
import numpy as np

ole32 = ctypes.WinDLL("ole32")
MF_VERSION = 0x00020070
TICKS = 10_000_000  # 100 ns units per second

# Vtable positions of the methods used.
RELEASE = 2
SET_UINT32, SET_UINT64, SET_GUID = 21, 22, 24  # IMFAttributes
SET_TIME, SET_DURATION, ADD_BUFFER = 36, 38, 42  # IMFSample
LOCK, UNLOCK, SET_LENGTH = 3, 4, 6  # IMFMediaBuffer
ADD_STREAM, SET_INPUT, BEGIN, WRITE, FINALIZE = 3, 4, 5, 6, 11  # IMFSinkWriter

u32, u64, i64, ptr = ctypes.c_uint32, ctypes.c_uint64, ctypes.c_int64, ctypes.c_void_p


def _guid(text: str) -> ctypes.Array:
    return ctypes.create_string_buffer(uuid.UUID(text).bytes_le, 16)


def _fourcc(code: bytes) -> ctypes.Array:
    return _guid(f"{int.from_bytes(code, 'little'):08x}-0000-0010-8000-00aa00389b71")


MAJOR_TYPE = _guid("48eba18e-f8c9-4687-bf11-0a74c9f96a8f")
SUBTYPE = _guid("f7e34c9a-42e8-4714-b74b-cb29d72c35e5")
AVG_BITRATE = _guid("20332624-fb0d-4d9e-bd0d-cbf6786c102e")
INTERLACE_MODE = _guid("e2724bb8-e676-4806-b4b2-a8d6efb44ccd")
FRAME_SIZE = _guid("1652c33d-d6b2-4012-b834-72030849a37d")
FRAME_RATE = _guid("c459a2e8-3d2c-4e44-b132-fee5156c7bb0")
PIXEL_ASPECT = _guid("c6376a1e-8d0a-4027-be45-6d9a0ad39bb6")
VIDEO, H264, NV12 = _fourcc(b"vids"), _fourcc(b"H264"), _fourcc(b"NV12")

# BGR → YCbCr, BT.709 limited range (what players assume for HD).
BT709 = np.float32([[0.0620, 0.6142, 0.1826, 16], [0.4392, -0.3386, -0.1006, 128], [-0.0403, -0.3989, 0.4392, 128]])


def _call(obj: ptr, index: int, *args: tuple) -> None:
    """obj->vtable[index](args); args are (ctype, value) pairs. Raises OSError if it fails."""
    table = ctypes.cast(ctypes.cast(obj, ctypes.POINTER(ptr))[0], ctypes.POINTER(ptr))
    fn = ctypes.WINFUNCTYPE(ctypes.HRESULT, ptr, *(t for t, _ in args))(table[index])
    fn(obj, *(v for _, v in args))


def _release(obj: ptr) -> None:
    if obj:
        table = ctypes.cast(ctypes.cast(obj, ctypes.POINTER(ptr))[0], ctypes.POINTER(ptr))
        ctypes.WINFUNCTYPE(u32, ptr)(table[RELEASE])(obj)


class Mp4Writer:
    """write() takes BGR frames of a fixed, even size. Create, use and close it in the same thread."""

    def __init__(self, path: Path, size: tuple[int, int], fps: int, bitrate: int = 6_000_000) -> None:
        self.w, self.h = size
        self.fps = fps
        self.n = 0
        self.writer = ptr()
        self.plat = ctypes.OleDLL("mfplat")  # missing on Windows "N" editions without the Media Feature Pack
        self.rw = ctypes.OleDLL("mfreadwrite")
        self._com = ole32.CoInitializeEx(None, 0) >= 0
        self.plat.MFStartup(MF_VERSION, 0)
        out, inp = ptr(), ptr()
        try:
            self.rw.MFCreateSinkWriterFromURL(ctypes.c_wchar_p(str(path)), None, None, ctypes.byref(self.writer))
            out = self._media_type(H264)
            _call(out, SET_UINT32, (ptr, ctypes.addressof(AVG_BITRATE)), (u32, bitrate))
            index = u32()
            _call(self.writer, ADD_STREAM, (ptr, out), (ptr, ctypes.addressof(index)))
            self.index = index.value
            inp = self._media_type(NV12)
            _call(self.writer, SET_INPUT, (u32, self.index), (ptr, inp), (ptr, None))
            _call(self.writer, BEGIN)
        except OSError:
            self._free()
            raise
        finally:
            _release(out)
            _release(inp)

    def _media_type(self, subtype: ctypes.Array) -> ptr:
        t = ptr()
        self.plat.MFCreateMediaType(ctypes.byref(t))
        for key, value in ((MAJOR_TYPE, VIDEO), (SUBTYPE, subtype)):
            _call(t, SET_GUID, (ptr, ctypes.addressof(key)), (ptr, ctypes.addressof(value)))
        for key, a, b in ((FRAME_SIZE, self.w, self.h), (FRAME_RATE, self.fps, 1), (PIXEL_ASPECT, 1, 1)):
            _call(t, SET_UINT64, (ptr, ctypes.addressof(key)), (u64, a << 32 | b))
        _call(t, SET_UINT32, (ptr, ctypes.addressof(INTERLACE_MODE)), (u32, 2))  # progressive
        return t

    def write(self, frame: np.ndarray) -> None:
        w, h = self.w, self.h
        yuv = cv2.transform(frame, BT709)
        uv = cv2.resize(yuv[..., 1:], (w // 2, h // 2), interpolation=cv2.INTER_AREA)
        size = w * h * 3 // 2
        buf, sample = ptr(), ptr()
        try:
            self.plat.MFCreateMemoryBuffer(u32(size), ctypes.byref(buf))
            data = ptr()
            _call(buf, LOCK, (ptr, ctypes.addressof(data)), (ptr, None), (ptr, None))
            dst = np.ctypeslib.as_array((ctypes.c_uint8 * size).from_address(data.value))
            dst[: w * h] = yuv[..., 0].reshape(-1)
            dst[w * h :] = uv.reshape(-1)
            _call(buf, UNLOCK)
            _call(buf, SET_LENGTH, (u32, size))
            self.plat.MFCreateSample(ctypes.byref(sample))
            _call(sample, ADD_BUFFER, (ptr, buf))
            start = self.n * TICKS // self.fps
            _call(sample, SET_TIME, (i64, start))
            _call(sample, SET_DURATION, (i64, (self.n + 1) * TICKS // self.fps - start))
            _call(self.writer, WRITE, (u32, self.index), (ptr, sample))
            self.n += 1
        finally:
            _release(sample)
            _release(buf)

    def close(self) -> None:
        try:
            _call(self.writer, FINALIZE)
        finally:
            self._free()

    def _free(self) -> None:
        _release(self.writer)
        self.writer = ptr()
        self.plat.MFShutdown()
        if self._com:
            ole32.CoUninitialize()
