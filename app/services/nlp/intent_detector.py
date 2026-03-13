class IntentDetector:

    def detect(self, message):

        text = message.lower()
        words = text.split()

        if any(w in words for w in [
            "precio",
            "precios", 
            "cuanto", 
            "cuánto", 
            "vale", 
            "valen",
            "costo",
            "costos",
            "coste",            
            "costes",
            "cuesta",
            "cuestan"
        ]):
            return "ask_price"
        
        if any(w in words for w in [
            "quiero", 
            "necesito", 
            "busco", 
            "deseo"
        ]):
            return "ask_products"

        if any(w in words for w in [
            "stock", 
            "disponible", 
            "disponibles",
            "disponibilidad",
            "existencia",
            "existencias",
            "tienes", 
            "tenes", 
            "tenés"
        ]):
            return "ask_stock"

        if any(w in words for w in [
            "presentacion", 
            "presentación",
            "presentaciones",
            "envase",
            "envases",
            "formato",
            "formatos",
            "empaque",
            "empaques"
        ]):
            return "ask_presentation"

        return "general"
    