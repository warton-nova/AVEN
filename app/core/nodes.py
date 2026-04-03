import re
import os
import datetime
from langchain_core.messages import SystemMessage, ToolMessage
from langchain_core.tools import tool
from app.core.llm_client import LLMClient 
from app.core.prompt_loader import PromptLoader 
from database import supabase
from app.services.nlp.context_builder import get_optimized_context
from app.api.orders_api import enviar_notificaciones_invisibles

llm_instance = LLMClient()
prompt_loader = PromptLoader()


# === 1. HERRAMIENTAS (TOOLS) ===

# --- 1.1 BUSCAR PRODUCTOS SUPABASE ---
@tool
def buscar_productos_supabase(query: str):
    """
    Busca productos en el catálogo dental de OLB.
    ARGUMENTOS:
    - query: El término de búsqueda (ej: 'Resina Filtek').
    ⚠️ IMPORTANTE: Esta herramienta NO acepta 'user_id'. Enviar 'user_id' aquí causará un error de sistema.
    """

    try:
        print(f"Iniciando tool buscar_productos_supabase", flush=True)
        # Limpieza básica y separación por espacios
        keywords = [k.strip() for k in query.split() if len(k) > 2]
        
        # Construimos un filtro dinámico: cada palabra debe estar en nombre, categoria o marca
        # Ejemplo: "resina filtek" -> .ilike(nombre, %resina%).ilike(nombre, %filtek%)
        rpc_query = supabase.table("products").select("*")
        
        for k in keywords:
            # Usamos un filtro 'or' para que la palabra 'k' esté en alguna de las 3 columnas
            rpc_query = rpc_query.or_(f"nombre.ilike.%{k}%,categoria.ilike.%{k}%,marca.ilike.%{k}%")
        
        res = rpc_query.limit(10).execute()
        
        if not res.data:
            return f"No encontré nada con '{query}'. Intentá con menos palabras (ej: solo 'Filtek')."
            
        return res.data
    except Exception as e:
        return f"Error en búsqueda: {str(e)}"


# --- 1.2 GESTIONAR CARRITO SUPABASE ---
@tool
def gestionar_carrito_supabase(nombre_producto: str, accion: str, user_id: str, cantidad: int = 1):
    """
    Registra ventas, cambios o eliminaciones en el pedido del cliente.
    ARGUMENTOS:
    - nombre_producto: Nombre exacto del insumo.
    - accion: 'agregar', 'quitar' o 'eliminar'.
    - user_id: El ID técnico del usuario (u_...). REQUERIDO para que impacte en la DB.
    - cantidad: Número de unidades.
    """

    try:
        print(f"Iniciando tool gestionar_carrito_supabase: {user_id}", flush=True)
        # 1. Búsqueda de identidad del producto
        res_p = supabase.table("products").select("nombre, precio").ilike("nombre", f"%{nombre_producto}%").limit(1).execute()
        
        if not res_p.data:
            return f"No encontré '{nombre_producto}' en el catálogo."

        prod_real = res_p.data[0]['nombre']
        precio_real = float(res_p.data[0]['precio'])

        # 2. Consultar estado actual del carrito
        res_cart = supabase.table("cart_items").select("*").eq("user_id", user_id).eq("product_name", prod_real).execute()
        
        existente = res_cart.data[0] if res_cart.data else None

        if accion == "agregar":
            nueva_qty = (existente['quantity'] + cantidad) if existente else cantidad
            if existente:
                supabase.table("cart_items").update({"quantity": nueva_qty}).eq("id", existente['id']).execute()
            else:
                supabase.table("cart_items").insert({
                    "user_id": user_id, "product_name": prod_real, "quantity": cantidad, "price": precio_real
                }).execute()
            return f"✅ Agregados {cantidad} de '{prod_real}'. Total: {nueva_qty}."

        elif accion == "quitar":
            if not existente:
                return f"No tenés '{prod_real}' en tu carrito."
            
            nueva_qty = existente['quantity'] - cantidad
            if nueva_qty <= 0:
                supabase.table("cart_items").delete().eq("id", existente['id']).execute()
                return f"🗑️ Se eliminó '{prod_real}' del carrito (cantidad llegó a 0)."
            else:
                supabase.table("cart_items").update({"quantity": nueva_qty}).eq("id", existente['id']).execute()
                return f"📉 Resté {cantidad} de '{prod_real}'. Quedan: {nueva_qty}."

        elif accion == "eliminar":
            supabase.table("cart_items").delete().eq("user_id", user_id).eq("product_name", prod_real).execute()
            return f"🗑️ Eliminé por completo '{prod_real}' del pedido."

    except Exception as e:
        return f"Error técnico: {str(e)}"



