from fastapi import FastAPI
from pydantic import BaseModel
from dotenv import load_dotenv

from app.core.llm_client import LLMClient
from app.core.prompt_loader import PromptLoader
from app.core.chat_engine_alfa import ChatEngine

load_dotenv()

app = FastAPI()

# Cargar recursos una sola vez
loader = PromptLoader()
llm = LLMClient()

try:
    identity = loader.load("identity.txt")
except:
    identity = "Eres un asistente amable."

engine = ChatEngine(llm, identity)


class ChatRequest(BaseModel):
    user_id: str
    message: str

@app.get("/")
def root():
    return {"status": "AVEN API running"}

@app.post("/chat")
def chat(req: ChatRequest):

    response = engine.ask(req.message)

    return {
        "response": response
    }