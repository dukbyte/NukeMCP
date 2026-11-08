from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Installation:
    product: str
    executable: str
    install_root: str
    version_hint: str = "Unknown"
    source: str = "filesystem"
    exists: bool = True


@dataclass
class RunningProcess:
    pid: int | None
    name: str
    executable: str | None = None
    source: str = "process-list"


@dataclass
class DiscoveryReport:
    platform: str
    platform_release: str
    python_version: str
    home_directory: str
    nuke_user_directory: str
    nuke_user_directory_exists: bool
    installations: list[Installation] = field(default_factory=list)
    running_processes: list[RunningProcess] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    searched_locations: list[str] = field(default_factory=list)
    installation_plan: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
