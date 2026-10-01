import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config.internal import verify_internal_service_key
from app.config.logging import logger
from app.context import jwt_token
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import ChatService

router = APIRouter(
    prefix="/api/chat",
    tags=["chat"],
    dependencies=[Depends(verify_internal_service_key)],
)
chat_service = ChatService()
bearer_scheme = HTTPBearer()


@router.post("/projects/{project_id}/")
async def chat(
    project_id: uuid.UUID,
    body: ChatRequest,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
) -> ChatResponse:
    ctx_token = jwt_token.set(credentials.credentials)
    try:
        reply = await chat_service.chat(body.message, project_id, user_id=x_user_id)
    except RuntimeError as e:
        logger.error(f"Chat failed for project {project_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chat service is temporarily unavailable.",
        )
    finally:
        jwt_token.reset(ctx_token)

    return ChatResponse(reply=reply)
