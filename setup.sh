#!/usr/bin/env bash
set -euo pipefail

echo "Setting up Genesis MCP environment..."

if ! command -v uv >/dev/null 2>&1; then
    echo "uv is required. Install it first from https://docs.astral.sh/uv/"
    exit 1
fi

uv python install 3.12

echo "Installing Genesis MCP and development tools..."
uv sync --extra dev

echo
echo "Setup completed successfully."
echo "Start the MCP server with:"
echo "  uv run genesis-mcp"
echo
echo "Run the stdio example client with:"
echo "  uv run examples/stdio_client.py"
