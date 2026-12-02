"""Host snapshot math and parsers. OS reads are covered by one local smoke test."""

from __future__ import annotations

import sys

import pytest

from app.schemas.host_metrics import HostStatusResponse
from app.services.host_metrics import (
    DISK_FREE_WARN_BELOW,
    MEMORY_AVAILABLE_WARN_BELOW,
    build_disk_status,
    build_memory_status,
    collect_host_status,
    parse_meminfo,
    resolve_disk_path,
)


def test_disk_warns_only_below_fifteen_percent_free() -> None:
    comfortable = build_disk_status("/", total_bytes=100, used_bytes=85, free_bytes=15)
    assert comfortable is not None
    assert comfortable.low_space is False

    tight = build_disk_status("/", total_bytes=100, used_bytes=86, free_bytes=14)
    assert tight is not None
    assert tight.low_space is True
    assert DISK_FREE_WARN_BELOW == 0.15


def test_memory_warns_only_below_ten_percent_available() -> None:
    comfortable = build_memory_status(total_bytes=100, available_bytes=10)
    assert comfortable is not None
    assert comfortable.low_memory is False

    tight = build_memory_status(total_bytes=100, available_bytes=9)
    assert tight is not None
    assert tight.low_memory is True
    assert MEMORY_AVAILABLE_WARN_BELOW == 0.10


def test_parse_meminfo_prefers_available_over_free() -> None:
    text: str = "\n".join(
        [
            "MemTotal:       1000000 kB",
            "MemFree:          1000 kB",
            "MemAvailable:    50000 kB",
        ]
    )
    parsed: tuple[int, int] | None = parse_meminfo(text)
    assert parsed == (1000000 * 1024, 50000 * 1024)


def test_parse_meminfo_returns_none_when_available_is_missing() -> None:
    assert parse_meminfo("MemTotal: 1000 kB\nMemFree: 100 kB\n") is None


def test_build_disk_status_rejects_empty_volume() -> None:
    assert build_disk_status("/", total_bytes=0, used_bytes=0, free_bytes=0) is None


def test_resolve_disk_path_keeps_linux_root() -> None:
    if sys.platform == "win32":
        assert resolve_disk_path("/") != "/"
        return
    assert resolve_disk_path("/") == "/"


def test_resolve_disk_path_keeps_explicit_mount() -> None:
    assert resolve_disk_path("/var/lib/docker") == "/var/lib/docker"


def test_read_disk_failure_does_not_raise(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(_path: str) -> None:
        raise OSError("disk unavailable")

    monkeypatch.setattr("app.services.host_metrics.shutil.disk_usage", _boom)
    status: HostStatusResponse = collect_host_status(disk_path="/")
    assert status.disk is None


def test_collect_host_status_reads_local_disk() -> None:
    status: HostStatusResponse = collect_host_status(disk_path="/")
    assert status.disk is not None
    assert status.disk.total_bytes > 0
    assert 0 <= status.disk.free_bytes <= status.disk.total_bytes
    assert status.memory is not None
    assert status.memory.total_bytes > 0
    assert status.uptime_seconds is not None
    assert status.uptime_seconds >= 0
