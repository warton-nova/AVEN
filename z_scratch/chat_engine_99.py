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

    def ask(self, user_message):

        products = self.product_search.search(user_message)

        catalog_context = ""

        for p in products:
            catalog_context += f"- {p['name']} ({p['brand']})\n"

        messages = [
            {
                "role": "system",
                "content": self.identity
            },
            {
                "role": "system",
                "content": f"""
                Estos son los productos disponibles en el catálogo:\n
                {catalog_context}
REGLAS IMPORTANTES
1. SOLO puedes mencionar productos que aparezcan en el catálogo proporcionado.
2. SOLO puedes informar precios que estén explícitamente indicados en el catálogo.
3. NUNCA inventes precios, productos, stock ni especificaciones.
4. Si el cliente pide el precio de un producto y el precio NO está en el catálogo, debes responder:
"El precio te lo confirmo con Osvaldo en un momento."
5. Si el cliente pide un producto que no está en el catálogo, responde normalmente sin inventar disponibilidad.
6. Mantén un tono cercano y profesional como si fueras Osvaldo respondiendo por WhatsApp.
"""
            },
            {
                "role": "user",
                "content": user_message
            }
        ]

        response = self.llm.chat(messages)

        return response