"""Genesis World MCP server."""

from __future__ import annotations

import logging
import os
import sys
from typing import Any

from mcp.server.fastmcp import FastMCP

from genesis_mcp.services.simulation import SimulationService

logging.basicConfig(
    level=os.environ.get("GENESIS_MCP_LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)


def create_mcp(service: SimulationService | None = None) -> FastMCP:
    """Create a configured Genesis World MCP server."""
    simulation_service = service or SimulationService()
    mcp = FastMCP("Genesis World")

    @mcp.resource("world_info://{name}")
    def get_world_info(name: str) -> str:
        """Get curated information about Genesis World and this MCP server."""
        logger.debug("Resource request for world_info://%s", name)
        return simulation_service.format_world_info(name)

    @mcp.tool()
    def get_genesis_info() -> dict[str, Any]:
        """Return installed Genesis World version and supported MCP capabilities."""
        return simulation_service.get_world_info()

    @mcp.tool()
    def run_simulation(
        code: str,
        parameters: dict[str, Any] | None = None,
        timeout_seconds: int = 120,
        cwd: str | None = None,
        output_dir: str | None = None,
    ) -> dict[str, Any]:
        """Run Genesis World Python code in an isolated subprocess.

        The code receives two globals: ``parameters`` for JSON input and
        ``output_dir`` for files such as rendered frames, videos, and logs.
        Assign a value to ``result`` to return structured data to the MCP client.
        """
        result = simulation_service.run_simulation(
            code=code,
            parameters=parameters,
            timeout_seconds=timeout_seconds,
            cwd=cwd,
            output_dir=output_dir,
        )
        return result.model_dump()

    @mcp.tool()
    def run_basic_scene(
        steps: int = 60,
        backend: str = "cpu",
        show_viewer: bool = False,
        timeout_seconds: int = 120,
        output_dir: str | None = None,
    ) -> dict[str, Any]:
        """Run a tiny current-API Genesis scene for smoke testing."""
        result = simulation_service.run_basic_scene(
            steps=steps,
            backend=backend,
            show_viewer=show_viewer,
            timeout_seconds=timeout_seconds,
            output_dir=output_dir,
        )
        return result.model_dump()

    @mcp.prompt()
    def basic_scene(steps: int = 60, backend: str = "cpu", show_viewer: bool = False) -> str:
        """Create a small Genesis World scene using the current Scene API."""
        return simulation_service.basic_scene_code(
            steps=steps,
            backend=backend,
            show_viewer=show_viewer,
        )

    @mcp.prompt()
    def franka_scene(steps: int = 100, backend: str = "cpu", show_viewer: bool = False) -> str:
        """Create a Hello Genesis-style Franka scene using the current Scene API."""
        return simulation_service.franka_scene_code(
            steps=steps,
            backend=backend,
            show_viewer=show_viewer,
        )

    return mcp


def main() -> None:
    """Run the MCP server over stdio by default."""
    transport = os.environ.get("MCP_TRANSPORT", "stdio")
    logger.info("Starting Genesis World MCP server with %s transport", transport)
    create_mcp().run(transport=transport)


if __name__ == "__main__":
    main()
