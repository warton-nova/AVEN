class ProductSearch:

    def __init__(self, products):
        self.products = products
        
        # descubrir categorias existentes automáticamente
        self.categories = set()

        for p in products:
            self.categories.add(p["categoria"].lower())


    def search(self, query):

        query = query.lower()

        # buscar si alguna categoria aparece en el mensaje
        for category in self.categories:

            # manejar plural / singular simple
            if category in query or category.rstrip("s") in query:
                return self.search_by_category(category)

        # si no encontramos categoria → buscar por palabra clave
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