import re
import os
from collections import Counter
from langchain_core.messages import SystemMessage, ToolMessage
from langchain_core.tools import tool
from app.core.llm_client import LLMClient 
from app.core.prompt_loader import PromptLoader 
from database import supabase 

# --- INSTANCIAS ---
llm_instance = LLMClient()
prompt_loader = PromptLoader()

# --- DEFINICIÓN DE HERRAMIENTAS (TOOLS) ---

@tool
def buscar_productos_supabase(query: str):
    """Consulta el catálogo de OLB Dental por nombre, categoría o marca."""
    try:
        # Búsqueda inteligente en múltiples columnas
        res = supabase.table("products").select("*").or_(
            f"nombre.ilike.%{query}%,categoria.ilike.%{query}%,marca.ilike.%{query}%"
        ).limit(10).execute()
        
        if not res.data:
            return "No se encontraron productos exactos. Sugiere consultar por una categoría general."
        
        return res.data
    except Exception as e:
        return f"Error de conexión con la base de datos: {str(e)}"

@tool
def gestionar_carrito_supabase(nombre_producto: str, accion: str, user_id: str = "u_default"):
    """
    Agrega o quita productos del carrito en la base de datos de Supabase.
    accion: 'agregar' o 'quitar'.
    user_id: El ID único del usuario (obligatorio).
    """
    try:
        if accion == "agregar":
            # 1. Validación de Identidad del Producto
            # Buscamos el nombre exacto y precio real para evitar errores de tipeo
            res_p = supabase.table("products").select("nombre, precio").ilike("nombre", f"%{nombre_producto}%").limit(1).execute()
            
            if not res_p.data:
                return f"No encontré el producto '{nombre_producto}' en el catálogo para agregarlo."

            prod_real = res_p.data[0]['nombre']
            precio = float(res_p.data[0]['precio'])

            # 2. Verificamos si ya existe en el carrito para sumar cantidad
            res_cart = supabase.table("cart_items").select("*").eq("user_id", user_id).eq("product_name", prod_real).execute()
            
            if res_cart.data:
                nueva_qty = res_cart.data[0]['quantity'] + 1
                supabase.table("cart_items").update({"quantity": nueva_qty}).eq("id", res_cart.data[0]['id']).execute()
                return f"✅ Se sumó una unidad de '{prod_real}' al pedido (Total: {nueva_qty})."
            else:
                # 3. Insertamos nuevo registro
                supabase.table("cart_items").insert({
                    "user_id": user_id,
                    "product_name": prod_real,
                    "quantity": 1,
                    "price": precio
                }).execute()
                return f"✅ Se agregó '{prod_real}' al pedido con éxito."

        elif accion == "quitar":
            # Borrado basado en coincidencia de nombre
            supabase.table("cart_items").delete().eq("user_id", user_id).ilike("product_name", f"%{nombre_producto}%").execute()
            return f"🗑️ Se quitó '{nombre_producto}' del pedido."

    except Exception as e:
        print(f"❌ Error en Tool gestionar_carrito: {e}")
        return f"Error técnico al modificar el carrito: {str(e)}"

# Lista consolidada de herramientas
tools_list = [buscar_productos_supabase, gestionar_carrito_supabase]

# --- NODO DEL LLM (EL CEREBRO) ---
def llm_node(state):
    identity = prompt_loader.load("identity.txt")
    rules = prompt_loader.load("rules.txt")
    
    # Extraemos info del estado
    cart = state.get("cart", [])
    user_id = state.get("user_id", "u_default")
    cart_txt = f"Carrito actual en DB: {', '.join(cart)}" if cart else "Carrito vacío en DB."

    # Prompt dinámico con contexto de usuario
    system_prompt = (
        f"{identity}\n\n"
        f"CONTEXTO OPERATIVO:\n"
        f"- ID Usuario Actual: {user_id}\n"
        f"- {cart_txt}\n\n"
        f"REGLAS ACTUALIZADAS:\n{rules}\n"
        f"IMPORTANTE: Si el usuario quiere agregar/quitar productos, USÁ 'gestionar_carrito_supabase' "
        f"pasando siempre el user_id: {user_id}."
    )

    # Vinculamos herramientas al modelo
    model_with_tools = llm_instance.get_model().bind_tools(tools_list)
    
    messages = [SystemMessage(content=system_prompt)] + state["messages"]
    response = model_with_tools.invoke(messages)
    
    return {"messages": [response]}

# --- NODO DE HERRAMIENTAS (EL EJECUTOR) ---
def tool_node(state):
    last_message = state["messages"][-1]
    # Recuperamos el user_id que viene del estado (inyectado en chat_api.py)
    user_id_sesion = state.get("user_id", "u_default")
    
    results = []
    
    for tool_call in last_message.tool_calls:
        tool_name = tool_call["name"]
        args = tool_call["args"].copy() # Copia para evitar mutaciones
        
        print(f"🛠️ [Osvi Debug] Ejecutando: {tool_name} | User: {user_id_sesion}")

        if tool_name == "gestionar_carrito_supabase":
            # INYECCIÓN CRUCIAL: Forzamos el ID de la sesión real
            args["user_id"] = user_id_sesion
            data = gestionar_carrito_supabase.invoke(args)
            
        elif tool_name == "buscar_productos_supabase":
            data = buscar_productos_supabase.invoke(args)
            
        else:
            data = f"Error: La herramienta {tool_name} no existe."
        
        results.append(ToolMessage(
            tool_call_id=tool_call["id"],
            content=str(data)
        ))
    
    return {"messages": results}