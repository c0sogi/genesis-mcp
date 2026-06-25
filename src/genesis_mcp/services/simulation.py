"""Simulation service for Genesis World MCP tools."""

from __future__ import annotations

import importlib
import json
import logging
import os
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from typing import Any

from genesis_mcp.models import SimulationResult

logger = logging.getLogger(__name__)

RESULT_PREFIX = "__GENESIS_MCP_RESULT__="
DEFAULT_TIMEOUT_SECONDS = 120


class SimulationService:
    """Run Genesis World simulations outside the MCP server process."""

    def __init__(
        self,
        python_executable: str | None = None,
        default_timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self.python_executable = python_executable or sys.executable
        self.default_timeout_seconds = default_timeout_seconds

    def run_simulation(
        self,
        code: str,
        parameters: dict[str, Any] | None = None,
        timeout_seconds: int | None = None,
        cwd: str | None = None,
        output_dir: str | None = None,
    ) -> SimulationResult:
        """Run Python simulation code in an isolated subprocess.

        The executed code receives ``parameters`` and ``output_dir`` globals. If it assigns
        a JSON-serializable value to ``result``, that value is returned through MCP.
        """
        timeout = timeout_seconds or self.default_timeout_seconds
        if timeout <= 0:
            raise ValueError("timeout_seconds must be greater than zero")

        run_dir = self._prepare_run_dir(output_dir)
        user_code_path = run_dir / "simulation.py"
        runner_path = run_dir / "_genesis_mcp_runner.py"
        user_code_path.write_text(code, encoding="utf-8")
        runner_path.write_text(self._runner_source(), encoding="utf-8")

        env = os.environ.copy()
        env["GENESIS_MCP_PARAMETERS"] = json.dumps(parameters or {})
        env["GENESIS_MCP_USER_CODE"] = str(user_code_path)
        env["GENESIS_MCP_OUTPUT_DIR"] = str(run_dir)
        env["PYTHONUNBUFFERED"] = "1"

        cwd_path = Path(cwd).expanduser().resolve() if cwd else run_dir
        logger.debug("Running Genesis simulation in %s", run_dir)

        try:
            completed = subprocess.run(
                [self.python_executable, str(runner_path)],
                cwd=str(cwd_path),
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except OSError as exc:
            return SimulationResult(
                result={"error": str(exc)},
                logs=[],
                stderr=[],
                returncode=None,
                timed_out=False,
                output_dir=str(run_dir),
            )
        except subprocess.TimeoutExpired as exc:
            logs = self._split_lines(exc.stdout)
            stderr = self._split_lines(exc.stderr)
            return SimulationResult(
                result={"error": f"Simulation timed out after {timeout} seconds"},
                logs=logs,
                stderr=stderr,
                returncode=None,
                timed_out=True,
                output_dir=str(run_dir),
            )

        parsed_payload, logs = self._extract_payload(completed.stdout)
        stderr = self._split_lines(completed.stderr)

        if parsed_payload is None:
            if completed.returncode == 0:
                result = {}
            else:
                result = {
                    "error": "Simulation process exited before reporting a structured result"
                }
        elif "error" in parsed_payload:
            result = {
                "error": parsed_payload["error"],
                "traceback": parsed_payload.get("traceback"),
            }
        else:
            result = parsed_payload.get("result", {})

        return SimulationResult(
            result=result,
            logs=logs,
            stderr=stderr,
            returncode=completed.returncode,
            timed_out=False,
            output_dir=str(run_dir),
        )

    def run_basic_scene(
        self,
        steps: int = 60,
        backend: str = "cpu",
        show_viewer: bool = False,
        timeout_seconds: int | None = None,
        output_dir: str | None = None,
    ) -> SimulationResult:
        """Run a tiny current-API Genesis scene as a smoke test."""
        return self.run_simulation(
            code=self.basic_scene_code(steps=steps, backend=backend, show_viewer=show_viewer),
            timeout_seconds=timeout_seconds,
            output_dir=output_dir,
        )

    def get_world_info(self) -> dict[str, Any]:
        """Return curated information about the modern Genesis World API."""
        genesis, import_error = self._import_genesis()
        info: dict[str, Any] = {
            "name": "Genesis World",
            "target_package": "genesis-world>=1.2.0",
            "installed": genesis is not None,
            "version": getattr(genesis, "__version__", None) if genesis else None,
            "import_error": import_error,
            "core_workflow": [
                "import genesis as gs",
                "gs.init(backend=gs.cpu, logging_level='warning')",
                "scene = gs.Scene(show_viewer=False)",
                "scene.add_entity(gs.morphs.Plane())",
                "scene.add_entity(gs.morphs.Box(...))",
                "scene.build()",
                "scene.step()",
                "gs.destroy()",
            ],
            "mcp_tools": [
                "get_genesis_info",
                "run_simulation",
                "run_basic_scene",
            ],
            "resources": [
                "world_info://overview",
                "world_info://capabilities",
                "world_info://api",
                "world_info://examples",
            ],
            "examples": self._get_examples(),
        }

        if genesis is not None:
            info["available_backends"] = [
                name
                for name in ("cpu", "gpu", "cuda", "metal", "amdgpu")
                if hasattr(genesis, name)
            ]
            morphs = getattr(genesis, "morphs", None)
            if morphs is not None:
                info["common_morphs"] = [
                    name
                    for name in (
                        "Plane",
                        "Box",
                        "Sphere",
                        "Cylinder",
                        "Mesh",
                        "MJCF",
                        "URDF",
                        "USD",
                        "Terrain",
                        "Drone",
                    )
                    if hasattr(morphs, name)
                ]

        return info

    def format_world_info(self, name: str) -> str:
        """Format a world_info MCP resource."""
        if name == "overview":
            return (
                "Genesis World is a Pythonic physical AI simulation platform. "
                "Current Genesis scripts initialize with gs.init(), create a gs.Scene, "
                "add entities through gs.morphs, call scene.build(), and then advance "
                "the simulation with scene.step()."
            )

        if name == "capabilities":
            return "\n".join(
                [
                    "Modernized Genesis MCP capabilities:",
                    "- Execute Genesis scripts in an isolated subprocess.",
                    "- Pass JSON parameters into scripts as a parameters global.",
                    "- Preserve generated artifacts in an output_dir global.",
                    "- Expose curated current Genesis World API guidance.",
                    "- Provide a small run_basic_scene smoke-test tool.",
                ]
            )

        if name == "api":
            return json.dumps(self.get_world_info(), indent=2, ensure_ascii=False)

        if name == "examples":
            examples = [
                {
                    "name": example["name"],
                    "description": example["description"],
                    "code": example["code"],
                }
                for example in self._get_examples()
            ]
            return json.dumps(examples, indent=2, ensure_ascii=False)

        return f"No Genesis World MCP resource is available for {name!r}."

    def basic_scene_code(
        self,
        steps: int = 60,
        backend: str = "cpu",
        show_viewer: bool = False,
    ) -> str:
        """Return a small Genesis 1.x scene using the current Scene API."""
        safe_steps = max(1, int(steps))
        safe_backend = backend if backend in {"cpu", "gpu", "cuda", "metal", "amdgpu"} else "cpu"
        return textwrap.dedent(
            f"""
            import genesis as gs

            backend = getattr(gs, {safe_backend!r})
            gs.init(backend=backend, logging_level="warning")

            scene = gs.Scene(
                sim_options=gs.options.SimOptions(dt=0.01),
                show_viewer={bool(show_viewer)!r},
            )
            scene.add_entity(gs.morphs.Plane())
            box = scene.add_entity(
                gs.morphs.Box(
                    size=(0.08, 0.08, 0.08),
                    pos=(0.0, 0.0, 0.5),
                )
            )

            scene.build()
            for _ in range({safe_steps}):
                scene.step()

            box_position = box.get_pos()
            if hasattr(box_position, "detach"):
                box_position = box_position.detach().cpu().tolist()

            result = {{
                "genesis_version": gs.__version__,
                "backend": {safe_backend!r},
                "steps": {safe_steps},
                "box_position": box_position,
            }}

            gs.destroy()
            """
        ).strip()

    def franka_scene_code(
        self,
        steps: int = 100,
        backend: str = "cpu",
        show_viewer: bool = False,
    ) -> str:
        """Return the current Hello Genesis-style Franka scene."""
        safe_steps = max(1, int(steps))
        safe_backend = backend if backend in {"cpu", "gpu", "cuda", "metal", "amdgpu"} else "cpu"
        return textwrap.dedent(
            f"""
            import genesis as gs

            backend = getattr(gs, {safe_backend!r})
            gs.init(backend=backend, logging_level="warning")

            scene = gs.Scene(
                viewer_options=gs.options.ViewerOptions(
                    camera_pos=(3.5, 0.0, 2.5),
                    camera_lookat=(0.0, 0.0, 0.5),
                    camera_fov=40,
                ),
                show_viewer={bool(show_viewer)!r},
            )
            scene.add_entity(gs.morphs.Plane())
            franka = scene.add_entity(
                gs.morphs.MJCF(file="xml/franka_emika_panda/panda.xml")
            )

            scene.build()
            for _ in range({safe_steps}):
                scene.step()

            qpos = franka.get_qpos()
            if hasattr(qpos, "detach"):
                qpos = qpos.detach().cpu().tolist()

            result = {{
                "genesis_version": gs.__version__,
                "backend": {safe_backend!r},
                "steps": {safe_steps},
                "franka_qpos": qpos,
            }}

            gs.destroy()
            """
        ).strip()

    def _get_examples(self) -> list[dict[str, str]]:
        return [
            {
                "name": "Falling Box Scene",
                "description": "A compact CPU smoke test that uses gs.Scene and gs.morphs.Box.",
                "code": self.basic_scene_code(steps=60, backend="cpu", show_viewer=False),
            },
            {
                "name": "Hello Franka Scene",
                "description": "A current Genesis World hello-world scene with a Franka arm.",
                "code": self.franka_scene_code(steps=100, backend="cpu", show_viewer=False),
            },
        ]

    def _import_genesis(self) -> tuple[Any | None, str | None]:
        try:
            return importlib.import_module("genesis"), None
        except Exception as exc:  # pragma: no cover - exact local dependency errors vary.
            return None, str(exc)

    def _prepare_run_dir(self, output_dir: str | None) -> Path:
        if output_dir:
            run_dir = Path(output_dir).expanduser().resolve()
            run_dir.mkdir(parents=True, exist_ok=True)
            return run_dir

        return Path(tempfile.mkdtemp(prefix="genesis-mcp-")).resolve()

    def _extract_payload(self, stdout: str | bytes | None) -> tuple[dict[str, Any] | None, list[str]]:
        payload: dict[str, Any] | None = None
        logs: list[str] = []

        for line in self._split_lines(stdout):
            if line.startswith(RESULT_PREFIX):
                raw_payload = line[len(RESULT_PREFIX) :]
                try:
                    payload = json.loads(raw_payload)
                except json.JSONDecodeError:
                    logs.append(line)
                continue
            logs.append(line)

        return payload, logs

    def _split_lines(self, value: str | bytes | None) -> list[str]:
        if value is None:
            return []
        if isinstance(value, bytes):
            value = value.decode(errors="replace")
        return value.splitlines()

    def _runner_source(self) -> str:
        return textwrap.dedent(
            f"""
            import json
            import os
            import pathlib
            import sys
            import traceback

            RESULT_PREFIX = {RESULT_PREFIX!r}


            def _json_safe(value):
                if value is None or isinstance(value, (str, int, float, bool)):
                    return value
                if isinstance(value, dict):
                    return {{str(key): _json_safe(item) for key, item in value.items()}}
                if isinstance(value, (list, tuple, set)):
                    return [_json_safe(item) for item in value]
                if isinstance(value, pathlib.Path):
                    return str(value)
                if hasattr(value, "detach"):
                    value = value.detach().cpu()
                if hasattr(value, "tolist"):
                    return value.tolist()
                if hasattr(value, "item"):
                    return value.item()
                return repr(value)


            parameters = json.loads(os.environ.get("GENESIS_MCP_PARAMETERS", "{{}}"))
            output_dir = pathlib.Path(os.environ["GENESIS_MCP_OUTPUT_DIR"])
            user_code_path = pathlib.Path(os.environ["GENESIS_MCP_USER_CODE"])

            namespace = {{
                "__name__": "__genesis_mcp_simulation__",
                "__file__": str(user_code_path),
                "parameters": parameters,
                "output_dir": output_dir,
                "result": {{}},
            }}

            try:
                code = user_code_path.read_text(encoding="utf-8")
                exec(compile(code, str(user_code_path), "exec"), namespace, namespace)
                payload = {{"result": _json_safe(namespace.get("result", {{}}))}}
                print(RESULT_PREFIX + json.dumps(payload, ensure_ascii=False))
            except BaseException as exc:
                payload = {{"error": str(exc), "traceback": traceback.format_exc()}}
                print(RESULT_PREFIX + json.dumps(payload, ensure_ascii=False))
                sys.exit(1)
            finally:
                genesis_module = sys.modules.get("genesis")
                if genesis_module is not None and hasattr(genesis_module, "destroy"):
                    try:
                        genesis_module.destroy()
                    except Exception:
                        pass
            """
        ).strip()
