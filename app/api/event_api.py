from fastapi import APIRouter
from pydantic import BaseModel

from app.core import engine_manager

router = APIRouter()


class EventRequest(BaseModel):
    user_id: str
    type: str
    product_id: str | None = None
    category: str | None = None


@router.post("/event")
def event(req: EventRequest):

    engine = engine_manager.engine

    if req.type == "product_click":
        response = engine.ask(
            f"El usuario hizo clic en el producto {req.product_id}. Explicale el producto y preguntale si quiere comprar."
        )
        return {
            "response": response
        }

    if req.type == "category_click":
        response = engine.ask(
            f"El usuario está viendo productos de la categoría {req.category}. Recomienda los mejores."
        )
        return {"response": response}

    return {
        "status": "ok"
    }