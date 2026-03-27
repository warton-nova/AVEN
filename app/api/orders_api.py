from fastapi import APIRouter, Body, HTTPException
import datetime
import urllib.parse
from database import supabase # Importamos tu conexión central

router = APIRouter()

@router.post("/confirm_order")
async def confirm_order(payload: dict = Body(...)):
    user_id = payload.get("user_id")
    customer = payload.get("customer_data")
    
    if not user_id or not customer:
        raise HTTPException(status_code=400, detail="Faltan datos de usuario o cliente")

    try:
        # 1. Obtener items del carrito temporal
        # Asegúrate de que el nombre de la tabla sea 'cart_items'
        res_cart = supabase.table("cart_items").select("*").eq("user_id", user_id).execute()
        items_actuales = res_cart.data

        if not items_actuales:
            return {"status": "error", "message": "El carrito está vacío"}

        # 2. Procesar Totales y Mensaje de WhatsApp
        items_for_history = []
        total_pedido = 0
        
        wa_text = f"🦷 *NUEVO PEDIDO: OLB DENTAL*\n"
        wa_text += f"━━━━━━━━━━━━━━━━\n"
        wa_text += f"👤 *Cliente:* {customer.get('nombre', 'N/A')}\n"
        wa_text += f"📞 *WhatsApp:* {customer.get('telefono', 'N/A')}\n"
        wa_text += f"📍 *Entrega:* {customer.get('localidad', 'N/A')}\n"
        wa_text += f"━━━━━━━━━━━━━━━━\n\n"

        for item in items_actuales:
            # Soporte para nombres de columnas español/inglés
            name = item.get("name") or item.get("nombre", "Producto")
            price = float(item.get("precio") or item.get("price") or 0)
            qty = int(item.get("qty") or 1)
            subtotal = price * qty
            total_pedido += subtotal
            
            items_for_history.append({
                "name": name,
                "price": price,
                "qty": qty,
                "subtotal": subtotal
            })
            wa_text += f"• {name} (x{qty})\n  _Subtotal: ${subtotal:,.2f}_\n"

        wa_text += f"\n━━━━━━━━━━━━━━━━\n"
        wa_text += f"💰 *TOTAL ESTIMADO: ${total_pedido:,.2f}*"

        # 3. Generar Nro de Pedido
        ahora = datetime.datetime.now()
        nro_pedido = f"{ahora.day}{ahora.minute}{user_id[-3:].upper()}"

        # 4. Registrar en Supabase (Tabla pedidos)
        supabase.table("pedidos").insert({
            "nro_pedido": nro_pedido,
            "user_id": user_id,
            "customer_name": customer.get('nombre'),
            "customer_phone": customer.get('telefono'),
            "address": customer.get('localidad'),
            "items": items_for_history,
            "total": total_pedido,
            "status": "PENDIENTE_PAGO"
        }).execute()

        # 5. Limpiar carrito temporal
        supabase.table("cart_items").delete().eq("user_id", user_id).execute()

        # 6. Preparar URL de WhatsApp (Tu nro de tienda)
        nro_tienda = "5493513590425" 
        wa_url = f"https://wa.me/{nro_tienda}?text={urllib.parse.quote(wa_text)}"

        return {
            "status": "success",
            "nro_pedido": nro_pedido,
            "items": items_for_history,
            "total": total_pedido,
            "whatsapp_url": wa_url
        }

    except Exception as e:
        print(f"❌ Error en orders_api: {str(e)}")
        return {"status": "error", "message": "No se pudo procesar el pedido"}