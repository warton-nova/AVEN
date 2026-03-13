from pathlib import Path

from app.services.catalog.product_search import ProductSearch
from app.services.catalog.catalog_loader import CatalogLoader
from app.services.nlp.intent_detector import IntentDetector
from app.services.nlp.context_builder import ContextBuilder
from app.services.nlp.message_splitter import split_message


class ChatEngine:

    def __init__(self, llm_client, identity_prompt):

        print("--- ✅ MOTOR CARGADO: [VERSIÓN BETA]\n") # <--- control de versión
        
        self.llm = llm_client
        self.identity = identity_prompt
        self.rules = self.load_rules()

        self.intent_detector = IntentDetector()
        self.context_builder = ContextBuilder()

        # cargar catálogo
        loader = CatalogLoader()
        products = loader.get_all_products()

        # crear motor de búsqueda
        self.product_search = ProductSearch(products)

        # memoria de conversación
        self.history = []
        self.last_products = []
        self.last_category = None


    def load_rules(self):
        path = Path(__file__).resolve().parents[2] / "prompts" / "rules.txt"
        return path.read_text(encoding="utf-8")


    def ask(self, user_message):

        parts = split_message(user_message)

        intents = []
        detected_products = []
        current_products = []

        for part in parts:

            intent = self.intent_detector.detect(part)
            intents.append(intent)

            print("INTENT:", intent)    # debug
            print("PART:", part)        # debug

            products = self.product_search.search(part)

            # evitar falsos positivos del buscador
            filtered = []
            for p in products:
                nombre = p["nombre"].lower()
                if any(word in nombre for word in part.lower().split()):
                    filtered.append(p)

            products = filtered

            # SOLO guardar productos si realmente se detectaron en esta parte
            if products:
                current_products = products
                detected_products = products

        products = detected_products

        # eliminar duplicados
        unique = {}
        for p in products:
            unique[p["nombre"]] = p
        products = list(unique.values())

        # si preguntan precio y no se detectó producto usar el último mencionado
        if "ask_price" in intents and not products and self.last_products:
            products = self.last_products

        print("PRODUCTS DETECTED:", products)   # debug
        print("INTENTS:", intents)              # debug

        # RESPONDER PRECIOS DIRECTAMENTE DESDE CATÁLOGO
        if "ask_price" in intents and products:

            responses = []

            for p in products:

                nombre = p.get("nombre")
                precio = p.get("precio")
                moneda = p.get("moneda", "USD")

                responses.append(
                    f"El precio del {nombre} es de {precio} {moneda}. Tenemos disponibilidad."
                )

            response = " ".join(responses)

            self.history.append({"role": "user", "content": user_message})
            self.history.append({"role": "assistant", "content": response})
            self.history = self.history[-10:]

            return response

        # si no encuentra productos, usar última categoría
        if not products and self.last_category:
            products = self.product_search.search(self.last_category)

        # guardar productos encontrados
        if products:
            self.last_products = products
            self.last_category = products[0].get("categoria")

        # construir contexto usando ContextBuilder
        catalog_context = self.context_builder.build(
            products,
            self.last_products
        )

        messages = [
            {
                "role": "system",
                "content": self.identity
            },
            {
                "role": "system",
                "content": f"""
Intentos del cliente: {intents}

{catalog_context}

{self.rules}
"""
            }
        ]

        messages.extend(self.history)

        messages.append(
            {
                "role": "user",
                "content": user_message
            }
        )

        response = self.llm.chat(messages)

        self.history.append({"role": "user", "content": user_message})
        self.history.append({"role": "assistant", "content": response})

        self.history = self.history[-10:]

        return response