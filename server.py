from fastapi.responses import FileResponse
import os
import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

# 1. Cargamos las variables de entorno (API Keys, etc.)
load_dotenv()

# 2. Inicialización de FastAPI
app = FastAPI(
    title="AVEN Assistant API (LangGraph Edition)",
    version="2.0",
    description="Motor de IA con memoria persistente en SQLite"
)

# --- 3. SOLUCIÓN FAVICON (Agregalo aquí) ---
@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    # Buscamos el archivo que copiaste en la carpeta web
    favicon_path = os.path.join("web/images", "favicon.ico")
    if os.path.exists(favicon_path):
        return FileResponse(favicon_path)
    return None # Si no existe, al menos no ensucia el log con 404
# --------------------------------------------

# ---------------------------------------------------------
# IMPORTACIÓN DE ROUTERS (Tus controladores de la API)
# ---------------------------------------------------------
# Nota: Asegúrate de que chat_router ya esté actualizado con el modo 'async'
from app.api.system_api import router as system_router
from app.api.chat_api import router as chat_router
from app.api.event_api import router as event_router
from app.api.products_api import router as products_router

# Registramos las rutas en la aplicación
app.include_router(system_router, tags=["Sistema"])
app.include_router(chat_router, tags=["Chat"])
app.include_router(event_router, tags=["Eventos"])
app.include_router(products_router, tags=["Catálogo"])

# ---------------------------------------------------------
# SERVIR FRONTEND (Archivos Estáticos)
# ---------------------------------------------------------
# Esto permite que al entrar a http://localhost:8000/web veas tu chat
if os.path.exists("web"):
    app.mount(
        "/web",
        StaticFiles(directory="web", html=True),
        name="web"
    )
    print("--- 🌐 Frontend detectado y montado en /web ---")
else:
    print("--- ⚠️ Advertencia: No se encontró la carpeta 'web' ---")

# ---------------------------------------------------------
# INICIO DEL SERVIDOR
# ---------------------------------------------------------
print("\n--- ✅ MOTOR LANGGRAPH INICIALIZADO: [VERSIÓN ASÍNCRONA] ---")
print("--- 🚀 Servidor listo para recibir mensajes ---\n")

if __name__ == "__main__":
    # Ejecutamos Uvicorn para que el script NO termine y se quede escuchando
    # host="0.0.0.0" permite que sea accesible desde otros dispositivos en la red
    uvicorn.run(app, host="0.0.0.0", port=8000)