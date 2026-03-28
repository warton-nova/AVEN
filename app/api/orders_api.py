import os
import requests
import smtplib
from fastapi import APIRouter, Body, HTTPException
import datetime
import urllib.parse
from database import supabase
from email.mime.text import MIMEText

router = APIRouter()


def enviar_notificaciones_invisibles(wa_text, nro_pedido, cliente_nombre):
    # 1. Telegram
    tg_token = os.getenv("TELEGRAM_TOKEN")
    tg_chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if tg_token and tg_chat_id:
        try:
            url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
            payload = {"chat_id": tg_chat_id, "text": wa_text, "parse_mode": "Markdown"}
            requests.post(url, json=payload, timeout=8)
        except Exception as e:
            print(f"⚠️ Error Telegram: {e}")

    # 2. Email
    em_user = os.getenv("EMAIL_USER")
    em_pass = os.getenv("EMAIL_PASS")
    em_admin = os.getenv("EMAIL_ADMIN")
    if em_user and em_pass and em_admin:
        try:
            asunto = f"📦 NUEVO PEDIDO #{nro_pedido} - {cliente_nombre}"
            msg = MIMEText(wa_text)
            msg['Subject'] = asunto
            msg['From'] = em_user
            msg['To'] = em_admin
            with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
                server.login(em_user, em_pass)
                server.send_message(msg)
        except Exception as e:
            print(f"⚠️ Error Email: {e}")


@router.post("/confirm_order")
async def confirm_order(payload: dict = Body(...)):
    user_id = payload.get("user_id")
    customer = payload.get("customer_data")
    
    if not user_id or not customer:
        raise HTTPException(status_code=400, detail="Faltan datos de usuario o cliente")

    try:
        # 1. Obtener items del carrito temporal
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
            # Sincronizado con tus columnas reales
            name = item.get("product_name", "Producto")
            price = float(item.get("price") or 0)
            qty = int(item.get("quantity") or 1)
            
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
        wa_text += f"💰 *TOTAL PEDIDO: ${total_pedido:,.2f}*"

        # 3. Generar Nro de Pedido único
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

        # 5. Limpiar carrito temporal en la DB
        supabase.table("cart_items").delete().eq("user_id", user_id).execute()

        # 6. Preparar URL de WhatsApp para la tienda
        nro_tienda = "5493513590425" 
        wa_url = f"https://wa.me/{nro_tienda}?text={urllib.parse.quote(wa_text)}"

        return {
            "status": "success",
            "nro_pedido": nro_pedido,
            "total": total_pedido,
            "whatsapp_url": wa_url
        }

    except Exception as e:
        print(f"❌ Error en orders_api: {str(e)}")
        return {"status": "error", "message": "No se pudo procesar el pedido"}