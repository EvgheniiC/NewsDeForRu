"""Read-only host snapshot for the staff moderation page.

``GET /health`` stays a process liveness check. Disk, memory, load, and uptime
describe the machine, so they are collected only for moderators.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from app.schemas.host_metrics import (
    HostDiskStatus,
    HostLoadStatus,
    HostMemoryStatus,
    HostStatusResponse,
)

# Highlight in the moderation UI before the disk or RAM is actually exhausted.
DISK_FREE_WARN_BELOW: float = 0.15
MEMORY_AVAILABLE_WARN_BELOW: float = 0.10

_MEMINFO_PATH: Path = Path("/proc/meminfo")
_UPTIME_PATH: Path = Path("/proc/uptime")
_KIBIBYTE: int = 1024


def resolve_disk_path(configured: str) -> str:
    """Use the process drive on Windows when the setting is the Linux root.

    Local development runs on Windows, where ``/`` is not a volume. Production
    on Linux keeps ``/``, which is the disk Docker and Postgres share on a VPS.
    """
    if sys.platform == "win32" and configured == "/":
        anchor: str = Path.cwd().anchor
        if anchor:
            return anchor
    return configured


def build_disk_status(
    path: str,
    *,
    total_bytes: int,
    used_bytes: int,
    free_bytes: int,
) -> HostDiskStatus | None:
    if total_bytes <= 0 or free_bytes < 0 or used_bytes < 0:
        return None
    free_ratio: float = free_bytes / total_bytes
    return HostDiskStatus(
        path=path,
        total_bytes=total_bytes,
        used_bytes=used_bytes,
        free_bytes=free_bytes,
        low_space=free_ratio < DISK_FREE_WARN_BELOW,
    )


def build_memory_status(*, total_bytes: int, available_bytes: int) -> HostMemoryStatus | None:
    if total_bytes <= 0 or available_bytes < 0:
        return None
    available_ratio: float = available_bytes / total_bytes
    return HostMemoryStatus(
        total_bytes=total_bytes,
        available_bytes=available_bytes,
        low_memory=available_ratio < MEMORY_AVAILABLE_WARN_BELOW,
    )


def parse_meminfo(text: str) -> tuple[int, int] | None:
    """Return ``(total_bytes, available_bytes)`` from Linux ``/proc/meminfo``."""
    total_kib: int | None = None
    available_kib: int | None = None
    for line in text.splitlines():
        key, separator, raw_value = line.partition(":")
        if separator != ":":
            continue
        if key == "MemTotal":
            total_kib = _leading_int(raw_value)
        elif key == "MemAvailable":
            available_kib = _leading_int(raw_value)
    if total_kib is None or available_kib is None:
        return None
    return total_kib * _KIBIBYTE, available_kib * _KIBIBYTE


def read_disk(path: str) -> HostDiskStatus | None:
    try:
        usage = shutil.disk_usage(path)
    except OSError:
        return None
    return build_disk_status(
        path,
        total_bytes=int(usage.total),
        used_bytes=int(usage.used),
        free_bytes=int(usage.free),
    )


def read_memory() -> HostMemoryStatus | None:
    parsed: tuple[int, int] | None = _read_linux_memory()
    if parsed is None and sys.platform == "win32":
        parsed = _read_windows_memory()
    if parsed is None:
        return None
    total_bytes, available_bytes = parsed
    return build_memory_status(total_bytes=total_bytes, available_bytes=available_bytes)


def read_load() -> HostLoadStatus | None:
    getloadavg = getattr(os, "getloadavg", None)
    if getloadavg is None:
        return None
    try:
        one, five, fifteen = getloadavg()
    except OSError:
        return None
    return HostLoadStatus(load_1m=float(one), load_5m=float(five), load_15m=float(fifteen))


def read_uptime_seconds() -> int | None:
    linux_uptime: float | None = _read_linux_uptime_seconds()
    if linux_uptime is not None:
        return int(linux_uptime)
    if sys.platform != "win32":
        return None
    windows_uptime: float | None = _read_windows_uptime_seconds()
    if windows_uptime is None:
        return None
    return int(windows_uptime)


def collect_host_status(disk_path: str) -> HostStatusResponse:
    resolved: str = resolve_disk_path(disk_path)
    return HostStatusResponse(
        disk=read_disk(resolved),
        memory=read_memory(),
        load=read_load(),
        uptime_seconds=read_uptime_seconds(),
    )


def _leading_int(raw_value: str) -> int | None:
    token: str = raw_value.strip().split(" ", maxsplit=1)[0]
    if not token.isdigit():
        return None
    return int(token)


def _read_linux_memory() -> tuple[int, int] | None:
    if not _MEMINFO_PATH.is_file():
        return None
    try:
        text: str = _MEMINFO_PATH.read_text(encoding="utf-8")
    except OSError:
        return None
    return parse_meminfo(text)


def _read_linux_uptime_seconds() -> float | None:
    if not _UPTIME_PATH.is_file():
        return None
    try:
        raw: str = _UPTIME_PATH.read_text(encoding="utf-8")
    except OSError:
        return None
    token: str = raw.split(" ", maxsplit=1)[0]
    try:
        return float(token)
    except ValueError:
        return None


def _read_windows_memory() -> tuple[int, int] | None:
    import ctypes

    class MemoryStatusEx(ctypes.Structure):
        _fields_ = (
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        )

    status = MemoryStatusEx()
    status.dwLength = ctypes.sizeof(status)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GlobalMemoryStatusEx.restype = ctypes.c_int
    if kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) == 0:
        return None
    return int(status.ullTotalPhys), int(status.ullAvailPhys)


def _read_windows_uptime_seconds() -> float | None:
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetTickCount64.restype = ctypes.c_ulonglong
    milliseconds: int = int(kernel32.GetTickCount64())
    if milliseconds < 0:
        return None
    return milliseconds / 1000.0
