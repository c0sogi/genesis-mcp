"""Tests for the Genesis MCP simulation service."""

import sys

import pytest

from genesis_mcp.models import SimulationResult
from genesis_mcp.services.simulation import SimulationService


@pytest.fixture
def service():
    return SimulationService(python_executable=sys.executable, default_timeout_seconds=5)


def test_run_simulation_success(service):
    code = """
result = {"test": "value"}
print("Test log")
"""

    result = service.run_simulation(code)

    assert isinstance(result, SimulationResult)
    assert result.result == {"test": "value"}
    assert "Test log" in result.logs
    assert result.returncode == 0
    assert result.output_dir


def test_run_simulation_with_parameters(service):
    code = """
result = {"param_value": parameters["test_param"]}
print(f"Parameter: {parameters['test_param']}")
"""

    result = service.run_simulation(code, {"test_param": "test_value"})

    assert result.result == {"param_value": "test_value"}
    assert "Parameter: test_value" in result.logs


def test_run_simulation_error(service):
    code = """
raise ValueError("Test error")
"""

    result = service.run_simulation(code)

    assert "error" in result.result
    assert "Test error" in result.result["error"]
    assert result.returncode == 1


def test_run_simulation_timeout(service):
    code = """
import time
time.sleep(5)
"""

    result = service.run_simulation(code, timeout_seconds=1)

    assert result.timed_out is True
    assert "timed out" in result.result["error"]


def test_basic_scene_prompt_uses_current_genesis_api(service):
    code = service.basic_scene_code(steps=3, backend="cpu", show_viewer=False)

    assert "gs.init" in code
    assert "gs.Scene" in code
    assert "scene.build()" in code
    assert "scene.step()" in code
    assert "gs.World" not in code
    assert "gs.Agent" not in code


def test_get_world_info_is_curated(service):
    world_info = service.get_world_info()

    assert world_info["target_package"] == "genesis-world>=1.2.0"
    assert "core_workflow" in world_info
    assert "examples" in world_info


def test_format_unknown_world_info(service):
    assert "No Genesis World MCP resource" in service.format_world_info("missing")
