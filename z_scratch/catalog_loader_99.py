import json
from pathlib import Path


class CatalogLoader:

    def __init__(self, path="data/catalog.json"):
        self.path = Path(path)
        self.catalog = self.load_catalog()


    def load_catalog(self):

        if not self.path.exists():
            raise FileNotFoundError(f"No se encontró el catálogo en {self.path}")

        with open(self.path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if "productos" not in data:
            raise ValueError("El catálogo JSON no contiene la clave 'productos'")

        return data["productos"]


    def get_all_products(self):
        return self.catalog