# --- 1.3 VER CARRITO COMPLETO ---
@tool
def ver_carrito_completo(user_id: str):
    """Muestra la lista total de productos en el carrito del usuario."""
    try:
        print(f"Iniciando tool ver_carrito_completo: {user_id}", flush=True)
        res = supabase.table("cart_items").select("*").eq("user_id", user_id).execute()
        
        if not res.data:
            return "El carrito está vacío."
        
        lista_txt = "DETALLE COMPLETO DEL PEDIDO:\n"
        total_gral = 0
        for i, item in enumerate(res.data, 1):
            subtotal = item['quantity'] * item['price']
            total_gral += subtotal
            lista_txt += f"{i}. {item['product_name']} | Cant: {item['quantity']} | Precio: ${item['price']} | Subtotal: ${subtotal}\n"
        
        lista_txt += f"\nTOTAL PEDIDO: ${total_gral}"
        return lista_txt
        
    except Exception as e:
        return f"Error al recuperar el detalle: {str(e)}"



# --- 1.4 CONFIRMAR PEDIDO DIRECTO ---
@tool
def confirmar_pedido_directo(user_id: str, user_id_nuevo: str, nombre: str, direccion_completa: str, telefono: str, email: str = "N/A"):
    """
    Registra el pedido, limpia el carrito y genera el ticket visual idéntico al Front.
    """
    try:
        # 1. Obtener items del carrito
        res_cart = supabase.table("cart_items").select("*").eq("user_id", user_id).execute()
        items_actuales = res_cart.data
        
        if not items_actuales:
            return "Che, el carrito está vacío. No hay nada que confirmar."

        # 2. Procesar Totales y Estructura del Ticket Visual
        items_for_history = []
        total_pedido = 0
        rows_html = "" # Para el ticket Web (Estilo imagen del Front)
        lista_texto = "" # Para Telegram

        for item in items_actuales:
            name = item.get("product_name")
            price = float(item.get("price") or 0)
            qty = int(item.get("quantity") or 1)
            sub = price * qty
            total_pedido += sub
            items_for_history.append({"name": name, "price": price, "qty": qty, "subtotal": sub})
            
            # FILA HTML ESTILO FRONT: Nombre azul/negrita, Cantidad centro, Subtotal derecha
            rows_html += f"""
            <tr style="border-bottom: 1px solid #f0f0f0;">
                <td style="padding: 10px 5px; color: #007bff; font-weight: bold; font-size: 13px;">{name}</td>
                <td style="padding: 10px 5px; text-align: center;">{qty}</td>
                <td style="padding: 10px 5px; text-align: right;">${sub:,.0f}</td>
            </tr>"""
            
            lista_texto += f"• {name} x{qty}: ${sub:,.0f}\n"

        # 3. Generar Nro de Pedido
        ahora = datetime.datetime.now()
        nro_pedido = f"{ahora.day}{ahora.minute}{user_id[-3:].upper()}"

        # 4. Registrar en Supabase (Se mantiene igual)
        supabase.table("pedidos").insert({
            "nro_pedido": nro_pedido,
            "user_id": user_id_nuevo,
            "customer_name": nombre,
            "customer_phone": telefono,
            "customer_email": email,
            "address": direccion_completa,
            "items": items_for_history,
            "total": total_pedido,
            "status": "PENDIENTE_PAGO"
        }).execute()

        # 5. Notificaciones y 6. Limpiar carrito
        enviar_notificaciones_invisibles(nro_pedido, {"nombre": nombre}, items_for_history, total_pedido)
        supabase.table("cart_items").delete().eq("user_id", user_id).execute()

        # === 7. CONSTRUCCIÓN DEL TICKET MULTICANAL (ESTILO MEJORADO) ===
        
        # Versión HTML: Réplica exacta de la imagen que me pasaste
        ticket_web = f"""<div style="background: #fff; border: 2px solid #28a745; border-radius: 12px; padding: 15px; margin: 10px 0; font-family: sans-serif; box-shadow: 0 4px 10px rgba(0,0,0,0.1); color: #333; max-width: 350px;">
    <div style="display: flex; align-items: center; margin-bottom: 8px; color: #28a745; font-weight: bold; font-size: 16px;">
        <span style="margin-right: 8px;">✅</span> Pedido Confirmado
    </div>
    <hr style="border: 0; border-top: 1px solid #eee; margin-bottom: 12px;">
    <div style="background: #f8f9fa; border-radius: 8px; padding: 12px; margin-bottom: 15px; border: 1px solid #eef0f2;">
        <h4 style="margin: 0 0 8px 0; color: #007bff; font-size: 15px;">Pedido #ORD-{nro_pedido}</h4>
        <p style="margin: 4px 0; font-size: 13px; color: #555;"><strong>Cliente:</strong> {nombre}</p>
        <p style="margin: 4px 0; font-size: 13px; color: #555;"><strong>Entrega:</strong> {direccion_completa}</p>
        <p style="margin: 4px 0; font-size: 13px; color: #555;"><strong>WhatsApp:</strong> {telefono}</p>
    </div>
    <table style="width: 100%; border-collapse: collapse; font-size: 12px;">
        <thead>
            <tr style="color: #888; text-transform: uppercase; border-bottom: 2px solid #eee;">
                <th style="text-align: left; padding-bottom: 5px;">PRODUCTO</th>
                <th style="text-align: center; padding-bottom: 5px;">CANT.</th>
                <th style="text-align: right; padding-bottom: 5px;">SUBTOTAL</th>
            </tr>
        </thead>
        <tbody>
            {rows_html}
        </tbody>
    </table>
    <div style="text-align: right; margin-top: 15px; padding-top: 10px; border-top: 2px solid #333;">
        <span style="font-size: 11px; color: #666; text-transform: uppercase; letter-spacing: 0.5px;">TOTAL PEDIDO:</span>
        <div style="font-size: 24px; font-weight: bold; color: #2c3e50; margin-top: 2px;">${total_pedido:,.0f}</div>
    </div>
</div>"""
        
        ticket_social = (
            f"✅ *Pedido Confirmado #ORD-{nro_pedido}*\n\n"
            f"{lista_texto}\n"
            f"💰 *TOTAL: ${total_pedido:,.0f}*\n"
            f"📍 Envío a: {direccion_completa}\n\n"
            f"¡Gracias por tu compra, {nombre}! 🦷✨"
        )

        # Retorno
        if "u_" in user_id or "cel_" in user_id: 
            # Para la Web, mandamos el HTML entre las etiquetas de control
            return f"{ticket_web}\n\n¡Pedido registrado! Tienes el detalle arriba. Wartie queda a tu disposición. 🦷✨"
        else:
            # Para Telegram, mandamos el texto plano (aquí no suelen ser necesarias las etiquetas, pero podés usarlas)
            return ticket_social

    except Exception as e:
        print(f"Error en confirmar_pedido_directo: {e}", flush=True)
        return f"Hubo un problema al registrar tu pedido: {str(e)}"



