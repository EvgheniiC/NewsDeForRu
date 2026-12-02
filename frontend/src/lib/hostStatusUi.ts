/** Display helpers for the staff host snapshot. */

import type { HostDiskStatus, HostLoadStatus, HostMemoryStatus } from "../types/hostStatus";

const BYTE_UNIT: number = 1024;
const MIB: number = BYTE_UNIT ** 2;
const GIB: number = BYTE_UNIT ** 3;

export function formatBytes(value: number): string {
  if (!Number.isFinite(value) || value < 0) {
    return "—";
  }
  if (value >= GIB) {
    return `${(value / GIB).toFixed(1)} ГБ`;
  }
  return `${Math.round(value / MIB)} МБ`;
}

function percentLabel(part: number, total: number): string {
  if (total <= 0) {
    return "—";
  }
  return `${Math.round((part / total) * 100)} %`;
}

export function formatDiskLine(disk: HostDiskStatus | null): string {
  if (disk === null || disk.total_bytes <= 0) {
    return "—";
  }
  const free: string = formatBytes(disk.free_bytes);
  const total: string = formatBytes(disk.total_bytes);
  const percent: string = percentLabel(disk.free_bytes, disk.total_bytes);
  const line: string = `свободно ${free} из ${total} (${percent})`;
  if (disk.low_space) {
    return `${line} — мало места`;
  }
  return line;
}

export function formatMemoryLine(memory: HostMemoryStatus | null): string {
  if (memory === null || memory.total_bytes <= 0) {
    return "—";
  }
  const available: string = formatBytes(memory.available_bytes);
  const total: string = formatBytes(memory.total_bytes);
  const percent: string = percentLabel(memory.available_bytes, memory.total_bytes);
  const line: string = `доступно ${available} из ${total} (${percent})`;
  if (memory.low_memory) {
    return `${line} — мало памяти`;
  }
  return line;
}

export function formatLoadAverage(load: HostLoadStatus | null): string {
  if (load === null) {
    return "—";
  }
  const one: string = load.load_1m.toFixed(2);
  const five: string = load.load_5m.toFixed(2);
  const fifteen: string = load.load_15m.toFixed(2);
  return `${one} / ${five} / ${fifteen}`;
}

export function formatUptime(seconds: number | null): string {
  if (seconds === null || !Number.isFinite(seconds) || seconds < 0) {
    return "—";
  }
  const total: number = Math.floor(seconds);
  const days: number = Math.floor(total / 86400);
  const hours: number = Math.floor((total % 86400) / 3600);
  const minutes: number = Math.floor((total % 3600) / 60);
  if (days > 0) {
    return `${days} д ${hours} ч`;
  }
  if (hours > 0) {
    return `${hours} ч ${minutes} мин`;
  }
  return `${minutes} мин`;
}
