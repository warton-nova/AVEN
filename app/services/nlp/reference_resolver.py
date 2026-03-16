class ReferenceResolver:

    def resolve(self, message, last_products):

        if not last_products:
            return []

        text = message.lower()
        best_product = None
        max_matches = 0

        for p in last_products:
            nombre = p["nombre"].lower()
            # Creamos un set de palabras significativas (>=3 letras)
            words = [w for w in nombre.split() if len(w) >= 3]

            # Contamos cuántas palabras del nombre del producto están en el mensaje
            matches = sum(1 for w in words if w in text)

            # Si el usuario menciona la marca, sumamos un punto extra de confianza
            marca = (p.get("marca") or "").lower()
            if marca and marca in text:
                matches += 1
                
            # Si este producto tiene más coincidencias que el anterior, es el ganador temporal
            if matches > max_matches:
                max_matches = matches
                best_product = p
            
        # Solo devolvemos si hubo al menos una coincidencia real
        return [best_product] if best_product else []
