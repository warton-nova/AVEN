from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from collections import Counter
import urllib.parse

# Importamos el grafo, la base de datos y la memoria
from app.core.graph_builder import app_workflow, db_path
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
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
            # Compilamos con el checkpointer para acceder a la memoria del usuario
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            
            # 1. Recuperar estado actual
            state = await app_bot.aget_state(config)
            current_cart = state.values.get("cart", []) if state.values else []

            # --- CASO 1: CLICK EN CATEGORÍA ---
            if req.type == "category_click":
                cat = req.category or "esta sección"
                res_text = f"¡Excelente elección! La sección de **{cat}** tiene productos de alta calidad."
                
                # Le avisamos a Osvi qué está viendo el usuario
                await app_bot.aupdate_state(config, {
                    "messages": [{"role": "system", "content": f"(Sistema: El usuario entró a la categoría {cat})"}]
                }, as_node="agent")
                
                return {"status": "success", "response": res_text}
            
            # --- CASO 2: CLICK EN PRODUCTO (DETALLES) ---
            elif req.type == "product_click":
                try:
                    if req.product_id:
                        res = supabase.table("products").select("*").eq("id", req.product_id).execute()
                    else:
                        res = supabase.table("products").select("*").ilike("nombre", f"%{req.product_name}%").execute()
                    p_info = res.data[0] if res.data else None
                except:
                    p_info = None

                nombre = p_info.get('nombre', 'Producto') if p_info else "Producto"
                precio = p_info.get('precio', 'Consultar')
                res_text = f"🔍 Viendo detalles de **{nombre}** (${precio})."

                # Sincronizamos con el cerebro de Osvi
                await app_bot.aupdate_state(config, {
                    "messages": [{"role": "system", "content": f"(Sistema: El usuario está viendo el producto {nombre})"}]
                }, as_node="agent")
                
                return {"status": "success", "response": res_text}

            # --- CASO 3: AGREGAR AL CARRITO / VER CARRITO ---
            elif req.type in ["add_to_cart", "view_cart"]:
                if req.type == "add_to_cart":
                    p_name = req.product_name or "Producto"
                    current_cart.append(p_name)
                    res_text = f"✅ **{p_name}** agregado al pedido."
                    # El mensaje clave para que Osvi no se cuelgue:
                    osvi_memory_update = {"role": "system", "content": f"(Sistema: El usuario agregó {p_name} mediante un botón. El carrito actual tiene: {current_cart})"}
                else:
                    res_text = "Aquí tienes el resumen de tu pedido:"
                    osvi_memory_update = {"role": "system", "content": "(Sistema: El usuario pidió ver el carrito)"}

                # Cálculo de totales (Lógica de negocio)
                conteo = Counter(current_cart)
                try:
                    res_prices = supabase.table("products").select("nombre, precio").in_("nombre", list(conteo.keys())).execute()
                    precios_db = {p['nombre']: p['precio'] for p in res_prices.data}
                except:
                    precios_db = {}

                total = sum(float(precios_db.get(n, 0)) * c for n, c in conteo.items())
                
                # Actualizamos TODO el estado de una
                await app_bot.aupdate_state(config, {
                    "cart": current_cart,
                    "total_price": total,
                    "messages": [osvi_memory_update]
                }, as_node="agent")
                
                return {
                    "status": "success", 
                    "response": res_text,
                    "cart_count": len(current_cart),
                    "total": total
                }

    except Exception as e:
        print(f"❌ Error crítico en event_api: {e}")
        return {"status": "error", "message": str(e)}

@router.get("/cart_status/{user_id}")
async def get_cart_status(user_id: str):
    try:
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            app_bot = app_workflow.compile(checkpointer=memory)
            state = await app_bot.aget_state({"configurable": {"thread_id": user_id}})
            cart = state.values.get("cart", []) if state.values else []
            return {"status": "ok", "count": len(cart)}
    except:
        return {"status": "error", "count": 0}