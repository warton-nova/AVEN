from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import urllib.parse
from collections import Counter

# Importaciones de LangChain/LangGraph para manejo de mensajes
from langchain_core.messages import AIMessage

# Importaciones de Core y Services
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
        # Consultamos precios actualizados para el link final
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

# --- RUTA 1: CHAT PRINCIPAL (CON SOPORTE PARA TOOLS) ---
@router.post("/chat")
async def chat(req: ChatRequest):
    try:
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            # Compilamos el bot con la memoria SQLite
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            inputs = {"messages": [{"role": "user", "content": req.message}]}
            
            final_response = "Lo siento, hubo un problema al procesar tu mensaje. ¿Podés repetirlo?"

            # Procesamos el flujo asíncrono del grafo
            async for output in app_bot.astream(inputs, config=config):
                for node_name, state_update in output.items():
                    if "messages" in state_update:
                        msg = state_update["messages"][-1]
                        
                        # Capturamos solo mensajes de texto finales de la IA
                        # Ignoramos llamadas a herramientas (tool_calls) para la respuesta al usuario
                        if isinstance(msg, AIMessage) and msg.content:
                            final_response = msg.content

            # Obtenemos el estado final para actualizar el carrito en el frontend
            state = await app_bot.aget_state(config)
            current_cart = state.values.get("cart", []) if state.values else []
            
            if not current_cart:
                action = {"type": "clear_cart"}
            else:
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
        raise HTTPException(status_code=500, detail="Error en el motor de Osvi")

# --- RUTA 2: VACIAR CARRITO / RESET ---
@router.post("/clear_cart")
async def clear_cart(req: ChatRequest):
    try:
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            
            # Limpiamos todo el estado del hilo de conversación
            await app_bot.aupdate_state(config, {
                "cart": [], 
                "messages": [], 
                "found_products": [],
                "last_category": None
            }) 
            
        return {"status": "success", "message": "Memoria de Osvi reseteada."}
    except Exception as e:
        print(f"❌ Error vaciando: {e}")
        raise HTTPException(status_code=500, detail=str(e))