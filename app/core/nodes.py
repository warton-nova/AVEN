import re
from collections import Counter
# Eliminamos os y json porque ya no leemos archivos locales aquí
from app.services.nlp.intent_detector import IntentDetector
from app.core.state import AgentState
# Eliminamos ReferenceResolver si ya no lo usas para lógica compleja
from app.core.llm_client import LLMClient 
from app.core.prompt_loader import PromptLoader 
from database import supabase 

# --- INSTANCIAS ---
intent_detector = IntentDetector()
llm = LLMClient()
prompt_loader = PromptLoader()

# --- NODO 1: INTENCIÓN ---
def intent_node(state: AgentState):
    last_message = state["messages"][-1]
    user_text = (last_message.content if hasattr(last_message, 'content') else str(last_message)).lower()
    
    detected_intent = intent_detector.detect(user_text)
    is_price = any(k in user_text for k in ["precio", "cuanto", "cuánto", "valor", "costo", "sale"])
    
    current_cart = state.get("cart", []) or []
    new_cart = None
    custom_msg = None

    palabras_borrado_total = ["vaciar", "borrar todo", "limpiar pedido", "eliminar todo", "borra todo", "saca todo"]
    palabras_quitar = ["quita", "saca", "elimina", "borra", "sacame", "quitame", "remover"]

    if any(p in user_text for p in palabras_borrado_total):
        new_cart = []
        custom_msg = "¡Pedido vaciado! He borrado todos los productos de tu carrito. ¿Querés empezar uno nuevo?"
    
    elif any(p in user_text for p in palabras_quitar):
        match_num = re.search(r'(\d+)', user_text)
        qty_to_remove = int(match_num.group(1)) if match_num else 1
        
        for item in set(current_cart):
            if item.lower() in user_text:
                temp_cart = current_cart.copy()
                removidos = 0
                for _ in range(qty_to_remove):
                    if item in temp_cart:
                        temp_cart.remove(item)
                        removidos += 1
                new_cart = temp_cart
                custom_msg = f"Hecho, ya quité {removidos} unidad(es) de **{item}** de tu pedido."
                break

    if new_cart is not None:
        return {
            "intent": "clear_or_update", 
            "is_price_query": False, 
            "cart": new_cart,
            "messages": [{"role": "assistant", "content": custom_msg}]
        }

    return {"intent": detected_intent, "is_price_query": is_price}

# --- NODO 2: PRODUCTO (CLOUD) ---
def product_node(state: AgentState):
    if state.get("intent") == "clear_or_update":
        return {}

    raw_text = state["messages"][-1].content if hasattr(state["messages"][-1], 'content') else ""
    clean_text = re.sub(r'[¿?¡!.,]', '', raw_text.lower()).strip()
    
    if not clean_text:
        return {}

    try:
        query = f"%{clean_text}%"
        res = supabase.table("products").select("*").or_(
            f"nombre.ilike.{query},categoria.ilike.{query},marca.ilike.{query}"
        ).limit(5).execute()
        
        products = res.data
    except Exception as e:
        print(f"❌ Error buscando en Supabase: {e}")
        products = []

    unique_products = {p["nombre"]: p for p in products}
    final_list = list(unique_products.values())
    new_category = final_list[0].get("categoria") if final_list else state.get("last_category")

    return {"found_products": final_list, "last_category": new_category}

# --- NODO 3: LLM ---
def llm_node(state: AgentState):
    if state.get("intent") == "clear_or_update":
        return {"messages": []} 
    
    identity = prompt_loader.load("identity.txt")
    rules = prompt_loader.load("rules.txt")
    
    # 1. Cálculo de Carrito
    cart = state.get("cart", [])
    cart_context = "El carrito está actualmente vacío."
    
    if cart:
        counts = Counter(cart)
        lineas_ticket = []
        total_general = 0
        
        try:
            res_cart = supabase.table("products").select("nombre, precio").in_("nombre", list(counts.keys())).execute()
            precios_db = {p['nombre']: p['precio'] for p in res_cart.data}
        except:
            precios_db = {}

        for name, qty in counts.items():
            precio = precios_db.get(name, 0)
            subtotal = precio * qty
            total_general += subtotal
            lineas_ticket.append(f"- {qty}x {name} | ${precio} c/u | Sub: ${subtotal}")

        resumen = "\n".join(lineas_ticket)
        cart_context = f"PEDIDO ACTUAL:\n{resumen}\nTOTAL: ${total_general}"

    # 2. Contexto de Productos
    products = state.get("found_products", [])
    catalog_context = ""
    if products:
        catalog_context = "\nPRODUCTOS DISPONIBLES EN CATÁLOGO:\n"
        for p in products:
            catalog_context += f"- {p['nombre']} ({p['marca']}): ${p['precio']} | Stock: {p.get('stock', 'Consultar')} | Descripción: {p.get('descripcion', '')}\n"

    system_prompt = f"{identity}\n\n{cart_context}\n\n{catalog_context}\n\nREGLAS:\n{rules}"

    # 3. Formateo de mensajes
    formatted_messages = [{"role": "system", "content": system_prompt}]
    for msg in state["messages"]:
        role = "user" if (hasattr(msg, 'type') and msg.type == "human") or (isinstance(msg, dict) and msg.get('role') == 'user') else "assistant"
        content = msg.content if hasattr(msg, 'content') else msg.get('content', "")
        if content:
            formatted_messages.append({"role": role, "content": content})

    response = llm.chat(formatted_messages)
    return {"messages": [{"role": "assistant", "content": response}]}