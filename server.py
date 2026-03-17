from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

from app.core.llm_client import LLMClient
from app.core.prompt_loader import PromptLoader
from app.core.chat_engine_alfa import ChatEngine

from app.core import engine_manager

from app.api.system_api import router as system_router
from app.api.chat_api import router as chat_router
from app.api.event_api import router as event_router
from app.api.products_api import router as products_router


# -------------------------
# Inicialización
# -------------------------

load_dotenv()

loader = PromptLoader()
llm = LLMClient()

identity = loader.load("identity.txt")

engine_manager.engine = ChatEngine(llm,identity)

print("\n--- ✅ MOTOR CARGADO: [VERSIÓN ESTABLE] ---\n")


# -------------------------
# FastAPI
# -------------------------

app = FastAPI(
title = "AVEN Assistant API",
version = "1.0"
)


# -------------------------
# Routers
# -------------------------

app.include_router(system_router)
app.include_router(chat_router)
app.include_router(event_router)
app.include_router(products_router)


# -------------------------
# Servir Web (Frontend)
# -------------------------

app.mount(
    "/web",
    StaticFiles(directory="web", html=True),
    name="web"
)