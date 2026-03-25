import re
from collections import Counter
from langchain_core.messages import SystemMessage, ToolMessage
from app.core.llm_client import LLMClient 
from app.core.prompt_loader import PromptLoader 
from database import supabase 

# --- INSTANCIAS ---
llm_instance = LLMClient()
prompt_loader = PromptLoader()

# --- DEFINICIÓN DE LA HERRAMIENTA (TOOL) ---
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

# --- NODO DEL LLM (EL CEREBRO) ---
def llm_node(state):
    identity = prompt_loader.load("identity.txt")
    rules = prompt_loader.load("rules.txt")
    
    # Contexto del carrito (simplificado para ahorro de tokens)
    cart = state.get("cart", [])
    cart_txt = f"Carrito actual: {', '.join(cart)}" if cart else "Carrito vacío."

    system_prompt = f"{identity}\n\n{cart_txt}\n\nREGLAS:\n{rules}\nIMPORTANTE: Si el usuario pregunta por productos, precios o stock, USA la herramienta de búsqueda. NO INVENTES DATOS."

    # Vinculamos la herramienta al modelo
    model_with_tools = llm_instance.get_model().bind_tools([buscar_productos_supabase])
    
    messages = [SystemMessage(content=system_prompt)] + state["messages"]
    response = model_with_tools.invoke(messages)
    
    return {"messages": [response]}

# --- NODO DE HERRAMIENTAS (EL EJECUTOR) ---
def tool_node(state):
    last_message = state["messages"][-1]
    results = []
    
    for tool_call in last_message.tool_calls:
        query = tool_call["args"].get("query", "")
        print(f"🔍 Osvi buscando en Supabase: {query}") # Debug en consola
        data = buscar_productos_supabase(query)
        
        results.append(ToolMessage(
            tool_call_id=tool_call["id"],
            content=str(data)
        ))
    
    return {"messages": results}