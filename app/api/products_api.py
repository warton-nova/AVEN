from fastapi import APIRouter, HTTPException
from database import supabase  # Importamos la conexión desde database.py

router = APIRouter()

# Definimos metadatos básicos que antes venían del CatalogLoader
STORE_NAME = "OLB Dental"
VERSION = "2.5 (Supabase Cloud)"

@router.get("/products")
def get_products():
    """
    Obtiene todos los productos desde la tabla 'products' en Supabase.
    """
    try:
        if not supabase:
            raise HTTPException(status_code=500, detail="Conexión a Supabase no configurada")

        # Consultamos la tabla 'products'
        response = supabase.table("products").select("*").execute()
        
        # Devolvemos el mismo formato que esperaba tu app.js
        return {
            "store": STORE_NAME,
            "version": VERSION,
            "products": response.data  # response.data es la lista de diccionarios
        }
    except Exception as e:
        print(f"❌ Error obteniendo productos: {e}")
        return {"store": STORE_NAME, "products": [], "error": str(e)}


@router.get("/products/category/{category}")
def get_products_by_category(category: str):
    """
    Filtra productos por categoría directamente usando la query de Supabase (más eficiente).
    """
    try:
        if not supabase:
            raise HTTPException(status_code=500, detail="Conexión a Supabase no configurada")

        # Filtramos directamente en la base de datos (eq = equals)
        # .ilike permite que no importe si es mayúscula o minúscula
        response = supabase.table("products")\
            .select("*")\
            .ilike("categoria", category)\
            .execute()

        return {
            "category": category,
            "products": response.data
        }
    except Exception as e:
        print(f"❌ Error filtrando categoría: {e}")
        return {"category": category, "products": [], "error": str(e)}