# === LISTA DE HERRAMIENTAS (TOOLS) ===
tools_list = [
    buscar_productos_supabase, 
    gestionar_carrito_supabase, 
    ver_carrito_completo, 
    confirmar_pedido_directo
]



# === 2. NODO DEL AGENTE (Cerebro) ===

def llm_node(state):
    # 1. Carga de prompts base
    identity = prompt_loader.load("identity.txt")
    rules = prompt_loader.load("rules.txt")

    # 2. Identificación del usuario y recuperación de datos
    user_id = state.get("user_id", "u_desconocido")
    customer = state.get("customer_info", {}) 

    # 3. Contexto del carrito
    real_cart_context = get_optimized_context(user_id)
    
    # 4. Construcción del bloque de Identidad (Aquí inyectamos la orden)
    if customer and customer.get("nombre"):
        # USAMOS MAYÚSCULAS PARA RESALTAR LA ORDEN TÉCNICA
        identidad_contexto = (
            f"--- DATOS DE CLIENTE VERIFICADOS (NO SOLICITAR) ---\n"
            f"NOMBRE: {customer.get('nombre')}\n"
            f"DIRECCIÓN: {customer.get('direccion')}\n"
            f"TELÉFONO: {customer.get('telefono')}\n"
            f"EMAIL: {customer.get('email', 'N/A')}\n"
            f"--------------------------------------------------\n"
            f"⚠️ INSTRUCCIÓN CRÍTICA DE EJECUCIÓN:\n"
            f"Si el usuario confirma que estos datos son correctos o da luz verde, "
            f"DEBES ejecutar inmediatamente la tool 'confirmar_pedido_directo'. "
            f"No vuelvas a preguntar, usa estos datos exactos. ES OBLIGATORIO.\n"
        )
    else:
        identidad_contexto = (
            f"--- CLIENTE ANÓNIMO ---\n"
            f"ACCIÓN: Debes solicitar Nombre, Dirección y Teléfono antes de cerrar.\n"
        )

    # 5. Construcción del System Prompt Híbrido 
    # TIP: Ponemos las reglas y la identidad AL FINAL para que tengan más peso
    system_prompt = (
        f"{identity}\n\n"
        f"--- ESTADO DEL PEDIDO EN TIEMPO REAL ---\n"
        f"{real_cart_context}\n"
        f"----------------------------------------\n\n"
        f"REGLA CRÍTICA: El ID de este usuario es {user_id}. Úsalo en todas las tools.\n"
        f"{rules}\n\n" # Reglas de comportamiento
        f"{identidad_contexto}" # Última instrucción que lee antes del chat
    )

    # 6. Ejecución del modelo
    model = llm_instance.get_model().bind_tools(tools_list)
    
    # Combinamos System Prompt con historial
    messages = [SystemMessage(content=system_prompt)] + state["messages"]
    
    return {"messages": [model.invoke(messages)]}



