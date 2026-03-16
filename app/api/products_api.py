from fastapi import APIRouter
from app.services.catalog.catalog_loader import CatalogLoader

router = APIRouter()

catalog = CatalogLoader()


@router.get("/products")
def get_products():

    products = catalog.get_all_products()

    return {
        "store": catalog.tienda,
        "version": catalog.version,
        "products": products
    }


@router.get("/products/category/{category}")
def get_products_by_category(category: str):

    products = catalog.get_all_products()

    filtered = [
        p for p in products
        if p.get("categoria", "").lower() == category.lower()
    ]

    return {
        "category": category,
        "products": filtered
    }
