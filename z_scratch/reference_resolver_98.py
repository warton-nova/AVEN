class ReferenceResolver:

    def resolve(self, message, last_products):

        if not last_products:
            return []

        text = message.lower().strip().replace("?", "").replace(".", "")

        # referencias directas
        if text in ["ese", "ese producto", "el producto"]:
            return [last_products[0]]

        if text in ["el otro", "otro"]:
            if len(last_products) > 1:
                return [last_products[1]]

        # referencias ordinales
        if "primero" in text:
            return [last_products[0]]

        if "segundo" in text and len(last_products) > 1:
            return [last_products[1]]

        if "tercero" in text and len(last_products) > 2:
            return [last_products[2]]

        if "último" in text or "ultimo" in text:
            return [last_products[-1]]

        return []