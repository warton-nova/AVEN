from database import supabase

def get_optimized_context(user_id: str):
    """Trae el carrito real y formatea el contexto con instrucción de desborde."""
    try:
        # 1. Consultamos el conteo total para saber si hay "hambre de más"
        res_count = supabase.table("cart_items").select("*", count="exact").eq("user_id", user_id).execute()
        total_items = res_count.count if res_count.count else 0
        
        if total_items == 0:
            return "SISTEMA: El carrito está vacío actualmente."

        # 2. Traemos solo los últimos 5 para mantener el prompt liviano
        items = res_count.data[-5:] 
        
        context_str = f"SISTEMA - PEDIDO ACTUAL (Mostrando 5 de {total_items} productos):\n"
        for item in items:
            context_str += f"- {item['product_name']} | Cant: {item['quantity']} | Subtotal: ${item['price'] * item['quantity']}\n"
        
        # 3. LA NOTA CRÍTICA: Aquí es donde le damos el "GPS" al LLM
        if total_items > 5:
            context_str += (
                f"\n⚠️ NOTA: Hay {total_items - 5} productos más en el pedido que no ves acá. "
                "Si el usuario menciona algo que no está en esta lista, NO digas que no existe; "
                "simplemente ejecutá la tool de carrito o pedile que toque 'Ver mi pedido' en la web."
            )
        
        return context_str

    except Exception as e:
        return f"SISTEMA: Error al sincronizar carrito ({str(e)})"