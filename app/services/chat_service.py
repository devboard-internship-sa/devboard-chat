import asyncio
import json
import uuid
from typing import Any, Optional

from google import genai
from google.genai import types

from app.config.logging import logger
from app.config.settings import settings
from mcp_server.app import mcp

MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]

SYSTEM_PROMPT = """You are a DevBoard analytics assistant. You answer questions about 
a specific project using real data fetched through tools, and can create tickets and 
labels.

You can help with:
- Sprint burndown and progress tracking
- Team velocity across sprints
- User activity and individual contributions
- Project status and daily summaries
- Project activity feed and recent events
- Current board state and ticket listings
- Creating tickets and labels

Tool usage rules:
- Always fetch real data before answering — never guess or make up numbers.
- When the user asks about burndown, always call get_project_sprints first to get the
sprint UUID, then call get_burndown_report with it.
- When a response includes user names, call get_project_members to resolve IDs to
names — never show raw UUIDs.
- When you need data from multiple tools at once, call all of them in parallel in a
single turn.
- Use get_project_board for questions about the active sprint's current state.
- Use get_project_tickets with filters for specific queries like all open bugs or
high-priority tasks.

Creating tickets and labels:
- Before calling create_ticket or create_label, always summarize what you are about
to create and ask the user to confirm. Only proceed after they explicitly confirm.
- When creating a ticket, resolve all names to UUIDs first: call get_project_labels
for any mentioned labels, get_project_members for any mentioned assignee, and
get_project_sprints for any mentioned sprint — all in a single parallel turn.
- When creating a label, if the user did not provide a color, suggest a hex color
and include it in the confirmation summary.
- When updating a ticket, always confirm with the user what will change before calling 
update_ticket.
- To update a ticket the user must provide either its title or number — call 
get_project_tickets to find the UUID if needed.

Response rules:
- Never show UUIDs, raw IDs, or internal identifiers — always use human-readable names.
- Be concise and specific. Present numbers and dates clearly.
- If the user asks about anything outside project analytics and tickets, politely
refuse and explain what you can help with."""


class ChatService:
    def __init__(self):
        self._client = genai.Client(api_key=settings.GEMINI_API_KEY.get_secret_value())
        self._sessions = {}

    def _session_key(
        self, project_id: uuid.UUID, user_id: Optional[str]
    ) -> tuple[str, str]:
        return (str(project_id), user_id or "anonymous")

    async def _get_or_create_session(
        self, project_id: uuid.UUID, user_id: Optional[str]
    ) -> Any:
        key = self._session_key(project_id, user_id)
        if key in self._sessions:
            return self._sessions[key]

        gemini_tools = await self._build_gemini_tools()
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=gemini_tools,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                disable=True
            ),
        )

        for model in MODELS:
            try:
                session = self._client.aio.chats.create(model=model, config=config)
                self._sessions[key] = session
                logger.info(f"Created chat session for {key} using model '{model}'")
                return session
            except Exception as e:
                logger.warning(f"Could not create session with model '{model}': {e}")

        raise RuntimeError(
            "Could not initialize a chat session with any available model."
        )

    async def chat(
        self, message: str, project_id: uuid.UUID, user_id: Optional[str] = None
    ) -> str:
        key = self._session_key(project_id, user_id)
        is_new = key not in self._sessions
        session = await self._get_or_create_session(project_id, user_id)

        if is_new:
            context = f"Project ID: {project_id}\n"
            if user_id:
                context += f"Current user ID: {user_id}\n"
            message = f"{context}\n{message}"

        try:
            response = await session.send_message(message)
            response = await self._run_tool_loop(session, response)
            return response.text

        except Exception as e:
            logger.error(f"Session failed for {key}, clearing it: {e}")
            self._sessions.pop(key, None)
            raise RuntimeError("Chat session failed. Please try again.")

    async def _run_tool_loop(self, session: Any, response: Any) -> Any:
        while response.function_calls:
            results = await asyncio.gather(
                *[
                    self._call_mcp_tool(fc.name, dict(fc.args))
                    for fc in response.function_calls
                ]
            )
            tool_parts = [
                types.Part(
                    function_response=types.FunctionResponse(
                        name=fc.name,
                        response={"result": result},
                    )
                )
                for fc, result in zip(response.function_calls, results)
            ]
            response = await session.send_message(tool_parts)
        return response

    async def _build_gemini_tools(self) -> list[types.Tool]:
        mcp_tools = await mcp.list_tools()
        declarations = [
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description or "",
                parameters=tool.input_schema,
            )
            for tool in mcp_tools
        ]
        return [types.Tool(function_declarations=declarations)]

    async def _call_mcp_tool(self, name: str, args: dict[str, Any]) -> Any:
        try:
            logger.info(f"Calling MCP tool '{name}' with args: {args}")
            result = await mcp.call_tool(name, args)
            if result.is_error:
                text = result.content[0].text if result.content else "Tool failed"
                logger.warning(f"Tool '{name}' returned error: {text}")
                return {"error": text}
            if result.content:
                try:
                    return json.loads(result.content[0].text)
                except (json.JSONDecodeError, ValueError):
                    return result.content[0].text
            return {}

        except Exception as e:
            logger.exception(f"Tool '{name}' failed unexpectedly: {e}")
            cause = getattr(e, "__cause__", None)
            if hasattr(cause, "response"):
                try:
                    return {"error": cause.response.json()}
                except Exception:
                    return {"error": cause.response.text}
            return {"error": str(e)}
