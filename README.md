<img src="imgs/big_text.png" alt="Genesis" width="200" />

# Genesis MCP Server

This is a modernized local MCP server for Genesis World. The upstream project was a small
FastMCP bridge, and this version updates it for the current Genesis World 1.x API, where
simulations are built around `gs.init()`, `gs.Scene`, `scene.add_entity(...)`, `scene.build()`,
and `scene.step()`.

The most important implementation change is that simulation code now runs in an isolated
subprocess instead of being executed inside the MCP server process. That keeps Genesis global
state, viewers, backend initialization, and JIT cache behavior from poisoning the long-running
MCP server.

## Setup

The project uses `uv`. The local `.python-version` is set to Python 3.12, and the project
declares PyTorch so that `uv run genesis-mcp` can recreate a usable environment instead of
discarding a manual PyTorch install during sync.

```bash
./setup.sh
```

After setup, start the MCP server with stdio transport.

```bash
uv run genesis-mcp
```

For MCP clients that accept a JSON-style server configuration, the command is:

```json
{
  "mcpServers": {
    "genesis-world": {
      "command": "uv",
      "args": ["run", "genesis-mcp"],
      "cwd": "<path-to-genesis-mcp>"
    }
  }
}
```

If the client does not support `cwd`, use `uv --directory` instead:

```json
{
  "mcpServers": {
    "genesis-world": {
      "command": "uv",
      "args": ["--directory", "<path-to-genesis-mcp>", "run", "genesis-mcp"]
    }
  }
}
```

## Tools

`get_genesis_info` reports whether `genesis` can be imported in the current environment, the
installed version if available, and the curated current API workflow this server expects.

`run_simulation` runs Python code in a subprocess. The code receives a `parameters` dictionary
and an `output_dir` path. Assign structured data to `result` if you want it returned to the MCP
client. Files written under `output_dir` are kept after the run.

`run_basic_scene` runs a compact current-API scene with a falling box. It is meant as a smoke
test for the local Genesis installation before trying heavier robot or rendering workloads.

## Resources And Prompts

The server exposes `world_info://overview`, `world_info://capabilities`, `world_info://api`, and
`world_info://examples`. It also includes `basic_scene` and `franka_scene` prompts that generate
current Genesis World scene code.

## Example Client

The example client starts the local stdio MCP server, lists tools, and runs `examples/genesis_example.py`.

```bash
uv run examples/stdio_client.py
```

## Notes

This server can execute arbitrary local Python code through `run_simulation`. That is useful for
agentic simulation work, but it should only be exposed to MCP clients and prompts you trust. The
subprocess boundary protects the MCP server's own process state; it is not a security sandbox.
