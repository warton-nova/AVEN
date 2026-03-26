import re
import os
from langchain_core.messages import SystemMessage, ToolMessage
from langchain_core.tools import tool
from app.core.llm_client import LLMClient 
from app.core.prompt_loader import PromptLoader 
from database import supabase 

llm_instance = LLMClient()
prompt_loader = PromptLoader()

# --- 1. HERRAMIENTAS (TOOLS) ---

@tool
def buscar_productos_supabase(query: str):
    """Busca productos en el catálogo oficial de OLB Dental."""
    try:
        res = supabase.table("products").select("*").or_(
            f"nombre.ilike.%{query}%,categoria.ilike.%{query}%,marca.ilike.%{query}%"
        ).limit(10).execute()
        return res.data if res.data else "No se encontraron productos."
    except Exception as e:
        return f"Error en búsqueda: {str(e)}"

@tool
def gestionar_carrito_supabase(nombre_producto: str, accion: str, user_id: str):
    """
    Agrega o quita productos del pedido. 
    user_id: ID técnico del usuario (u_...). 
    accion: 'agregar' o 'quitar'.
    """
    try:
        if accion == "agregar":
            # 1. BUSQUEDA OBLIGATORIA DEL PRECIO REAL EN EL CATÁLOGO
            res_p = supabase.table("products").select("nombre, precio").ilike("nombre", f"%{nombre_producto}%").limit(1).execute()
            
            if not res_p.data:
                return f"No encontré '{nombre_producto}' en el catálogo. ¿Podés ser más específico?"

            prod_real = res_p.data[0]['nombre']
            precio_real = float(res_p.data[0]['precio'])

            # 2. VERIFICAR SI YA EXISTE PARA SUMAR (EVITAR REPETIDOS)
            res_cart = supabase.table("cart_items").select("*").eq("user_id", user_id).eq("product_name", prod_real).execute()
            
            if res_cart.data:
                nueva_qty = res_cart.data[0]['quantity'] + 1
                supabase.table("cart_items").update({"quantity": nueva_qty}).eq("id", res_cart.data[0]['id']).execute()
                return f"✅ Sumé otra unidad de '{prod_real}'. Ahora tenés {nueva_qty}."
            else:
                # 3. INSERTAR NUEVO CON EL PRECIO REAL Y EL ID TÉCNICO
                supabase.table("cart_items").insert({
                    "user_id": user_id, 
                    "product_name": prod_real, 
                    "quantity": 1, 
                    "price": precio_real
                }).execute()
                return f"✅ Agregué '{prod_real}' al pedido (${precio_real})."

        elif accion == "quitar":
            supabase.table("cart_items").delete().eq("user_id", user_id).ilike("product_name", f"%{nombre_producto}%").execute()
            return f"🗑️ Quité '{nombre_producto}' del pedido."

    except Exception as e:
        return f"Error técnico en la base de datos: {str(e)}"

tools_list = [buscar_productos_supabase, gestionar_carrito_supabase]

# --- 2. NODO DEL AGENTE (Cerebro) ---
def llm_node(state):
    identity = prompt_loader.load("identity.txt")
    rules = prompt_loader.load("rules.txt")
    
    # Extraemos el ID del estado (ahora que state.py lo permite)
    user_id = state.get("user_id", "u_desconocido")
    cart = state.get("cart", [])
    
    # Le recordamos a Osvi quién es el usuario y qué tiene puesto
    system_prompt = (
        f"{identity}\n\n"
        f"CONTEXTO ACTUAL:\n"
        f"- ID de Usuario (user_id): {user_id}\n"
        f"- Carrito en memoria: {cart}\n\n"
        f"REGLA CRÍTICA: Al usar herramientas de carrito, siempre pasá el user_id: {user_id}\n"
        f"{rules}"
    )

    model = llm_instance.get_model().bind_tools(tools_list)
    # Combinamos el sistema con el historial de mensajes
    messages = [SystemMessage(content=system_prompt)] + state["messages"]
    
    return {"messages": [model.invoke(messages)]}

# --- 3. NODO DE HERRAMIENTAS (El "Soldador" de datos) ---
def tool_node(state):
    last_message = state["messages"][-1]
    # Recuperamos el ID real que viene desde el State (inyectado en chat_api)
    user_id_real = state.get("user_id", "u_error_fatal")
    
    results = []
    for tool_call in last_message.tool_calls:
        t_name = tool_call["name"]
        t_args = tool_call["args"].copy()
        
        # FIX DE SEGURIDAD: Pisamos cualquier valor que Osvi haya inventado con el ID real
        if t_name == "gestionar_carrito_supabase":
            t_args["user_id"] = user_id_real
            print(f"🛠️ Tool Ejecutada: {t_name} para el usuario {user_id_real}")
            data = gestionar_carrito_supabase.invoke(t_args)
        else:
            data = buscar_productos_supabase.invoke(t_args)
            
        results.append(ToolMessage(tool_call_id=tool_call["id"], content=str(data)))
    
    return {"messages": results}