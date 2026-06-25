"""Small Genesis World 1.x scene for the run_simulation MCP tool."""

import genesis as gs

try:
    parameters
except NameError:
    parameters = {}

backend_name = parameters.get("backend", "cpu")
steps = int(parameters.get("steps", 60))
show_viewer = bool(parameters.get("show_viewer", False))

backend = getattr(gs, backend_name)
gs.init(backend=backend, logging_level="warning")

scene = gs.Scene(
    sim_options=gs.options.SimOptions(dt=0.01),
    show_viewer=show_viewer,
)
scene.add_entity(gs.morphs.Plane())
box = scene.add_entity(
    gs.morphs.Box(
        size=(0.08, 0.08, 0.08),
        pos=(0.0, 0.0, 0.5),
    )
)

scene.build()
for _ in range(steps):
    scene.step()

box_position = box.get_pos()
if hasattr(box_position, "detach"):
    box_position = box_position.detach().cpu().tolist()

result = {
    "genesis_version": gs.__version__,
    "backend": backend_name,
    "steps": steps,
    "box_position": box_position,
}

gs.destroy()
