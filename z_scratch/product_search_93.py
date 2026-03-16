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
            
            # Preparamos las partes del producto para comparar por separado
            nombre_p = p["nombre"].lower()
            desc_p = p["descripcion"].lower()
            # Normalizamos también los usos (quitando la "s")
            usos_p = [u.lower().rstrip("s") for u in p["usos"]]

            # 4. Sistema de Scoring (Pesos)
            for word in clean_query:
                # Si la palabra está en el NOMBRE: Prioridad Máxima (5 pts)
                # Esto hace que "Filtek Supreme" gane sobre un cepillo que diga "supreme" en la descripción
                if word in nombre_p:
                    score += 5
                
                # Si la palabra está en los USOS: Prioridad Media (2 pts)
                if any(word in u for u in usos_p):
                    score += 2
                
                # Si la palabra está en la DESCRIPCIÓN: Prioridad Baja (1 pt)
                if word in desc_p:
                    score += 1

            # 5. Si hubo al menos una coincidencia, lo agregamos a resultados
            if score > 0:
                results.append((score, p))

        # 6. Ordenar de mayor a menor puntaje
        results.sort(reverse=True, key=lambda x: x[0])

        # Devolvemos solo los productos (sin el número del score)
        return [p for score, p in results]

