import re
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
        res = supabase.table("products").select("*").or_(
            f"nombre.ilike.%{query}%,categoria.ilike.%{query}%,marca.ilike.%{query}%"
        ).limit(10).execute()
        
        if not res.data:
            return "No se encontraron productos. Sugiere buscar por un término más general."
        return res.data
    except Exception as e:
        return f"Error de base de datos: {str(e)}"

@tool
def gestionar_carrito_supabase(nombre_producto: str, accion: str, user_id: str):
    """
    Agrega o quita productos del carrito en la base de datos.
    accion: 'agregar' o 'quitar'.
    """
    try:
        if accion == "agregar":
            # 1. Buscar precio exacto
            prod_res = supabase.table("products").select("nombre, precio").ilike("nombre", f"%{nombre_producto}%").limit(1).execute()
            if not prod_res.data:
                return f"No encontré el producto '{nombre_producto}' para agregarlo."
            
            p = prod_res.data[0]
            # 2. Insertar en cart_items
            cart_res = supabase.table("cart_items").select("*").eq("user_id", user_id).eq("product_name", p['nombre']).execute()
            
            if cart_res.data:
                new_qty = cart_res.data[0]['quantity'] + 1
                supabase.table("cart_items").update({"quantity": new_qty}).eq("id", cart_res.data[0]['id']).execute()
            else:
                supabase.table("cart_items").insert({
                    "user_id": user_id,
                    "product_name": p['nombre'],
                    "quantity": 1,
                    "price": p['precio']
                }).execute()
            return f"He agregado {p['nombre']} al pedido en la base de datos."

        elif accion == "quitar":
            supabase.table("cart_items").delete().eq("user_id", user_id).ilike("product_name", f"%{nombre_producto}%").execute()
            return f"He quitado '{nombre_producto}' del pedido."

    except Exception as e:
        return f"Error al modificar el carrito: {str(e)}"

# Lista de herramientas disponibles para el modelo
tools_list = [buscar_productos_supabase, gestionar_carrito_supabase]

# --- NODO DEL LLM (EL CEREBRO) ---
def llm_node(state):
    identity = prompt_loader.load("identity.txt")
    rules = prompt_loader.load("rules.txt")
    
    # El thread_id lo sacamos de la configuración del estado en LangGraph
    # Pero para simplificar, Osvi sabe que debe pedir el user_id si es necesario 
    # o usar el que viene en el contexto.
    
    cart = state.get("cart", [])
    cart_txt = f"Carrito actual en DB: {', '.join(cart)}" if cart else "El carrito en la DB está vacío."

    system_prompt = f"{identity}\n\n{cart_txt}\n\nREGLAS:\n{rules}\n" \
                    f"Si el usuario pide agregar/anotar algo, USA 'gestionar_carrito_supabase'. " \
                    f"IMPORTANTE: El user_id es obligatorio para las herramientas de carrito."

    model_with_tools = llm_instance.get_model().bind_tools(tools_list)
    
    messages = [SystemMessage(content=system_prompt)] + state["messages"]
    response = model_with_tools.invoke(messages)
    
    return {"messages": [response]}

# --- NODO DE HERRAMIENTAS (EL EJECUTOR) ---
def tool_node(state):
    last_message = state["messages"][-1]
    results = []
    
    # Extraemos el thread_id de la configuración para pasarlo como user_id a las herramientas
    # Nota: En LangGraph avanzado esto se pasa vía config, aquí lo forzamos para la demo.
    user_id = "u_default" # Valor por defecto si falla la detección
    
    for tool_call in last_message.tool_calls:
        tool_name = tool_call["name"]
        args = tool_call["args"]
        
        # Inyectamos el user_id del estado si la herramienta lo requiere
        if "user_id" in args or tool_name == "gestionar_carrito_supabase":
             # Intentamos sacar el ID real del sistema si está disponible
             pass 

        if tool_name == "buscar_productos_supabase":
            data = buscar_productos_supabase.invoke(args)
        elif tool_name == "gestionar_carrito_supabase":
            # Forzamos el user_id desde el thread_id del mensaje o el estado
            # Aquí lo ideal es que el thread_id coincida con el user_id de Supabase
            data = gestionar_carrito_supabase.invoke(args)
        
        results.append(ToolMessage(
            tool_call_id=tool_call["id"],
            content=str(data)
        ))
    
    return {"messages": results}