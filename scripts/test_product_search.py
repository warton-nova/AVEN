from app.services.catalog.catalog_loader import CatalogLoader
from app.services.catalog.product_search import ProductSearch


catalog = CatalogLoader()

products = catalog.get_all_products()

search = ProductSearch(products)


query = "anestesia"

results = search.search_by_keyword(query)


print("\nResultados encontrados:\n")

for p in results:

    print(
        p["nombre"],
        "-",
        p["marca"],
        "-",
        p["precio"],
        p["moneda"]
    )