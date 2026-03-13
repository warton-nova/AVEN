class ProductSearch:

    def __init__(self, products):
        self.products = products
        
        # descubrir categorias existentes automáticamente
        self.categories = set()

        for p in products:
            self.categories.add(p["categoria"].lower())


    def search(self, query):

        query = query.lower()

        # 1. Buscar si alguna categoria aparece en el mensaje
        for category in self.categories:

            # manejar plural / singular simple
            if category in query or category.rstrip("s") in query:
                #print("Buscando por categoría")    # debug
                return self.search_by_category(category)
            
        # 2. Buscar por usos clínicos
        use_results = self.search_by_use(query)
        if use_results:
            #print("Buscando por usos clínicos")    # debug
            return use_results

        # 3. Fallback: buscar por keyword, si no encontramos → buscar por palabra clave
        #print("Buscando por palabra clave")    # debug
        return self.search_by_keyword(query)


    def search_by_category(self, categoria):

        results = []

        for p in self.products:
            if p["categoria"].lower() == categoria.lower():
                results.append(p)

        #print("Resultados por categoría")    # debug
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
        
        #print("Buscando por usos clínicos")    # debug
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
            "precio", "coste", "valor", "cuanto", "cuánto",
            "unidades", "stock", "disponible", "disponibles",
            "dame", "muéstrame", "enséñame"
        }



        # limpiar signos de puntuación simples y dividir en palabras
        query_words = keyword.lower().replace(",", "").replace(".", "").split()

        # filtrar palabras irrelevantes stopwords
        query_words = [w for w in query_words if w not in stopwords and len(w) > 2]
        #print(f"Palabras clave relevantes: {query_words}")

        for p in self.products:
            text = (
                p["nombre"] +
                p["descripcion"] +
                " ".join(p["usos"])
            ).lower()

            # exigir que todas las palabras relevantes aparezcan en el texto
            if all(word in text for word in query_words):
                results.append(p)

        #print("Buscando por palabra clave")    # debug
        return results
