import os
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# Importamos tus rutas de API
from app.api.chat_api import router as chat_router
from app.api.products_api import router as products_router
from app.api.event_api import router as event_router

# 1. Cargar configuración
load_dotenv()

app = FastAPI(title="AVEN API - OLB Dental", version="2.5")

# 2. Configuración de CORS (Para que tu frontend pueda hablar con el backend)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- RUTAS DE LA API ---
app.include_router(chat_router)
app.include_router(products_router)
app.include_router(event_router)

# 3. SILENCIAR 404 (Favicon y DevTools)
@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    # Si tienes un icono en web/images/favicon.ico lo enviamos, si no, respuesta vacía
    file_path = "web/images/favicon.ico"
    if os.path.exists(file_path):
        return FileResponse(file_path)
    return JSONResponse(status_code=204, content={}) # 204 = No Content (sin error)

@app.get("/.well-known/appspecific/com.chrome.devtools.json", include_in_schema=False)
async def chrome_devtools():
    return JSONResponse(status_code=204, content={})

# 4. SERVIR ARCHIVOS ESTÁTICOS (Tu carpeta /web)
# Esto hace que http://localhost:8000/web/ muestre tu sitio
app.mount("/web", StaticFiles(directory="web", html=True), name="web")

# Redirección opcional: Si entras a la raíz, te manda a la web
@app.get("/")
async def root():
    return FileResponse("web/index.html")

if __name__ == "__main__":
    import uvicorn
    print("\n--- 🚀 INICIANDO SERVIDOR WEB AVEN ---")
    print("--- 🌍 Accede a: http://localhost:8000/web ---")
    uvicorn.run(app, host="0.0.0.0", port=8000)