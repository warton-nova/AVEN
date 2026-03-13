class ContextBuilder:

    def build(self, current_products, previous_products):

        context = """
Usa únicamente la información de los productos listados abajo.
No inventes precios ni productos.
Si el producto no aparece en la lista, indícalo.
"""

        if current_products:

            context += "PRODUCTOS RELACIONADOS CON ESTA CONSULTA:\n"

            for p in current_products[:5]:  # Limitar a los primeros 5 productos
                context += f"""
Producto: {p['nombre']}
Marca: {p['marca']}
Categoría: {p['categoria']}
Descripción: {p['descripcion']}
Presentación: {p['presentacion']}
Precio: {p['precio']} {p['moneda']}
Stock: {p['stock']}
"""
                
        if previous_products and not current_products:

            context += "\nPRODUCTOS MENCIONADOS PREVIAMENTE:\n"
            
            for p in previous_products[:3]:  # Limitar a los primeros 3 productos
                context += f"""
Producto: {p['nombre']}
Marca: {p['marca']}
Categoría: {p['categoria']}
"""
        return context