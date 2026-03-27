from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from collections import Counter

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

# --- FUNCIONES DE SOPORTE PARA SUPABASE ---

async def get_cart_from_supabase(user_id: str):
    """Trae el carrito real desde la tabla cart_items"""
    res = supabase.table("cart_items").select("*").eq("user_id", user_id).execute()
    items = res.data
    
    lista_detallada = []
    total_acumulado = 0
    # Creamos una lista simple de nombres para el estado de LangGraph
    nombres_simples = []

    for item in items:
        subtotal = float(item['price']) * int(item['quantity'])
        total_acumulado += subtotal
        nombres_simples.extend([item['product_name']] * int(item['quantity']))
        lista_detallada.append({
            "name": item['product_name'],
            "qty": item['quantity'],
            "price": float(item['price']),
            "subtotal": subtotal
        })
    
    return lista_detallada, total_acumulado, nombres_simples

async def add_item_to_supabase(user_id: str, product_name: str):
    """Inserta o actualiza un producto en el carrito de Supabase"""
    # 1. Buscamos el precio real en la tabla de productos
    prod_res = supabase.table("products").select("precio").eq("nombre", product_name).single().execute()
    if not prod_res.data:
        return
    
    precio = float(prod_res.data['precio'])

    # 2. Verificamos si ya existe en el carrito para este usuario
    cart_res = supabase.table("cart_items").select("*").eq("user_id", user_id).eq("product_name", product_name).execute()
    
    if cart_res.data:
        # Update: Incrementamos cantidad
        new_qty = cart_res.data[0]['quantity'] + 1
        supabase.table("cart_items").update({"quantity": new_qty}).eq("id", cart_res.data[0]['id']).execute()
    else:
        # Insert: Nuevo item
        supabase.table("cart_items").insert({
            "user_id": user_id,
            "product_name": product_name,
            "quantity": 1,
            "price": precio
        }).execute()

@router.post("/event")
async def handle_event(req: EventRequest):
    try:
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            
            res_text = ""
            
            # --- PROCESAMIENTO DE EVENTOS ---
            
            if req.type == "add_to_cart":
                if req.product_name:
                    await add_item_to_supabase(req.user_id, req.product_name)
                    res_text = f"✅ **{req.product_name}** agregado al pedido."

            elif req.type == "clear_cart":
                supabase.table("cart_items").delete().eq("user_id", req.user_id).execute()
                res_text = "🗑️ Tu pedido ha sido vaciado completamente."

            elif req.type == "view_cart":
                res_text = "Aquí tienes el resumen de tu pedido:"

            elif req.type == "category_click":
                cat = req.category or "esta sección"
                res_text = f"¡Excelente elección! La sección de **{cat}** tiene productos de alta calidad."

            # --- SINCRONIZACIÓN FINAL ---
            # Obtenemos la foto actual de la verdad desde Supabase
            productos_detalle, total_final, nombres_carrito = await get_cart_from_supabase(req.user_id)

            # Actualizamos el estado de Osvi para que "sepa" lo que hay en Supabase
            sys_msg = f"(Sistema: Sincronización post-{req.type}. Carrito en DB: {nombres_carrito})"
            await app_bot.aupdate_state(config, {
                "cart": nombres_carrito,
                "total_price": total_final,
                "messages": [{"role": "system", "content": sys_msg}]
            }, as_node="agent")

            return {
                "status": "success",
                "response": res_text,
                "cart_count": len(nombres_carrito),
                "total": total_final,
                "action": {
                    "type": "open_cart" if req.type in ["add_to_cart", "view_cart", "clear_cart"] else "none",
                    "products": productos_detalle,
                    "total": total_final
                }
            }

    except Exception as e:
        print(f"❌ Error en event_api: {e}")
        return {"status": "error", "message": str(e)}
    

@router.post("/migrate_cart")
async def migrate_cart(req: MigrateRequest):
    try:
        if not req.old_id or not req.new_id or req.old_id == req.new_id:
            return {"status": "skipped", "reason": "IDs inválidos o iguales"}

        print(f"🚚 Migrando pedido de {req.old_id} a {req.new_id}...")

        # Ejecutamos el UPDATE en la tabla de Supabase
        res = supabase.table("cart_items")\
            .update({"user_id": req.new_id})\
            .eq("user_id", req.old_id)\
            .execute()
        
        return {
            "status": "success", 
            "migrated_items": len(res.data),
            "new_id": req.new_id
        }
    except Exception as e:
        print(f"❌ Error en migrate_cart: {e}")
        return {"status": "error", "message": str(e)}