from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
import json
import os
from collections import Counter
import urllib.parse

# Importamos el grafo, la base de datos y la memoria
from app.core.graph_builder import app_workflow, db_path
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

# --- IMPORTACIONES DE TU BUSCADOR ---
from app.services.catalog.product_search import ProductSearch
from app.services.catalog.catalog_loader import CatalogLoader

router = APIRouter()

class EventRequest(BaseModel):
    user_id: str
    type: str
    category: Optional[str] = None
    product_id: Optional[str] = None
    product_name: Optional[str] = None
    customer_data: Optional[dict] = None  # <--- Datos del Modal de Registro

@router.post("/event")
async def handle_event(req: EventRequest):
    print(f"DEBUG: Evento {req.type} para usuario {req.user_id}")
    try:
        async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
            app_bot = app_workflow.compile(checkpointer=memory)
            config = {"configurable": {"thread_id": req.user_id}}
            
            # 1. Recuperar estado actual del usuario
            state = await app_bot.aget_state(config)
            current_cart = state.values.get("cart", []) if state.values else []

            # 2. Preparar buscador y catálogo
            loader = CatalogLoader()
            productos_full = loader.get_all_products()
            buscador_pro = ProductSearch(productos_full)

            # --- CASO 1: CLICK EN CATEGORÍA ---
            if req.type == "category_click":
                cat = req.category or "esta sección"
                res_text = f"¡Excelente elección! La sección de **{cat}** tiene productos de alta calidad. ¿Buscas algo específico aquí?"
                await app_bot.aupdate_state(config, {"messages": [{"role": "assistant", "content": res_text}]}, as_node="llm")
                return {"status": "success", "response": res_text}
            
            # --- CASO 2: CLICK EN PRODUCTO (DETALLES) ---
            elif req.type == "product_click":
                p_info = None
                if req.product_id:
                    p_info = next((p for p in productos_full if str(p.get("id")) == str(req.product_id)), None)
                
                if not p_info and req.product_name:
                    res = buscador_pro.search(req.product_name)
                    p_info = res[0] if res else None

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
                await app_bot.aupdate_state(config, {"messages": [{"role": "assistant", "content": f"Viendo detalles de {nombre}"}]}, as_node="llm")
                return {"status": "success", "response": res_text}

            # --- CASO 3: AGREGAR AL CARRITO ---
            elif req.type == "add_to_cart":
                product_name = req.product_name or "Producto"
                current_cart.append(product_name)
                
                conteo = Counter(current_cart)
                lineas_chat = []
                lineas_wa = []
                total = 0

                for nombre, cant in conteo.items():
                    res = buscador_pro.search(nombre)
                    p_data = res[0] if res else None
                    precio = float(p_data.get("precio", 0)) if p_data else 0
                    sub = precio * cant
                    total += sub
                    p_f = int(precio) if precio % 1 == 0 else precio
                    lineas_chat.append(f"• {cant}x {nombre} | ${p_f} c/u")
                    lineas_wa.append(f"• {cant}x {nombre} (${p_f} c/u)")

                total_f = int(total) if total % 1 == 0 else round(total, 2)
                
                # --- GENERAMOS EL LINK PARA EL BOTÓN VERDE ---
                cust = req.customer_data or {}
                n_c = cust.get("nombre", "Cliente")
                t_c = cust.get("telefono", "-")
                l_c = cust.get("localidad", "-")
                
                texto_wa = f"--- NUEVO PEDIDO ---\n\nCLIENTE: *{n_c}*\nTEL: *{t_c}*\n\nDETALLE:\n" + "\n".join(lineas_wa) + f"\n\nTOTAL: *${total_f}*"
                link_whatsapp = f"https://wa.me/5493513590425?text={urllib.parse.quote(texto_wa)}"
                
                res_text = (
                    f"✅ **{product_name}** agregado.\n\n"
                    f"**Tu pedido actual:**\n" + "\n".join(lineas_chat) + 
                    f"\n\n**TOTAL: ${total_f}**\n"
                    "¿Necesitás algo más o lo enviamos?"
                )

                await app_bot.aupdate_state(config, {
                    "cart": current_cart,
                    "messages": [{"role": "assistant", "content": res_text}]
                }, as_node="llm")
                
                return {
                    "status": "success", 
                    "response": res_text,
                    "action": {
                        "type": "open_whatsapp",
                        "url": link_whatsapp, # <--- AHORA YA NO VA VACÍO
                        "count": len(current_cart)
                    }
                }

            # --- CASO 4: VER CARRITO (RESUMEN FINAL + WHATSAPP) ---
            elif req.type == "view_cart":
                if not current_cart:
                    return {
                        "status": "success", 
                        "response": "🤖 **Tu carrito está vacío.**\n\n¡Elegí algo rico para empezar!",
                        "action": {"type": "clear_cart"} 
                    }
                
                # A. Datos del Cliente (Los 4 Fantásticos)
                cust = req.customer_data or {}
                nombre_c = cust.get("nombre", "Cliente")
                tel_c = cust.get("telefono", "-")  # <--- CORREGIDO
                email_c = cust.get("email", "-")
                loc_c = cust.get("localidad", "-")

                # B. Procesar productos para el resumen
                conteo = Counter(current_cart)
                lineas_chat = []
                lineas_wa = []
                total = 0

                for nombre, cant in conteo.items():
                    res = buscador_pro.search(nombre)
                    p_data = res[0] if res else None
                    precio = float(p_data.get("precio", 0)) if p_data else 0
                    sub = precio * cant
                    total += sub
                    
                    p_f = int(precio) if precio % 1 == 0 else precio
                    lineas_chat.append(f"• {cant}x {nombre} | ${p_f} c/u")
                    lineas_wa.append(f"• {cant}x {nombre} (${p_f} c/u)")

                total_f = int(total) if total % 1 == 0 else round(total, 2)
                
                # C. Construir el mensaje de WhatsApp estructurado
                texto_wa = (
                    "--- NUEVO PEDIDO DE OSVI ---\n\n"
                    f"CLIENTE: *{nombre_c}*\n"
                    f"WHATSAPP: *{tel_c}*\n"  # <--- INCLUIDO EN WA
                    f"EMAIL: {email_c}\n"
                    f"ENTREGA EN: *{loc_c}*\n\n"
                    f"----------------------------\n"
                    "DETALLE DEL PEDIDO:\n" + "\n".join(lineas_wa) + "\n\n"
                    "----------------------------\n"
                    f"TOTAL A PAGAR: *${total_f}*"
                )
                
                # Número de la tienda
                link_whatsapp = f"https://wa.me/5493513590425?text={urllib.parse.quote(texto_wa)}"
                
                # D. Respuesta visual para el chat (Incluyendo el Teléfono)
                res_text = (
                    f"📋 **RESUMEN DE ENTREGA**\n"
                    f"👤 {nombre_c} | 📞 {tel_c}\n"  # <--- CORREGIDO: SE VE EN EL CHAT
                    f"📍 {loc_c} | 📧 {email_c}\n"
                    f"--- \n"
                    f"🛒 **PRODUCTOS:**\n" + 
                    "\n".join(lineas_chat) + 
                    f"\n\n**TOTAL: ${total_f}**\n\n"
                    f"💡 _¿Algo está mal?_ <button onclick='window.editCustomerData()' style='padding:4px 8px; font-size:11px; cursor:pointer; border-radius:4px; border:1px solid #ccc; background:#f9f9f9; font-weight:bold;'>✏️ Corregir mis datos</button>"
                )
                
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
            
            if not current_cart:
                return {"status": "empty", "count": 0}

            # Si hay algo, devolvemos la acción para que el JS dibuje los botones
            return {
                "status": "has_items",
                "count": len(current_cart),
                "action": {
                    "type": "open_whatsapp",
                    "count": len(current_cart)
                    # El link se generará cuando el usuario haga click o ver carrito
                }
            }
    except Exception as e:
        return {"status": "error", "message": str(e)}