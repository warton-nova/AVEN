from pathlib import Path
from app.services.catalog.product_search import ProductSearch
from app.services.catalog.catalog_loader import CatalogLoader
from app.services.nlp.intent_detector import IntentDetector
from app.services.nlp.context_builder import ContextBuilder
from app.services.nlp.reference_resolver import ReferenceResolver


class ChatEngine:

    def __init__(self, llm_client, identity_prompt):

        print("--- ✅ MOTOR CARGADO: [VERSIÓN ALFA]\n") # <--- control de versión

        self.llm = llm_client
        self.identity = identity_prompt
        self.rules = self.load_rules()

        self.intent_detector = IntentDetector()
        self.context_builder = ContextBuilder()
        self.reference_resolver = ReferenceResolver()

        # cargar catálogo
        loader = CatalogLoader()
        # imprimir info del catalogo para debug
        loader.imprimir_info()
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


    def is_price_question(self, text):
        text = text.lower()
        keywords = [
            "precio",
            "cuanto cuesta",
            "cuánto cuesta",
            "cuanto vale",
            "cuánto vale",
            "cuanto sale",
            "cuánto sale",
            "sale",
            "sale cuanto",
            "sale cuánto",
            "a cuanto",
            "a cuánto",
            "valor",
            "coste",
            "costo"
        ]
        return any(k in text for k in keywords)


    def ask(self, user_message):
        # 1. Detectar intención
        intent = self.intent_detector.detect(user_message)
        print(".d> ask intent_detector:", intent)   # debug

        # 2. BUSCAR PRIMERO (Prioridad a lo que el usuario escribió ahora)
        products = self.product_search.search(user_message)
        print(".d> ask products:", products)

        # 3. Si el buscador no encontró nada intenta resolver la referencia
        if not products:
             products = self.reference_resolver.resolve(user_message, self.last_products)
             
        # si no encuentra productos, usar última categoría
        if not products and self.last_category:
                products = self.product_search.search(self.last_category)

        # eliminar duplicados
        products = list({p["nombre"]: p for p in products}.values())

        # si no encontramos productos usar últimos mencionados
        if not products and self.last_products:
            products = self.last_products

        print(f"DEBUG - Productos listos para procesar: {[p['nombre'] for p in products]}")

        # RESPONDER PRECIOS DIRECTAMENTE DESDE CATÁLOGO
        if products and self.is_price_question(user_message):
            print("RESPONDIENDO PRECIO DIRECTAMENTE DESDE CATÁLOGO")   # debug
            response = "Claro, aquí tienes los precios:\n\n"
            for p in products[:5]:  # limitar a 5 productos
                response += f"- {p['nombre']}: ${p['precio']}\n"
            return response

        # guardar productos encontrados
        if products:
            self.last_products = products[:5]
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
Intento del cliente: {intent}

{catalog_context}

{self.rules}
"""
            }
        ]

        # historial de conversación
        messages.extend(self.history)

        # mensaje del cliente
        messages.append(
            {
                "role": "user",
                "content": user_message
            }
        )

        response = self.llm.chat(messages)

        # guardar conversación
        self.history.append({
            "role": "user",
            "content": user_message
        })

        self.history.append({
            "role": "assistant",
            "content": response
        })

        # limitar historial
        self.history = self.history[-10:]

        return response