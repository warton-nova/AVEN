import os
import requests
from fastapi import APIRouter, Body, HTTPException, BackgroundTasks
import datetime
import urllib.parse
from database import supabase
# import smtplib                            # para enviar Gmail     
# from email.mime.text import MIMEText      # para enviar Gmail

router = APIRouter()


def enviar_notificaciones_invisibles(nro_pedido, customer, items, total):
    """
    Envía alertas a la tienda vía Telegram de forma asíncrona.
    Ahora recibe datos estructurados para armar un ticket profesional.
    """
    print(f"--- 🔔 Iniciando Notificaciones para #ORD-{nro_pedido} ---")

    tg_token = os.getenv("TELEGRAM_TOKEN")
    tg_chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if tg_token and tg_chat_id:
        try:
            # Extraemos el email (si no existe, ponemos 'N/A')
            email_cliente = customer.get('email', 'N/A')

            linea = "━━━━━━━━━━━━━━━━"
            
            # 1. Construimos el mensaje con los datos que AHORA SÍ recibe la función
            tg_text = (
                f"🦷 *NUEVO PEDIDO: OLB DENTAL*\n"
                f"📦 *#ORD-{nro_pedido}*\n"
                f"{linea}\n"
                f"👤 *Cliente:* {customer.get('nombre', 'N/A')}\n"
                f"📞 *Tel:* {customer.get('telefono', 'N/A')}\n"
                f"📧 *Email:* {email_cliente}\n"
                f"📍 *Loc:* {customer.get('localidad', 'N/A')}\n\n"
                f"🛒 *DETALLE DEL PEDIDO:*\n"
            )

            # 2. Iteramos los items (que vienen de items_for_history)
            for prod in items:
                # Usamos los nombres de llaves que definiste en el router: name, qty, subtotal
                tg_text += f"• {prod['name']} (x{prod['qty']}) - ${prod['subtotal']:,.2f}\n"

            # 3. Pie del mensaje
            tg_text += (
                f"\n{linea}\n"
                f"💰 *TOTAL A COBRAR: ${total:,.2f}*\n"
                f"{linea}"
            )

            url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
            payload = {
                "chat_id": tg_chat_id, 
                "text": tg_text, 
                "parse_mode": "Markdown"
            }
            
            response = requests.post(url, json=payload, timeout=10)
            
            if response.ok:
                print(f"🚀 Notificación Telegram enviada: Pedido #ORD-{nro_pedido}")
            else:
                print(f"⚠️ Telegram rechazó el mensaje: {response.text}")

        except Exception as e:
            print(f"⚠️ Error crítico en Telegram: {str(e)}")

    '''  PROBLEMAS CON LOS PUERTOS BLOQUEADOS POR GMAIL. Ver plataforma Resend.com como alternativa
    # --- 2. EMAIL (GMAIL SMTP con TLS) ---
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

            # Cambiamos a puerto 587 con STARTTLS (Más compatible con Render)
            with smtplib.SMTP('smtp.gmail.com', 587) as server:
                server.starttls() # Cifrado seguro
                server.login(em_user, em_pass)
                server.send_message(msg)
            print(f"📧 Email enviado con éxito: Pedido #{nro_pedido}")
        except Exception as e:
            print(f"⚠️ Error Email detalle: {e}")
    '''


@router.post("/confirm_order")
async def confirm_order(background_tasks: BackgroundTasks, payload: dict = Body(...)):
    print(f"--- 🔔 Iniciando router confirm_order")
    print("🔥 [PASO 1] Recibí el pedido en el Backend", flush=True)
    
    user_id = payload.get("user_id")
    customer = payload.get("customer_data")
    print(f"🔥 [PASO 2] User: {user_id} | Cliente: {customer.get('nombre') if customer else 'N/A'}", flush=True)
    
    if not user_id or not customer:
        print("❌ [ERROR] Faltan datos en el payload", flush=True)
        raise HTTPException(status_code=400, detail="Faltan datos de usuario o cliente")

    try:
        # 1. Obtener items
        print("🔍 [PASO 3] Consultando carrito en Supabase...", flush=True)
        res_cart = supabase.table("cart_items").select("*").eq("user_id", user_id).execute()
        items_actuales = res_cart.data
        print(f"📦 [PASO 4] Items encontrados: {len(items_actuales) if items_actuales else 0}", flush=True)

        if not items_actuales:
            print("⚠️ [AVISO] Carrito vacío, abortando", flush=True)
            return {"status": "error", "message": "El carrito está vacío"}

        # 2. Procesar Totales
        items_for_history = []
        total_pedido = 0
        cliente_nombre = customer.get('nombre', 'N/A')
        
        wa_text = f"🦷 *NUEVO PEDIDO: OLB DENTAL*\n━━━━━━━━━━━━━━━━\n"
        # ... (tu lógica de armado de texto queda igual) ...
        for item in items_actuales:
            name = item.get("product_name", "Producto")
            price = float(item.get("price") or 0)
            qty = int(item.get("quantity") or 1)
            subtotal = price * qty
            total_pedido += subtotal
            items_for_history.append({"name": name, "price": price, "qty": qty, "subtotal": subtotal})
            wa_text += f"• {name} (x{qty})\n  _Subtotal: ${subtotal:,.2f}_\n"

        wa_text += f"\n━━━━━━━━━━━━━━━━\n💰 *TOTAL PEDIDO: ${total_pedido:,.2f}*"

        # 3. Nro de Pedido
        ahora = datetime.datetime.now()
        nro_pedido = f"{ahora.day}{ahora.minute}{user_id[-3:].upper()}"
        print(f"🆔 [PASO 5] Generado Nro Pedido: {nro_pedido}", flush=True)

        # 4. Registrar en Supabase
        print("💾 [PASO 6] Insertando pedido en tabla 'pedidos'...", flush=True)
        supabase.table("pedidos").insert({
            "nro_pedido": nro_pedido,
            "user_id": user_id,
            "customer_name": cliente_nombre,
            "customer_phone": customer.get('telefono'),
            "customer_email": customer.get('email'),
            "address": customer.get('localidad'),
            "items": items_for_history,
            "total": total_pedido,
            "status": "PENDIENTE_PAGO"
        }).execute()
        print("✅ [PASO 7] Pedido guardado en DB", flush=True)

        # 🔥 5. DISPARAR NOTIFICACIONES (CORREGIDO)
        # IMPORTANTE: NO llamar a la función directo, usar background_tasks
        print("🕒 [PASO 8] Programando notificaciones en segundo plano...", flush=True)
        
        background_tasks.add_task(
            enviar_notificaciones_invisibles, 
            nro_pedido,         # 1er parámetro
            customer,           # 2do parámetro (diccionario con nombre, tel, mail, localidad)
            items_for_history,  # 3er parámetro (lista de productos con name, qty, subtotal)
            total_pedido        # 4to parámetro (el monto final)
        )

        # 6. Limpiar carrito
        print("🧹 [PASO 9] Limpiando carrito temporal...", flush=True)
        supabase.table("cart_items").delete().eq("user_id", user_id).execute()

        # 7. Respuesta al Frontend
        print("🏁 [PASO 10] Enviando respuesta exitosa al Navegador!", flush=True)
        return {
            "status": "success",
            "nro_pedido": nro_pedido,
            "total": total_pedido
        }

    except Exception as e:
        print(f"❌ [ERROR CRÍTICO] en orders_api: {str(e)}", flush=True)
        return {"status": "error", "message": f"Error interno: {str(e)}"}