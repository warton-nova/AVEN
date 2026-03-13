from app.services.catalog.product_search import ProductSearch
from app.services.catalog.catalog_loader import CatalogLoader


class ChatEngine:

    def __init__(self, llm_client, identity_prompt):

        self.llm = llm_client
        self.identity = identity_prompt

        # cargar catálogo
        loader = CatalogLoader()
        products = loader.get_all_products()

        # crear motor de búsqueda
        self.product_search = ProductSearch(products)

        # memoria de conversación
        self.history = []
        self.last_products = []


    def ask(self, user_message):

        products = self.product_search.search(user_message)

        # eliminar duplicados
        unique = {}
        for p in products:
            unique[p["nombre"]] = p
        products = list(unique.values())

        # si no encontramos productos, usar los últimos mencionados
        if not products and self.last_products:
            products = self.last_products
        # guardar productos encontrados
        if products:
            self.last_products = products

        if not products:
            catalog_context = "No se encontraron productos relacionados con esta consulta."
        else:
            catalog_context = ""
            for p in products:
                catalog_context += (
                    f"""
Producto: {p['nombre']}
Marca: {p['marca']}
Categoría: {p['categoria']}
Presentación: {p['presentacion']}
Precio: {p['precio']} {p['moneda']}
Stock: {p['stock']}
"""
                )

        messages = [
            {
                "role": "system",
                "content": self.identity
            },
            {
                "role": "system",
                "content": f"""
Estos son productos del catálogo relacionados con la consulta del cliente:

{catalog_context}

REGLAS IMPORTANTES

1. SOLO puedes mencionar productos que aparezcan en el catálogo proporcionado.
2. SOLO puedes informar precios, stock y presentaciones que estén explícitamente indicados en el catálogo.
3. NUNCA inventes precios, productos, stock ni especificaciones.

COMPORTAMIENTO

4. Habla como si fueras Osvaldo respondiendo por WhatsApp: tono cercano, natural y breve.
5. No muestres el catálogo completo salvo que el cliente lo pida.
6. Si el cliente pregunta qué productos hay, menciona opciones sin mostrar precios.
7. Solo menciona precios si el cliente los pide explícitamente.
8. Si el cliente pregunta por presentación, usa la información del catálogo.
9. Si el cliente pregunta por disponibilidad o stock, usa el stock del catálogo para responder.
10. Si el cliente pide una cantidad específica:
- compara la cantidad solicitada con el stock del catálogo.
11. Si el stock alcanza para cubrir el pedido:
- confirma que el pedido se puede cubrir.
- NO menciones el número total de unidades en stock.
12. Si el pedido supera el stock disponible:
- informa cuántas unidades se pueden ofrecer.
- NO menciones el stock total salvo para indicar la cantidad máxima disponible.

CANTIDADES Y TOTALES

13. Si el cliente pide varias unidades y pregunta el total, puedes calcularlo usando los precios del catálogo.
14. Solo calcula totales si el cliente pregunta el precio o el total.

REGLA DE SEGURIDAD

15. Si el cliente pide el precio de un producto y el precio NO está en el catálogo, responde:
"El precio te lo confirmo con Osvaldo en un momento."
"""
            }
        ]

        # agregar historial de conversación
        messages.extend(self.history)

        # nuevo mensaje del cliente
        messages.append(
            {
                "role": "user",
                "content": user_message
            }
        )

        response = self.llm.chat(messages)

        # guardar conversación
        self.history.append({"role": "user", "content": user_message})
        self.history.append({"role": "assistant", "content": response})

        # limitar historial a últimos 10 mensajes
        self.history = self.history[-10:]

        return response