class ReferenceResolver:

    def resolve(self, message, last_products):

        if not last_products:
            return None

        text = message.lower()

        for p in last_products:

            nombre = p["nombre"].lower()
            marca = p["marca"].lower()

            # dividir nombre en palabras
            words = nombre.split()

            for w in words:
                if len(w) > 3 and w in text:
                    return [p]

            if marca in text:
                return [p]

        return None