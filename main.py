"""Atalho para subir o servidor MCP: ``uv run main.py`` (o código fica em ``src/iped_mcp/server.py``)."""

from iped_mcp.server import build_server, main

mcp = build_server()

if __name__ == "__main__":
    raise SystemExit(main())
