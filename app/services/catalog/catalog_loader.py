import json
from pathlib import Path
class CatalogLoader:
    def __init__(self, path="data/catalog.json"):
        self.path = Path(path)
        
        # Cargamos todo el JSON de una vez
        data = self._read_file()
        
        # Asignamos cada parte a su variable correspondiente
        self.tienda = data.get("tienda", "Tienda Genérica")
        self.version = data.get("version", "Versión genérica")
        self.catalog = data.get("productos", ["Producto genérico"])

    def _read_file(self):
        """Función interna para leer y validar el archivo"""
        if not self.path.exists():
            raise FileNotFoundError(f"Archivo no encontrado: {self.path}")
            
        with open(self.path, "r", encoding="utf-8") as f:
            return json.load(f)

    def imprimir_info(self):
        print(f"--- 🏪 Tienda: {self.tienda}, 🔢 Versión: {self.version}\n")

    def get_all_products(self):
        return self.catalog