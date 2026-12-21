"""Windows virtual camera senders over shared memory (ctypes only, no third-party code).

1. Unity Capture filter (MIT, https://github.com/schellingb/UnityCapture). The installer registers it
   as "Ghosted Camera". The receiver (the filter, loaded inside the browser) creates the shared memory
   when an app opens the camera, so the sender connects lazily.
2. OBS Virtual Camera (needs OBS Studio installed). We create OBS's "OBSVirtualCamVideo" NV12 queue,
   exactly as OBS does when you press "Start Virtual Camera".
"""
from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

import cv2
import numpy as np

from ..i18n import tr
from . import DEVICE_NAME, Output, VirtualCamError

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.OpenFileMappingW.restype = wintypes.HANDLE
k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
k32.CreateFileMappingW.restype = wintypes.HANDLE
k32.CreateFileMappingW.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.LPCWSTR]
k32.MapViewOfFile.restype = ctypes.c_void_p
k32.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
k32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
k32.OpenMutexW.restype = wintypes.HANDLE
k32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
k32.CreateEventW.restype = wintypes.HANDLE
k32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
k32.OpenEventW.restype = wintypes.HANDLE
k32.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
k32.ReleaseMutex.argtypes = [wintypes.HANDLE]
k32.SetEvent.argtypes = [wintypes.HANDLE]
k32.CloseHandle.argtypes = [wintypes.HANDLE]
k32.VirtualQuery.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]

INVALID_HANDLE_VALUE = wintypes.HANDLE(-1).value
PAGE_READWRITE = 0x04
FILE_MAP_WRITE = 0x0002
FILE_MAP_READ = 0x0004
FILE_MAP_ALL_ACCESS = 0xF001F
SYNCHRONIZE = 0x00100000
MUTEX_MODIFY_STATE = 0x0001
EVENT_MODIFY_STATE = 0x0002

UNITY_NAMES = (DEVICE_NAME, "Unity Video Capture")
OBS_NAME = "OBS Virtual Camera"


def _dshow_devices() -> list[str]:
    try:
        from pygrabber.dshow_graph import FilterGraph

        return FilterGraph().get_input_devices()
    except Exception:  # noqa: BLE001
        return []


def _view(addr: int, size: int) -> np.ndarray:
    return np.ctypeslib.as_array((ctypes.c_uint8 * size).from_address(addr))


# ---------------------------------------------------------------------- Unity Capture
class UnityCaptureOutput(Output):
    HEADER = 32  # DWORD maxSize + 7 ints, then the pixel data
    FORMAT_UINT8, RESIZE_LINEAR, MIRROR_OFF, TIMEOUT_MS = 0, 1, 0, 1000

    def __init__(self, width: int, height: int, name: str) -> None:
        self.w, self.h = width, height
        self.device_name = name
        self.size = width * height * 4
        self.mutex = self.want = self.sent = self.mapping = None
        self.addr = 0
        self.buf: np.ndarray | None = None
        self.rgba = np.empty((height, width, 4), np.uint8)
        self.rgba[..., 3] = 255
        self._next_try = 0.0

    def _open(self) -> bool:
        """The filter creates the memory only while an app (Meet) uses the camera: try again each second."""
        if self.buf is not None:
            return True
        now = time.monotonic()
        if now < self._next_try:
            return False
        self._next_try = now + 1.0
        if not self.mutex:
            self.mutex = k32.OpenMutexW(SYNCHRONIZE | MUTEX_MODIFY_STATE, False, "UnityCapture_Mutx")
            if not self.mutex:
                return False
        if not self.want:
            self.want = k32.CreateEventW(None, False, False, "UnityCapture_Want")
        if not self.sent:
            self.sent = k32.OpenEventW(EVENT_MODIFY_STATE, False, "UnityCapture_Sent")
            if not self.sent:
                return False
        if not self.mapping:
            self.mapping = k32.OpenFileMappingW(FILE_MAP_WRITE, False, "UnityCapture_Data")
            if not self.mapping:
                return False
        addr = k32.MapViewOfFile(self.mapping, FILE_MAP_WRITE, 0, 0, 0)
        if not addr:
            return False
        self.addr = addr
        self.buf = _view(addr, self.HEADER + self.size)
        return True

    knows_receiver = True

    @property
    def connected(self) -> bool:
        return self.buf is not None

    def refresh(self) -> bool:
        # Our own handles keep the shared memory alive after the call ends: let go and look again.
        self.close()
        self._next_try = 0.0
        if self._open():
            return True
        self.close()
        return False

    def send(self, frame: np.ndarray) -> None:
        if not self._open():
            return
        hdr = np.frombuffer(self.buf, dtype=np.int32, count=8)
        if int(np.uint32(hdr[0])) < self.size:  # receiver's maxSize
            return
        # The filter outputs a DirectShow bitmap (bottom-up) and expects RGBA in that row order.
        cv2.cvtColor(frame[::-1], cv2.COLOR_BGR2RGBA, dst=self.rgba)
        k32.WaitForSingleObject(self.mutex, 0xFFFFFFFF)
        try:
            hdr[1:8] = (self.w, self.h, self.w, self.FORMAT_UINT8, self.RESIZE_LINEAR, self.MIRROR_OFF, self.TIMEOUT_MS)
            self.buf[self.HEADER:self.HEADER + self.size] = self.rgba.reshape(-1)
        finally:
            k32.ReleaseMutex(self.mutex)
        k32.SetEvent(self.sent)

    def close(self) -> None:
        if self.addr:
            k32.UnmapViewOfFile(self.addr)
            self.addr, self.buf = 0, None
        for h in (self.mapping, self.sent, self.want, self.mutex):
            if h:
                k32.CloseHandle(h)
        self.mutex = self.want = self.sent = self.mapping = None


