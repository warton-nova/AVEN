import re

class ProductSearch:

    def __init__(self, products):
        self.products = products
        
        # descubrir categorias existentes automáticamente
        self.categories = {p["categoria"].lower() for p in products}


    def search(self, query):
        print("search")
        # 0. Pre-procesamiento: minúsculas y quitar signos básicos
        query = query.lower()
        # Limpiamos la query de puntos y comas para que no bloqueen el match
        query_clean = re.sub(r'[.,!?]', '', query)
        query_words = query_clean.split()

        # 1. Buscar coincidencia por CATEGORÍA (Prioridad Máxima)
        for category in self.categories:
            # Normalizamos la categoría (quitamos 's' final por si acaso)
            cat_norm = category.rstrip("s")
            # Revisamos cada palabra que escribió el usuario
            for word in query_words:
                word_norm = word.rstrip("s")
                # Si coinciden (ej: 'anestesia' == 'anestesia')
                if word_norm == cat_norm:
                    return self.search_by_category(category)

        # 2. Buscar por USOS CLÍNICOS (Prioridad Media)
        use_results = self.search_by_use(query_clean)
        if use_results:
            return use_results

        # 3. FALLBACK: Búsqueda general por palabra clave (Keyword)
        return self.search_by_keyword(query_clean)


    def search_by_category(self, categoria):
        print("category")
        results = []
        for p in self.products:
            if p["categoria"].lower() == categoria.lower():
                results.append(p)
        return results
    

    def search_by_use(self,query):
        print("use")
        results = []
        # 1. Normalizamos la consulta de usuario
        query_words = [w.rstrip("s") for w in query.split()]

        for p in self.products:
            # 2. Normalizamos cada uso individualmente
            usos_p = [u.lower().rstrip("s") for u in p["usos"]]
            # 3. Comprobamos si hay coincidencia de palabra completa
            for word in query_words:
                if word in usos_p:
                    results.append(p)
                    # 4. Si ya coincidió un uso, pasamos al siguiente producto
                    break
        
        return results


    def search_by_keyword(self, keyword):
        print("keyword")
        results = []

        # 1. Definimos stopwords (palabras que no aportan significado)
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

        # 2. Limpieza profunda de la consulta
        # re.findall(r"\b\w+\b", ...) extrae solo palabras, ignorando signos
        query_words = re.findall(r"\b\w+\b", keyword.lower())

        # Filtramos: quitamos stopwords, quitamos la "s" y pedimos que tengan más de 2 letras
        clean_query = [w.rstrip("s") for w in query_words if w not in stopwords and len(w) > 2]

        # Si después de limpiar no queda nada (ej: el usuario solo puso "el la de"), salimos
        if not clean_query:
            return []
        
        for p in self.products:
            score = 0
            nombre_p = p["nombre"].lower()
            # Convertimos el nombre del producto en una LISTA de palabras para comparar exacto
            nombre_words_set = set(re.findall(r"\b\w+\b", nombre_p))
            # Usamos 'clean_query' (solo palabras importantes)
            matches_en_nombre = 0
            for w in clean_query:
                if w in nombre_words_set: # <--- MATCH DE PALABRA EXACTA
                    matches_en_nombre += 1

            # Asignación de Score
            if matches_en_nombre >= 2:
                score += 100 * matches_en_nombre
            elif matches_en_nombre == 1:
                score += 10

            # Coincidencias en descripción o usos (valen mucho menos)
            desc_p = p["descripcion"].lower()
            usos_p = [u.lower().rstrip("s") for u in p["usos"]]

            for w in clean_query:
                if w in desc_p: score += 1
                if any(w in u for u in usos_p): score += 2

            if score > 0:
                # Guardamos el score temporalmente para poder filtrar
                p["temp_score"] = score
                results.append(p)
                print(f"DEBUG: {p['nombre']} sumó {score} puntos")

        if not results:
            return []
            
        # 3. Ordenar por el puntaje calculado (de mayor a menor)
        results.sort(reverse=True, key=lambda x: x.get("temp_score", 0))

        # 4. FILTRO DE RELEVANCIA RELATIVA
        # Tomamos el puntaje del mejor producto encontrado
        max_score = results[0].get("temp_score", 0)

        # Solo permitimos productos que estén cerca del ganador (mínimo 70% del score máximo)
        # Esto elimina automáticamente el "ruido" de la descripción
        results = [p for p in results if p.get("temp_score", 0) >= max_score * 0.7]

        # 5. Limpieza de seguridad: si después de filtrar quedan demasiados (más de 10),
        # es que la búsqueda es muy genérica.

        return results[:10]




