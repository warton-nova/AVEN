from fastapi import APIRouter
from pydantic import BaseModel

from app.core import engine_manager

router = APIRouter()


class ChatRequest(BaseModel):
    user_id: str
    message: str


@router.post("/chat")
def chat(req: ChatRequest):

    engine = engine_manager.engine

    response = engine.ask(req.message)

    return {
        "response": response
    }