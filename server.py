import os
import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

# Importamos la instancia de supabase desde el nuevo archivo database.py
from database import supabase

# --- 1. CARGA DE VARIABLES ---
load_dotenv()

# --- 2. INICIALIZACIÓN DE FASTAPI ---
app = FastAPI(
    title="AVEN Assistant API (LangGraph Edition)",
    version="2.0",
    description="Motor de IA con memoria persistente en SQLite y Catálogo en Supabase"
)
app.mount("/web", StaticFiles(directory="web"), name="web")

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
from app.api.system_api import router as system_router
from app.api.chat_api import router as chat_router
from app.api.event_api import router as event_router
from app.api.products_api import router as products_router
from app.api.orders_api import router as orders_router

# Registramos las rutas en la aplicación
app.include_router(system_router, tags=["Sistema"])
app.include_router(chat_router, tags=["Chat"])
app.include_router(event_router, tags=["Eventos"])
app.include_router(products_router, tags=["Catálogo"])
app.include_router(orders_router, tags=["Pedidos"])

# --- 5. SERVIR FRONTEND (Archivos Estáticos y Ruta Raíz) ---

# Verificamos si la carpeta 'web' existe para evitar errores en el despliegue
if os.path.exists("web"):
    # Montamos la carpeta para que se pueda acceder a /web/style.css, /web/app.js, etc.
    app.mount("/web", StaticFiles(directory="web"), name="web")
    
    # RUTA RAÍZ: Esta es la que hace que al entrar a la URL se vea tu página
    @app.get("/", include_in_schema=False)
    async def read_index():
        return FileResponse(os.path.join("web", "index.html"))
        
    print("--- 🌐 Frontend montado: Acceso en la raíz '/' y archivos en '/web' ---")
else:
    # Ruta de emergencia si no encuentra la carpeta
    @app.get("/", include_in_schema=False)
    async def root_fallback():
        return {"status": "AVEN API running ok", "warning": "Carpeta 'web' no encontrada"}
    print("--- ⚠️ Advertencia: No se encontró la carpeta 'web' ---")

# --- 6. INICIO DEL SERVIDOR ---
print("\n--- ✅ MOTOR LANGGRAPH INICIALIZADO: [VERSIÓN ASÍNCRONA 5.1] ---")
print("--- 🚀 Servidor listo para recibir mensajes ---\n")
print("--- ⚠️ DEBUG 4 ---\n")

if __name__ == "__main__":
    # Ejecutamos Uvicorn (Render usará el comando de su dashboard, esto es para local)
    uvicorn.run(app, host="0.0.0.0", port=8000)