# === 3. NODO DE HERRAMIENTAS (El "Soldador" de datos) ===

def tool_node(state):
    last_message = state["messages"][-1]
    user_id_real = state.get("user_id", "u_error_fatal")
    results = []

    for tool_call in last_message.tool_calls:
        t_name = tool_call["name"]
        print(f"Inicia tool_call en nodes.py: {t_name}", flush=True)
        t_args = tool_call["args"].copy()
        
        # 1. INICIALIZACIÓN CRÍTICA: data siempre tiene que tener un valor
        data = "" 

        try:
            if t_name == "gestionar_carrito_supabase":
                t_args["user_id"] = user_id_real
                print(f"⚙️ Invoca gestionar_carrito_supabase: {user_id_real}", flush=True)
                data = gestionar_carrito_supabase.invoke(t_args)
            
            elif t_name == "buscar_productos_supabase":
                # Limpieza proactiva: si Wartie mandó basura, la sacamos
                t_args.pop("user_id", None)
                # Si se olvidó la query pero mandó el nombre por otro lado, lo rescatamos
                if "query" not in t_args:
                    t_args["query"] = t_args.get("nombre_producto", "productos dentales")
                print(f"⚙️ Invoca buscar_productos_supabase", flush=True)
                data = buscar_productos_supabase.invoke(t_args)
            
            elif t_name == "ver_carrito_completo":
                t_args["user_id"] = user_id_real
                print(f"⚙️ Invoca ver_carrito_completo: {user_id_real}", flush=True)
                data = ver_carrito_completo.invoke(t_args)

            elif t_name == "confirmar_pedido_directo":
                # 1. Recuperamos datos del estado
                customer = state.get("customer_info", {})
                
                # 2. Lógica de validación (OR para priorizar Front sobre Chat)
                nombre = customer.get("nombre") or t_args.get("nombre")
                telefono = customer.get("telefono") or t_args.get("telefono")
                localidad = (
                    customer.get("localidad") or 
                    t_args.get("direccion_completa") or 
                    t_args.get("direccion") or 
                    t_args.get("localidad")
                )

                if not all([nombre, telefono, localidad]):
                    data = "Error: Faltan datos (Nombre, Teléfono o Localidad). Pídeselos al usuario."
                else:
                    # Lógica de migración de ID
                    user_id_nuevo = f"cel_{telefono}" if user_id_real.startswith("u_") else user_id_real
                    
                    t_args.update({
                        "user_id": user_id_real,
                        "user_id_nuevo": user_id_nuevo,
                        "nombre": nombre,
                        "telefono": telefono,
                        "direccion_completa": localidad
                    })
                    print(f"⚙️ Invoca confirmar_pedido_directo: {user_id_real}, {user_id_nuevo}", flush=True)
                    data = confirmar_pedido_directo.invoke(t_args)

                    # === PASO EXTRA PARA EL FRONT ===
                    # Si llegamos acá, es porque Supabase no dio error.
                    # Retornamos el mensaje Y el nuevo user_id para que el Front lo guarde
                    return {
                        "messages": [ToolMessage(tool_call_id=tool_call["id"], content=str(data))],
                        "user_id": user_id_nuevo  # <--- Esto actualiza el State de LangGraph
                    }
            
            else:
                print(f"❌ Error: La herramienta '{t_name}' no existe en mi sistema.")
                data = f"Error: La herramienta '{t_name}' no existe en mi sistema."

        except Exception as e:
            # Si algo falla adentro de la ejecución, capturamos el error
            data = f"Error técnico al ejecutar {t_name}: {str(e)}"
            print(f"❌ Error en la ejecución de la tool {t_name}: {e}")

        # 2. SEGURO DE VIDA: Si por alguna razón mística data sigue vacío, le ponemos un fallback
        if not data:
            data = "La operación se realizó pero no devolvió una respuesta confirmada."

        results.append(ToolMessage(tool_call_id=tool_call["id"], content=str(data)))
    
    return {"messages": results}