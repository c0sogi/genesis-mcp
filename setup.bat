@echo off
setlocal

echo Setting up Genesis MCP environment...

where uv >nul 2>&1
if %errorlevel% neq 0 (
    echo uv is required. Install it first from https://docs.astral.sh/uv/
    exit /b 1
)

uv python install 3.12

echo Installing Genesis MCP and development tools...
uv sync --extra dev

echo.
echo Setup completed successfully.
echo Start the MCP server with:
echo   uv run genesis-mcp
echo.
echo Run the stdio example client with:
echo   uv run examples/stdio_client.py

endlocal
