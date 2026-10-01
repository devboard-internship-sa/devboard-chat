from mcp_server.app import mcp
from mcp_server.tools import read, write  # noqa: F401

# sse_app() returns a ready-made Starlette app with /sse and /messages/ routes
mcp_app = mcp.sse_app()
