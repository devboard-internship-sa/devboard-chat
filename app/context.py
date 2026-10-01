from contextvars import ContextVar

# Set per-request before running the Gemini loop so MCP tools can forward the
# caller's JWT to the issue tracker without exposing it as a tool parameter.
jwt_token: ContextVar[str] = ContextVar("jwt_token", default="")
