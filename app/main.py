from fastapi import FastAPI

from app.routers.chat import router as chat_router
from mcp_server.server import mcp_app

app = FastAPI(title="DevBoard Chat")

app.mount("/mcp", mcp_app)
app.include_router(chat_router)
