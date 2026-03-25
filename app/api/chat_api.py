from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import urllib.parse
from collections import Counter

# Importaciones de LangChain/LangGraph
from langchain_core.messages import AIMessage
from app.core.graph_builder import app_workflow, db_path
from database import supabase 
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

router = APIRouter()

class ChatRequest(BaseModel):
    user_id: str
    message: str

# --- FUNCIÓN AUXILIAR: GENERAR LINK WHATSAPP ---
def generar_link_pedido(cart_items: list) -> str:
    if not cart_items:
        return "" 
    try:
        response = supabase.table("products").select("nombre, precio").in_("nombre", cart_items).execute()
        productos_data = {p['nombre']: p['precio'] for p in response.data}
    except Exception as e:
        print(f"❌ Error en link WhatsApp: {e}")
        productos_data = {}

    conteo = Counter(cart_items)
    total = 0
    lineas = []
    for nombre, cant in conteo.items():
        precio = float(productos_data.get(nombre, 0))
        sub = precio * cant
        total += sub
        lineas.append(f"- {cant}x {nombre} (Sub: ${sub:,.2f})")
    
    texto = "¡Hola Osvaldo! Este es mi pedido para OLB Dental:\n\n" + "\n".join(lineas) + f"\n\n*TOTAL: ${total:,.2f}*"
    return f"https://wa.me/5493513590425?text={urllib.parse.quote(texto)}"

# --- RUTA 1: CHAT PRINCIPAL ---
@router.post("/chat")
async def chat(req: ChatRequest):
    try:
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            
            # 1. Ejecutamos el grafo y recolectamos la respuesta
            final_response = "Lo siento, hubo un problema. ¿Podés repetirlo?"
            
            # Usamos una lista para capturar el último estado fuera del loop
            async for output in app_bot.astream({"messages": [{"role": "user", "content": req.message}]}, config=config):
                for node_name, state_update in output.items():
                    if "messages" in state_update:
                        msg = state_update["messages"][-1]
                        # Solo capturamos si es un mensaje de la IA con texto (evita capturar tool_calls vacíos)
                        if isinstance(msg, AIMessage) and msg.content:
                            final_response = msg.content

            # 2. Una vez terminado el astream, pedimos el estado final del carrito
            state = await app_bot.aget_state(config)
            current_cart = state.values.get("cart", []) if state.values else []
            
            # 3. Construimos la acción para el frontend
            action = {"type": "clear_cart"}
            if current_cart:
                action = {
                    "type": "open_whatsapp",
                    "url": generar_link_pedido(current_cart),
                    "count": len(current_cart)
                }

            return {
                "response": final_response,
                "user_id": req.user_id,
                "action": action
            }

    except Exception as e:
        print(f"❌ Error crítico en chat_api: {e}")
        return {"response": "Che, se me trabó el serrucho. ¿Me hablás de nuevo?", "action": {"type": "none"}}

# --- RUTA 2: RESET ---
@router.post("/clear_cart")
async def clear_cart(req: ChatRequest):
    try:
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            await app_bot.aupdate_state(config, {
                "cart": [], 
                "messages": [], 
                "total_price": 0
            }, as_node="agent") 
        return {"status": "success"}
    except Exception as e:
        print(f"❌ Error vaciando: {e}")
        return {"status": "error"}