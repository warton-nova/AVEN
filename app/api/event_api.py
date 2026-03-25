from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from collections import Counter
import urllib.parse

# Importamos el grafo, la base de datos y la memoria
from app.core.graph_builder import app_workflow, db_path
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
# IMPORTANTE: Usamos la conexión a Supabase
from database import supabase 

router = APIRouter()

class EventRequest(BaseModel):
    user_id: str
    type: str
    category: Optional[str] = None
    product_id: Optional[str] = None
    product_name: Optional[str] = None
    customer_data: Optional[dict] = None

@router.post("/event")
async def handle_event(req: EventRequest):
    try:
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            
            # 1. Recuperar estado actual del usuario
            state = await app_bot.aget_state(config)
            current_cart = state.values.get("cart", []) if state.values else []

            # --- CASO 1: CLICK EN CATEGORÍA ---
            if req.type == "category_click":
                cat = req.category or "esta sección"
                res_text = f"¡Excelente elección! La sección de **{cat}** tiene productos de alta calidad. ¿Buscas algo específico aquí?"
                await app_bot.aupdate_state(config, {"messages": [{"role": "assistant", "content": res_text}]}, as_node="llm")
                return {"status": "success", "response": res_text}
            
            # --- CASO 2: CLICK EN PRODUCTO (DETALLES) ---
            elif req.type == "product_click":
                # Buscamos el producto en Supabase por ID o Nombre
                try:
                    if req.product_id:
                        res = supabase.table("products").select("*").eq("id", req.product_id).execute()
                    else:
                        res = supabase.table("products").select("*").ilike("nombre", f"%{req.product_name}%").execute()
                    
                    p_info = res.data[0] if res.data else None
                except:
                    p_info = None

                nombre = p_info.get('nombre', 'Producto') if p_info else "Producto"
                desc = p_info.get('descripcion', 'Insumo odontológico de alta calidad.') if p_info else ""
                marca = p_info.get('marca', 'Genérica') if p_info else ""
                precio = p_info.get('precio', 'Consultar') if p_info else ""

                res_text = (
                    f"🔍 **Detalles de: {nombre}**\n\n"
                    f"📝 {desc}\n"
                    f"🏢 **Marca:** {marca}\n"
                    f"💰 **Precio unitario:** ${precio}\n\n"
                    "¡Puedes sumarlo a tu pedido con el botón **(+)**!"
                )
                # Actualizamos la memoria del bot para que sepa qué está viendo el usuario
                await app_bot.aupdate_state(config, {"messages": [{"role": "assistant", "content": f"Viendo detalles de {nombre}"}]}, as_node="llm")
                return {"status": "success", "response": res_text}

            # --- CASO 3: AGREGAR AL CARRITO / VER CARRITO ---
            elif req.type in ["add_to_cart", "view_cart"]:
                if req.type == "add_to_cart":
                    product_name = req.product_name or "Producto"
                    current_cart.append(product_name)

                if not current_cart:
                    return {"status": "success", "response": "Tu carrito está vacío.", "action": {"type": "clear_cart"}}

                # Buscamos precios actualizados en Supabase para el resumen
                conteo = Counter(current_cart)
                try:
                    res_prices = supabase.table("products").select("nombre, precio").in_("nombre", list(conteo.keys())).execute()
                    precios_db = {p['nombre']: p['precio'] for p in res_prices.data}
                except:
                    precios_db = {}

                lineas_chat = []
                lineas_wa = []
                total = 0

                for nombre, cant in conteo.items():
                    precio = float(precios_db.get(nombre, 0))
                    sub = precio * cant
                    total += sub
                    p_f = int(precio) if precio % 1 == 0 else precio
                    lineas_chat.append(f"• {cant}x {nombre} | ${p_f} c/u")
                    lineas_wa.append(f"• {cant}x {nombre} (${p_f} c/u)")

                total_f = int(total) if total % 1 == 0 else round(total, 2)
                
                # Datos del Cliente para el link de WhatsApp
                cust = req.customer_data or {}
                n_c = cust.get("nombre", "Cliente")
                t_c = cust.get("telefono", "-")
                l_c = cust.get("localidad", "-")
                e_c = cust.get("email", "-")
                
                texto_wa = (
                    "--- NUEVO PEDIDO ---\n\n"
                    f"CLIENTE: *{n_c}*\nTEL: *{t_c}*\nLOC: *{l_c}*\n\n"
                    "DETALLE:\n" + "\n".join(lineas_wa) + 
                    f"\n\nTOTAL: *${total_f}*"
                )
                link_whatsapp = f"https://wa.me/5493513590425?text={urllib.parse.quote(texto_wa)}"
                
                if req.type == "add_to_cart":
                    res_text = f"✅ **{req.product_name}** agregado.\n\n**Pedido actual:**\n" + "\n".join(lineas_chat) + f"\n\n**TOTAL: ${total_f}**"
                else:
                    res_text = (
                        f"📋 **RESUMEN DE ENTREGA**\n"
                        f"👤 {n_c} | 📞 {t_c}\n📍 {l_c}\n---\n"
                        f"🛒 **PRODUCTOS:**\n" + "\n".join(lineas_chat) + 
                        f"\n\n**TOTAL: ${total_f}**"
                    )

                # Guardamos el carrito actualizado en la memoria de LangGraph
                await app_bot.aupdate_state(config, {
                    "cart": current_cart,
                    "messages": [{"role": "assistant", "content": res_text}]
                }, as_node="llm")
                
                return {
                    "status": "success", 
                    "response": res_text,
                    "action": {
                        "type": "open_whatsapp",
                        "url": link_whatsapp,
                        "count": len(current_cart)
                    }
                }

    except Exception as e:
        print(f"❌ Error en event_api: {e}")
        return {"status": "error", "message": str(e)}

@router.get("/cart_status/{user_id}")
async def get_cart_status(user_id: str):
    try:
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": user_id}}
            state = await app_bot.aget_state(config)
            current_cart = state.values.get("cart", []) if state.values else []
            return {"status": "ok", "count": len(current_cart)}
    except:
        return {"status": "error", "count": 0}