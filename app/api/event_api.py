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

# Función auxiliar para no repetir lógica de precios
async def get_cart_details(cart_items: list):
    if not cart_items:
        return [], 0
    
    conteo = Counter(cart_items)
    try:
        # Buscamos en Supabase los precios de los productos que están en el carrito
        res = supabase.table("products").select("nombre, precio").in_("nombre", list(conteo.keys())).execute()
        precios_db = {p['nombre']: float(p['precio']) for p in res.data}
    except Exception as e:
        print(f"❌ Error consultando precios: {e}")
        precios_db = {}

    lista_detallada = []
    total_acumulado = 0
    
    for nombre, cantidad in conteo.items():
        precio = precios_db.get(nombre, 0)
        subtotal = precio * cantidad
        total_acumulado += subtotal
        lista_detallada.append({
            "name": nombre,
            "qty": cantidad,
            "price": precio,
            "subtotal": subtotal
        })
    
    return lista_detallada, total_acumulado

@router.post("/event")
async def handle_event(req: EventRequest):
    try:
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            
            # 1. Recuperar estado actual del carrito
            state = await app_bot.aget_state(config)
            current_cart = state.values.get("cart", []) if state.values else []

            # --- LÓGICA SEGÚN EL TIPO DE EVENTO ---
            res_text = ""
            
            if req.type == "category_click":
                cat = req.category or "esta sección"
                res_text = f"¡Excelente elección! La sección de **{cat}** tiene productos de alta calidad."
            
            elif req.type == "product_click":
                res_text = f"🔍 Viendo detalles de **{req.product_name}**."

            elif req.type == "add_to_cart":
                if req.product_name:
                    current_cart.append(req.product_name)
                    res_text = f"✅ **{req.product_name}** agregado al pedido."
            
            elif req.type == "view_cart":
                res_text = "Aquí tienes el resumen de tu pedido:"

            # 2. CALCULAR DESGLOSE FINAL (Para que el frontend no esté vacío)
            productos_detalle, total_final = await get_cart_details(current_cart)

            # 3. ACTUALIZAR ESTADO DE OSVI (Para que el chat sepa qué pasó)
            # Agregamos un mensaje de sistema para que Osvi esté al tanto del clic
            sys_msg = f"(Sistema: El usuario interactuó vía {req.type}. Carrito actual: {current_cart})"
            
            await app_bot.aupdate_state(config, {
                "cart": current_cart,
                "total_price": total_final,
                "messages": [{"role": "system", "content": sys_msg}]
            }, as_node="agent")

            # 4. RESPUESTA PARA EL FRONTEND
            # 'action' es lo que el JS usará para dibujar el modal
            return {
                "status": "success",
                "response": res_text,
                "cart_count": len(current_cart),
                "total": total_final,
                "action": {
                    "type": "open_cart" if req.type in ["add_to_cart", "view_cart"] else "none",
                    "products": productos_detalle,
                    "total": total_final
                }
            }

    except Exception as e:
        print(f"❌ Error en event_api: {e}")
        return {"status": "error", "message": str(e)}