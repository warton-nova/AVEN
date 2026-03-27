from fastapi import APIRouter, HTTPException
from database import supabase  # Importamos la conexión desde database.py

router = APIRouter()

# Definimos metadatos básicos
STORE_NAME = "OLB Dental"
VERSION = "2.5 (Supabase Cloud)"

@router.get("/products")
def get_products():
    """Obtiene todos los productos desde la tabla 'products' en Supabase."""
    try:
        if not supabase:
            raise HTTPException(status_code=500, detail="Conexión a Supabase no configurada")
        response = supabase.table("products").select("*").execute()
        return {
            "store": STORE_NAME,
            "version": VERSION,
            "products": response.data
        }
    except Exception as e:
        print(f"❌ Error obteniendo productos: {e}")
        return {"store": STORE_NAME, "products": [], "error": str(e)}

@router.get("/products/category/{category}")
def get_products_by_category(category: str):
    """Filtra productos por categoría."""
    try:
        if not supabase:
            raise HTTPException(status_code=500, detail="Conexión a Supabase no configurada")
        response = supabase.table("products").select("*").ilike("categoria", category).execute()
        return {
            "category": category,
            "products": response.data
        }
    except Exception as e:
        print(f"❌ Error filtrando categoría: {e}")
        return {"category": category, "products": [], "error": str(e)}

@router.get("/cart_status/{user_id}")
def get_cart_status(user_id: str):
    """Verifica si el usuario tiene productos para mostrar el botón 'Ver mi pedido'."""
    try:
        if not supabase:
            return {"status": "error", "message": "No hay conexión a Supabase"}
        response = supabase.table("cart_items").select("*").eq("user_id", user_id).execute()
        items = response.data
        return {
            "status": "success",
            "count": len(items),
            "products": items
        }
    except Exception as e:
        print(f"❌ Error en cart_status: {e}")
        return {"status": "error", "count": 0, "products": [], "error": str(e)}

@router.get("/get_cart")
def get_cart(user_id: str):
    """Ruta de respaldo para obtener el carrito completo."""
    res = get_cart_status(user_id)
    return {
        "status": res["status"],
        "action": {"products": res.get("products", [])}
    }