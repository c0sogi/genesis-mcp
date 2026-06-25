"""Data models for Genesis MCP."""

from typing import Any

from pydantic import BaseModel, Field


class SimulationResult(BaseModel):
    """Result from a Genesis World simulation."""

    result: dict[str, Any]
    logs: list[str]
    stderr: list[str] = Field(default_factory=list)
    returncode: int | None = None
    timed_out: bool = False
    output_dir: str | None = None
