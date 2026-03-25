from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import urllib.parse
from collections import Counter

# Importaciones de LangChain/LangGraph
from langchain_core.messages import AIMessage
from app.core.graph_builder import app_workflow, db_path
from database import supabase 
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

# Importamos la función de sincronización de event_api
from app.api.event_api import get_cart_from_supabase

router = APIRouter()

class ChatRequest(BaseModel):
    user_id: str
    message: str
    customer_data: dict = None

# --- FUNCIÓN AUXILIAR: GENERAR LINK WHATSAPP ---
def generar_link_pedido(productos_detalle: list, customer: dict = None) -> str:
    if not productos_detalle:
        return "" 
    
    lineas = []
    total = 0
    for p in productos_detalle:
        lineas.append(f"- {p['name']} x{p['qty']} (${p['price']}) — ${p['subtotal']}")
        total += p['subtotal']
    
    # Datos del cliente para el mensaje
    datos_cliente = ""
    if customer and customer.get("nombre"):
        datos_cliente = f"\n\n*Cliente:* {customer['nombre']}\n*📍:* {customer.get('localidad', 'No especificada')}\n*📞:* {customer.get('telefono', '')}"

    texto = f"¡Hola Osvaldo! Este es mi pedido para OLB Dental:\n\n" + "\n".join(lineas) + f"\n\n*TOTAL: ${total:,.2f}*" + datos_cliente
    return f"https://wa.me/5493513590425?text={urllib.parse.quote(texto)}"

# --- RUTA 1: CHAT PRINCIPAL ---
@router.post("/chat")
async def chat(req: ChatRequest):
    try:
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            
            # 1. SINCRONIZACIÓN: Traemos la verdad de Supabase antes de hablar
            productos_detalle, total_final, nombres_carrito = await get_cart_from_supabase(req.user_id)
            
            # Actualizamos el estado interno de Osvi con la realidad de la DB
            # IMPORTANTE: Agregamos user_id al estado para que nodes.py lo pueda leer
            info_contexto = f"(Sistema: Carrito actual en DB: {nombres_carrito}. Usuario: {req.customer_data})"
            await app_bot.aupdate_state(config, {
                "cart": nombres_carrito,
                "total_price": total_final,
                "user_id": req.user_id,  # <--- SE AGREGA AQUÍ
                "messages": [{"role": "system", "content": info_contexto}]
            }, as_node="agent")

            final_response = "Lo siento, hubo un problema. ¿Podés repetirlo?"
            
            # 2. Ejecutamos el streaming del grafo
            # PASO CLAVE: Pasamos el user_id en el input inicial para los nodos
            inputs = {
                "messages": [{"role": "user", "content": req.message}],
                "user_id": req.user_id  # <--- SE AGREGA AQUÍ
            }

            async for output in app_bot.astream(inputs, config=config):
                for node_name, state_update in output.items():
                    if "messages" in state_update:
                        msg = state_update["messages"][-1]
                        if isinstance(msg, AIMessage) and msg.content:
                            final_response = msg.content

            # 3. Post-sincronización (por si Osvi agregó cosas vía herramientas)
            productos_detalle, total_final, nombres_carrito = await get_cart_from_supabase(req.user_id)

            # 4. Construimos la acción para el Frontend
            action = {"type": "none", "products": [], "total": 0}
            if nombres_carrito:
                action = {
                    "type": "open_whatsapp",
                    "url": generar_link_pedido(productos_detalle, req.customer_data),
                    "products": productos_detalle, 
                    "total": total_final
                }

            return {
                "response": final_response,
                "user_id": req.user_id,
                "action": action,
                "cart_count": len(nombres_carrito),
                "total": total_final
            }

    except Exception as e:
        print(f"❌ Error crítico en chat_api: {e}")
        return {"response": "Che, se me trabó el serrucho. ¿Me hablás de nuevo?", "action": {"type": "none"}}

# --- RUTA 2: RESET TOTAL ---
@router.post("/clear_cart")
async def clear_cart(req: ChatRequest):
    try:
        # Borramos en Supabase
        supabase.table("cart_items").delete().eq("user_id", req.user_id).execute()
        
        # Borramos en la memoria de LangGraph
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            await app_bot.aupdate_state(config, {
                "cart": [], 
                "messages": [], 
                "total_price": 0,
                "user_id": req.user_id # Reseteamos ID también
            }, as_node="agent") 
        return {"status": "success"}
    except Exception as e:
        print(f"❌ Error vaciando: {e}")
        return {"status": "error"}