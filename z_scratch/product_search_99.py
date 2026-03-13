class ProductSearch:

    def __init__(self, products):
        self.products = products
        
        # Descubrir categorias existentes
        self.categories = set()

        for p in products:
            self.categories.add(p["categoria"].lower())

    def search(self, query):

        # Primero intentamos buscar por categoría
        results = self.search_by_category(query)
        if results:
            return results
        
        # Si no encontramos resultados por categoría, buscamos por palabra clave
        return self.search_by_keyword(query)

    def search_by_category(self, categoria):

        results = []

        for p in self.products:
            if p["categoria"].lower() == categoria.lower():
                results.append(p)

        return results


    def search_by_keyword(self, keyword):

        keyword = keyword.lower()
        results = []

        for p in self.products:

            text = (
                p["nombre"] +
                p["descripcion"] +
                " ".join(p["usos"])
            ).lower()

            if keyword in text:
                results.append(p)

        return results