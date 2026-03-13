class ProductSearch:

    def __init__(self, products):
        self.products = products
        
        # descubrir categorias existentes automáticamente
        self.categories = {p["categoria"].lower() for p in products}


    def search(self, query):

        query = query.lower()

        # 1. Buscar si alguna categoria aparece en el mensaje
        for category in self.categories:
            # manejar plural / singular simple
            query_words = query.split()
            if category in query_words or category.rstrip("s") in query_words:
                return self.search_by_category(category)
            
        # 2. Buscar por usos clínicos
        use_results = self.search_by_use(query)
        if use_results:
            return use_results

        # 3. Fallback: buscar por keyword, si no encontramos → buscar por palabra clave
        return self.search_by_keyword(query)


    def search_by_category(self, categoria):

        results = []

        for p in self.products:
            if p["categoria"].lower() == categoria.lower():
                results.append(p)

        return results
    

    def search_by_use(self,query):

        results = []
        query_words = query.split()

        for p in self.products:
            usos =" ".join(p["usos"]).lower()
            for word in query_words:
                if word in usos:
                    results.append(p)
                    break
        
        return results


    def search_by_keyword(self, keyword):

        results = []

        # lista de stopwords comunes en español
        stopwords = {
            # artículos y determinantes
            "el", "la", "los", "las", "un", "una", "unos", "unas",
            "lo", "al", "del",
            # pronombres
            "yo", "tu", "tú", "vos", "usted", "ustedes", "nosotros", "nosotras",
            "me", "te", "se", "nos", "os", "mi", "mis", "su", "sus",
            # verbos comunes / auxiliares
            "quiero", "quieres", "quiere", "queremos", "quieren",
            "comprar", "vendo", "vender", "necesito", "necesitas", "necesita",
            "hay", "tengo", "tienes", "tenemos", "tienen",
            "es", "son", "ser", "estar", "está", "están",
            # conectores y partículas
            "y", "o", "u", "e", "que", "de", "en", "con", "para", "por", "a",
            "como", "cual", "cuál", "cuando", "donde", "dónde",
            # palabras frecuentes en pedidos
            "precio", "cuesta","coste", "valor", "cuanto", "cuánto",
            "unidades", "stock", "disponible", "disponibles",
            "dame", "muéstrame", "enséñame"
        }

        # limpiar signos de puntuación simples y dividir en palabras
        import re
        query_words = re.findall(r"\b\w+\b", keyword.lower())

        # filtrar palabras irrelevantes stopwords
        query_words = [w for w in query_words if w not in stopwords and len(w) > 2]

        # evitar devolver todo el catálogo
        if not query_words:
            return []

        for p in self.products:
            text = (
                p["nombre"] + " " +
                p["descripcion"] + " " +
                " ".join(p["usos"])
            ).lower()

            score = 0
            for word in query_words:
                if word in text:
                    score += 1
            # si ahy al menos una coincidencia lo guardamos
            if score > 0:
                results.append((score, p))

        # ordenar por relevancia (score)
        results.sort(reverse=True, key=lambda x: x[0])

        # devolver solo los productos, sin el score
        return [p for score, p in results]

