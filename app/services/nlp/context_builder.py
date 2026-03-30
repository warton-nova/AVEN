from database import supabase

def get_optimized_context(user_id: str):
    """Trae el carrito real y lo formatea para el LLM con manejo de errores robusto."""
    try:
        # 1. Consulta con conteo exacto
        res = supabase.table("cart_items").select("*", count="exact").eq("user_id", user_id).execute()
        total_items = res.count if res.count is not None else 0
        
        if total_items == 0:
            return "SISTEMA: El pedido actual está vacío."

        # 2. Tomamos los últimos 5 ítems de la data recuperada
        items = res.data[-5:] 
        
        context_str = f"SISTEMA - PEDIDO ACTUAL (Viendo 5 de {total_items} ítems):\n"
        
        for item in items:
            # EXTRAER CON VALORES POR DEFECTO (Blindaje anti-None)
            name = item.get('product_name', 'Producto sin nombre')
            qty = item.get('quantity', 1) or 1
            price = item.get('price', 0) or 0
            
            # Cálculo seguro para evitar errores de tipo (float * int)
            try:
                subtotal = float(price) * int(qty)
                context_str += f"- {name} | Cant: {qty} | Subtotal: ${subtotal:.2f}\n"
            except (ValueError, TypeError):
                context_str += f"- {name} | Cant: {qty} | (Precio a confirmar)\n"
        
        # 3. Instrucción de desborde (El GPS del LLM)
        if total_items > 5:
            context_str += (
                f"\n⚠️ IMPORTANTE: Hay {total_items - 5} productos adicionales en el pedido. "
                "Si el usuario pide algo que no está en este resumen, NO digas que no está. "
                "Usá 'ver_carrito_completo' para validar la lista total."
            )
        
        return context_str

    except Exception as e:
        # Logueamos el error para vos, pero le damos una salida elegante al LLM
        print(f"❌ Error en context_builder: {str(e)}")
        return "SISTEMA: Error temporal al sincronizar la base de datos. Si el usuario pregunta por su pedido, sugerile usar el botón de la web."