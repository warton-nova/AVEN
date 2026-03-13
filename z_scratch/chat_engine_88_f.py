from pathlib import Path
from urllib import response

from app.services.catalog.product_search import ProductSearch
from app.services.catalog.catalog_loader import CatalogLoader
from app.services.nlp.intent_detector import IntentDetector
from app.services.nlp.context_builder import ContextBuilder
from app.services.nlp.reference_resolver import ReferenceResolver


class ChatEngine:

    def __init__(self, llm_client, identity_prompt):

        self.llm = llm_client
        self.identity = identity_prompt
        self.rules = self.load_rules()

        self.intent_detector = IntentDetector()
        self.context_builder = ContextBuilder()
        self.reference_resolver = ReferenceResolver()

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

        intent = self.intent_detector.detect(user_message)

        # heredar intención si el usuario solo menciona producto
        if intent == "general" and self.last_products:
            for msg in reversed(self.history):
                if msg.get("role") == "user" and msg.get("intent") != "general":
                    intent = msg.get("intent")
                    break
                
        products = self.reference_resolver.resolve(user_message, self.last_products)

        if not products:
             products = self.product_search.search(user_message)

        # si no encuentra productos, usar última categoría
        if not products and self.last_category:
                products = self.product_search.search(self.last_category)

        # eliminar duplicados
        products = list({p["nombre"]: p for p in products}.values())

        # si no encontramos productos usar últimos mencionados
        if not products and self.last_products:
            products = self.last_products
        
        print("PRODUCTS DETECTED:", products)   # debug
        print("INTENT DETECTED:", intent)   # debug

        # ------------------------------
        # CONTROL DIRECTO DE PRECIOS
        # ------------------------------
        if intent == "ask_price" and products:
            print("Intent de precio detectado, aplicando control directo...")  # debug

            # si hay un solo producto respondemos directo
            if len(products) == 1:

                p = products[0]

                response = f"El precio de {p['nombre']} es {p['precio']} {p['moneda']}."

                # guardar memoria conversacional
                self.last_products = products
                self.last_category = p.get("categoria")

                self.history.append({
                    "role": "user",
                    "content": user_message,
                    "intent": intent
                })

                self.history.append({
                    "role": "assistant",
                    "content": response
                })

                self.history = self.history[-10:]

                return response

            # si hay varios productos, pedir aclaración
            else:

                names = "\n".join([f"- {p['nombre']}" for p in products[:5]])

                response = f"""Tenemos varios productos que coinciden:

{names}

¿De cuál quieres el precio?"""

                self.last_products = products

                self.history.append({
                    "role": "user",
                    "content": user_message,
                    "intent": intent
                })

                self.history.append({
                    "role": "assistant",
                    "content": response
                })

                self.history = self.history[-10:]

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
            "content": user_message,
            "intent": intent
        })

        self.history.append({
            "role": "assistant",
            "content": response
        })

        # limitar historial
        self.history = self.history[-10:]

        return response