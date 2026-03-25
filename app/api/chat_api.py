from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import urllib.parse
from collections import Counter

# Importaciones de Core y Services
from app.core.graph_builder import app_workflow, db_path
# Importamos la conexión centralizada
from database import supabase 
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

router = APIRouter()

class ChatRequest(BaseModel):
    user_id: str
    message: str

# --- FUNCIÓN AUXILIAR: GENERAR LINK WHATSAPP (CON SUPABASE) ---
def generar_link_pedido(cart_items: list) -> str:
    if not cart_items:
        return "" 
    
    # Consultamos Supabase para obtener los precios actuales de los productos en el carrito
    try:
        response = supabase.table("products").select("nombre, precio").in_("nombre", cart_items).execute()
        productos_data = {p['nombre']: p['precio'] for p in response.data}
    except Exception as e:
        print(f"❌ Error consultando precios en Supabase: {e}")
        productos_data = {}

    conteo = Counter(cart_items)
    total = 0
    lineas = []
    
    for nombre, cant in conteo.items():
        precio = float(productos_data.get(nombre, 0))
        sub = precio * cant
        total += sub
        
        sub_f = int(sub) if sub % 1 == 0 else round(sub, 2)
        lineas.append(f"- {cant}x {nombre} (Sub: ${sub_f})")
    
    total_f = int(total) if total % 1 == 0 else round(total, 2)
    texto = "¡Hola! Este es mi pedido para OLB Dental:\n\n" + "\n".join(lineas) + f"\n\n*TOTAL: ${total_f}*"
    
    # Número de la distribuidora
    return f"https://wa.me/5493513590425?text={urllib.parse.quote(texto)}"

# --- RUTA 1: CHAT PRINCIPAL ---
@router.post("/chat")
async def chat(req: ChatRequest):
    try:
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            inputs = {"messages": [{"role": "user", "content": req.message}]}
            
            final_response = "Lo siento, no pude procesar tu solicitud."

            async for output in app_bot.astream(inputs, config=config):
                for node_name, state_update in output.items():
                    if "messages" in state_update:
                        msg = state_update["messages"][-1]
                        content = msg.content if hasattr(msg, 'content') else msg.get('content')
                        is_ai = (hasattr(msg, 'type') and msg.type == 'ai') or \
                                (isinstance(msg, dict) and msg.get('role') == 'assistant')
                        
                        if content and is_ai:
                            final_response = content

            # Sincronización de Botones post-respuesta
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
        print(f"❌ Error en chat_api: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")

# --- RUTA 2: VACIAR CARRITO (CON RESET DE MEMORIA) ---
@router.post("/clear_cart")
async def clear_cart(req: ChatRequest):
    try:
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            
            # ACTUALIZACIÓN: Quitamos as_node para que el reseteo afecte a todo el hilo de conversación
            await app_bot.aupdate_state(config, {
                "cart": [], 
                "messages": [], 
                "found_products": [],
                "last_category": None
            }) 
            
        return {"status": "success", "message": "Carrito e historial de mensajes eliminados correctamente."}
    except Exception as e:
        print(f"❌ Error vaciando carrito: {e}")
        raise HTTPException(status_code=500, detail=str(e))