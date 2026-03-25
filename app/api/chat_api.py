from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import urllib.parse
from collections import Counter

# Importaciones de LangChain/LangGraph
from langchain_core.messages import AIMessage
from app.core.graph_builder import app_workflow, db_path
from database import supabase 
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

# IMPORTANTE: Importamos la función de ayuda que creamos en event_api
# Si te da error de importación, asegúrate de que event_api.py esté en la misma carpeta
from app.api.event_api import get_cart_details

router = APIRouter()

class ChatRequest(BaseModel):
    user_id: str
    message: str
    customer_data: dict = None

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
            
            final_response = "Lo siento, hubo un problema. ¿Podés repetirlo?"
            
            # 1. Ejecutamos el streaming del grafo
            async for output in app_bot.astream({"messages": [{"role": "user", "content": req.message}]}, config=config):
                for node_name, state_update in output.items():
                    if "messages" in state_update:
                        msg = state_update["messages"][-1]
                        if isinstance(msg, AIMessage) and msg.content:
                            final_response = msg.content

            # 2. Recuperamos el estado final para sincronizar el modal
            state = await app_bot.aget_state(config)
            current_cart = state.values.get("cart", []) if state.values else []
            
            # 3. Calculamos el desglose detallado (La "Magia" para el botón Ver Pedido)
            productos_detalle, total_final = await get_cart_details(current_cart)

            # 4. Construimos la acción con los datos del carrito
            action = {"type": "clear_cart"}
            if current_cart:
                action = {
                    "type": "open_whatsapp",
                    "url": generar_link_pedido(current_cart),
                    "products": productos_detalle, # Enviamos la lista para que el modal se llene
                    "total": total_final
                }

            return {
                "response": final_response,
                "user_id": req.user_id,
                "action": action,
                "cart_count": len(current_cart),
                "total": total_final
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