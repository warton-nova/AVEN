import re
import os
import json
from collections import Counter
from app.services.nlp.intent_detector import IntentDetector
from app.core.state import AgentState
from app.services.catalog.product_search import ProductSearch
from app.services.catalog.catalog_loader import CatalogLoader
from app.services.nlp.reference_resolver import ReferenceResolver
from app.core.llm_client import LLMClient 
from app.core.prompt_loader import PromptLoader 

# --- INSTANCIAS ---
intent_detector = IntentDetector()
loader = CatalogLoader()
products_all = loader.get_all_products()
product_search = ProductSearch(products_all)
reference_resolver = ReferenceResolver()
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

    # 1. Lógica de Borrado (Total y Parcial)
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

    # Si hubo borrado, cortamos aquí para que el LLM no "resucite" el pedido viejo
    if new_cart is not None:
        print(f"--- [NODO INTENCIÓN] Borrado detectado. Nuevo cart: {len(new_cart)} items ---")
        return {
            "intent": "clear_or_update", 
            "is_price_query": False, 
            "cart": new_cart,
            "messages": [{"role": "assistant", "content": custom_msg}]
        }

    return {"intent": detected_intent, "is_price_query": is_price}

# --- NODO 2: PRODUCTO ---
def product_node(state: AgentState):
    # Si venimos de un borrado, saltamos la búsqueda
    if state.get("intent") == "clear_or_update":
        return {}

    raw_text = state["messages"][-1].content if hasattr(state["messages"][-1], 'content') else ""
    clean_text = re.sub(r'[¿?¡!.,]', '', raw_text.lower()).strip()
    
    last_products = state.get("found_products", [])
    last_category = state.get("last_category")

    products = product_search.search(clean_text)
    if not products:
        keywords = [w for w in clean_text.split() if len(w) > 3]
        for word in keywords:
            products.extend(product_search.search(word))

    if not products and last_products:
        products = reference_resolver.resolve(clean_text, last_products)
    
    if not products and last_category:
        products = product_search.search(last_category)

    unique_products = {p["nombre"]: p for p in products}
    final_list = list(unique_products.values())[:5]
    new_category = final_list[0].get("categoria") if final_list else last_category

    return {"found_products": final_list, "last_category": new_category}

# --- NODO 3: LLM (EL CEREBRO) ---
def llm_node(state: AgentState):
    # Si el intent_node ya respondió (por borrado), terminamos el flujo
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
        
        # Cargamos catálogo una sola vez para buscar precios
        ruta_catalog = os.path.join("app", "data", "catalog.json")
        try:
            with open(ruta_catalog, "r", encoding="utf-8") as f:
                full_catalog = json.load(f)
        except:
            full_catalog = []

        for name, qty in counts.items():
            p_data = next((p for p in full_catalog if p.get("nombre") == name), None)
            precio = p_data.get("precio", 0) if p_data else 0
            subtotal = precio * qty
            total_general += subtotal
            lineas_ticket.append(f"- {qty}x {name} | ${precio} c/u | Sub: ${subtotal}")

        resumen = "\n".join(lineas_ticket)
        cart_context = f"PEDIDO ACTUAL:\n{resumen}\nTOTAL: ${total_general}"

    # 2. Contexto de Productos y Prompt
    products = state.get("found_products", [])
    catalog_context = "\nOPCIONES:\n" + "\n".join([f"- {p['nombre']}: ${p['precio']}" for p in products]) if products else ""

    system_prompt = f"{identity}\n\n{cart_context}\n\n{catalog_context}\n\nREGLAS:\n{rules}"

    # 3. Preparar mensajes para el LLM
    formatted_messages = [{"role": "system", "content": system_prompt}]
    for msg in state["messages"]:
        role = "user" if (hasattr(msg, 'type') and msg.type == "human") or (isinstance(msg, dict) and msg.get('role') == 'user') else "assistant"
        content = msg.content if hasattr(msg, 'content') else msg.get('content', "")
        if content: # Evitar mensajes vacíos
            formatted_messages.append({"role": role, "content": content})

    response = llm.chat(formatted_messages)
    return {"messages": [{"role": "assistant", "content": response}]}