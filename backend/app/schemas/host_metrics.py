"""Staff-only snapshot of the machine running the API."""

from pydantic import BaseModel, Field


class HostDiskStatus(BaseModel):
    path: str
    total_bytes: int = Field(ge=0)
    used_bytes: int = Field(ge=0)
    free_bytes: int = Field(ge=0)
    low_space: bool


class HostMemoryStatus(BaseModel):
    total_bytes: int = Field(ge=0)
    available_bytes: int = Field(ge=0)
    low_memory: bool


class HostLoadStatus(BaseModel):
    load_1m: float
    load_5m: float
    load_15m: float


class HostStatusResponse(BaseModel):
    disk: HostDiskStatus | None
    memory: HostMemoryStatus | None
    load: HostLoadStatus | None
    uptime_seconds: int | None = Field(default=None, ge=0)
