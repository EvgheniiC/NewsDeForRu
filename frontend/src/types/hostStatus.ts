/** Staff-only machine snapshot from `GET /moderation/host`. */

export interface HostDiskStatus {
  path: string;
  total_bytes: number;
  used_bytes: number;
  free_bytes: number;
  low_space: boolean;
}

export interface HostMemoryStatus {
  total_bytes: number;
  available_bytes: number;
  low_memory: boolean;
}

export interface HostLoadStatus {
  load_1m: number;
  load_5m: number;
  load_15m: number;
}

export interface HostStatusResponse {
  disk: HostDiskStatus | null;
  memory: HostMemoryStatus | null;
  load: HostLoadStatus | null;
  uptime_seconds: number | null;
}
