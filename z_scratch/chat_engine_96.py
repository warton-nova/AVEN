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
2. SOLO puedes informar precios que estén explícitamente indicados en el catálogo.
3. NUNCA inventes precios, productos, stock ni especificaciones.

FORMA DE RESPONDER

4. Mantén un tono cercano y profesional como si fueras Osvaldo respondiendo por WhatsApp.
5. No enumeres productos como catálogo salvo que el cliente lo pida.
6. Si el cliente solo pregunta disponibilidad, menciona productos sin dar precio.
7. Solo menciona precios si el cliente los pide explícitamente.
8. Si el cliente pide el precio de un producto y el precio NO está en el catálogo, responde:
   "El precio te lo confirmo con Osvaldo en un momento."
9. Mantén respuestas cortas, naturales y conversacionales.
10. Si el cliente pide un producto que no está en el catálogo, responde normalmente sin inventar disponibilidad.
11. Usa el contexto de la conversación para entender preguntas cortas como:
    "precio", "tenés?", "hay stock?", "cuánto sale?"
12. Responde como en un chat de WhatsApp, evitando estructuras formales.
13. Puedes usar frases naturales como:    "tengo estas opciones",    "te cuento",    "las que más salen son..."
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

        return response