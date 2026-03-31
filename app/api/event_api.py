from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from collections import Counter

# Importamos el grafo, la base de datos y la memoria
from app.core.graph_builder import app_workflow, db_path
from langchain_core.messages import SystemMessage
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from database import supabase 

router = APIRouter()


# --- MODELOS DE DATOS ---

class EventRequest(BaseModel):
    user_id: str
    type: str
    category: Optional[str] = None
    product_id: Optional[str] = None
    product_name: Optional[str] = None
    quantity: Optional[int] = 1

class MigrateRequest(BaseModel):
    old_id: str
    new_id: str
    nro_pedido: str
    customer_data: dict = None


# --- FUNCIONES DE SOPORTE PARA SUPABASE ---

async def get_cart_from_supabase(user_id: str):
    """Trae el carrito real incluyendo el nro_pedido si existe"""
    res = supabase.table("cart_items").select("*").eq("user_id", user_id).execute()
    items = res.data
    
    lista_detallada = []
    total_acumulado = 0
    nombres_simples = []

    for item in items:
        subtotal = float(item['price']) * int(item['quantity'])
        total_acumulado += subtotal
        nombres_simples.extend([item['product_name']] * int(item['quantity']))
        lista_detallada.append({
            "name": item['product_name'],
            "qty": item['quantity'],
            "price": float(item['price']),
            "subtotal": subtotal,
            "nro_pedido": item.get('nro_pedido') # <--- Lo enviamos al frontend
        })
    
    return lista_detallada, total_acumulado, nombres_simples


async def add_item_to_supabase(user_id: str, product_name: str, quantity: int = 1): # <-- Añadimos quantity
    """Inserta o actualiza un producto en el carrito con la cantidad especificada"""
    prod_res = supabase.table("products").select("precio").eq("nombre", product_name).single().execute()
    if not prod_res.data:
        return
    
    precio = float(prod_res.data['precio'])
    cart_res = supabase.table("cart_items").select("*").eq("user_id", user_id).eq("product_name", product_name).execute()
    
    if cart_res.data:
        # Sumamos la cantidad nueva a la que ya existía
        new_qty = cart_res.data[0]['quantity'] + quantity 
        supabase.table("cart_items").update({"quantity": new_qty}).eq("id", cart_res.data[0]['id']).execute()
    else:
        # Insertamos con la cantidad que pidió el usuario
        supabase.table("cart_items").insert({
            "user_id": user_id,
            "product_name": product_name,
            "quantity": quantity, 
            "price": precio
        }).execute()



# --- ENDPOINTS ---

@router.post("/event")  # Verifica si en tu app.js usas /event o /handle_event
async def handle_event(req: EventRequest):
    try:
        # 1. Conexión a la memoria de SQLite (Igual que en migrate_cart)
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            # COMPILAMOS para tener el objeto vivo (app_bot)
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            
            res_text = ""
            
            # --- LÓGICA DE EVENTOS ---
            if req.type == "add_to_cart":
                if req.product_name:
                    # Usamos await para la DB de Supabase
                    await add_item_to_supabase(req.user_id, req.product_name, req.quantity)
                    res_text = f"✅ **{req.product_name}** agregado al pedido."

            elif req.type == "clear_cart":
                # ✅ CORRECCIÓN: Agregamos await para borrar en Supabase
                await supabase.table("cart_items").delete().eq("user_id", req.user_id).execute()
                res_text = "🗑️ Tu pedido ha sido vaciado completamente."

            elif req.type == "view_cart":
                res_text = "Aquí tienes el resumen de tu pedido:"

            elif req.type == "category_click":
                cat = req.category or "esta sección"
                res_text = f"¡Excelente elección! La sección de **{cat}** tiene productos de alta calidad."

            # --- SINCRONIZACIÓN FINAL CON EL AGENTE ---
            # Traemos el estado real de la DB para dárselo a Osvi
            productos_detalle, total_final, nombres_carrito = await get_cart_from_supabase(req.user_id)

            sys_msg = f"(Sistema: Sincronización post-{req.type}. Carrito en DB: {nombres_carrito})"
            
            # ✅ CORRECCIÓN: Usamos app_bot (sincrónico, sin 'a' y sin 'await')
            app_bot.update_state(config, {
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
        print(f"❌ Error en event_api (handle_event): {e}")
        return {"status": "error", "message": str(e)}



@router.post("/migrate_cart")
async def migrate_cart(req: MigrateRequest):
    try:
        if not req.old_id or not req.new_id:
            return {"status": "skipped", "reason": "IDs inválidos"}

        print(f"🚚 Migrando pedido {req.nro_pedido} de {req.old_id} a {req.new_id}...")

        # 1. ACTUALIZACIÓN EN SUPABASE (Lleva await porque es I/O de red)
        res = await supabase.table("cart_items")\
            .update({
                "user_id": req.new_id,
                "nro_pedido": req.nro_pedido
            })\
            .eq("user_id", req.old_id)\
            .execute()
        
        # 2. SINCRONIZACIÓN CON OSVI (Memoria del Agente)
        if req.customer_data:
            print(f"🧠 Sincronizando datos de cliente con Osvi para ID: {req.new_id}", flush=True)

            # Abrimos la conexión a la base de datos de sesiones (SQLite)
            async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
                # COMPILAMOS el grafo para obtener la instancia activa (app_bot)
                app_bot = app_workflow.compile(checkpointer=memory)
                config = {"configurable": {"thread_id": req.new_id}}

                # Inyectamos los datos al estado (SIN await y usando el objeto COMPILADO)
                app_bot.update_state(config, {
                    "user_id": req.new_id,
                    "customer_info": req.customer_data 
                })

                # Mensaje de sistema para que el LLM sepa quién es el usuario (SIN await)
                app_bot.update_state(config, {
                    "messages": [SystemMessage(content=f"SISTEMA: El usuario se ha identificado. Datos: {req.customer_data}")]
                })

        return {
            "status": "success", 
            "nro_pedido": req.nro_pedido,
            "items_actualizados": len(res.data) if res and hasattr(res, 'data') else 0
        }
    except Exception as e:
        # Esto logueará el error real en Render para que no adivinemos más
        print(f"❌ Error en migrate_cart: {e}")
        return {"status": "error", "message": str(e)}