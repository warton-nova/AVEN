import re

class ProductSearch:
    def __init__(self, products):
        self.products = products
        self.categories = {p["categoria"].lower() for p in products}

    def search(self, query):
        #print(".d> search")
        query_clean = re.sub(r'[.,!?]', '', query.lower())
        query_words = query_clean.split()

        # 1. CATEGORÍA (Prioridad Máxima)
        for category in self.categories:
            # Usamos un set de palabras para la categoría para evitar errores de rstrip
            cat_words = set(re.findall(r"\b\w+\b", category.rstrip("s")))
            for word in query_words:
                if word.rstrip("s") in cat_words:
                    return self.search_by_category(category)

        # 2. USOS CLÍNICOS (Prioridad Media)
        use_results = self.search_by_use(query_clean)
        if use_results:
            return use_results

        # 3. KEYWORD (Puntajes y Filtros)
        return self.search_by_keyword(query_clean)


    def search_by_category(self, categoria):
        #print(".d> search_by_category")
        return [p for p in self.products if p["categoria"].lower() == categoria.lower()]


    def search_by_use(self, query):
        #print(".d> search_by_use")
        results = []
        # Normalización básica de plurales para la duda del usuario
        query_words = [w.rstrip("s") for w in query.split()]

        for p in self.products:
            # Normalizamos los usos del producto
            usos_p = [u.lower().rstrip("s") for u in p["usos"]]
            if any(word in usos_p for word in query_words):
                results.append(p)
        return results


    def search_by_keyword(self, keyword):
        #print(".d> search_by_keyword")
        results = []

        stopwords = {
            "el", "la", "los", "las", "un", "una", "unos", "unas", "lo", "al", "del",
            "yo", "tu", "tú", "vos", "usted", "ustedes", "nosotros", "nosotras",
            "me", "te", "se", "nos", "os", "mi", "mis", "su", "sus",
            "quiero", "quieres", "quiere", "queremos", "quieren",
            "comprar", "vendo", "vender", "necesito", "necesitas", "necesita",
            "hay", "tengo", "tienes", "tenemos", "tienen", "es", "son", "ser", "estar",
            "y", "o", "u", "e", "que", "de", "en", "con", "para", "por", "a",
            "precio", "cuesta", "coste", "valor", "cuanto", "cuánto", "unidades", 
            "dame", "muéstrame", "enséñame"
        }

        query_words = re.findall(r"\b\w+\b", keyword.lower())
        # Bajamos a len(w) > 1 para no perder modelos como 'Z2'

        clean_query = [w.rstrip("s") for w in query_words if w not in stopwords and len(w) > 1]

        if not clean_query:
            return []
        
        for p in self.products:
            score = 0
            nombre_p = p["nombre"].lower()
            nombre_words_set = set(re.findall(r"\b\w+\b", nombre_p))
            
            # --- Scoring en Nombre ---
            matches_en_nombre = sum(1 for w in clean_query if w in nombre_words_set)

            if matches_en_nombre >= 2:
                score += 100 * matches_en_nombre
            elif matches_en_nombre == 1:
                score += 10

            # --- Scoring en Marca ---
            marca_p = p.get("marca", "").lower()
            for w in clean_query:
                if w == marca_p or w in marca_p:
                    score += 20  # Le damos un buen puntaje, más que a descripción

            # --- Scoring en Descripción y Usos ---
            desc_p = p["descripcion"].lower()
            usos_p = [u.lower().rstrip("s") for u in (p.get("usos") or [])]

            for w in clean_query:
                if w in desc_p: score += 1
                if any(w == u for u in usos_p): score += 2

            if score > 0:
                p["temp_score"] = score
                results.append(p)
                #print(f".d> search_by_keyword: {p['nombre']} sumó {score} puntos")

        if not results:
            return []
            
        results.sort(reverse=True, key=lambda x: x.get("temp_score", 0))

        # Filtro de relevancia (70% del mejor)
        max_score = results[0].get("temp_score", 0)
        results = [p for p in results if p.get("temp_score", 0) >= max_score * 0.7]

        return results[:10]



