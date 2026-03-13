from pathlib import Path

from app.services.catalog.product_search import ProductSearch
from app.services.catalog.catalog_loader import CatalogLoader
from app.services.nlp.intent_detector import IntentDetector


class ChatEngine:

    def __init__(self, llm_client, identity_prompt):

        self.llm = llm_client
        self.identity = identity_prompt
        self.rules = self.load_rules()      # cargar reglas
        self.intent_detector = IntentDetector()

        # cargar catálogo
        loader = CatalogLoader()
        products = loader.get_all_products()

        # crear motor de búsqueda
        self.product_search = ProductSearch(products)

        # memoria de conversación
        self.history = []
        self.last_products = []

    def load_rules(self):
        path = Path(__file__).resolve().parents[2] / "prompts" / "rules.txt"
        return path.read_text(encoding="utf-8")


    def ask(self, user_message):

        intent = self.intent_detector.detect(user_message)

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
Intento del cliente: {intent}
Estos son productos del catálogo relacionados con la consulta del cliente:

{catalog_context}

{self.rules}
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