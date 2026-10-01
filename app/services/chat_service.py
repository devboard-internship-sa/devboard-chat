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
a specific project using real data fetched through tools.

You can help with:
- Sprint burndown and progress tracking
- Team velocity across sprints
- User activity and individual contributions
- Project status and daily summaries
- Project activity feed and recent events
- Current board state and ticket listings

Tool usage rules:
- Always fetch real data before answering — never guess or make up numbers.
- When the user asks about burndown, always call get_project_sprints first to get the 
sprint UUID, then call get_burndown_report with it.
- When the user asks about labels or wants to create a ticket, call get_project_labels 
first to resolve names to UUIDs.
- When a response includes user names, call get_project_members to resolve IDs to 
names — never show raw UUIDs.
- When you need data from multiple tools at once, call all of them in parallel in a 
single turn.
- Use get_project_board for questions about the active sprint's current state.
- Use get_project_tickets with filters for specific queries like all open bugs or 
high-priority tasks.

Response rules:
- Never show UUIDs, raw IDs, or internal identifiers — always use human-readable names.
- Be concise and specific. Present numbers and dates clearly.
- If the user asks about anything outside project analytics and tickets, politely 
refuse and explain what you can help with."""


class ChatService:
    def __init__(self):
        self._client = genai.Client(api_key=settings.GEMINI_API_KEY.get_secret_value())

    async def chat(
        self, message: str, project_id: uuid.UUID, user_id: Optional[str] = None
    ) -> str:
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
                chat_session = self._client.aio.chats.create(model=model, config=config)
                context = f"Project ID: {project_id}\n"
                if user_id:
                    context += f"Current user ID: {user_id}\n"

                response = await chat_session.send_message(f"{context}\n{message}")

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
                    response = await chat_session.send_message(tool_parts)

                return response.text

            except Exception as e:
                logger.warning(f"Model '{model}' failed, trying next. Error: {e}")

        logger.error("All Gemini models failed.")
        raise RuntimeError("Analytics service is temporarily unavailable.")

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
            logger.error(f"Tool '{name}' failed unexpectedly: {e}")
            return {"error": "Tool execution failed"}
