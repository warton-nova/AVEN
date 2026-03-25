from fastapi.responses import FileResponse
import os
import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

# Importamos la instancia de supabase desde el nuevo archivo database.py
# Esto evita el error de Importación Circular (Circular Import)
from database import supabase

# --- 1. CARGA DE VARIABLES ---
load_dotenv()

# --- 2. INICIALIZACIÓN DE FASTAPI ---
app = FastAPI(
    title="AVEN Assistant API (LangGraph Edition)",
    version="2.0",
    description="Motor de IA con memoria persistente en SQLite y Catálogo en Supabase"
)

# Verificación visual de la conexión al arrancar
if supabase:
    print("--- ⚡ Conexión con Supabase establecida correctamente ---")
else:
    print("--- ⚠️ Advertencia: Supabase no está configurado en database.py ---")

# --- 3. SOLUCIÓN FAVICON ---
@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    favicon_path = os.path.join("web/images", "favicon.ico")
    if os.path.exists(favicon_path):
        return FileResponse(favicon_path)
    return None

# --- 4. IMPORTACIÓN DE ROUTERS ---
# Al importar supabase desde database.py en los routers, ya no habrá conflictos
from app.api.system_api import router as system_router
from app.api.chat_api import router as chat_router
from app.api.event_api import router as event_router
from app.api.products_api import router as products_router

# Registramos las rutas en la aplicación
app.include_router(system_router, tags=["Sistema"])
app.include_router(chat_router, tags=["Chat"])
app.include_router(event_router, tags=["Eventos"])
app.include_router(products_router, tags=["Catálogo"])

# --- 5. SERVIR FRONTEND (Archivos Estáticos) ---
if os.path.exists("web"):
    app.mount(
        "/web",
        StaticFiles(directory="web", html=True),
        name="web"
    )
    print("--- 🌐 Frontend detectado y montado en /web ---")
else:
    print("--- ⚠️ Advertencia: No se encontró la carpeta 'web' ---")

# --- 6. INICIO DEL SERVIDOR ---
print("\n--- ✅ MOTOR LANGGRAPH INICIALIZADO: [VERSIÓN ASÍNCRONA] ---")
print("--- 🚀 Servidor listo para recibir mensajes ---\n")

if __name__ == "__main__":
    # Ejecutamos Uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)