def receiver_open() -> bool:
    """The filter's mutex exists only while some app has the camera open (and we hold no handle to it)."""
    h = k32.OpenMutexW(SYNCHRONIZE, False, "UnityCapture_Mutx")
    if not h:
        return False
    k32.CloseHandle(h)
    return True


# ---------------------------------------------------------------------- OBS Virtual Camera
class ObsOutput(Output):
    NAME = "OBSVirtualCamVideo"
    HEADER = 80  # struct queue_header
    FRAME_HEADER = 32
    STARTING, READY, STOPPING = 1, 2, 3

    def __init__(self, width: int, height: int, fps: int) -> None:
        self.device_name = OBS_NAME
        self.w, self.h = width, height
        frame = width * height * 3 // 2

        def align(x: int) -> int:
            return (x + 31) & ~31

        size = align(self.HEADER)
        self.offsets = []
        for _ in range(3):
            self.offsets.append(size)
            size = align(size + frame + self.FRAME_HEADER)
        existing = k32.OpenFileMappingW(FILE_MAP_READ, False, self.NAME)
        if existing:
            k32.CloseHandle(existing)
            raise VirtualCamError(tr("The OBS Virtual Camera is already in use (is OBS running its virtual camera?)."))
        self.mapping = k32.CreateFileMappingW(INVALID_HANDLE_VALUE, None, PAGE_READWRITE, 0, size, self.NAME)
        if not self.mapping:
            raise VirtualCamError(f"CreateFileMapping failed ({ctypes.get_last_error()})")
        self.addr = k32.MapViewOfFile(self.mapping, FILE_MAP_ALL_ACCESS, 0, 0, 0)
        if not self.addr:
            k32.CloseHandle(self.mapping)
            raise VirtualCamError(f"MapViewOfFile failed ({ctypes.get_last_error()})")
        self.buf = _view(self.addr, size)
        self.buf[: self.HEADER] = 0
        u32 = np.frombuffer(self.buf, dtype=np.uint32, count=self.HEADER // 4)
        self.u32 = u32
        # write_idx, read_idx, state, offsets[3], type, cx, cy, (pad), interval (u64), reserved[8]
        u32[2] = self.STARTING
        u32[3:6] = self.offsets
        u32[6] = 0  # SHARED_QUEUE_TYPE_VIDEO
        u32[7], u32[8] = width, height
        np.frombuffer(self.buf, dtype=np.uint64, count=1, offset=40)[0] = 10_000_000 // max(1, fps)
        self.frame = frame

    def send(self, frame: np.ndarray) -> None:
        h, w = self.h, self.w
        yuv = cv2.cvtColor(frame, cv2.COLOR_BGR2YUV_I420)  # Y, then U plane, then V plane
        inc = int(self.u32[0]) + 1
        self.u32[0] = inc
        off = self.offsets[inc % 3]
        np.frombuffer(self.buf, dtype=np.uint64, count=1, offset=off)[0] = time.perf_counter_ns()
        dst = self.buf[off + self.FRAME_HEADER: off + self.FRAME_HEADER + self.frame]
        dst[: w * h] = yuv[:h].reshape(-1)
        q = w * h // 4
        uv = dst[w * h:].reshape(-1, 2)  # NV12: interleaved U and V
        uv[:, 0] = yuv[h:].reshape(-1)[:q]
        uv[:, 1] = yuv[h:].reshape(-1)[q:]
        self.u32[1] = inc
        self.u32[2] = self.READY

    def close(self) -> None:
        if self.addr:
            self.u32[2] = self.STOPPING
            k32.UnmapViewOfFile(self.addr)
            self.addr = 0
            k32.CloseHandle(self.mapping)


# ---------------------------------------------------------------------- selection
def device_name() -> str:
    names = _dshow_devices()
    for n in UNITY_NAMES:
        if n in names:
            return n
    if OBS_NAME in names:
        return OBS_NAME
    return DEVICE_NAME


def open_output(width: int, height: int, fps: int) -> Output:
    names = _dshow_devices()
    for n in UNITY_NAMES:
        if n in names:
            return UnityCaptureOutput(width, height, n)
    if OBS_NAME in names or not names:
        return ObsOutput(width, height, fps)
    raise VirtualCamError(tr("No virtual camera driver found. Reinstall Ghosted or install OBS Studio."))
